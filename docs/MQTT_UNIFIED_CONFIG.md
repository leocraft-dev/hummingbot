# MQTT统一配置方案

## 概述

为了简化MQTT配置管理，我们将所有控制器的MQTT连接参数集中到 `tools/fractal_learning/config.yml` 中。

## 配置架构

### 1. 共享配置文件

**位置**: `tools/fractal_learning/config.yml`

```yaml
mqtt:
  # 连接参数（所有控制器共享）
  enabled: true
  broker: "localhost"
  port: 1883
  username: ""
  password: ""
  qos: 1
  
  # 各控制器的topic配置
  topics:
    fractal_prediction: "hummingbot"
    grid_status: "grid_status"
  
  # 发布间隔配置
