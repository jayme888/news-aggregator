#!/usr/bin/env python3
"""
全网热点资讯聚合器 - 重点Crypto/AI新闻
使用RSS订阅源
"""

import re
import hashlib
import logging
from datetime import datetime
from typing import List
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, as_completed
from xml.etree import ElementTree

import requests

# ============== 配置 ==============
TELEGRAM_BOT_TOKEN = "8374737780:AAENsa2RIlnHGHOF5YO5z5Ja3Nf5GzSqLiU"
TELEGRAM_CHAT_ID = "1801785307"

# ============== 日志 ==============
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ============== 数据类 ==============
@dataclass
class NewsItem:
    title: str
    source: str
    url: str
    heat: int = 0
    category: str = ""
    original_title: str = ""  # 英文原文

# 翻译缓存
TRANSLATION_CACHE = {}

def translate_to_chinese(text: str) -> str:
    """翻译英文到中文"""
    if not text:
        return text
    
    # 检查缓存
    if text in TRANSLATION_CACHE:
        return TRANSLATION_CACHE[text]
    
    try:
        # 使用免费MyMemory API
        url = "https://api.mymemory.translated.net/get"
        params = {"q": text, "langpair": "en|zh-CN"}
        resp = requests.get(url, params=params, timeout=5)
        
        if resp.status_code == 200:
            data = resp.json()
            if data.get("responseStatus") == 200:
                result = data.get("responseData", {}).get("translatedText", text)
                # 缓存结果
                TRANSLATION_CACHE[text] = result
                return result
    except Exception as e:
        logger.warning(f"翻译失败: {e}")
    
    return text  # 失败返回原文

