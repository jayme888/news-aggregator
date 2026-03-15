#!/usr/bin/env python3
"""
全网热点资讯聚合器 - 增强版
增加Crypto/AI资讯源
"""

import os
import re
import json
import time
import hashlib
import logging
from datetime import datetime
from typing import List, Dict
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

# ============== 配置 ==============
TELEGRAM_BOT_TOKEN = "8374737780:AAENsa2RIlnHGHOF5YO5z5Ja3Nf5GzSqLiU"
TELEGRAM_CHAT_ID = "1801785307"

# 扩展关键词筛选 - 重点增加Crypto和AI
FILTER_KEYWORDS = [
    # AI 相关 (重点)
    "AI", "人工智能", "大模型", "ChatGPT", "GPT", "Gemini", "Claude", "DeepSeek", "通义", "文心", "Kimi",
    "Sora", "Runway", "Midjourney", "Stability AI", "LLaMA", "OpenAI", "Anthropic", "Google AI", "微软AI", "Meta AI",
    "AI模型", "AI芯片", "AI应用", "AI训练", "AI推理", "AGI", "AIGC", "AI生成", "AI Agents", "AI Agent",
    "机器学习", "深度学习", "神经网络", "自然语言", "NLP", "CV", "计算机视觉", "语音识别", "LLM",
    "GPU", "TPU", "NPU", "AI算力", "算力", "英伟达", "NVIDIA", "AMD", "Intel", "高通", "华为芯片",
    "ChatGPT", "Claude", "Gemini", "Copilot", "Cursor", "Windsurf", "Perplexity",
    
    # Crypto/区块链 相关 (重点)
    "BTC", "比特币", "Bitcoin", "ETH", "以太坊", "Ethereum", "以太", "Solana", "SOL", "BNB", "币安",
    "Crypto", "加密货币", "Cryptocurrency", "区块链", "Web3", "DeFi", "NFT", "DAO", "Token",
    "以太坊ETF", "比特币ETF", "现货ETF", "灰度", "GBTC", "BlackRock", "富达",
    "合约", "合约交易", "永续", "合约信号", "资金费率", "多空比", "爆仓", "杠杆",
    "币安", "Binance", "Bybit", "OKX", "Coinbase", "Kraken", "Bitget",
    "马斯克", "Dogecoin", "DOGE", "柴犬币", "SHIB", "Ripple", "XRP", "ADA", "AVAX", "DOT",
    "稳定币", "USDT", "USDC", "DAI", "Curve", "Uniswap", "PancakeSwap",
    "DeFi", "Yield", "Staking", "质押", "流动性", "AMM", "Swap",
    "以太坊升级", "坎昆", "Dencun", "上海升级", "PoS", "分片",
    "Crypto暴跌", "Crypto暴涨", "币圈", "炒币", "虚拟货币",
    
    # 科技
    "芯片", "半导体", "GPU", "CPU", "APU", "SOC", "3nm", "5nm", "7nm", "14nm",
    "Apple", "Google", "Microsoft", "Meta", "Tesla", "SpaceX", "亚马逊", "Netflix",
    "iPhone", "iPad", "Mac", "Android", "鸿蒙", "HarmonyOS", "MIUI", "ColorOS",
    "手机", "电脑", "数码", "评测", "发布会", "新品", "折叠屏", "旗舰",
    "5G", "6G", "星闪", "卫星", "火箭", "航天", "NASA", "SpaceX",
    "VR", "AR", "MR", "元宇宙", "Vision Pro", "Quest", "PICO",
    "自动驾驶", "智能驾驶", "FSD", "NOA", "华为智驾", "小米汽车", "比亚迪",
    
    # 金融
    "股票", "A股", "美股", "港股", "日股", "韩股", "IPO", "上市", "财报", "营收", "盈利",
    "美联储", "加息", "降息", "利率", "通胀", "CPI", "GDP", "非农", "失业率",
    "银行", "保险", "基金", "理财", "投资", "A股", "上证", "深证", "创业板", "北交所",
    "券商", "投行", "摩根", "高盛", "花旗", "瑞银", "汇丰",
    
    # 社会热点
    "疫情", "口罩", "疫苗", "甲流", "流感", "病毒", "确诊",
    "政策", "法律", "监管", "反腐", "扫黑",
    "教育", "高考", "考研", "就业", "裁员", "工资", "失业",
    "房产", "房价", "限购", "调控", "房地产", "万科", "恒大",
    "天气", "地震", "洪水", "台风", "暴雨", "极端天气",
    "国际", "外交", "峰会", "G20", "联合国", "俄乌", "中东"
]

