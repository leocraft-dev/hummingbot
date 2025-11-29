# Hummingbot MQTT 使用方式对比

## 概述

Hummingbot项目中存在**两种不同的MQTT使用方式**：

1. **Hummingbot官方MQTT Bridge** - 系统级集成
2. **自定义MQTT Publisher** - 应用级直接使用

---

## 方式对比表

| 特性 | 官方MQTT Bridge | 自定义MQTT Publisher |
|------|----------------|---------------------|
| **实现位置** | `hummingbot/remote_iface/mqtt.py` | `hummingbot/core/utils/mqtt_publisher.py` |
| **传输层** | commlib-py (封装paho-mqtt) | paho-mqtt (直接使用) |
| **配置文件** | `conf/conf_client.yml` + `conf/hummingbot_logs.yml` | 代码中配置或yml配置 |
| **启动方式** | 系统自动启动或命令启动 | 策略代码中手动初始化 |
| **功能范围** | 全系统（日志、事件、命令等） | 特定策略的预测数据 |
| **稳定性** | ❌ 不稳定（commlib-py问题） | ✅ 稳定（直接使用paho-mqtt） |
| **使用场景** | 监控整个Hummingbot系统 | 发布特定策略的预测结果 |

---

## 方式1: 官方MQTT Bridge

### 架构

```
Hummingbot应用
  ↓
MQTTGateway (hummingbot/remote_iface/mqtt.py)
  ├─ MQTTNotifier
  ├─ MQTTCommands
  ├─ MQTTLogHandler ← 读取 hummingbot_logs.yml
  ├─ MQTTMarketEventForwarder
  ├─ MQTTStatusUpdates
  └─ MQTTExternalEvents
  ↓
commlib-py (MQTT传输层封装)
  ↓
paho-mqtt (底层客户端)
  ↓
Mosquitto Broker
```

### 配置文件

**conf/conf_client.yml**:
```yaml
mqtt_bridge:
  mqtt_host: localhost
  mqtt_port: 1883
  mqtt_namespace: hbot
  mqtt_autostart: false      # ← 是否自动启动
  mqtt_logger: true          # ← 是否启用日志发布
  mqtt_notifier: true
  mqtt_commands: true
  mqtt_events: true
  mqtt_external_events: true
```

**conf/hummingbot_logs.yml**:
```yaml
loggers:
  hummingbot.strategy:
    level: NETWORK
    handlers: [console, file_handler]
    mqtt: true    # ← 控制该logger是否通过MQTT发送
    
  hummingbot.connector:
    mqtt: true
    
  hummingbot.client:
    mqtt: true
```

### 主题结构

```
hbot/{instance_id}/notify          # 通知消息
hbot/{instance_id}/log             # 日志消息
hbot/{instance_id}/events          # 交易事件
hbot/{instance_id}/status_updates  # 状态更新
hbot/{instance_id}/start           # 命令：启动
hbot/{instance_id}/stop            # 命令：停止
...
```

### 特点

✅ **优点**:
- 系统级集成，无需修改策略代码
- 自动发布所有日志和事件
- 支持远程命令控制
- 统一的主题命名规范

❌ **缺点**:
- commlib-py连接不稳定
- 频繁断开重连
- 60秒超时问题
- 难以调试和修复

### 使用示例

```bash
# 订阅所有消息
mosquitto_sub -t "hbot/#"

# 订阅日志
mosquitto_sub -t "hbot/+/log"

# 订阅交易事件
mosquitto_sub -t "hbot/+/events"
```

---

## 方式2: 自定义MQTT Publisher (Smart策略使用)

### 架构

```
SmartTradeGridStrike策略
  ↓
MQTTPredictionPublisher (hummingbot/core/utils/mqtt_publisher.py)
  ↓
paho-mqtt (直接使用，无中间层)
  ↓
Mosquitto Broker
```

### 代码配置

**scripts/smart_trade_grid_strike.py**:
```python
# MQTT配置
self.mqtt_enabled = True
self.mqtt_broker = "localhost"
self.mqtt_port = 1883
self.mqtt_username = ""
self.mqtt_password = ""
self.mqtt_base_topic = "hummingbot"
self.mqtt_qos = 1

# 初始化MQTT发布器
mqtt_config = {
    'broker': self.mqtt_broker,
    'port': self.mqtt_port,
    'username': self.mqtt_username,
    'password': self.mqtt_password,
    'client_id': f'grid_strike_{trading_pair}',
    'base_topic': self.mqtt_base_topic,
    'qos': self.mqtt_qos,
    'retain': True
}

self.mqtt_publisher = MQTTPredictionPublisher(mqtt_config, self.logger())
self.mqtt_publisher.connect(strategy_id="grid_strike_ETH_USDT")
```

