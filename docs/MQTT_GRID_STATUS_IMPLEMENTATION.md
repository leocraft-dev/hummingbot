# MQTT网格状态发布实现文档

## 概述

本文档描述了为 `AdaptiveBollGridController` 添加的MQTT实时状态发布功能。

## 功能特性

### 1. 发布内容

- **持仓信息**：数量、开仓价、当前价、未实现盈亏
- **挂单信息**：开仓单、平仓单列表
- **网格参数**：方向、范围、层数、TP/SL
- **Phase信息**：索引、状态、进度、置信度
- **执行器信息**：活跃执行器列表

### 2. MQTT主题

```
grid_status/{exchange}/{trading_pair}/{controller_id}
```

示例：
```
grid_status/binance_perpetual_testnet/ETH-USDT/adaptive_boll_grid_controller_eth
```

### 3. 消息格式

```json
{
  "timestamp": "2025-11-24T09:16:40.000Z",
  "controller_id": "adaptive_boll_grid_controller_eth",
  "exchange": "binance_perpetual_testnet",
  "trading_pair": "ETH-USDT",
  "position": {
    "side": "LONG",
    "amount": 1.716,
    "entry_price": 2789.35,
    "current_price": 2787.37,
    "unrealized_pnl": {
      "usdt": -3.40,
      "percent": -0.12
    },
    "leverage": 10
  },
  "orders": {
    "open": [...],
    "close": [...],
    "total_count": 9
  },
  "grid": {
    "direction": "SYMMETRIC",
    "bounds": {...},
    "levels": 7,
    "tp_sl": {...}
  },
  "phase": {
    "index": 0,
    "status": "EXECUTING",
    "progress_pct": 11.56
  }
}
```

## 配置

### 启用/禁用MQTT发布

在配置文件中添加：

```yaml
# conf/controllers/adaptive_boll_grid_controller_eth.yml

mqtt_config:
  enabled: true                    # 启用MQTT发布
  publish_interval: 30             # 发布间隔（秒）
  topic_prefix: "grid_status"      # 主题前缀
```

## 发布时机

1. 创建新GridExecutor时
2. 定期更新（默认30秒）
3. Phase转换时
4. 紧急止损时

## 使用示例

### Python订阅

```python
import paho.mqtt.client as mqtt
import json

def on_message(client, userdata, msg):
    status = json.loads(msg.payload.decode())
    print(f"Position: {status['position']['amount']} @ {status['position']['entry_price']}")
    print(f"PnL: {status['position']['unrealized_pnl']['usdt']} USDT")

client = mqtt.Client()
client.on_message = on_message
client.connect("localhost", 1883)
client.subscribe("grid_status/#")
client.loop_forever()
```

### JavaScript/Node.js订阅

```javascript
const mqtt = require('mqtt');
const client = mqtt.connect('mqtt://localhost:1883');

client.subscribe('grid_status/#');

client.on('message', (topic, message) => {
  const status = JSON.parse(message.toString());
  console.log('Grid Status:', status);
});
```

## 实现文件

- 主实现：`controllers/custom/adaptive_boll_grid_controller.py`
- 配置文件：`conf/controllers/adaptive_boll_grid_controller_eth.yml`

## 版本历史

- v1.0.0 (2025-11-24): 初始实现
  - 基础MQTT发布功能
  - 配置开关
  - 定期发布机制
