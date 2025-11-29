# 智能网格交易策略 - 分形预测集成文档

## 概述

`smart_trade_grid_strike.py` 是一个集成了分形预测功能的智能网格交易策略。它在脚本层统一管理多个独立模块，实现了交易执行、预测生成和结果发布的完整流程。

## 架构设计

### 模块组成

```
smart_trade_grid_strike.py (脚本/编排层)
├── GridStrike Controller      (网格交易执行)
├── FractalSignalProvider      (分形预测生成)
├── DataFetcher                (市场数据获取)
└── MQTTPredictionPublisher    (预测结果发布)
```

### 设计原则

1. **脚本层统一管理** - 所有模块在脚本层初始化和协调
2. **模块独立解耦** - 各模块保持独立，单一职责
3. **配置灵活控制** - 通过配置文件控制功能开关
4. **内部直接通信** - 模块间直接调用，高效低延迟
5. **对外MQTT发布** - 预测结果通过MQTT对外发布

## 功能特性

### 1. 网格交易
- 基于 GridStrike Controller
- 支持多空双向网格
- 风险管理和订单控制

### 2. 分形预测
- 定时生成预测（默认10分钟）
- 跨时间尺度预测（1m → 5m）
- 生成预测Boll带和位置信息
- 计算信号和置信度

### 3. MQTT发布
- 实时发布预测结果
- 支持多个客户端订阅
- 提供多种topic订阅选项

## 配置说明

### 配置文件位置

`conf/scripts/smart_trade_grid_strike_config.yml`

### 配置项说明

```yaml
# 基础配置
exchange: binance_perpetual_testnet
order_amount: 0.001
bid_spread: 0.01
ask_spread: 0.01

# 预测配置
prediction:
  enabled: true                    # 是否启用预测
  update_interval: 600             # 更新间隔（秒）
  child_timeframe: "1m"            # 子级时间尺度
  parent_timeframe: "5m"           # 父级时间尺度
  fractal_config_path: "tools/fractal_learning/config.yml"
  max_history_size: 100            # 历史记录数量
  use_for_trading: false           # 是否用于交易决策
  min_confidence: 0.7              # 最小置信度

# MQTT配置
mqtt:
  enabled: true                    # 是否启用MQTT
  broker: "localhost"              # Broker地址
  port: 1883                       # 端口
  base_topic: "hummingbot"         # 基础topic
  qos: 1                           # QoS级别
```

## MQTT Topic 结构

### Topic 层级

```
hummingbot/
  └── {strategy_id}/
      ├── prediction/latest      # 最新完整预测
      ├── boll_band/update       # Boll带数据更新
      ├── position/current       # 当前位置信息
      ├── signal/changed         # 信号变化事件
      └── status/heartbeat       # 心跳消息
```

### 消息格式

#### 1. prediction/latest (完整预测)

```json
{
  "meta": {
    "mode": "conservative",
    "timestamp": "2025-11-18T05:00:00+08:00",
    "market": {
      "exchange": "binance_perpetual",
      "trading_pair": "ETH-USDT",
      "current_price": 3250.50
    }
  },
  "boll_band": {
    "time_axis_minutes": [0, 1, 2, ..., 60],
    "upper_trajectory": [3260, 3265, ...],
    "middle_trajectory": [3250, 3255, ...],
    "lower_trajectory": [3240, 3245, ...],
    "avg_band_width_pct": 0.015
  },
  "position": {
    "price": {
      "position_ratio": 0.35,
      "zone": "lower_middle",
      "distance_to_upper": 0.003,
      "distance_to_lower": 0.012
    },
    "time": {
      "total_length_minutes": 60,
      "effective_length_minutes": 45
    }
  },
  "hierarchical_signal": {
    "signal": "long",
    "direction": "up",
    "confidence": 0.85,
    "matches_found": 8
  }
}
```

#### 2. signal/changed (信号变化)

```json
{
  "timestamp": "2025-11-18T05:00:00+08:00",
  "old_signal": "neutral",
  "new_signal": "long",
  "confidence": 0.85,
  "reason": "prediction_update"
}
```

## 部署指南

### 前置要求

1. **Python依赖**
   ```bash
   pip install paho-mqtt
   ```

2. **MQTT Broker**
   ```bash
   # 使用Docker部署Mosquitto
   docker run -d \
     --name mqtt-broker \
     -p 1883:1883 \
     -p 9001:9001 \
     eclipse-mosquitto
   ```

3. **分形模式库**
   - 确保已运行 `fractal_pipeline.py` 生成历史模式库
   - 模式库位置: `tools/fractal_learning/data/`

