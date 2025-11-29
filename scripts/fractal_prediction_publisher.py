"""
智能网格交易脚本（集成分形预测）

功能：
1. 基于GridStrike的网格交易执行
2. 集成分形预测生成（定时更新）
3. MQTT发布预测结果（供外部订阅）
4. 可选：使用预测调整交易决策

架构：
- 脚本层统一管理所有模块
- 各模块保持独立、松耦合
- 通过配置灵活控制功能开关
"""

import asyncio
import sys
from pathlib import Path
from typing import Dict, Optional
from datetime import datetime, timedelta
import pandas as pd

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from hummingbot.strategy.script_strategy_base import ScriptStrategyBase
from hummingbot.core.data_type.common import OrderType, PriceType, TradeType
from controllers.generic.grid_strike import GridStrike, GridStrikeConfig
from hummingbot.client.config.config_helpers import ClientConfigAdapter

# 预测相关模块
try:
    from controllers.directional_trading.fractal_modular.fractal_signal_provider import FractalSignalProvider
    from tools.fractal_learning.modules import DataFetcher
    from hummingbot.core.utils.mqtt_publisher import MQTTPredictionPublisher
    PREDICTION_AVAILABLE = True
except ImportError as e:
    PREDICTION_AVAILABLE = False
    print(f"预测模块导入失败: {e}")


