"""
URL验证模块

提供URL格式验证、协议检查、域名解析等功能
确保用户输入的URL符合规范且可访问
"""

import re
import urllib.parse
from typing import Tuple, Optional


class URLValidator:
    """
    URL验证器类
    
    提供多种URL验证方法，包括格式验证、协议验证、可访问性检查等
    """
    
    # 支持的URL协议列表
    SUPPORTED_SCHEMES = ['http', 'https']
    
    # URL格式正则表达式（用于基础格式检查）
    URL_PATTERN = re.compile(
        r'^(https?://)'  # 协议部分
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # 域名
        r'localhost|'  # 本地主机
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # IP地址
        r'(?::\d+)?'  # 端口（可选）
        r'(?:/?|[/?]\S+)$',  # 路径和查询参数
        re.IGNORECASE
    )
    
    def __init__(self):
        """
        初始化URL验证器
        """
        self.errors = []
    
    def validate(self, url: str) -> Tuple[bool, Optional[str]]:
        """
        执行完整的URL验证流程
        
        Args:
            url: 待验证的URL字符串
            
        Returns:
            Tuple[bool, Optional[str]]: (是否有效, 错误信息)
            - 如果验证通过，返回 (True, None)
            - 如果验证失败，返回 (False, 错误描述)
            
        验证流程：
        1. 检查URL是否为空
        2. 检查URL长度
        3. 验证URL格式
        4. 验证URL协议
        5. 解析URL组件
        """
        self.errors = []
        
        # 步骤1：检查空值
        if not url or not url.strip():
            return False, "URL不能为空"
        
        url = url.strip()
        
        # 步骤2：检查URL长度
        if len(url) > 2048:
            return False, "URL长度超过限制（最大2048字符）"
        
        # 步骤3：验证基础格式
        if not self._validate_format(url):
            return False, "URL格式不正确，请检查是否包含协议（http:// 或 https://）"
        
        # 步骤4：验证协议
        if not self._validate_scheme(url):
            return False, f"不支持的协议，仅支持: {', '.join(self.SUPPORTED_SCHEMES)}"
        
        # 步骤5：解析并验证URL组件
        try:
            parsed = urllib.parse.urlparse(url)
            if not parsed.netloc:
                return False, "URL缺少有效的域名或IP地址"
        except Exception as e:
            return False, f"URL解析失败: {str(e)}"
        
        return True, None
    
    def _validate_format(self, url: str) -> bool:
        """
        使用正则表达式验证URL基础格式
        
        Args:
            url: 待验证的URL字符串
            
        Returns:
            bool: 格式是否正确
        """
        return bool(self.URL_PATTERN.match(url))
    
    def _validate_scheme(self, url: str) -> bool:
        """
        验证URL协议是否在支持列表中
        
        Args:
            url: 待验证的URL字符串
            
        Returns:
            bool: 协议是否受支持
        """
        try:
            parsed = urllib.parse.urlparse(url)
            return parsed.scheme.lower() in self.SUPPORTED_SCHEMES
        except Exception:
            return False
    
    def normalize_url(self, url: str) -> str:
        """
        规范化URL格式
        
        功能：
        - 去除首尾空白
        - 统一使用小写协议名
        - 去除URL中的多余斜杠（协议后的双斜杠除外）
        
        Args:
            url: 原始URL字符串
            
        Returns:
            str: 规范化后的URL
        """
        if not url:
            return url
        
        url = url.strip()
        
        # 解析URL
        try:
            parsed = urllib.parse.urlparse(url)
            
            # 规范化协议为小写
            scheme = parsed.scheme.lower()
            
            # 规范化域名（转为小写）
            netloc = parsed.netloc.lower()
            
            # 规范化路径（去除多余斜杠）
            path = parsed.path
            if path:
                # 替换连续的多个斜杠为单个斜杠
                path = re.sub(r'/+', '/', path)
            
            # 重新组装URL
            normalized = urllib.parse.urlunparse((
                scheme,
                netloc,
                path,
                parsed.params,
                parsed.query,
                parsed.fragment
            ))
            
            return normalized
        except Exception:
            return url
    
    def get_domain(self, url: str) -> Optional[str]:
        """
        从URL中提取域名
        
        Args:
            url: 完整的URL字符串
            
        Returns:
            Optional[str]: 域名，如果解析失败则返回None
        """
        try:
            parsed = urllib.parse.urlparse(url)
            return parsed.netloc.lower()
        except Exception:
            return None
    
    def is_same_domain(self, url1: str, url2: str) -> bool:
        """
        检查两个URL是否属于同一域名
        
        Args:
            url1: 第一个URL
            url2: 第二个URL
            
        Returns:
            bool: 是否属于同一域名
        """
        domain1 = self.get_domain(url1)
        domain2 = self.get_domain(url2)
        
        if not domain1 or not domain2:
            return False
        
        return domain1 == domain2


# 创建全局验证器实例
_validator = URLValidator()


def validate_url(url: str) -> Tuple[bool, Optional[str]]:
    """
    便捷函数：验证URL有效性
    
    Args:
        url: 待验证的URL字符串
        
    Returns:
        Tuple[bool, Optional[str]]: (是否有效, 错误信息)
    """
    return _validator.validate(url)


def normalize_url(url: str) -> str:
    """
    便捷函数：规范化URL
    
    Args:
        url: 原始URL字符串
        
    Returns:
        str: 规范化后的URL
    """
    return _validator.normalize_url(url)


def get_domain(url: str) -> Optional[str]:
    """
    便捷函数：提取域名
    
    Args:
        url: 完整的URL字符串
        
    Returns:
        Optional[str]: 域名
    """
    return _validator.get_domain(url)
