# Hummingbot MQTT 架构完整说明

## 架构概览

```
┌─────────────────────────────────────────────────────────────────┐
│                      Hummingbot 应用程序                          │
│                                                                  │
│  ┌────────────────────────────────────────────────────────┐    │
│  │              MQTT Gateway (MQTTGateway)                │    │
│  │          位置: hummingbot/remote_iface/mqtt.py         │    │
│  │                                                         │    │
│  │  ┌──────────────┐  ┌──────────────┐  ┌─────────────┐ │    │
│  │  │MQTTNotifier  │  │MQTTCommands  │  │MQTTLogHandler│ │    │
│  │  │(通知发布)     │  │(命令接收)     │  │(日志发布)    │ │    │
│  │  └──────────────┘  └──────────────┘  └─────────────┘ │    │
│  │                                                         │    │
│  │  ┌──────────────────────┐  ┌──────────────────────┐  │    │
│  │  │MQTTMarketEventFwd    │  │MQTTStatusUpdates     │  │    │
│  │  │(交易事件转发)         │  │(状态更新发布)         │  │    │
│  │  └──────────────────────┘  └──────────────────────┘  │    │
│  │                                                         │    │
│  │  ┌──────────────────────┐                             │    │
│  │  │MQTTExternalEvents    │                             │    │
│  │  │(外部事件订阅)         │                             │    │
│  │  └──────────────────────┘                             │    │
│  └─────────────────────┬───────────────────────────────┘    │
│                        │                                      │
│                        │ commlib-py (MQTT传输层)              │
│                        │ 使用 paho-mqtt 作为底层客户端         │
└────────────────────────┼──────────────────────────────────────┘
                         │
                         ↓
              ┌──────────────────────┐
              │  Mosquitto Broker    │
              │  (MQTT消息代理)       │
              │  端口: 1883          │
              └──────────────────────┘
                         │
                         ↓
              ┌──────────────────────┐
              │  外部订阅者/发布者    │
              │  - Dashboard         │
              │  - 监控系统          │
              │  - 其他应用          │
              └──────────────────────┘
```

---

## 核心组件说明

### 1. MQTTGateway (主网关)

**文件**: `hummingbot/remote_iface/mqtt.py`

**职责**:
- 管理所有MQTT组件的生命周期
- 维护与Mosquitto broker的连接
- 健康监控和自动重连

**配置**: `conf/conf_client.yml` 中的 `mqtt_bridge` 部分

```yaml
mqtt_bridge:
  mqtt_host: localhost        # MQTT broker地址
  mqtt_port: 1883            # MQTT broker端口
  mqtt_username: ''          # 用户名（可选）
  mqtt_password: ''          # 密码（可选）
  mqtt_namespace: hbot       # 主题命名空间
  mqtt_ssl: false            # 是否使用SSL
  mqtt_logger: true          # 是否启用日志发布
  mqtt_notifier: true        # 是否启用通知
  mqtt_commands: true        # 是否启用命令接收
  mqtt_events: true          # 是否启用事件发布
  mqtt_external_events: true # 是否启用外部事件
  mqtt_autostart: false      # 是否自动启动
```

---

### 2. MQTTNotifier (通知发布器)

**主题**: `{namespace}/{instance_id}/notify`

**功能**: 发布系统通知消息

**消息格式**:
```json
{
  "seq": 1,
  "timestamp": 1700000000,
  "msg": "Strategy started successfully"
}
```

---

### 3. MQTTCommands (命令接收器)

**主题**: 
- `{namespace}/{instance_id}/start` - 启动策略
- `{namespace}/{instance_id}/stop` - 停止策略
- `{namespace}/{instance_id}/config` - 配置管理
- `{namespace}/{instance_id}/import` - 导入策略
- `{namespace}/{instance_id}/status` - 查询状态
- `{namespace}/{instance_id}/history` - 查询历史
- `{namespace}/{instance_id}/balance/limit` - 余额限制
- `{namespace}/{instance_id}/balance/paper` - 模拟余额

**功能**: 接收并执行远程命令（RPC模式）

---

### 4. MQTTLogHandler (日志发布器)

**主题**: `{namespace}/{instance_id}/log`

**功能**: 发布应用程序日志

**配置**: `conf/hummingbot_logs.yml`

**关键配置项**:
```yaml
loggers:
  hummingbot.strategy:
    level: NETWORK
    handlers: [console, file_handler]
    mqtt: true    # ← 控制是否通过MQTT发送日志
    
  hummingbot.connector:
    level: NETWORK
    handlers: [console, file_handler]
    mqtt: true
    
  hummingbot.client:
    level: NETWORK
    handlers: [console, file_handler]
    mqtt: true
    
root:
  level: INFO
  handlers: [console, file_handler]
  mqtt: true      # ← root logger的MQTT开关
```

