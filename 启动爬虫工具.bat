@echo off
chcp 65001 >nul
title 多内容类型爬虫工具
echo ========================================
echo    多内容类型爬虫工具 - 启动脚本
echo ========================================
echo.

REM 检查Python是否安装
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到Python，请先安装Python 3.8或更高版本
    echo 下载地址：https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [信息] Python版本：
python --version
echo.

REM 检查依赖包是否安装
echo [信息] 检查依赖包...
python -c "import PyQt6" >nul 2>&1
if errorlevel 1 (
    echo [警告] 缺少依赖包，正在安装...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo [错误] 依赖包安装失败，请手动运行：pip install -r requirements.txt
        pause
        exit /b 1
    )
    echo [信息] 依赖包安装完成
) else (
    echo [信息] 依赖包检查通过
)
echo.

REM 启动程序
echo [信息] 正在启动爬虫工具...
echo ========================================
python main.py

REM 程序退出后的处理
if errorlevel 1 (
    echo.
    echo [错误] 程序运行出错
    pause
) else (
    echo.
    echo [信息] 程序已退出
    timeout /t 3 /nobreak >nul
)
