# Hummingbot MQTT 消息参考文档

本文档详细说明Hummingbot通过MQTT Bridge发布的所有消息类型和内容结构。

## MQTT 主题结构

所有消息都发布到以下主题结构：
```
{namespace}/{instance_id}/{message_type}
```

默认配置：
- **namespace**: `hbot` (可在配置中修改)
- **instance_id**: 机器人实例的唯一标识符
- **message_type**: 消息类型（见下文）

## 消息类型概览

### 1. 发布类消息 (Publish Messages)

| 主题后缀 | 消息类型 | 描述 |
|---------|---------|------|
| `/notify` | NotifyMessage | 通知消息 |
| `/status_updates` | StatusUpdateMessage | 状态更新 |
| `/events` | InternalEventMessage | 内部事件（交易事件） |
| `/log` | LogMessage | 日志消息 |
| `/hb` | Heartbeat | 心跳消息 |

### 2. 命令类消息 (RPC Commands)

| 主题后缀 | 消息类型 | 描述 |
|---------|---------|------|
| `/start` | StartCommandMessage | 启动策略 |
| `/stop` | StopCommandMessage | 停止策略 |
| `/config` | ConfigCommandMessage | 配置管理 |
| `/import` | ImportCommandMessage | 导入策略 |
| `/status` | StatusCommandMessage | 查询状态 |
| `/history` | HistoryCommandMessage | 查询历史 |
| `/balance/limit` | BalanceLimitCommandMessage | 余额限制 |
| `/balance/paper` | BalancePaperCommandMessage | 模拟交易余额 |

### 3. 外部事件 (External Events)

| 主题后缀 | 消息类型 | 描述 |
|---------|---------|------|
| `/external/event/*` | ExternalEventMessage | 外部事件订阅 |

---

## 详细消息结构

### 1. NotifyMessage (通知消息)

**主题**: `{namespace}/{instance_id}/notify`

**用途**: 发送通知消息给用户

**字段**:
```python
{
    "seq": int,           # 序列号 (可选)
    "timestamp": int,     # 时间戳 (可选)
    "msg": str           # 消息内容
}
```

**示例**:
```json
{
    "seq": 1,
    "timestamp": 1700000000,
    "msg": "Strategy started successfully"
}
```

---

### 2. StatusUpdateMessage (状态更新)

**主题**: `{namespace}/{instance_id}/status_updates`

**用途**: 发布机器人状态更新

**字段**:
```python
{
    "timestamp": int,     # 时间戳（毫秒）
    "type": str,         # 消息类型 ("hbapp" 或 "availability")
    "msg": str           # 状态消息
}
```

**消息类型**:
- `"hbapp"`: 应用程序状态消息
- `"availability"`: 可用性状态 ("online" 或 "offline")

**示例**:
```json
{
    "timestamp": 1700000000000,
    "type": "availability",
    "msg": "online"
}
```

---

### 3. InternalEventMessage (内部事件)

**主题**: `{namespace}/{instance_id}/events`

**用途**: 发布交易相关的内部事件

**字段**:
```python
{
    "timestamp": int,     # 事件时间戳
    "type": str,         # 事件类型
    "data": dict         # 事件数据
}
```

#### 支持的事件类型

##### 3.1 BuyOrderCreated (买单创建)
```json
{
    "timestamp": 1700000000,
    "type": "BuyOrderCreated",
    "data": {
        "timestamp": 1700000000.0,
        "type": "LIMIT",              // OrderType: LIMIT, MARKET, LIMIT_MAKER
        "trading_pair": "BTC-USDT",
        "amount": 0.001,              // Decimal转float
        "price": 50000.0,
        "order_id": "buy-BTC-USDT-1700000000",
        "creation_timestamp": 1700000000.0,
        "exchange_order_id": "12345",
        "leverage": 1,
        "position": "NIL"             // PositionAction: OPEN, CLOSE, NIL
    }
}
```