**消息格式**:
```json
{
  "timestamp": 1700000000.123,
  "msg": "Order filled successfully",
  "level_no": 20,
  "level_name": "INFO",
  "logger_name": "hummingbot.strategy.pure_market_making"
}
```

**如何控制日志发布**:
1. 编辑 `conf/hummingbot_logs.yml`
2. 设置特定logger的 `mqtt: true` 或 `mqtt: false`
3. 重启Hummingbot生效

---

### 5. MQTTMarketEventForwarder (交易事件转发器)

**主题**: `{namespace}/{instance_id}/events`

**功能**: 转发所有交易相关事件

**支持的事件类型**:
- BuyOrderCreated / SellOrderCreated
- OrderFilled
- BuyOrderCompleted / SellOrderCompleted
- OrderCancelled / OrderExpired / OrderFailure
- FundingPaymentCompleted
- RangePosition相关事件

**消息格式**:
```json
{
  "timestamp": 1700000000,
  "type": "OrderFilled",
  "data": {
    "order_id": "buy-BTC-USDT-1700000000",
    "trading_pair": "BTC-USDT",
    "price": 50000.0,
    "amount": 0.001,
    ...
  }
}
```

---

### 6. MQTTStatusUpdates (状态更新发布器)

**主题**: `{namespace}/{instance_id}/status_updates`

**功能**: 发布机器人状态更新

**消息类型**:
- `availability`: 在线/离线状态
- `hbapp`: 应用程序状态消息

**消息格式**:
```json
{
  "timestamp": 1700000000000,
  "type": "availability",
  "msg": "online"
}
```

---

### 7. MQTTExternalEvents (外部事件订阅器)

**主题**: `{namespace}/{instance_id}/external/event/*`

**功能**: 订阅并处理外部系统发送的事件

**使用场景**:
- 接收价格预警
- 接收交易信号
- 接收系统控制命令

---

## 主题命名规范

### 完整主题格式
```
{namespace}/{instance_id}/{message_type}
```

### 示例
```
hbot/98b5fdfe9255dfe34940f510542f21e7325b3896/notify
hbot/98b5fdfe9255dfe34940f510542f21e7325b3896/events
hbot/98b5fdfe9255dfe34940f510542f21e7325b3896/log
```

### 通配符订阅
```bash
# 订阅所有消息
mosquitto_sub -t "hbot/#"

# 订阅特定实例的所有消息
mosquitto_sub -t "hbot/98b5fdfe9255dfe34940f510542f21e7325b3896/#"

# 订阅所有实例的事件
mosquitto_sub -t "hbot/+/events"
```

---

## 配置文件说明

### 1. conf/conf_client.yml

**用途**: 主配置文件，包含MQTT Bridge的所有配置

**关键部分**:
```yaml
mqtt_bridge:
  mqtt_host: localhost          # Broker地址
  mqtt_port: 1883              # Broker端口
  mqtt_namespace: hbot         # 主题前缀
  mqtt_autostart: false        # 是否自动启动
  mqtt_logger: true            # 是否启用日志发布
  mqtt_notifier: true          # 是否启用通知
  mqtt_commands: true          # 是否启用命令
  mqtt_events: true            # 是否启用事件
  mqtt_external_events: true   # 是否启用外部事件
```

### 2. conf/hummingbot_logs.yml

**用途**: 日志配置文件，控制哪些日志通过MQTT发送

**关键配置**:
```yaml
loggers:
  hummingbot.strategy:
    mqtt: true    # 策略日志发送到MQTT
  hummingbot.connector:
    mqtt: true    # 交易所连接器日志发送到MQTT
  hummingbot.client:
    mqtt: true    # 客户端日志发送到MQTT
  hummingbot.core.event.event_reporter:
    mqtt: false   # 事件报告不发送到MQTT
```

**注意**: 
- `mqtt: true` 表示该logger的日志会通过MQTT发布
- `mqtt: false` 表示该logger的日志不会通过MQTT发布
- 这个配置独立于 `mqtt_logger` 开关

---

## 数据流向

### 发布流向 (Hummingbot → MQTT → 订阅者)

```
Hummingbot内部事件
    ↓
MQTTGateway组件
    ↓
commlib-py (MQTT传输层)
    ↓
paho-mqtt客户端
    ↓
Mosquitto Broker
    ↓
外部订阅者 (Dashboard, 监控系统等)
```

### 订阅流向 (发布者 → MQTT → Hummingbot)

```
外部发布者
    ↓
Mosquitto Broker
    ↓
paho-mqtt客户端
    ↓
commlib-py (MQTT传输层)
    ↓
MQTTExternalEvents
    ↓
Hummingbot内部处理
```

---

## 技术栈

### MQTT相关库

1. **commlib-py** (0.10.5)
   - 作用: MQTT传输层封装
   - 问题: 连接不稳定，频繁断开重连
   - 位置: Hummingbot的MQTT Bridge实现

