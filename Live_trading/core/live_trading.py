# live_trading.py（放在项目根目录）
import time
from Executor.executor import Executor
from Strategy.arbitrage import FatFingerArbitrage
from Data_collector.exchanges.binance_orderbook import orderbook as binance_ob
from Data_collector.exchanges.gate_orderbook import orderbook as gate_ob
from Data_collector.exchanges.okx_orderbook import orderbook as okx_ob
from Executor.exchanges.gate import set_leverage as gate_set_leverage
from Executor.exchanges.okx import set_leverage as okx_set_leverage
from Executor.exchanges.binance import set_leverage as binance_set_leverage

SYMBOL = "BTC-USDT"          # 你对外统一用这个
EXEC_SYMBOLS = {
    "binance": "BTCUSDT",
    "gate": "BTC_USDT",
    "okx": "BTC-USDT-SWAP",  # 按你真实适配器里要求来
}
POLL_INTERVAL = 1.0          # 秒，实盘频率自己权衡

# 杠杆配置：根据你的风险偏好调整
LEVERAGE_CONFIG = {
    "binance": 5,   # Binance 合约账户 (USDT Perp)
    "gate": 10,     # Gate USDT 永续
    "okx": 10,      # OKX USDT-SWAP
}

def fetch_market_data(symbol: str) -> dict:
    """拉三家交易所的当前行情，做成 {exchange: data} 给策略用。"""
    data = {}
    # 这里用 orderbook，你也可以改成最新成交价 / ticker / K 线
    try:
        data["binance"] = binance_ob(symbol)    # 返回 bids/asks
        data["gate"] = gate_ob(symbol.replace("-", "_"))
        data["okx"] = okx_ob(symbol)            # 看你 okx_orderbook 里要求的格式
    except Exception as e:
        print(f"获取行情失败: {e}")
    return data


def setup_leverage() -> None:
    """在实盘启动前，为各交易所设置合适的杠杆。"""
    # Binance: 仅对合约账户生效，当前下单走现货接口，仅作为预备配置
    try:
        lev = LEVERAGE_CONFIG.get("binance")
        if lev:
            res = binance_set_leverage("BTCUSDT", lev)
            print(f"[LEVERAGE][binance] {res}")
    except Exception as e:
        print(f"[LEVERAGE][binance] 设置失败: {e}")

    # Gate: USDT 永续，使用 cross 模式
    try:
        lev = LEVERAGE_CONFIG.get("gate")
        if lev:
            res = gate_set_leverage("BTC_USDT", lev, margin_mode="cross")
            print(f"[LEVERAGE][gate] {res}")
    except Exception as e:
        print(f"[LEVERAGE][gate] 设置失败: {e}")

    # OKX: USDT-SWAP，使用 cross 模式
    try:
        lev = LEVERAGE_CONFIG.get("okx")
        if lev:
            res = okx_set_leverage("BTC-USDT-SWAP", lev, margin_mode="cross")
            print(f"[LEVERAGE][okx] {res}")
    except Exception as e:
        print(f"[LEVERAGE][okx] 设置失败: {e}")

def main():
    # 1) 启动前先设置各交易所杠杆
    setup_leverage()

    executor = Executor()
    strategy = FatFingerArbitrage(
        exchanges=["binance", "gate", "okx"],
        # 这些参数先用回测里验证过的值
        threshold_percent=0.05,
        revert_threshold_percent=0.005,
        trade_amount=0.001,
        update_interval_seconds=60,
    )

    print("=== Live Trading Started ===")
    while True:
        # 1) 拉行情
        market_data = fetch_market_data(SYMBOL)
        if not market_data:
            time.sleep(POLL_INTERVAL)
            continue

        # 2) 生成策略信号（可能是多个）
        signals = strategy.run(market_data)
        if not signals:
            time.sleep(POLL_INTERVAL)
            continue

        # 3) 执行信号
        for sig in signals:
            ex = str(sig.get("exchange", "")).lower()
            action = sig.get("action")
            amount = sig.get("amount", 0.0)
            price = sig.get("price")         # 市价单可以 None
            order_type = sig.get("order_type", "market")

            # 映射到对应交易所的 symbol
            symbol_exec = EXEC_SYMBOLS.get(ex)
            if not symbol_exec:
                print(f"未知交易所或未配置 symbol: {ex}")
                continue

            signal_for_executor = {
                "action": action,
                "amount": amount,
                "price": price,
                "order_type": order_type,
            }
            print(f"[SIGNAL] {ex} {symbol_exec} {action} {amount} @ {price}")
            res = executor.execute_signal(ex, symbol_exec, signal_for_executor)
            print(f"[EXEC] {res}")

        time.sleep(POLL_INTERVAL)

if __name__ == "__main__":
    main()