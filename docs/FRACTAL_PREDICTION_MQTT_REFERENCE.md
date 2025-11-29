# 分形预测 MQTT 消息参考文档

本文档详细说明分形预测控制器（Fractal Prediction Publisher）通过MQTT发布的所有消息类型和数据结构。

**重要**: 本文档基于实际代码结构编写，确保与代码实现完全一致。

## 概述

分形预测控制器使用MQTT协议发布实时预测数据，供外部系统（如Dashboard、交易策略等）订阅使用。

## MQTT 主题结构

所有消息都发布到以下主题结构：
```
{base_topic}/{strategy_id}/{message_type}
```

默认配置：
- **base_topic**: `hummingbot` (可在配置中修改)
- **strategy_id**: `fractal_{trading_pair}` (例如: `fractal_ETH_USDT`)
- **message_type**: 消息类型（见下文）

### 示例主题
```
hummingbot/fractal_ETH_USDT/prediction/latest
hummingbot/fractal_ETH_USDT/boll_band/update
hummingbot/fractal_ETH_USDT/position/current
hummingbot/fractal_ETH_USDT/signal/changed
hummingbot/fractal_ETH_USDT/status/heartbeat
hummingbot/fractal_ETH_USDT/status
```

---

## 消息类型

### 1. 完整预测结果 (Prediction Latest)

**主题**: `{base_topic}/{strategy_id}/prediction/latest`

**QoS**: 1  
**Retain**: true (保留最新消息)

**用途**: 发布完整的预测结果，包含所有预测信息

**发布频率**: 每次预测更新时（默认10分钟）

**消息结构**:
```json
{
  "hierarchical_signal": {
    "signal": "long",              // 信号类型: "long", "short", "neutral"
    "direction": "up",             // 预测方向: "up", "down", "neutral"
    "confidence": 0.755,           // 置信度 (0-1)
    "matches_found": 5,            // 找到的匹配数量
    "sample_size": 5,              // 有outcome的样本数量
    "direction_votes": {           // 方向投票详情（归一化后）
      "up": 0.85,
      "down": 0.10,
      "neutral": 0.05
    },
    "child_signal": "up",          // 子时间框架信号（基于1m单元outcome）
    "parent_signal": "up",         // 父时间框架信号（当前与child_signal相同）
    "agreement": true,             // 子父信号是否一致
    "strength": "strong"           // 信号强度: "weak", "moderate", "strong"
  },
  
  "boll_band": {
    "upper_trajectory": [3280.50, 3285.00, ...],     // 上轨轨迹数组
    "middle_trajectory": [3250.00, 3252.00, ...],    // 中轨轨迹数组
    "lower_trajectory": [3220.50, 3222.00, ...],     // 下轨轨迹数组
    "time_axis_minutes": [0, 5, 10, ...],            // 时间轴（分钟）
    "band_width_series": [60.00, 63.00, ...],        // 带宽序列
    "band_width_pct_series": [0.024, 0.025, ...],    // 带宽百分比序列
    "avg_band_width_pct": 0.024,                     // 平均带宽百分比
    "confidence_series": [0.755, 0.750, ...],        // 置信度衰减序列
    "mapping_info": {
      "method": "normalized_time_scale",
      "mode": "conservative",
      "target_ratio": 0.45,
      "time_step_minutes": 5.0,
      "total_minutes": 150.0,
      "current_price": 3250.50,
      "equivalent_starts": [3245.00, 3248.00, ...],
      "avg_equivalent_start": 3246.50
    }
  },
  
  "position": {
    "time": {
      "current_index": 0,
      "total_length_minutes": 150,
      "effective_length_minutes": 120
    },
    "price": {
      "current_price": 3250.50,
      "position_ratio": 0.452,
      "zone": "middle",
      "alert": null,
      "distances": {
        "to_middle_pct": 0.0002,
        "to_upper_pct": 0.0092,
        "to_lower_pct": 0.0093
      },
      "band_start": {
        "upper": 3280.50,
        "middle": 3250.00,
        "lower": 3220.50
      }
    }
  },
  
  "prediction_band": {
    "child": {
      "upper": 3275.00,
      "lower": 3225.00,
      "confidence": 0.80
    },
    "parent": {
      "upper": 3300.00,
      "lower": 3200.00,
      "confidence": 0.75
    },
    "combined": {
      "upper": 3285.00,
      "lower": 3215.00,
      "confidence": 0.755
    }
  },
  
  "pattern_matches": {
    "child": {
      "count": 5,
      "avg_similarity": 0.85,
      "top_pattern": {
        "id": "pattern_12345",
        "similarity": 0.92,
        "outcome": "up"
      }
    },
    "parent": {
      "count": 5,
      "avg_similarity": 0.85,
      "top_pattern": {
        "id": "pattern_12345",
        "similarity": 0.92,
        "outcome": "up"
      }
    }
  },
  
  "meta": {
    "timestamp": "2025-11-18T15:00:00.123456",
    "mode": "conservative",
    "validity": true,
    "base_confidence": 0.755,
    "controller": "fractal_prediction_publisher",
    "version": "1.0",
    "market": {
      "exchange": "binance_perpetual",
      "trading_pair": "ETH-USDT",
      "current_price": 3250.50
    },
    "timeframes": {
      "child": "1m",
      "parent": "5m"
    }
  },
  
  "config": {
    "mode": "conservative",
    "filtering": {
      "time_distribution_threshold": 0.30,
      "min_prediction_space_ratio": 0.10,
      "min_topk_after_filter": 5
    },
    "band_construction": {
      "use_weighted_percentile": true,
      "percentile_upper": 0.95,
      "percentile_lower": 0.05
    },
    "confidence": {
      "decay_rate": 0.02,
      "min_confidence_threshold": 0.50
    },
    "position": {
      "zone_thresholds": [0.2, 0.4, 0.6, 0.8]
    }
  }
}
```

