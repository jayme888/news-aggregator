#!/bin/bash
# 定时任务设置脚本
# 运行: bash setup_cron.sh

# 获取脚本所在目录
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_DIR="$SCRIPT_DIR"

echo "📅 设置定时任务..."
echo ""

# 检查 Python 环境
if ! command -v python3 &> /dev/null; then
    echo "❌ 未找到 Python3，请先安装 Python"
    exit 1
fi

# 安装依赖
echo "📦 安装依赖..."
cd "$PROJECT_DIR"
pip3 install -r requirements.txt

if [ $? -ne 0 ]; then
    echo "❌ 依赖安装失败"
    exit 1
fi

echo "✅ 依赖安装完成"
echo ""

# 获取用户的 Telegram Chat ID
echo "📱 请先设置 Telegram Chat ID："
echo "   1. 在 Telegram 中搜索 @userinfobot"
echo "   2. 发送任意消息获取你的 Chat ID"
echo "   3. 将 Chat ID 填入 .env 文件"
echo ""

read -p "请输入你的 Telegram Chat ID (直接回车跳过): " CHAT_ID

if [ -n "$CHAT_ID" ]; then
    # 更新 .env 文件
    sed -i "s/TELEGRAM_CHAT_ID=/TELEGRAM_CHAT_ID=$CHAT_ID/" .env
    echo "✅ Chat ID 已设置"
fi

echo ""
echo "📋 添加定时任务..."

# 删除旧任务（如果存在）
crontab -l 2>/dev/null | grep -v "news_aggregator" > /tmp/current_cron

# 添加新任务
cat >> /tmp/current_cron << EOF
# 早间资讯 (每天 8:00)
0 8 * * * cd $PROJECT_DIR && python3 news_aggregator.py morning >> logs/morning.log 2>&1

# 晚间资讯 (每天 20:00)
0 20 * * * cd $PROJECT_DIR && python3 news_aggregator.py evening >> logs/evening.log 2>&1
EOF

# 安装新 crontab
crontab /tmp/current_cron

echo "✅ 定时任务已设置:"
echo "   🌅 每天 08:00 - 早间资讯"
echo "   🌙 每天 20:00 - 晚间资讯"
echo ""

# 创建日志目录
mkdir -p "$PROJECT_DIR/logs"

# 测试运行
echo "🧪 是否立即测试运行? (y/n)"
read -r RUN_TEST

if [ "$RUN_TEST" = "y" ] || [ "$RUN_TEST" = "Y" ]; then
    echo "开始测试..."
    cd "$PROJECT_DIR"
    python3 news_aggregator.py test
fi

echo ""
echo "🎉 设置完成！"
echo ""
echo "📖 使用方法:"
echo "   python3 news_aggregator.py morning   # 手动运行早间任务"
echo "   python3 news_aggregator.py evening   # 手动运行晚间任务"
echo "   python3 news_aggregator.py test      # 测试运行"
echo ""
echo "📁 日志位置: $PROJECT_DIR/logs/"
