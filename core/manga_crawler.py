"""
漫画爬虫模块

专门用于爬取漫画内容的爬虫实现
支持主流漫画平台的内容获取、章节解析和图片下载
具备反爬机制和错误处理
"""

import os
import re
import time
import hashlib
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from .base_crawler import BaseCrawler, CrawlResult, CrawlConfig, CrawlerStatus


@dataclass
class MangaImage:
    """漫画图片数据类"""
    url: str
    filename: str = ""
    page_number: int = 0
    downloaded: bool = False
    local_path: Optional[str] = None
    error_message: Optional[str] = None


@dataclass
class MangaChapter:
    """漫画章节数据类"""
    title: str
    url: str
    chapter_number: int = 0
    images: List[MangaImage] = field(default_factory=list)
    total_images: int = 0
    downloaded_images: int = 0
    downloaded: bool = False
    error_message: Optional[str] = None


@dataclass
class MangaInfo:
    """漫画信息数据类"""
    title: str
    author: Optional[str] = None
    description: Optional[str] = None
    cover_url: Optional[str] = None
    status: Optional[str] = None  # 连载中/已完结
    tags: List[str] = field(default_factory=list)
    chapters: List[MangaChapter] = field(default_factory=list)
    total_chapters: int = 0
    metadata: Dict = field(default_factory=dict)