**字段说明**:

#### hierarchical_signal
- `signal`: 交易信号 ("long", "short", "neutral")
- `direction`: 预测方向 ("up", "down", "neutral")，**基于Top-5相似1m单元的outcome计算**
- `confidence`: 综合置信度 (0-1)，计算公式：`direction_confidence * (sample_size / 5.0)`
- `matches_found`: 找到的相似1m单元数量
- `sample_size`: 有历史outcome的样本数量（≤ matches_found）
- `direction_votes`: 方向投票详情（归一化后的权重分布）
  - `up`: 上涨方向的归一化权重
  - `down`: 下跌方向的归一化权重
  - `neutral`: 中性方向的归一化权重
- `child_signal`: 子时间框架的预测方向（基于1m单元outcome）
- `parent_signal`: 父时间框架的预测方向（当前实现中与child_signal相同）
- `agreement`: 子父时间框架信号是否一致（当前始终为true）
- `strength`: 信号强度 ("weak" < 0.6, "moderate" 0.6-0.8, "strong" >= 0.8)

**重要说明**：
- 预测方向和置信度**完全基于Top-5相似1m单元的历史outcome**
- 使用相似度作为权重进行加权投票
- 5m父单元仅用于构建Boll带轨迹，不参与方向预测
- 这确保了与`test_signal_provider`的预测逻辑100%一致

#### boll_band
- `upper_trajectory`: 上轨价格序列（数组）
- `middle_trajectory`: 中轨价格序列（数组）
- `lower_trajectory`: 下轨价格序列（数组）
- `time_axis_minutes`: 时间轴，单位分钟（数组）
- `band_width_series`: 带宽序列（上轨-下轨）
- `band_width_pct_series`: 带宽百分比序列（带宽/中轨）
- `avg_band_width_pct`: 平均带宽百分比
- `confidence_series`: 置信度随时间衰减的序列
- `mapping_info`: 价格映射信息
  - `method`: 映射方法
  - `mode`: 构建模式 ("conservative" 或 "greedy")
  - `target_ratio`: 目标预测比例
  - `time_step_minutes`: 时间步长（分钟）
  - `total_minutes`: 总预测时长（分钟）
  - `current_price`: 当前价格
  - `equivalent_starts`: 等效起点价格列表
  - `avg_equivalent_start`: 平均等效起点

