#!/bin/bash

# 交易监控启动脚本
# 可以启动TUI监控、HTTP监控或两者同时启动

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 配置
HTTP_PORT=8080
HTTP_HOST="0.0.0.0"
LOG_DIR="./logs"
PID_DIR="./pids"

# 创建必要的目录
mkdir -p "$LOG_DIR"
mkdir -p "$PID_DIR"

# 函数：打印带颜色的消息
print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 函数：检查进程是否在运行
check_process() {
    local pid_file="$1"
    if [ -f "$pid_file" ]; then
        local pid=$(cat "$pid_file")
        if ps -p "$pid" > /dev/null 2>&1; then
            return 0
        else
            rm -f "$pid_file"
            return 1
        fi
    fi
    return 1
}

# 函数：启动HTTP监控
start_http_monitor() {
    local pid_file="$PID_DIR/http_monitor.pid"
    local log_file="$LOG_DIR/http_monitor.log"
    
    if check_process "$pid_file"; then
        print_warning "HTTP监控已经在运行 (PID: $(cat $pid_file))"
        return 0
    fi
    
    print_info "启动HTTP监控面板..."
    nohup python3 simple_http_monitor.py > "$log_file" 2>&1 &
    local pid=$!
    echo $pid > "$pid_file"
    
    sleep 2
    if check_process "$pid_file"; then
        print_success "HTTP监控启动成功 (PID: $pid)"
        print_info "访问地址: http://localhost:$HTTP_PORT"
        print_info "日志文件: $log_file"
    else
        print_error "HTTP监控启动失败"
        rm -f "$pid_file"
        return 1
    fi
}

# 函数：启动TUI监控
start_tui_monitor() {
    local pid_file="$PID_DIR/tui_monitor.pid"
    local log_file="$LOG_DIR/tui_monitor.log"
    
    if check_process "$pid_file"; then
        print_warning "TUI监控已经在运行 (PID: $(cat $pid_file))"
        return 0
    fi
    
    print_info "启动TUI监控面板..."
    nohup python3 tui_monitor.py > "$log_file" 2>&1 &
    local pid=$!
    echo $pid > "$pid_file"
    
    sleep 2
    if check_process "$pid_file"; then
        print_success "TUI监控启动成功 (PID: $pid)"
        print_info "日志文件: $log_file"
    else
        print_error "TUI监控启动失败"
        rm -f "$pid_file"
        return 1
    fi
}

# 函数：启动增强版实盘交易
start_enhanced_trading() {
    local pid_file="$PID_DIR/enhanced_trading.pid"
    local log_file="$LOG_DIR/enhanced_trading.log"
    
    if check_process "$pid_file"; then
        print_warning "增强版实盘交易已经在运行 (PID: $(cat $pid_file))"
        return 0
    fi
    
    print_info "启动增强版实盘交易..."
    nohup python3 live_trading_enhanced.py > "$log_file" 2>&1 &
    local pid=$!
    echo $pid > "$pid_file"
    
    sleep 2
    if check_process "$pid_file"; then
        print_success "增强版实盘交易启动成功 (PID: $pid)"
        print_info "日志文件: $log_file"
    else
        print_error "增强版实盘交易启动失败"
        rm -f "$pid_file"
        return 1
    fi
}

# 函数：停止进程
stop_process() {
    local name="$1"
    local pid_file="$PID_DIR/$2"
    
    if [ -f "$pid_file" ]; then
        local pid=$(cat "$pid_file")
        print_info "停止$name (PID: $pid)..."
        kill "$pid" 2>/dev/null || true
        sleep 1
        if ps -p "$pid" > /dev/null 2>&1; then
            kill -9 "$pid" 2>/dev/null || true
        fi
        rm -f "$pid_file"
        print_success "$name已停止"
    else
        print_warning "$name未运行"
    fi
}

# 函数：显示状态
show_status() {
    echo -e "\n${BLUE}=== 交易监控系统状态 ===${NC}"
    
    local processes=(
        "HTTP监控:http_monitor.pid"
        "TUI监控:tui_monitor.pid"
        "增强版实盘交易:enhanced_trading.pid"
    )
    
    for process in "${processes[@]}"; do
        local name="${process%:*}"
        local pid_file="${process#*:}"
        
        if check_process "$PID_DIR/$pid_file"; then
            local pid=$(cat "$PID_DIR/$pid_file" 2>/dev/null)
            echo -e "${GREEN}✓${NC} $name: 运行中 (PID: $pid)"
        else
            echo -e "${RED}✗${NC} $name: 未运行"
        fi
    done
    
    # 显示端口占用情况
    echo -e "\n${BLUE}端口占用情况:${NC}"
    if netstat -tuln 2>/dev/null | grep ":$HTTP_PORT" > /dev/null; then
        echo -e "${GREEN}✓${NC} HTTP端口 $HTTP_PORT: 已占用"
    else
        echo -e "${RED}✗${NC} HTTP端口 $HTTP_PORT: 未占用"
    fi
}

