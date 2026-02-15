"""
爬虫基础模块

定义所有内容爬虫的抽象基类，提供通用的爬取功能和接口规范
包含请求管理、错误处理、访问频率控制等核心功能
"""

import time
import random
import logging
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, Callable
from dataclasses import dataclass, field
from enum import Enum, auto

import requests
from bs4 import BeautifulSoup


# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


class CrawlerStatus(Enum):
    """爬虫状态枚举"""
    IDLE = auto()
    RUNNING = auto()
    PAUSED = auto()
    COMPLETED = auto()
    ERROR = auto()
    CANCELLED = auto()


@dataclass
class CrawlResult:
    """爬取结果数据类"""
    success: bool
    data: Any = None
    error_message: Optional[str] = None
    metadata: Dict = field(default_factory=dict)


@dataclass
class CrawlConfig:
    """
    爬虫配置数据类
    
    增强版配置，包含更完整的请求头和反爬设置
    """
    timeout: int = 30
    retry_count: int = 3
    retry_delay: float = 2.0
    min_delay: float = 2.0
    max_delay: float = 5.0
    user_agent: str = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    headers: Dict = None
    use_proxy: bool = False
    proxy: str = None
    verify_ssl: bool = True
    
    def __post_init__(self):
        """初始化后处理 - 设置完整的请求头"""
        if self.headers is None:
            self.headers = {
                'User-Agent': self.user_agent,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
                # 关键：不要接受br(Brotli)压缩，避免解压问题
                'Accept-Encoding': 'gzip, deflate',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'none',
                'Sec-Fetch-User': '?1',
                'Cache-Control': 'max-age=0',
                'DNT': '1',
            }


