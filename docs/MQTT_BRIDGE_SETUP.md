# MQTT Bridge 配置指南

## 概述

本文档说明如何在Hummingbot中配置和使用MQTT Bridge。MQTT Bridge允许Hummingbot通过MQTT协议与外部系统进行通信。

## 安装步骤

### 1. 安装Mosquitto MQTT Broker

在Ubuntu/Debian系统上：

```bash
sudo apt update
sudo apt install -y mosquitto mosquitto-clients
```

### 2. 配置Mosquitto

创建配置文件 `/etc/mosquitto/conf.d/local.conf`：

```conf
# Mosquitto configuration for local development
# Allow anonymous connections (no authentication required)
listener 1883
allow_anonymous true

# Enable protocol version 3.1.1 and 5.0
protocol mqtt

# Logging
log_type error
log_type warning
log_type notice
log_type information

# Connection settings
max_connections -1
```

### 3. 重启Mosquitto服务

```bash
sudo systemctl restart mosquitto
sudo systemctl status mosquitto
```

### 4. 测试MQTT连接

在一个终端中订阅主题：
```bash
mosquitto_sub -h localhost -t test/topic
```

在另一个终端中发布消息：
```bash
mosquitto_pub -h localhost -t test/topic -m "Hello MQTT"
```

## Hummingbot MQTT Bridge 配置

### 配置文件位置

配置文件：`conf/conf_client.yml`

### MQTT Bridge 配置参数

```yaml
mqtt_bridge:
  mqtt_host: localhost          # MQTT服务器地址
  mqtt_port: 1883               # MQTT端口
  mqtt_username: ''             # 用户名（可选）
  mqtt_password: ''             # 密码（可选）
  mqtt_namespace: hbot          # 命名空间
  mqtt_ssl: false               # 是否启用SSL
  mqtt_logger: true             # 日志记录
  mqtt_notifier: true           # 通知功能
  mqtt_commands: true           # 命令功能
  mqtt_events: true             # 事件功能
  mqtt_external_events: true    # 外部事件
  mqtt_autostart: true          # 自动启动
```

### 配置说明

- **mqtt_host**: MQTT broker的主机地址（默认：localhost）
- **mqtt_port**: MQTT broker的端口（默认：1883）
- **mqtt_username**: 连接MQTT broker的用户名（可选）
- **mqtt_password**: 连接MQTT broker的密码（可选）
- **mqtt_namespace**: MQTT主题的命名空间前缀（默认：hbot）
- **mqtt_ssl**: 是否使用SSL/TLS加密连接（默认：false）
- **mqtt_logger**: 是否启用MQTT日志记录（默认：true）
- **mqtt_notifier**: 是否启用MQTT通知功能（默认：true）
- **mqtt_commands**: 是否启用通过MQTT接收命令（默认：true）
- **mqtt_events**: 是否启用MQTT事件发布（默认：true）
- **mqtt_external_events**: 是否启用外部MQTT事件（默认：true）
- **mqtt_autostart**: 是否在Hummingbot启动时自动连接MQTT（默认：false）

## 使用MQTT Bridge

### 在Hummingbot中使用命令

启动MQTT Bridge：
```
mqtt start
```

停止MQTT Bridge：
```
mqtt stop
```

重启MQTT Bridge：
```
mqtt restart
```

### 使用config命令配置

您也可以使用`config`命令逐项配置MQTT参数：

```
config mqtt_bridge.mqtt_host
config mqtt_bridge.mqtt_port
config mqtt_bridge.mqtt_username
config mqtt_bridge.mqtt_password
config mqtt_bridge.mqtt_ssl
config mqtt_bridge.mqtt_autostart
```

## MQTT主题结构

Hummingbot使用以下主题结构：

- `{namespace}/notify` - 通知消息
- `{namespace}/commands` - 接收命令
- `{namespace}/events` - 事件发布
- `{namespace}/external_events` - 外部事件

其中`{namespace}`是配置中的`mqtt_namespace`值（默认为`hbot`）。

## 故障排除

### 连接失败

如果看到"Reconnecting in 5.0 seconds"错误：

1. 检查Mosquitto服务是否运行：
   ```bash
   sudo systemctl status mosquitto
   ```

2. 检查端口是否被占用：
   ```bash
   sudo netstat -tlnp | grep 1883
   ```

3. 查看Mosquitto日志：
   ```bash
   sudo tail -f /var/log/mosquitto/mosquitto.log
   ```

4. 查看Hummingbot日志：
   ```bash
   tail -f logs/hummingbot_logs.log
   ```

### 认证问题

如果需要认证，确保：
- `mqtt_username`和`mqtt_password`配置正确
- Mosquitto配置文件中启用了认证

### 防火墙问题

如果使用远程MQTT broker，确保防火墙允许1883端口（或您配置的端口）。

## 生产环境建议

对于生产环境，建议：

1. **启用认证**：配置用户名和密码
2. **启用SSL/TLS**：使用加密连接
3. **限制访问**：使用防火墙规则限制访问
4. **监控日志**：定期检查MQTT和Hummingbot日志

## 参考资源

- [Mosquitto官方文档](https://mosquitto.org/documentation/)
- [MQTT协议规范](https://mqtt.org/)
- [Hummingbot文档](https://docs.hummingbot.org/)

## 更新日期

2025-11-18
