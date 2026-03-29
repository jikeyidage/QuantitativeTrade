"""
回测主控制器

目标：
- 完全复用 Executor 的逻辑（RiskManager、PositionManager、OrderManager 等）
- 通过 MockExchange 替换真实交易所，实现回测
- 确保策略、风控、仓位管理等所有逻辑在回测和实盘中保持一致
"""

from __future__ import annotations
from typing import Any, Callable, Dict, List, Any as AnyType

from Backtest.mock_exchange import MockExchange
from Backtest.metrics import summarize_performance
from Executor.order_sender import set_mock_exchange, clear_mock_exchange


def run_backtest(
    ohlcv: List[Dict[str, AnyType]],
    strategy_func: Callable[[Dict[str, AnyType]], Dict[str, AnyType]],
    executor: Any,
    initial_cash: float = 10000.0,
    exchange_name: str = "backtest",
) -> Dict[str, AnyType]:
    """
    最小闭环：
    bar -> mock.start_bar -> strategy(bar)->signal -> executor.execute_signal -> 下单走order_sender->mock撮合 -> mock.end_bar
    """
    mock = MockExchange(initial_cash=initial_cash, exchange_name=exchange_name)
    set_mock_exchange(mock)

    try:
        for bar in ohlcv:
            mock.start_bar(bar)
            try:
                symbol = bar.get("symbol")
                if not symbol:
                    raise KeyError("bar 缺少 symbol 字段")

                signal = strategy_func(bar) or {}

                # 对齐你的 Executor 入口
                if signal:
                    executor.execute_signal(exchange_name=exchange_name, symbol=symbol, signal=signal)

            finally:
                # 无论本 bar 是否报错，都记录快照，便于定位问题/不中断净值序列
                mock.end_bar()

        perf = summarize_performance(mock.portfolio.history)
        return {
            "performance": perf,
            "history": mock.portfolio.history,
            "trades": mock.sim.trades,
        }
    finally:
        clear_mock_exchange()