### 主题结构

```
hummingbot/grid_strike_ETH_USDT/prediction/latest    # 最新预测
hummingbot/grid_strike_ETH_USDT/boll_band/update     # Boll带更新
hummingbot/grid_strike_ETH_USDT/position/current     # 当前位置
hummingbot/grid_strike_ETH_USDT/signal/changed       # 信号变化
hummingbot/grid_strike_ETH_USDT/prediction/stats     # 统计信息
hummingbot/grid_strike_ETH_USDT/status/heartbeat     # 心跳
hummingbot/grid_strike_ETH_USDT/status               # 状态
```

### 发布方法

```python
# 发布完整预测
self.mqtt_publisher.publish_prediction(result)

# 发布Boll带
self.mqtt_publisher.publish_boll_band({
    'boll_band': result['boll_band'],
    'timestamp': result['meta']['timestamp']
})

# 发布位置
self.mqtt_publisher.publish_position({
    'position': result['position'],
    'timestamp': result['meta']['timestamp']
})

# 发布信号变化
self.mqtt_publisher.publish_signal_change(
    old_signal=self.last_signal,
    new_signal=new_signal,
    confidence=confidence,
    timestamp=timestamp
)

# 发布心跳
self.mqtt_publisher.publish_heartbeat()
```

### 特点

✅ **优点**:
- 直接使用paho-mqtt，稳定可靠
- 连接持久，无频繁断开问题
- 完全控制发布内容和时机
- 专注于业务数据（预测结果）
- 易于调试和扩展

❌ **缺点**:
- 需要在策略代码中手动初始化
- 不自动发布系统日志和事件
- 每个策略需要单独配置

### 使用示例

```bash
# 订阅所有预测消息
mosquitto_sub -t "hummingbot/grid_strike_ETH_USDT/#"

# 只订阅最新预测
mosquitto_sub -t "hummingbot/grid_strike_ETH_USDT/prediction/latest"

# 只订阅信号变化
mosquitto_sub -t "hummingbot/grid_strike_ETH_USDT/signal/changed"
```

---

## Smart策略的MQTT使用

### 完整流程

```python
class SmartTradeGridStrike(ScriptStrategyBase):
    def __init__(self, connectors: Dict):
        super().__init__(connectors)
        
        # 1. 加载配置
        self._load_config()
        
        # 2. 初始化MQTT发布器
        self._initialize_mqtt_publisher()
        
        # 3. 初始化预测模块
        self._initialize_prediction_modules()
    
    def _initialize_mqtt_publisher(self):
        """初始化MQTT发布器"""
        mqtt_config = {
            'broker': self.mqtt_broker,
            'port': self.mqtt_port,
            'client_id': f'grid_strike_{self.trading_pair}',
            'base_topic': self.mqtt_base_topic,
            'qos': self.mqtt_qos,
            'retain': True
        }
        
        self.mqtt_publisher = MQTTPredictionPublisher(
            mqtt_config, 
            self.logger()
        )
        
        strategy_id = f"grid_strike_{self.trading_pair.replace('-', '_')}"
        self.mqtt_publisher.connect(strategy_id=strategy_id)
    
    async def _generate_and_publish_prediction(self):
        """生成预测并发布"""
        # 1. 拉取市场数据
        df = await self._fetch_market_data()
        
        # 2. 生成预测
        result = self.fractal_provider.generate_prediction_band_with_position(
            df=df,
            current_price=current_price,
            child_timeframe=self.child_timeframe,
            parent_timeframe=self.parent_timeframe
        )
        
        # 3. 发布到MQTT
        if self.mqtt_publisher:
            # 发布完整预测
            self.mqtt_publisher.publish_prediction(result)
            
            # 发布Boll带
            self.mqtt_publisher.publish_boll_band({
                'boll_band': result['boll_band'],
                'timestamp': result['meta']['timestamp']
            })
            
            # 发布位置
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
    
    def on_tick(self):
        """主循环"""
        current_time = self.current_timestamp
        
        # 定时更新预测
        if current_time - self.last_prediction_update >= self.prediction_update_interval:
            asyncio.create_task(self._generate_and_publish_prediction())
            self.last_prediction_update = current_time
            
            # 发布心跳
            if self.mqtt_publisher:
                self.mqtt_publisher.publish_heartbeat()
    
    def on_stop(self):
        """停止时清理"""
        if self.mqtt_publisher:
            self.mqtt_publisher.disconnect()
```