#### position
- `time`: 时间维度信息
  - `current_index`: 当前时间索引（通常为0）
  - `total_length_minutes`: 总预测长度（分钟）
  - `effective_length_minutes`: 有效预测长度（置信度>阈值）
- `price`: 价格维度信息
  - `current_price`: 当前市场价格
  - `position_ratio`: 价格在带内的相对位置 (0-1)
  - `zone`: 价格所在区域 ("lower", "lower_middle", "middle", "upper_middle", "upper")
  - `alert`: 异常警报 ("above_band", "below_band", null)
  - `distances`: 到各轨道的距离（百分比）
    - `to_middle_pct`: 到中轨的距离百分比
    - `to_upper_pct`: 到上轨的距离百分比
    - `to_lower_pct`: 到下轨的距离百分比
  - `band_start`: 起始时刻的带值
    - `upper`: 上轨起始值
    - `middle`: 中轨起始值
    - `lower`: 下轨起始值

#### prediction_band
简化的预测带信息，用于快速访问：
- `child`: 子时间框架预测
  - `upper`: 预测上界
  - `lower`: 预测下界
  - `confidence`: 置信度
- `parent`: 父时间框架预测
  - `upper`: 预测上界
  - `lower`: 预测下界
  - `confidence`: 置信度
- `combined`: 综合预测
  - `upper`: 综合上界
  - `lower`: 综合下界
  - `confidence`: 综合置信度

#### pattern_matches
匹配的历史模式信息：
- `child`: 子时间框架匹配
  - `count`: 匹配数量
  - `avg_similarity`: 平均相似度
  - `top_pattern`: 最佳匹配模式
    - `id`: 模式ID
    - `similarity`: 相似度
    - `outcome`: 历史结果方向
- `parent`: 父时间框架匹配（结构同child）

#### meta
元数据信息：
- `timestamp`: ISO 8601格式时间戳
- `mode`: 构建模式 ("conservative" 或 "greedy")
- `validity`: 预测是否有效
- `base_confidence`: 基础置信度
- `controller`: 控制器名称
- `version`: 版本号
- `market`: 市场信息
  - `exchange`: 交易所
  - `trading_pair`: 交易对
  - `current_price`: 当前价格
- `timeframes`: 时间框架
  - `child`: 子时间框架
  - `parent`: 父时间框架

#### config
预测带构建配置（用于调试和复现）

---

### 2. Boll带更新 (Boll Band Update)

**主题**: `{base_topic}/{strategy_id}/boll_band/update`

**QoS**: 1  
**Retain**: true

**用途**: 单独发布Boll带数据，便于图表组件订阅

**发布频率**: 每次预测更新时

**消息结构**:
```json
{
  "boll_band": {
    "upper_trajectory": [3280.50, 3285.00, ...],
    "middle_trajectory": [3250.00, 3252.00, ...],
    "lower_trajectory": [3220.50, 3222.00, ...],
    "time_axis_minutes": [0, 5, 10, ...],
    "band_width_series": [60.00, 63.00, ...],
    "band_width_pct_series": [0.024, 0.025, ...],
    "avg_band_width_pct": 0.024,
    "confidence_series": [0.755, 0.750, ...],
    "mapping_info": { ... }
  },
  "timestamp": "2025-11-18T15:00:00.123456"
}
```

---

### 3. 位置信息 (Position Current)

**主题**: `{base_topic}/{strategy_id}/position/current`

**QoS**: 1  
**Retain**: true

**用途**: 发布当前价格在Boll带中的位置信息

**发布频率**: 每次预测更新时

