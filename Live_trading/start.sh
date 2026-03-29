#!/bin/bash

# 实盘交易系统启动脚本
# 版本: 1.0.0
# 最后更新: 2026-03-08

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 项目目录
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="$PROJECT_DIR/logs"
PID_DIR="$PROJECT_DIR/pids"
CHARTS_DIR="$PROJECT_DIR/charts"

# 创建必要的目录
mkdir -p "$LOG_DIR" "$PID_DIR" "$CHARTS_DIR"

# 函数定义
print_header() {
    echo -e "${BLUE}"
    echo "╔══════════════════════════════════════════════════════════╗"
    echo "║                实盘交易系统启动器 v1.0.0                ║"
    echo "╚══════════════════════════════════════════════════════════╝"
    echo -e "${NC}"
}

print_menu() {
    echo -e "${YELLOW}请选择启动模式:${NC}"
    echo "  1) 🚀 基础模式 - 仅运行交易系统"
    echo "  2) 📊 增强模式 - 交易系统 + 终端监控"
    echo "  3) 🌐 完整模式 - 交易系统 + 终端监控 + Web监控"
    echo "  4) 🖥️  TUI模式 - 仅运行终端监控界面"
    echo "  5) 📈 图表模式 - 仅生成图表和报告"
    echo "  6) 🔧 验证模式 - 验证API和系统配置"
    echo "  7) 📋 状态模式 - 查看系统状态"
    echo "  8) 🛑 停止模式 - 停止所有服务"
    echo "  9) ❓ 帮助模式 - 显示帮助信息"
    echo "  0) 🚪 退出"
    echo ""
}

check_dependencies() {
    echo -e "${BLUE}检查系统依赖...${NC}"
    
    # 检查Python
    if ! command -v python3 &> /dev/null; then
        echo -e "${RED}错误: Python3 未安装${NC}"
        exit 1
    fi
    
    # 检查pip
    if ! command -v pip &> /dev/null; then
        echo -e "${RED}错误: pip 未安装${NC}"
        exit 1
    fi
    
    echo -e "${GREEN}✓ 系统依赖检查通过${NC}"
}

