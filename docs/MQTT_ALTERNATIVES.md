# MQTT替代方案指南

由于commlib-py库存在连接稳定性问题，本文档提供了几种替代方案来获取Hummingbot的交易数据和事件。

## 问题说明

commlib-py 0.10.5和0.11.5都存在MQTT连接不稳定的问题：
- 频繁的连接/断开循环
- 无法维持长连接
- 降级或升级版本都会有依赖冲突

**建议：暂时禁用MQTT自动启动**
```yaml
# conf/conf_client.yml
mqtt_bridge:
  mqtt_autostart: false
```

---

## 替代方案

### 方案1: 直接使用paho-mqtt订阅（推荐）

即使Hummingbot的MQTT Bridge不稳定，您仍然可以使用paho-mqtt直接订阅Mosquitto来接收消息（如果有其他系统发布消息）。

#### 创建独立的MQTT订阅脚本

```python
#!/usr/bin/env python3
"""
独立的MQTT订阅客户端
不依赖commlib，直接使用paho-mqtt
"""
import json
import paho.mqtt.client as mqtt
from datetime import datetime

class HummingbotMQTTMonitor:
    def __init__(self, host="localhost", port=1883, namespace="hbot"):
        self.host = host
        self.port = port
        self.namespace = namespace
        self.client = mqtt.Client(
            client_id="hbot-monitor-stable",
            clean_session=False,
            protocol=mqtt.MQTTv311
        )
        
        # 设置回调
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.on_disconnect = self.on_disconnect
        
    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            print(f"✅ Connected to MQTT broker at {self.host}:{self.port}")
            # 订阅所有主题
            topics = [
                f"{self.namespace}/+/notify",
                f"{self.namespace}/+/status_updates",
                f"{self.namespace}/+/events",
                f"{self.namespace}/+/log",
            ]
            for topic in topics:
                client.subscribe(topic)
                print(f"📡 Subscribed to: {topic}")
        else:
            print(f"❌ Connection failed with code {rc}")
    
    def on_message(self, client, userdata, msg):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            payload = json.loads(msg.payload.decode())
            print(f"\n[{timestamp}] {msg.topic}")
            print(json.dumps(payload, indent=2))
        except:
            print(f"\n[{timestamp}] {msg.topic}")
            print(msg.payload.decode())
    
    def on_disconnect(self, client, userdata, rc):
        if rc != 0:
            print(f"⚠️  Unexpected disconnection. Reconnecting...")
    
    def start(self):
        print(f"🚀 Starting Hummingbot MQTT Monitor...")
        self.client.connect(self.host, self.port, 60)
        self.client.loop_forever()

if __name__ == "__main__":
    monitor = HummingbotMQTTMonitor()
    try:
        monitor.start()
    except KeyboardInterrupt:
        print("\n👋 Shutting down...")
```

保存为`scripts/mqtt_monitor.py`，运行：
```bash
python scripts/mqtt_monitor.py
```

---

### 方案2: 监控SQLite数据库

Hummingbot将所有交易数据存储在SQLite数据库中。

#### 数据库位置
```
data/hummingbot_trades.db
```

#### 查询交易历史

```python
#!/usr/bin/env python3
"""
从Hummingbot数据库读取交易数据
"""
import sqlite3
import pandas as pd
from datetime import datetime, timedelta

class HummingbotDBReader:
    def __init__(self, db_path="data/hummingbot_trades.db"):
        self.db_path = db_path
        
    def get_recent_trades(self, hours=24):
        """获取最近N小时的交易"""
        conn = sqlite3.connect(self.db_path)
        
        cutoff_time = datetime.now() - timedelta(hours=hours)
        cutoff_timestamp = cutoff_time.timestamp() * 1000  # 毫秒
        
        query = """
        SELECT 
            timestamp,
            order_id,
            trading_pair,
            trade_type,
            order_type,
            price,
            amount,
            trade_fee_in_quote
        FROM Trade
        WHERE timestamp > ?
        ORDER BY timestamp DESC
        """
        
        df = pd.read_sql_query(query, conn, params=(cutoff_timestamp,))
        conn.close()
        
        # 转换时间戳
        df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms')
        
        return df
    
    def get_order_status(self):
        """获取订单状态"""
        conn = sqlite3.connect(self.db_path)
        
        query = """
        SELECT 
            id,
            order_id,
            trading_pair,
            trade_type,
            order_type,
            price,
            amount,
            status,
            creation_timestamp
        FROM "Order"
        ORDER BY creation_timestamp DESC
        LIMIT 100
        """
        
        df = pd.read_sql_query(query, conn)
        conn.close()
        
        return df

# 使用示例
if __name__ == "__main__":
    reader = HummingbotDBReader()
    
    # 获取最近24小时的交易
    trades = reader.get_recent_trades(hours=24)
    print("Recent Trades:")
    print(trades)
    
    # 获取订单状态
    orders = reader.get_order_status()
    print("\nRecent Orders:")
    print(orders)
```

---

### 方案3: 监控日志文件

实时监控Hummingbot日志文件获取事件。