##### 3.2 SellOrderCreated (卖单创建)
```json
{
    "timestamp": 1700000000,
    "type": "SellOrderCreated",
    "data": {
        "timestamp": 1700000000.0,
        "type": "LIMIT",
        "trading_pair": "BTC-USDT",
        "amount": 0.001,
        "price": 51000.0,
        "order_id": "sell-BTC-USDT-1700000000",
        "creation_timestamp": 1700000000.0,
        "exchange_order_id": "12346",
        "leverage": 1,
        "position": "NIL"
    }
}
```

##### 3.3 OrderFilled (订单成交)
```json
{
    "timestamp": 1700000100,
    "type": "OrderFilled",
    "data": {
        "timestamp": 1700000100.0,
        "order_id": "buy-BTC-USDT-1700000000",
        "trading_pair": "BTC-USDT",
        "trade_type": "BUY",          // TradeType: BUY, SELL
        "order_type": "LIMIT",
        "price": 50000.0,
        "amount": 0.001,
        "trade_fee": {                // TradeFeeBase对象
            "percent": 0.001,
            "flat_fees": [
                {
                    "token": "USDT",
                    "amount": 0.05
                }
            ]
        },
        "exchange_trade_id": "trade-12345",
        "exchange_order_id": "12345",
        "leverage": 1,
        "position": "NIL"
    }
}
```

##### 3.4 BuyOrderCompleted (买单完成)
```json
{
    "timestamp": 1700000100,
    "type": "BuyOrderCompleted",
    "data": {
        "timestamp": 1700000100.0,
        "order_id": "buy-BTC-USDT-1700000000",
        "base_asset": "BTC",
        "quote_asset": "USDT",
        "base_asset_amount": 0.001,
        "quote_asset_amount": 50.0,
        "order_type": "LIMIT",
        "exchange_order_id": "12345"
    }
}
```

##### 3.5 SellOrderCompleted (卖单完成)
```json
{
    "timestamp": 1700000200,
    "type": "SellOrderCompleted",
    "data": {
        "timestamp": 1700000200.0,
        "order_id": "sell-BTC-USDT-1700000000",
        "base_asset": "BTC",
        "quote_asset": "USDT",
        "base_asset_amount": 0.001,
        "quote_asset_amount": 51.0,
        "order_type": "LIMIT",
        "exchange_order_id": "12346"
    }
}
```

##### 3.6 OrderCancelled (订单取消)
```json
{
    "timestamp": 1700000150,
    "type": "OrderCancelled",
    "data": {
        "timestamp": 1700000150.0,
        "order_id": "buy-BTC-USDT-1700000000",
        "exchange_order_id": "12345"
    }
}
```

##### 3.7 OrderExpired (订单过期)
```json
{
    "timestamp": 1700000300,
    "type": "OrderExpired",
    "data": {
        "timestamp": 1700000300.0,
        "order_id": "buy-BTC-USDT-1700000000"
    }
}
```

##### 3.8 OrderFailure (订单失败)
```json
{
    "timestamp": 1700000050,
    "type": "OrderFailure",
    "data": {
        "timestamp": 1700000050.0,
        "order_id": "buy-BTC-USDT-1700000000",
        "order_type": "LIMIT",
        "error_message": "Insufficient balance",
        "error_type": "InsufficientFunds"
    }
}
```

##### 3.9 FundingPaymentCompleted (资金费用完成)
```json
{
    "timestamp": 1700000000,
    "type": "FundingPaymentCompleted",
    "data": {
        "timestamp": 1700000000.0,
        "market": "binance",
        "trading_pair": "BTC-USDT",
        "amount": -0.5,              // 负数表示支付，正数表示收到
        "funding_rate": 0.0001
    }
}
```

##### 3.10 Range Position Events (流动性池事件)

**RangePositionLiquidityAdded** (添加流动性):
```json
{
    "timestamp": 1700000000,
    "type": "RangePositionLiquidityAdded",
    "data": {
        "timestamp": 1700000000.0,
        "order_id": "lp-add-1700000000",
        "exchange_order_id": "lp-12345",
        "trading_pair": "ETH-USDC",
        "lower_price": 1800.0,
        "upper_price": 2200.0,
        "amount": 1.0,
        "fee_tier": "0.3%",
        "creation_timestamp": 1700000000.0,
        "trade_fee": {...},
        "token_id": 12345
    }
}
```

