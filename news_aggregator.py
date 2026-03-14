#!/usr/bin/env python3
"""
全网热点资讯聚合器
功能：抓取多平台热点资讯 → 翻译 → 去重 → 筛选 → 定时推送
作者：小雪 🐱
"""

import os
import re
import json
import time
import hashlib
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor, as_completed

# 第三方库
import requests
from dotenv import load_dotenv
import torch
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

# ============== 配置 ==============
load_dotenv()

# Telegram 配置
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "8374737780:AAENsa2RIlnHGHOF5YO5z5Ja3Nf5GzSqLiU")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")  # 需要设置

# 抓取时间配置
MORNING_CUTOFF = "20:00"  # 前一晚8点至今
EVENING_CUTOFF = "08:00"  # 当天早8点至今

# 关键词筛选
FILTER_KEYWORDS = [
    # 科技
    "AI", "人工智能", "大模型", "ChatGPT", "GPT", "Gemini", "Claude", 
    "芯片", "半导体", "GPU", "英伟达", "NVIDIA", "AMD", "Intel", "Apple", "Google", "Microsoft",
    "Meta", "Tesla", "SpaceX", "火箭", "卫星", "5G", "6G", "元宇宙", "VR", "AR",
    "手机", "电脑", "数码", "评测", "发布会", "新品",
    # 金融
    "BTC", "ETH", "比特币", "以太坊", "Crypto", "加密货币", "区块链", "DeFi", "NFT",
    "股票", "A股", "美股", "港股", "IPO", "上市", "财报", "财报", "营收", "盈利",
    "美联储", "加息", "降息", "利率", "通胀", "GDP", "经济", "金融危机",
    "银行", "保险", "基金", "理财", "投资",
    # 社会热点
    "疫情", "口罩", "疫苗", "确诊", "阳性", "甲流", "流感",
    "地震", "洪水", "台风", "暴雨", "极端天气",
    "战争", "冲突", "国际", "外交", "峰会", "G20",
    "政策", "法律", "监管", "反腐", "扫黑",
    "教育", "高考", "考研", "就业", "裁员", "工资",
    "房产", "房价", "限购", "调控"
]

# 来源配置
SOURCES = {
    "weibo": {
        "name": "微博",
        "hot_url": "https://weibo.com/ajax/side/hotSearch",
        "enabled": True
    },
    "toutiao": {
        "name": "今日头条",
        "hot_url": "https://www.toutiao.com/hot-event/hot_board/",
        "enabled": True
    },
    "coinscope": {
        "name": "CoinScope",
        "hot_url": "https://www.coinscope.co/trending",
        "enabled": True
    },
    "coindesk": {
        "name": "CoinDesk",
        "hot_url": "https://www.coindesk.com/markets",
        "enabled": True
    },
    "cointelegraph": {
        "name": "Cointelegraph",
        "hot_url": "https://cointelegraph.com/news",
        "enabled": True
    },
    "techcrunch": {
        "name": "TechCrunch",
        "hot_url": "https://techcrunch.com/",
        "enabled": True
    },
    "theverge": {
        "name": "The Verge",
        "hot_url": "https://www.theverge.com/tech",
        "enabled": False
    }
}