### 消息示例

**预测消息** (`prediction/latest`):
```json
{
  "hierarchical_signal": {
    "signal": "bullish",
    "confidence": 0.85,
    "reasoning": "..."
  },
  "boll_band": {
    "upper": [3250.5, 3255.2, ...],
    "middle": [3200.0, 3205.0, ...],
    "lower": [3150.5, 3155.8, ...],
    "time_axis_minutes": [0, 5, 10, ...]
  },
  "position": {
    "price": {
      "position_ratio": 0.65,
      "zone": "upper"
    }
  },
  "meta": {
    "timestamp": "2025-11-18T12:00:00",
    "market": {
      "exchange": "binance_perpetual",
      "trading_pair": "ETH-USDT",
      "current_price": 3225.5
    }
  }
}
```

**信号变化** (`signal/changed`):
```json
{
  "timestamp": "2025-11-18T12:00:00",
  "old_signal": "neutral",
  "new_signal": "bullish",
  "confidence": 0.85,
  "reason": "prediction_update"
}
```

**心跳** (`status/heartbeat`):
```json
{
  "timestamp": "2025-11-18T12:00:00",
  "status": "running",
  "connected": true
}
```

---

## 两种方式的关系

### 独立运行

两种MQTT方式**完全独立**，可以：

1. **只使用官方Bridge**:
   - 监控整个Hummingbot系统
   - 获取所有日志和交易事件
   - 远程控制策略

2. **只使用自定义Publisher**:
   - Smart策略发布预测数据
   - 不依赖官方Bridge
   - 更稳定可靠

3. **同时使用两者**:
   - 官方Bridge监控系统
   - 自定义Publisher发布预测
   - 两者互不干扰

### 主题命名空间

```
# 官方Bridge
hbot/{instance_id}/...

# 自定义Publisher
hummingbot/{strategy_id}/...
```

不同的命名空间，不会冲突。

---

## 推荐使用方式

### 场景1: 监控Hummingbot系统

**使用**: 官方MQTT Bridge

**配置**:
```yaml
# conf/conf_client.yml
mqtt_bridge:
  mqtt_autostart: false  # 暂时禁用（因为不稳定）
```

**替代方案**: 
- 直接读取日志文件
- 使用数据库查询
- 参考 `MQTT_ALTERNATIVES.md`

### 场景2: 发布策略预测数据

**使用**: 自定义MQTT Publisher ✅

**原因**:
- 稳定可靠
- 完全控制
- 专注业务数据

**示例**: Smart策略的实现

### 场景3: 同时需要两者

**配置**:
```yaml
# 禁用官方Bridge（因为不稳定）
mqtt_bridge:
  mqtt_autostart: false

# 在策略中使用自定义Publisher
# 通过其他方式获取系统日志（文件、数据库等）
```

---

## 总结

| 需求 | 推荐方案 | 原因 |
|------|---------|------|
| 监控系统日志 | 读取日志文件 | 官方Bridge不稳定 |
| 监控交易事件 | 数据库查询 | 更可靠 |
| 发布预测数据 | 自定义Publisher | 稳定、可控 |
| 远程控制 | 等待官方修复 | commlib-py问题 |

**Smart策略的选择**: ✅ 使用自定义MQTT Publisher

- 直接使用paho-mqtt
- 稳定可靠
- 专注于发布预测结果
- 不依赖有问题的commlib-py

---

## 相关文档

- [MQTT架构说明](./MQTT_ARCHITECTURE.md) - 官方Bridge详细说明
- [MQTT Bridge安装](./MQTT_BRIDGE_SETUP.md) - 官方Bridge配置
- [MQTT替代方案](./MQTT_ALTERNATIVES.md) - 获取数据的其他方式
- [Smart策略集成](./SMART_GRID_STRIKE_INTEGRATION.md) - Smart策略文档

---

## 更新日期

2025-11-18
