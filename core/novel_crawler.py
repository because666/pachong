"""
小说爬虫模块 - 增强版

专门用于爬取小说内容的爬虫实现
支持主流小说平台的内容获取和章节解析
"""

import re
import os
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup

from .base_crawler import BaseCrawler, CrawlResult, CrawlConfig, CrawlerStatus


@dataclass
class ChapterInfo:
    """章节信息数据类"""
    title: str
    url: str
    content: str = ""
    chapter_number: int = 0


@dataclass
class NovelInfo:
    """小说信息数据类"""
    title: str
    author: Optional[str] = None
    description: Optional[str] = None
    cover_url: Optional[str] = None
    chapters: List[ChapterInfo] = field(default_factory=list)
    total_chapters: int = 0
    tags: List[str] = field(default_factory=list)
    status: Optional[str] = None
    metadata: Dict = field(default_factory=dict)


class NovelCrawler(BaseCrawler):
    """
    小说内容爬虫 - 增强版
    
    支持爬取主流小说平台的内容
    包含更强大的数据提取规则和错误处理
    """
    
    # 支持的小说平台域名
    SUPPORTED_DOMAINS = [
        'qidian.com', 'qidian.cn',
        'zongheng.com', 'zongheng.cn',
        '17k.com', '17k.net',
        'jjwxc.net', 'jjwxc.com',
        'hongxiu.com', 'hongxiu.cn',
        'readnovel.com',
        # 笔趣阁系列
        'bequke.com', 'bequge.com', 'biquge.com', 'biquge.co', 'biquge.tv',
        'biquge.tw', 'biquge.la', 'biquge.app', 'biquge.info', 'biquge.org',
        'biquge.vip', 'biquge.xyz', 'biquge.me', 'biquge.cc', 'biquge.io',
        'biquge8.com', 'biquge9.com', 'biquge365.com', 'biquge5200.com',
        'xbiquge.la', 'xbiquge.so', 'xbiquge.tw', 'xbiquge.cc',
        # 其他小说网站
        'shuquge.com', 'shumilou.com', 'shumilou.co',
        'yuedu88.com', 'yuedu88.net',
        'biquyun.com', 'biquyun.net',
        'biqudu.com', 'biqudu.net',
        'biqugek.com', 'biqugew.com',
        'biquge0.com', 'biquge001.com',
        'biquge7.com', 'biquge8.cc',
        'biquge9.cc', 'biquge99.cc',
        'biquge5200.cc', 'biquge5200.net',
        'biqugege.com', 'biqugeg.com',
        'biqugem.com', 'biqugem.net',
        'biqugetv.com', 'biqugetv.net',
        'biqugewu.com', 'biqugewu.net',
        'biqugex.com', 'biqugex.net',
        'biqugexx.com', 'biqugexx.net',
        'biqugez.com', 'biqugez.net',
        'biqugezw.com', 'biqugezw.net',
    ]
    
    def __init__(self, config: Optional[CrawlConfig] = None):
        super().__init__(config)
        self.logger.info("小说爬虫已初始化（增强版）")
    
    def get_supported_domains(self) -> List[str]:
        return self.SUPPORTED_DOMAINS
    
    def crawl(self, url: str, **kwargs) -> CrawlResult:
        """
        爬取小说内容 - 增强版
        """
        self.logger.info(f"开始爬取小说: {url}")
        self.status = CrawlerStatus.RUNNING
        
        try:
            # 检查是否支持该URL
            if not self.is_supported(url):
                return CrawlResult(
                    success=False,
                    error_message="不支持的小说平台"
                )
            
            max_chapters = kwargs.get('max_chapters', None)
            download_content = kwargs.get('download_content', False)
            
            self._report_progress(10, 100, "正在获取页面内容...")
            
            # 获取页面HTML
            html = self._fetch_html(url)
            self._check_cancelled()
            
            # 解析HTML
            soup = self._parse_html(html)
            
            self._report_progress(30, 100, "正在解析小说信息...")
            
            # 提取小说信息
            novel_info = self._extract_novel_info(url, soup, html)
            self._check_cancelled()
            
            self.logger.info(f"提取到小说信息: 标题={novel_info.title}, 作者={novel_info.author}")
            
            self._report_progress(50, 100, "正在提取章节列表...")
            
            # 提取章节列表
            chapters = self._extract_chapters(url, soup, html)
            novel_info.chapters = chapters
            novel_info.total_chapters = len(chapters)
            self._check_cancelled()
            
            self.logger.info(f"提取到 {len(chapters)} 个章节")
            
            # 如果需要下载章节内容
            if download_content and chapters:
                self._report_progress(60, 100, "开始下载章节内容...")
                
                total = min(len(chapters), max_chapters) if max_chapters else len(chapters)
                
                for i, chapter in enumerate(chapters[:total]):
                    self._check_cancelled()
                    
                    try:
                        chapter.content = self._fetch_chapter_content(chapter.url)
                        progress = 60 + int((i + 1) / total * 35)
                        self._report_progress(progress, 100, f"已下载: {chapter.title}")
                    except Exception as e:
                        self.logger.warning(f"下载章节失败 {chapter.title}: {e}")
                        chapter.content = f"[下载失败: {str(e)}]"
            
            self._report_progress(100, 100, "小说信息提取完成")
            
            self.status = CrawlerStatus.COMPLETED
            self.logger.info(f"小说爬取成功: {novel_info.title}")
            
            return CrawlResult(
                success=True,
                data=novel_info,
                metadata={
                    'url': url,
                    'type': 'novel',
                    'title': novel_info.title,
                    'author': novel_info.author,
                    'total_chapters': novel_info.total_chapters,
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
            self.logger.error(f"小说爬取失败: {e}", exc_info=True)
            return CrawlResult(
                success=False,
                error_message=f"爬取失败: {str(e)}"
            )
    
    def _extract_novel_info(self, url: str, soup: BeautifulSoup, html: str) -> NovelInfo:
        """
        提取小说基本信息 - 增强版
        
        使用多种策略提取，包括meta标签、特定class/id选择器等
        """
        # 提取标题 - 多种策略
        title = self._extract_title(soup, html)
        if not title:
            title = "未知小说"
        
        # 提取作者
        author = self._extract_author(soup, html)
        
        # 提取描述
        description = self._extract_description(soup, html)
        
        # 提取封面
        cover_url = self._extract_cover(soup, url)
        
        # 提取状态
        status = self._extract_status(soup, html)
        
        # 提取标签
        tags = self._extract_tags(soup, html)
        
        return NovelInfo(
            title=title,
            author=author,
            description=description,
            cover_url=cover_url,
            status=status,
            tags=tags,
        )
    
    def _extract_title(self, soup: BeautifulSoup, html: str) -> Optional[str]:
        """提取标题 - 多种策略"""
        # 策略1: 针对笔趣阁特定结构 - div.booktitle > h1
        booktitle = soup.find('div', class_='booktitle')
        if booktitle:
            h1 = booktitle.find('h1')
            if h1:
                # 可能是a标签或纯文本
                a = h1.find('a')
                if a:
                    title = a.get_text(strip=True)
                else:
                    title = h1.get_text(strip=True)
                if title:
                    return title
        
        # 策略2: 从meta标签提取
        meta_selectors = [
            ('meta', {'property': 'og:title'}),
            ('meta', {'name': 'title'}),
            ('meta', {'property': 'og:novel:title'}),
        ]
        
        for tag, attrs in meta_selectors:
            elem = soup.find(tag, attrs=attrs)
            if elem and elem.get('content'):
                title = elem['content'].strip()
                if title and title != 'Unknown':
                    return title
        
        # 策略3: 从h1标签提取
        h1 = soup.find('h1')
        if h1:
            # 检查是否是a标签
            a = h1.find('a')
            if a:
                title = a.get_text(strip=True)
            else:
                title = h1.get_text(strip=True)
            if title:
                return title
        
        # 策略4: 从title标签提取并清理
        title_tag = soup.find('title')
        if title_tag:
            title = title_tag.get_text(strip=True)
            # 清理常见后缀 - 扩展列表
            suffixes = [
                '_笔趣阁', ' - 笔趣阁', '最新章节,', '无弹窗',
                '_起点中文网', '_小说', '_最新章节',
                ' - 起点中文网', ' - 小说', ' - 最新章节',
                '_全文免费阅读', ' - 全文免费阅读',
            ]
            for suffix in suffixes:
                if suffix in title:
                    title = title.split(suffix)[0]
            if title:
                return title.strip()
        
        # 策略5: 针对笔趣阁等网站的特定选择器
        book_name_selectors = [
            '.book-name',
            '#bookname',
            '.bookname',
            '[class*="book-title"]',
            '[class*="book_name"]',
        ]
        for selector in book_name_selectors:
            elem = soup.select_one(selector)
            if elem:
                title = elem.get_text(strip=True)
                if title:
                    return title
        
        # 策略6: 正则表达式
        patterns = [
            r'<meta[^>]*property=["\']og:title["\'][^>]*content=["\']([^"\']+)["\']',
            r'<meta[^>]*property=["\']og:novel:title["\'][^>]*content=["\']([^"\']+)["\']',
            r'<h1[^>]*>(?:<a[^>]*>)?([^<]+)(?:</a>)?</h1>',
        ]
        for pattern in patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        return None
    
    def _extract_author(self, soup: BeautifulSoup, html: str) -> Optional[str]:
        """提取作者 - 多种策略"""
        # 策略1: 针对笔趣阁特定结构 - div.booktitle > h2
        booktitle = soup.find('div', class_='booktitle')
        if booktitle:
            h2 = booktitle.find('h2')
            if h2:
                # 可能是a标签或纯文本
                a = h2.find('a')
                if a:
                    author = a.get_text(strip=True)
                else:
                    author = h2.get_text(strip=True)
                if author:
                    return author
        
        # 策略2: 从title标签提取 - 笔趣阁格式: 小说名无弹窗(作者名)-笔趣阁
        title_tag = soup.find('title')
        if title_tag:
            title_text = title_tag.get_text(strip=True)
            # 尝试匹配: 小说夜无疆无弹窗(秦铭陆泽梁婉清)-笔趣阁
            match = re.search(r'小说[^无]*无弹窗\(([^)]+)\)', title_text)
            if match:
                return match.group(1).strip()
        
        # 策略3: meta标签
        meta_selectors = [
            ('meta', {'property': 'og:novel:author'}),
            ('meta', {'name': 'author'}),
        ]
        
        for tag, attrs in meta_selectors:
            elem = soup.find(tag, attrs=attrs)
            if elem and elem.get('content'):
                return elem['content'].strip()
        
        # 策略4: 常见class/id
        selectors = [
            '.author',
            '#author',
            '.writer',
            '[class*="author"]',
            '[class*="writer"]',
        ]
        
        for selector in selectors:
            elem = soup.select_one(selector)
            if elem:
                text = elem.get_text(strip=True)
                # 清理"作者："等前缀
                text = re.sub(r'^作者[：:]?\s*', '', text)
                if text:
                    return text
        
        # 策略5: 正则表达式
        patterns = [
            r'作者[：:]\s*<[^>]*>([^<]+)</',
            r'作者[：:]\s*([^\s<>\n]+)',
            r'<meta[^>]*property=["\']og:novel:author["\'][^>]*content=["\']([^"\']+)["\']',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        return None
    
    def _extract_description(self, soup: BeautifulSoup, html: str) -> Optional[str]:
        """提取描述/简介"""
        # 策略1: meta标签
        meta_selectors = [
            ('meta', {'property': 'og:description'}),
            ('meta', {'name': 'description'}),
        ]
        
        for tag, attrs in meta_selectors:
            elem = soup.find(tag, attrs=attrs)
            if elem and elem.get('content'):
                desc = elem['content'].strip()
                if len(desc) > 20:  # 过滤太短的描述
                    return desc
        
        # 策略2: 常见class/id
        selectors = [
            '.intro',
            '#intro',
            '.description',
            '#description',
            '.summary',
            '[class*="intro"]',
            '[class*="description"]',
        ]
        
        for selector in selectors:
            elem = soup.select_one(selector)
            if elem:
                text = elem.get_text(strip=True)
                if len(text) > 20:
                    return text
        
        return None
    
    def _extract_cover(self, soup: BeautifulSoup, base_url: str) -> Optional[str]:
        """提取封面图片"""
        # meta标签
        meta_img = soup.find('meta', property='og:image')
        if meta_img and meta_img.get('content'):
            cover_url = meta_img['content']
            if not cover_url.startswith('http'):
                cover_url = urljoin(base_url, cover_url)
            return cover_url
        
        # 常见class/id
        selectors = [
            '.cover img',
            '#cover img',
            '.book-cover img',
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
        meta = soup.find('meta', property='og:novel:status')
        if meta and meta.get('content'):
            return meta['content'].strip()
        
        # 正则匹配
        match = re.search(r'状态[：:]\s*([^\s<>\n]+)', html, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        
        return None
    
    def _extract_tags(self, soup: BeautifulSoup, html: str) -> List[str]:
        """提取标签"""
        tags = []
        
        # meta标签
        meta_selectors = [
            ('meta', {'property': 'og:novel:category'}),
            ('meta', {'property': 'og:novel:tag'}),
            ('meta', {'name': 'keywords'}),
        ]
        
        for tag, attrs in meta_selectors:
            elem = soup.find(tag, attrs=attrs)
            if elem and elem.get('content'):
                tags_str = elem['content']
                tags = [t.strip() for t in re.split(r'[,，;；]', tags_str) if t.strip()]
                if tags:
                    return tags[:10]  # 限制数量
        
        return tags
    
    def _extract_chapters(self, url: str, soup: BeautifulSoup, html: str) -> List[ChapterInfo]:
        """
        提取章节列表 - 增强版
        针对笔趣阁等网站优化，支持多列表合并
        """
        chapters = []
        seen_urls = set()
        
        # 策略1: 针对笔趣阁特定结构 - 查找所有div.chapterlist（可能有多个：最新章节+全部章节）
        chapterlists = soup.find_all('div', class_='chapterlist')
        if chapterlists:
            self.logger.info(f"找到 {len(chapterlists)} 个章节列表容器")
            
            for chapterlist in chapterlists:
                # 查找所有带rel="chapter"的链接，这是笔趣阁的章节标记
                links = chapterlist.find_all('a', href=True, rel='chapter')
                if not links:
                    # 如果没有rel属性，查找所有链接
                    links = chapterlist.find_all('a', href=True)
                
                for link in links:
                    chapter_url = link.get('href', '')
                    chapter_title = link.get_text(strip=True)
                    
                    if not chapter_url or not chapter_title:
                        continue
                    
                    # 跳过小说主页链接
                    if '/xiaoshuo/' in chapter_url:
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
                        chapter = ChapterInfo(
                            title=chapter_title,
                            url=chapter_url,
                            chapter_number=len(chapters) + 1
                        )
                        chapters.append(chapter)
            
            if chapters:
                self.logger.info(f"从所有chapterlist共提取到 {len(chapters)} 个章节")
                # 对章节进行排序（根据章节号或URL中的序号）
                chapters = self._sort_chapters(chapters)
                return chapters
        
        # 策略2: 从常见的章节列表容器中提取
        list_selectors = [
            '#list',
            '.list',
            '#catalog',
            '.catalog',
            '#chapter-list',
            '.chapter-list',
            '.dirlist',
            '#dirlist',
            '[class*="chapter"]',
            '[class*="catalog"]',
            '[class*="list"]',
            # 笔趣阁系列网站常见选择器
            '.book_list',
            '#book_list',
            '.chapter-item',
            '.chapterItem',
            '#mlist',
            '.mlist',
            'dl',  # 很多笔趣阁网站使用dl/dt/dd结构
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
                        chapter = ChapterInfo(
                            title=chapter_title,
                            url=chapter_url,
                            chapter_number=len(chapters) + 1
                        )
                        chapters.append(chapter)
            
            if chapters:
                self.logger.info(f"从选择器 '{selector}' 提取到 {len(chapters)} 个章节")
                chapters = self._sort_chapters(chapters)
                break
        
        # 策略3: 针对笔趣阁特定结构 - 从dl/dt/dd中提取
        if not chapters:
            chapters = self._extract_from_dl_structure(url, soup)
        
        # 策略4: 如果没有找到，尝试从整个页面提取
        if not chapters:
            chapters = self._extract_chapters_from_page(url, soup, html)
        
        return chapters
    
    def _sort_chapters(self, chapters: List[ChapterInfo]) -> List[ChapterInfo]:
        """对章节列表进行排序 - 改进版，区分正文和番外"""
        def extract_chapter_info(chapter: ChapterInfo) -> tuple:
            """从章节标题中提取排序信息 (类型优先级, 章节号)"""
            title = chapter.title
            
            # 检测章节类型
            is_fanwai = '番外' in title or '外传' in title or '后记' in title
            is_prologue = '序章' in title or '前言' in title or '楔子' in title
            
            # 类型优先级：序章(0) < 正文(1) < 番外(2) < 其他(3)
            if is_prologue:
                type_priority = 0
            elif is_fanwai:
                type_priority = 2
            else:
                type_priority = 1
            
            # 提取章节号
            chapter_num = 999999
            
            # 尝试匹配数字章节
            patterns = [
                (r'第(\d+)章', 1),
                (r'番外第(\d+)章', 1),
                (r'序章\s*(\d+)', 1),
                (r'chapter\s*(\d+)', 1),
            ]
            
            for pattern, group in patterns:
                match = re.search(pattern, title, re.IGNORECASE)
                if match:
                    try:
                        chapter_num = int(match.group(group))
                        break
                    except ValueError:
                        pass
            
            # 如果没有匹配到数字，尝试中文数字
            if chapter_num == 999999:
                chinese_match = re.search(r'第([一二三四五六七八九十百千零]+)章', title)
                if chinese_match:
                    chinese_nums = {
                        '一': 1, '二': 2, '三': 3, '四': 4, '五': 5,
                        '六': 6, '七': 7, '八': 8, '九': 9, '十': 10,
                        '百': 100, '千': 1000, '零': 0
                    }
                    num_str = chinese_match.group(1)
                    # 简单的中文数字转换
                    result = 0
                    temp = 0
                    for char in num_str:
                        if char in chinese_nums:
                            val = chinese_nums[char]
                            if val >= 10:
                                if temp == 0:
                                    temp = 1
                                result += temp * val
                                temp = 0
                            else:
                                temp = temp * 10 + val if temp > 0 else val
                    result += temp
                    chapter_num = result if result > 0 else 999999
            
            # 尝试从URL提取数字作为备选
            if chapter_num == 999999:
                url_match = re.search(r'/\d+/(\d+)\.html?', chapter.url)
                if url_match:
                    chapter_num = int(url_match.group(1))
            
            return (type_priority, chapter_num)
        
        # 排序
        chapters.sort(key=extract_chapter_info)
        
        # 重新编号
        for i, chapter in enumerate(chapters, 1):
            chapter.chapter_number = i
        
        return chapters
    
    def _extract_from_dl_structure(self, url: str, soup: BeautifulSoup) -> List[ChapterInfo]:
        """从dl/dt/dd结构中提取章节列表 - 笔趣阁常见结构"""
        chapters = []
        seen_urls = set()
        
        # 查找所有dl标签
        for dl in soup.find_all('dl'):
            links = dl.find_all('a', href=True)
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
                    chapter = ChapterInfo(
                        title=chapter_title,
                        url=chapter_url,
                        chapter_number=len(chapters) + 1
                    )
                    chapters.append(chapter)
            
            if chapters:
                self.logger.info(f"从dl结构提取到 {len(chapters)} 个章节")
                break
        
        return chapters
    
    def _is_chapter_link(self, title: str, url: str) -> bool:
        """判断是否为章节链接"""
        # 标题包含章节特征
        chapter_patterns = [
            r'第[一二三四五六七八九十百千零\d]+章',
            r'第\d+章',
            r'chapter\s*\d+',
            r'\d+章',
            r'[\d]+\.',
        ]
        
        for pattern in chapter_patterns:
            if re.search(pattern, title, re.IGNORECASE):
                return True
        
        # URL包含章节特征
        url_patterns = [
            r'/\d+\.html?$',
            r'/chapter[_/]\d+',
            r'/read[_/]\d+',
        ]
        
        for pattern in url_patterns:
            if re.search(pattern, url, re.IGNORECASE):
                return True
        
        return False
    
    def _extract_chapters_from_page(self, url: str, soup: BeautifulSoup, html: str) -> List[ChapterInfo]:
        """从整个页面提取章节链接"""
        chapters = []
        seen_urls = set()
        
        # 查找所有链接
        all_links = soup.find_all('a', href=True)
        
        for link in all_links:
            chapter_url = link.get('href', '')
            chapter_title = link.get_text(strip=True)
            
            if not chapter_url or not chapter_title:
                continue
            
            # 标题长度检查
            if len(chapter_title) < 2 or len(chapter_title) > 100:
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
                chapter = ChapterInfo(
                    title=chapter_title,
                    url=chapter_url,
                    chapter_number=len(chapters) + 1
                )
                chapters.append(chapter)
        
        return chapters
    
    def _fetch_chapter_content(self, chapter_url: str) -> str:
        """
        获取章节内容 - 增强版
        针对笔趣阁等网站优化
        """
        html = self._fetch_html(chapter_url)
        soup = self._parse_html(html)
        
        # 策略1: 从常见的内容容器提取
        content_selectors = [
            '#content',
            '.content',
            '#chapter-content',
            '.chapter-content',
            '#read-content',
            '.read-content',
            '.text-content',
            '#TextContent',
            '.TextContent',
            'article',
            '[class*="content"]',
            '[id*="content"]',
            # 笔趣阁系列网站常见选择器
            '#booktxt',
            '.booktxt',
            '#txtContent',
            '.txtContent',
            '.showtxt',
            '#showtxt',
            '.read-content',
            '.read-content-box',
        ]
        
        for selector in content_selectors:
            elem = soup.select_one(selector)
            if elem:
                # 移除script和style
                for script in elem.find_all(['script', 'style', 'div', 'p']):
                    # 检查是否是广告或提示信息
                    script_text = script.get_text(strip=True)
                    if any(keyword in script_text for keyword in ['笔趣阁', '请记住', '手机版', '阅读网址', '天才一秒']):
                        script.decompose()
                    elif script.name in ['script', 'style']:
                        script.decompose()
                
                # 获取文本
                text = elem.get_text(separator='\n', strip=True)
                
                # 清理
                text = self._clean_content(text)
                
                if len(text) > 50:  # 确保内容足够长
                    return text
        
        # 策略2: 从body提取
        body = soup.find('body')
        if body:
            # 移除script和style
            for script in body.find_all(['script', 'style', 'nav', 'header', 'footer']):
                script.decompose()
            
            text = body.get_text(separator='\n', strip=True)
            text = self._clean_content(text)
            
            if len(text) > 100:
                return text
        
        return "[无法提取章节内容]"
    
    def _clean_content(self, text: str) -> str:
        """清理内容 - 增强版"""
        # 移除广告文本和提示信息
        ad_patterns = [
            r'请记住本书首发域名：[^\n]*',
            r'笔趣阁[^\n]*',
            r'手机版阅读网址：[^\n]*',
            r'天才一秒[^\n]*',
            r'\.\.\.\.\.\.',
            r'\n\s*\n\s*\n+',
            r'上一章[^\n]*',
            r'下一章[^\n]*',
            r'返回目录[^\n]*',
            r'加入书签[^\n]*',
            r'投推荐票[^\n]*',
            r'新书推荐[^\n]*',
            r'热门推荐[^\n]*',
            r'最新章节[^\n]*',
        ]
        
        for pattern in ad_patterns:
            text = re.sub(pattern, '\n', text)
        
        # 规范化空白
        text = re.sub(r'[ \t]+', ' ', text)
        text = re.sub(r'\n\s*\n', '\n\n', text)
        
        # HTML实体解码
        text = text.replace('&nbsp;', ' ')
        text = text.replace('&lt;', '<')
        text = text.replace('&gt;', '>')
        text = text.replace('&amp;', '&')
        text = text.replace('&quot;', '"')
        text = text.replace('&#39;', "'")
        text = text.replace('&ldquo;', '"')
        text = text.replace('&rdquo;', '"')
        text = text.replace('&hellip;', '…')
        text = text.replace('&mdash;', '—')
        text = text.replace('&ndash;', '–')
        
        return text.strip()
    
    def save_novel_to_file(self, novel_info: NovelInfo, save_path: str, format: str = 'txt') -> bool:
        """保存小说到文件"""
        try:
            if format.lower() == 'txt':
                return self._save_as_txt(novel_info, save_path)
            elif format.lower() == 'html':
                return self._save_as_html(novel_info, save_path)
            else:
                self.logger.error(f"不支持的文件格式: {format}")
                return False
        except Exception as e:
            self.logger.error(f"保存小说失败: {e}")
            return False
    
    def _save_as_txt(self, novel_info: NovelInfo, save_path: str) -> bool:
        """保存为TXT格式"""
        with open(save_path, 'w', encoding='utf-8') as f:
            # 写入标题和作者信息
            f.write(f"《{novel_info.title}》\n")
            if novel_info.author:
                f.write(f"作者：{novel_info.author}\n")
            f.write("=" * 50 + "\n\n")
            
            # 写入简介
            if novel_info.description:
                f.write("【简介】\n")
                f.write(novel_info.description)
                f.write("\n\n" + "=" * 50 + "\n\n")
            
            # 写入章节内容
            for chapter in novel_info.chapters:
                if chapter.content:
                    f.write(f"\n{chapter.title}\n")
                    f.write("-" * 30 + "\n")
                    f.write(chapter.content)
                    f.write("\n\n")
        
        self.logger.info(f"小说已保存为TXT: {save_path}")
        return True
    
    def _save_as_html(self, novel_info: NovelInfo, save_path: str) -> bool:
        """保存为HTML格式"""
        html_content = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>{novel_info.title}</title>
    <style>
        body {{ font-family: Arial, sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; }}
        h1 {{ text-align: center; color: #333; }}
        .author {{ text-align: center; color: #666; }}
        .description {{ background: #f5f5f5; padding: 15px; margin: 20px 0; border-radius: 5px; }}
        .chapter {{ margin: 30px 0; }}
        .chapter-title {{ color: #333; border-bottom: 1px solid #ddd; padding-bottom: 10px; }}
        .chapter-content {{ line-height: 1.8; text-indent: 2em; }}
    </style>
</head>
<body>
    <h1>《{novel_info.title}》</h1>
    {f'<p class="author">作者：{novel_info.author}</p>' if novel_info.author else ''}
    
    {f'<div class="description"><h3>简介</h3><p>{novel_info.description}</p></div>' if novel_info.description else ''}
    
    <div class="chapters">
"""
        
        for chapter in novel_info.chapters:
            if chapter.content:
                html_content += f"""
        <div class="chapter">
            <h2 class="chapter-title">{chapter.title}</h2>
            <div class="chapter-content">{chapter.content.replace(chr(10), '<br>')}</div>
        </div>
"""
        
        html_content += """
    </div>
</body>
</html>
"""
        
        with open(save_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        self.logger.info(f"小说已保存为HTML: {save_path}")
        return True


# 便捷函数
def crawl_novel(url: str, config: Optional[CrawlConfig] = None, 
                max_chapters: Optional[int] = None, 
                download_content: bool = False,
                progress_callback=None) -> CrawlResult:
    """便捷函数：爬取小说内容"""
    crawler = NovelCrawler(config)
    if progress_callback:
        crawler.set_progress_callback(progress_callback)
    return crawler.crawl(url, max_chapters=max_chapters, download_content=download_content)
