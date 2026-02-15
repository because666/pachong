# -*- mode: python ; coding: utf-8 -*-
import sys
import os

# 项目根目录 - 使用绝对路径
project_root = r'D:\study1\爬虫'

# 图标路径
icon_path = os.path.join(project_root, '生成超现实插画.png')

# 添加数据文件
datas = [
    # (源路径, 目标路径)
    (os.path.join(project_root, 'core'), 'core'),
    (os.path.join(project_root, 'gui'), 'gui'),
    (os.path.join(project_root, 'utils'), 'utils'),
]

# 隐藏导入
hiddenimports = [
    'core.base_crawler',
    'core.content_type',
    'core.novel_crawler',
    'core.video_crawler',
    'core.music_crawler',
    'core.manga_crawler',
    'gui.main_window',
    'utils.url_validator',
    'requests',
    'bs4',
    'PyQt6',
    'PyQt6.QtCore',
    'PyQt6.QtGui',
    'PyQt6.QtWidgets',
]

# 二进制文件
binaries = []

# 排除不必要的模块（注意不要排除requests/urllib3依赖的模块）
excludes = [
    'matplotlib',
    'numpy',
    'pandas',
    'scipy',
    'tkinter',
    'unittest',
    'test',
    'pydoc',
    # 'email',  # urllib3需要email模块，不能排除
    # 'http.server',  # 某些库可能需要
    'xmlrpc',
]

a = Analysis(
    [os.path.join(project_root, 'main.py')],
    pathex=[project_root],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=None,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=None)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='网络爬虫系统',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # 不显示控制台窗口
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon_path,  # 设置图标
)
