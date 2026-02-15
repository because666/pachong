"""
主窗口模块 - 科技风格版

采用深色主题、霓虹色调、几何线条设计
体现现代科技感与未来美学
"""

import os
import sys
from typing import Optional
from datetime import datetime
from pathlib import Path

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QComboBox,
    QProgressBar, QTextEdit, QMessageBox, QFileDialog,
    QGroupBox, QFrame, QStatusBar, QMenuBar, QMenu,
    QApplication, QGridLayout, QGraphicsDropShadowEffect,
    QSizePolicy, QSpacerItem, QDialog, QScrollBar, QSplitter
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer, QSize, QPropertyAnimation, QEasingCurve, QPoint
from PyQt6.QtGui import QAction, QFont, QIcon, QPalette, QColor, QLinearGradient, QGradient, QFontDatabase

# 导入核心模块
from utils.url_validator import validate_url, normalize_url
from core.content_type import ContentType, recognize_content_type, get_content_type_name
from core.video_crawler import VideoCrawler
from core.novel_crawler import NovelCrawler, NovelInfo
from core.music_crawler import MusicCrawler
from core.manga_crawler import MangaCrawler, MangaInfo
from core.base_crawler import CrawlConfig


# 科技风格配色方案
class TechColors:
    """科技风格颜色配置"""
    # 背景色
    BG_PRIMARY = "#0a0a0f"          # 主背景 - 深空黑
    BG_SECONDARY = "#12121a"        # 次级背景
    BG_CARD = "#1a1a24"             # 卡片背景
    BG_INPUT = "#0f0f15"            # 输入框背景
    
    # 霓虹色调
    NEON_CYAN = "#00f5ff"           # 霓虹青
    NEON_BLUE = "#0080ff"           # 霓虹蓝
    NEON_PURPLE = "#bf00ff"         # 霓虹紫
    NEON_GREEN = "#00ff88"          # 霓虹绿
    NEON_PINK = "#ff0080"           # 霓虹粉
    NEON_ORANGE = "#ff6600"         # 霓虹橙
    
    # 文字颜色
    TEXT_PRIMARY = "#ffffff"        # 主文字
    TEXT_SECONDARY = "#a0a0b0"      # 次级文字
    TEXT_MUTED = "#606070"          # 弱化文字
    
    # 边框和线条
    BORDER = "#2a2a3a"              # 边框
    BORDER_GLOW = "#00f5ff"         # 发光边框
    LINE_GRADIENT_START = "#00f5ff" # 渐变线起点
    LINE_GRADIENT_END = "#bf00ff"   # 渐变线终点


class CrawlerWorker(QThread):
    """爬虫工作线程"""
    progress_updated = pyqtSignal(int, int, str)
    crawl_finished = pyqtSignal(bool, object, str)
    content_type_detected = pyqtSignal(str, float)
    log_message = pyqtSignal(str, str)
    
    def __init__(self, url: str, content_type: Optional[ContentType] = None, 
                 save_path: str = "", max_chapters: int = 0, parent=None):
        super().__init__(parent)
        self.url = url
        self.content_type = content_type
        self.save_path = save_path
        self.max_chapters = max_chapters  # 0表示下载全部
        self._is_cancelled = False
        self.crawler = None
    
    def run(self):
        """执行爬取任务"""
        try:
            self.log_message.emit("开始爬取任务", "info")
            
            if self.content_type is None:
                self.progress_updated.emit(5, 100, "正在识别内容类型...")
                content_info = recognize_content_type(self.url)
                self.content_type = content_info.content_type
                self.content_type_detected.emit(
                    get_content_type_name(self.content_type),
                    content_info.confidence
                )
                self.log_message.emit(f"识别内容类型: {get_content_type_name(self.content_type)}", "info")
            
            self.progress_updated.emit(10, 100, "正在初始化爬虫...")
            
            config = CrawlConfig(
                timeout=30,
                retry_count=3,
                min_delay=1.0,
                max_delay=2.0,
            )
            
            if self.content_type == ContentType.VIDEO:
                self.crawler = VideoCrawler(config)
            elif self.content_type == ContentType.NOVEL:
                self.crawler = NovelCrawler(config)
            elif self.content_type == ContentType.MUSIC:
                self.crawler = MusicCrawler(config)
            elif self.content_type == ContentType.MANGA:
                self.crawler = MangaCrawler(config)
            else:
                self.crawl_finished.emit(False, None, "无法识别的内容类型，请手动选择")
                return
            
            self.crawler.set_progress_callback(
                lambda c, t, m: self.progress_updated.emit(c, t, m)
            )
            
            if self.content_type == ContentType.NOVEL:
                # 使用用户设置的max_chapters，0表示下载全部章节
                result = self.crawler.crawl(self.url, download_content=True, max_chapters=self.max_chapters)
            elif self.content_type == ContentType.MANGA:
                # 漫画下载图片，使用max_chapters限制章节数，使用用户选择的保存路径
                result = self.crawler.crawl(
                    self.url, 
                    download_images=True, 
                    max_chapters=self.max_chapters if self.max_chapters > 0 else None,
                    download_dir=self.save_path
                )
            else:
                result = self.crawler.crawl(self.url)
            
            if self._is_cancelled:
                return
            
            if result.success and self.save_path:
                self.progress_updated.emit(95, 100, "正在保存内容...")
                self._save_content(result.data)
            
            if result.success:
                self.crawl_finished.emit(True, result.data, "")
            else:
                self.crawl_finished.emit(False, None, result.error_message)
                
        except Exception as e:
            self.crawl_finished.emit(False, None, f"爬取过程出错: {str(e)}")
    
    def _save_content(self, data):
        """保存爬取到的内容"""
        try:
            if isinstance(data, NovelInfo):
                save_file = os.path.join(self.save_path, f"{data.title}.txt")
                self.crawler.save_novel_to_file(data, save_file, 'txt')
                self.log_message.emit(f"内容已保存: {save_file}", "success")
            elif isinstance(data, MangaInfo):
                # 漫画图片已经下载到目录，这里只记录信息
                download_dir = getattr(data, 'download_dir', None)
                if download_dir:
                    self.log_message.emit(f"漫画已保存到: {download_dir}", "success")
                # 保存漫画信息文本
                info_file = os.path.join(self.save_path, f"{data.title}_信息.txt")
                self._save_manga_info(data, info_file)
        except Exception as e:
            self.log_message.emit(f"保存内容失败: {e}", "error")
    
    def _save_manga_info(self, manga_info: MangaInfo, save_path: str):
        """保存漫画信息到文本文件"""
        with open(save_path, 'w', encoding='utf-8') as f:
            f.write(f"《{manga_info.title}》\n")
            if manga_info.author:
                f.write(f"作者：{manga_info.author}\n")
            if manga_info.status:
                f.write(f"状态：{manga_info.status}\n")
            f.write("=" * 50 + "\n\n")
            
            if manga_info.description:
                f.write("【简介】\n")
                f.write(manga_info.description)
                f.write("\n\n" + "=" * 50 + "\n\n")
            
            if manga_info.tags:
                f.write(f"【标签】{', '.join(manga_info.tags)}\n\n")
            
            f.write(f"【章节列表】共{manga_info.total_chapters}章\n")
            for chapter in manga_info.chapters:
                status = "✓" if chapter.downloaded else "✗"
                f.write(f"{status} {chapter.title}")
                if chapter.total_images > 0:
                    f.write(f" ({chapter.downloaded_images}/{chapter.total_images}张)")
                f.write("\n")
    
    def cancel(self):
        """取消爬取任务"""
        self._is_cancelled = True
        if self.crawler:
            self.crawler.cancel()