class MangaCrawler(BaseCrawler):
    """
    漫画内容爬虫
    
    支持爬取主流漫画平台的内容
    包含图片下载、章节管理和错误处理
    """
    
    # 支持的漫画平台域名
    SUPPORTED_DOMAINS = [
        # 腾讯动漫
        'ac.qq.com', 'm.ac.qq.com',
        # 快看漫画
        'kuaikanmanhua.com', 'www.kuaikanmanhua.com',
        # 哔哩哔哩漫画
        'manga.bilibili.com',
        # 漫画柜
        'manhuagui.com', 'www.manhuagui.com',
        # 动漫之家
        'dmzj.com', 'www.dmzj.com', 'm.dmzj.com',
        # 有妖气
        'u17.com', 'www.u17.com',
        # 漫画台
        'manhuatai.com', 'www.manhuatai.com',
        # 看漫画
        'kanman.com', 'www.kanman.com',
        # 好多漫
        'haoduoman.com', 'www.haoduoman.com',
        # 其他常见漫画网站
        'manhua.dmzj.com',
        'mangafox.me', 'www.mangafox.me',
        'mangareader.net', 'www.mangareader.net',
        'mangapanda.com', 'www.mangapanda.com',
    ]
    
    def __init__(self, config: Optional[CrawlConfig] = None):
        super().__init__(config)
        self.logger.info("漫画爬虫已初始化")
        self.download_dir: Optional[str] = None
    
    def get_supported_domains(self) -> List[str]:
        return self.SUPPORTED_DOMAINS
    
    def crawl(self, url: str, **kwargs) -> CrawlResult:
        """
        爬取漫画内容
        
        Args:
            url: 漫画页面URL
            download_images: 是否下载图片
            max_chapters: 最大下载章节数
            download_dir: 图片保存目录
        """
        self.logger.info(f"开始爬取漫画: {url}")
        self.status = CrawlerStatus.RUNNING
        
        try:
            # 检查是否支持该URL
            if not self.is_supported(url):
                return CrawlResult(
                    success=False,
                    error_message="不支持的漫画平台"
                )
            
            download_images = kwargs.get('download_images', False)
            max_chapters = kwargs.get('max_chapters', None)
            self.download_dir = kwargs.get('download_dir', None)
            
            self._report_progress(10, 100, "正在获取页面内容...")
            
            # 获取页面HTML
            html = self._fetch_html(url)
            self._check_cancelled()
            
            # 解析HTML
            soup = self._parse_html(html)
            
            self._report_progress(30, 100, "正在解析漫画信息...")
            
            # 提取漫画信息
            manga_info = self._extract_manga_info(url, soup, html)
            self._check_cancelled()
            
            self.logger.info(f"提取到漫画信息: 标题={manga_info.title}, 作者={manga_info.author}")
            
            self._report_progress(50, 100, "正在提取章节列表...")
            
            # 提取章节列表
            chapters = self._extract_chapters(url, soup, html)
            manga_info.chapters = chapters
            manga_info.total_chapters = len(chapters)
            self._check_cancelled()
            
            self.logger.info(f"提取到 {len(chapters)} 个章节")
            
            # 如果需要下载图片
            if download_images and chapters:
                self._report_progress(60, 100, "开始下载章节图片...")
                
                # 创建下载目录 - 优先使用用户指定的路径
                if self.download_dir:
                    # 用户指定了路径，在该路径下创建漫画子目录
                    download_path = Path(self.download_dir) / manga_info.title
                    download_path.mkdir(parents=True, exist_ok=True)
                    self.download_dir = str(download_path)
                else:
                    # 使用默认路径
                    self.download_dir = self._create_download_dir(manga_info.title)
                
                total = min(len(chapters), max_chapters) if max_chapters else len(chapters)
                
                for i, chapter in enumerate(chapters[:total]):
                    self._check_cancelled()
                    
                    try:
                        self._download_chapter_images(chapter)
                        progress = 60 + int((i + 1) / total * 35)
                        self._report_progress(
                            progress, 100, 
                            f"已下载: {chapter.title} ({chapter.downloaded_images}/{chapter.total_images}张)"
                        )
                    except Exception as e:
                        self.logger.warning(f"下载章节失败 {chapter.title}: {e}")
                        chapter.error_message = str(e)
            
            self._report_progress(100, 100, "漫画信息提取完成")
            
            self.status = CrawlerStatus.COMPLETED
            self.logger.info(f"漫画爬取成功: {manga_info.title}")
            
            return CrawlResult(
                success=True,
                data=manga_info,
                metadata={
                    'url': url,
                    'type': 'manga',
                    'title': manga_info.title,
                    'author': manga_info.author,
                    'total_chapters': manga_info.total_chapters,
                    'download_dir': self.download_dir,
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
            self.logger.error(f"漫画爬取失败: {e}", exc_info=True)
            return CrawlResult(
                success=False,
                error_message=f"爬取失败: {str(e)}"
            )
    
    def _extract_manga_info(self, url: str, soup: BeautifulSoup, html: str) -> MangaInfo:
        """提取漫画基本信息"""
        title = self._extract_title(soup, html)
        if not title:
            title = "未知漫画"
        
        author = self._extract_author(soup, html)
        description = self._extract_description(soup, html)
        cover_url = self._extract_cover(soup, url)
        status = self._extract_status(soup, html)
        tags = self._extract_tags(soup, html)
        
        return MangaInfo(
            title=title,
            author=author,
            description=description,
            cover_url=cover_url,
            status=status,
            tags=tags,
        )
    
    def _extract_title(self, soup: BeautifulSoup, html: str) -> Optional[str]:
        """提取漫画标题"""
        # 策略1: meta标签
        meta_selectors = [
            ('meta', {'property': 'og:title'}),
            ('meta', {'name': 'title'}),
        ]
        
        for tag, attrs in meta_selectors:
            elem = soup.find(tag, attrs=attrs)
            if elem and elem.get('content'):
                return elem['content'].strip()
        
        # 策略2: h1标签
        h1 = soup.find('h1')
        if h1:
            return h1.get_text(strip=True)
        
        # 策略3: title标签
        title_tag = soup.find('title')
        if title_tag:
            title = title_tag.get_text(strip=True)
            # 清理后缀
            suffixes = ['- 漫画', '_漫画', '漫画 -', '|', '-']
            for suffix in suffixes:
                if suffix in title:
                    title = title.split(suffix)[0]
            return title.strip()
        
        return None
    
    def _extract_author(self, soup: BeautifulSoup, html: str) -> Optional[str]:
        """提取作者信息"""
        # 常见选择器
        selectors = [
            '.author',
            '#author',
            '[class*="author"]',
            '[class*="artist"]',
        ]
        
        for selector in selectors:
            elem = soup.select_one(selector)
            if elem:
                text = elem.get_text(strip=True)
                text = re.sub(r'^作者[：:]?\s*', '', text)
                if text:
                    return text
        
        # meta标签
        meta = soup.find('meta', property='og:novel:author')
        if meta and meta.get('content'):
            return meta['content'].strip()
        
        return None
    
    def _extract_description(self, soup: BeautifulSoup, html: str) -> Optional[str]:
        """提取漫画描述"""
        # meta标签
        meta = soup.find('meta', property='og:description')
        if meta and meta.get('content'):
            return meta['content'].strip()
        
        # 常见选择器
        selectors = [
            '.description',
            '#description',
            '.summary',
            '.intro',
            '[class*="description"]',
            '[class*="summary"]',
        ]
        
        for selector in selectors:
            elem = soup.select_one(selector)
            if elem:
                text = elem.get_text(strip=True)
                if len(text) > 10:
                    return text
        
        return None
    
    def _extract_cover(self, soup: BeautifulSoup, base_url: str) -> Optional[str]:
        """提取封面图片"""
        # meta标签
        meta = soup.find('meta', property='og:image')
        if meta and meta.get('content'):
            cover_url = meta['content']
            if not cover_url.startswith('http'):
                cover_url = urljoin(base_url, cover_url)
            return cover_url
        
        # 常见选择器
        selectors = [
            '.cover img',
            '#cover img',
            '.manga-cover img',
            '[class*="cover"] img',
        ]
        
        for selector in selectors:
            img = soup.select_one(selector)
            if img and img.get('src'):
                cover_url = img['src']
                if not cover_url.startswith('http'):
                    cover_url = urljoin(base_url, cover_url)
                return cover_url
        
        return None
    
    def _extract_status(self, soup: BeautifulSoup, html: str) -> Optional[str]:
        """提取连载状态"""
        selectors = [
            '.status',
            '#status',
            '[class*="status"]',
        ]
        
        for selector in selectors:
            elem = soup.select_one(selector)
            if elem:
                return elem.get_text(strip=True)
        
        # 从文本匹配
        if '连载中' in html:
            return '连载中'
        elif '已完结' in html or '完结' in html:
            return '已完结'
        
        return None
    
    def _extract_tags(self, soup: BeautifulSoup, html: str) -> List[str]:
        """提取标签"""
        tags = []
        
        # meta标签
        meta = soup.find('meta', property='og:novel:category')
        if meta and meta.get('content'):
            tags_str = meta['content']
            tags = [t.strip() for t in re.split(r'[,，;；]', tags_str) if t.strip()]
        
        # 常见选择器
        selectors = [
            '.tag',
            '.tags',
            '[class*="tag"]',
            '[class*="genre"]',
        ]
        
        for selector in selectors:
            elems = soup.select(selector)
            for elem in elems:
                text = elem.get_text(strip=True)
                if text and text not in tags:
                    tags.append(text)
        
        return tags[:10]
    
    def _extract_chapters(self, url: str, soup: BeautifulSoup, html: str) -> List[MangaChapter]:
        """提取章节列表"""
        chapters = []
        seen_urls = set()
        
        # 常见章节列表选择器
        list_selectors = [
            '#chapter-list',
            '.chapter-list',
            '#catalog',
            '.catalog',
            '.chapter-list-box',
            '[class*="chapter-list"]',
            '[class*="catalog"]',
            '[class*="episode-list"]',
        ]
        
        for selector in list_selectors:
            containers = soup.select(selector)
            for container in containers:
                links = container.find_all('a', href=True)
                for link in links:
                    chapter_url = link.get('href', '')
                    chapter_title = link.get_text(strip=True)
                    
                    if not chapter_url or not chapter_title:
                        continue
                    
                    # 规范化URL
                    if not chapter_url.startswith('http'):
                        chapter_url = urljoin(url, chapter_url)
                    
                    # 去重
                    if chapter_url in seen_urls:
                        continue
                    seen_urls.add(chapter_url)
                    
                    # 过滤非章节链接
                    if self._is_chapter_link(chapter_title, chapter_url):
                        chapter = MangaChapter(
                            title=chapter_title,
                            url=chapter_url,
                            chapter_number=len(chapters) + 1
                        )
                        chapters.append(chapter)
                
                if chapters:
                    break
            
            if chapters:
                break
        
        # 如果没有找到，尝试从整个页面提取
        if not chapters:
            chapters = self._extract_chapters_from_page(url, soup)
        
        return chapters
    
    def _is_chapter_link(self, title: str, url: str) -> bool:
        """判断是否为章节链接"""
        # 标题包含章节特征
        chapter_patterns = [
            r'第[一二三四五六七八九十百千零\d]+话',
            r'第[一二三四五六七八九十百千零\d]+章',
            r'第\d+话',
            r'第\d+章',
            r'\d+话',
            r'\d+章',
            r'[Ee]pisode\s*\d+',
            r'[Cc]hapter\s*\d+',
        ]
        
        for pattern in chapter_patterns:
            if re.search(pattern, title):
                return True
        
        # URL包含章节特征
        url_patterns = [
            r'/chapter[_/]\d+',
            r'/\d+\.html?$',
            r'/ep?\d+',
        ]
        
        for pattern in url_patterns:
            if re.search(pattern, url, re.IGNORECASE):
                return True
        
        return False
    
    def _extract_chapters_from_page(self, url: str, soup: BeautifulSoup) -> List[MangaChapter]:
        """从整个页面提取章节链接"""
        chapters = []
        seen_urls = set()
        
        all_links = soup.find_all('a', href=True)
        
        for link in all_links:
            chapter_url = link.get('href', '')
            chapter_title = link.get_text(strip=True)
            
            if not chapter_url or not chapter_title:
                continue
            
            if len(chapter_title) < 2 or len(chapter_title) > 50:
                continue
            
            # 规范化URL
            if not chapter_url.startswith('http'):
                chapter_url = urljoin(url, chapter_url)
            
            # 去重
            if chapter_url in seen_urls:
                continue
            seen_urls.add(chapter_url)
            
            # 检查是否为章节链接
            if self._is_chapter_link(chapter_title, chapter_url):
                chapter = MangaChapter(
                    title=chapter_title,
                    url=chapter_url,
                    chapter_number=len(chapters) + 1
                )
                chapters.append(chapter)
        
        return chapters
    
    def _download_chapter_images(self, chapter: MangaChapter) -> None:
        """下载章节图片"""
        try:
            self.logger.info(f"开始下载章节图片: {chapter.title} - {chapter.url}")
            
            # 获取章节页面
            html = self._fetch_html(chapter.url)
            soup = self._parse_html(html)
            
            # 提取图片URL
            image_urls = self._extract_image_urls(soup, chapter.url)
            
            if not image_urls:
                chapter.error_message = "未找到图片"
                self.logger.warning(f"章节未找到图片: {chapter.title}")
                return
            
            chapter.total_images = len(image_urls)
            chapter.images = []
            
            self.logger.info(f"章节 {chapter.title} 共找到 {len(image_urls)} 张图片")
            
            # 创建章节目录
            chapter_dir = self._create_chapter_dir(chapter)
            self.logger.info(f"章节目录: {chapter_dir}")
            
            # 下载每张图片
            for i, img_url in enumerate(image_urls, 1):
                self._check_cancelled()
                
                try:
                    # 生成文件名
                    ext = self._get_image_extension(img_url)
                    filename = f"{i:03d}{ext}"
                    
                    image = MangaImage(
                        url=img_url,
                        filename=filename,
                        page_number=i
                    )
                    
                    self.logger.info(f"[{i}/{len(image_urls)}] 下载图片: {img_url[:60]}...")
                    
                    # 下载图片
                    local_path = self._download_image(img_url, chapter_dir, filename)
                    
                    if local_path:
                        image.downloaded = True
                        image.local_path = local_path
                        chapter.downloaded_images += 1
                        self.logger.info(f"图片下载成功: {local_path}")
                    else:
                        image.error_message = "下载失败"
                        self.logger.warning(f"图片下载失败: {img_url}")
                    
                    chapter.images.append(image)
                    
                    # 添加延迟避免反爬
                    time.sleep(random.uniform(0.5, 1.5))
                    
                except Exception as e:
                    self.logger.warning(f"下载图片失败 {img_url}: {e}")
                    chapter.images.append(MangaImage(
                        url=img_url,
                        filename=filename,
                        page_number=i,
                        error_message=str(e)
                    ))
            
            chapter.downloaded = chapter.downloaded_images == chapter.total_images
            self.logger.info(f"章节 {chapter.title} 下载完成: {chapter.downloaded_images}/{chapter.total_images}")
            
        except Exception as e:
            self.logger.error(f"下载章节图片失败 {chapter.title}: {e}")
            chapter.error_message = str(e)
    
    def _extract_image_urls(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """从页面提取图片URL"""
        image_urls = []
        
        # 常见图片容器选择器
        container_selectors = [
            '.comic-cont',
            '#comic-cont',
            '.manga-page',
            '.chapter-content',
            '#chapter-content',
            '.read-content',
            '.chapter-images',  # 好多漫网站使用
            '[class*="comic"]',
            '[class*="manga"]',
            '[class*="chapter"]',
        ]
        
        for selector in container_selectors:
            container = soup.select_one(selector)
            if container:
                # 首先尝试从img标签提取
                imgs = container.find_all('img')
                for img in imgs:
                    # 尝试多种可能的图片源属性
                    src = (img.get('data-original') or 
                           img.get('data-src') or 
                           img.get('data-url') or
                           img.get('src'))
                    if src:
                        # 处理相对URL
                        if not src.startswith('http'):
                            src = urljoin(base_url, src)
                        # 过滤非图片链接和占位图
                        if self._is_image_url(src) and not self._is_placeholder_image(src):
                            image_urls.append(src)
                
                # 好多漫网站：从div的data-original属性提取
                if not image_urls:
                    divs_with_data = container.find_all(['div', 'span', 'a'], attrs={'data-original': True})
                    for elem in divs_with_data:
                        src = elem.get('data-original')
                        if src:
                            if not src.startswith('http'):
                                src = urljoin(base_url, src)
                            if self._is_image_url(src) and not self._is_placeholder_image(src):
                                image_urls.append(src)
                
                if image_urls:
                    self.logger.info(f"从选择器 '{selector}' 提取到 {len(image_urls)} 个图片URL")
                    break
        
        # 如果没有找到，尝试从整个页面提取
        if not image_urls:
            self.logger.info("从容器未找到图片，尝试从整个页面提取...")
            
            # 方法1: 从所有img标签提取
            all_imgs = soup.find_all('img')
            for img in all_imgs:
                src = (img.get('data-original') or 
                       img.get('data-src') or 
                       img.get('data-url') or
                       img.get('src'))
                if src:
                    if not src.startswith('http'):
                        src = urljoin(base_url, src)
                    if self._is_image_url(src) and not self._is_placeholder_image(src):
                        # 过滤小图标
                        width = img.get('width')
                        if width and int(width) < 200:
                            continue
                        image_urls.append(src)
            
            # 方法2: 好多漫网站 - 从所有带data-original属性的元素提取
            if not image_urls:
                self.logger.info("尝试从data-original属性提取...")
                all_data_original = soup.find_all(attrs={'data-original': True})
                for elem in all_data_original:
                    src = elem.get('data-original')
                    if src and src.startswith('http'):
                        if self._is_image_url(src) and not self._is_placeholder_image(src):
                            image_urls.append(src)
        
        # 去重并保持顺序
        seen = set()
        unique_urls = []
        for url in image_urls:
            if url not in seen:
                seen.add(url)
                unique_urls.append(url)
        
        return unique_urls
    
    def _is_image_url(self, url: str) -> bool:
        """判断URL是否为图片"""
        image_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.svg']
        url_lower = url.lower()
        return any(ext in url_lower for ext in image_extensions)
    
    def _is_placeholder_image(self, url: str) -> bool:
        """判断是否为占位图或加载图"""
        placeholder_keywords = [
            'loading', 'placeholder', 'blank', 'empty', 'default',
            'lazyload', 'preload', 'spinner', 'ajax-loader'
        ]
        url_lower = url.lower()
        return any(keyword in url_lower for keyword in placeholder_keywords)
    
    def _get_image_extension(self, url: str) -> str:
        """获取图片扩展名"""
        url_lower = url.lower()
        for ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp']:
            if ext in url_lower:
                return ext if ext != '.jpeg' else '.jpg'
        return '.jpg'
    
    def _create_download_dir(self, manga_title: str) -> str:
        """创建漫画下载目录"""
        # 清理标题中的非法字符
        safe_title = re.sub(r'[\\/*?:"<>|]', '_', manga_title)
        
        # 使用用户文档目录
        documents_path = Path.home() / "Documents"
        if not documents_path.exists():
            documents_path = Path.home()
        
        download_dir = documents_path / "漫画下载" / safe_title
        download_dir.mkdir(parents=True, exist_ok=True)
        
        return str(download_dir)
    
    def _create_chapter_dir(self, chapter: MangaChapter) -> str:
        """创建章节目录"""
        # 清理章节标题
        safe_title = re.sub(r'[\\/*?:"<>|]', '_', chapter.title)
        safe_title = safe_title[:50]  # 限制长度
        
        dir_name = f"{chapter.chapter_number:03d}_{safe_title}"
        chapter_dir = Path(self.download_dir) / dir_name
        chapter_dir.mkdir(parents=True, exist_ok=True)
        
        return str(chapter_dir)
    
    def _download_image(self, url: str, save_dir: str, filename: str) -> Optional[str]:
        """下载单张图片"""
        try:
            # 应用频率限制
            self._apply_rate_limit()
            
            # 设置图片请求头
            headers = {
                'User-Agent': self.config.user_agent,
                'Accept': 'image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                'Referer': url,  # 某些网站需要Referer
            }
            
            self.logger.info(f"开始下载图片: {url}")
            response = self.session.get(url, headers=headers, timeout=self.config.timeout)
            response.raise_for_status()
            
            # 检查响应内容大小
            content_length = len(response.content)
            if content_length < 100:
                self.logger.warning(f"图片内容过小 ({content_length} bytes)，可能是无效图片: {url}")
                return None
            
            # 检查内容类型
            content_type = response.headers.get('Content-Type', '')
            self.logger.info(f"图片内容类型: {content_type}, 大小: {content_length} bytes")
            
            # 保存图片
            save_path = os.path.join(save_dir, filename)
            with open(save_path, 'wb') as f:
                f.write(response.content)
            
            # 验证文件是否成功写入
            if os.path.exists(save_path):
                file_size = os.path.getsize(save_path)
                if file_size > 0:
                    self.logger.info(f"图片已成功保存: {save_path} ({file_size} bytes)")
                    return save_path
                else:
                    self.logger.warning(f"保存的文件大小为0: {save_path}")
                    return None
            else:
                self.logger.warning(f"文件未成功创建: {save_path}")
                return None
            
        except Exception as e:
            self.logger.warning(f"下载图片失败 {url}: {e}")
            return None


# 便捷函数
def crawl_manga(url: str, config: Optional[CrawlConfig] = None,
                download_images: bool = False,
                max_chapters: Optional[int] = None,
                download_dir: Optional[str] = None,
                progress_callback=None) -> CrawlResult:
    """便捷函数：爬取漫画内容"""
    crawler = MangaCrawler(config)
    if progress_callback:
        crawler.set_progress_callback(progress_callback)
    return crawler.crawl(
        url,
        download_images=download_images,
        max_chapters=max_chapters,
        download_dir=download_dir
    )