# 函数：显示帮助
show_help() {
    echo -e "${BLUE}交易监控系统管理脚本${NC}"
    echo ""
    echo "用法: $0 [命令]"
    echo ""
    echo "命令:"
    echo "  start [all|http|tui|trading]  启动监控组件"
    echo "  stop [all|http|tui|trading]   停止监控组件"
    echo "  restart [all|http|tui|trading] 重启监控组件"
    echo "  status                        显示系统状态"
    echo "  logs [component]              查看日志"
    echo "  help                          显示此帮助信息"
    echo ""
    echo "示例:"
    echo "  $0 start all                  启动所有组件"
    echo "  $0 start http                 启动HTTP监控"
    echo "  $0 stop tui                   停止TUI监控"
    echo "  $0 status                     显示状态"
    echo "  $0 logs http                  查看HTTP监控日志"
}

# 函数：查看日志
show_logs() {
    local component="$1"
    local log_file="$LOG_DIR/${component}.log"
    
    if [ -f "$log_file" ]; then
        print_info "显示 $component 日志 (最后100行):"
        echo "=========================================="
        tail -100 "$log_file"
        echo "=========================================="
    else
        print_error "日志文件不存在: $log_file"
    fi
}

# 主逻辑
case "$1" in
    start)
        case "$2" in
            http)
                start_http_monitor
                ;;
            tui)
                start_tui_monitor
                ;;
            trading)
                start_enhanced_trading
                ;;
            all|"")
                print_info "启动所有监控组件..."
                start_http_monitor
                start_tui_monitor
                start_enhanced_trading
                ;;
            *)
                print_error "未知的组件: $2"
                show_help
                exit 1
                ;;
        esac
        ;;
        
    stop)
        case "$2" in
            http)
                stop_process "HTTP监控" "http_monitor.pid"
                ;;
            tui)
                stop_process "TUI监控" "tui_monitor.pid"
                ;;
            trading)
                stop_process "增强版实盘交易" "enhanced_trading.pid"
                ;;
            all|"")
                print_info "停止所有监控组件..."
                stop_process "HTTP监控" "http_monitor.pid"
                stop_process "TUI监控" "tui_monitor.pid"
                stop_process "增强版实盘交易" "enhanced_trading.pid"
                ;;
            *)
                print_error "未知的组件: $2"
                show_help
                exit 1
                ;;
        esac
        ;;
        
    restart)
        case "$2" in
            http)
                stop_process "HTTP监控" "http_monitor.pid"
                sleep 1
                start_http_monitor
                ;;
            tui)
                stop_process "TUI监控" "tui_monitor.pid"
                sleep 1
                start_tui_monitor
                ;;
            trading)
                stop_process "增强版实盘交易" "enhanced_trading.pid"
                sleep 1
                start_enhanced_trading
                ;;
            all|"")
                print_info "重启所有监控组件..."
                stop_process "HTTP监控" "http_monitor.pid"
                stop_process "TUI监控" "tui_monitor.pid"
                stop_process "增强版实盘交易" "enhanced_trading.pid"
                sleep 2
                start_http_monitor
                start_tui_monitor
                start_enhanced_trading
                ;;
            *)
                print_error "未知的组件: $2"
                show_help
                exit 1
                ;;
        esac
        ;;
        
    status)
        show_status
        ;;
        
    logs)
        case "$2" in
            http)
                show_logs "http_monitor"
                ;;
            tui)
                show_logs "tui_monitor"
                ;;
            trading)
                show_logs "enhanced_trading"
                ;;
            "")
                print_info "可用日志:"
                ls -la "$LOG_DIR/"*.log 2>/dev/null | awk '{print $9}' | xargs -I {} basename {} .log
                ;;
            *)
                print_error "未知的组件: $2"
                show_help
                exit 1
                ;;
        esac
        ;;
        
    help|--help|-h)
        show_help
        ;;
        
    *)
        print_error "未知命令: $1"
        show_help
        exit 1
        ;;
esac

exit 0