**RangePositionLiquidityRemoved** (移除流动性):
```json
{
    "timestamp": 1700100000,
    "type": "RangePositionLiquidityRemoved",
    "data": {
        "timestamp": 1700100000.0,
        "order_id": "lp-remove-1700100000",
        "exchange_order_id": "lp-12345",
        "trading_pair": "ETH-USDC",
        "token_id": "12345",
        "trade_fee": {...},
        "creation_timestamp": 1700100000.0
    }
}
```

---

### 4. LogMessage (日志消息)

**主题**: `{namespace}/{instance_id}/log`

**用途**: 发布应用程序日志

**字段**:
```python
{
    "timestamp": float,   # 时间戳
    "msg": str,          # 日志消息
    "level_no": int,     # 日志级别编号 (10=DEBUG, 20=INFO, 30=WARNING, 40=ERROR, 50=CRITICAL)
    "level_name": str,   # 日志级别名称
    "logger_name": str   # 日志记录器名称
}
```

**示例**:
```json
{
    "timestamp": 1700000000.123,
    "msg": "Strategy initialized successfully",
    "level_no": 20,
    "level_name": "INFO",
    "logger_name": "hummingbot.strategy.pure_market_making"
}
```

---

### 5. ExternalEventMessage (外部事件)

**主题**: `{namespace}/{instance_id}/external/event/{event_name}`

**用途**: 接收外部系统发送的事件

**字段**:
```python
{
    "timestamp": int,     # 时间戳
    "sequence": int,      # 序列号
    "type": str,         # 事件类型
    "data": dict         # 事件数据（自定义）
}
```

**示例**:
```json
{
    "timestamp": 1700000000,
    "sequence": 1,
    "type": "price_alert",
    "data": {
        "symbol": "BTC-USDT",
        "price": 50000.0,
        "alert_type": "above_threshold"
    }
}
```

---

## 命令消息 (RPC)

### 6. StartCommandMessage (启动命令)

**主题**: `{namespace}/{instance_id}/start`

**请求**:
```json
{
    "log_level": "INFO",           // 可选: DEBUG, INFO, WARNING, ERROR
    "script": "script_name",       // 可选: 脚本名称
    "conf": "config_name",         // 可选: 配置名称
    "is_quickstart": false,        // 可选: 是否快速启动
    "async_backend": true          // 可选: 是否异步执行
}
```

**响应**:
```json
{
    "status": 200,                 // 200=成功, 400=错误
    "msg": "Strategy started"      // 状态消息
}
```

---

### 7. StopCommandMessage (停止命令)

**主题**: `{namespace}/{instance_id}/stop`

**请求**:
```json
{
    "skip_order_cancellation": false,  // 是否跳过订单取消
    "async_backend": true
}
```

**响应**:
```json
{
    "status": 200,
    "msg": "Strategy stopped"
}
```

---

### 8. ConfigCommandMessage (配置命令)

**主题**: `{namespace}/{instance_id}/config`

**请求**:
```json
{
    "params": [                    // 参数列表（可选）
        ["key1", "value1"],
        ["key2", "value2"]
    ]
}
```

**响应**:
```json
{
    "status": 200,
    "msg": "",
    "changes": [                   // 已更改的参数
        ["key1", "value1"]
    ],
    "config": {                    // 完整配置
        "client": {...},
        "strategy": {...}
    }
}
```

---

### 9. StatusCommandMessage (状态命令)

**主题**: `{namespace}/{instance_id}/status`

**请求**:
```json
{
    "async_backend": true
}
```

**响应**:
```json
{
    "status": 200,
    "msg": "Strategy status information...",
    "data": "..."                  // 状态数据
}
```

---

### 10. HistoryCommandMessage (历史命令)

**主题**: `{namespace}/{instance_id}/history`

**请求**:
```json
{
    "days": 7.0,                   // 查询天数
    "verbose": false,              // 详细模式
    "precision": 2,                // 精度
    "async_backend": true
}
```

