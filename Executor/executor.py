"""
执行循环
策略发信号后执行挂单/撤单，整合所有模块的主控制器
"""
from typing import Dict
import time

from Executor.canceler import cancel_order, cancel_all_orders
from Executor.order_sender import place_order
from Executor.order_manager import OrderManager
from Executor.risk_manager import RiskManager
from Executor.position_manager import PositionManager


class Executor:
    """
    执行器
    整合所有模块，实现策略执行的主循环
    """
    
    def __init__(self):
        """初始化执行器"""
        self.order_manager = OrderManager()
        self.risk_manager = RiskManager()
        self.position_manager = PositionManager()
    
    def execute_signal(
        self,
        exchange_name: str,
        symbol: str,
        signal: Dict  # {"action": "buy/sell/close", "amount": float, "price": float, "order_type": str}
    ) -> Dict:
        """
        执行策略信号
        
        流程:
        1. 风险检查
        2. 发送订单
        3. 记录到订单管理器
        4. 返回执行结果
        
        参数:
            exchange_name: 交易所名称
            symbol: 交易对
            signal: 策略信号
                {
                    "action": str,      # "buy", "sell", "close"
                    "amount": float,    # 数量
                    "price": float,     # 价格（可选，限价单需要）
                    "order_type": str   # "limit", "market"（可选，默认"limit"）
                }
        
        返回:
            {
                "success": bool,
                "order_id": str,
                "message": str
            }
        """
        action = signal.get("action")
        amount = signal.get("amount", 0)
        price = signal.get("price")
        order_type = signal.get("order_type", "limit")
        
        if action not in ["buy", "sell", "close"]:
            return {
                "success": False,
                "order_id": None,
                "message": f"不支持的操作: {action}"
            }
        
        # 1. 风险检查（如果是下单操作）
        if action in ["buy", "sell"] and price:
            risk_check = self.risk_manager.check_order_risk(
                exchange_name, symbol, action, amount, price
            )
            if not risk_check.get("allowed"):
                return {
                    "success": False,
                    "order_id": None,
                    "message": f"风险检查未通过: {risk_check.get('reason')}"
                }
        
        # 2. 执行操作
        if action == "close":
            # 平仓操作
            result = self.position_manager.close_position(exchange_name, symbol, price)
            return {
                "success": result.get("success", False),
                "order_id": None,
                "message": result.get("message", "")
            }
        else:
            # 下单操作
            result = place_order(
                exchange_name,
                symbol,
                action,
                order_type,
                amount,
                price
            )
            
            # 3. 记录到订单管理器
            if result.get("success") and result.get("order_id"):
                order_info = {
                    "order_id": result.get("order_id"),
                    "exchange": exchange_name,
                    "symbol": symbol,
                    "side": action,
                    "type": order_type,
                    "amount": amount,
                    "price": price,
                    "status": "pending",
                    "timestamp": None
                }
                self.order_manager.add_order(order_info)
            
            return {
                "success": result.get("success", False),
                "order_id": result.get("order_id"),
                "message": result.get("message", "")
            }
    
    def handle_risk_signal(self, risk_signal: Dict) -> Dict:
        """
        处理风险信号（如清仓指令）
        
        参数:
            risk_signal: {
                "signal": "liquidate",
                "exchange": str,
                "symbol": str  # None表示清仓所有
            }
        
        返回:
            {
                "success": bool,
                "message": str
            }
        """
        if risk_signal.get("signal") != "liquidate":
            return {
                "success": False,
                "message": f"不支持的风险信号: {risk_signal.get('signal')}"
            }
        
        exchange_name = risk_signal.get("exchange")
        symbol = risk_signal.get("symbol")
        
        if symbol:
            # 清仓指定交易对
            result = self.position_manager.close_position(exchange_name, symbol)
            return {
                "success": result.get("success", False),
                "message": result.get("message", "")
            }
        else:
            # 清仓所有交易对
            cancel_result = cancel_all_orders(exchange_name)
            time.sleep(1.0) 
            
            positions = self.position_manager.get_position(exchange_name, symbol=None)
            for pos in positions:
                pos_symbol = pos.get("symbol")
                pos_size = float(pos.get("size", 0))
    
                if pos_symbol and pos_size > 0.00001: # TODO: 阈值需根据具体币种调整，有待更新，根据维护列表进行
                    try:
                        self.position_manager.close_position(exchange_name, pos_symbol)
                        # 稍微间隔一下，避免请求过于密集触发频率限制
                        time.sleep(0.1) 
                    except Exception as e:
                        print(f"清仓 {pos_symbol} 失败: {str(e)}")
            
            time.sleep(2.0)
            check_positions = self.position_manager.get_position(exchange_name, symbol=None)
            remaining_positions = [
                p for p in check_positions 
                if float(p.get("size", 0)) > 0.001 # 阈值需根据具体币种调整 TODO: 有待更新，根据维护的列表进行
            ]
            
            if remaining_positions:
                remaining_symbols = [p['symbol'] for p in remaining_positions]
                return {
                    "success": False,
                    "message": f"清仓不彻底，仍持有: {remaining_symbols} (可能是金额太小无法出售)"
                }

            return {
                "success": cancel_result.get("success", False),
                "message": f"全仓清退完成 (已处理 {len(positions)} 个标的)"
            }
    
    def run(self, interval: float = 1.0):
        """
        主循环（可选，如果需要持续运行）
        可以在这里实现持续监控策略信号、风险检查等
        
        :param interval: 循环间隔时间(秒)
        """
        print(f"Executor module started. Polling interval: {interval}s")
        
        try:
            while True:
                # 1. 检查风险 (全局风控)
                # 例如：检查账户总权益回撤是否超过阈值
                # global_risk = self.risk_manager.check_account_risk("binance")
                # if global_risk.get("should_liquidate"):
                #     print(f"触发风控清仓: {global_risk.get('reason')}")
                #     self.handle_risk_signal({"signal": "liquidate", "exchange": "binance"}) # 清空所有
                
                # 2. 接收策略信号
                # TODO: 接入实际信号源 (例如 Redis Pub/Sub, ZMQ, Database, 或直接调用 Strategy 类)
                # 示例结构: signals = [{"exchange": "binance", "symbol": "BTCUSDT", "action": "buy", "amount": 0.001, "price": 50000}]
                signals = [] 
                
                # 模拟测试信号用 (移除下方注释可测试)
                # import random
                # if random.random() > 0.99:
                #     signals.append({"exchange": "binance", "symbol": "BTCUSDT", "action": "buy", "amount": 0.0001, "price": 20000})

                if signals:
                    for signal in signals:
                        try:
                            exchange = signal.get("exchange", "binance") # 默认 binance
                            symbol = signal.get("symbol")
                            
                            if not symbol:
                                continue
                                
                            print(f"-------- 收到信号: {symbol} {signal.get('action')} --------")
                            result = self.execute_signal(exchange, symbol, signal)
                            print(f"执行结果: {result}")
                            
                        except Exception as e:
                            print(f"信号处理异常: {str(e)}")

                # 3. 更新订单状态 (维护 OrderManager 数据)
                # 建议定期轮询 'pending' 状态的订单，检查是否成交
                # self.order_manager.update_pending_orders()

                # 4. 休眠等待，防止 CPU 占用过高
                time.sleep(interval)

        except KeyboardInterrupt:
            print("\n程序已停止: 用户手动终止")
        except Exception as e:
            print(f"\n主循环发生严重错误: {e}")
            # 发生严重错误时，防止死循环刷日志，进行长休眠或退出
            time.sleep(5.0)
