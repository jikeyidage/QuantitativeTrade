"""
监控和可视化系统
为实盘交易提供实时监控、日志记录和可视化功能
"""

import time
import json
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
import threading
from collections import deque
import os

# ================== 日志配置 ==================
class TradingLogger:
    """交易日志记录器"""
    
    def __init__(self, log_dir: str = "logs"):
        self.log_dir = log_dir
        os.makedirs(log_dir, exist_ok=True)
        
        # 配置日志
        self.logger = logging.getLogger("trading")
        self.logger.setLevel(logging.INFO)
        
        # 文件处理器
        log_file = os.path.join(log_dir, f"trading_{datetime.now().strftime('%Y%m%d')}.log")
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.INFO)
        
        # 控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        
        # 格式化
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
        
        # 交易记录文件
        self.trades_file = os.path.join(log_dir, f"trades_{datetime.now().strftime('%Y%m%d')}.json")
        self.orders_file = os.path.join(log_dir, f"orders_{datetime.now().strftime('%Y%m%d')}.json")
        
        # 内存缓存
        self.recent_trades = deque(maxlen=100)
        self.recent_orders = deque(maxlen=100)
        self.recent_signals = deque(maxlen=50)
        
    def log_signal(self, exchange: str, symbol: str, action: str, amount: float, price: Optional[float] = None):
        """记录策略信号"""
        signal_data = {
            "timestamp": datetime.now().isoformat(),
            "exchange": exchange,
            "symbol": symbol,
            "action": action,
            "amount": amount,
            "price": price,
            "type": "signal"
        }
        self.recent_signals.append(signal_data)
        self.logger.info(f"[SIGNAL] {exchange} {symbol} {action} {amount} @ {price}")
        
    def log_order(self, exchange: str, symbol: str, order_id: str, side: str, 
                  amount: float, price: float, status: str, message: str = ""):
        """记录订单"""
        order_data = {
            "timestamp": datetime.now().isoformat(),
            "exchange": exchange,
            "symbol": symbol,
            "order_id": order_id,
            "side": side,
            "amount": amount,
            "price": price,
            "status": status,
            "message": message,
            "type": "order"
        }
        self.recent_orders.append(order_data)
        
        # 保存到文件
        try:
            with open(self.orders_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(order_data) + '\n')
        except Exception as e:
            self.logger.error(f"保存订单记录失败: {e}")
            
        self.logger.info(f"[ORDER] {exchange} {symbol} {side} {amount} @ {price} - {status} {message}")
        
    def log_trade(self, exchange: str, symbol: str, trade_id: str, side: str,
                  amount: float, price: float, fee: float = 0.0):
        """记录成交"""
        trade_data = {
            "timestamp": datetime.now().isoformat(),
            "exchange": exchange,
            "symbol": symbol,
            "trade_id": trade_id,
            "side": side,
            "amount": amount,
            "price": price,
            "fee": fee,
            "type": "trade"
        }
        self.recent_trades.append(trade_data)
        
        # 保存到文件
        try:
            with open(self.trades_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(trade_data) + '\n')
        except Exception as e:
            self.logger.error(f"保存成交记录失败: {e}")
            
        self.logger.info(f"[TRADE] {exchange} {symbol} {side} {amount} @ {price} (fee: {fee})")
        
    def log_error(self, exchange: str, symbol: str, error_type: str, error_msg: str, details: Dict = None):
        """记录错误"""
        error_data = {
            "timestamp": datetime.now().isoformat(),
            "exchange": exchange,
            "symbol": symbol,
            "error_type": error_type,
            "error_msg": error_msg,
            "details": details or {},
            "type": "error"
        }
        self.logger.error(f"[ERROR] {exchange} {symbol} - {error_type}: {error_msg}")
        if details:
            self.logger.error(f"Details: {details}")
            
    def log_market_data(self, exchange: str, symbol: str, bid: float, ask: float, spread: float):
        """记录市场数据"""
        self.logger.debug(f"[MARKET] {exchange} {symbol} Bid: {bid:.2f} Ask: {ask:.2f} Spread: {spread:.4f}")
        
    def get_status_summary(self) -> Dict:
        """获取状态摘要"""
        return {
            "timestamp": datetime.now().isoformat(),
            "signals_count": len(self.recent_signals),
            "orders_count": len(self.recent_orders),
            "trades_count": len(self.recent_trades),
            "recent_signals": list(self.recent_signals)[-5:],
            "recent_orders": list(self.recent_orders)[-5:],
            "recent_trades": list(self.recent_trades)[-5:],
        }