check_python_deps() {
    echo -e "${BLUE}检查Python依赖...${NC}"
    
    # 检查主要依赖包
    local required_packages=("requests" "rich" "pyyaml")
    local missing_packages=()
    
    for pkg in "${required_packages[@]}"; do
        if ! python3 -c "import $pkg" 2>/dev/null; then
            missing_packages+=("$pkg")
        fi
    done
    
    if [ ${#missing_packages[@]} -eq 0 ]; then
        echo -e "${GREEN}✓ Python依赖检查通过${NC}"
    else
        echo -e "${YELLOW}缺少以下Python包: ${missing_packages[*]}${NC}"
        echo -e "${BLUE}正在安装依赖...${NC}"
        pip install -r "$PROJECT_DIR/config/requirements.txt"
        echo -e "${GREEN}✓ 依赖安装完成${NC}"
    fi
}

check_api_config() {
    echo -e "${BLUE}检查API配置...${NC}"
    
    local config_file="$PROJECT_DIR/../Executor/exchanges/config.json"
    
    if [ ! -f "$config_file" ]; then
        echo -e "${YELLOW}警告: API配置文件不存在${NC}"
        echo -e "${BLUE}创建示例配置文件...${NC}"
        echo -e "${YELLOW}创建示例配置文件到当前目录...${NC}"
        cat > "$PROJECT_DIR/config/api_config_example.json" << EOF
{
    "exchanges": {
        "okx": {
            "api_key": "YOUR_OKX_API_KEY",
            "api_secret": "YOUR_OKX_API_SECRET",
            "passphrase": "YOUR_OKX_PASSPHRASE"
        },
        "gate": {
            "api_key": "YOUR_GATE_API_KEY",
            "api_secret": "YOUR_GATE_API_SECRET"
        }
    }
}
EOF
        echo -e "${YELLOW}请复制示例配置到 ../Executor/exchanges/config.json 并编辑${NC}"
        echo -e "${BLUE}示例文件: $PROJECT_DIR/config/api_config_example.json${NC}"
        return 1
        echo -e "${YELLOW}请编辑 $config_file 文件配置您的API密钥${NC}"
        return 1
    fi
    
    echo -e "${GREEN}✓ API配置文件存在${NC}"
    return 0
}

start_trading() {
    echo -e "${BLUE}启动交易系统...${NC}"
    
    local log_file="$LOG_DIR/trading_$(date +%Y%m%d_%H%M%S).log"
    local pid_file="$PID_DIR/trading.pid"
    
    # 启动交易系统
    cd "$PROJECT_DIR"
    python3 core/live_trading_enhanced.py > "$log_file" 2>&1 &
    local pid=$!
    
    # 保存PID
    echo $pid > "$pid_file"
    
    echo -e "${GREEN}✓ 交易系统已启动 (PID: $pid)${NC}"
    echo -e "${BLUE}日志文件: $log_file${NC}"
    
    # 等待系统初始化
    sleep 3
    
    # 检查是否运行正常
    if ps -p $pid > /dev/null; then
        echo -e "${GREEN}✓ 交易系统运行正常${NC}"
    else
        echo -e "${RED}✗ 交易系统启动失败，请检查日志${NC}"
        return 1
    fi
    
    return 0
}

start_tui_monitor() {
    echo -e "${BLUE}启动终端监控...${NC}"
    
    local log_file="$LOG_DIR/tui_$(date +%Y%m%d_%H%M%S).log"
    local pid_file="$PID_DIR/tui.pid"
    
    # 启动TUI监控
    cd "$PROJECT_DIR"
    python3 monitoring/tui_monitor.py > "$log_file" 2>&1 &
    local pid=$!
    
    # 保存PID
    echo $pid > "$pid_file"
    
    echo -e "${GREEN}✓ 终端监控已启动 (PID: $pid)${NC}"
    echo -e "${BLUE}日志文件: $log_file${NC}"
    echo -e "${YELLOW}按 'q' 键退出监控界面${NC}"
    
    return 0
}

start_http_monitor() {
    echo -e "${BLUE}启动Web监控...${NC}"
    
    local log_file="$LOG_DIR/http_$(date +%Y%m%d_%H%M%S).log"
    local pid_file="$PID_DIR/http.pid"
    
    # 启动HTTP监控
    cd "$PROJECT_DIR"
    python3 monitoring/simple_http_monitor.py > "$log_file" 2>&1 &
    local pid=$!
    
    # 保存PID
    echo $pid > "$pid_file"
    
    echo -e "${GREEN}✓ Web监控已启动 (PID: $pid)${NC}"
    echo -e "${BLUE}日志文件: $log_file${NC}"
    echo -e "${YELLOW}访问地址: http://localhost:8080${NC}"
    
    # 等待服务启动
    sleep 2
    
    # 检查服务是否正常
    if curl -s http://localhost:8080/status > /dev/null 2>&1; then
        echo -e "${GREEN}✓ Web监控服务正常${NC}"
    else
        echo -e "${YELLOW}⚠ Web监控服务可能未完全启动，请稍后重试${NC}"
    fi
    
    return 0
}

generate_charts() {
    echo -e "${BLUE}生成图表和报告...${NC}"
    
    cd "$PROJECT_DIR"
    
    # 生成图表
    python3 visualization/chart_generator.py
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ 图表生成完成${NC}"
        echo -e "${BLUE}图表保存位置: $CHARTS_DIR${NC}"
        
        # 显示生成的图表文件
        echo -e "${YELLOW}生成的图表:${NC}"
        ls -la "$CHARTS_DIR"/*.png 2>/dev/null || echo "暂无图表文件"
    else
        echo -e "${RED}✗ 图表生成失败${NC}"
        return 1
    fi
    
    return 0
}

validate_system() {
    echo -e "${BLUE}验证系统配置...${NC}"
    
    cd "$PROJECT_DIR"
    
    # 验证API
    echo -e "${BLUE}验证交易所API...${NC}"
    python3 utils/api_validator.py
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ API验证完成${NC}"
        echo -e "${BLUE}验证报告: api_validation_report.json${NC}"
    else
        echo -e "${RED}✗ API验证失败${NC}"
    fi
    
    # 测试监控系统
    echo -e "${BLUE}测试监控系统...${NC}"
    python3 utils/test_monitoring.py
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ 监控系统测试通过${NC}"
    else
        echo -e "${RED}✗ 监控系统测试失败${NC}"
    fi
    
    return 0
}

show_status() {
    echo -e "${BLUE}系统状态检查...${NC}"
    
    echo -e "${YELLOW}进程状态:${NC}"
    
    # 检查交易系统
    if [ -f "$PID_DIR/trading.pid" ]; then
        local pid=$(cat "$PID_DIR/trading.pid")
        if ps -p $pid > /dev/null; then
            echo -e "  ${GREEN}✓ 交易系统: 运行中 (PID: $pid)${NC}"
        else
            echo -e "  ${RED}✗ 交易系统: 已停止${NC}"
        fi
    else
        echo -e "  ${YELLOW}⚠ 交易系统: 未运行${NC}"
    fi
    
    # 检查TUI监控
    if [ -f "$PID_DIR/tui.pid" ]; then
        local pid=$(cat "$PID_DIR/tui.pid")
        if ps -p $pid > /dev/null; then
            echo -e "  ${GREEN}✓ TUI监控: 运行中 (PID: $pid)${NC}"
        else
            echo -e "  ${RED}✗ TUI监控: 已停止${NC}"
        fi
    else
        echo -e "  ${YELLOW}⚠ TUI监控: 未运行${NC}"
    fi
    
    # 检查HTTP监控
    if [ -f "$PID_DIR/http.pid" ]; then
        local pid=$(cat "$PID_DIR/http.pid")
        if ps -p $pid > /dev/null; then
            echo -e "  ${GREEN}✓ HTTP监控: 运行中 (PID: $pid)${NC}"
            echo -e "  ${BLUE}  访问地址: http://localhost:8080${NC}"
        else
            echo -e "  ${RED}✗ HTTP监控: 已停止${NC}"
        fi
    else
        echo -e "  ${YELLOW}⚠ HTTP监控: 未运行${NC}"
    fi
    
    echo -e "${YELLOW}日志文件:${NC}"
    ls -la "$LOG_DIR"/*.log 2>/dev/null | head -5
    
    echo -e "${YELLOW}图表文件:${NC}"
    ls -la "$CHARTS_DIR"/*.png 2>/dev/null | head -5 || echo "  暂无图表"
    
    echo -e "${YELLOW}磁盘使用:${NC}"
    du -sh "$PROJECT_DIR"/*
}

stop_all() {
    echo -e "${BLUE}停止所有服务...${NC}"
    
    # 停止所有进程
    for pid_file in "$PID_DIR"/*.pid; do
        if [ -f "$pid_file" ]; then
            local pid=$(cat "$pid_file")
            if ps -p $pid > /dev/null; then
                echo -e "${BLUE}停止进程 (PID: $pid)...${NC}"
                kill $pid
                sleep 1
                
                if ps -p $pid > /dev/null; then
                    echo -e "${YELLOW}强制停止进程 (PID: $pid)...${NC}"
                    kill -9 $pid
                fi
                
                echo -e "${GREEN}✓ 进程已停止${NC}"
            fi
            rm -f "$pid_file"
        fi
    done
    
    echo -e "${GREEN}✓ 所有服务已停止${NC}"
}

show_help() {
    echo -e "${BLUE}实盘交易系统帮助信息${NC}"
    echo ""
    echo -e "${YELLOW}项目结构:${NC}"
    echo "  core/          - 核心交易模块"
    echo "  monitoring/    - 监控系统"
    echo "  visualization/ - 可视化模块"
    echo "  utils/         - 工具脚本"
    echo "  config/        - 配置文件"
    echo "  logs/          - 日志文件"
    echo "  charts/        - 图表文件"
    echo ""
    echo -e "${YELLOW}配置文件:${NC}"
    echo "  config/monitoring_config.yaml - 监控系统配置"
    echo "  core/Executor/exchanges/config.json - 交易所API配置"
    echo ""
    echo -e "${YELLOW}常用命令:${NC}"
    echo "  ./start.sh              - 启动菜单"
    echo "  ./utils/start_trading.sh - 启动交易"
    echo "  python3 monitoring/tui_monitor.py - 启动终端监控"
    echo "  python3 monitoring/simple_http_monitor.py - 启动Web监控"
    echo ""
    echo -e "${YELLOW}访问地址:${NC}"
    echo "  Web监控: http://localhost:8080"
    echo "  API接口: http://localhost:8080/api/status"
    echo ""
    echo -e "${YELLOW}日志文件:${NC}"
    echo "  logs/trading_*.log - 交易日志"
    echo "  logs/tui_*.log     - 终端监控日志"
    echo "  logs/http_*.log    - Web监控日志"
}

# 主函数
main() {
    print_header
    
    while true; do
        print_menu
        
        read -p "请选择 (0-9): " choice
        
        case $choice in
            1)
                # 基础模式
                check_dependencies
                check_python_deps
                check_api_config
                start_trading
                ;;
            2)
                # 增强模式
                check_dependencies
                check_python_deps
                check_api_config
                start_trading
                sleep 2
                start_tui_monitor
                ;;
            3)
                # 完整模式
                check_dependencies
                check_python_deps
                check_api_config
                start_trading
                sleep 2
                start_tui_monitor
                sleep 2
                start_http_monitor
                ;;
            4)
                # TUI模式
                check_dependencies
                check_python_deps
                start_tui_monitor
                ;;
            5)
                # 图表模式
                check_dependencies
                check_python_deps
                generate_charts
                ;;
            6)
                # 验证模式
                check_dependencies
                check_python_deps
                validate_system
                ;;
            7)
                # 状态模式
                show_status
                ;;
            8)
                # 停止模式
                stop_all
                ;;
            9)
                # 帮助模式
                show_help
                ;;
            0)
                # 退出
                echo -e "${GREEN}感谢使用实盘交易系统！${NC}"
                exit 0
                ;;
            *)
                echo -e "${RED}无效的选择，请重新输入${NC}"
                ;;
        esac
        
        echo ""
        read -p "按回车键继续..." dummy
        clear
    done
}

# 脚本入口
if [ "$1" = "status" ]; then
    show_status
elif [ "$1" = "stop" ]; then
    stop_all
elif [ "$1" = "help" ]; then
    show_help
else
    main
fi