class TechButton(QPushButton):
    """科技感按钮"""
    def __init__(self, text, color_type="cyan", parent=None):
        super().__init__(text, parent)
        self.color_type = color_type
        self.setMinimumHeight(42)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._setup_style()
    
    def _setup_style(self):
        colors = {
            "cyan": (TechColors.NEON_CYAN, "#00c8cc"),
            "blue": (TechColors.NEON_BLUE, "#0066cc"),
            "green": (TechColors.NEON_GREEN, "#00cc6a"),
            "purple": (TechColors.NEON_PURPLE, "#9900cc"),
            "pink": (TechColors.NEON_PINK, "#cc0066"),
            "orange": (TechColors.NEON_ORANGE, "#cc5200"),
        }
        
        primary, darker = colors.get(self.color_type, colors["cyan"])
        
        self.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {primary},
                    stop:1 {darker});
                color: {TechColors.BG_PRIMARY};
                border: 2px solid {primary};
                border-radius: 6px;
                padding: 10px 24px;
                font-weight: bold;
                font-size: 13px;
                text-transform: uppercase;
                letter-spacing: 1px;
            }}
            QPushButton:hover {{
                background: {primary};
                border: 2px solid {primary};
                box-shadow: 0 0 20px {primary}80;
            }}
            QPushButton:pressed {{
                background: {darker};
                border: 2px solid {darker};
            }}
            QPushButton:disabled {{
                background: {TechColors.BG_CARD};
                color: {TechColors.TEXT_MUTED};
                border: 2px solid {TechColors.BORDER};
            }}
        """)


class TechLineEdit(QLineEdit):
    """科技感输入框"""
    def __init__(self, placeholder="", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setMinimumHeight(44)
        self._setup_style()
    
    def _setup_style(self):
        self.setStyleSheet(f"""
            QLineEdit {{
                background-color: {TechColors.BG_INPUT};
                border: 2px solid {TechColors.BORDER};
                border-radius: 6px;
                padding: 10px 16px;
                color: {TechColors.TEXT_PRIMARY};
                font-size: 13px;
                selection-background-color: {TechColors.NEON_CYAN}40;
                selection-color: {TechColors.TEXT_PRIMARY};
            }}
            QLineEdit:focus {{
                border: 2px solid {TechColors.NEON_CYAN};
                box-shadow: 0 0 15px {TechColors.NEON_CYAN}40;
            }}
            QLineEdit::placeholder {{
                color: {TechColors.TEXT_MUTED};
            }}
        """)


class TechComboBox(QComboBox):
    """科技感下拉框"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(44)
        self._setup_style()
    
    def _setup_style(self):
        self.setStyleSheet(f"""
            QComboBox {{
                background-color: {TechColors.BG_INPUT};
                border: 2px solid {TechColors.BORDER};
                border-radius: 6px;
                padding: 10px 16px;
                color: {TechColors.TEXT_PRIMARY};
                font-size: 13px;
                min-width: 140px;
            }}
            QComboBox:hover {{
                border: 2px solid {TechColors.NEON_CYAN}80;
            }}
            QComboBox:focus {{
                border: 2px solid {TechColors.NEON_CYAN};
            }}
            QComboBox::drop-down {{
                border: none;
                width: 30px;
            }}
            QComboBox::down-arrow {{
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 5px solid {TechColors.NEON_CYAN};
                width: 0;
                height: 0;
            }}
            QComboBox QAbstractItemView {{
                background-color: {TechColors.BG_CARD};
                border: 2px solid {TechColors.BORDER};
                border-radius: 6px;
                color: {TechColors.TEXT_PRIMARY};
                selection-background-color: {TechColors.NEON_CYAN}40;
            }}
        """)


class TechProgressBar(QProgressBar):
    """科技感进度条"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(28)
        self.setTextVisible(True)
        self._setup_style()
    
    def _setup_style(self):
        self.setStyleSheet(f"""
            QProgressBar {{
                background-color: {TechColors.BG_INPUT};
                border: 2px solid {TechColors.BORDER};
                border-radius: 14px;
                text-align: center;
                color: {TechColors.TEXT_PRIMARY};
                font-weight: bold;
                font-size: 11px;
            }}
            QProgressBar::chunk {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {TechColors.NEON_CYAN},
                    stop:0.5 {TechColors.NEON_BLUE},
                    stop:1 {TechColors.NEON_PURPLE});
                border-radius: 12px;
                border: 1px solid {TechColors.NEON_CYAN}60;
            }}
        """)


class TechTextEdit(QTextEdit):
    """科技感文本框 - 增强版，支持滚动和扩展查看"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setMinimumHeight(200)
        self._setup_style()
        self._setup_scrollbar()
    
    def _setup_style(self):
        self.setStyleSheet(f"""
            QTextEdit {{
                background-color: {TechColors.BG_INPUT};
                border: 2px solid {TechColors.BORDER};
                border-radius: 8px;
                padding: 16px;
                color: {TechColors.TEXT_PRIMARY};
                font-family: 'Consolas', 'Microsoft YaHei', monospace;
                font-size: 12px;
                line-height: 1.6;
                selection-background-color: {TechColors.NEON_CYAN}40;
            }}
            QTextEdit:focus {{
                border: 2px solid {TechColors.NEON_CYAN}60;
            }}
            /* 滚动条样式 */
            QScrollBar:vertical {{
                background-color: {TechColors.BG_SECONDARY};
                width: 12px;
                border-radius: 6px;
            }}
            QScrollBar::handle:vertical {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 {TechColors.NEON_CYAN},
                    stop:1 {TechColors.NEON_BLUE});
                border-radius: 6px;
                min-height: 30px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 {TechColors.NEON_CYAN}80,
                    stop:1 {TechColors.NEON_BLUE}80);
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
                background: transparent;
            }}
        """)
    
    def _setup_scrollbar(self):
        """设置滚动条行为"""
        # 启用平滑滚动
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        
        # 连接滚动信号，用于自动滚动到底部
        self.verticalScrollBar().rangeChanged.connect(self._on_range_changed)
    
    def _on_range_changed(self, min_val, max_val):
        """当内容范围变化时，自动滚动到底部（如果之前在底部）"""
        scrollbar = self.verticalScrollBar()
        # 如果当前位置接近底部，则自动滚动到底部
        if scrollbar.value() >= scrollbar.maximum() - 50:
            scrollbar.setValue(max_val)
    
    def wheelEvent(self, event):
        """处理鼠标滚轮事件 - 平滑滚动"""
        # 获取当前滚动条
        scrollbar = self.verticalScrollBar()
        
        # 计算滚动步长
        delta = event.angleDelta().y()
        step = scrollbar.singleStep() * 3  # 每次滚动3行
        
        # 根据滚轮方向滚动
        if delta > 0:
            new_value = scrollbar.value() - step
        else:
            new_value = scrollbar.value() + step
        
        # 设置新值（会自动限制在范围内）
        scrollbar.setValue(new_value)
        
        # 接受事件
        event.accept()
    
    def append(self, text):
        """追加文本并自动滚动"""
        super().append(text)
        # 滚动到底部
        scrollbar = self.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())


