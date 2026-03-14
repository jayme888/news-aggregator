# 全网热点资讯聚合器 🤖

自动抓取多平台热点资讯，翻译、去重、筛选后推送到 Telegram。

## 功能特性

- 📰 **多源抓取**: 微博热搜、今日头条、CoinDesk、Cointelegraph、TechCrunch
- 🌐 **自动翻译**: 英文标题自动翻译为中文
- 🔄 **智能去重**: 基于语义相似度（余弦相似度）去除重复资讯
- 🎯 **关键词筛选**: 仅保留科技、AI、金融、社会热点
- ⏰ **定时推送**: 早8点、晚8点自动抓取并推送
- 📱 **Telegram**: 格式化 Markdown 推送到 Bot

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 填入你的 Telegram Chat ID
```

### 3. 测试运行

```bash
python news_aggregator.py test
```

### 4. 设置定时任务

```bash
# 方式1: 使用 setup_cron.sh 自动设置
bash setup_cron.sh

# 方式2: 手动添加 crontab
crontab -e

# 添加以下行:
# 早间 8点
0 8 * * * cd /path/to && python3 news_aggregator.py morning >> logs/morning.log 2>&1
# 晚间 20点
0 20 * * * cd /path/to && python3 news_aggregator.py evening >> logs/evening.log 2>&1
```

## 使用方法

```bash
# 早间任务（前一晚20:00至今）
python news_aggregator.py morning

# 晚间任务（当天08:00至今）
python news_aggregator.py evening

# 测试运行
python news_aggregator.py test
```

## 配置说明

| 变量 | 说明 | 示例 |
|------|------|------|
| TELEGRAM_BOT_TOKEN | Telegram Bot Token | 8374737780:AA... |
| TELEGRAM_CHAT_ID | 接收推送的 Chat ID | 123456789 |
| SIMILARITY_THRESHOLD | 相似度阈值(可选) | 0.85 |

## 抓取源

| 平台 | 类别 | 状态 |
|------|------|------|
| 微博热搜 | 社会/科技 | ✅ |
| 今日头条 | 综合 | ✅ |
| CoinDesk | 加密货币 | ✅ |
| Cointelegraph | 加密货币 | ✅ |
| TechCrunch | 科技 | ✅ |

## 筛选关键词

- **科技**: AI、大模型、芯片、手机、电脑等
- **金融**: BTC、ETH、股票、美联储等
- **社会**: 疫情、政策、教育、房产等

## 输出示例

```
# 🔥 全网热点资讯
**更新时间**: 2024-03-14 08:00
**资讯数量**: 15 条

---

**1. 英伟达发布新一代AI芯片**
   - 来源: 微博 🔴🔴🔴
   - 热度: 2,500,000
   - 摘要: 英伟达发布新一代AI芯片...
   - [查看原文](https://...)
```

## 目录结构

```
news_aggregator/
├── news_aggregator.py   # 主程序
├── requirements.txt      # Python依赖
├── .env.example         # 环境变量模板
├── setup_cron.sh        # 定时任务设置脚本
├── logs/                # 日志目录
└── README.md            # 说明文档
```

## 注意事项

1. **API 限制**: 部分网站有反爬措施，首次使用建议先 test 测试
2. **翻译API**: 使用免费的 MyMemory API，限速时使用缓存
3. **模型下载**: 首次运行会自动下载语义嵌入模型（约100MB）
4. **网络**: 需要稳定的网络访问国内外网站

## 常见问题

### Q: 抓取失败怎么办？
A: 检查网络连接，查看 logs/ 目录下的日志

### Q: 翻译失败？
A: 使用了免费翻译API限速，可以替换为 DeepL 或 Google Translate API

### Q: 去重效果不好？
A: 调整 SIMILARITY_THRESHOLD，值越高越严格

## 作者

小雪 🐱 - AI 私人助手