# ================== 监控面板 ==================
class TradingMonitor:
    """交易监控面板"""
    
    def __init__(self, logger: TradingLogger):
        self.logger = logger
        self.running = False
        self.monitor_thread = None
        
        # 监控数据
        self.account_balances = {}
        self.positions = {}
        self.pnl_history = deque(maxlen=100)
        self.market_prices = {}
        
    def start(self):
        """启动监控"""
        self.running = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        self.logger.logger.info("监控系统已启动")
        
    def stop(self):
        """停止监控"""
        self.running = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        self.logger.logger.info("监控系统已停止")
        
    def _monitor_loop(self):
        """监控循环"""
        while self.running:
            try:
                self._update_monitor_data()
                self._display_status()
                time.sleep(5)  # 每5秒更新一次
            except Exception as e:
                self.logger.logger.error(f"监控循环错误: {e}")
                time.sleep(10)
                
    def _update_monitor_data(self):
        """更新监控数据"""
        # 这里可以添加获取账户余额、持仓、PnL的逻辑
        # 暂时使用模拟数据
        pass
        
    def _display_status(self):
        """显示状态"""
        status = self.logger.get_status_summary()
        
        # 简单的终端显示
        print("\n" + "="*60)
        print(f"交易监控面板 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("="*60)
        
        print(f"\n📊 统计信息:")
        print(f"  信号数量: {status['signals_count']}")
        print(f"  订单数量: {status['orders_count']}")
        print(f"  成交数量: {status['trades_count']}")
        
        if status['recent_signals']:
            print(f"\n📈 最近信号:")
            for sig in status['recent_signals']:
                print(f"  {sig['exchange']} {sig['symbol']} {sig['action']} {sig['amount']} @ {sig['price']}")
                
        if status['recent_orders']:
            print(f"\n📋 最近订单:")
            for order in status['recent_orders']:
                print(f"  {order['exchange']} {order['symbol']} {order['side']} {order['amount']} @ {order['price']} - {order['status']}")
                
        print("\n" + "="*60)

# ================== HTTP监控服务器 ==================
class HTTPMonitor:
    """HTTP监控服务器（可选）"""
    
    def __init__(self, logger: TradingLogger, port: int = 8080):
        self.logger = logger
        self.port = port
        self.server = None
        
    def start(self):
        """启动HTTP服务器"""
        try:
            from http.server import HTTPServer, BaseHTTPRequestHandler
            import json
            
            class MonitorHandler(BaseHTTPRequestHandler):
                def do_GET(self):
                    if self.path == '/status':
                        status = self.server.logger.get_status_summary()
                        self.send_response(200)
                        self.send_header('Content-Type', 'application/json')
                        self.end_headers()
                        self.wfile.write(json.dumps(status, indent=2).encode('utf-8'))
                    else:
                        self.send_response(404)
                        self.end_headers()
                        
                def log_message(self, format, *args):
                    # 禁用默认日志
                    pass
                    
            server_address = ('', self.port)
            self.server = HTTPServer(server_address, MonitorHandler)
            self.server.logger = self.logger
            
            # 启动服务器线程
            import threading
            server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
            server_thread.start()
            
            self.logger.logger.info(f"HTTP监控服务器已启动，访问 http://localhost:{self.port}/status")
            
        except ImportError:
            self.logger.logger.warning("未安装http.server，HTTP监控服务器不可用")
        except Exception as e:
            self.logger.logger.error(f"启动HTTP监控服务器失败: {e}")

# ================== 主监控类 ==================
class TradingMonitoringSystem:
    """交易监控系统主类"""
    
    def __init__(self, enable_http: bool = False, http_port: int = 8080):
        self.logger = TradingLogger()
        self.monitor = TradingMonitor(self.logger)
        self.http_monitor = None
        
        if enable_http:
            self.http_monitor = HTTPMonitor(self.logger, http_port)
            
    def start(self):
        """启动所有监控组件"""
        self.monitor.start()
        if self.http_monitor:
            self.http_monitor.start()
            
    def stop(self):
        """停止所有监控组件"""
        self.monitor.stop()
        
    def get_logger(self) -> TradingLogger:
        """获取日志记录器"""
        return self.logger

# 全局监控实例
monitoring_system = TradingMonitoringSystem(enable_http=True)
logger = monitoring_system.get_logger()

if __name__ == "__main__":
    # 测试监控系统
    monitoring_system.start()
    
    # 模拟一些数据
    logger.log_signal("binance", "BTCUSDT", "buy", 0.001, 50000.0)
    logger.log_order("binance", "BTCUSDT", "12345", "buy", 0.001, 50000.0, "filled", "成功")
    logger.log_trade("binance", "BTCUSDT", "67890", "buy", 0.001, 50000.0, 0.5)
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        monitoring_system.stop()
        print("\n监控系统已停止")