"""
TUI监控面板
提供终端可视化监控界面
"""

import time
import curses
from datetime import datetime
from typing import Dict, List
from monitoring import logger

class TradingTUI:
    """交易TUI监控面板"""
    
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.running = True
        self.update_interval = 1.0  # 秒
        
        # 初始化颜色
        curses.start_color()
        curses.use_default_colors()
        
        # 定义颜色对
        curses.init_pair(1, curses.COLOR_GREEN, curses.COLOR_BLACK)   # 成功/买入
        curses.init_pair(2, curses.COLOR_RED, curses.COLOR_BLACK)     # 失败/卖出
        curses.init_pair(3, curses.COLOR_YELLOW, curses.COLOR_BLACK)  # 警告
        curses.init_pair(4, curses.COLOR_CYAN, curses.COLOR_BLACK)    # 信息
        curses.init_pair(5, curses.COLOR_MAGENTA, curses.COLOR_BLACK) # 标题
        
    def run(self):
        """运行TUI"""
        curses.curs_set(0)  # 隐藏光标
        self.stdscr.nodelay(1)  # 非阻塞输入
        
        while self.running:
            self.stdscr.clear()
            self._draw_interface()
            self.stdscr.refresh()
            
            # 检查输入
            key = self.stdscr.getch()
            if key == ord('q'):
                self.running = False
            elif key == ord('r'):
                self._refresh_data()
                
            time.sleep(self.update_interval)
            
    def _draw_interface(self):
        """绘制界面"""
        height, width = self.stdscr.getmaxyx()
        
        # 标题栏
        title = "📈 交易监控面板"
        time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        title_line = f"{title} - {time_str}"
        self.stdscr.addstr(0, (width - len(title_line)) // 2, title_line, curses.color_pair(5))
        self.stdscr.addstr(1, 0, "=" * width, curses.color_pair(5))
        
        # 获取状态数据
        status = logger.get_status_summary()
        
        # 统计信息区域
        self.stdscr.addstr(3, 2, "📊 统计信息:", curses.color_pair(4))
        self.stdscr.addstr(4, 4, f"信号数量: {status['signals_count']}")
        self.stdscr.addstr(5, 4, f"订单数量: {status['orders_count']}")
        self.stdscr.addstr(6, 4, f"成交数量: {status['trades_count']}")
        
        # 最近信号
        row = 8
        self.stdscr.addstr(row, 2, "📈 最近信号:", curses.color_pair(4))
        row += 1
        
        if status['recent_signals']:
            for i, sig in enumerate(status['recent_signals'][-5:]):
                color = curses.color_pair(1) if sig['action'] == 'buy' else curses.color_pair(2)
                sig_str = f"  {sig['exchange']} {sig['symbol']} {sig['action']} {sig['amount']} @ {sig['price']}"
                if row < height - 2:
                    self.stdscr.addstr(row, 4, sig_str, color)
                    row += 1
        else:
            if row < height - 2:
                self.stdscr.addstr(row, 4, "  暂无信号", curses.color_pair(3))
                row += 1
                
        # 最近订单
        row += 1
        self.stdscr.addstr(row, 2, "📋 最近订单:", curses.color_pair(4))
        row += 1
        
        if status['recent_orders']:
            for i, order in enumerate(status['recent_orders'][-5:]):
                color = curses.color_pair(1) if order['status'] == 'filled' else curses.color_pair(3)
                order_str = f"  {order['exchange']} {order['symbol']} {order['side']} {order['amount']} @ {order['price']} - {order['status']}"
                if row < height - 2:
                    self.stdscr.addstr(row, 4, order_str, color)
                    row += 1
        else:
            if row < height - 2:
                self.stdscr.addstr(row, 4, "  暂无订单", curses.color_pair(3))
                row += 1
                
        # 最近成交
        row += 1
        self.stdscr.addstr(row, 2, "💰 最近成交:", curses.color_pair(4))
        row += 1
        
        if status['recent_trades']:
            for i, trade in enumerate(status['recent_trades'][-5:]):
                color = curses.color_pair(1) if trade['side'] == 'buy' else curses.color_pair(2)
                trade_str = f"  {trade['exchange']} {trade['symbol']} {trade['side']} {trade['amount']} @ {trade['price']}"
                if row < height - 2:
                    self.stdscr.addstr(row, 4, trade_str, color)
                    row += 1
        else:
            if row < height - 2:
                self.stdscr.addstr(row, 4, "  暂无成交", curses.color_pair(3))
                row += 1
                
        # 底部帮助栏
        if height > 2:
            help_text = "按 'q' 退出 | 按 'r' 刷新"
            self.stdscr.addstr(height-2, 0, "=" * width, curses.color_pair(5))
            self.stdscr.addstr(height-1, (width - len(help_text)) // 2, help_text, curses.color_pair(4))
            
    def _refresh_data(self):
        """刷新数据"""
        # 这里可以添加数据刷新逻辑
        pass

def main():
    """TUI主函数"""
    try:
        curses.wrapper(TradingTUI)
        print("TUI监控已退出")
    except KeyboardInterrupt:
        print("\nTUI监控已停止")
    except Exception as e:
        print(f"TUI错误: {e}")

if __name__ == "__main__":
    # 测试TUI
    print("启动TUI监控面板...")
    print("注意: 需要终端支持curses")
    main()