**响应**:
```json
{
    "status": 200,
    "msg": "",
    "trades": [                    // 交易历史
        {
            "timestamp": 1700000000,
            "trading_pair": "BTC-USDT",
            "side": "BUY",
            "price": 50000.0,
            "amount": 0.001,
            "fee": 0.05
        }
    ]
}
```

---

## 数据类型说明

### OrderType (订单类型)
- `LIMIT`: 限价单
- `MARKET`: 市价单
- `LIMIT_MAKER`: 只做Maker限价单

### TradeType (交易类型)
- `BUY`: 买入
- `SELL`: 卖出

### PositionAction (持仓操作)
- `OPEN`: 开仓
- `CLOSE`: 平仓
- `NIL`: 无操作

### PositionSide (持仓方向)
- `LONG`: 多头
- `SHORT`: 空头

### TradeFeeBase (交易费用)
```python
{
    "percent": float,              # 百分比费用
    "flat_fees": [                 # 固定费用列表
        {
            "token": str,          # 代币符号
            "amount": float        # 金额
        }
    ]
}
```

---

## 使用示例

### 订阅所有事件
```bash
mosquitto_sub -h localhost -t "hbot/#" -v
```

### 订阅特定实例的事件
```bash
mosquitto_sub -h localhost -t "hbot/{instance_id}/events" -v
```

### 订阅通知消息
```bash
mosquitto_sub -h localhost -t "hbot/{instance_id}/notify" -v
```

### 发送启动命令
```bash
mosquitto_pub -h localhost -t "hbot/{instance_id}/start" \
  -m '{"log_level":"INFO","async_backend":true}'
```

---

## 注意事项

1. **时间戳格式**: 
   - `timestamp` (int): Unix时间戳（秒）
   - `timestamp` (float): Unix时间戳（秒，带小数）
   - 状态更新的timestamp是毫秒

2. **Decimal类型**: 所有Decimal类型在MQTT消息中都转换为float

3. **可选字段**: 标记为"可选"的字段可能不存在于消息中

4. **事件顺序**: 
   - OrderCreated → OrderFilled → OrderCompleted
   - OrderCreated → OrderCancelled
   - OrderCreated → OrderExpired

5. **错误处理**: 命令响应的status字段：
   - 200: 成功
   - 400: 错误（查看msg字段获取详情）

---

---

## 分形预测消息 (Fractal Prediction Messages)

### 11. 分形预测消息

**主题**: `{namespace}/{strategy_id}/prediction/latest`

**用途**: 发布分形预测结果，包含预测Boll带、位置信息和信号

