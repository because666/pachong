"""
音乐爬虫模块

专门用于爬取音乐内容的爬虫实现
支持主流音乐平台的内容获取和元数据提取
"""

import re
import os
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

from .base_crawler import BaseCrawler, CrawlResult, CrawlConfig, CrawlerStatus


@dataclass
class MusicInfo:
    """
    音乐信息数据类
    
    存储音乐的基本信息和元数据
    
    Attributes:
        title: 音乐标题
        artist: 艺术家/歌手
        album: 专辑
        duration: 时长（秒）
        cover_url: 封面图片URL
        music_url: 音乐文件URL
        lyrics: 歌词
        tags: 标签列表
        metadata: 其他元数据
    """
    title: str
    artist: Optional[str] = None
    album: Optional[str] = None
    duration: Optional[int] = None
    cover_url: Optional[str] = None
    music_url: Optional[str] = None
    lyrics: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    metadata: Dict = field(default_factory=dict)


@dataclass
class PlaylistInfo:
    """
    播放列表信息数据类
    
    存储音乐播放列表的信息
    
    Attributes:
        title: 播放列表标题
        description: 描述
        creator: 创建者
        cover_url: 封面URL
        tracks: 音乐列表
        total_tracks: 总曲目数
    """
    title: str
    description: Optional[str] = None
    creator: Optional[str] = None
    cover_url: Optional[str] = None
    tracks: List[MusicInfo] = field(default_factory=list)
    total_tracks: int = 0