class SmartTradeGridStrike(ScriptStrategyBase):
    """
    智能网格交易策略（集成预测）
    
    特性：
    1. 基于GridStrike的网格交易
    2. 集成分形预测生成
    3. MQTT发布预测结果
    4. 预测结果可用于交易决策
    """
    
    # 从配置文件加载的参数将在 __init__ 中设置
    
    def __init__(self, connectors: Dict):
        super().__init__(connectors)
        
        # 加载配置
        self._load_config()
        
        # 模块实例
        self.grid_controller: Optional[GridStrike] = None
        self.fractal_provider: Optional[FractalSignalProvider] = None
        self.data_fetcher: Optional[DataFetcher] = None
        self.mqtt_publisher: Optional[MQTTPredictionPublisher] = None
        
        # 预测状态
        self.latest_prediction: Optional[Dict] = None
        self.last_prediction_update: float = 0
        self.prediction_history = []
        self.last_signal = "neutral"
        
        # 初始化所有模块
        self._initialize_modules()
    
    def _load_config(self):
        """从配置文件加载参数"""
        # 这里简化处理，实际应从 ClientConfigAdapter 加载
        # 暂时使用硬编码配置，后续可改为从yml读取
        
        # 预测配置
        self.prediction_enabled = True
        self.prediction_update_interval = 600  # 10分钟
        self.child_timeframe = "1m"
        self.parent_timeframe = "5m"
        self.fractal_config_path = "tools/fractal_learning/config.yml"
        self.max_history_size = 100
        self.use_prediction_for_trading = False
        self.min_prediction_confidence = 0.7
        
        # MQTT配置
        self.mqtt_enabled = True
        self.mqtt_broker = "localhost"
        self.mqtt_port = 1883
        self.mqtt_username = ""
        self.mqtt_password = ""
        self.mqtt_base_topic = "hummingbot"
        self.mqtt_qos = 1
        
        # 网格配置（示例，实际应从controller配置加载）
        self.grid_config_path = "conf/controllers/smart_grid_strike_eth.yml"
    
    def _initialize_modules(self):
        """初始化所有模块"""
        self.logger().info("="*60)
        self.logger().info("初始化智能网格交易策略")
        self.logger().info("="*60)
        
        # 1. 初始化网格交易控制器
        self.logger().info("1. 初始化网格交易控制器...")
        try:
            # 这里简化处理，实际应从配置文件加载
            # 暂时创建一个基本配置
            from decimal import Decimal
            grid_config = GridStrikeConfig(
                id="grid_strike_eth_usdt",  # 添加必需的id字段
                controller_name="grid_strike",
                connector_name="binance_perpetual",
                trading_pair="ETH-USDT",
                side=TradeType.BUY,
                start_price=Decimal("3200"),
                end_price=Decimal("3400"),
                limit_price=Decimal("3150"),
                total_amount_quote=Decimal("1000"),
                max_open_orders=2
            )
            self.grid_controller = GridStrike(grid_config)
            self.logger().info("   ✓ GridStrike Controller 已初始化")
        except Exception as e:
            self.logger().error(f"   ✗ GridStrike 初始化失败: {e}")
            import traceback
            traceback.print_exc()
        
        # 2. 初始化预测模块（如果启用且可用）
        if self.prediction_enabled and PREDICTION_AVAILABLE:
            self.logger().info("2. 初始化预测模块...")
            try:
                fractal_config = self._load_fractal_config()
                
                self.fractal_provider = FractalSignalProvider(fractal_config, self.logger())
                self.data_fetcher = DataFetcher(fractal_config)
                
                self.logger().info("   ✓ FractalSignalProvider 已初始化")
                self.logger().info("   ✓ DataFetcher 已初始化")
                self.logger().info(f"   更新间隔: {self.prediction_update_interval}秒")
                self.logger().info(f"   时间尺度: {self.child_timeframe} → {self.parent_timeframe}")
            except Exception as e:
                self.logger().error(f"   ✗ 预测模块初始化失败: {e}")
                self.prediction_enabled = False
        elif not PREDICTION_AVAILABLE:
            self.logger().warning("2. 预测模块不可用（导入失败）")
            self.prediction_enabled = False
        else:
            self.logger().info("2. 预测功能已禁用")
        
        # 3. 初始化MQTT发布器（如果启用）
        if self.mqtt_enabled and self.prediction_enabled:
            self.logger().info("3. 初始化MQTT发布器...")
            try:
                mqtt_config = {
                    'broker': self.mqtt_broker,
                    'port': self.mqtt_port,
                    'username': self.mqtt_username,
                    'password': self.mqtt_password,
                    'client_id': f'grid_strike_{self.grid_controller.config.trading_pair}',
                    'base_topic': self.mqtt_base_topic,
                    'qos': self.mqtt_qos,
                    'retain': True
                }
                
                self.mqtt_publisher = MQTTPredictionPublisher(mqtt_config, self.logger())
                strategy_id = f"grid_strike_{self.grid_controller.config.trading_pair.replace('-', '_')}"
                self.mqtt_publisher.connect(strategy_id=strategy_id)
                
                self.logger().info("   ✓ MQTT Publisher 已连接")
                self.logger().info(f"   Broker: {self.mqtt_broker}:{self.mqtt_port}")
                self.logger().info(f"   Base Topic: {self.mqtt_base_topic}/{strategy_id}")
            except Exception as e:
                self.logger().error(f"   ✗ MQTT初始化失败: {e}")
                self.mqtt_enabled = False
        else:
            self.logger().info("3. MQTT发布已禁用")
        
        self.logger().info("="*60)
        self.logger().info("所有模块初始化完成")
        self.logger().info("="*60)
    
    def _load_fractal_config(self) -> Dict:
        """加载分形配置"""
        from hummingbot.client.config.config_helpers import read_system_configs_from_yml
        
        config_path = project_root / self.fractal_config_path
        config = read_system_configs_from_yml(str(config_path))
        
        # 确保library_path正确
        config['library_path'] = str(project_root / 'tools' / 'fractal_learning' / 'data')
        
        return config
    
    async def _fetch_market_data(self) -> Optional[pd.DataFrame]:
        """拉取市场数据用于预测"""
        if not self.data_fetcher:
            return None
        
        try:
            fractal_config = self.fractal_provider.config
            limit = fractal_config['extraction'].get('adaptive', {}).get('max_window', 200)
            
            end_time = datetime.now()
            estimated_days = (limit * 60) / 86400 * 1.5
            start_time = end_time - timedelta(days=estimated_days)
            
            df = await self.data_fetcher._fetch_single_timeframe(
                timeframe=self.child_timeframe,
                start_time=start_time,
                end_time=end_time,
                limit=limit
            )
            
            if df is not None and not df.empty:
                self.logger().info(f"✓ 拉取 {len(df)} 根K线数据")
                return df
            else:
                self.logger().warning("✗ 数据拉取失败")
                return None
                
        except Exception as e:
            self.logger().error(f"✗ 拉取数据异常: {e}")
            return None
    
    async def _generate_and_publish_prediction(self):
        """生成预测并发布"""
        if not self.fractal_provider:
            return
        
        self.logger().info("\n" + "="*60)
        self.logger().info("生成预测")
        self.logger().info("="*60)
        
        # 1. 拉取数据
        df = await self._fetch_market_data()
        if df is None:
            self.logger().warning("无法获取市场数据，跳过本次预测")
            return
        
        current_price = float(df['close'].iloc[-1])
        self.logger().info(f"当前价格: {current_price:.2f}")
        
        # 2. 生成预测
        try:
            result = self.fractal_provider.generate_prediction_band_with_position(
                df=df,
                current_price=current_price,
                child_timeframe=self.child_timeframe,
                parent_timeframe=self.parent_timeframe
            )
            
            if result is None:
                self.logger().warning("预测生成失败（可能模式库为空）")
                return
            
            # 3. 添加元信息
            result['meta']['timestamp'] = datetime.now().isoformat()
            result['meta']['market'] = {
                'exchange': self.grid_controller.config.connector_name,
                'trading_pair': self.grid_controller.config.trading_pair,
                'current_price': current_price
            }
            
            # 4. 保存预测结果
            self.latest_prediction = result
            self._save_prediction_to_history(result)
            
            # 5. 发布到MQTT
            if self.mqtt_publisher:
                self.mqtt_publisher.publish_prediction(result)
                
                # 单独发布Boll带
                self.mqtt_publisher.publish_boll_band({
                    'boll_band': result['boll_band'],
                    'timestamp': result['meta']['timestamp']
                })
                
                # 单独发布位置
                self.mqtt_publisher.publish_position({
                    'position': result['position'],
                    'timestamp': result['meta']['timestamp']
                })
                
                # 检测信号变化
                new_signal = result['hierarchical_signal']['signal']
                if new_signal != self.last_signal:
                    self.mqtt_publisher.publish_signal_change(
                        old_signal=self.last_signal,
                        new_signal=new_signal,
                        confidence=result['hierarchical_signal']['confidence'],
                        timestamp=result['meta']['timestamp']
                    )
                    self.last_signal = new_signal
            
            # 6. 输出关键信息
            signal = result['hierarchical_signal']['signal']
            confidence = result['hierarchical_signal']['confidence']
            position_ratio = result['position']['price']['position_ratio']
            
            self.logger().info(f"✓ 预测完成")
            self.logger().info(f"  信号: {signal.upper()}")
            self.logger().info(f"  置信度: {confidence:.2%}")
            self.logger().info(f"  位置: {position_ratio:.1%}")
            self.logger().info("="*60)
            
        except Exception as e:
            self.logger().error(f"✗ 生成预测异常: {e}")
            import traceback
            traceback.print_exc()
    
    def _save_prediction_to_history(self, prediction: Dict):
        """保存预测到历史记录"""
        record = {
            'id': f"pred_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            'timestamp': prediction['meta']['timestamp'],
            'signal': prediction['hierarchical_signal']['signal'],
            'confidence': prediction['hierarchical_signal']['confidence'],
            'position_ratio': prediction['position']['price']['position_ratio'],
            'full_data': prediction
        }
        
        self.prediction_history.append(record)
        
        # 限制历史大小
        if len(self.prediction_history) > self.max_history_size:
            self.prediction_history = self.prediction_history[-self.max_history_size:]
    
    def on_tick(self):
        """主循环tick"""
        # 1. 检查是否需要更新预测
        if self.prediction_enabled:
            current_time = self.current_timestamp
            
            if current_time - self.last_prediction_update >= self.prediction_update_interval:
                self.logger().info("触发预测更新...")
                # 异步执行预测更新
                asyncio.create_task(self._generate_and_publish_prediction())
                self.last_prediction_update = current_time
                
                # 发布心跳
                if self.mqtt_publisher:
                    self.mqtt_publisher.publish_heartbeat()
        
        # 2. 网格交易逻辑（这里简化，实际应调用controller）
        # self.grid_controller.on_tick() 或类似方法
    
    def format_status(self) -> str:
        """格式化状态显示"""
        lines = []
        
        # 标题
        lines.append("\n" + "="*80)
        lines.append("智能网格交易策略状态")
        lines.append("="*80)
        
        # 网格状态
        if self.grid_controller:
            lines.append("\n【网格交易】")
            lines.append(f"  交易对: {self.grid_controller.config.trading_pair}")
            lines.append(f"  价格范围: {self.grid_controller.config.start_price} - {self.grid_controller.config.end_price}")
            lines.append(f"  最大订单: {self.grid_controller.config.max_open_orders}")
        
        # 预测状态
        if self.prediction_enabled:
            lines.append("\n【分形预测】")
            lines.append(f"  状态: {'运行中' if self.fractal_provider else '未初始化'}")
            lines.append(f"  更新间隔: {self.prediction_update_interval}秒")
            lines.append(f"  时间尺度: {self.child_timeframe} → {self.parent_timeframe}")
            
            if self.latest_prediction:
                pred = self.latest_prediction
                signal = pred['hierarchical_signal']['signal']
                confidence = pred['hierarchical_signal']['confidence']
                position = pred['position']['price']['position_ratio']
                zone = pred['position']['price']['zone']
                
                lines.append(f"\n  最新预测:")
                lines.append(f"    信号: {signal.upper()}")
                lines.append(f"    置信度: {confidence:.2%}")
                lines.append(f"    位置: {position:.1%} ({zone})")
                lines.append(f"    更新时间: {pred['meta']['timestamp']}")
                
                # Boll带信息
                boll = pred['boll_band']
                lines.append(f"    带宽: {boll['avg_band_width_pct']:.2%}")
                lines.append(f"    预测长度: {boll['time_axis_minutes'][-1]}分钟")
            else:
                lines.append(f"  最新预测: 暂无")
            
            lines.append(f"  历史记录: {len(self.prediction_history)}条")
        
        # MQTT状态
        if self.mqtt_enabled:
            lines.append("\n【MQTT发布】")
            if self.mqtt_publisher:
                lines.append(f"  状态: {'已连接' if self.mqtt_publisher.connected else '未连接'}")
                lines.append(f"  Broker: {self.mqtt_broker}:{self.mqtt_port}")
            else:
                lines.append(f"  状态: 未初始化")
        
        lines.append("\n" + "="*80)
        
        return "\n".join(lines)
    
    def on_stop(self):
        """策略停止时清理资源"""
        self.logger().info("停止策略，清理资源...")
        
        if self.mqtt_publisher:
            self.mqtt_publisher.disconnect()
            self.logger().info("✓ MQTT已断开")
        
        self.logger().info("✓ 策略已停止")
