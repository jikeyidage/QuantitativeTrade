"""
增强版实盘交易系统
集成监控、日志记录和可视化功能
"""

import time
import sys
import traceback
from datetime import datetime
from typing import Dict, List, Optional

# 导入原有模块
from Executor.executor import Executor
from Strategy.arbitrage import FatFingerArbitrage
from Data_collector.exchanges.binance_orderbook import orderbook as binance_ob
from Data_collector.exchanges.gate_orderbook import orderbook as gate_ob
from Data_collector.exchanges.okx_orderbook import orderbook as okx_ob
from Executor.exchanges.gate import set_leverage as gate_set_leverage
from Executor.exchanges.okx import set_leverage as okx_set_leverage
from Executor.exchanges.binance import set_leverage as binance_set_leverage

# 导入监控系统
from monitoring import monitoring_system, logger

# ================== 配置 ==================
SYMBOL = "BTC-USDT"          # 对外统一符号
EXEC_SYMBOLS = {
    "binance": "BTCUSDT",
    "gate": "BTC_USDT",
    "okx": "BTC-USDT-SWAP",
}
POLL_INTERVAL = 1.0          # 秒，实盘频率

# 杠杆配置
LEVERAGE_CONFIG = {
    "binance": 5,   # Binance 合约账户 (USDT Perp)
    "gate": 10,     # Gate USDT 永续
    "okx": 10,      # OKX USDT-SWAP
}

# ================== 市场数据获取 ==================
def fetch_market_data(symbol: str) -> Dict:
    """获取三家交易所的当前行情"""
    data = {}
    
    try:
        # Binance
        binance_data = binance_ob(symbol)
        if binance_data and 'bids' in binance_data and 'asks' in binance_data:
            data["binance"] = binance_data
            # 记录市场数据
            if binance_data['bids'] and binance_data['asks']:
                bid = float(binance_data['bids'][0][0])
                ask = float(binance_data['asks'][0][0])
                spread = (ask - bid) / bid * 100
                logger.log_market_data("binance", symbol, bid, ask, spread)
    except Exception as e:
        logger.log_error("binance", symbol, "market_data_fetch", str(e))
        
    try:
        # Gate
        gate_symbol = symbol.replace("-", "_")
        gate_data = gate_ob(gate_symbol)
        if gate_data and 'bids' in gate_data and 'asks' in gate_data:
            data["gate"] = gate_data
            # 记录市场数据
            if gate_data['bids'] and gate_data['asks']:
                bid = float(gate_data['bids'][0][0])
                ask = float(gate_data['asks'][0][0])
                spread = (ask - bid) / bid * 100
                logger.log_market_data("gate", gate_symbol, bid, ask, spread)
    except Exception as e:
        logger.log_error("gate", symbol, "market_data_fetch", str(e))
        
    try:
        # OKX
        okx_data = okx_ob(symbol)
        if okx_data and 'bids' in okx_data and 'asks' in okx_data:
            data["okx"] = okx_data
            # 记录市场数据
            if okx_data['bids'] and okx_data['asks']:
                bid = float(okx_data['bids'][0][0])
                ask = float(okx_data['asks'][0][0])
                spread = (ask - bid) / bid * 100
                logger.log_market_data("okx", symbol, bid, ask, spread)
    except Exception as e:
        logger.log_error("okx", symbol, "market_data_fetch", str(e))
        
    return data

# ================== 杠杆设置 ==================
def setup_leverage() -> None:
    """在实盘启动前，为各交易所设置合适的杠杆"""
    
    # Binance
    try:
        lev = LEVERAGE_CONFIG.get("binance")
        if lev:
            res = binance_set_leverage("BTCUSDT", lev)
            logger.logger.info(f"[LEVERAGE][binance] {res}")
    except Exception as e:
        logger.log_error("binance", "BTCUSDT", "leverage_setup", str(e))
        logger.logger.error(f"[LEVERAGE][binance] 设置失败: {e}")

    # Gate
    try:
        lev = LEVERAGE_CONFIG.get("gate")
        if lev:
            res = gate_set_leverage("BTC_USDT", lev, margin_mode="cross")
            logger.logger.info(f"[LEVERAGE][gate] {res}")
    except Exception as e:
        logger.log_error("gate", "BTC_USDT", "leverage_setup", str(e))
        logger.logger.error(f"[LEVERAGE][gate] 设置失败: {e}")

    # OKX
    try:
        lev = LEVERAGE_CONFIG.get("okx")
        if lev:
            res = okx_set_leverage("BTC-USDT-SWAP", lev, margin_mode="cross")
            logger.logger.info(f"[LEVERAGE][okx] {res}")
    except Exception as e:
        logger.log_error("okx", "BTC-USDT-SWAP", "leverage_setup", str(e))
        logger.logger.error(f"[LEVERAGE][okx] 设置失败: {e}")