**字段**:
```python
{
    "meta": {
        "timestamp": str,              # ISO格式时间戳
        "mode": str,                   # 构建模式: "conservative" 或 "greedy"
        "validity": bool,              # 预测是否有效
        "base_confidence": float,      # 基础置信度 (0-1)
        "timeframes": {
            "child": str,              # 子级时间尺度 (如 "1m")
            "parent": str              # 父级时间尺度 (如 "5m")
        }
    },
    "boll_band": {
        "upper_trajectory": [float],   # 上轨价格序列
        "middle_trajectory": [float],  # 中轨价格序列
        "lower_trajectory": [float],   # 下轨价格序列
        "time_axis_minutes": [float],  # 时间轴（分钟，负数=历史，0=当前，正数=预测）
        "is_prediction": [bool],       # 每个点的预测标识（False=历史，True=预测）
        "prediction_start_index": int, # 预测开始的索引位置
        "historical_length": int,      # 历史数据点数
        "prediction_length": int,      # 预测数据点数
        "band_width_series": [float],  # 带宽序列（绝对值）
        "band_width_pct_series": [float], # 带宽百分比序列
        "avg_band_width_pct": float,   # 平均带宽百分比
        "confidence_series": [float],  # 置信度序列（随时间衰减）
        "mapping_info": {
            "method": str,             # 映射方法
            "mode": str,               # 构建模式
            "target_ratio": float,     # 目标预测比例
            "time_step_minutes": float, # 时间步长（分钟）
            "total_minutes": float,    # 总时长（分钟）
            "current_price": float,    # 当前价格
            "equivalent_starts": [float], # 等效起点列表
            "avg_equivalent_start": float # 平均等效起点
        }
    },
    "position": {
        "time": {
            "current_index": int,      # 当前时刻在序列中的索引
            "total_length_minutes": int, # 总长度（分钟）
            "effective_length_minutes": int, # 有效预测长度（分钟）
            "historical_length_minutes": int, # 历史长度（分钟）
            "prediction_length_minutes": int  # 预测长度（分钟）
        },
        "price": {
            "current_price": float,    # 当前价格
            "position_ratio": float,   # 在带中的位置比例 (0-1)
            "zone": str,              # 区域: "lower", "lower_middle", "middle", "upper_middle", "upper"
            "alert": str,             # 警告: "above_band", "below_band" 或 null
            "distances": {
                "to_middle_pct": float, # 到中轨的距离百分比
                "to_upper_pct": float,  # 到上轨的距离百分比
                "to_lower_pct": float   # 到下轨的距离百分比
            },
            "band_start": {
                "upper": float,        # 当前时刻上轨价格
                "middle": float,       # 当前时刻中轨价格
                "lower": float         # 当前时刻下轨价格
            }
        }
    },
    "hierarchical_signal": {
        "signal": str,                 # 交易信号: "long", "short", "neutral"
        "direction": str,              # 预测方向: "up", "down", "neutral"
        "confidence": float,           # 置信度 (0-1)
        "matches_found": int,          # 找到的匹配数量
        "sample_size": int,            # 样本数量
        "direction_votes": {           # 方向投票分布
            "up": float,
            "down": float,
            "neutral": float
        },
        "child_signal": str,           # 子级信号
        "parent_signal": str,          # 父级信号
        "agreement": bool,             # 子级和父级是否一致
        "strength": str                # 信号强度: "strong", "moderate", "weak"
    },
    "prediction_band": {
        "child": {
            "upper": float,            # 子级时间尺度上轨
            "lower": float,            # 子级时间尺度下轨
            "confidence": float        # 子级置信度
        },
        "parent": {
            "upper": float,            # 父级时间尺度上轨
            "lower": float,            # 父级时间尺度下轨
            "confidence": float        # 父级置信度
        },
        "combined": {
            "upper": float,            # 综合上轨（最大值）
            "lower": float,            # 综合下轨（最小值）
            "confidence": float        # 综合置信度
        }
    },
    "pattern_matches": {
        "child": {
            "count": int,              # 子级匹配数量
            "avg_similarity": float,   # 平均相似度
            "top_pattern": {
                "id": str,             # 最佳匹配ID
                "similarity": float,   # 相似度
                "outcome": str         # 历史结果
            }
        },
        "parent": {
            "count": int,              # 父级匹配数量
            "avg_similarity": float,   # 平均相似度
            "top_pattern": {
                "id": str,             # 最佳匹配ID
                "similarity": float,   # 相似度
                "outcome": str         # 历史结果
            }
        }
    },
    "pattern_details": {
        "child_patterns": [
            {
                "unit_id": str,        # 单元ID
                "similarity": float,   # 相似度 (0-1)
                "quality_score": float, # 质量分数 (0-1)
                "timeframe": str,      # 时间尺度 (如 "1m")
                "timestamp": str,      # 时间戳
                "window_size": int,    # 窗口大小
                "normalized_sequence": [float], # 归一化价格序列
                "shape_features": {    # 形态特征
                    "slope": float,    # 斜率
                    "volatility": float, # 波动率
                    "curvature": float,  # 曲率
                    "num_peaks": int,    # 峰值数量
                    "num_troughs": int,  # 谷值数量
                    "symmetry": float,   # 对称性
                    "momentum": float    # 动量
                },
                "fractal_indicators": { # 分形指标
                    "hurst_dfa": float,  # Hurst指数(DFA)
                    "hurst_rs": float    # Hurst指数(R/S)
                },
                "technical_indicators": { # 技术指标
                    "rsi": float,        # RSI指标
                    "macd_hist": float,  # MACD柱状图
                    "bb_position": float # 布林带位置
                },
                "outcome": {           # 历史结果
                    "direction": str,  # 方向: "up", "down", "neutral"
                    "return": float,   # 收益率
                    "confidence": float # 置信度
                }
            }
            // ... Top-5 child patterns
        ],
        "parent_patterns": [
            {
                "unit_id": str,        # 单元ID
                "weight": float,       # 权重 (0-1)
                "quality_score": float, # 质量分数 (0-1)
                "timeframe": str,      # 时间尺度 (如 "5m")
                "timestamp": str,      # 时间戳
                "window_size": int,    # 窗口大小
                "normalized_sequence": [float], # 归一化价格序列
                "shape_features": {    # 形态特征（同上）
                    "slope": float,
                    "volatility": float,
                    "curvature": float,
                    "num_peaks": int,
                    "num_troughs": int,
                    "symmetry": float,
                    "momentum": float
                },
                "child_position": {    # Child在Parent中的位置
                    "relative_position": float, # Child中点在Parent中的相对位置 (0-1，基于时间)
                    "overlap_ratio": float,     # 重叠比例 (0-1)
                    "child_center_index": int,  # Child中点在Parent归一化序列中的索引位置
                    "child_start_index": int,   # Child起始索引（估算值）
                    "child_end_index": int,     # Child结束索引（估算值）
                    "estimated_child_length": int # 估算的Child窗口长度
                },
                "outcome": {           # 历史结果
                    "direction": str,
                    "return": float,
                    "confidence": float
                }
            }
            // ... Top-5 parent patterns
        ],
        "mappings": [
            {
                "child_id": str,       # Child单元ID
                "parent_id": str,      # Parent单元ID
                "child_similarity": float, # Child相似度
                "parent_weight": float,    # Parent权重
                "overlap_ratio": float,    # 重叠比例
                "relative_position": float # 相对位置
            }
            // ... Top-5 mappings
        ]
    }
}
```