class BaseCrawler(ABC):
    """
    爬虫抽象基类
    
    增强版爬虫基类，包含：
    - 更完整的请求头配置
    - 更好的编码处理
    - 更智能的重试机制
    - Cookie和Session管理
    """
    
    def __init__(self, config: Optional[CrawlConfig] = None):
        self.config = config or CrawlConfig()
        self.status = CrawlerStatus.IDLE
        self.logger = logging.getLogger(self.__class__.__name__)
        self._last_request_time = 0
        self._progress_callback: Optional[Callable[[int, int, str], None]] = None
        self._cancelled = False
        
        # 创建会话以复用连接和Cookie
        self.session = requests.Session()
        self._setup_session()
    
    def _setup_session(self):
        """配置会话"""
        # 更新请求头
        self.session.headers.update(self.config.headers)
        
        # 设置代理
        if self.config.use_proxy and self.config.proxy:
            self.session.proxies = {
                'http': self.config.proxy,
                'https': self.config.proxy
            }
        
        # 禁用SSL验证（如果需要）
        self.session.verify = self.config.verify_ssl
    
    def set_progress_callback(self, callback: Callable[[int, int, str], None]):
        """设置进度回调函数"""
        self._progress_callback = callback
    
    def _report_progress(self, current: int, total: int, message: str = ""):
        """报告进度"""
        if self._progress_callback:
            try:
                self._progress_callback(current, total, message)
            except Exception as e:
                self.logger.warning(f"进度回调执行失败: {e}")
    
    def _apply_rate_limit(self):
        """应用访问频率限制"""
        current_time = time.time()
        time_since_last = current_time - self._last_request_time
        
        delay = random.uniform(self.config.min_delay, self.config.max_delay)
        
        if time_since_last < delay and self._last_request_time > 0:
            sleep_time = delay - time_since_last
            self.logger.debug(f"应用频率限制，等待 {sleep_time:.2f} 秒")
            time.sleep(sleep_time)
        
        self._last_request_time = time.time()
    
    def _make_request(self, url: str, **kwargs) -> requests.Response:
        """
        执行HTTP请求 - 增强版
        
        包含：
        - 自动重试
        - 频率控制
        - 更好的错误处理
        - 响应验证
        """
        self._apply_rate_limit()
        
        request_kwargs = {
            'timeout': self.config.timeout,
            'allow_redirects': True,
            **kwargs
        }
        
        last_exception = None
        
        for attempt in range(self.config.retry_count):
            try:
                self.logger.info(f"请求URL: {url} (尝试 {attempt + 1}/{self.config.retry_count})")
                response = self.session.get(url, **request_kwargs)
                
                # 检查响应状态
                response.raise_for_status()
                
                # 检查响应内容是否为空
                if not response.content or len(response.content) < 100:
                    self.logger.warning(f"响应内容过短或为空: {len(response.content) if response.content else 0} bytes")
                    if attempt < self.config.retry_count - 1:
                        time.sleep(self.config.retry_delay * (attempt + 1))
                        continue
                
                return response
                
            except requests.RequestException as e:
                last_exception = e
                self.logger.warning(f"请求失败 (尝试 {attempt + 1}): {e}")
                
                if attempt < self.config.retry_count - 1:
                    retry_delay = self.config.retry_delay * (attempt + 1) + random.uniform(0, 1)
                    self.logger.info(f"{retry_delay:.1f}秒后重试...")
                    time.sleep(retry_delay)
        
        raise last_exception
    
    def _fetch_html(self, url: str, encoding: str = None) -> str:
        """
        获取网页HTML内容 - 增强版
        
        Args:
            url: 目标URL
            encoding: 指定编码（可选）
            
        Returns:
            str: HTML内容
        """
        response = self._make_request(url)
        
        # 设置编码
        if encoding:
            response.encoding = encoding
        else:
            # 首先检查响应头中的编码
            content_type = response.headers.get('Content-Type', '')
            if 'charset=' in content_type:
                # 从Content-Type提取编码
                import re
                charset_match = re.search(r'charset=([^;]+)', content_type, re.IGNORECASE)
                if charset_match:
                    response.encoding = charset_match.group(1).strip()
            
            # 如果响应编码是ISO-8859-1（默认值），尝试从内容检测
            if not response.encoding or response.encoding == 'ISO-8859-1':
                # 先尝试UTF-8解码
                try:
                    content = response.content
                    # 检查是否是有效的UTF-8
                    content.decode('utf-8')
                    response.encoding = 'utf-8'
                except UnicodeDecodeError:
                    # 尝试GBK
                    try:
                        response.content.decode('gbk')
                        response.encoding = 'gbk'
                    except UnicodeDecodeError:
                        # 使用apparent_encoding作为最后手段
                        response.encoding = response.apparent_encoding or 'utf-8'
        
        html = response.text
        
        # 验证内容
        if not html or len(html.strip()) < 100:
            raise ValueError(f"获取的HTML内容过短或为空: {len(html) if html else 0} chars")
        
        self.logger.info(f"成功获取HTML: {len(html)} 字符, 编码: {response.encoding}")
        
        return html
    
    def _parse_html(self, html: str, parser: str = 'html.parser') -> BeautifulSoup:
        """
        解析HTML内容
        
        Args:
            html: HTML字符串
            parser: 解析器类型 ('html.parser', 'lxml', 'html5lib')
            
        Returns:
            BeautifulSoup: 解析后的对象
        """
        return BeautifulSoup(html, parser)
    
    def cancel(self):
        """取消爬取操作"""
        self._cancelled = True
        self.status = CrawlerStatus.CANCELLED
        self.logger.info("爬取操作已取消")
    
    def _check_cancelled(self):
        """检查是否已取消"""
        if self._cancelled:
            raise InterruptedError("爬取操作已被用户取消")
    
    @abstractmethod
    def crawl(self, url: str, **kwargs) -> CrawlResult:
        """执行爬取操作（抽象方法）"""
        pass
    
    @abstractmethod
    def get_supported_domains(self) -> list:
        """获取支持的域名列表（抽象方法）"""
        pass
    
    def is_supported(self, url: str) -> bool:
        """检查是否支持该URL"""
        supported_domains = self.get_supported_domains()
        if not supported_domains:
            return True
        
        url_lower = url.lower()
        return any(domain in url_lower for domain in supported_domains)
