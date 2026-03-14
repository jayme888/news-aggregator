#!/usr/bin/env python3
"""
全网热点资讯聚合器 - 轻量版
功能：抓取多平台热点资讯 → 翻译 → 去重 → 筛选 → 定时推送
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

# 基础依赖
import requests

# ============== 配置 ==============
TELEGRAM_BOT_TOKEN = "8374737780:AAENsa2RIlnHGHOF5YO5z5Ja3Nf5GzSqLiU"
TELEGRAM_CHAT_ID = "1801785307"

# 关键词筛选
FILTER_KEYWORDS = [
    "AI", "人工智能", "大模型", "ChatGPT", "GPT", "Gemini", "Claude", 
    "芯片", "半导体", "GPU", "英伟达", "NVIDIA", "AMD", "Intel", "Apple", "Google", "Microsoft",
    "Meta", "Tesla", "SpaceX", "火箭", "卫星", "5G", "6G", "元宇宙", "VR", "AR",
    "手机", "电脑", "数码", "评测", "发布会", "新品",
    "BTC", "ETH", "比特币", "以太坊", "Crypto", "加密货币", "区块链", "DeFi", "NFT",
    "股票", "A股", "美股", "港股", "IPO", "上市", "财报", "营收", "盈利",
    "美联储", "加息", "降息", "利率", "通胀", "GDP", "经济",
    "银行", "保险", "基金", "理财", "投资",
    "疫情", "口罩", "疫苗", "确诊", "政策", "法律", "监管",
    "教育", "高考", "考研", "就业", "房产", "房价"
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

# ============== 资讯聚合器 ==============
class NewsAggregator:
    def __init__(self):
        self.news_items: List[NewsItem] = []
    
    def fetch_weibo_hot(self) -> List[NewsItem]:
        """抓取微博热搜"""
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://weibo.com"}
            resp = requests.get("https://weibo.com/ajax/side/hotSearch", headers=headers, timeout=10)
            data = resp.json()
            
            if data.get("ok") == 1:
                realtime = data.get("data", {}).get("realtime", [])
                for item in realtime[:30]:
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
    
    def fetch_toutiao_hot(self) -> List[NewsItem]:
        """抓取今日头条"""
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get("https://www.toutiao.com/hot-event/hot_board/", headers=headers, timeout=10)
            
            # 尝试从响应中提取数据
            if '"board_data"' in resp.text:
                match = re.search(r'"board_data":(\[.*?\])', resp.text)
                if match:
                    board_data = json.loads(match.group(1))
                    for item in board_data[:20]:
                        items.append(NewsItem(
                            title=item.get("Title", ""),
                            source="今日头条",
                            url=f"https://www.toutiao.com{item.get('Url', '')}",
                            heat=item.get("HotScore", 0),
                            publish_time=datetime.now().strftime("%Y-%m-%d %H:%M")
                        ))
            logger.info(f"今日头条: {len(items)} 条")
        except Exception as e:
            logger.error(f"今日头条失败: {e}")
        return items
    
    def fetch_36kr(self) -> List[NewsItem]:
        """抓取36氪"""
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get("https://36kr.com/", headers=headers, timeout=10)
            
            # 强制使用UTF-8编码
            if resp.encoding == 'ISO-8859-1':
                resp.encoding = 'utf-8'
            
            # 提取热门文章
            patterns = [r'<a[^>]*href="/p/(\d+)"[^>]*>([^<]+)</a>']
            for pattern in patterns:
                matches = re.findall(pattern, resp.text)
                for pid, title in matches[:15]:
                    if title and len(title) > 5:
                        items.append(NewsItem(
                            title=title.strip(),
                            source="36Kr",
                            url=f"https://36kr.com/p/{pid}",
                            heat=5000,
                            publish_time=datetime.now().strftime("%Y-%m-%d %H:%M")
                        ))
            logger.info(f"36Kr: {len(items)} 条")
        except Exception as e:
            logger.error(f"36Kr失败: {e}")
        return items
    
    def fetch_ithome(self) -> List[NewsItem]:
        """抓取IT之家"""
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get("https://www.ithome.com/", headers=headers, timeout=10)
            
            # 强制使用UTF-8编码
            if resp.encoding == 'ISO-8859-1':
                resp.encoding = 'utf-8'
            
            # 提取热门文章
            patterns = [r'<a[^>]*href="(https://www\.ithome\.com/[^"]+)"[^>]*>([^<]+)</a>']
            for pattern in patterns:
                matches = re.findall(pattern, resp.text)
                for url, title in matches[:15]:
                    if title and len(title) > 5:
                        items.append(NewsItem(
                            title=title.strip(),
                            source="IT之家",
                            url=url,
                            heat=3000,
                            publish_time=datetime.now().strftime("%Y-%m-%d %H:%M")
                        ))
            logger.info(f"IT之家: {len(items)} 条")
        except Exception as e:
            logger.error(f"IT之家失败: {e}")
        return items
    
    def fetch_all(self) -> List[NewsItem]:
        """抓取所有源"""
        all_items = []
        
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = [
                executor.submit(self.fetch_weibo_hot),
                executor.submit(self.fetch_toutiao_hot),
                executor.submit(self.fetch_36kr),
                executor.submit(self.fetch_ithome),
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
    
    def filter_by_keywords(self, item: NewsItem) -> bool:
        """关键词筛选"""
        title = item.title.lower()
        
        for keyword in FILTER_KEYWORDS:
            if keyword.lower() in title:
                # 判断类别
                if any(k in title for k in ["ai", "gpt", "人工智能", "芯片", "手机", "电脑", "数码", "科技"]):
                    item.category = "科技"
                elif any(k in title for k in ["btc", "eth", "比特币", "加密", "股票", "美联储", "银行"]):
                    item.category = "金融"
                else:
                    item.category = "社会"
                return True
        return False
    
    def deduplicate(self) -> List[NewsItem]:
        """去重"""
        if not self.news_items:
            return []
        
        # 按热度排序
        sorted_items = sorted(self.news_items, key=lambda x: x.heat, reverse=True)
        
        # 简单去重：完全相同或高度相似的标题
        seen = set()
        result = []
        
        for item in sorted_items:
            # 简单hash去重
            title_hash = hashlib.md5(item.title.encode('utf-8')).hexdigest()[:20]
            
            # 简化：如果标题前15个字相同，也视为重复
            short_hash = hashlib.md5(item.title[:15].encode('utf-8')).hexdigest()[:10]
            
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
        
        # 1. 抓取
        self.fetch_all()
        
        # 2. 筛选
        logger.info("关键词筛选...")
        filtered = [item for item in self.news_items if self.filter_by_keywords(item)]
        self.news_items = filtered
        logger.info(f"筛选后: {len(filtered)} 条")
        
        # 3. 去重
        if len(self.news_items) > 1:
            self.deduplicate()
        
        logger.info(f"处理完成: {len(self.news_items)} 条")
        return self.news_items
    
    def format_markdown(self, items: List[NewsItem]) -> str:
        """格式化"""
        if not items:
            return "📭 暂无相关热点资讯"
        
        items = sorted(items, key=lambda x: x.heat, reverse=True)[:15]
        
        md = f"📰 **全网热点资讯**\n"
        md += f"_{datetime.now().strftime('%Y-%m-%d %H:%M')}_\n\n"
        
        for i, item in enumerate(items, 1):
            # 热度emoji
            heat_emoji = "🔴" * (3 if item.heat > 100000 else 2 if item.heat > 10000 else 1)
            
            md += f"**{i}. {item.title[:40]}**\n"
            md += f"   {item.source} {heat_emoji} · {item.heat:,}\n"
            if item.category:
                md += f"   #{item.category}\n"
            md += f"   [原文]({item.url})\n\n"
        
        md += "_小雪资讯机器人 🤖_"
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
    """早间任务"""
    logger.info("🌅 早间资讯任务...")
    agg = NewsAggregator()
    items = agg.process()
    message = agg.format_markdown(items)
    agg.send_to_telegram(message)
    return items

def run_evening():
    """晚间任务"""
    logger.info("🌙 晚间资讯任务...")
    agg = NewsAggregator()
    items = agg.process()
    message = agg.format_markdown(items)
    agg.send_to_telegram(message)
    return items

def run_test():
    """测试"""
    logger.info("🧪 测试运行...")
    agg = NewsAggregator()
    items = agg.process()
    message = agg.format_markdown(items)
    
    print("\n" + "=" * 40)
    print(message)
    print("=" * 40)
    
    # 尝试推送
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