**示例**:
```json
{
    "meta": {
        "timestamp": "2025-11-23T04:00:00",
        "mode": "conservative",
        "validity": true,
        "base_confidence": 0.75,
        "timeframes": {
            "child": "1m",
            "parent": "5m"
        }
    },
    "boll_band": {
        "upper_trajectory": [2445.2, 2446.8, 2448.5, 2450.2, 2452.0],
        "middle_trajectory": [2440.0, 2441.5, 2443.0, 2444.5, 2446.0],
        "lower_trajectory": [2434.8, 2436.2, 2437.5, 2438.8, 2440.0],
        "time_axis_minutes": [-30, -25, -20, -15, -10, -5, 0, 5, 10, 15, 20],
        "is_prediction": [false, false, false, false, false, false, false, true, true, true, true],
        "prediction_start_index": 7,
        "historical_length": 7,
        "prediction_length": 4,
        "band_width_series": [10.4, 10.6, 11.0, 11.4, 12.0],
        "band_width_pct_series": [0.0043, 0.0043, 0.0045, 0.0047, 0.0049],
        "avg_band_width_pct": 0.0045,
        "confidence_series": [0.75, 0.73, 0.71, 0.69, 0.67],
        "mapping_info": {
            "method": "normalized_time_scale",
            "mode": "conservative",
            "target_ratio": 0.65,
            "time_step_minutes": 5.2,
            "total_minutes": 65.4,
            "current_price": 2440.0,
            "equivalent_starts": [2435.2, 2436.8, 2434.5],
            "avg_equivalent_start": 2435.5
        }
    },
    "position": {
        "time": {
            "current_index": 7,
            "total_length_minutes": 55,
            "effective_length_minutes": 45,
            "historical_length_minutes": 35,
            "prediction_length_minutes": 20
        },
        "price": {
            "current_price": 2440.0,
            "position_ratio": 0.52,
            "zone": "middle",
            "alert": null,
            "distances": {
                "to_middle_pct": 0.0,
                "to_upper_pct": 0.0042,
                "to_lower_pct": 0.0021
            },
            "band_start": {
                "upper": 2450.2,
                "middle": 2440.0,
                "lower": 2434.8
            }
        }
    },
    "hierarchical_signal": {
        "signal": "long",
        "direction": "up",
        "confidence": 0.78,
        "matches_found": 5,
        "sample_size": 5,
        "direction_votes": {
            "up": 0.65,
            "down": 0.25,
            "neutral": 0.10
        },
        "child_signal": "up",
        "parent_signal": "up",
        "agreement": true,
        "strength": "moderate"
    },
    "prediction_band": {
        "child": {
            "upper": 2450.2,
            "lower": 2434.8,
            "confidence": 0.78
        },
        "parent": {
            "upper": 2455.0,
            "lower": 2430.0,
            "confidence": 0.70
        },
        "combined": {
            "upper": 2455.0,
            "lower": 2430.0,
            "confidence": 0.78
        }
    },
    "pattern_matches": {
        "child": {
            "count": 5,
            "avg_similarity": 0.85,
            "top_pattern": {
                "id": "unit_abc123",
                "similarity": 0.92,
                "outcome": "up"
            }
        },
        "parent": {
            "count": 5,
            "avg_similarity": 0.82,
            "top_pattern": {
                "id": "unit_def456",
                "similarity": 0.88,
                "outcome": "up"
            }
        }
    }
}
```