2. **paho-mqtt** (1.6.1)
   - 作用: 底层MQTT客户端
   - 状态: 稳定可靠
   - 位置: commlib-py的依赖

3. **Mosquitto** (2.0.18)
   - 作用: MQTT消息代理
   - 状态: 稳定运行
   - 端口: 1883

---

## 当前已知问题

### commlib-py连接不稳定

**症状**:
- 客户端频繁连接/断开
- 60秒后连接超时
- 无法维持长连接
- 日志显示: "MQTT Gateway failed to reconnect"

**Mosquitto日志特征**:
```
New client connected from 127.0.0.1:xxxxx as auto-XXXXXXXX (p2, c1, k60)
Client auto-XXXXXXXX disconnected
Client auto-XXXXXXXX has exceeded timeout, disconnecting
```

**临时解决方案**:
1. 禁用MQTT自动启动: `mqtt_autostart: false`
2. 使用替代方案获取数据（见 `MQTT_ALTERNATIVES.md`）

---

## 使用示例

### 1. 启用MQTT Bridge

```yaml
# conf/conf_client.yml
mqtt_bridge:
  mqtt_autostart: true
```

### 2. 配置日志发布

```yaml
# conf/hummingbot_logs.yml
loggers:
  hummingbot.strategy:
    mqtt: true    # 启用策略日志MQTT发布
```

### 3. 订阅消息

```bash
# 订阅所有消息
mosquitto_sub -h localhost -t "hbot/#" -v

# 只订阅交易事件
mosquitto_sub -h localhost -t "hbot/+/events" -v

# 只订阅日志
mosquitto_sub -h localhost -t "hbot/+/log" -v
```

### 4. 发送命令

```bash
# 启动策略
mosquitto_pub -h localhost \
  -t "hbot/98b5fdfe9255dfe34940f510542f21e7325b3896/start" \
  -m '{"log_level":"INFO","async_backend":true}'
```

---

## 性能考虑

### 消息频率

- **日志消息**: 高频（取决于日志级别和活动）
- **交易事件**: 中频（取决于交易活动）
- **状态更新**: 低频（状态变化时）
- **通知消息**: 低频（特定事件触发）

### 带宽使用

- 典型日志消息: ~200-500 bytes
- 交易事件消息: ~500-1000 bytes
- 状态更新消息: ~100-200 bytes

### 建议

1. **生产环境**: 
   - 设置合适的日志级别（WARNING或ERROR）
   - 选择性启用logger的MQTT发布
   - 考虑使用QoS 0（最多一次）

2. **开发环境**:
   - 可以启用所有日志
   - 使用QoS 1（至少一次）确保消息送达

---

## 安全考虑

### 当前配置（开发环境）

- ✅ 匿名连接（无认证）
- ✅ 本地访问（localhost）
- ❌ 无SSL/TLS加密
- ❌ 无访问控制

### 生产环境建议

1. **启用认证**:
```yaml
mqtt_bridge:
  mqtt_username: "hummingbot_user"
  mqtt_password: "secure_password"
```

2. **启用SSL/TLS**:
```yaml
mqtt_bridge:
  mqtt_ssl: true
  mqtt_port: 8883  # SSL端口
```

3. **配置Mosquitto ACL**:
```conf
# /etc/mosquitto/conf.d/acl.conf
user hummingbot_user
topic readwrite hbot/#
```

4. **防火墙规则**:
```bash
# 只允许本地访问
sudo ufw allow from 127.0.0.1 to any port 1883
```

---

## 故障排除

### 问题: MQTT Gateway无法连接

**检查清单**:
1. ✅ Mosquitto服务运行: `systemctl status mosquitto`
2. ✅ 端口监听: `ss -tlnp | grep 1883`
3. ✅ 配置正确: 检查 `conf/conf_client.yml`
4. ✅ 网络连通: `telnet localhost 1883`

### 问题: 日志没有通过MQTT发送

**检查清单**:
1. ✅ `mqtt_logger: true` 在 `conf/conf_client.yml`
2. ✅ `mqtt: true` 在对应logger的 `conf/hummingbot_logs.yml`
3. ✅ MQTT Gateway已启动
4. ✅ 订阅了正确的主题

### 问题: commlib-py连接不稳定

**解决方案**:
- 参考 `MQTT_CONNECTION_TROUBLESHOOTING.md`
- 使用替代方案: `MQTT_ALTERNATIVES.md`

---

## 相关文档

- [MQTT Bridge安装配置](./MQTT_BRIDGE_SETUP.md)
- [MQTT消息格式参考](./MQTT_MESSAGE_REFERENCE.md)
- [连接故障排除](./MQTT_CONNECTION_TROUBLESHOOTING.md)
- [MQTT替代方案](./MQTT_ALTERNATIVES.md)

---

## 更新日期

2025-11-18
