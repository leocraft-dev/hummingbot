# MQTT连接故障排除指南

## 问题描述

Hummingbot MQTT Gateway出现重连失败错误：
```
MQTT Gateway failed to reconnect: . Sleeping 10 seconds before retry.
```

## 根本原因

这是`commlib-py`库的已知问题。该库在MQTT连接管理上存在以下问题：

1. **快速连接/断开循环**: 客户端不断创建新连接然后立即断开
2. **连接超时**: 客户端在60秒keepalive后超时
3. **连接不稳定**: 连接建立后无法保持稳定状态

### Mosquitto日志显示的症状

```
New client connected from 127.0.0.1:xxxxx as auto-XXXXXXXX (p2, c1, k60)
Client auto-XXXXXXXX disconnected
Client auto-XXXXXXXX has exceeded timeout, disconnecting
```

客户端ID以`auto-`开头，每次连接都生成新的随机ID，表明连接没有正确维护。

## 当前状态

- ✅ Mosquitto broker正常运行
- ✅ 端口1883正常监听
- ✅ 基本MQTT pub/sub功能正常
- ❌ commlib-py客户端连接不稳定

## 解决方案

### 方案1: 降级commlib-py版本（推荐）

某些旧版本的commlib-py可能更稳定：

```bash
# 尝试降级到0.10.x版本
pip install commlib-py==0.10.5

# 或者尝试其他版本
pip install commlib-py==0.11.0
```

### 方案2: 修改Mosquitto配置增加容错性

编辑`/etc/mosquitto/conf.d/local.conf`：

```conf
# Local development configuration
listener 1883
allow_anonymous true

# 增加连接容错性
max_keepalive 0
persistent_client_expiration 1h
max_inflight_messages 100
max_queued_messages 10000

# 禁用持久化会话（对于频繁重连的客户端）
persistent_client_expiration 0
```

重启Mosquitto：
```bash
sudo systemctl restart mosquitto
```

### 方案3: 使用paho-mqtt直接实现（最稳定）

如果commlib-py问题持续，可以考虑直接使用paho-mqtt库重写MQTT Bridge：

```python
import paho.mqtt.client as mqtt

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print("Connected successfully")
        client.subscribe("hbot/#")
    else:
        print(f"Connection failed with code {rc}")

def on_message(client, userdata, msg):
    print(f"{msg.topic}: {msg.payload.decode()}")

client = mqtt.Client(client_id="hummingbot-stable", clean_session=False)
client.on_connect = on_connect
client.on_message = on_message
client.connect("localhost", 1883, 60)
client.loop_forever()
```

### 方案4: 禁用MQTT自动启动（临时方案）

如果MQTT功能不是必需的，可以暂时禁用：

编辑`conf/conf_client.yml`：
```yaml
mqtt_bridge:
  mqtt_autostart: false
```

## 验证步骤

### 1. 检查Mosquitto状态
```bash
sudo systemctl status mosquitto
```

### 2. 监控连接
```bash
# 实时查看Mosquitto日志
sudo tail -f /var/log/mosquitto/mosquitto.log

# 查看连接统计
watch -n 1 'sudo ss -tn | grep :1883 | wc -l'
```

### 3. 测试基本MQTT功能
```bash
# 终端1: 订阅
mosquitto_sub -h localhost -t "test/#" -v

# 终端2: 发布
mosquitto_pub -h localhost -t "test/topic" -m "Hello"
```

### 4. 检查Hummingbot日志
```bash
tail -f logs/hummingbot_logs.log | grep -i mqtt
```

## 已知的commlib-py问题

1. **版本0.11.5**: 
   - MQTT传输层连接不稳定
   - 频繁的ConnectionError异常
   - 无法维持长连接

2. **兼容性问题**:
   - Python 3.13可能存在兼容性问题
   - paho-mqtt版本冲突

## 监控脚本

创建监控脚本`monitor_mqtt_health.sh`：

```bash
#!/bin/bash

echo "MQTT Health Monitor"
echo "==================="
echo ""

# 检查Mosquitto服务
echo "1. Mosquitto Service Status:"
systemctl is-active mosquitto
echo ""

# 检查端口
echo "2. Port 1883 Status:"
sudo ss -tlnp | grep 1883
echo ""

# 统计连接数
echo "3. Active Connections:"
sudo ss -tn | grep :1883 | wc -l
echo ""

# 最近的连接活动
echo "4. Recent Connection Activity (last 10 lines):"
sudo tail -10 /var/log/mosquitto/mosquitto.log
echo ""

# 检查超时
echo "5. Timeout Count (last 100 lines):"
sudo tail -100 /var/log/mosquitto/mosquitto.log | grep -c "exceeded timeout"
echo ""

# 检查断开连接
echo "6. Disconnect Count (last 100 lines):"
sudo tail -100 /var/log/mosquitto/mosquitto.log | grep -c "disconnected"
```

使用方法：
```bash
chmod +x monitor_mqtt_health.sh
./monitor_mqtt_health.sh
```

## 替代方案

如果MQTT Bridge问题无法解决，可以考虑：

1. **使用REST API**: Hummingbot支持REST API接口
2. **使用WebSocket**: 实现WebSocket连接替代MQTT
3. **使用文件监控**: 监控日志文件获取事件
4. **使用数据库**: 直接查询Hummingbot的SQLite数据库

## 相关资源

- [commlib-py GitHub](https://github.com/robotics-4-all/commlib-py)
- [paho-mqtt文档](https://www.eclipse.org/paho/index.php?page=clients/python/docs/index.php)
- [Mosquitto文档](https://mosquitto.org/documentation/)
- [Hummingbot MQTT文档](./MQTT_BRIDGE_SETUP.md)

## 报告问题

如果问题持续，请收集以下信息报告：

1. commlib-py版本: `pip show commlib-py`
2. paho-mqtt版本: `pip show paho-mqtt`
3. Python版本: `python --version`
4. Mosquitto日志: `sudo tail -100 /var/log/mosquitto/mosquitto.log`
5. Hummingbot日志: `tail -100 logs/hummingbot_logs.log`

## 更新日期

2025-11-18