### 12. Boll带更新消息

**主题**: `{namespace}/{strategy_id}/boll_band/update`

**用途**: 单独发布Boll带数据，便于图表订阅

**字段**:
```python
{
    "boll_band": {
        # 与上面 prediction/latest 中的 boll_band 字段相同
    },
    "timestamp": str  # ISO格式时间戳
}
```

### 13. 位置更新消息

**主题**: `{namespace}/{strategy_id}/position/current`

**用途**: 单独发布当前位置信息

**字段**:
```python
{
    "position": {
        # 与上面 prediction/latest 中的 position 字段相同
    },
    "timestamp": str  # ISO格式时间戳
}
```

### 14. 信号变化消息

**主题**: `{namespace}/{strategy_id}/signal/changed`

**用途**: 当交易信号发生变化时发布事件

**字段**:
```python
{
    "timestamp": str,      # ISO格式时间戳
    "old_signal": str,     # 旧信号: "long", "short", "neutral"
    "new_signal": str,     # 新信号: "long", "short", "neutral"
    "confidence": float,   # 新信号置信度 (0-1)
    "reason": str          # 变化原因: "prediction_update"
}
```

**示例**:
```json
{
    "timestamp": "2025-11-23T04:05:00",
    "old_signal": "neutral",
    "new_signal": "long",
    "confidence": 0.78,
    "reason": "prediction_update"
}
```

### 15. 心跳消息

**主题**: `{namespace}/{strategy_id}/status/heartbeat`

**用途**: 定期发布心跳，表明策略运行正常

**字段**:
```python
{
    "timestamp": str,      # ISO格式时间戳
    "status": str,         # 状态: "running"
    "connected": bool      # MQTT连接状态
}
```

**示例**:
```json
{
    "timestamp": "2025-11-23T04:00:00",
    "status": "running",
    "connected": true
}
```

---

## 分形预测数据说明

### Boll带时间轴解释

`time_axis_minutes` 字段使用以下约定：
- **负数**: 表示历史时间（如 -30 表示30分钟前）
- **0**: 表示当前时刻
- **正数**: 表示未来预测时间（如 5 表示5分钟后）

### 历史与预测标识

使用 `is_prediction` 数组标识每个数据点：
- `false`: 历史数据点（实际发生的价格）
- `true`: 预测数据点（基于分形模式预测的价格）

使用 `prediction_start_index` 快速定位预测开始位置。

### 使用示例

#### 订阅分形预测
```bash
mosquitto_sub -h localhost -t "hummingbot/fractal_ETH_USDT/prediction/latest" -v
```

#### 订阅Boll带更新
```bash
mosquitto_sub -h localhost -t "hummingbot/fractal_ETH_USDT/boll_band/update" -v
```

#### 订阅信号变化
```bash
mosquitto_sub -h localhost -t "hummingbot/fractal_ETH_USDT/signal/changed" -v
```

#### 订阅所有分形预测消息
```bash
mosquitto_sub -h localhost -t "hummingbot/fractal_ETH_USDT/#" -v
```

---

## 更新日期

2025-11-23
