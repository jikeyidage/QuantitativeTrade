#!/bin/bash

# 实盘交易启动脚本
# 提供多种监控模式选择

echo "=========================================="
echo "    增强版实盘交易系统启动脚本"
echo "=========================================="
echo ""

# 检查Python环境
if ! command -v python3 &> /dev/null; then
    echo "❌ 未找到python3，请先安装Python"
    exit 1
fi

# 检查依赖
echo "🔍 检查Python依赖..."
REQUIRED_PACKAGES=("matplotlib" "numpy")
MISSING_PACKAGES=()

for pkg in "${REQUIRED_PACKAGES[@]}"; do
    if ! python3 -c "import $pkg" &> /dev/null; then
        MISSING_PACKAGES+=("$pkg")
    fi
done

if [ ${#MISSING_PACKAGES[@]} -ne 0 ]; then
    echo "⚠️  缺少以下Python包: ${MISSING_PACKAGES[*]}"
    read -p "是否安装? (y/n): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "正在安装依赖..."
        pip3 install "${MISSING_PACKAGES[@]}"
    else
        echo "❌ 缺少必要依赖，无法继续"
        exit 1
    fi
fi

# 选择监控模式
echo ""
echo "📊 请选择监控模式:"
echo "  1) 基础模式 - 仅日志记录"
echo "  2) 增强模式 - 日志 + 终端监控"
echo "  3) 完整模式 - 日志 + 终端监控 + HTTP监控"
echo "  4) TUI模式 - 终端图形界面监控"
echo "  5) 仅生成日报表"
echo ""

read -p "请输入选项 (1-5): " -n 1 -r
echo

case $REPLY in
    1)
        echo "🚀 启动基础模式..."
        export MONITOR_MODE="basic"
        python3 live_trading_enhanced.py
        ;;
    2)
        echo "🚀 启动增强模式..."
        export MONITOR_MODE="enhanced"
        python3 live_trading_enhanced.py
        ;;
    3)
        echo "🚀 启动完整模式..."
        echo "📡 HTTP监控将在 http://localhost:8080/status 可用"
        export MONITOR_MODE="full"
        python3 live_trading_enhanced.py
        ;;
    4)
        echo "🚀 启动TUI模式..."
        echo "📺 启动终端图形界面..."
        python3 tui_monitor.py
        ;;
    5)
        echo "📋 生成日报表..."
        python3 -c "
from chart_generator import chart_generator
from datetime import datetime
import os

print('正在生成日报表...')
report = chart_generator.generate_daily_report()
if report and os.path.exists(report):
    print(f'✅ 日报表已生成: {report}')
    print('')
    print('报表内容:')
    print('='*50)
    with open(report, 'r', encoding='utf-8') as f:
        print(f.read())
else:
    print(f'❌ 生成失败: {report}')
        "
        ;;
    *)
        echo "❌ 无效选项"
        exit 1
        ;;
esac

echo ""
echo "=========================================="
echo "    交易系统已停止"
echo "=========================================="