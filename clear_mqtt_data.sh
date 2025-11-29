#!/bin/bash
# 清空MQTT记录脚本
# 用途：清空Mosquitto broker的所有保留消息和持久化数据

echo "=========================================="
echo "清空MQTT记录"
echo "=========================================="
echo ""

# 方法1: 清空所有保留消息（推荐）
echo "方法1: 清空所有保留消息"
echo "----------------------------------------"
echo "正在清空 hummingbot 主题下的所有保留消息..."

# 清空所有 hummingbot 相关的保留消息
mosquitto_pub -h localhost -t "hummingbot/#" -n -r 2>/dev/null && echo "✓ 已清空 hummingbot/# 保留消息" || echo "✗ 清空失败"

# 清空特定主题的保留消息
topics=(
    "hummingbot/fractal_ETH_USDT/prediction/latest"
    "hummingbot/fractal_ETH_USDT/boll_band/update"
    "hummingbot/fractal_ETH_USDT/position/current"
    "hummingbot/fractal_ETH_USDT/signal/changed"
    "hummingbot/fractal_ETH_USDT/status/heartbeat"
)

for topic in "${topics[@]}"; do
    mosquitto_pub -h localhost -t "$topic" -n -r 2>/dev/null && echo "✓ 已清空 $topic" || echo "  (跳过 $topic)"
done

echo ""
echo "方法2: 重启MQTT broker并清空持久化数据（需要sudo权限）"
echo "----------------------------------------"
read -p "是否要停止broker并清空持久化数据？(y/N): " -n 1 -r
echo ""

if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "正在停止 Mosquitto broker..."
    sudo systemctl stop mosquitto
    
    echo "正在备份持久化数据..."
    sudo cp /var/lib/mosquitto/mosquitto.db /var/lib/mosquitto/mosquitto.db.backup.$(date +%Y%m%d_%H%M%S) 2>/dev/null
    
    echo "正在删除持久化数据..."
    sudo rm -f /var/lib/mosquitto/mosquitto.db
    
    echo "正在重启 Mosquitto broker..."
    sudo systemctl start mosquitto
    
    echo "✓ MQTT broker已重启，持久化数据已清空"
else
    echo "跳过重启broker"
fi

echo ""
echo "方法3: 仅查看当前保留消息（不清空）"
echo "----------------------------------------"
read -p "是否要查看当前的保留消息？(y/N): " -n 1 -r
echo ""

if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "监听所有 hummingbot 主题（按Ctrl+C停止）..."
    timeout 5 mosquitto_sub -h localhost -t "hummingbot/#" -v 2>/dev/null || echo "没有收到消息或超时"
fi

echo ""
echo "=========================================="
echo "完成"
echo "=========================================="
echo ""
echo "提示："
echo "  - 方法1只清空保留消息，不影响broker运行"
echo "  - 方法2会重启broker并清空所有持久化数据"
echo "  - 如果只想清空特定主题，使用："
echo "    mosquitto_pub -h localhost -t '主题名' -n -r"
echo ""
