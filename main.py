"""
程序入口文件 - 用于PyInstaller打包
"""
import sys
import os

# 添加当前目录到路径
if getattr(sys, 'frozen', False):
    # 如果是打包后的可执行文件
    application_path = os.path.dirname(sys.executable)
else:
    # 如果是直接运行Python脚本
    application_path = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(0, application_path)

from gui.main_window import MainWindow
from PyQt6.QtWidgets import QApplication


def main():
    """主函数"""
    app = QApplication(sys.argv)
    
    # 设置应用程序信息
    app.setApplicationName("网络爬虫系统")
    app.setApplicationVersion("2.0.0")
    
    # 创建并显示主窗口
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