# ============== 资讯聚合器 ==============
class NewsAggregator:
    def __init__(self):
        self.news_items: List[NewsItem] = []
    
    # ========== RSS源 ==========
    def fetch_rss(self, url: str, source: str, category: str = "Crypto") -> List[NewsItem]:
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get(url, headers=headers, timeout=15)
            
            # 解析RSS
            try:
                root = ElementTree.fromstring(resp.content)
                for item in root.findall(".//item"):
                    title_elem = item.find("title")
                    link_elem = item.find("link")
                    
                    if title_elem is not None and title_elem.text:
                        original_title = title_elem.text.strip()
                        link = link_elem.text if link_elem is not None and link_elem.text else url
                        
                        if 15 < len(original_title) < 150:
                            # 翻译成中文
                            translated_title = translate_to_chinese(original_title)
                            
                            items.append(NewsItem(
                                title=translated_title if translated_title != original_title else original_title,
                                source=source,
                                url=link,
                                heat=8000,
                                category=category,
                                original_title=original_title
                            ))
            except Exception as e:
                logger.error(f"RSS解析失败: {e}")
            
            logger.info(f"{source}: {len(items)} 条")
        except Exception as e:
            logger.error(f"{source}失败: {e}")
        return items
    
    def fetch_coindesk_rss(self) -> List[NewsItem]:
        return self.fetch_rss("https://www.coindesk.com/arc/outboundfeeds/rss/", "CoinDesk", "Crypto")
    
    def fetch_cointelegraph_rss(self) -> List[NewsItem]:
        return self.fetch_rss("https://cointelegraph.com/rss", "Cointelegraph", "Crypto")
    
    def fetch_bitcoin_rss(self) -> List[NewsItem]:
        return self.fetch_rss("https://news.bitcoin.com/feed/", "Bitcoin.com", "Crypto")
    
    def fetch_decrypt_rss(self) -> List[NewsItem]:
        return self.fetch_rss("https://decrypt.co/feed", "Decrypt", "Crypto")
    
    # ========== 微博 ==========
    def fetch_weibo_crypto(self) -> List[NewsItem]:
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://weibo.com"}
            resp = requests.get("https://weibo.com/ajax/side/hotSearch", headers=headers, timeout=10)
            data = resp.json()
            
            if data.get("ok") == 1:
                realtime = data.get("data", {}).get("realtime", [])
                keywords = ["比特币", "以太坊", "币", "crypto", "btc", "eth", "ai", "gpt", "大模型", "英伟达", "nvidia", "智能驾驶", "chatgpt"]
                
                for item in realtime[:50]:
                    word = item.get("word", "").lower()
                    if any(k in word for k in keywords):
                        items.append(NewsItem(
                            title=item.get("word", ""),
                            source="微博",
                            url=f"https://s.weibo.com/weibo?q={item.get('word', '')}",
                            heat=item.get("raw_hot", 0) or item.get("num", 0),
                            category="Crypto/AI"
                        ))
            logger.info(f"微博: {len(items)} 条")
        except Exception as e:
            logger.error(f"微博失败: {e}")
        return items
    
    # ========== 36氪AI ==========
    def fetch_36kr_ai(self) -> List[NewsItem]:
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get("https://www.36kr.com/information/AI/", headers=headers, timeout=10)
            
            if resp.encoding == 'ISO-8859-1':
                resp.encoding = 'utf-8'
            
            patterns = [r'<a[^>]*href="/p/(\d+)"[^>]*>([^<]+)</a>']
            
            for pattern in patterns:
                matches = re.findall(pattern, resp.text)
                for pid, title in matches[:25]:
                    title = title.strip()
                    if title and len(title) > 10:
                        items.append(NewsItem(
                            title=title,
                            source="36氪AI",
                            url=f"https://36kr.com/p/{pid}",
                            heat=7000,
                            category="AI"
                        ))
            logger.info(f"36氪AI: {len(items)} 条")
        except Exception as e:
            logger.error(f"36氪AI失败: {e}")
        return items
    
    # ========== IT之家AI ==========
    def fetch_ithome_ai(self) -> List[NewsItem]:
        items = []
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get("https://www.ithome.com/list/tag/AI", headers=headers, timeout=10)
            
            if resp.encoding == 'ISO-8859-1':
                resp.encoding = 'utf-8'
            
            patterns = [r'<a[^>]*href="(https://www\.ithome\.com/[^"]+)"[^>]*>([^<]+)</a>']
            
            for pattern in patterns:
                matches = re.findall(pattern, resp.text)
                for url, title in matches[:25]:
                    title = title.strip()
                    if title and len(title) > 10:
                        items.append(NewsItem(
                            title=title,
                            source="IT之家AI",
                            url=url,
                            heat=5000,
                            category="AI"
                        ))
            logger.info(f"IT之家AI: {len(items)} 条")
        except Exception as e:
            logger.error(f"IT之家AI失败: {e}")
        return items
    
    # ========== 全部抓取 ==========
    def fetch_all(self) -> List[NewsItem]:
        all_items = []
        
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = [
                # RSS源
                executor.submit(self.fetch_coindesk_rss),
                executor.submit(self.fetch_cointelegraph_rss),
                executor.submit(self.fetch_bitcoin_rss),
                executor.submit(self.fetch_decrypt_rss),
                # 中文源
                executor.submit(self.fetch_36kr_ai),
                executor.submit(self.fetch_ithome_ai),
                executor.submit(self.fetch_weibo_crypto),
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
    
    # ========== 处理 ==========
    def deduplicate(self) -> List[NewsItem]:
        if not self.news_items:
            return []
        
        sorted_items = sorted(self.news_items, key=lambda x: x.heat, reverse=True)
        seen = set()
        result = []
        
        for item in sorted_items:
            short_title = item.title[:25].lower()
            if short_title not in seen:
                seen.add(short_title)
                result.append(item)
        
        logger.info(f"去重: {len(self.news_items)} -> {len(result)} 条")
        self.news_items = result
        return result
    
    def process(self) -> List[NewsItem]:
        logger.info("开始抓取资讯...")
        
        self.fetch_all()
        
        # 去重
        if len(self.news_items) > 1:
            self.deduplicate()
        
        logger.info(f"处理完成: {len(self.news_items)} 条")
        return self.news_items
    
    def format_markdown(self, items: List[NewsItem]) -> str:
        if not items:
            return "📭 暂无Crypto/AI热点资讯"
        
        items = sorted(items, key=lambda x: x.heat, reverse=True)[:18]
        
        crypto_count = sum(1 for i in items if i.category == "Crypto")
        ai_count = sum(1 for i in items if i.category == "AI")
        
        md = f"📰 **Crypto/AI 热点资讯**\n"
        md += f"_{datetime.now().strftime('%Y-%m-%d %H:%M')}_\n\n"
        md += f"📊 Crypto({crypto_count}) | AI({ai_count})\n\n"
        md += "---\n\n"
        
        for i, item in enumerate(items, 1):
            heat_emoji = "🔴" * (3 if item.heat > 100000 else 2 if item.heat > 10000 else 1)
            cat_emoji = "💰" if item.category == "Crypto" else "🤖"
            
            # 显示标题
            display_title = item.title[:55]
            
            md += f"**{i}. {display_title}**\n"
            md += f"   {item.source} {heat_emoji}\n"
            md += f"   {cat_emoji} #{item.category}\n"
            md += f"   [原文]({item.url})\n\n"
        
        md += "_🤖 小雪资讯机器人_"
        return md
    
    def send_to_telegram(self, message: str) -> bool:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        data = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "Markdown"}
        
        try:
            resp = requests.post(url, json=data, timeout=30)
            return resp.status_code == 200
        except Exception as e:
            logger.error(f"推送异常: {e}")
            return False


# ============== 任务 ==============
def run_morning():
    logger.info("🌅 早间资讯...")
    agg = NewsAggregator()
    items = agg.process()
    message = agg.format_markdown(items)
    agg.send_to_telegram(message)
    return items

def run_evening():
    logger.info("🌙 晚间资讯...")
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
    
    print("\n" + "=" * 50)
    print(message)
    print("=" * 50)
    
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