# ============== 日志配置 ==============
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('news_aggregator.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ============== 数据类 ==============
@dataclass
class NewsItem:
    """资讯条目"""
    title: str
    source: str
    url: str
    heat: int  # 热度值
    publish_time: Optional[str] = None
    summary: str = ""
    translated_title: Optional[str] = None
    is_english: bool = False
    category: str = ""
    filtered: bool = False
    
    def to_dict(self):
        return asdict(self)


class NewsAggregator:
    """资讯聚合器"""
    
    def __init__(self):
        self.news_items: List[NewsItem] = []
        self.embedding_model = None
        
        # 初始化句子嵌入模型（用于去重）
        self._init_embedding_model()
    
    def _init_embedding_model(self):
        """初始化语义嵌入模型"""
        try:
            logger.info("加载语义嵌入模型...")
            self.embedding_model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
            logger.info("模型加载完成")
        except Exception as e:
            logger.warning(f"模型加载失败，将使用关键词去重: {e}")
            self.embedding_model = None
    
    # ============== 抓取部分 ==============
    def fetch_weibo_hot(self) -> List[NewsItem]:
        """抓取微博热搜"""
        items = []
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Referer": "https://weibo.com"
            }
            resp = requests.get(SOURCES["weibo"]["hot_url"], headers=headers, timeout=10)
            data = resp.json()
            
            if data.get("ok") == 1:
                realtime = data.get("data", {}).get("realtime", [])
                for i, item in enumerate(realtime[:50]):  # 取前50条
                    items.append(NewsItem(
                        title=item.get("word", ""),
                        source="微博",
                        url=f"https://s.weibo.com/weibo?q={item.get('word', '')}",
                        heat=item.get("raw_hot", 0) or item.get("num", 0),
                        publish_time=datetime.now().strftime("%Y-%m-%d %H:%M")
                    ))
            logger.info(f"微博热搜获取 {len(items)} 条")
        except Exception as e:
            logger.error(f"微博抓取失败: {e}")
        return items
    
    def fetch_toutiao_hot(self) -> List[NewsItem]:
        """抓取今日头条热搜"""
        items = []
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Referer": "https://www.toutiao.com"
            }
            resp = requests.get(SOURCES["toutiao"]["hot_url"], headers=headers, timeout=10)
            
            # 解析HTML中的数据
            match = re.search(r'window\._DATA\s*=\s*({.*?});', resp.text, re.DOTALL)
            if match:
                data = json.loads(match.group(1))
                board_data = data.get("board_data", [])
                for i, item in enumerate(board_data[:30]):
                    items.append(NewsItem(
                        title=item.get("Title", ""),
                        source="今日头条",
                        url=f"https://www.toutiao.com{a.get('Url', '')}",
                        heat=item.get("HotScore", 0),
                        publish_time=datetime.now().strftime("%Y-%m-%d %H:%M")
                    ))
            logger.info(f"今日头条获取 {len(items)} 条")
        except Exception as e:
            logger.error(f"今日头条抓取失败: {e}")
        return items
    
    def fetch_coindesk(self) -> List[NewsItem]:
        """抓取 CoinDesk"""
        items = []
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            resp = requests.get(SOURCES["coindesk"]["hot_url"], headers=headers, timeout=15)
            
            # 简单解析（实际需要根据网站结构调整）
            patterns = [
                r'<a class="card-title"[^>]*href="([^"]*)"[^>]*>([^<]*)</a>',
                r'<h3[^>]*>([^<]*)</h3>'
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, resp.text)
                for url, title in matches[:20]:
                    if title and len(title) > 5:
                        items.append(NewsItem(
                            title=title.strip(),
                            source="CoinDesk",
                            url=f"https://www.coindesk.com{url}" if url.startswith("/") else url,
                            heat=1000,  # 默认热度
                            is_english=True,
                            publish_time=datetime.now().strftime("%Y-%m-%d %H:%M")
                        ))
            logger.info(f"CoinDesk获取 {len(items)} 条")
        except Exception as e:
            logger.error(f"CoinDesk抓取失败: {e}")
        return items
    
    def fetch_cointelegraph(self) -> List[NewsItem]:
        """抓取 Cointelegraph"""
        items = []
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            resp = requests.get(SOURCES["cointelegraph"]["hot_url"], headers=headers, timeout=15)
            
            # 提取文章标题和链接
            patterns = [
                r'<a class="[^"]*post-card__title[^"]*"[^>]*href="([^"]*)"[^>]*>([^<]*)</a>',
                r'<h2[^>]*>([^<]*)</h2>'
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, resp.text)
                for url, title in matches[:20]:
                    if title and len(title) > 5:
                        items.append(NewsItem(
                            title=title.strip(),
                            source="Cointelegraph",
                            url=f"https://cointelegraph.com{url}" if url.startswith("/") else url,
                            heat=1000,
                            is_english=True,
                            publish_time=datetime.now().strftime("%Y-%m-%d %H:%M")
                        ))
            logger.info(f"Cointelegraph获取 {len(items)} 条")
        except Exception as e:
            logger.error(f"Cointelegraph抓取失败: {e}")
        return items
    
    def fetch_techcrunch(self) -> List[NewsItem]:
        """抓取 TechCrunch"""
        items = []
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            resp = requests.get(SOURCES["techcrunch"]["hot_url"], headers=headers, timeout=15)
            
            # 提取文章标题
            patterns = [
                r'<a[^>]*class="[^"]*post-title[^"]*"[^>]*href="([^"]*)"[^>]*>([^<]*)</a>',
                r'<h2[^>]*>([^<]*)</h2>'
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, resp.text)
                for url, title in matches[:15]:
                    if title and len(title) > 5:
                        items.append(NewsItem(
                            title=title.strip(),
                            source="TechCrunch",
                            url=f"https://techcrunch.com{url}" if url.startswith("/") else url,
                            heat=800,
                            is_english=True,
                            publish_time=datetime.now().strftime("%Y-%m-%d %H:%M")
                        ))
            logger.info(f"TechCrunch获取 {len(items)} 条")
        except Exception as e:
            logger.error(f"TechCrunch抓取失败: {e}")
        return items
    
    def fetch_all(self) -> List[NewsItem]:
        """并行抓取所有源"""
        all_items = []
        
        # 微博和头条用中文源
        if SOURCES["weibo"]["enabled"]:
            all_items.extend(self.fetch_weibo_hot())
        
        if SOURCES["toutiao"]["enabled"]:
            all_items.extend(self.fetch_toutiao_hot())
        
        # 加密货币和科技源
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = []
            
            if SOURCES["coindesk"]["enabled"]:
                futures.append(executor.submit(self.fetch_coindesk))
            if SOURCES["cointelegraph"]["enabled"]:
                futures.append(executor.submit(self.fetch_cointelegraph))
            if SOURCES["techcrunch"]["enabled"]:
                futures.append(executor.submit(self.fetch_techcrunch))
            
            for future in as_completed(futures):
                try:
                    items = future.result()
                    all_items.extend(items)
                except Exception as e:
                    logger.error(f"抓取任务失败: {e}")
        
        self.news_items = all_items
        logger.info(f"共获取 {len(all_items)} 条资讯")
        return all_items
    
    # ============== 处理部分 ==============
    def detect_english(self, text: str) -> bool:
        """检测是否为英文"""
        # 简单判断：超过50%的字符是ASCII字母
        ascii_count = sum(1 for c in text if ord(c) < 128 and c.isalpha())
        return ascii_count > len(text) * 0.5 if text else False
    
    def translate_title(self, title: str) -> str:
        """翻译英文标题（模拟实现）"""
        # 实际项目中可以调用 Google Translate API 或 DeepL API
        # 这里返回原标题，实际使用时替换为真实翻译
        logger.info(f"翻译标题: {title[:30]}...")
        
        # 示例：使用免费翻译API
        try:
            url = "https://api.mymemory.translated.net/get"
            params = {"q": title, "langpair": "en|zh"}
            resp = requests.get(url, params=params, timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                if data.get("responseStatus") == 200:
                    return data.get("responseData", {}).get("translatedText", title)
        except Exception as e:
            logger.warning(f"翻译失败: {e}")
        
        return title  # 失败返回原标题
    
    def filter_by_keywords(self, item: NewsItem) -> bool:
        """关键词筛选"""
        title = item.title.lower()
        
        for keyword in FILTER_KEYWORDS:
            if keyword.lower() in title:
                # 判断类别
                if any(k in title for k in ["ai", "gpt", "chatgpt", "人工智能", "大模型", "芯片", "半导体", "手机", "电脑", "数码"]):
                    item.category = "科技"
                elif any(k in title for k in ["btc", "eth", "比特币", "以太坊", "crypto", "加密", "股票", "美联储", "银行", "理财"]):
                    item.category = "金融"
                else:
                    item.category = "社会"
                return True
        
        return False
    
    def calculate_similarity(self, texts: List[str]) -> np.ndarray:
        """计算文本相似度矩阵"""
        if not texts or self.embedding_model is None:
            return np.array([])
        
        # 编码
        embeddings = self.embedding_model.encode(texts, show_progress_bar=False)
        
        # 计算余弦相似度
        similarity = cosine_similarity(embeddings)
        return similarity
    
    def deduplicate(self, threshold: float = 0.85) -> List[NewsItem]:
        """去重（语义相似度）"""
        if not self.news_items:
            return []
        
        # 先按热度排序
        sorted_items = sorted(self.news_items, key=lambda x: x.heat, reverse=True)
        
        # 提取标题
        titles = [item.title for item in sorted_items]
        
        # 计算相似度
        if self.embedding_model and len(titles) > 1:
            similarity_matrix = self.calculate_similarity(titles)
            
            # 去重
            keep_indices = []
            removed = set()
            
            for i in range(len(sorted_items)):
                if i in removed:
                    continue
                keep_indices.append(i)
                
                # 标记相似的为已删除
                for j in range(i + 1, len(sorted_items)):
                    if similarity_matrix[i][j] > threshold:
                        removed.add(j)
            
            result = [sorted_items[i] for i in keep_indices]
            logger.info(f"语义去重: {len(self.news_items)} -> {len(result)} 条")
        else:
            # 简单去重：完全相同的标题
            seen = set()
            result = []
            for item in sorted_items:
                title_hash = hashlib.md5(item.title.encode()).hexdigest()
                if title_hash not in seen:
                    seen.add(title_hash)
                    result.append(item)
            logger.info(f"简单去重: {len(self.news_items)} -> {len(result)} 条")
        
        self.news_items = result
        return result
    
    def process(self) -> List[NewsItem]:
        """完整处理流程"""
        logger.info("=" * 50)
        logger.info("开始处理资讯...")
        
        # 1. 抓取
        self.fetch_all()
        
        # 2. 检测英文并翻译
        logger.info("翻译英文标题...")
        for item in self.news_items:
            if self.detect_english(item.title):
                item.is_english = True
                item.translated_title = self.translate_title(item.title)
        
        # 3. 关键词筛选
        logger.info("关键词筛选...")
        filtered_items = []
        for item in self.news_items:
            if self.filter_by_keywords(item):
                item.filtered = True
                filtered_items.append(item)
        
        self.news_items = filtered_items
        logger.info(f"筛选后剩余 {len(filtered_items)} 条")
        
        # 4. 去重
        if len(self.news_items) > 1:
            self.deduplicate()
        
        # 5. 生成摘要
        for item in self.news_items:
            if not item.summary:
                item.summary = self.generate_summary(item)
        
        logger.info(f"处理完成，共 {len(self.news_items)} 条")
        return self.news_items
    
    def generate_summary(self, item: NewsItem) -> str:
        """生成一句话摘要"""
        # 取标题前30个字
        title = item.translated_title or item.title
        summary = title[:50]
        if len(title) > 50:
            summary += "..."
        return summary
    
    # ============== 推送部分 ==============
    def format_markdown(self, items: List[NewsItem]) -> str:
        """格式化为 Markdown"""
        if not items:
            return "📭 暂无相关热点资讯"
        
        # 按热度排序
        items = sorted(items, key=lambda x: x.heat, reverse=True)[:20]  # 最多20条
        
        md = f"# 🔥 全网热点资讯\n"
        md += f"**更新时间**: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n"
        md += f"**资讯数量**: {len(items)} 条\n\n"
        md += "---\n\n"
        
        for i, item in enumerate(items, 1):
            # 热度emoji
            if item.heat > 1000000:
                heat_emoji = "🔴🔴🔴"
            elif item.heat > 100000:
                heat_emoji = "🟠🟠"
            elif item.heat > 10000:
                heat_emoji = "🟡"
            else:
                heat_emoji = "⚪"
            
            # 来源标签
            source_tag = f"[{item.source}]"
            
            # 标题
            title = item.translated_title or item.title
            
            # 摘要
            summary = item.summary or title[:40]
            
            # 分类标签
            category = f"#{item.category}" if item.category else ""
            
            md += f"**{i}. {title}**\n"
            md += f"   - 来源: {item.source} {heat_emoji}\n"
            md += f"   - 热度: {item.heat:,}\n"
            md += f"   - 摘要: {summary}\n"
            if category:
                md += f"   - {category}\n"
            md += f"   - [查看原文]({item.url})\n\n"
        
        md += "---\n"
        md += "🤖 由小雪资讯机器人推送\n"
        
        return md
    
    def send_to_telegram(self, message: str, chat_id: str = None) -> bool:
        """发送到 Telegram"""
        if not chat_id:
            chat_id = TELEGRAM_CHAT_ID
        
        if not chat_id:
            logger.error("未设置 TELEGRAM_CHAT_ID")
            return False
        
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        data = {
            "chat_id": chat_id,
            "text": message,
            "parse_mode": "Markdown",
            "disable_web_page_preview": False
        }
        
        try:
            resp = requests.post(url, json=data, timeout=30)
            if resp.status_code == 200:
                logger.info("Telegram 推送成功")
                return True
            else:
                logger.error(f"Telegram 推送失败: {resp.text}")
                return False
        except Exception as e:
            logger.error(f"Telegram 推送异常: {e}")
            return False


# ============== 定时任务 ==============
def run_morning_task():
    """早8点任务：抓取前一晚20:00至今"""
    logger.info("🌅 执行早间任务...")
    
    aggregator = NewsAggregator()
    items = aggregator.process()
    
    # 格式化和推送
    message = aggregator.format_markdown(items)
    aggregator.send_to_telegram(message)
    
    return items


def run_evening_task():
    """晚8点任务：抓取当天08:00至今"""
    logger.info("🌙 执行晚间任务...")
    
    aggregator = NewsAggregator()
    items = aggregator.process()
    
    # 格式化和推送
    message = aggregator.format_markdown(items)
    aggregator.send_to_telegram(message)
    
    return items


def run_manual():
    """手动运行（测试用）"""
    logger.info("🔧 手动运行模式...")
    
    aggregator = NewsAggregator()
    items = aggregator.process()
    
    # 打印结果
    message = aggregator.format_markdown(items)
    print("\n" + "=" * 50)
    print(message)
    print("=" * 50)
    
    # 发送到 Telegram（如果配置了）
    if TELEGRAM_CHAT_ID:
        aggregator.send_to_telegram(message)
    
    return items


# ============== 主入口 ==============
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "morning":
            run_morning_task()
        elif command == "evening":
            run_evening_task()
        elif command == "test":
            run_manual()
        else:
            print(f"未知命令: {command}")
            print("用法:")
            print("  python news_aggregator.py morning   # 早间任务")
            print("  python news_aggregator.py evening   # 晚间任务")
            print("  python news_aggregator.py test      # 测试运行")
    else:
        run_manual()