class MusicCrawler(BaseCrawler):
    """
    音乐内容爬虫
    
    支持爬取主流音乐平台的内容，包括：
    - 网易云音乐
    - QQ音乐
    - 酷狗音乐
    - 酷我音乐
    
    功能特性：
    - 自动识别音乐元数据
    - 提取歌曲、专辑、播放列表信息
    - 支持歌词提取
    - 遵守robots协议和访问频率限制
    
    注意：本模块仅用于学习演示，不实现实际的音频文件下载功能
    """
    
    # 支持的音乐平台域名
    SUPPORTED_DOMAINS = [
        # 国内主流音乐平台
        'music.163.com', '163.com',
        'y.qq.com', 'qq.com',
        'kugou.com', 'kugou.cn',
        'kuwo.cn', 'kuwo.com',
        'xiami.com',
        'taihe.com', 'music.taihe.com',
        'migu.cn', 'music.migu.cn',
        '1ting.com',
        '9ku.com',
        '5sing.com', '5sing.kugou.com',
        'yinyuetai.com',
        'qingting.fm',
        'ximalaya.com', 'www.ximalaya.com',
        'lrts.me', 'www.lrts.me',
        'qingting.fm',
        '荔枝.fm', 'lizhi.fm',
        'dragon.fm',
        'music.douban.com',
        'music.baidu.com',
        'fm.taihe.com',
        # 国际音乐平台
        'spotify.com',
        'soundcloud.com',
        'music.apple.com', 'itunes.apple.com',
        'music.youtube.com', 'youtube.com/music',
        'deezer.com',
        'tidal.com',
        'pandora.com',
        'music.amazon.com',
        'music.yandex.ru',
    ]
    
    # 音乐元数据提取规则
    METADATA_PATTERNS = {
        'title': [
            r'<meta[^>]*property=["\']og:title["\'][^>]*content=["\']([^"\']+)["\']',
            r'<meta[^>]*name=["\']title["\'][^>]*content=["\']([^"\']+)["\']',
            r'<em[^>]*class=["\']song-name["\'][^>]*>([^<]+)</em>',
            r'<h1[^>]*>([^<]+)</h1>',
        ],
        'artist': [
            r'<meta[^>]*property=["\']og:music:artist["\'][^>]*content=["\']([^"\']+)["\']',
            r'<a[^>]*class=["\']artist["\'][^>]*>([^<]+)</a>',
            r'歌手[:：]\s*<[^>]*>([^<]+)</',
            r'artist[:：]\s*([^\s<>]+)',
        ],
        'album': [
            r'<meta[^>]*property=["\']og:music:album["\'][^>]*content=["\']([^"\']+)["\']',
            r'专辑[:：]\s*<[^>]*>([^<]+)</',
            r'album[:：]\s*([^\s<>]+)',
        ],
        'duration': [
            r'<meta[^>]*property=["\']music:duration["\'][^>]*content=["\'](\d+)["\']',
            r'duration[:：]\s*(\d+)',
        ],
        'cover': [
            r'<meta[^>]*property=["\']og:image["\'][^>]*content=["\']([^"\']+)["\']',
            r'<img[^>]*class=["\']cover["\'][^>]*src=["\']([^"\']+)["\']',
            r'<img[^>]*class=["\']album-cover["\'][^>]*src=["\']([^"\']+)["\']',
        ],
    }
    
    def __init__(self, config: Optional[CrawlConfig] = None):
        """
        初始化音乐爬虫
        
        Args:
            config: 爬虫配置
        """
        super().__init__(config)
        self.logger.info("音乐爬虫已初始化")
    
    def get_supported_domains(self) -> List[str]:
        """
        获取支持的音乐平台域名
        
        Returns:
            List[str]: 支持的域名列表
        """
        return self.SUPPORTED_DOMAINS
    
    def crawl(self, url: str, **kwargs) -> CrawlResult:
        """
        爬取音乐内容
        
        Args:
            url: 音乐页面URL
            **kwargs: 额外参数
                - extract_lyrics: 是否提取歌词（默认True）
                
        Returns:
            CrawlResult: 爬取结果，包含音乐信息
        """
        self.logger.info(f"开始爬取音乐: {url}")
        self.status = CrawlerStatus.RUNNING
        
        try:
            # 检查是否支持该URL
            if not self.is_supported(url):
                return CrawlResult(
                    success=False,
                    error_message="不支持的音乐平台"
                )
            
            # 获取参数
            extract_lyrics = kwargs.get('extract_lyrics', True)
            
            # 报告进度
            self._report_progress(10, 100, "正在获取页面内容...")
            
            # 获取页面HTML
            html = self._fetch_html(url)
            self._check_cancelled()
            
            # 报告进度
            self._report_progress(30, 100, "正在解析音乐信息...")
            
            # 提取音乐信息
            music_info = self._extract_music_info(url, html)
            self._check_cancelled()
            
            # 报告进度
            self._report_progress(60, 100, "正在提取元数据...")
            
            # 提取更多元数据
            self._extract_metadata(html, music_info)
            self._check_cancelled()
            
            # 如果需要提取歌词
            if extract_lyrics:
                self._report_progress(80, 100, "正在提取歌词...")
                lyrics = self._extract_lyrics(url, html)
                if lyrics:
                    music_info.lyrics = lyrics
                self._check_cancelled()
            
            self._report_progress(100, 100, "音乐信息提取完成")
            
            self.status = CrawlerStatus.COMPLETED
            self.logger.info(f"音乐爬取成功: {music_info.title}")
            
            return CrawlResult(
                success=True,
                data=music_info,
                metadata={
                    'url': url,
                    'type': 'music',
                    'title': music_info.title,
                    'artist': music_info.artist,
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
            self.logger.error(f"音乐爬取失败: {e}")
            return CrawlResult(
                success=False,
                error_message=f"爬取失败: {str(e)}"
            )
    
    def _extract_music_info(self, url: str, html: str) -> MusicInfo:
        """
        提取音乐基本信息
        
        Args:
            url: 音乐页面URL
            html: 页面HTML内容
            
        Returns:
            MusicInfo: 音乐信息对象
        """
        # 提取标题
        title = self._extract_metadata_field(html, 'title')
        if not title:
            title = "未知音乐"
        
        # 提取艺术家
        artist = self._extract_metadata_field(html, 'artist')
        
        # 提取专辑
        album = self._extract_metadata_field(html, 'album')
        
        # 提取时长
        duration_str = self._extract_metadata_field(html, 'duration')
        duration = None
        if duration_str and duration_str.isdigit():
            duration = int(duration_str)
        
        # 提取封面
        cover_url = self._extract_metadata_field(html, 'cover')
        if cover_url and not cover_url.startswith('http'):
            cover_url = urljoin(url, cover_url)
        
        return MusicInfo(
            title=title,
            artist=artist,
            album=album,
            duration=duration,
            cover_url=cover_url,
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
    
    def _extract_metadata(self, html: str, music_info: MusicInfo):
        """
        提取更多元数据
        
        Args:
            html: HTML内容
            music_info: 音乐信息对象
        """
        # 提取标签/流派
        tag_patterns = [
            r'<meta[^>]*property=["\']og:music:tag["\'][^>]*content=["\']([^"\']+)["\']',
            r'<meta[^>]*name=["\']keywords["\'][^>]*content=["\']([^"\']+)["\']',
        ]
        
        for pattern in tag_patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                tags_str = match.group(1)
                tags = [tag.strip() for tag in re.split(r'[,，;；]', tags_str) if tag.strip()]
                music_info.tags.extend(tags)
                break
    
    def _extract_lyrics(self, url: str, html: str) -> Optional[str]:
        """
        提取歌词
        
        Args:
            url: 页面URL
            html: HTML内容
            
        Returns:
            Optional[str]: 歌词内容，如果未找到则返回None
        """
        # 歌词提取模式
        lyrics_patterns = [
            r'<div[^>]*class=["\']lyric["\'][^>]*>(.*?)</div>',
            r'<div[^>]*id=["\']lyric["\'][^>]*>(.*?)</div>',
            r'<div[^>]*class=["\']lyrics-content["\'][^>]*>(.*?)</div>',
        ]
        
        for pattern in lyrics_patterns:
            match = re.search(pattern, html, re.IGNORECASE | re.DOTALL)
            if match:
                lyrics = match.group(1)
                # 清理HTML标签
                lyrics = self._clean_html(lyrics)
                return lyrics
        
        # 尝试从JavaScript数据中提取
        js_lyrics_patterns = [
            r'"lyric"[:：]\s*"([^"]+)"',
            r'"lrc"[:：]\s*"([^"]+)"',
        ]
        
        for pattern in js_lyrics_patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                lyrics = match.group(1)
                # 解码Unicode转义序列
                lyrics = lyrics.encode('utf-8').decode('unicode_escape')
                return lyrics
        
        return None
    
    def _clean_html(self, html: str) -> str:
        """
        清理HTML标签，保留文本内容
        
        Args:
            html: HTML内容
            
        Returns:
            str: 清理后的文本
        """
        # 移除script和style标签
        html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.IGNORECASE | re.DOTALL)
        html = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.IGNORECASE | re.DOTALL)
        
        # 移除HTML标签
        html = re.sub(r'<[^>]+>', '\n', html)
        
        # 规范化空白字符
        html = re.sub(r'\n\s*\n', '\n', html)
        html = re.sub(r'[ \t]+', ' ', html)
        
        # 移除特殊字符
        html = html.replace('&nbsp;', ' ')
        html = html.replace('&lt;', '<')
        html = html.replace('&gt;', '>')
        html = html.replace('&amp;', '&')
        html = html.replace('&quot;', '"')
        html = html.replace('\\n', '\n')
        
        return html.strip()
    
    def crawl_playlist(self, url: str, **kwargs) -> CrawlResult:
        """
        爬取播放列表
        
        Args:
            url: 播放列表URL
            **kwargs: 额外参数
                
        Returns:
            CrawlResult: 爬取结果，包含播放列表信息
        """
        self.logger.info(f"开始爬取播放列表: {url}")
        self.status = CrawlerStatus.RUNNING
        
        try:
            # 报告进度
            self._report_progress(10, 100, "正在获取页面内容...")
            
            # 获取页面HTML
            html = self._fetch_html(url)
            self._check_cancelled()
            
            # 报告进度
            self._report_progress(30, 100, "正在解析播放列表信息...")
            
            # 提取播放列表信息
            playlist_info = self._extract_playlist_info(url, html)
            self._check_cancelled()
            
            # 报告进度
            self._report_progress(60, 100, "正在提取曲目列表...")
            
            # 提取曲目列表
            tracks = self._extract_playlist_tracks(url, html)
            playlist_info.tracks = tracks
            playlist_info.total_tracks = len(tracks)
            
            self._report_progress(100, 100, "播放列表提取完成")
            
            self.status = CrawlerStatus.COMPLETED
            self.logger.info(f"播放列表爬取成功: {playlist_info.title}")
            
            return CrawlResult(
                success=True,
                data=playlist_info,
                metadata={
                    'url': url,
                    'type': 'playlist',
                    'title': playlist_info.title,
                    'total_tracks': playlist_info.total_tracks,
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
            self.logger.error(f"播放列表爬取失败: {e}")
            return CrawlResult(
                success=False,
                error_message=f"爬取失败: {str(e)}"
            )
    
    def _extract_playlist_info(self, url: str, html: str) -> PlaylistInfo:
        """
        提取播放列表信息
        
        Args:
            url: 播放列表URL
            html: 页面HTML内容
            
        Returns:
            PlaylistInfo: 播放列表信息对象
        """
        # 提取标题
        title = self._extract_metadata_field(html, 'title')
        if not title:
            title = "未知播放列表"
        
        # 提取描述
        description = self._extract_metadata_field(html, 'description')
        
        # 提取封面
        cover_url = self._extract_metadata_field(html, 'cover')
        if cover_url and not cover_url.startswith('http'):
            cover_url = urljoin(url, cover_url)
        
        # 尝试提取创建者
        creator = None
        creator_patterns = [
            r'创建者[:：]\s*<[^>]*>([^<]+)</',
            r'creator[:：]\s*([^\s<>]+)',
            r'<a[^>]*class=["\']creator["\'][^>]*>([^<]+)</a>',
        ]
        
        for pattern in creator_patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                creator = match.group(1).strip()
                break
        
        return PlaylistInfo(
            title=title,
            description=description,
            creator=creator,
            cover_url=cover_url,
        )
    
    def _extract_playlist_tracks(self, url: str, html: str) -> List[MusicInfo]:
        """
        提取播放列表中的曲目
        
        Args:
            url: 播放列表URL
            html: 页面HTML内容
            
        Returns:
            List[MusicInfo]: 音乐信息列表
        """
        tracks = []
        
        # 曲目提取模式
        track_patterns = [
            r'<a[^>]*href=["\']([^"\']*)["\'][^>]*>([^<]*-[^<]*)</a>',
            r'<tr[^>]*>.*?<a[^>]*href=["\']([^"\']*)["\'][^>]*>([^<]+)</a>.*?</tr>',
        ]
        
        seen_urls = set()
        
        for pattern in track_patterns:
            matches = re.findall(pattern, html, re.IGNORECASE | re.DOTALL)
            for match in matches:
                track_url = match[0]
                track_title = match[1].strip()
                
                # 规范化URL
                if track_url and not track_url.startswith('http'):
                    track_url = urljoin(url, track_url)
                
                # 去重
                if track_url in seen_urls:
                    continue
                seen_urls.add(track_url)
                
                # 尝试解析艺术家和标题
                artist = None
                title = track_title
                if '-' in track_title:
                    parts = track_title.split('-', 1)
                    artist = parts[0].strip()
                    title = parts[1].strip()
                
                track = MusicInfo(
                    title=title,
                    artist=artist,
                )
                tracks.append(track)
        
        return tracks
    
    def save_music_info(self, music_info: MusicInfo, save_path: str) -> bool:
        """
        保存音乐信息到文件
        
        Args:
            music_info: 音乐信息
            save_path: 保存路径
            
        Returns:
            bool: 是否保存成功
        """
        try:
            with open(save_path, 'w', encoding='utf-8') as f:
                f.write(f"歌曲：{music_info.title}\n")
                if music_info.artist:
                    f.write(f"歌手：{music_info.artist}\n")
                if music_info.album:
                    f.write(f"专辑：{music_info.album}\n")
                if music_info.duration:
                    minutes = music_info.duration // 60
                    seconds = music_info.duration % 60
                    f.write(f"时长：{minutes}:{seconds:02d}\n")
                if music_info.tags:
                    f.write(f"标签：{', '.join(music_info.tags)}\n")
                
                f.write("\n" + "=" * 40 + "\n\n")
                
                if music_info.lyrics:
                    f.write("【歌词】\n\n")
                    f.write(music_info.lyrics)
                else:
                    f.write("（暂无歌词）")
            
            self.logger.info(f"音乐信息已保存: {save_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"保存音乐信息失败: {e}")
            return False


# 创建便捷函数
def crawl_music(url: str, config: Optional[CrawlConfig] = None, 
                extract_lyrics: bool = True,
                progress_callback=None) -> CrawlResult:
    """
    便捷函数：爬取音乐内容
    
    Args:
        url: 音乐页面URL
        config: 爬虫配置
        extract_lyrics: 是否提取歌词
        progress_callback: 进度回调函数
        
    Returns:
        CrawlResult: 爬取结果
    """
    crawler = MusicCrawler(config)
    if progress_callback:
        crawler.set_progress_callback(progress_callback)
    return crawler.crawl(url, extract_lyrics=extract_lyrics)