# ================== 执行器包装器 ==================
class EnhancedExecutor:
    """增强版执行器，集成监控和错误处理"""
    
    def __init__(self):
        self.executor = Executor()
        self.error_count = 0
        self.max_errors = 10
        
    def execute_signal(self, exchange: str, symbol: str, signal: Dict) -> Dict:
        """执行信号，包含完整的监控和错误处理"""
        
        action = signal.get("action")
        amount = signal.get("amount", 0.0)
        price = signal.get("price")
        order_type = signal.get("order_type", "market")
        
        # 记录信号
        logger.log_signal(exchange, symbol, action, amount, price)
        
        try:
            # 调用原始执行器
            result = self.executor.execute_signal(exchange, symbol, signal)
            
            # 处理结果
            if result.get("success"):
                order_id = result.get("order_id", "")
                logger.log_order(
                    exchange, symbol, order_id, action, 
                    amount, price, "submitted", "订单已提交"
                )
                
                # 如果是限价单，可以在这里添加订单状态检查
                if order_type == "limit" and order_id:
                    self._check_order_status(exchange, symbol, order_id)
                    
            else:
                error_msg = result.get("message", "未知错误")
                logger.log_error(
                    exchange, symbol, "order_failed", 
                    f"订单失败: {error_msg}", result
                )
                logger.log_order(
                    exchange, symbol, "", action, 
                    amount, price, "failed", error_msg
                )
                
            return result
            
        except Exception as e:
            # 错误处理
            self.error_count += 1
            error_details = {
                "exchange": exchange,
                "symbol": symbol,
                "signal": signal,
                "traceback": traceback.format_exc()
            }
            
            logger.log_error(
                exchange, symbol, "execution_error", 
                f"执行异常: {str(e)}", error_details
            )
            
            # 如果错误过多，考虑暂停或报警
            if self.error_count >= self.max_errors:
                logger.logger.critical(f"错误次数过多 ({self.error_count})，考虑停止交易")
                
            return {
                "success": False,
                "message": f"执行异常: {str(e)}",
                "error_count": self.error_count
            }
            
    def _check_order_status(self, exchange: str, symbol: str, order_id: str):
        """检查订单状态（简化版）"""
        # 这里可以添加实际的订单状态查询逻辑
        # 暂时只记录日志
        logger.logger.debug(f"检查订单状态: {exchange} {symbol} {order_id}")

# ================== 主函数 ==================
def main():
    """主交易循环"""
    
    # 启动监控系统
    monitoring_system.start()
    logger.logger.info("="*60)
    logger.logger.info("增强版实盘交易系统启动")
    logger.logger.info(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.logger.info(f"交易对: {SYMBOL}")
    logger.logger.info(f"交易所: {list(EXEC_SYMBOLS.keys())}")
    logger.logger.info("="*60)
    
    try:
        # 1) 设置杠杆
        logger.logger.info("设置杠杆...")
        setup_leverage()
        
        # 2) 初始化执行器和策略
        executor = EnhancedExecutor()
        strategy = FatFingerArbitrage(
            exchanges=["binance", "gate", "okx"],
            threshold_percent=0.05,
            revert_threshold_percent=0.005,
            trade_amount=0.001,
            update_interval_seconds=60,
        )
        
        logger.logger.info("交易系统初始化完成，开始主循环...")
        
        # 3) 主交易循环
        cycle_count = 0
        while True:
            cycle_count += 1
            cycle_start = time.time()
            
            try:
                # 获取市场数据
                market_data = fetch_market_data(SYMBOL)
                if not market_data:
                    logger.logger.warning("获取市场数据失败，跳过本轮")
                    time.sleep(POLL_INTERVAL)
                    continue
                    
                # 生成策略信号
                signals = strategy.run(market_data)
                
                if signals:
                    logger.logger.info(f"本轮生成 {len(signals)} 个信号")
                    
                    # 执行信号
                    for sig in signals:
                        ex = str(sig.get("exchange", "")).lower()
                        action = sig.get("action")
                        amount = sig.get("amount", 0.0)
                        price = sig.get("price")
                        order_type = sig.get("order_type", "market")
                        
                        # 映射到对应交易所的symbol
                        symbol_exec = EXEC_SYMBOLS.get(ex)
                        if not symbol_exec:
                            logger.log_error(ex, SYMBOL, "config_error", f"未知交易所或未配置symbol: {ex}")
                            continue
                            
                        signal_for_executor = {
                            "action": action,
                            "amount": amount,
                            "price": price,
                            "order_type": order_type,
                        }
                        
                        # 执行信号
                        res = executor.execute_signal(ex, symbol_exec, signal_for_executor)
                        
                else:
                    # 无信号时的日志
                    if cycle_count % 10 == 0:  # 每10轮记录一次
                        logger.logger.debug(f"第{cycle_count}轮: 无交易信号")
                        
            except Exception as e:
                logger.log_error("system", SYMBOL, "main_loop_error", f"主循环异常: {str(e)}", {
                    "cycle_count": cycle_count,
                    "traceback": traceback.format_exc()
                })
                
            # 控制循环频率
            cycle_elapsed = time.time() - cycle_start
            sleep_time = max(0, POLL_INTERVAL - cycle_elapsed)
            
            if sleep_time > 0:
                time.sleep(sleep_time)
            else:
                logger.logger.warning(f"循环超时: 耗时{cycle_elapsed:.2f}s > 间隔{POLL_INTERVAL}s")
                
            # 定期状态报告
            if cycle_count % 100 == 0:
                logger.logger.info(f"已运行 {cycle_count} 轮，错误计数: {executor.error_count}")
                
    except KeyboardInterrupt:
        logger.logger.info("收到中断信号，停止交易...")
    except Exception as e:
        logger.logger.critical(f"系统致命错误: {str(e)}")
        logger.logger.critical(traceback.format_exc())
    finally:
        # 停止监控系统
        monitoring_system.stop()
        logger.logger.info("交易系统已停止")
        
        # 生成最终报告
        status = logger.get_status_summary()
        logger.logger.info("="*60)
        logger.logger.info("最终统计报告:")
        logger.logger.info(f"总运行轮数: {cycle_count}")
        logger.logger.info(f"总信号数量: {status['signals_count']}")
        logger.logger.info(f"总订单数量: {status['orders_count']}")
        logger.logger.info(f"总成交数量: {status['trades_count']}")
        logger.logger.info(f"总错误计数: {executor.error_count if 'executor' in locals() else 'N/A'}")
        logger.logger.info("="*60)

if __name__ == "__main__":
    main()