# ============== 日志 ==============
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ============== 数据类 ==============
@dataclass
class NewsItem:
    title: str
    source: str
    url: str
    heat: int
    publish_time: str = ""
    summary: str = ""
    category: str = ""
    filtered: bool = False
    is_crypto: bool = False
    is_ai: bool = False

# ============== 资讯聚合器 ==============
class NewsAggregator:
    def __init__(self):
        self.news_items: List[NewsItem] = []
    
    # ============== 国内源 ==============
    def fetch_weibo_hot(self) -> List[NewsItem]:
        """抓取微博热搜"""
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://weibo.com"}
            resp = requests.get("https://weibo.com/ajax/side/hotSearch", headers=headers, timeout=10)
            data = resp.json()
            
            if data.get("ok") == 1:
                realtime = data.get("data", {}).get("realtime", [])
                for item in realtime[:50]:
                    items.append(NewsItem(
                        title=item.get("word", ""),
                        source="微博",
                        url=f"https://s.weibo.com/weibo?q={item.get('word', '')}",
                        heat=item.get("raw_hot", 0) or item.get("num", 0),
                        publish_time=datetime.now().strftime("%Y-%m-%d %H:%M")
                    ))
            logger.info(f"微博: {len(items)} 条")
        except Exception as e:
            logger.error(f"微博失败: {e}")
        return items
    
    def fetch_baidu_hot(self) -> List[NewsItem]:
        """抓取百度热搜"""
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get("https://top.baidu.com/board?tab=realtime", headers=headers, timeout=10)
            
            # 从页面提取
            patterns = [r'"word":"([^"]+)".*?"hotScore":(\d+)']
            matches = re.findallpatterns = [r'"word":"([^"]+)".*?"hotScore":(\d+)']
            for match in matches[:30]:
                title = match[0].replace('\\u0026', '&').replace('\\/', '/')
                score = int(match[1])
                if title and score > 0:
                    items.append(NewsItem(
                        title=title,
                        source="百度",
                        url=f"https://www.baidu.com/s?wd={title}",
                        heat=score,
                        publish_time=datetime.now().strftime("%Y-%m-%d %H:%M")
                    ))
            logger.info(f"百度: {len(items)} 条")
        except Exception as e:
            logger.error(f"百度失败: {e}")
        return items
    
    def fetch_ithome(self) -> List[NewsItem]:
        """抓取IT之家"""
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get("https://www.ithome.com/", headers=headers, timeout=10)
            
            if resp.encoding == 'ISO-8859-1':
                resp.encoding = 'utf-8'
            
            patterns = [r'<a[^>]*href="(https://www\.ithome\.com/[^"]+)"[^>]*>([^<]+)</a>']
            for pattern in patterns:
                matches = re.findall(pattern, resp.text)
                for url, title in matches[:25]:
                    if title and len(title) > 5:
                        items.append(NewsItem(
                            title=title.strip(),
                            source="IT之家",
                            url=url,
                            heat=5000,
                            publish_time=datetime.now().strftime("%Y-%m-%d %H:%M")
                        ))
            logger.info(f"IT之家: {len(items)} 条")
        except Exception as e:
            logger.error(f"IT之家失败: {e}")
        return items
    
    def fetch_36kr(self) -> List[NewsItem]:
        """抓取36氪"""
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get("https://36kr.com/", headers=headers, timeout=10)
            
            if resp.encoding == 'ISO-8859-1':
                resp.encoding = 'utf-8'
            
            patterns = [r'<a[^>]*href="/p/(\d+)"[^>]*>([^<]+)</a>']
            for pattern in patterns:
                matches = re.findall(pattern, resp.text)
                for pid, title in matches[:25]:
                    if title and len(title) > 5:
                        items.append(NewsItem(
                            title=title.strip(),
                            source="36Kr",
                            url=f"https://36kr.com/p/{pid}",
                            heat=8000,
                            publish_time=datetime.now().strftime("%Y-%m-%d %H:%M")
                        ))
            logger.info(f"36Kr: {len(items)} 条")
        except Exception as e:
            logger.error(f"36Kr失败: {e}")
        return items
    
    def fetch_tieba_hot(self) -> List[NewsItem]:
        """抓取贴吧热议"""
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get("https://tieba.baidu.com/hottopic/browse/list", headers=headers, timeout=10)
            data = resp.json()
            
            if data.get("data"):
                topic_list = data["data"]["topic_list"]
                for item in topic_list[:20]:
                    items.append(NewsItem(
                        title=item.get("topic_name", ""),
                        source="贴吧",
                        url=f"https://tieba.baidu.com/p/{item.get('topic_id', '')}",
                        heat=item.get("discuss_num", 0),
                        publish_time=datetime.now().strftime("%Y-%m-%d %H:%M")
                    ))
            logger.info(f"贴吧: {len(items)} 条")
        except Exception as e:
            logger.error(f"贴吧失败: {e}")
        return items
    
    # ============== Crypto源 ==============
    def fetch_binance_hot(self) -> List[NewsItem]:
        """抓取币安合约热门币种"""
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            # 获取合约热门币种
            resp = requests.get("https://fapi.binance.com/fapi/v1/ticker/24hr", headers=headers, timeout=10)
            data = resp.json()
            
            # 按成交量排序，取前20
            sorted_data = sorted(data, key=lambda x: float(x.get('quoteVolume', 0)), reverse=True)[:20]
            
            for item in sorted_data:
                symbol = item.get("symbol", "").replace("USDT", "")
                price = float(item.get("lastPrice", 0))
                change = float(item.get("priceChangePercent", 0))
                
                items.append(NewsItem(
                    title=f"{symbol}/USDT ${price:.4f} {change:+.2f}%",
                    source="币安合约",
                    url=f"https://www.binance.com/zh-CN/futures/{symbol}_USDT",
                    heat=int(float(item.get("quoteVolume", 0)) / 1000),
                    publish_time=datetime.now().strftime("%Y-%m-%d %H:%M")
                ))
            logger.info(f"币安合约: {len(items)} 条")
        except Exception as e:
            logger.error(f"币安失败: {e}")
        return items
    
    def fetch_coindesk(self) -> List[NewsItem]:
        """抓取CoinDesk"""
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get("https://www.coindesk.com/latest-coindesk-news", headers=headers, timeout=15)
            
            if resp.encoding == 'ISO-8859-1':
                resp.encoding = 'utf-8'
            
            # 提取新闻标题
            patterns = [
                r'<a[^>]*href="/news/[^"]*"[^>]*>([^<]+)</a>',
                r'<h3[^>]*>([^<]+)</h3>'
            ]
            for pattern in patterns:
                matches = re.findall(pattern, resp.text)
                for title in matches[:20]:
                    title = title.strip()
                    if title and 10 < len(title) < 150:
                        items.append(NewsItem(
                            title=title,
                            source="CoinDesk",
                            url="https://www.coindesk.com",
                            heat=5000,
                            publish_time=datetime.now().strftime("%Y-%m-%d %H:%M"),
                            is_crypto=True
                        ))
            logger.info(f"CoinDesk: {len(items)} 条")
        except Exception as e:
            logger.error(f"CoinDesk失败: {e}")
        return items
    
    def fetch_cointelegraph(self) -> List[NewsItem]:
        """抓取Cointelegraph"""
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get("https://cointelegraph.com", headers=headers, timeout=15)
            
            if resp.encoding == 'ISO-8859-1':
                resp.encoding = 'utf-8'
            
            patterns = [
                r'<a[^>]*href="/news/[^"]*"[^>]*>([^<]+)</a>',
                r'<h2[^>]*>([^<]+)</h2>'
            ]
            for pattern in patterns:
                matches = re.findall(pattern, resp.text)
                for title in matches[:20]:
                    title = title.strip()
                    if title and 10 < len(title) < 150:
                        items.append(NewsItem(
                            title=title,
                            source="Cointelegraph",
                            url="https://cointelegraph.com",
                            heat=5000,
                            publish_time=datetime.now().strftime("%Y-%m-%d %H:%M"),
                            is_crypto=True
                        ))
            logger.info(f"Cointelegraph: {len(items)} 条")
        except Exception as e:
            logger.error(f"Cointelegraph失败: {e}")
        return items
    
    def fetch_cryptopanic(self) -> List[NewsItem]:
        """抓取CryptoPanic热门新闻"""
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get("https://cryptopanic.com/news/", headers=headers, timeout=15)
            
            if resp.encoding == 'ISO-8859-1':
                resp.encoding = 'utf-8'
            
            # 提取新闻
            patterns = [r'<a[^>]*href="/news/[^"]*"[^>]*>([^<]+)</a>']
            for pattern in patterns:
                matches = re.findall(pattern, resp.text)
                for title in matches[:20]:
                    title = title.strip()
                    if title and 10 < len(title) < 150:
                        items.append(NewsItem(
                            title=title,
                            source="CryptoPanic",
                            url="https://cryptopanic.com",
                            heat=3000,
                            publish_time=datetime.now().strftime("%Y-%m-%d %H:%M"),
                            is_crypto=True
                        ))
            logger.info(f"CryptoPanic: {len(items)} 条")
        except Exception as e:
            logger.error(f"CryptoPanic失败: {e}")
        return items
    
    # ============== AI源 ==============
    def fetch_techcrunch(self) -> List[NewsItem]:
        """抓取TechCrunch"""
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get("https://techcrunch.com/category/artificial-intelligence/", headers=headers, timeout=15)
            
            if resp.encoding == 'ISO-8859-1':
                resp.encoding = 'utf-8'
            
            patterns = [
                r'<a[^>]*href="https://techcrunch.com/\d{4}/\d{2}/[^"]*"[^>]*>([^<]+)</a>',
                r'<h2[^>]*>([^<]+)</h2>'
            ]
            for pattern in patterns:
                matches = re.findall(pattern, resp.text)
                for title in matches[:20]:
                    title = title.strip()
                    if title and 10 < len(title) < 150:
                        items.append(NewsItem(
                            title=title,
                            source="TechCrunch AI",
                            url="https://techcrunch.com/category/artificial-intelligence/",
                            heat=6000,
                            publish_time=datetime.now().strftime("%Y-%m-%d %H:%M"),
                            is_ai=True
                        ))
            logger.info(f"TechCrunch AI: {len(items)} 条")
        except Exception as e:
            logger.error(f"TechCrunch失败: {e}")
        return items
    
    def fetch_36kr_ai(self) -> List[NewsItem]:
        """抓取36氪AI专题"""
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get("https://www.36kr.com/information/AI/", headers=headers, timeout=10)
            
            if resp.encoding == 'ISO-8859-1':
                resp.encoding = 'utf-8'
            
            patterns = [r'<a[^>]*href="/p/(\d+)"[^>]*>([^<]+)</a>']
            for pattern in patterns:
                matches = re.findall(pattern, resp.text)
                for pid, title in matches[:20]:
                    if title and len(title) > 5:
                        items.append(NewsItem(
                            title=title.strip(),
                            source="36氪AI",
                            url=f"https://36kr.com/p/{pid}",
                            heat=7000,
                            publish_time=datetime.now().strftime("%Y-%m-%d %H:%M"),
                            is_ai=True
                        ))
            logger.info(f"36氪AI: {len(items)} 条")
        except Exception as e:
            logger.error(f"36氪AI失败: {e}")
        return items
    
    # ============== 抓取所有 ==============
    def fetch_all(self) -> List[NewsItem]:
        """抓取所有源"""
        all_items = []
        
        with ThreadPoolExecutor(max_workers=8) as executor:
            # 国内源
            futures = [
                executor.submit(self.fetch_weibo_hot),
                executor.submit(self.fetch_ithome),
                executor.submit(self.fetch_36kr),
                executor.submit(self.fetch_baidu_hot),
                executor.submit(self.fetch_tieba_hot),
                # Crypto源
                executor.submit(self.fetch_binance_hot),
                executor.submit(self.fetch_coindesk),
                executor.submit(self.fetch_cointelegraph),
                executor.submit(self.fetch_cryptopanic),
                # AI源
                executor.submit(self.fetch_techcrunch),
                executor.submit(self.fetch_36kr_ai),
            ]
            
            for future in as_completed(futures):
                try:
                    items = future.result()
                    all_items.extend(items)
                except Exception as e:
                    logger.error(f"抓取失败: {e}")
        
        self.news_items = all_items
        logger.info(f"共获取 {len(all_items)} 条")
        return all_items
    
    # ============== 处理 ==============
    def filter_by_keywords(self, item: NewsItem) -> bool:
        """关键词筛选"""
        title = item.title.lower()
        
        # 币安合约的币种自动归类为Crypto
        if item.source == "币安合约":
            item.category = "Crypto"
            return True
        
        # 来源判断
        if item.source in ["CoinDesk", "Cointelegraph", "CryptoPanic"]:
            item.category = "Crypto"
            return True
        
        if item.source in ["TechCrunch AI", "36氪AI"]:
            item.category = "AI"
            return True
        
        for keyword in FILTER_KEYWORDS:
            if keyword.lower() in title:
                # 判断类别
                if any(k in title for k in ["ai", "gpt", "chatgpt", "人工智能", "大模型", "深度学习", "机器学习", "llm", "模型", "copilot", "claude", "gemini", "通义", "文心", "kimi", "sora", "runway", "midjourney"]):
                    item.category = "AI"
                elif any(k in title for k in ["btc", "eth", "比特币", "以太坊", "crypto", "加密", "币安", "binance", "合约", "defi", "nft", "web3", "token", "马斯克", "dogecoin", "solana", "狗狗币", "/usdt"]):
                    item.category = "Crypto"
                elif any(k in title for k in ["芯片", "半导体", "英伟达", "nvidia", "手机", "电脑", "数码", "汽车", "特斯拉", "spacex", "苹果", "google", "meta", "微软", "发布会"]):
                    item.category = "科技"
                elif any(k in title for k in ["股票", "美联储", "银行", "理财", "基金", "ipo", "上市", "财报"]):
                    item.category = "金融"
                else:
                    item.category = "社会"
                return True
        return False
    
    def deduplicate(self) -> List[NewsItem]:
        """去重"""
        if not self.news_items:
            return []
        
        sorted_items = sorted(self.news_items, key=lambda x: x.heat, reverse=True)
        seen = set()
        result = []
        
        for item in sorted_items:
            short_hash = hashlib.md5(item.title[:20].encode('utf-8')).hexdigest()[:10]
            
            if short_hash not in seen:
                seen.add(short_hash)
                result.append(item)
        
        logger.info(f"去重: {len(self.news_items)} -> {len(result)} 条")
        self.news_items = result
        return result
    
    def process(self) -> List[NewsItem]:
        """处理流程"""
        logger.info("=" * 40)
        logger.info("开始抓取资讯...")
        
        self.fetch_all()
        
        # 筛选
        logger.info("关键词筛选...")
        filtered = [item for item in self.news_items if self.filter_by_keywords(item)]
        self.news_items = filtered
        logger.info(f"筛选后: {len(filtered)} 条")
        
        # 去重
        if len(self.news_items) > 1:
            self.deduplicate()
        
        logger.info(f"处理完成: {len(self.news_items)} 条")
        return self.news_items
    
    def format_markdown(self, items: List[NewsItem]) -> str:
        """格式化"""
        if not items:
            return "📭 暂无相关热点资讯"
        
        items = sorted(items, key=lambda x: x.heat, reverse=True)[:20]
        
        # 按分类统计
        ai_count = sum(1 for i in items if i.category == "AI")
        crypto_count = sum(1 for i in items if i.category == "Crypto")
        tech_count = sum(1 for i in items if i.category == "科技")
        
        md = f"📰 **全网热点资讯**\n"
        md += f"_{datetime.now().strftime('%Y-%m-%d %H:%M')}_\n\n"
        md += f"📊 今日热点: AI({ai_count}) | Crypto({crypto_count}) | 科技({tech_count})\n\n"
        md += "---\n\n"
        
        for i, item in enumerate(items, 1):
            # 热度emoji
            heat_emoji = "🔴" * (3 if item.heat > 100000 else 2 if item.heat > 10000 else 1)
            
            # 分类标签
            cat_emoji = {"AI": "🤖", "Crypto": "💰", "科技": "📱", "金融": "💵", "社会": "📰"}.get(item.category, "📰")
            
            md += f"**{i}. {item.title[:50]}**\n"
            md += f"   {item.source} {heat_emoji} · {item.heat:,}\n"
            md += f"   {cat_emoji} #{item.category}\n"
            md += f"   [原文]({item.url})\n\n"
        
        md += "_🤖 小雪资讯机器人_"
        return md
    
    def send_to_telegram(self, message: str) -> bool:
        """发送到Telegram"""
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        data = {
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
            "parse_mode": "Markdown"
        }
        
        try:
            resp = requests.post(url, json=data, timeout=30)
            if resp.status_code == 200:
                logger.info("Telegram推送成功")
                return True
            else:
                logger.error(f"推送失败: {resp.text}")
                return False
        except Exception as e:
            logger.error(f"推送异常: {e}")
            return False


# ============== 任务 ==============
def run_morning():
    logger.info("🌅 早间资讯任务...")
    agg = NewsAggregator()
    items = agg.process()
    message = agg.format_markdown(items)
    agg.send_to_telegram(message)
    return items

def run_evening():
    logger.info("🌙 晚间资讯任务...")
    agg = NewsAggregator()
    items = agg.process()
    message = agg.format_markdown(items)
    agg.send_to_telegram(message)
    return items

def run_test():
    logger.info("🧪 测试运行...")
    agg = NewsAggregator()
    items = agg.process()
    message = agg.format_markdown(items)
    
    print("\n" + "=" * 40)
    print(message)
    print("=" * 40)
    
    if TELEGRAM_CHAT_ID:
        agg.send_to_telegram(message)
    
    return items


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "test"
    
    if cmd == "morning":
        run_morning()
    elif cmd == "evening":
        run_evening()
    else:
        run_test()