**消息结构**:
```json
{
  "position": {
    "time": {
      "current_index": 0,
      "total_length_minutes": 150,
      "effective_length_minutes": 120
    },
    "price": {
      "current_price": 3250.50,
      "position_ratio": 0.452,
      "zone": "middle",
      "alert": null,
      "distances": {
        "to_middle_pct": 0.0002,
        "to_upper_pct": 0.0092,
        "to_lower_pct": 0.0093
      },
      "band_start": {
        "upper": 3280.50,
        "middle": 3250.00,
        "lower": 3220.50
      }
    }
  },
  "timestamp": "2025-11-18T15:00:00.123456"
}
```

---

### 4. 信号变化事件 (Signal Changed)

**主题**: `{base_topic}/{strategy_id}/signal/changed`

**QoS**: 1  
**Retain**: false (不保留，只发送事件)

**用途**: 当预测信号发生变化时发送事件通知

**发布频率**: 仅在信号变化时

**消息结构**:
```json
{
  "timestamp": "2025-11-18T15:00:00.123456",
  "old_signal": "neutral",
  "new_signal": "long",
  "confidence": 0.755,
  "reason": "prediction_update"
}
```

---

### 5. 心跳消息 (Heartbeat)

**主题**: `{base_topic}/{strategy_id}/status/heartbeat`

**QoS**: 1  
**Retain**: false

**用途**: 定期发送心跳，表明控制器正在运行

**发布频率**: 每5秒一次（独立心跳机制）

**消息结构**:
```json
{
  "timestamp": "2025-11-18T15:00:00.123456",
  "status": "running",
  "connected": true
}
```

---

### 6. 状态消息 (Status)

**主题**: `{base_topic}/{strategy_id}/status`

**QoS**: 1  
**Retain**: true

**用途**: 发布控制器的在线/离线状态

**发布频率**: 
- 连接时发送 "online"
- 断开时发送 "offline"

**消息结构**:
```json
{
  "timestamp": "2025-11-18T15:00:00.123456",
  "status": "online",
  "strategy_id": "fractal_ETH_USDT"
}
```

---

## 订阅示例

### 订阅所有消息
```bash
mosquitto_sub -h localhost -t 'hummingbot/fractal_ETH_USDT/#' -v
```

### 订阅完整预测
```bash
mosquitto_sub -h localhost -t 'hummingbot/fractal_ETH_USDT/prediction/latest' -v
```

### 订阅信号变化
```bash
mosquitto_sub -h localhost -t 'hummingbot/fractal_ETH_USDT/signal/changed' -v
```

### 订阅Boll带数据
```bash
mosquitto_sub -h localhost -t 'hummingbot/fractal_ETH_USDT/boll_band/update' -v
```

### 订阅心跳
```bash
mosquitto_sub -h localhost -t 'hummingbot/fractal_ETH_USDT/status/heartbeat' -v
```

---

## 客户端集成示例

### Python 客户端

```python
import paho.mqtt.client as mqtt
import json

def on_connect(client, userdata, flags, rc):
    print(f"Connected with result code {rc}")
    client.subscribe("hummingbot/fractal_ETH_USDT/#")

def on_message(client, userdata, msg):
    topic = msg.topic
    payload = json.loads(msg.payload.decode())
    
    if topic.endswith('/prediction/latest'):
        # 处理完整预测
        signal = payload['hierarchical_signal']['signal']
        confidence = payload['hierarchical_signal']['confidence']
        print(f"预测信号: {signal}, 置信度: {confidence:.2%}")
        
        # 访问Boll带轨迹
        upper = payload['boll_band']['upper_trajectory']
        middle = payload['boll_band']['middle_trajectory']
        lower = payload['boll_band']['lower_trajectory']
        
    elif topic.endswith('/signal/changed'):
        # 处理信号变化
        old = payload['old_signal']
        new = payload['new_signal']
        print(f"信号变化: {old} → {new}")

client = mqtt.Client()
client.on_connect = on_connect
client.on_message = on_message

client.connect("localhost", 1883, 60)
client.loop_forever()
```

