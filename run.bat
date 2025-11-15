@echo off
REM AgentScope 快速运行脚本
REM 使用内置 API 配置，无需设置环境变量

echo ========================================
echo AgentScope 数据集运行器
echo ========================================
echo.

REM 检查 Python 是否安装
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3.8+
    pause
    exit /b 1
)

REM 运行程序（使用默认数据集）
python dataset_runner.py

pause