```python
#!/usr/bin/env python3
"""
实时监控Hummingbot日志文件
"""
import time
import re
from pathlib import Path

class LogMonitor:
    def __init__(self, log_file="logs/hummingbot_logs.log"):
        self.log_file = Path(log_file)
        self.patterns = {
            'order_created': r'Created (\w+) order',
            'order_filled': r'Order (\S+) has been filled',
            'order_completed': r'(\w+) order (\S+) has been completed',
        }
    
    def tail_log(self):
        """实时读取日志"""
        with open(self.log_file, 'r') as f:
            # 移动到文件末尾
            f.seek(0, 2)
            
            print(f"📊 Monitoring {self.log_file}...")
            
            while True:
                line = f.readline()
                if line:
                    self.process_line(line)
                else:
                    time.sleep(0.1)
    
    def process_line(self, line):
        """处理日志行"""
        for event_type, pattern in self.patterns.items():
            match = re.search(pattern, line)
            if match:
                print(f"🔔 {event_type}: {line.strip()}")

if __name__ == "__main__":
    monitor = LogMonitor()
    try:
        monitor.tail_log()
    except KeyboardInterrupt:
        print("\n👋 Stopped monitoring")
```

---

### 方案4: 使用Hummingbot的内部事件系统

如果您在开发策略或脚本，可以直接使用Hummingbot的内部事件系统。

```python
from hummingbot.core.event.events import MarketEvent
from hummingbot.core.event.event_forwarder import EventForwarder

class MyEventHandler:
    def __init__(self, strategy):
        self.strategy = strategy
        
        # 订阅事件
        for market in strategy.active_markets:
            market.add_listener(
                MarketEvent.OrderFilled,
                EventForwarder(self.on_order_filled)
            )
            market.add_listener(
                MarketEvent.BuyOrderCreated,
                EventForwarder(self.on_buy_order_created)
            )
    
    def on_order_filled(self, event):
        print(f"Order filled: {event}")
        # 处理订单成交事件
    
    def on_buy_order_created(self, event):
        print(f"Buy order created: {event}")
        # 处理买单创建事件
```

---

### 方案5: 创建简单的HTTP API

创建一个简单的Flask API来查询Hummingbot数据。

```python
#!/usr/bin/env python3
"""
简单的HTTP API服务器
"""
from flask import Flask, jsonify
import sqlite3

app = Flask(__name__)
DB_PATH = "data/hummingbot_trades.db"

@app.route('/api/trades/recent')
def get_recent_trades():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT * FROM Trade 
        ORDER BY timestamp DESC 
        LIMIT 100
    """)
    
    columns = [desc[0] for desc in cursor.description]
    trades = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    conn.close()
    return jsonify(trades)

@app.route('/api/orders/status')
def get_order_status():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT * FROM "Order" 
        ORDER BY creation_timestamp DESC 
        LIMIT 100
    """)
    
    columns = [desc[0] for desc in cursor.description]
    orders = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    conn.close()
    return jsonify(orders)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
```

运行：
```bash
python scripts/api_server.py
```

访问：
- http://localhost:5000/api/trades/recent
- http://localhost:5000/api/orders/status

---

## 推荐方案对比

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| paho-mqtt订阅 | 实时、稳定 | 需要MQTT broker | 实时监控 |
| SQLite数据库 | 可靠、完整历史 | 不是实时 | 数据分析 |
| 日志监控 | 简单、无依赖 | 需要解析文本 | 调试、监控 |
| 内部事件系统 | 最直接 | 需要修改代码 | 策略开发 |
| HTTP API | 易于集成 | 需要额外服务 | 外部系统集成 |

---

## 最佳实践

### 组合使用

```python
#!/usr/bin/env python3
"""
组合方案：数据库 + 日志监控
"""
import sqlite3
import time
from pathlib import Path
from datetime import datetime

class HummingbotMonitor:
    def __init__(self):
        self.db_path = "data/hummingbot_trades.db"
        self.log_file = Path("logs/hummingbot_logs.log")
        
    def get_latest_trade(self):
        """从数据库获取最新交易"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM Trade 
            ORDER BY timestamp DESC 
            LIMIT 1
        """)
        trade = cursor.fetchone()
        conn.close()
        return trade
    
    def monitor(self):
        """组合监控"""
        print("🚀 Starting combined monitor...")
        
        last_trade_id = None
        
        while True:
            # 检查新交易
            trade = self.get_latest_trade()
            if trade and trade[0] != last_trade_id:
                last_trade_id = trade[0]
                print(f"💰 New trade detected: {trade}")
            
            time.sleep(1)

if __name__ == "__main__":
    monitor = HummingbotMonitor()
    try:
        monitor.start()
    except KeyboardInterrupt:
        print("\n👋 Stopped")
```

---

## 总结

由于commlib-py的连接问题，建议：

1. **短期方案**: 禁用MQTT自动启动，使用SQLite数据库或日志监控
2. **中期方案**: 使用paho-mqtt直接订阅（如果需要实时数据）
3. **长期方案**: 等待commlib-py修复，或考虑贡献代码修复问题

所有这些方案都比不稳定的MQTT Bridge更可靠。

---

## 相关文档

- [MQTT Bridge配置](./MQTT_BRIDGE_SETUP.md)
- [MQTT消息参考](./MQTT_MESSAGE_REFERENCE.md)
- [连接故障排除](./MQTT_CONNECTION_TROUBLESHOOTING.md)

## 更新日期

2025-11-18