### JavaScript/TypeScript 客户端

```typescript
import mqtt from 'mqtt';

const client = mqtt.connect('mqtt://localhost:1883');

client.on('connect', () => {
  console.log('Connected to MQTT broker');
  client.subscribe('hummingbot/fractal_ETH_USDT/#');
});

client.on('message', (topic: string, message: Buffer) => {
  const payload = JSON.parse(message.toString());
  
  if (topic.endsWith('/prediction/latest')) {
    const { signal, confidence } = payload.hierarchical_signal;
    console.log(`预测信号: ${signal}, 置信度: ${(confidence * 100).toFixed(2)}%`);
    
    // 访问Boll带轨迹
    const { upper_trajectory, middle_trajectory, lower_trajectory } = payload.boll_band;
  }
  
  if (topic.endsWith('/signal/changed')) {
    const { old_signal, new_signal } = payload;
    console.log(`信号变化: ${old_signal} → ${new_signal}`);
  }
});
```

---

## 数据类型说明

### 信号类型 (Signal)
- `"long"`: 看涨/做多信号
- `"short"`: 看跌/做空信号
- `"neutral"`: 中性/观望信号

### 方向类型 (Direction)
- `"up"`: 上涨
- `"down"`: 下跌
- `"neutral"`: 中性

### 信号强度 (Strength)
- `"weak"`: 弱信号 (confidence < 0.6)
- `"moderate"`: 中等信号 (0.6 ≤ confidence < 0.8)
- `"strong"`: 强信号 (confidence ≥ 0.8)

### 价格区域 (Zone)
- `"lower"`: 下部区域 (position_ratio < 0.2)
- `"lower_middle"`: 中下区域 (0.2 ≤ position_ratio < 0.4)
- `"middle"`: 中部区域 (0.4 ≤ position_ratio < 0.6)
- `"upper_middle"`: 中上区域 (0.6 ≤ position_ratio < 0.8)
- `"upper"`: 上部区域 (position_ratio ≥ 0.8)

### 时间戳格式
所有时间戳使用 ISO 8601 格式：
```
2025-11-18T15:00:00.123456
```

---

## 使用场景

### 1. 实时监控Dashboard
订阅 `prediction/latest` 和 `boll_band/update` 显示实时预测和图表

### 2. 自动交易策略
订阅 `signal/changed` 触发交易决策

### 3. 警报系统
订阅 `signal/changed` 发送通知

### 4. 数据分析
订阅所有消息记录历史数据进行回测分析

### 5. 多策略协调
多个策略订阅同一预测源，共享预测结果

---

## 配置说明

### 控制器配置 (conf/controllers/fractal_prediction_eth.yml)

```yaml
# MQTT配置
mqtt_enabled: true
mqtt_broker: "localhost"
mqtt_port: 1883
mqtt_username: ""  # 可选
mqtt_password: ""  # 可选
mqtt_base_topic: "hummingbot"
mqtt_qos: 1  # 0, 1, 或 2

# 预测配置
prediction_enabled: true
prediction_update_interval: 600  # 秒（10分钟）
child_timeframe: "1m"
parent_timeframe: "5m"
```

### QoS 级别说明
- **QoS 0**: 最多一次（可能丢失）
- **QoS 1**: 至少一次（推荐，保证送达）
- **QoS 2**: 恰好一次（最可靠但最慢）

---

## 故障排查

### 1. 没有收到消息

检查：
```bash
# 1. 确认MQTT broker运行
sudo systemctl status mosquitto

# 2. 确认控制器已启动
grep "初始化分形预测" logs/logs_*.log

# 3. 确认MQTT已连接
grep "MQTT: 连接成功" logs/logs_*.log

# 4. 测试订阅
mosquitto_sub -h localhost -t 'hummingbot/#' -v
```

### 2. 消息格式错误

所有消息都是 JSON 格式，使用 UTF-8 编码。如果解析失败，检查：
- JSON 格式是否正确
- 字符编码是否为 UTF-8
- 是否有特殊字符

