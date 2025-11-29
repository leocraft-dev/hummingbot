"""
单元提取模块

从K线数据中提取分形单元
移除聚类功能，保留时间实例添加
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Optional
from tqdm import tqdm

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# 添加父目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from controllers.directional_trading.fractal_modular.data_preprocessor import DataPreprocessor
from controllers.directional_trading.fractal_modular.fractal_unit_extractor import (
    FractalUnitExtractor, FractalUnit
)


class UnitExtractor:
    """单元提取器"""
    
    def __init__(self, config: dict):
        """
        初始化单元提取器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # 提取配置
        extraction_config = config.get('extraction', {})
        self.window_mode = extraction_config.get('window_mode', 'fixed')
        self.min_quality_score = extraction_config.get('min_quality_score', 0.5)
        self.normalize_method = extraction_config.get('normalize_method', 'minmax')
        self.label_outcomes = extraction_config.get('label_outcomes', True)
        self.outcome_horizon = extraction_config.get('outcome_horizon', 20)
        
        # 根据窗口模式初始化
        if self.window_mode == 'fixed':
            # 固定窗口模式
            fixed_config = extraction_config.get('fixed', {})
            self.window_size = fixed_config.get('window_size', 20)
            self.step_size = fixed_config.get('step_size', 10)
            self.adaptive_discovery = None
            
        elif self.window_mode == 'adaptive':
            # 自适应窗口模式
            adaptive_config = extraction_config.get('adaptive', {})
            
            try:
                from controllers.directional_trading.fractal_modular.adaptive_window_discovery import AdaptiveWindowDiscovery
                self.adaptive_discovery = AdaptiveWindowDiscovery(adaptive_config, logger=self.logger)
                self.window_size = None  # 将动态确定
                self.step_size = None
                
            except ImportError as e:
                self.logger.error(f"无法导入AdaptiveWindowDiscovery: {e}")
                self.logger.warning("回退到固定窗口模式")
                self.window_mode = 'fixed'
                self.window_size = 20
                self.step_size = 10
                self.adaptive_discovery = None
        else:
            raise ValueError(f"未知的窗口模式: {self.window_mode}")
        
        # 初始化组件
        self.preprocessor = DataPreprocessor()
        self.extractor = FractalUnitExtractor(config={
            'min_quality_score': self.min_quality_score
        })
    
    def _calculate_outcome(self, current_price: float, 
                          future_prices: np.ndarray) -> Optional[Dict]:
        """
        计算模式的后续结果
        
        Args:
            current_price: 当前价格
            future_prices: 未来价格序列
            
        Returns:
            结果字典
        """
        if len(future_prices) == 0:
            return None
        
        # 计算收益率
        returns = (future_prices - current_price) / current_price
        final_return = returns[-1]
        
        # 计算最大回撤
        cummax = np.maximum.accumulate(future_prices)
        drawdown = (future_prices - cummax) / cummax
        max_drawdown = np.min(drawdown)
        
        # 判断方向
        if final_return > 0.005:  # 上涨超过0.5%
            direction = 'up'
        elif final_return < -0.005:  # 下跌超过0.5%
            direction = 'down'
        else:
            direction = 'neutral'
        
        return {
            'direction': direction,
            'return': float(final_return),
            'max_return': float(np.max(returns)),
            'max_drawdown': float(max_drawdown),
            'volatility': float(np.std(returns))
        }
    
    def _log_significance_statistics(self, sig_stats: Dict):
        """
        输出 significance 分布统计
        
        Args:
            sig_stats: significance 统计字典
        """
        self.logger.info("\n" + "-"*60)
        self.logger.info("【Significance 过滤统计】")
        self.logger.info("-"*60)
        
        total = sig_stats['total_candidates']
        passed = sig_stats['passed_threshold']
        filtered = sig_stats['filtered_out']
        threshold = sig_stats['threshold']
        
        self.logger.info(f"候选窗口总数: {total}")
        self.logger.info(f"通过阈值: {passed} ({passed/total*100:.1f}%)")
        self.logger.info(f"被过滤: {filtered} ({filtered/total*100:.1f}%)")
        self.logger.info(f"过滤阈值: {threshold}")
        
        # 所有候选窗口的分布
        all_stats = sig_stats['all']
        self.logger.info(f"\n所有候选窗口 Significance 分布:")
        self.logger.info(f"  平均: {all_stats['mean']:.3f}")
        self.logger.info(f"  中位数: {all_stats['median']:.3f}")
        self.logger.info(f"  标准差: {all_stats['std']:.3f}")
        self.logger.info(f"  范围: [{all_stats['min']:.3f}, {all_stats['max']:.3f}]")
        
        # 通过阈值的窗口分布
        if passed > 0:
            passed_stats = sig_stats['passed']
            self.logger.info(f"\n通过阈值窗口 Significance 分布:")
            self.logger.info(f"  平均: {passed_stats['mean']:.3f}")
            self.logger.info(f"  中位数: {passed_stats['median']:.3f}")
            self.logger.info(f"  标准差: {passed_stats['std']:.3f}")
            self.logger.info(f"  范围: [{passed_stats['min']:.3f}, {passed_stats['max']:.3f}]")
        
        # 区间分布
        self.logger.info(f"\nSignificance 区间分布:")
        for interval, data in sig_stats['distribution'].items():
            count = data['count']
            pct = data['percentage']
            bar = '█' * int(pct / 2)  # 每2%一个方块
            self.logger.info(f"  [{interval}): {count:4d} ({pct:5.1f}%) {bar}")
        
        self.logger.info("-"*60)
    
    def _log_scoring_statistics(self, all_scores: List[Dict], timeframe: str):
        """
        输出评分统计信息
        
        Args:
            all_scores: 所有单元的评分信息列表
            timeframe: 时间尺度
        """
        if not all_scores:
            return
        
        total = len(all_scores)
        valid = sum(1 for s in all_scores if s['is_valid'])
        invalid = total - valid
        
        self.logger.info("\n" + "="*60)
        self.logger.info(f"【{timeframe}】评分系统统计")
        self.logger.info("="*60)
        self.logger.info(f"总窗口数: {total}")
        self.logger.info(f"通过过滤: {valid} ({valid/total*100:.1f}%)")
        self.logger.info(f"被过滤: {invalid} ({invalid/total*100:.1f}%)")
        self.logger.info(f"质量阈值: {self.min_quality_score}")
        
        # 质量分数分布
        quality_scores = [s['quality_score'] for s in all_scores]
        self.logger.info(f"\n质量分数分布:")
        self.logger.info(f"  平均: {np.mean(quality_scores):.3f}")
        self.logger.info(f"  中位数: {np.median(quality_scores):.3f}")
        self.logger.info(f"  标准差: {np.std(quality_scores):.3f}")
        self.logger.info(f"  最小: {np.min(quality_scores):.3f}")
        self.logger.info(f"  最大: {np.max(quality_scores):.3f}")
        
        # 分数区间分布
        bins = [0, 0.2, 0.4, 0.6, 0.8, 1.0]
        hist, _ = np.histogram(quality_scores, bins=bins)
        self.logger.info(f"\n分数区间分布:")
        for i in range(len(bins)-1):
            count = hist[i]
            pct = count/total*100
            self.logger.info(f"  [{bins[i]:.1f}-{bins[i+1]:.1f}): {count} ({pct:.1f}%)")
        
        # 分析各维度得分（只分析有数据的单元）
        units_with_data = [s for s in all_scores if s['fractal_indicators'] and s['technical_indicators'] and s['shape_features']]
        
        if units_with_data:
            self.logger.info(f"\n各维度平均得分分析 (基于{len(units_with_data)}个完整单元):")
            
            # 分形属性维度（移除了自相似性）
            hurst_scores = []
            for s in units_with_data:
                hurst = s['fractal_indicators'].get('hurst_dfa', 0.5)
                
                # 计算Hurst得分
                hurst_deviation = abs(hurst - 0.5)
                hurst_score = min(hurst_deviation / 0.3, 1.0)
                hurst_scores.append(hurst_score)
            
            fractal_score = np.mean(hurst_scores)  # 100%权重给Hurst指数
            self.logger.info(f"  1. 分形属性 (30%权重): {fractal_score:.3f}")
            self.logger.info(f"     - Hurst指数得分: {np.mean(hurst_scores):.3f}")
            
            # 技术有效性维度 - 只使用RSI
            rsi_scores = []
            for s in units_with_data:
                rsi = s['technical_indicators'].get('rsi', 50)
                
                # RSI得分
                if rsi < 30:
                    rsi_score = rsi / 30.0
                elif rsi > 70:
                    rsi_score = (100 - rsi) / 30.0
                else:
                    rsi_score = 1.0
                rsi_scores.append(rsi_score)
            
            tech_score = np.mean(rsi_scores)  # 100%权重给RSI
            self.logger.info(f"  2. 技术有效性 (40%权重): {tech_score:.3f}")
            self.logger.info(f"     - RSI得分: {np.mean(rsi_scores):.3f}")
            
            # 形态清晰度维度
            vol_scores = []
            tp_scores = []
            for s in units_with_data:
                volatility = s['shape_features'].get('volatility', 0)
                turning_points = s['shape_features'].get('num_turning_points', 0)
                
                # 波动率得分
                optimal_vol = 0.25
                vol_score = np.exp(-((volatility - optimal_vol) ** 2) / (2 * 0.15 ** 2))
                vol_scores.append(vol_score)
                
                # 转折点得分
                optimal_tp = 4
                if turning_points == 0:
                    tp_score = 0.0
                else:
                    tp_score = np.exp(-((turning_points - optimal_tp) ** 2) / (2 * 2.0 ** 2))
                tp_scores.append(tp_score)
            
            shape_score = (np.mean(vol_scores) * 0.5 + np.mean(tp_scores) * 0.5)
            self.logger.info(f"  3. 形态清晰度 (30%权重): {shape_score:.3f}")
            self.logger.info(f"     - 波动率得分: {np.mean(vol_scores):.3f}")
            self.logger.info(f"     - 转折点得分: {np.mean(tp_scores):.3f}")
            
            # 综合得分（新权重：30% + 40% + 30%）
            weighted_score = fractal_score * 0.3 + tech_score * 0.4 + shape_score * 0.3
            self.logger.info(f"\n  加权综合得分: {weighted_score:.3f}")
            
            # 分析哪个维度最严格
            dimension_scores = {
                '分形属性': fractal_score,
                '技术有效性': tech_score,
                '形态清晰度': shape_score
            }
            min_dimension = min(dimension_scores, key=dimension_scores.get)
            self.logger.info(f"  最严格维度: {min_dimension} ({dimension_scores[min_dimension]:.3f})")
        
        self.logger.info("="*60)
    
    def _label_units_with_outcomes(self, units: List[FractalUnit],
                                   full_df: pd.DataFrame) -> int:
        """
        为单元标注后续结果
        
        Args:
            units: 分形单元列表
            full_df: 完整的K线数据
            
        Returns:
            成功标注的数量
        """
        labeled_count = 0
        
        for unit in units:
            try:
                # 找到单元对应的时间位置
                unit_time = unit.timestamp
                
                # 获取未来数据
                future_data = full_df[full_df.index > unit_time].head(
                    self.outcome_horizon
                )
                
                if len(future_data) >= self.outcome_horizon:
                    current_price = unit.window_data.get('raw_close', [0])[-1]
                    future_prices = future_data['close'].values
                    
                    outcome = self._calculate_outcome(current_price, future_prices)
                    if outcome:
                        unit.future_outcome = outcome
                        labeled_count += 1
                        
            except Exception as e:
                self.logger.debug(f"标注单元失败: {e}")
                continue
        
        return labeled_count
    
    def _create_adaptive_windows(self, df: pd.DataFrame) -> List[Dict]:
        """
        使用自适应窗口发现创建窗口
        
        Args:
            df: K线数据DataFrame
            
        Returns:
            窗口数据列表
        """
        # 使用收盘价进行窗口发现
        close_prices = df['close'].values
        
        self.logger.info(f"  使用Pan-Matrix Profile发现最优窗口...")
        self.logger.info(f"    窗口范围: {self.adaptive_discovery.config['min_window']}-{self.adaptive_discovery.config['max_window']}")
        self.logger.info(f"    步长: {self.adaptive_discovery.config['step']}")
        self.logger.info(f"    显著性阈值: {self.adaptive_discovery.config['significance_threshold']}")
        
        # 发现最优窗口
        discovery_result = self.adaptive_discovery.discover_windows(close_prices)
        
        # 输出 significance 统计
        if 'significance_stats' in discovery_result.statistics:
            self._log_significance_statistics(discovery_result.statistics['significance_stats'])
        
        if len(discovery_result.windows) == 0:
            self.logger.warning(f"  ⚠ 未发现任何窗口")
            self.logger.warning(f"    建议: 降低显著性阈值（当前: {self.adaptive_discovery.config['significance_threshold']}）")
            self.logger.warning(f"    或增加数据量（当前: {len(close_prices)} 根K线）")
        else:
            self.logger.info(f"  ✓ 发现 {len(discovery_result.windows)} 个自适应窗口")
            dist = discovery_result.get_window_distribution()
            self.logger.info(f"    分布: micro={dist['micro']}, short={dist['short']}, medium={dist['medium']}, long={dist['long']}")
            self.logger.info(f"    平均窗口大小: {discovery_result.statistics['avg_window_size']:.1f}")
        
        # 为每个发现的窗口创建窗口数据
        preprocessed_windows = []
        for adaptive_window in discovery_result.windows:
            start_pos = adaptive_window.position
            end_pos = adaptive_window.get_end_position()
            
            # 确保不超出数据范围
            if end_pos > len(df):
                continue
            
            # 提取窗口数据
            window_df = df.iloc[start_pos:end_pos]
            
            window_data = {
                'raw_df': window_df,
                'timestamp': window_df.index[-1] if len(window_df) > 0 else 0,
                'adaptive_info': {
                    'window_size': adaptive_window.size,
                    'mp_value': adaptive_window.mp_value,
                    'significance': adaptive_window.significance,
                    'scale_level': adaptive_window.scale_level
                }
            }
            
            # 归一化价格
            if 'close' in window_df.columns and len(window_df) > 0:
                close_prices_window = window_df['close'].values
                window_data['normalized_close'] = DataPreprocessor.normalize_prices(
                    close_prices_window, method=self.normalize_method
                )
                window_data['raw_close'] = close_prices_window
                # 保存原始价格范围用于后续映射
                window_data['original_min'] = float(np.min(close_prices_window))
                window_data['original_max'] = float(np.max(close_prices_window))
            
            preprocessed_windows.append(window_data)
        
        return preprocessed_windows
    
    def extract_from_timeframe(self, df: pd.DataFrame, timeframe: str,
                              show_progress: bool = True) -> Dict:
        """
        从单个时间尺度的数据中提取单元
        
        Args:
            df: K线数据DataFrame
            timeframe: 时间尺度
            show_progress: 是否显示进度条
            
        Returns:
            提取结果字典，包含units和统计信息
        """
        self.logger.info("="*60)
        self.logger.info(f"开始提取 {timeframe} 时间尺度的单元")
        self.logger.info(f"数据量: {len(df)} 根K线")
        self.logger.info(f"窗口模式: {self.window_mode}")
        self.logger.info("="*60)
        
        # 1. 创建窗口
        self.logger.info("1. 创建窗口...")
        
        if self.window_mode == 'adaptive' and self.adaptive_discovery:
            # 自适应窗口模式
            preprocessed_windows = self._create_adaptive_windows(df)
        else:
            # 固定窗口模式
            windows = DataPreprocessor.create_sliding_windows(
                df,
                window_size=self.window_size,
                step_size=self.step_size
            )
            
            # 预处理每个窗口
            preprocessed_windows = []
            for window_df in windows:
                window_data = {
                    'raw_df': window_df,
                    'timestamp': window_df.index[-1] if hasattr(window_df.index[-1], 'timestamp') else 0,
                }
                
                # 归一化价格
                if 'close' in window_df.columns:
                    close_prices = window_df['close'].values
                    window_data['normalized_close'] = DataPreprocessor.normalize_prices(
                        close_prices, method=self.normalize_method
                    )
                    window_data['raw_close'] = close_prices
                
                preprocessed_windows.append(window_data)
        
        self.logger.info(f"  生成 {len(preprocessed_windows)} 个窗口")
        
        # 2. 提取分形单元
        self.logger.info("2. 提取分形单元...")
        units = []
        all_scores = []  # 收集所有单元的评分信息
        
        iterator = tqdm(preprocessed_windows, desc=f"提取{timeframe}") if show_progress else preprocessed_windows
        
        for window in iterator:
            unit = self.extractor.extract_unit(window, timeframe)
            if unit:  # 收集所有单元的评分，包括无效的
                all_scores.append({
                    'quality_score': unit.quality_score,
                    'is_valid': unit.is_valid,
                    'fractal_indicators': unit.fractal_indicators,
                    'technical_indicators': unit.technical_indicators,
                    'shape_features': unit.shape_features
                })
                
                if unit.is_valid:
                    # 为每个单元添加时间实例
                    if 'raw_df' in window:
                        window_df = window['raw_df']
                        start_time = window_df.index[0]
                        end_time = window_df.index[-1]
                        unit.add_time_instance(start_time, end_time, window)
                    
                    units.append(unit)
        
        self.logger.info(f"  提取到 {len(units)} 个有效单元")
        
        # 输出评分统计
        if all_scores:
            self._log_scoring_statistics(all_scores, timeframe)
        
        # 3. 标注结果（如果启用）
        labeled_count = 0
        if self.label_outcomes and len(units) > 0:
            self.logger.info("3. 标注后续结果...")
            labeled_count = self._label_units_with_outcomes(units, df)
            self.logger.info(f"  成功标注 {labeled_count} 个单元")
        
        # 4. 质量统计
        if units:
            quality_scores = [u.quality_score for u in units]
            self.logger.info("\n质量统计:")
            self.logger.info(f"  平均质量: {np.mean(quality_scores):.3f}")
            self.logger.info(f"  最高质量: {np.max(quality_scores):.3f}")
            self.logger.info(f"  最低质量: {np.min(quality_scores):.3f}")
        
        # 返回结果
        return {
            'timeframe': timeframe,
            'units': units,
            'statistics': {
                'total_candles': len(df),
                'windows_generated': len(preprocessed_windows),
                'units_extracted': len(units),
                'units_labeled': labeled_count,
                'quality_scores': [u.quality_score for u in units] if units else []
            }
        }
    
    def extract_from_multi_timeframe(self, data_dict: Dict[str, pd.DataFrame],
                                    show_progress: bool = True) -> Dict[str, Dict]:
        """
        从多时间尺度数据中提取单元
        
        Args:
            data_dict: {timeframe: DataFrame} 字典
            show_progress: 是否显示进度条
            
        Returns:
            {timeframe: 提取结果} 字典
        """
        self.logger.info("="*60)
        self.logger.info("批量提取 - 多时间尺度")
        self.logger.info(f"时间尺度数量: {len(data_dict)}")
        self.logger.info("="*60)
        
        results = {}
        total_units = 0
        total_labeled = 0
        
        for timeframe, df in data_dict.items():
            result = self.extract_from_timeframe(df, timeframe, show_progress)
            results[timeframe] = result
            total_units += result['statistics']['units_extracted']
            total_labeled += result['statistics']['units_labeled']
        
        # 总体统计
        self.logger.info("\n" + "="*60)
        self.logger.info("提取完成！总体统计:")
        self.logger.info("="*60)
        self.logger.info(f"总单元数: {total_units}")
        self.logger.info(f"已标注数: {total_labeled}")
        if total_units > 0:
            self.logger.info(f"标注率: {total_labeled/total_units*100:.1f}%")
        
        for timeframe, result in results.items():
            stats = result['statistics']
            self.logger.info(f"\n{timeframe}:")
            self.logger.info(f"  提取单元: {stats['units_extracted']}")
            self.logger.info(f"  标注结果: {stats['units_labeled']}")
            if stats['quality_scores']:
                self.logger.info(f"  平均质量: {np.mean(stats['quality_scores']):.3f}")
        
        self.logger.info("="*60)
        
        return results
    
    def convert_units_to_dataframe(self, units: List[FractalUnit]) -> pd.DataFrame:
        """
        将单元列表转换为DataFrame格式
        
        Args:
            units: 分形单元列表
            
        Returns:
            单元数据DataFrame
        """
        if not units:
            return pd.DataFrame()
        
        data = []
        for unit in units:
            unit_dict = {
                'unit_id': unit.unit_id,
                'timeframe': unit.timeframe,
                'timestamp': unit.timestamp,
                'quality_score': unit.quality_score,
                'is_valid': unit.is_valid,
            }
            
            # 添加窗口数据
            if hasattr(unit, 'window_data') and unit.window_data:
                if 'normalized_close' in unit.window_data:
                    unit_dict['price_vector'] = unit.window_data['normalized_close'].tolist()
                if 'raw_close' in unit.window_data:
                    unit_dict['raw_prices'] = unit.window_data['raw_close'].tolist()
            
            # 添加特征
            if hasattr(unit, 'features') and unit.features:
                for key, value in unit.features.items():
                    unit_dict[f'feature_{key}'] = value
            
            # 添加结果标注
            if hasattr(unit, 'future_outcome') and unit.future_outcome:
                for key, value in unit.future_outcome.items():
                    unit_dict[f'outcome_{key}'] = value
            
            # 添加时间实例信息
            if hasattr(unit, 'time_instances') and unit.time_instances:
                unit_dict['instance_count'] = len(unit.time_instances)
                # 保存第一个实例的时间范围
                first_instance = unit.time_instances[0]
                unit_dict['start_time'] = first_instance.start_time
                unit_dict['end_time'] = first_instance.end_time
            
            data.append(unit_dict)
        
        df = pd.DataFrame(data)
        
        # 设置timestamp为索引
        if 'timestamp' in df.columns:
            df.set_index('timestamp', inplace=True)
        
        return df
