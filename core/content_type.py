"""
内容类型识别模块

提供自动识别网页内容类型的功能，包括视频、小说、音乐等
通过分析URL特征、页面结构和元数据来判断内容类型
"""

import re
from enum import Enum, auto
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import urllib.parse


class ContentType(Enum):
    """
    内容类型枚举
    
    定义支持爬取的各种内容类型
    """
    VIDEO = auto()      # 视频内容
    NOVEL = auto()      # 小说/文本内容
    MUSIC = auto()      # 音乐/音频内容
    MANGA = auto()      # 漫画内容
    IMAGE = auto()      # 图片内容
    UNKNOWN = auto()    # 未知类型


@dataclass
class ContentInfo:
    """
    内容信息数据类
    
    存储识别出的内容类型及相关元数据
    
    Attributes:
        content_type: 内容类型枚举值
        confidence: 识别置信度（0-1之间）
        title: 内容标题
        description: 内容描述
        metadata: 其他元数据字典
    """
    content_type: ContentType
    confidence: float
    title: Optional[str] = None
    description: Optional[str] = None
    metadata: Dict = None
    
    def __post_init__(self):
        """初始化后处理，确保metadata不为None"""
        if self.metadata is None:
            self.metadata = {}


class ContentTypeRecognizer:
    """
    内容类型识别器类
    
    通过多种策略自动识别网页内容类型
    
    识别策略：
    1. URL模式匹配 - 根据URL特征判断
    2. 域名特征分析 - 根据网站域名判断
    3. 文件扩展名 - 根据URL中的文件后缀判断
    """
    
    # URL模式定义 - 用于识别不同类型的内容
    URL_PATTERNS = {
        ContentType.VIDEO: [
            # 视频平台特征
            r'(?:youtube|youtu\.be|vimeo|bilibili|iqiyi|youku|tudou|mgtv|le|pptv)',
            # 视频文件扩展名
            r'\.(mp4|avi|mkv|mov|wmv|flv|webm|m3u8|ts)(?:\?|$)',
            # 视频路径特征
            r'/video/|/watch\?|/v/|/play/|player',
        ],
        ContentType.NOVEL: [
            # 小说网站特征
            r'(?:qidian|zongheng|17k|jjwxc|hongxiu|read|novel|book)',
            # 小说路径特征
            r'/book/|/chapter/|/read/|/novel/|/article/',
            # 文本文件扩展名
            r'\.(txt|epub|pdf)(?:\?|$)',
        ],
        ContentType.MUSIC: [
            # 音乐平台特征
            r'(?:music|song|album|artist|playlist)',
            # 音乐网站域名特征
            r'(?:163|qq|kugou|kuwo|xiami|spotify|soundcloud|apple|music)',
            # 音频文件扩展名
            r'\.(mp3|flac|wav|aac|ogg|m4a|wma)(?:\?|$)',
        ],
        ContentType.MANGA: [
            # 漫画平台特征
            r'(?:manga|manhua|comic|漫画)',
            # 漫画网站域名特征
            r'(?:dmzj|manhuagui|kuaikan|u17|manhuatai|kanman|ac\.qq|bilibili\.com/manga|haoduoman)',
            # 漫画路径特征
            r'/manga/|/manhua/|/comic/|/chapter/|/episode/',
        ],
        ContentType.IMAGE: [
            # 图片文件扩展名
            r'\.(jpg|jpeg|png|gif|bmp|webp|svg|ico)(?:\?|$)',
            # 图片路径特征
            r'/image/|/img/|/picture/|/photo/',
        ],
    }
    
    # 域名到内容类型的映射
    DOMAIN_TYPE_MAP = {
        # 视频平台
        'youtube.com': ContentType.VIDEO,
        'youtu.be': ContentType.VIDEO,
        'vimeo.com': ContentType.VIDEO,
        'bilibili.com': ContentType.VIDEO,
        'iqiyi.com': ContentType.VIDEO,
        'youku.com': ContentType.VIDEO,
        'mgtv.com': ContentType.VIDEO,
        
        # 小说平台
        'qidian.com': ContentType.NOVEL,
        'zongheng.com': ContentType.NOVEL,
        '17k.com': ContentType.NOVEL,
        'jjwxc.net': ContentType.NOVEL,
        'hongxiu.com': ContentType.NOVEL,
        
        # 音乐平台
        'music.163.com': ContentType.MUSIC,
        'y.qq.com': ContentType.MUSIC,
        'kugou.com': ContentType.MUSIC,
        'kuwo.cn': ContentType.MUSIC,
        'spotify.com': ContentType.MUSIC,
        
        # 漫画平台
        'ac.qq.com': ContentType.MANGA,
        'kuaikanmanhua.com': ContentType.MANGA,
        'manga.bilibili.com': ContentType.MANGA,
        'manhuagui.com': ContentType.MANGA,
        'dmzj.com': ContentType.MANGA,
        'u17.com': ContentType.MANGA,
        'manhuatai.com': ContentType.MANGA,
        'kanman.com': ContentType.MANGA,
        'haoduoman.com': ContentType.MANGA,
    }
    
    def __init__(self):
        """
        初始化内容类型识别器
        
        预编译正则表达式以提高性能
        """
        # 编译URL模式正则表达式
        self._compiled_patterns: Dict[ContentType, List[re.Pattern]] = {}
        for content_type, patterns in self.URL_PATTERNS.items():
            self._compiled_patterns[content_type] = [
                re.compile(pattern, re.IGNORECASE) for pattern in patterns
            ]
    
    def recognize(self, url: str, html_content: Optional[str] = None) -> ContentInfo:
        """
        识别URL对应的内容类型
        
        综合使用多种策略进行内容类型识别
        
        Args:
            url: 目标网页URL
            html_content: 可选的HTML内容，用于更精确的识别
            
        Returns:
            ContentInfo: 包含内容类型和置信度的信息对象
        """
        scores: Dict[ContentType, float] = {ct: 0.0 for ct in ContentType}
        
        # 策略1：域名分析
        domain_score = self._analyze_domain(url)
        for content_type, score in domain_score.items():
            scores[content_type] += score * 0.4  # 域名分析权重40%
        
        # 策略2：URL模式匹配
        pattern_score = self._match_url_patterns(url)
        for content_type, score in pattern_score.items():
            scores[content_type] += score * 0.35  # URL模式权重35%
        
        # 策略3：HTML内容分析（如果提供）
        if html_content:
            html_score = self._analyze_html(html_content)
            for content_type, score in html_score.items():
                scores[content_type] += score * 0.25  # HTML分析权重25%
        
        # 找出得分最高的类型
        best_type = max(scores, key=scores.get)
        best_score = scores[best_type]
        
        # 如果最高得分太低，标记为未知
        if best_score < 0.2:
            best_type = ContentType.UNKNOWN
            best_score = 1.0
        
        # 提取标题（如果提供了HTML内容）
        title = None
        if html_content:
            title = self._extract_title(html_content)
        
        return ContentInfo(
            content_type=best_type,
            confidence=min(best_score, 1.0),
            title=title,
            metadata={'recognition_scores': scores}
        )
    
    def _analyze_domain(self, url: str) -> Dict[ContentType, float]:
        """
        通过域名分析判断内容类型
        
        Args:
            url: 目标URL
            
        Returns:
            Dict[ContentType, float]: 各类型得分
        """
        scores = {ct: 0.0 for ct in ContentType}
        
        try:
            parsed = urllib.parse.urlparse(url)
            domain = parsed.netloc.lower()
            
            # 移除www前缀
            if domain.startswith('www.'):
                domain = domain[4:]
            
            # 检查域名映射
            for mapped_domain, content_type in self.DOMAIN_TYPE_MAP.items():
                if mapped_domain in domain:
                    scores[content_type] = 0.9
                    return scores
            
            # 子域名分析
            if 'music.' in domain or 'audio.' in domain:
                scores[ContentType.MUSIC] = 0.6
            elif 'video.' in domain or 'movie.' in domain:
                scores[ContentType.VIDEO] = 0.6
            elif 'book.' in domain or 'novel.' in domain or 'read.' in domain:
                scores[ContentType.NOVEL] = 0.6
                
        except Exception:
            pass
        
        return scores
    
    def _match_url_patterns(self, url: str) -> Dict[ContentType, float]:
        """
        使用正则表达式匹配URL模式
        
        Args:
            url: 目标URL
            
        Returns:
            Dict[ContentType, float]: 各类型得分
        """
        scores = {ct: 0.0 for ct in ContentType}
        
        url_lower = url.lower()
        
        for content_type, patterns in self._compiled_patterns.items():
            match_count = 0
            for pattern in patterns:
                if pattern.search(url_lower):
                    match_count += 1
            
            # 计算得分（匹配模式越多，得分越高）
            if match_count > 0:
                scores[content_type] = min(match_count * 0.3 + 0.3, 0.9)
        
        return scores
    
    def _analyze_html(self, html_content: str) -> Dict[ContentType, float]:
        """
        分析HTML内容判断类型
        
        Args:
            html_content: 网页HTML内容
            
        Returns:
            Dict[ContentType, float]: 各类型得分
        """
        scores = {ct: 0.0 for ct in ContentType}
        html_lower = html_content.lower()
        
        # 视频特征
        video_indicators = [
            '<video', 'video player', 'player-container',
            'youtube-player', 'bilibili-player', 'video-js'
        ]
        video_count = sum(1 for indicator in video_indicators if indicator in html_lower)
        if video_count > 0:
            scores[ContentType.VIDEO] = min(video_count * 0.2 + 0.3, 0.8)
        
        # 小说/文本特征
        novel_indicators = [
            'chapter', 'content', 'article-body', 'novel-content',
            'read-content', 'book-content', 'text-content'
        ]
        novel_count = sum(1 for indicator in novel_indicators if indicator in html_lower)
        if novel_count > 0:
            scores[ContentType.NOVEL] = min(novel_count * 0.15 + 0.3, 0.7)
        
        # 音乐特征
        music_indicators = [
            'audio', 'music-player', 'audio-player', 'album',
            'tracklist', 'playlist', 'song-list'
        ]
        music_count = sum(1 for indicator in music_indicators if indicator in html_lower)
        if music_count > 0:
            scores[ContentType.MUSIC] = min(music_count * 0.2 + 0.3, 0.8)
        
        # 漫画特征
        manga_indicators = [
            'manga', 'manhua', 'comic', 'chapter-list',
            'comic-cont', 'manga-page', 'episode-list'
        ]
        manga_count = sum(1 for indicator in manga_indicators if indicator in html_lower)
        if manga_count > 0:
            scores[ContentType.MANGA] = min(manga_count * 0.2 + 0.3, 0.8)
        
        return scores
    
    def _extract_title(self, html_content: str) -> Optional[str]:
        """
        从HTML内容中提取页面标题
        
        Args:
            html_content: 网页HTML内容
            
        Returns:
            Optional[str]: 页面标题，如果未找到则返回None
        """
        # 匹配<title>标签
        title_match = re.search(r'<title[^>]*>([^<]+)</title>', html_content, re.IGNORECASE)
        if title_match:
            return title_match.group(1).strip()
        
        # 匹配og:title元标签
        og_title_match = re.search(
            r'<meta[^>]*property=["\']og:title["\'][^>]*content=["\']([^"\']+)["\']',
            html_content,
            re.IGNORECASE
        )
        if og_title_match:
            return og_title_match.group(1).strip()
        
        return None
    
    def get_type_name(self, content_type: ContentType) -> str:
        """
        获取内容类型的中文名称
        
        Args:
            content_type: 内容类型枚举
            
        Returns:
            str: 中文类型名称
        """
        type_names = {
            ContentType.VIDEO: '视频',
            ContentType.NOVEL: '小说',
            ContentType.MUSIC: '音乐',
            ContentType.MANGA: '漫画',
            ContentType.IMAGE: '图片',
            ContentType.UNKNOWN: '未知',
        }
        return type_names.get(content_type, '未知')


# 创建全局识别器实例
_recognizer = ContentTypeRecognizer()


def recognize_content_type(url: str, html_content: Optional[str] = None) -> ContentInfo:
    """
    便捷函数：识别内容类型
    
    Args:
        url: 目标URL
        html_content: 可选的HTML内容
        
    Returns:
        ContentInfo: 内容类型信息
    """
    return _recognizer.recognize(url, html_content)


def get_content_type_name(content_type: ContentType) -> str:
    """
    便捷函数：获取内容类型中文名称
    
    Args:
        content_type: 内容类型枚举
        
    Returns:
        str: 中文名称
    """
    return _recognizer.get_type_name(content_type)