### 3. 连接断开

检查日志：
```bash
grep "MQTT" logs/logs_*.log | tail -20
```

常见原因：
- Broker 重启
- 网络问题
- 认证失败

---

## 预测逻辑说明

### 核心流程（与test_signal_provider 100%一致）

1. **提取当前1m单元**
   - 使用与历史学习相同的pan_matrix方法
   - 提取最新的有效分形单元

2. **搜索相似1m单元**
   - 在历史1m库中搜索相似模式
   - 使用Validator计算复合相似度
   - 选择Top-K最相似的单元

3. **基于Top-5计算预测**（关键步骤）
   ```python
   # 过滤有outcome的单元
   units_with_outcomes = [p for p in top_5 if p.get('outcome') is not None]
   
   # 使用相似度加权投票
   for pattern in units_with_outcomes:
       direction = pattern['outcome']['direction']  # 使用1m单元的outcome
       similarity = pattern['similarity']
       direction_votes[direction] += similarity
   
   # 归一化并计算置信度
   predicted_direction = max(direction_votes)
   confidence = direction_confidence * (sample_size / 5.0)
   ```

4. **查找5m父单元**
   - 通过嵌套索引查找对应的5m父单元
   - 使用1m单元的相似度作为权重

5. **构建Boll带**
   - 使用5m父单元的价格序列
   - 映射到当前价格水平
   - 构建上/中/下轨轨迹

### 数据来源对照表

| 字段 | 数据来源 | 说明 |
|------|---------|------|
| `hierarchical_signal.direction` | **1m单元outcome** | 预测方向 |
| `hierarchical_signal.confidence` | **1m单元相似度** | 加权置信度 |
| `hierarchical_signal.direction_votes` | **1m单元outcome** | 投票分布 |
| `boll_band.*_trajectory` | **5m父单元价格序列** | Boll带轨迹 |
| `pattern_matches.child` | **1m单元** | 匹配统计 |
| `pattern_matches.parent` | **5m父单元** | 父单元统计 |

### 与test_signal_provider的一致性

`fractal_prediction_eth` 的预测逻辑与 `test_signal_provider` **100%一致**：

- ✅ 相同的1m单元提取方法
- ✅ 相同的相似度计算（pattern_matcher）
- ✅ 相同的Top-5预测逻辑（_calculate_top5_prediction）
- ✅ 相同的父单元查找方法（_find_parent_units_for_matches）
- ✅ 预测方向和置信度完全基于1m单元outcome

唯一区别：
- `test_signal_provider`: 仅用于测试和验证
- `fractal_prediction_eth`: 额外构建Boll带并通过MQTT发布

## 更新日志

### 2025-11-18 v2.0
- **重大更新**: 预测逻辑改为100%基于1m单元outcome
- 添加 `sample_size` 和 `direction_votes` 字段
- 明确数据来源和计算逻辑
- 确保与test_signal_provider完全一致
- 更新所有字段说明和示例

### 2025-11-18 v1.0
- 初始版本
- 支持完整预测、Boll带、位置、信号变化、心跳消息

---

## 相关文档

- [MQTT Bridge Setup](MQTT_BRIDGE_SETUP.md) - MQTT 桥接设置
- [MQTT Architecture](MQTT_ARCHITECTURE.md) - MQTT 架构说明
- [MQTT Message Reference](MQTT_MESSAGE_REFERENCE.md) - 通用 MQTT 消息参考
- [Fractal Prediction Controller Integration](FRACTAL_PREDICTION_CONTROLLER_INTEGRATION.md) - 控制器集成指南

---

## 代码参考

本文档基于以下代码文件：
- `controllers/directional_trading/fractal_modular/prediction_band_builder.py` - Boll带构建
- `controllers/directional_trading/fractal_modular/fractal_signal_provider.py` - 信号生成
- `controllers/custom/fractal_prediction_publisher.py` - MQTT发布
