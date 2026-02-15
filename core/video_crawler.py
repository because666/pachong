"""
视频爬虫模块

专门用于爬取视频内容的爬虫实现
支持主流视频平台的内容获取和元数据提取
"""

import re
import json
import os
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse

from .base_crawler import BaseCrawler, CrawlResult, CrawlConfig, CrawlerStatus


@dataclass
class VideoInfo:
    """
    视频信息数据类
    
    存储视频的基本信息和元数据
    
    Attributes:
        title: 视频标题
        description: 视频描述
        duration: 视频时长（秒）
        thumbnail_url: 缩略图URL
        video_url: 视频文件URL
        upload_date: 上传日期
        uploader: 上传者
        view_count: 观看次数
        tags: 标签列表
        metadata: 其他元数据
    """
    title: str
    description: Optional[str] = None
    duration: Optional[int] = None
    thumbnail_url: Optional[str] = None
    video_url: Optional[str] = None
    upload_date: Optional[str] = None
    uploader: Optional[str] = None
    view_count: Optional[int] = None
    tags: List[str] = None
    metadata: Dict = None
    
    def __post_init__(self):
        """初始化后处理"""
        if self.tags is None:
            self.tags = []
        if self.metadata is None:
            self.metadata = {}


class VideoCrawler(BaseCrawler):
    """
    视频内容爬虫
    
    支持爬取主流视频平台的内容，包括：
    - 哔哩哔哩
    - 爱奇艺
    - 优酷
    - 腾讯视频
    - YouTube（仅用于学习演示）
    
    功能特性：
    - 自动识别视频元数据
    - 提取视频标题、描述、时长等信息
    - 支持多种视频格式
    - 遵守robots协议和访问频率限制
    """
    
    # 支持的视频平台域名
    SUPPORTED_DOMAINS = [
        # 国内主流视频平台
        'bilibili.com', 'bilibili.cn', 'b23.tv',
        'iqiyi.com', 'iqiyi.cn',
        'youku.com', 'ykimg.com',
        'qq.com', 'v.qq.com',
        'mgtv.com', 'mgtv.cn',
        'le.com', 'letv.com',
        'pptv.com', 'pptv.cn',
        'sohu.com', 'tv.sohu.com', 'my.tv.sohu.com',
        '1905.com', 'www.1905.com',
        'cntv.cn', 'cctv.com', 'tv.cctv.com',
        'baofeng.com', 'baofeng.net',
        'fun.tv', 'funshion.com',
        'kankan.com', 'kankanews.com',
        'tudou.com',
        'acfun.cn', 'acfun.tv',
        # 国际视频平台
        'youtube.com', 'youtu.be',
        'vimeo.com',
        'dailymotion.com',
        'tiktok.com',
        # 短视频平台
        'douyin.com', 'iesdouyin.com',
        'kuaishou.com', 'kuaishou.cn',
        'xiaohongshu.com',
        'weibo.com', 'weibo.cn',
    ]
    
    # 视频元数据提取规则
    METADATA_PATTERNS = {
        'title': [
            r'<meta[^>]*property=["\']og:title["\'][^>]*content=["\']([^"\']+)["\']',
            r'<meta[^>]*name=["\']title["\'][^>]*content=["\']([^"\']+)["\']',
            r'<title[^>]*>([^<]+)</title>',
            r'<h1[^>]*>([^<]+)</h1>',
        ],
        'description': [
            r'<meta[^>]*property=["\']og:description["\'][^>]*content=["\']([^"\']+)["\']',
            r'<meta[^>]*name=["\']description["\'][^>]*content=["\']([^"\']+)["\']',
        ],
        'duration': [
            r'<meta[^>]*property=["\']video:duration["\'][^>]*content=["\'](\d+)["\']',
            r'<meta[^>]*name=["\']duration["\'][^>]*content=["\'](\d+)["\']',
        ],
        'thumbnail': [
            r'<meta[^>]*property=["\']og:image["\'][^>]*content=["\']([^"\']+)["\']',
            r'<meta[^>]*name=["\']thumbnail["\'][^>]*content=["\']([^"\']+)["\']',
        ],
        'uploader': [
            r'<meta[^>]*property=["\']og:site_name["\'][^>]*content=["\']([^"\']+)["\']',
            r'<meta[^>]*name=["\']author["\'][^>]*content=["\']([^"\']+)["\']',
        ],
    }
    
    def __init__(self, config: Optional[CrawlConfig] = None):
        """
        初始化视频爬虫
        
        Args:
            config: 爬虫配置
        """
        super().__init__(config)
        self.logger.info("视频爬虫已初始化")
    
    def get_supported_domains(self) -> List[str]:
        """
        获取支持的视频平台域名
        
        Returns:
            List[str]: 支持的域名列表
        """
        return self.SUPPORTED_DOMAINS
    
    def crawl(self, url: str, **kwargs) -> CrawlResult:
        """
        爬取视频内容
        
        Args:
            url: 视频页面URL
            **kwargs: 额外参数
            
        Returns:
            CrawlResult: 爬取结果，包含视频信息
        """
        self.logger.info(f"开始爬取视频: {url}")
        self.status = CrawlerStatus.RUNNING
        
        try:
            # 检查是否支持该URL
            if not self.is_supported(url):
                return CrawlResult(
                    success=False,
                    error_message="不支持的视频平台"
                )
            
            # 报告进度
            self._report_progress(10, 100, "正在获取页面内容...")
            
            # 获取页面HTML
            html = self._fetch_html(url)
            self._check_cancelled()
            
            # 报告进度
            self._report_progress(30, 100, "正在解析视频信息...")
            
            # 提取视频信息
            video_info = self._extract_video_info(url, html)
            self._check_cancelled()
            
            # 报告进度
            self._report_progress(70, 100, "正在提取视频元数据...")
            
            # 提取更多元数据
            self._extract_metadata(html, video_info)
            self._check_cancelled()
            
            # 报告进度
            self._report_progress(90, 100, "正在处理下载链接...")
            
            # 提取视频下载链接
            video_url = self._extract_video_url(url, html)
            if video_url:
                video_info.video_url = video_url
            
            self._report_progress(100, 100, "视频信息提取完成")
            
            self.status = CrawlerStatus.COMPLETED
            self.logger.info(f"视频爬取成功: {video_info.title}")
            
            return CrawlResult(
                success=True,
                data=video_info,
                metadata={
                    'url': url,
                    'type': 'video',
                    'title': video_info.title,
                }
            )
            
        except InterruptedError:
            self.status = CrawlerStatus.CANCELLED
            return CrawlResult(
                success=False,
                error_message="爬取操作已被用户取消"
            )
            
        except Exception as e:
            self.status = CrawlerStatus.ERROR
            self.logger.error(f"视频爬取失败: {e}")
            return CrawlResult(
                success=False,
                error_message=f"爬取失败: {str(e)}"
            )
    
    def _extract_video_info(self, url: str, html: str) -> VideoInfo:
        """
        提取视频基本信息
        
        Args:
            url: 视频页面URL
            html: 页面HTML内容
            
        Returns:
            VideoInfo: 视频信息对象
        """
        # 提取标题
        title = self._extract_metadata_field(html, 'title')
        if not title:
            title = "未知视频"
        
        # 提取描述
        description = self._extract_metadata_field(html, 'description')
        
        # 提取时长
        duration_str = self._extract_metadata_field(html, 'duration')
        duration = None
        if duration_str and duration_str.isdigit():
            duration = int(duration_str)
        
        # 提取缩略图
        thumbnail_url = self._extract_metadata_field(html, 'thumbnail')
        if thumbnail_url and not thumbnail_url.startswith('http'):
            thumbnail_url = urljoin(url, thumbnail_url)
        
        # 提取上传者
        uploader = self._extract_metadata_field(html, 'uploader')
        
        return VideoInfo(
            title=title,
            description=description,
            duration=duration,
            thumbnail_url=thumbnail_url,
            uploader=uploader,
        )
    
    def _extract_metadata_field(self, html: str, field: str) -> Optional[str]:
        """
        提取元数据字段
        
        Args:
            html: HTML内容
            field: 字段名称
            
        Returns:
            Optional[str]: 字段值，如果未找到则返回None
        """
        patterns = self.METADATA_PATTERNS.get(field, [])
        
        for pattern in patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                value = match.group(1).strip()
                if value:
                    return value
        
        return None
    
    def _extract_metadata(self, html: str, video_info: VideoInfo):
        """
        提取更多元数据
        
        Args:
            html: HTML内容
            video_info: 视频信息对象
        """
        # 提取观看次数
        view_patterns = [
            r'播放[:：]\s*(\d+)',
            r'观看[:：]\s*(\d+)',
            r'view[:：]\s*(\d+)',
            r'>(\d+)<[^>]*次播放',
            r'>(\d+)<[^>]*views',
        ]
        
        for pattern in view_patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                try:
                    view_count = int(match.group(1))
                    video_info.view_count = view_count
                    break
                except ValueError:
                    continue
        
        # 提取标签
        tag_patterns = [
            r'<meta[^>]*name=["\']keywords["\'][^>]*content=["\']([^"\']+)["\']',
            r'<meta[^>]*property=["\']og:video:tag["\'][^>]*content=["\']([^"\']+)["\']',
        ]
        
        for pattern in tag_patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                tags_str = match.group(1)
                tags = [tag.strip() for tag in tags_str.split(',') if tag.strip()]
                video_info.tags.extend(tags)
                break
    
    def _extract_video_url(self, url: str, html: str) -> Optional[str]:
        """
        提取视频文件URL
        
        Args:
            url: 页面URL
            html: HTML内容
            
        Returns:
            Optional[str]: 视频文件URL，如果未找到则返回None
        """
        # 查找常见的视频URL模式
        video_patterns = [
            r'"url"[:：]\s*"([^"]*\.mp4[^"]*)"',
            r'"src"[:：]\s*"([^"]*\.mp4[^"]*)"',
            r'"video_url"[:：]\s*"([^"]*\.mp4[^"]*)"',
            r'"playUrl"[:：]\s*"([^"]*\.mp4[^"]*)"',
            r'"mp4"[:：]\s*"([^"]*\.mp4[^"]*)"',
            r'"m3u8"[:：]\s*"([^"]*\.m3u8[^"]*)"',
            r'"flv"[:：]\s*"([^"]*\.flv[^"]*)"',
        ]
        
        for pattern in video_patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                video_url = match.group(1)
                if video_url and not video_url.startswith('http'):
                    video_url = urljoin(url, video_url)
                return video_url
        
        # 尝试从JavaScript配置中提取
        js_config_patterns = [
            r'window\.__INITIAL_STATE__\s*=\s*({[^}]+})',
            r'window\.__INITIAL_DATA__\s*=\s*({[^}]+})',
            r'window\.__playinfo__\s*=\s*({[^}]+})',
        ]
        
        for pattern in js_config_patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                try:
                    config_str = match.group(1)
                    config = json.loads(config_str)
                    
                    # 尝试从配置中提取视频URL
                    video_url = self._extract_video_from_config(config)
                    if video_url:
                        return video_url
                        
                except (json.JSONDecodeError, KeyError):
                    continue
        
        return None
    
    def _extract_video_from_config(self, config: Dict) -> Optional[str]:
        """
        从JavaScript配置中提取视频URL
        
        Args:
            config: JavaScript配置对象
            
        Returns:
            Optional[str]: 视频URL，如果未找到则返回None
        """
        # 递归搜索视频URL
        def find_video_url(obj):
            if isinstance(obj, dict):
                for key, value in obj.items():
                    if isinstance(value, str):
                        if any(ext in value.lower() for ext in ['.mp4', '.m3u8', '.flv']):
                            return value
                    elif isinstance(value, (dict, list)):
                        result = find_video_url(value)
                        if result:
                            return result
            elif isinstance(obj, list):
                for item in obj:
                    result = find_video_url(item)
                    if result:
                        return result
            return None
        
        return find_video_url(config)
    
    def download_video(self, video_url: str, save_path: str, progress_callback=None) -> bool:
        """
        下载视频文件
        
        Args:
            video_url: 视频文件URL
            save_path: 保存路径
            progress_callback: 进度回调函数
            
        Returns:
            bool: 是否下载成功
        """
        try:
            self.logger.info(f"开始下载视频: {video_url}")
            
            # 获取文件大小
            response = self.session.head(video_url, timeout=self.config.timeout)
            file_size = int(response.headers.get('content-length', 0))
            
            # 下载文件
            response = self.session.get(video_url, stream=True, timeout=self.config.timeout)
            response.raise_for_status()
            
            downloaded = 0
            chunk_size = 8192
            
            with open(save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=chunk_size):
                    if self._cancelled:
                        return False
                    
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        
                        # 报告进度
                        if progress_callback and file_size > 0:
                            progress = int((downloaded / file_size) * 100)
                            progress_callback(progress)
            
            self.logger.info(f"视频下载完成: {save_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"视频下载失败: {e}")
            return False


# 创建便捷函数
def crawl_video(url: str, config: Optional[CrawlConfig] = None, progress_callback=None) -> CrawlResult:
    """
    便捷函数：爬取视频内容
    
    Args:
        url: 视频页面URL
        config: 爬虫配置
        progress_callback: 进度回调函数
        
    Returns:
        CrawlResult: 爬取结果
    """
    crawler = VideoCrawler(config)
    if progress_callback:
        crawler.set_progress_callback(progress_callback)
    return crawler.crawl(url)