### 启动步骤

1. **启动MQTT Broker**
   ```bash
   docker start mqtt-broker
   ```

2. **启动策略**
   ```bash
   python bin/hummingbot.py
   # 在Hummingbot中加载脚本
   start --script smart_trade_grid_strike.py
   ```

3. **查看状态**
   ```bash
   # 在Hummingbot中
   status
   ```

### 测试MQTT订阅

使用MQTT客户端测试订阅：

```bash
# 订阅所有消息
mosquitto_sub -h localhost -t "hummingbot/#" -v

# 订阅特定策略的预测
mosquitto_sub -h localhost -t "hummingbot/grid_strike_ETH_USDT/prediction/latest"

# 订阅信号变化
mosquitto_sub -h localhost -t "hummingbot/grid_strike_ETH_USDT/signal/changed"
```

## Web界面集成示例

### JavaScript订阅示例

```javascript
import mqtt from 'mqtt'

// 连接到MQTT broker
const client = mqtt.connect('ws://localhost:9001')

const strategyId = 'grid_strike_ETH_USDT'

// 订阅最新预测
client.subscribe(`hummingbot/${strategyId}/prediction/latest`)

// 接收消息
client.on('message', (topic, message) => {
  const data = JSON.parse(message.toString())
  
  if (topic.endsWith('/prediction/latest')) {
    // 更新预测显示
    updatePredictionUI(data)
    
    // 绘制Boll带图表
    drawBollBandChart(data.boll_band)
    
    // 显示当前位置
    showPosition(data.position)
  }
})
```

### Python订阅示例

```python
import paho.mqtt.client as mqtt
import json

def on_message(client, userdata, msg):
    data = json.loads(msg.payload)
    print(f"收到预测: {data['hierarchical_signal']}")

client = mqtt.Client()
client.on_message = on_message
client.connect("localhost", 1883)
client.subscribe("hummingbot/grid_strike_ETH_USDT/prediction/latest")
client.loop_forever()
```

## 故障排查

### 常见问题

1. **MQTT连接失败**
   - 检查broker是否运行: `docker ps | grep mqtt`
   - 检查端口是否开放: `netstat -an | grep 1883`
   - 查看日志: `docker logs mqtt-broker`

2. **预测生成失败**
   - 检查模式库是否存在: `ls tools/fractal_learning/data/`
   - 查看日志中的错误信息
   - 确认网络连接正常（数据拉取需要）

3. **模块导入失败**
   - 检查依赖是否安装: `pip list | grep paho-mqtt`
   - 确认文件路径正确
   - 查看Python路径: `sys.path`

### 日志查看

策略运行日志会显示：
- 模块初始化状态
- 预测生成过程
- MQTT连接状态
- 错误和警告信息

## 性能优化

### 建议配置

1. **预测更新间隔**
   - 短期交易: 300-600秒（5-10分钟）
   - 中期交易: 900-1800秒（15-30分钟）
   - 长期交易: 3600秒以上（1小时+）

2. **历史记录大小**
   - 内存充足: 100-200条
   - 内存受限: 50条

3. **MQTT QoS**
   - 实时性优先: QoS 0
   - 可靠性优先: QoS 1
   - 严格保证: QoS 2

## 扩展开发

### 添加自定义指标

在 `_generate_and_publish_prediction()` 方法中添加：

```python
# 计算自定义指标
custom_metric = calculate_custom_metric(result)

# 发布到MQTT
self.mqtt_publisher._publish('custom/metric', {
    'value': custom_metric,
    'timestamp': datetime.now().isoformat()
})
```

### 使用预测调整交易

在 `on_tick()` 方法中：

```python
if self.use_prediction_for_trading and self.latest_prediction:
    signal = self.latest_prediction['hierarchical_signal']['signal']
    confidence = self.latest_prediction['hierarchical_signal']['confidence']
    
    if confidence >= self.min_prediction_confidence:
        # 根据信号调整交易策略
        if signal == 'long':
            # 增加做多订单
            pass
        elif signal == 'short':
            # 增加做空订单
            pass
```

## 参考资料

- [分形学习系统文档](../tools/fractal_learning/README.md)
- [GridStrike Controller](../controllers/generic/grid_strike.py)
- [MQTT协议文档](https://mqtt.org/)
- [Mosquitto文档](https://mosquitto.org/documentation/)

## 更新日志

### v1.0.0 (2025-11-18)
- 初始版本
- 集成分形预测功能
- 实现MQTT发布
- 完整的状态展示

---

**维护者**: Hummingbot Team  
**最后更新**: 2025-11-18
