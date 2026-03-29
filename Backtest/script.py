"""Backtest runnable examples.

This file replaces the old pseudo-code that called a non-existent run_backtest_multi API.

It contains:
1) Single-exchange backtest (CSV or real Kline)
2) Multi-exchange arbitrage backtest loop (aligned bars + per-exchange MockExchange routing)

Notes:
- Market orders in Executor skip RiskManager checks (RiskManager calls real exchange account APIs).
  Therefore, the examples use market orders and do NOT pass price for market.
"""

from __future__ import annotations

import os
import sys
from typing import Any, Callable, Dict, List, Optional

# Allow running as a file: `python Backtest/script.py`
# (Recommended is still: `python -m Backtest.script`)
if __package__ is None or __package__ == "":
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)

from Backtest.data_generator import (
    fetch_ohlcv_from_exchange,
    load_ohlcv_from_csv,
    multi_exchange_iterator,
)
from Backtest.metrics import summarize_performance
from Backtest.mock_exchange import MockExchange
from Backtest.runner import run_backtest
from Executor.executor import Executor
from Executor.order_sender import clear_mock_exchange, set_mock_exchange
from Strategy.arbitrage import strategy as arbitrage_strategy


Bar = Dict[str, Any]
Signal = Dict[str, Any]


def make_simple_demo_strategy() -> Callable[[Bar], Signal]:
    """A minimal single-exchange strategy (market buy then market sell)."""
    state = {"i": 0}

    def _strategy(bar: Bar) -> Signal:
        state["i"] += 1
        i = state["i"]
        if i == 2:
            return {"action": "buy", "amount": 0.001, "order_type": "market"}
        if i == 50:
            return {"action": "sell", "amount": 0.001, "order_type": "market"}
        return {}

    return _strategy


def run_single_exchange_from_csv(
    *,
    csv_path: str,
    symbol: str,
    exchange: str,
    initial_cash: float,
    strategy_func: Callable[[Bar], Signal],
) -> Dict[str, Any]:
    ohlcv = load_ohlcv_from_csv(csv_path, symbol=symbol, exchange=exchange)
    executor = Executor()
    return run_backtest(
        ohlcv=ohlcv,
        strategy_func=strategy_func,
        executor=executor,
        initial_cash=initial_cash,
        exchange_name=exchange,
    )


def run_single_exchange_from_real_kline(
    *,
    exchange: str,
    symbol: str,
    interval: str,
    limit: int,
    initial_cash: float,
    strategy_func: Callable[[Bar], Signal],
) -> Dict[str, Any]:
    ohlcv = fetch_ohlcv_from_exchange(exchange=exchange, symbol=symbol, interval=interval, limit=limit)
    if not ohlcv:
        raise RuntimeError("未获取到K线数据，请检查 exchange/symbol/interval")
    executor = Executor()
    return run_backtest(
        ohlcv=ohlcv,
        strategy_func=strategy_func,
        executor=executor,
        initial_cash=initial_cash,
        exchange_name=exchange,
    )


def run_multi_exchange_arbitrage(
    *,
    ohlcv_by_exchange: Dict[str, List[Bar]],
    initial_cash_by_exchange: Dict[str, float],
    strategy_func: Callable[[Dict[str, Bar]], List[Signal]],
    default_symbol_by_exchange: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    """A runnable multi-exchange backtest loop.

Key point: order_sender currently supports only ONE global MockExchange.
So we route by doing:
    set_mock_exchange(mocks[exchange]) before executor.execute_signal(...)

This makes the loop runnable without changing core design.
"""
    default_symbol_by_exchange = default_symbol_by_exchange or {}
    executor = Executor()

    mocks: Dict[str, MockExchange] = {}
    for ex, bars in ohlcv_by_exchange.items():
        if not bars:
            raise ValueError(f"empty OHLCV for exchange: {ex}")
        mocks[ex] = MockExchange(initial_cash=float(initial_cash_by_exchange.get(ex, 10_000.0)), exchange_name=ex)

    combined_history: List[Dict[str, Any]] = []

    try:
        for aligned in multi_exchange_iterator(ohlcv_by_exchange):
            # 1) Start each exchange bar (sets mark price and matches carry-over orders)
            for ex, bar in aligned.items():
                mocks[ex].start_bar(bar)

            # 2) Strategy produces a list of signals with explicit exchange
            signals = strategy_func(aligned) or []

            if signals:
                print(f"-------- 收到信号: {signals} --------")
                for sig in signals:
                    print(f"signal: {sig}")
                    print(f"exchange: {sig.get('exchange')}")
                    print(f"symbol: {sig.get('symbol')}")
                    print(f"action: {sig.get('action')}")
                    print(f"amount: {sig.get('amount')}")
                    print(f"price: {sig.get('price')}")
                    print(f"order_type: {sig.get('order_type')}")

            # 3) Execute signals, routing to the right mock
            for sig in signals:
                ex = sig.get("exchange")
                if not ex or ex not in mocks:
                    print(f"信号被跳过：无效的交易所 '{ex}'")
                    continue

                # Route to the correct mock exchange
                current_mock = mocks[ex]
                set_mock_exchange(current_mock)

                # Add exchange-specific context to signal
                final_signal = sig.copy()
                final_signal["symbol"] = final_signal.get("symbol") or default_symbol_by_exchange.get(ex)
                if not final_signal["symbol"]:
                    raise ValueError(f"信号缺少 'symbol' 且未找到交易所 '{ex}' 的默认符号")

                executor.execute_signal(
                    exchange_name=ex,
                    symbol=final_signal["symbol"],
                    signal=final_signal
                )

            # 4) End each exchange bar (updates history)
            for ex, mock in mocks.items():
                mock.end_bar()

    finally:
        # Combine history from all mock exchanges
        for ex, mock in mocks.items():
            # Add exchange name to each history entry for clarity
            history = mock.get_history()
            for entry in history:
                entry["exchange"] = ex
            combined_history.extend(history)
        
        # Sort combined history by timestamp
        if combined_history:
            combined_history.sort(key=lambda x: x["timestamp"])

        clear_mock_exchange()

    return combined_history


def main() -> None:
    # --- Multi-exchange arbitrage example ---
    print("\n--- Running multi-exchange arbitrage backtest ---")
    # 1. Load data for multiple exchanges
    exchanges = ["binance", "gate", "okx"]
    symbol = "BTC/USDT"
    csv_paths = {
        ex: os.path.join(repo_root, "Data", f"{ex.upper()}_{symbol.replace('/', '')}_1m.csv") for ex in exchanges
    }
    ohlcv_data = {
        ex: load_ohlcv_from_csv(path, symbol=symbol, exchange=ex) for ex, path in csv_paths.items()
    }

    # Filter out exchanges with no data
    ohlcv_data = {ex: data for ex, data in ohlcv_data.items() if data}
    if not ohlcv_data:
        raise RuntimeError("未能为任何交易所加载数据。请检查CSV文件路径。")
    print(f"已加载数据: {list(ohlcv_data.keys())}")

    # 2. Set initial cash for each exchange
    initial_cash = {ex: 10000.0 for ex in ohlcv_data}

    # 3. Run the backtest with the fat-finger arbitrage strategy
    results = run_multi_exchange_arbitrage(
        ohlcv_by_exchange=ohlcv_data,
        initial_cash_by_exchange=initial_cash,
        strategy_func=arbitrage_strategy, # 使用新的乌龙指策略
    )

    # 4. Summarize and print results
    print("\n--- Multi-exchange arbitrage backtest summary ---")
    summarize_performance(results)


if __name__ == "__main__":
    main()