class LogViewerDialog(QDialog):
    """日志查看对话框 - 独立的扩展查看窗口"""
    
    def __init__(self, parent=None, log_content=""):
        super().__init__(parent)
        self.setWindowTitle("◈ 日志查看器 ◈")
        self.setMinimumSize(900, 700)
        self.resize(1100, 800)
        
        self.log_content = log_content
        self._setup_ui()
        self._setup_style()
    
    def _setup_ui(self):
        """设置UI布局"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)
        
        # 标题栏
        header = QFrame()
        header.setStyleSheet(f"""
            QFrame {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {TechColors.BG_CARD},
                    stop:1 {TechColors.BG_SECONDARY});
                border: 1px solid {TechColors.NEON_CYAN}40;
                border-radius: 8px;
                padding: 12px;
            }}
        """)
        header_layout = QHBoxLayout(header)
        
        title = QLabel("◈ 系统日志")
        title.setStyleSheet(f"""
            color: {TechColors.NEON_CYAN};
            font-size: 16px;
            font-weight: bold;
            letter-spacing: 2px;
        """)
        header_layout.addWidget(title)
        
        header_layout.addStretch()
        
        # 操作提示
        hint = QLabel("🖱️ 滚轮滑动浏览 | 📋 Ctrl+C 复制 | ⌨️ 方向键导航")
        hint.setStyleSheet(f"color: {TechColors.TEXT_MUTED}; font-size: 11px;")
        header_layout.addWidget(hint)
        
        layout.addWidget(header)
        
        # 日志文本区域
        self.log_text = TechTextEdit()
        self.log_text.setPlainText(self.log_content)
        self.log_text.setMinimumHeight(500)
        layout.addWidget(self.log_text, stretch=1)
        
        # 底部工具栏
        toolbar = QHBoxLayout()
        toolbar.setSpacing(12)
        
        # 复制按钮
        copy_btn = TechButton("📋 复制全部", "cyan")
        copy_btn.setMinimumHeight(40)
        copy_btn.clicked.connect(self._copy_all)
        toolbar.addWidget(copy_btn)
        
        # 清空按钮
        clear_btn = TechButton("🗑️ 清空", "pink")
        clear_btn.setMinimumHeight(40)
        clear_btn.clicked.connect(self._clear_log)
        toolbar.addWidget(clear_btn)
        
        toolbar.addStretch()
        
        # 关闭按钮
        close_btn = TechButton("✕ 关闭", "blue")
        close_btn.setMinimumHeight(40)
        close_btn.clicked.connect(self.close)
        toolbar.addWidget(close_btn)
        
        layout.addLayout(toolbar)
    
    def _setup_style(self):
        """设置对话框样式"""
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {TechColors.BG_PRIMARY};
            }}
        """)
    
    def _copy_all(self):
        """复制所有日志到剪贴板"""
        clipboard = QApplication.clipboard()
        clipboard.setText(self.log_text.toPlainText())
        
        # 显示提示
        msg = QLabel("✓ 已复制到剪贴板")
        msg.setStyleSheet(f"""
            color: {TechColors.NEON_GREEN};
            font-size: 12px;
            padding: 8px 16px;
            background-color: {TechColors.NEON_GREEN}20;
            border: 1px solid {TechColors.NEON_GREEN};
            border-radius: 6px;
        """)
        msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # 在对话框中心显示提示
        msg.setParent(self)
        msg.move(self.width()//2 - 80, self.height()//2)
        msg.show()
        
        # 2秒后隐藏
        QTimer.singleShot(2000, msg.hide)
    
    def _clear_log(self):
        """清空日志"""
        self.log_text.clear()
    
    def set_log_content(self, content: str):
        """设置日志内容"""
        self.log_content = content
        self.log_text.setPlainText(content)
        # 滚动到底部
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
    
    def append_log(self, text: str):
        """追加日志"""
        self.log_text.append(text)
        self.log_content = self.log_text.toPlainText()


class TechCard(QFrame):
    """科技感卡片容器"""
    def __init__(self, title="", parent=None):
        super().__init__(parent)
        self.title = title
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._setup_style()
    
    def _setup_style(self):
        self.setStyleSheet(f"""
            TechCard {{
                background-color: {TechColors.BG_CARD};
                border: 1px solid {TechColors.BORDER};
                border-radius: 12px;
                padding: 20px;
            }}
            TechCard:hover {{
                border: 1px solid {TechColors.NEON_CYAN}40;
                box-shadow: 0 0 30px {TechColors.NEON_CYAN}20;
            }}
        """)


class MainWindow(QMainWindow):
    """科技风格主窗口"""
    
    def __init__(self):
        super().__init__()
        
        self.setWindowTitle("◈ 网络爬虫系统 v2.0 ◈")
        self.setMinimumSize(1200, 850)
        self.resize(1300, 900)
        
        # 初始化变量
        self.worker: Optional[CrawlerWorker] = None
        # 使用用户文档目录作为默认下载路径，避免硬编码路径在其他电脑上不可用
        self.default_download_path = self._get_default_download_path()
        os.makedirs(self.default_download_path, exist_ok=True)
        
        # 设置应用样式
        self._setup_global_style()
        
        # 创建UI
        self._create_menu_bar()
        self._create_central_widget()
        self._create_status_bar()
        
        # 显示使用声明
        QTimer.singleShot(100, self._show_disclaimer)
    
    def _get_default_download_path(self) -> str:
        """
        获取默认下载路径
        使用用户文档目录，确保在任何电脑上都能正常使用
        """
        try:
            # 获取用户文档目录
            documents_path = Path.home() / "Documents"
            
            # 如果Documents目录不存在，使用用户主目录
            if not documents_path.exists():
                documents_path = Path.home()
            
            # 创建下载子目录
            download_path = documents_path / "网络爬虫下载"
            
            return str(download_path)
        except Exception:
            # 如果获取失败，使用当前目录
            return str(Path.cwd() / "下载")
    
    def _setup_global_style(self):
        """设置全局样式"""
        self.setStyleSheet(f"""
            QMainWindow {{
                background-color: {TechColors.BG_PRIMARY};
            }}
            QMenuBar {{
                background-color: {TechColors.BG_SECONDARY};
                color: {TechColors.TEXT_PRIMARY};
                border-bottom: 1px solid {TechColors.BORDER};
                padding: 4px;
            }}
            QMenuBar::item {{
                background: transparent;
                padding: 6px 16px;
                border-radius: 4px;
            }}
            QMenuBar::item:selected {{
                background-color: {TechColors.NEON_CYAN}20;
                color: {TechColors.NEON_CYAN};
            }}
            QMenu {{
                background-color: {TechColors.BG_CARD};
                border: 1px solid {TechColors.BORDER};
                border-radius: 6px;
                padding: 8px;
            }}
            QMenu::item {{
                color: {TechColors.TEXT_PRIMARY};
                padding: 8px 24px;
                border-radius: 4px;
            }}
            QMenu::item:selected {{
                background-color: {TechColors.NEON_CYAN}20;
                color: {TechColors.NEON_CYAN};
            }}
            QStatusBar {{
                background-color: {TechColors.BG_SECONDARY};
                color: {TechColors.TEXT_SECONDARY};
                border-top: 1px solid {TechColors.BORDER};
                padding: 6px 16px;
            }}
            QLabel {{
                color: {TechColors.TEXT_PRIMARY};
            }}
            QGroupBox {{
                background-color: {TechColors.BG_CARD};
                border: 1px solid {TechColors.BORDER};
                border-radius: 12px;
                margin-top: 16px;
                padding-top: 16px;
                font-weight: bold;
                color: {TechColors.NEON_CYAN};
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 20px;
                padding: 0 12px;
                color: {TechColors.NEON_CYAN};
                font-size: 13px;
                text-transform: uppercase;
                letter-spacing: 2px;
            }}
            QScrollBar:vertical {{
                background-color: {TechColors.BG_INPUT};
                width: 12px;
                border-radius: 6px;
            }}
            QScrollBar::handle:vertical {{
                background-color: {TechColors.NEON_CYAN}60;
                border-radius: 6px;
                min-height: 30px;
            }}
            QScrollBar::handle:vertical:hover {{
                background-color: {TechColors.NEON_CYAN};
            }}
        """)
    
    def _create_menu_bar(self):
        """创建菜单栏"""
        menubar = self.menuBar()
        
        # 文件菜单
        file_menu = menubar.addMenu("◉ 系统")
        
        open_folder_action = QAction("◈ 打开下载目录", self)
        open_folder_action.triggered.connect(self._open_download_folder)
        file_menu.addAction(open_folder_action)
        
        file_menu.addSeparator()
        
        exit_action = QAction("◉ 退出", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # 工具菜单
        tools_menu = menubar.addMenu("◈ 工具")
        
        clear_log_action = QAction("◌ 清空日志", self)
        clear_log_action.triggered.connect(self._clear_log)
        tools_menu.addAction(clear_log_action)
        
        # 帮助菜单
        help_menu = menubar.addMenu("◉ 帮助")
        
        supported_sites_action = QAction("◈ 支持站点", self)
        supported_sites_action.triggered.connect(self._show_supported_sites)
        help_menu.addAction(supported_sites_action)
        
        help_menu.addSeparator()
        
        disclaimer_action = QAction("◌ 使用协议", self)
        disclaimer_action.triggered.connect(self._show_disclaimer)
        help_menu.addAction(disclaimer_action)
        
        about_action = QAction("◉ 关于系统", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)
    
    def _create_central_widget(self):
        """创建中央部件"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 主布局
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(20)
        main_layout.setContentsMargins(30, 30, 30, 30)
        
        # 标题区域
        self._create_header(main_layout)
        
        # 输入区域
        self._create_input_section(main_layout)
        
        # 控制区域
        self._create_control_section(main_layout)
        
        # 进度区域
        self._create_progress_section(main_layout)
        
        # 结果区域
        self._create_result_section(main_layout)
        
        # 底部信息区域
        self._create_footer_section(main_layout)
    
    def _create_header(self, parent_layout):
        """创建标题区域 - 科技感"""
        header_frame = QFrame()
        header_frame.setStyleSheet(f"""
            QFrame {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {TechColors.BG_CARD},
                    stop:0.5 {TechColors.BG_SECONDARY},
                    stop:1 {TechColors.BG_CARD});
                border: 1px solid {TechColors.BORDER};
                border-radius: 12px;
                padding: 24px;
            }}
        """)
        
        # 添加发光效果
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(30)
        shadow.setColor(QColor(TechColors.NEON_CYAN + "40"))
        shadow.setOffset(0, 0)
        header_frame.setGraphicsEffect(shadow)
        
        header_layout = QVBoxLayout(header_frame)
        header_layout.setSpacing(8)
        
        # 主标题 - 带霓虹效果
        title_label = QLabel("◈ 网络爬虫系统 ◈")
        title_font = QFont()
        title_font.setPointSize(28)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setStyleSheet(f"""
            color: {TechColors.NEON_CYAN};
            font-weight: bold;
            letter-spacing: 4px;
        """)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(title_label)
        
        # 副标题
        subtitle_label = QLabel("NETWORK CRAWLER SYSTEM v2.0")
        subtitle_font = QFont()
        subtitle_font.setPointSize(10)
        subtitle_label.setFont(subtitle_font)
        subtitle_label.setStyleSheet(f"""
            color: {TechColors.TEXT_MUTED};
            letter-spacing: 8px;
        """)
        subtitle_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(subtitle_label)
        
        # 装饰线
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet(f"""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 transparent,
                stop:0.3 {TechColors.NEON_CYAN},
                stop:0.7 {TechColors.NEON_PURPLE},
                stop:1 transparent);
            max-height: 2px;
            margin: 12px 80px;
        """)
        header_layout.addWidget(line)
        
        # 描述
        desc_label = QLabel("智能内容采集 · 多平台支持 · 高效稳定")
        desc_label.setStyleSheet(f"color: {TechColors.TEXT_SECONDARY}; letter-spacing: 2px;")
        desc_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(desc_label)
        
        parent_layout.addWidget(header_frame)
    
    def _create_input_section(self, parent_layout):
        """创建输入区域"""
        # URL输入卡片
        url_card = QGroupBox("目标地址")
        url_layout = QHBoxLayout(url_card)
        url_layout.setSpacing(16)
        
        self.url_input = TechLineEdit("输入要爬取的网页URL...")
        url_layout.addWidget(self.url_input)
        
        self.paste_btn = TechButton("粘贴", "blue")
        self.paste_btn.setMaximumWidth(100)
        self.paste_btn.clicked.connect(self._paste_url)
        url_layout.addWidget(self.paste_btn)
        
        parent_layout.addWidget(url_card)
        
        # 设置卡片
        settings_card = QGroupBox("参数配置")
        settings_layout = QGridLayout(settings_card)
        settings_layout.setSpacing(16)
        
        # 内容类型
        type_label = QLabel("内容类型:")
        type_label.setStyleSheet(f"color: {TechColors.TEXT_SECONDARY};")
        settings_layout.addWidget(type_label, 0, 0)
        
        self.type_combo = TechComboBox()
        self.type_combo.addItem("◈ 自动识别", None)
        self.type_combo.addItem("◉ 视频", ContentType.VIDEO)
        self.type_combo.addItem("◉ 小说", ContentType.NOVEL)
        self.type_combo.addItem("◉ 音乐", ContentType.MUSIC)
        self.type_combo.addItem("◉ 漫画", ContentType.MANGA)
        settings_layout.addWidget(self.type_combo, 0, 1)
        
        # 保存路径
        path_label = QLabel("存储路径:")
        path_label.setStyleSheet(f"color: {TechColors.TEXT_SECONDARY};")
        settings_layout.addWidget(path_label, 0, 2)
        
        path_layout = QHBoxLayout()
        path_layout.setSpacing(8)
        
        self.path_input = TechLineEdit()
        self.path_input.setText(self.default_download_path)
        self.path_input.setReadOnly(True)
        path_layout.addWidget(self.path_input)
        
        self.browse_btn = TechButton("浏览", "purple")
        self.browse_btn.setMaximumWidth(100)
        self.browse_btn.clicked.connect(self._browse_save_path)
        path_layout.addWidget(self.browse_btn)
        
        settings_layout.addLayout(path_layout, 0, 3)
        
        # 章节数设置（仅小说）
        chapters_label = QLabel("下载章节:")
        chapters_label.setStyleSheet(f"color: {TechColors.TEXT_SECONDARY};")
        settings_layout.addWidget(chapters_label, 1, 0)
        
        self.chapters_input = TechLineEdit()
        self.chapters_input.setPlaceholderText("0=全部章节")
        self.chapters_input.setText("0")  # 默认下载全部
        self.chapters_input.setMaximumWidth(120)
        settings_layout.addWidget(self.chapters_input, 1, 1)
        
        # 提示标签
        chapters_hint = QLabel("◌ 设置为0下载全部章节，或输入具体数字限制下载数量")
        chapters_hint.setStyleSheet(f"color: {TechColors.TEXT_MUTED}; font-size: 11px;")
        settings_layout.addWidget(chapters_hint, 1, 2, 1, 2)
        
        # 设置列宽
        settings_layout.setColumnStretch(1, 1)
        settings_layout.setColumnStretch(3, 2)
        
        parent_layout.addWidget(settings_card)
    
    def _create_control_section(self, parent_layout):
        """创建控制区域"""
        control_card = QGroupBox("操作控制")
        control_layout = QHBoxLayout(control_card)
        control_layout.setSpacing(20)
        
        # 左侧状态信息
        status_layout = QVBoxLayout()
        self.status_text = QLabel("◌ 系统就绪 - 等待指令")
        self.status_text.setStyleSheet(f"""
            color: {TechColors.NEON_GREEN};
            font-size: 13px;
            font-weight: bold;
            letter-spacing: 1px;
        """)
        status_layout.addWidget(self.status_text)
        
        status_hint = QLabel("提示: 粘贴URL后点击开始按钮")
        status_hint.setStyleSheet(f"color: {TechColors.TEXT_MUTED}; font-size: 11px;")
        status_layout.addWidget(status_hint)
        control_layout.addLayout(status_layout)
        
        control_layout.addStretch()
        
        # 按钮组
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(16)
        
        self.start_btn = TechButton("◈ 开始爬取", "cyan")
        self.start_btn.setMinimumSize(160, 48)
        self.start_btn.clicked.connect(self._start_crawl)
        btn_layout.addWidget(self.start_btn)
        
        self.cancel_btn = TechButton("◌ 终止任务", "pink")
        self.cancel_btn.setMinimumSize(140, 48)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._cancel_crawl)
        btn_layout.addWidget(self.cancel_btn)
        
        control_layout.addLayout(btn_layout)
        
        parent_layout.addWidget(control_card)
    
    def _create_progress_section(self, parent_layout):
        """创建进度区域"""
        progress_card = QGroupBox("任务进度")
        progress_layout = QVBoxLayout(progress_card)
        progress_layout.setSpacing(12)
        
        # 进度条
        self.progress_bar = TechProgressBar()
        self.progress_bar.setValue(0)
        progress_layout.addWidget(self.progress_bar)
        
        # 状态信息
        status_layout = QHBoxLayout()
        
        self.status_icon = QLabel("◌")
        self.status_icon.setStyleSheet(f"""
            color: {TechColors.NEON_CYAN};
            font-size: 18px;
            font-weight: bold;
        """)
        status_layout.addWidget(self.status_icon)
        
        self.status_label = QLabel("等待开始...")
        self.status_label.setStyleSheet(f"""
            color: {TechColors.TEXT_PRIMARY};
            font-weight: bold;
            font-size: 13px;
        """)
        status_layout.addWidget(self.status_label)
        
        status_layout.addStretch()
        
        # 时间显示
        self.time_label = QLabel("")
        self.time_label.setStyleSheet(f"color: {TechColors.TEXT_MUTED}; font-size: 11px;")
        status_layout.addWidget(self.time_label)
        
        progress_layout.addLayout(status_layout)
        
        parent_layout.addWidget(progress_card)
    
    def _create_result_section(self, parent_layout):
        """创建结果区域 - 增强版，支持扩展查看"""
        result_card = QGroupBox("日志输出")
        result_layout = QVBoxLayout(result_card)
        result_layout.setSpacing(12)
        
        # 顶部工具栏
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)
        
        # 日志标签
        log_label = QLabel("◈ 系统日志")
        log_label.setStyleSheet(f"""
            color: {TechColors.NEON_CYAN};
            font-size: 13px;
            font-weight: bold;
            letter-spacing: 1px;
        """)
        toolbar.addWidget(log_label)
        
        toolbar.addStretch()
        
        # 操作提示
        hint_label = QLabel("🖱️ 滚轮滑动浏览")
        hint_label.setStyleSheet(f"color: {TechColors.TEXT_MUTED}; font-size: 10px;")
        toolbar.addWidget(hint_label)
        
        # 扩展查看按钮
        expand_btn = QPushButton("🔍 扩展查看")
        expand_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        expand_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {TechColors.NEON_BLUE}20;
                color: {TechColors.NEON_BLUE};
                border: 1px solid {TechColors.NEON_BLUE}60;
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 11px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {TechColors.NEON_BLUE}40;
                border: 1px solid {TechColors.NEON_BLUE};
            }}
        """)
        expand_btn.clicked.connect(self._open_log_viewer)
        toolbar.addWidget(expand_btn)
        
        result_layout.addLayout(toolbar)
        
        # 日志文本区域
        self.result_text = TechTextEdit()
        self.result_text.setPlaceholderText(
            "◈ 系统初始化完成\n"
            "◈ 等待任务指令...\n\n"
            "支持的内容类型:\n"
            "  ◉ 视频 - 哔哩哔哩、爱奇艺、优酷、腾讯视频等\n"
            "  ◉ 小说 - 起点中文网、笔趣阁系列、纵横中文网等\n"
            "  ◉ 音乐 - 网易云音乐、QQ音乐、酷狗音乐等"
        )
        result_layout.addWidget(self.result_text)
        
        parent_layout.addWidget(result_card, stretch=1)
        
        # 初始化日志查看对话框
        self.log_viewer = None
    
    def _create_footer_section(self, parent_layout):
        """创建底部信息区域 - 优化版科技风格"""
        footer_frame = QFrame()
        footer_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {TechColors.BG_SECONDARY};
                border: 1px solid {TechColors.BORDER};
                border-radius: 8px;
            }}
        """)
        
        footer_layout = QVBoxLayout(footer_frame)
        footer_layout.setContentsMargins(16, 12, 16, 12)
        footer_layout.setSpacing(8)
        
        # 主内容区域 - 使用网格布局实现更好的对齐
        content_grid = QGridLayout()
        content_grid.setSpacing(16)
        content_grid.setColumnStretch(0, 1)
        content_grid.setColumnStretch(1, 2)
        content_grid.setColumnStretch(2, 1)
        
        # 左侧：使用规范
        usage_section = self._create_info_section(
            "使用规范", 
            TechColors.NEON_GREEN,
            ["仅供个人学习研究", "遵守robots协议", "尊重知识产权", "控制访问频率"]
        )
        content_grid.addLayout(usage_section, 0, 0)
        
        # 中间：支持站点 - 使用更紧凑的展示方式
        sites_section = self._create_sites_section()
        content_grid.addLayout(sites_section, 0, 1)
        
        # 右侧：快捷操作
        actions_section = self._create_actions_section()
        content_grid.addLayout(actions_section, 0, 2)
        
        footer_layout.addLayout(content_grid)
        
        # 分隔线
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setStyleSheet(f"""
            background-color: {TechColors.BORDER};
            max-height: 1px;
        """)
        footer_layout.addWidget(separator)
        
        # 底部状态栏信息
        bottom_bar = QHBoxLayout()
        bottom_bar.setSpacing(16)
        
        # 状态指示
        status_indicator = QLabel("● 系统就绪")
        status_indicator.setStyleSheet(f"""
            color: {TechColors.NEON_GREEN};
            font-size: 11px;
            font-weight: bold;
        """)
        bottom_bar.addWidget(status_indicator)
        
        # 版本信息
        version_label = QLabel("v2.0.0")
        version_label.setStyleSheet(f"color: {TechColors.TEXT_MUTED}; font-size: 10px;")
        bottom_bar.addWidget(version_label)
        
        bottom_bar.addStretch()
        
        # 免责声明
        disclaimer = QLabel("本工具仅供学习研究，请遵守相关法律法规")
        disclaimer.setStyleSheet(f"color: {TechColors.TEXT_MUTED}; font-size: 10px;")
        bottom_bar.addWidget(disclaimer)
        
        footer_layout.addLayout(bottom_bar)
        
        parent_layout.addWidget(footer_frame)
    
    def _create_info_section(self, title: str, color: str, items: list) -> QVBoxLayout:
        """创建信息展示区块"""
        layout = QVBoxLayout()
        layout.setSpacing(6)
        
        # 标题
        title_label = QLabel(f"◆ {title}")
        title_label.setStyleSheet(f"""
            color: {color};
            font-size: 12px;
            font-weight: bold;
            letter-spacing: 1px;
            padding-bottom: 4px;
            border-bottom: 1px solid {color}40;
        """)
        layout.addWidget(title_label)
        
        # 内容项
        for item in items:
            item_label = QLabel(f"› {item}")
            item_label.setStyleSheet(f"""
                color: {TechColors.TEXT_SECONDARY};
                font-size: 11px;
                padding-left: 8px;
            """)
            layout.addWidget(item_label)
        
        layout.addStretch()
        return layout
    
    def _create_sites_section(self) -> QVBoxLayout:
        """创建支持站点展示区块"""
        layout = QVBoxLayout()
        layout.setSpacing(6)
        
        # 标题
        title_label = QLabel("◆ 支持平台")
        title_label.setStyleSheet(f"""
            color: {TechColors.NEON_CYAN};
            font-size: 12px;
            font-weight: bold;
            letter-spacing: 1px;
            padding-bottom: 4px;
            border-bottom: 1px solid {TechColors.NEON_CYAN}40;
        """)
        layout.addWidget(title_label)
        
        # 站点分类 - 使用水平布局并排显示
        sites_container = QHBoxLayout()
        sites_container.setSpacing(12)
        
        # 视频平台
        video_box = self._create_site_category("视频", TechColors.NEON_BLUE, 
            ["哔哩哔哩", "爱奇艺", "优酷", "腾讯视频"])
        sites_container.addLayout(video_box)
        
        # 小说平台
        novel_box = self._create_site_category("小说", TechColors.NEON_PURPLE,
            ["起点", "笔趣阁", "纵横", "17K"])
        sites_container.addLayout(novel_box)
        
        # 音乐平台
        music_box = self._create_site_category("音乐", TechColors.NEON_PINK,
            ["网易云", "QQ音乐", "酷狗", "喜马拉雅"])
        sites_container.addLayout(music_box)
        
        sites_container.addStretch()
        layout.addLayout(sites_container)
        layout.addStretch()
        
        return layout
    
    def _create_site_category(self, name: str, color: str, sites: list) -> QVBoxLayout:
        """创建站点分类区块"""
        layout = QVBoxLayout()
        layout.setSpacing(4)
        
        # 分类名
        name_label = QLabel(name)
        name_label.setStyleSheet(f"""
            color: {color};
            font-size: 10px;
            font-weight: bold;
            background-color: {color}15;
            padding: 2px 8px;
            border-radius: 4px;
        """)
        layout.addWidget(name_label)
        
        # 站点列表
        sites_text = " · ".join(sites)
        sites_label = QLabel(sites_text)
        sites_label.setStyleSheet(f"""
            color: {TechColors.TEXT_SECONDARY};
            font-size: 10px;
        """)
        layout.addWidget(sites_label)
        
        return layout
    
    def _create_actions_section(self) -> QVBoxLayout:
        """创建快捷操作区块"""
        layout = QVBoxLayout()
        layout.setSpacing(6)
        
        # 标题
        title_label = QLabel("◆ 快捷操作")
        title_label.setStyleSheet(f"""
            color: {TechColors.NEON_ORANGE};
            font-size: 12px;
            font-weight: bold;
            letter-spacing: 1px;
            padding-bottom: 4px;
            border-bottom: 1px solid {TechColors.NEON_ORANGE}40;
        """)
        layout.addWidget(title_label)
        
        # 按钮组
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)
        
        # 打开目录按钮
        open_btn = QPushButton("打开目录")
        open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        open_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {TechColors.NEON_GREEN}15;
                color: {TechColors.NEON_GREEN};
                border: 1px solid {TechColors.NEON_GREEN}60;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 11px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {TechColors.NEON_GREEN}30;
                border: 1px solid {TechColors.NEON_GREEN};
            }}
            QPushButton:pressed {{
                background-color: {TechColors.NEON_GREEN}40;
            }}
        """)
        open_btn.clicked.connect(self._open_download_folder)
        btn_layout.addWidget(open_btn)
        
        # 清空日志按钮
        clear_btn = QPushButton("清空日志")
        clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {TechColors.NEON_ORANGE}15;
                color: {TechColors.NEON_ORANGE};
                border: 1px solid {TechColors.NEON_ORANGE}60;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 11px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {TechColors.NEON_ORANGE}30;
                border: 1px solid {TechColors.NEON_ORANGE};
            }}
            QPushButton:pressed {{
                background-color: {TechColors.NEON_ORANGE}40;
            }}
        """)
        clear_btn.clicked.connect(self._clear_log)
        btn_layout.addWidget(clear_btn)
        
        layout.addLayout(btn_layout)
        layout.addStretch()
        
        return layout
    
    def _create_status_bar(self):
        """创建状态栏"""
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage(f"◈ 系统就绪 | 存储路径: {self.default_download_path}")
    
    def _open_download_folder(self):
        """打开下载文件夹"""
        path = self.path_input.text()
        if os.path.exists(path):
            os.startfile(path)
        else:
            QMessageBox.warning(self, "提示", "目录不存在，将自动创建")
            os.makedirs(path, exist_ok=True)
            os.startfile(path)
    
    def _clear_log(self):
        """清空日志"""
        self.result_text.clear()
        self._add_log("系统日志已清空", "info")
    
    def _open_log_viewer(self):
        """打开日志查看器对话框"""
        if self.log_viewer is None or not self.log_viewer.isVisible():
            self.log_viewer = LogViewerDialog(self, self.result_text.toPlainText())
        else:
            # 更新现有对话框的内容
            self.log_viewer.set_log_content(self.result_text.toPlainText())
        
        self.log_viewer.show()
        self.log_viewer.raise_()
        self.log_viewer.activateWindow()
    
    def _add_log(self, message: str, level: str = "info"):
        """添加日志消息 - 同时更新日志查看器"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        color_map = {
            "info": TechColors.NEON_CYAN,
            "success": TechColors.NEON_GREEN,
            "warning": TechColors.NEON_ORANGE,
            "error": TechColors.NEON_PINK
        }
        
        icon_map = {
            "info": "◌",
            "success": "◈",
            "warning": "◉",
            "error": "◊"
        }
        
        color = color_map.get(level, TechColors.TEXT_PRIMARY)
        icon = icon_map.get(level, "◌")
        
        html = f'<span style="color: {TechColors.TEXT_MUTED};">[{timestamp}]</span> <span style="color: {color};">{icon} {message}</span>'
        self.result_text.append(html)
        
        # 如果日志查看器已打开，也同步更新
        if self.log_viewer is not None and self.log_viewer.isVisible():
            self.log_viewer.append_log(html)
    
    def _paste_url(self):
        """从剪贴板粘贴URL"""
        clipboard = QApplication.clipboard()
        url = clipboard.text()
        if url:
            self.url_input.setText(url)
            self._add_log("URL已从剪贴板粘贴", "info")
    
    def _browse_save_path(self):
        """浏览选择保存路径"""
        path = QFileDialog.getExistingDirectory(
            self, "选择存储目录", self.path_input.text()
        )
        if path:
            self.path_input.setText(path)
            self._add_log(f"存储路径已更新: {path}", "info")
    
    def _start_crawl(self):
        """开始爬取"""
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "警告", "请输入目标URL")
            return
        
        is_valid, error_msg = validate_url(url)
        if not is_valid:
            QMessageBox.warning(self, "URL错误", error_msg)
            return
        
        url = normalize_url(url)
        content_type = self.type_combo.currentData()
        save_path = self.path_input.text()
        
        if not os.path.exists(save_path):
            try:
                os.makedirs(save_path)
            except Exception as e:
                QMessageBox.warning(self, "错误", f"无法创建目录: {e}")
                return
        
        self.result_text.clear()
        self._set_ui_busy(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("初始化任务...")
        self.status_icon.setText("◈")
        self.status_text.setText("◈ 任务执行中 - 请勿关闭")
        self.status_text.setStyleSheet(f"color: {TechColors.NEON_CYAN}; font-size: 13px; font-weight: bold;")
        
        # 获取章节数设置
        max_chapters = 0
        try:
            max_chapters = int(self.chapters_input.text() or "0")
        except ValueError:
            max_chapters = 0
        
        self.worker = CrawlerWorker(url, content_type, save_path, max_chapters, self)
        self.worker.progress_updated.connect(self._update_progress)
        self.worker.crawl_finished.connect(self._crawl_finished)
        self.worker.content_type_detected.connect(self._content_type_detected)
        self.worker.log_message.connect(self._add_log)
        self.worker.start()
    
    def _cancel_crawl(self):
        """取消爬取"""
        if self.worker and self.worker.isRunning():
            reply = QMessageBox.question(
                self, "确认终止", "确定要终止当前任务吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            
            if reply == QMessageBox.StandardButton.Yes:
                self.worker.cancel()
                self.status_label.setText("正在终止...")
                self.status_icon.setText("◊")
    
    def _update_progress(self, current: int, total: int, message: str):
        """更新进度"""
        self.progress_bar.setValue(current)
        self.status_label.setText(message)
        self.status_bar.showMessage(message, 3000)
        
        # 更新图标动画
        if current < 30:
            self.status_icon.setText("◌")
        elif current < 60:
            self.status_icon.setText("◉")
        elif current < 90:
            self.status_icon.setText("◈")
        else:
            self.status_icon.setText("◆")
    
    def _content_type_detected(self, type_name: str, confidence: float):
        """内容类型识别完成"""
        confidence_pct = confidence * 100
        self._add_log(f"内容识别: {type_name} (置信度: {confidence_pct:.1f}%)", "info")
    
    def _crawl_finished(self, success: bool, data, error_message: str):
        """爬取完成处理"""
        self._set_ui_busy(False)
        
        if success:
            self.progress_bar.setValue(100)
            self.status_label.setText("任务完成")
            self.status_icon.setText("◆")
            self.status_text.setText("◈ 任务完成 - 系统就绪")
            self.status_text.setStyleSheet(f"color: {TechColors.NEON_GREEN}; font-size: 13px; font-weight: bold;")
            self.status_bar.showMessage("任务完成", 5000)
            
            self._display_result(data)
            self._add_log("任务执行完毕", "success")
            
            QMessageBox.information(self, "完成", "◈ 爬取任务已完成！")
        else:
            self.progress_bar.setValue(0)
            self.status_label.setText("任务失败")
            self.status_icon.setText("◊")
            self.status_text.setText("◌ 任务失败 - 请检查日志")
            self.status_text.setStyleSheet(f"color: {TechColors.NEON_PINK}; font-size: 13px; font-weight: bold;")
            self.status_bar.showMessage("任务失败", 5000)
            
            self._add_log(f"任务失败: {error_message}", "error")
            QMessageBox.critical(self, "错误", f"◊ 爬取失败：{error_message}")
    
    def _display_result(self, data):
        """显示爬取结果"""
        self.result_text.append(f"\n{'='*60}")
        self._add_log("爬取结果详情", "success")
        self.result_text.append(f"{'='*60}")
        
        if hasattr(data, 'title'):
            self.result_text.append(f"<span style='color: {TechColors.NEON_CYAN};'>◈ 标题:</span> {data.title}")
        
        if hasattr(data, 'author') and data.author:
            self.result_text.append(f"<span style='color: {TechColors.NEON_GREEN};'>◈ 作者:</span> {data.author}")
        
        if hasattr(data, 'artist') and data.artist:
            self.result_text.append(f"<span style='color: {TechColors.NEON_GREEN};'>◈ 歌手:</span> {data.artist}")
        
        if hasattr(data, 'album') and data.album:
            self.result_text.append(f"<span style='color: {TechColors.NEON_BLUE};'>◈ 专辑:</span> {data.album}")
        
        if hasattr(data, 'description') and data.description:
            desc = data.description[:200] + "..." if len(data.description) > 200 else data.description
            self.result_text.append(f"<span style='color: {TechColors.TEXT_SECONDARY};'>◈ 简介:</span> {desc}")
        
        if hasattr(data, 'total_chapters') and data.total_chapters > 0:
            self.result_text.append(f"<span style='color: {TechColors.NEON_PURPLE};'>◈ 章节:</span> {data.total_chapters}")
        
        # 漫画特有信息
        if isinstance(data, MangaInfo):
            if hasattr(data, 'status') and data.status:
                self.result_text.append(f"<span style='color: {TechColors.NEON_ORANGE};'>◈ 状态:</span> {data.status}")
            # 统计已下载图片数量
            total_images = sum(ch.total_images for ch in data.chapters)
            downloaded_images = sum(ch.downloaded_images for ch in data.chapters)
            if total_images > 0:
                self.result_text.append(f"<span style='color: {TechColors.NEON_GREEN};'>◈ 图片:</span> {downloaded_images}/{total_images} 张")
        
        if hasattr(data, 'duration') and data.duration:
            minutes = data.duration // 60
            seconds = data.duration % 60
            self.result_text.append(f"<span style='color: {TechColors.NEON_ORANGE};'>◈ 时长:</span> {minutes}:{seconds:02d}")
        
        if hasattr(data, 'tags') and data.tags:
            self.result_text.append(f"<span style='color: {TechColors.NEON_CYAN};'>◈ 标签:</span> {', '.join(data.tags[:5])}")
        
        self.result_text.append(f"<span style='color: {TechColors.NEON_GREEN};'>◈ 存储:</span> {self.path_input.text()}")
        self.result_text.append(f"{'='*60}\n")
    
    def _set_ui_busy(self, busy: bool):
        """设置UI忙状态"""
        self.start_btn.setEnabled(not busy)
        self.cancel_btn.setEnabled(busy)
        self.url_input.setEnabled(not busy)
        self.type_combo.setEnabled(not busy)
        self.browse_btn.setEnabled(not busy)
        
        if busy:
            self.status_text.setText("◈ 任务执行中...")
        else:
            self.status_text.setText("◌ 系统就绪")
    
    def _show_supported_sites(self):
        """显示支持的网站"""
        sites_text = f"""
        <h2 style='color: {TechColors.NEON_CYAN};'>◈ 支持站点列表</h2>
        
        <h3 style='color: {TechColors.NEON_BLUE};'>◉ 视频平台</h3>
        <p style='color: {TechColors.TEXT_SECONDARY};'>
        哔哩哔哩、爱奇艺、优酷、腾讯视频、芒果TV、乐视视频、搜狐视频、
        1905电影网、CCTV、抖音、快手、小红书、微博视频、A站、YouTube、Vimeo等
        </p>
        
        <h3 style='color: {TechColors.NEON_PURPLE};'>◉ 小说平台</h3>
        <p style='color: {TechColors.TEXT_SECONDARY};'>
        起点中文网、纵横中文网、17K小说网、晋江文学城、红袖添香、
        笔趣阁系列（bequge.com, biquge.com, xbiquge.la等）、
        书趣阁、书迷楼、悦读等
        </p>
        
        <h3 style='color: {TechColors.NEON_GREEN};'>◉ 音乐平台</h3>
        <p style='color: {TechColors.TEXT_SECONDARY};'>
        网易云音乐、QQ音乐、酷狗音乐、酷我音乐、虾米音乐、
        千千音乐、咪咕音乐、蜻蜓FM、喜马拉雅、荔枝FM、
        豆瓣音乐、百度音乐、Spotify、SoundCloud、Apple Music等
        </p>
        
        <h3 style='color: {TechColors.NEON_ORANGE};'>◉ 漫画平台</h3>
        <p style='color: {TechColors.TEXT_SECONDARY};'>
        腾讯动漫、快看漫画、哔哩哔哩漫画、漫画柜、动漫之家、
        有妖气、漫画台、看漫画、好多漫(haoduoman.com)、MangaFox、MangaReader等
        </p>
        
        <p style='color: {TechColors.TEXT_MUTED};'><i>注: 更多站点持续添加中...</i></p>
        """
        
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("支持站点")
        msg_box.setTextFormat(Qt.TextFormat.RichText)
        msg_box.setText(sites_text)
        msg_box.setStyleSheet(f"""
            QMessageBox {{
                background-color: {TechColors.BG_PRIMARY};
            }}
            QLabel {{
                color: {TechColors.TEXT_PRIMARY};
            }}
            QPushButton {{
                background-color: {TechColors.NEON_CYAN}20;
                color: {TechColors.NEON_CYAN};
                border: 1px solid {TechColors.NEON_CYAN};
                border-radius: 6px;
                padding: 8px 20px;
            }}
        """)
        msg_box.exec()
    
    def _show_disclaimer(self):
        """显示使用声明对话框"""
        disclaimer_text = f"""
        <h2 style='color: {TechColors.NEON_ORANGE};'>◉ 使用协议</h2>
        <p style='color: {TechColors.TEXT_PRIMARY};'><b>本工具仅供个人学习和技术研究使用。</b></p>
        
        <p style='color: {TechColors.TEXT_SECONDARY};'>使用者应遵守以下规定：</p>
        <ol style='color: {TechColors.TEXT_SECONDARY};'>
            <li>遵守中华人民共和国相关法律法规</li>
            <li>遵守目标网站的robots协议</li>
            <li>尊重知识产权和内容版权</li>
            <li>不得用于任何违法活动</li>
            <li>不得用于商业牟利行为</li>
            <li>控制访问频率，避免对目标网站造成过大负担</li>
        </ol>
        
        <p style='color: {TechColors.NEON_PINK};'><b>免责声明：</b></p>
        <p style='color: {TechColors.TEXT_SECONDARY};'>
        本工具按"现状"提供，作者不对使用本工具产生的任何后果承担责任。
        使用者应自行承担使用风险。
        </p>
        
        <p style='color: {TechColors.NEON_GREEN};'><b>继续使用即表示您同意以上条款。</b></p>
        """
        
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("使用协议")
        msg_box.setTextFormat(Qt.TextFormat.RichText)
        msg_box.setText(disclaimer_text)
        msg_box.setStyleSheet(f"""
            QMessageBox {{
                background-color: {TechColors.BG_PRIMARY};
            }}
            QLabel {{
                color: {TechColors.TEXT_PRIMARY};
            }}
            QPushButton {{
                background-color: {TechColors.NEON_CYAN}20;
                color: {TechColors.NEON_CYAN};
                border: 1px solid {TechColors.NEON_CYAN};
                border-radius: 6px;
                padding: 8px 20px;
            }}
        """)
        msg_box.exec()
    
    def _show_about(self):
        """显示关于对话框"""
        about_text = f"""
        <h2 style='color: {TechColors.NEON_CYAN};'>◈ 网络爬虫系统</h2>
        <p style='color: {TechColors.TEXT_SECONDARY};'><b>版本:</b> v2.0.0</p>
        <p style='color: {TechColors.TEXT_SECONDARY};'><b>用途:</b> 个人学习和技术研究</p>
        <p style='color: {TechColors.TEXT_SECONDARY};'><b>技术栈:</b> Python 3.8+ | PyQt6 | Requests | BeautifulSoup4</p>
        
        <p style='color: {TechColors.TEXT_PRIMARY};'>本系统演示了网络爬虫的核心技术：</p>
        <ul style='color: {TechColors.TEXT_SECONDARY};'>
            <li>URL验证和规范化</li>
            <li>内容类型自动识别</li>
            <li>网页内容爬取和解析</li>
            <li>多线程异步处理</li>
            <li>访问频率智能控制</li>
            <li>现代化UI界面设计</li>
        </ul>
        
        <p style='color: {TechColors.TEXT_MUTED};'><i>© 2026 网络爬虫系统. 保留所有权利.</i></p>
        """
        
        QMessageBox.about(self, "关于系统", about_text)
    
    def closeEvent(self, event):
        """窗口关闭事件处理"""
        if self.worker and self.worker.isRunning():
            reply = QMessageBox.question(
                self, "确认退出", "任务正在执行中，确定要退出吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            
            if reply == QMessageBox.StandardButton.Yes:
                self.worker.cancel()
                self.worker.wait(2000)
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()
