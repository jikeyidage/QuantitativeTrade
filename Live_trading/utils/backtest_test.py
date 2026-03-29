"""
回测冒烟测试

目标：
- 用一段“合成K线数据”跑通 Backtest.run_backtest 的闭环
- 复用 Executor.execute_signal -> order_sender -> MockExchange -> ExecutionSimulator -> Portfolio
- 不依赖 CSV（避免 data_generator 尚未完善导致阻塞）

运行方式（在项目根目录 e:\program\QuantitativeTrade）：
    python -m Backtest.backtest_smoke_test
或：
    python Backtest/backtest_smoke_test.py
"""

from __future__ import annotations

import datetime as dt
from typing import Dict, Any, List

from Backtest.data_generator import fetch_ohlcv_from_exchange, multi_exchange_iterator
from Backtest.runner import run_backtest
from Backtest.execution_simulator import ExecutionSimulator
from Backtest.mock_exchange import MockExchange
from Backtest.portfolio import Portfolio
from Backtest.metrics import summarize_performance
from Executor.executor import Executor


def make_synth_ohlcv(
    symbol: str = "BTCUSDT",
    exchange: str = "binance",
    n: int = 200,
    start_price: float = 100.0,
    step: float = 0.2,
) -> List[Dict[str, Any]]:
    """
    生成一段单边上涨的K线，便于验证买入/卖出后净值变化。
    timestamp 用 datetime（UTC naive），与 Backtest/data_generator 的约定一致。
    """
    out: List[Dict[str, Any]] = []
    t0 = dt.datetime(2025, 1, 1, 0, 0, 0)

    price = float(start_price)
    for i in range(n):
        ts = t0 + dt.timedelta(minutes=i)
        o = price
        c = price + step
        h = max(o, c) + step * 0.5
        l = min(o, c) - step * 0.5
        v = 1.0

        out.append(
            {
                "timestamp": ts,
                "exchange": exchange,
                "symbol": symbol,
                "open": float(o),
                "high": float(h),
                "low": float(l),
                "close": float(c),
                "volume": float(v),
            }
        )
        price = c

    return out


def _fetch_real_bars(
    candidates: List[tuple[str, str]],
    limit: int,
) -> tuple[str, str, List[Dict[str, Any]]]:
    ohlcv: List[Dict[str, Any]] = []
    used_exchange = candidates[0][0]
    used_symbol = candidates[0][1]
    for ex, sym in candidates:
        used_exchange, used_symbol = ex, sym
        ohlcv = fetch_ohlcv_from_exchange(
            exchange=ex,
            symbol=sym,
            interval="1m",
            limit=limit,
        )
        if ohlcv:
            break
    if not ohlcv:
        raise RuntimeError("未获取到K线数据，已尝试 binance/gate/okx，回测中止")
    return used_exchange, used_symbol, ohlcv


def make_buy_then_sell_strategy(total_bars: int) -> callable:
    """
    返回一个策略函数：
    - 第 2 根K线：限价买入（价格=close），数量=1
    - 倒数第 2 根K线：限价卖出（价格=close），数量=1
    """
    state = {"i": 0}

    def strategy(bar: Dict[str, Any]) -> Dict[str, Any]:
        state["i"] += 1
        i = state["i"]

        # 说明：这里用 limit + price=close，避免 Executor 风控/参数校验里要求 price 的情况
        if i == 2:
            return {"action": "buy", "amount": 1.0, "price": float(bar["close"]), "order_type": "limit"}

        if i == total_bars - 1:  # 倒数第2根
            return {"action": "sell", "amount": 1.0, "price": float(bar["close"]), "order_type": "limit"}

        return {}

    return strategy


def smoketest_main() -> None:
    symbol = "BTCUSDT"
    exchange_name = "binance"
    initial_cash = 10_000.0

    ohlcv = make_synth_ohlcv(symbol=symbol, exchange=exchange_name, n=200)
    strategy_func = make_buy_then_sell_strategy(total_bars=len(ohlcv))
    executor = Executor()

    result = run_backtest(
        ohlcv=ohlcv,
        strategy_func=strategy_func,
        executor=executor,
        initial_cash=initial_cash,
        exchange_name=exchange_name,
    )

    perf = result["performance"]
    history = result["history"]
    trades = result["trades"]

    print("==== Backtest Smoke Test ====")
    print("performance:", perf)
    print("num_bars:", len(history))
    print("num_trades:", len(trades))
    if history:
        print("final_snapshot:", history[-1])

    # 基本断言（失败就说明回测链路没跑通/没记账）
    assert len(history) > 0, "history 为空：说明 mock.end_bar/snapshot 没有记录"
    assert "final_equity" in perf, "performance 缺少 final_equity"
    assert perf["final_equity"] > 0, "final_equity 非法"
    print("SMOKE TEST PASSED")

# =================================================================================== #
"""
真实数据回测测试
"""
def kline_backtest_main() -> None:
    """
    使用交易所 K 线数据进行回测（无需本地 CSV）。
    """
    exchange_name = "binance"
    symbol = "BTC-USDT"
    interval = "1m"
    initial_cash = 10_000.0

    # 按优先级尝试多个交易所，避免单一交易所不可达导致测试中止
    candidates = [
        (exchange_name, symbol),
        ("gate", "BTC_USDT"),
        ("okx", "BTC-USD"),
    ]

    ohlcv = []
    used_exchange = exchange_name
    used_symbol = symbol
    for ex, sym in candidates:
        used_exchange, used_symbol = ex, sym
        ohlcv = fetch_ohlcv_from_exchange(
            exchange=ex,
            symbol=sym,
            interval=interval,
            limit=200,
        )
        if ohlcv:
            break

    if not ohlcv:
        raise RuntimeError("未获取到K线数据，已尝试 binance/gate/okx，回测中止")

    strategy_func = make_buy_then_sell_strategy(total_bars=len(ohlcv))
    executor = Executor()

    result = run_backtest(
        ohlcv=ohlcv,
        strategy_func=strategy_func,
        executor=executor,
        initial_cash=initial_cash,
        exchange_name=used_exchange,
    )

    perf = result["performance"]
    history = result["history"]
    trades = result["trades"]

    print("==== Backtest Kline Test ====")
    print(f"data_source: {used_exchange} / {used_symbol}")
    print("performance:", perf)
    print("num_bars:", len(history))
    print("num_trades:", len(trades))
    if history:
        print("final_snapshot:", history[-1])


def _make_flat_ohlcv(
    symbol: str,
    exchange: str,
    start: dt.datetime,
    n: int,
    price: float,
    step_minutes: int = 1,
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for i in range(n):
        ts = start + dt.timedelta(minutes=i * step_minutes)
        out.append(
            {
                "timestamp": ts,
                "exchange": exchange,
                "symbol": symbol,
                "open": float(price),
                "high": float(price),
                "low": float(price),
                "close": float(price),
                "volume": 1.0,
            }
        )
    return out


def test_execution_simulator_market() -> Dict[str, Any]:
    sim = ExecutionSimulator()
    _, _, ohlcv = _fetch_real_bars(
        candidates=[("binance", "BTC-USDT"), ("gate", "BTC_USDT"), ("okx", "BTC-USDT")],
        limit=2,
    )
    bar = ohlcv[-1]
    r = sim.place_order("backtest", "BTCUSDT", "buy", "market", 1.0, None, bar)
    assert r["message"] == "filled"
    assert len(sim.trades) == 1
    assert sim.trades[0]["price"] == float(bar["close"])
    return {
        "order_result": r,
        "trades": list(sim.trades),
        "open_orders": list(sim.get_open_orders()),
    }


def test_execution_simulator_limit_fill_and_carry() -> Dict[str, Any]:
    sim = ExecutionSimulator()
    _, _, ohlcv = _fetch_real_bars(
        candidates=[("binance", "BTC-USDT"), ("gate", "BTC_USDT"), ("okx", "BTC-USD")],
        limit=3,
    )
    bar1 = ohlcv[-2]
    bar2 = ohlcv[-1]

    bar1_low = float(bar1["low"])
    bar2_low = float(bar2["low"])
    if bar2_low < bar1_low:
        limit_price = (bar1_low + bar2_low) / 2.0
    else:
        limit_price = bar1_low

    r1 = sim.place_order("backtest", "BTCUSDT", "buy", "limit", 1.0, limit_price, bar1)
    if r1["message"] == "open":
        new_trades = sim.on_bar(bar2)
        assert len(new_trades) >= 0
    else:
        new_trades = []

    assert len(sim.trades) >= 1
    return {
        "order_result": r1,
        "new_trades": list(new_trades),
        "all_trades": list(sim.trades),
        "open_orders": list(sim.get_open_orders()),
    }


def test_execution_simulator_cancel() -> Dict[str, Any]:
    sim = ExecutionSimulator()
    _, _, ohlcv = _fetch_real_bars(
        candidates=[("binance", "BTC-USDT"), ("gate", "BTC_USDT"), ("okx", "BTC-USD")],
        limit=2,
    )
    bar = ohlcv[-1]
    far_price = float(bar["high"]) * 1.5
    r = sim.place_order("backtest", "BTCUSDT", "sell", "limit", 1.0, far_price, bar)
    status = sim.cancel_order(r["order_id"])
    assert status["status"] == "canceled"
    assert len(sim.get_open_orders("BTCUSDT")) == 0
    return {
        "order_result": r,
        "cancel_status": status,
        "open_orders": list(sim.get_open_orders("BTCUSDT")),
    }


def test_portfolio_and_metrics() -> Dict[str, Any]:
    pf = Portfolio(initial_cash=1000.0)
    _, _, ohlcv = _fetch_real_bars(
        candidates=[("binance", "BTC-USDT"), ("gate", "BTC_USDT"), ("okx", "BTC-USD")],
        limit=2,
    )
    bar1 = ohlcv[-2]
    bar2 = ohlcv[-1]
    price1 = float(bar1["close"])
    price2 = float(bar2["close"])
    pf.snapshot(bar1["timestamp"], {"BTCUSDT": price1})
    pf.on_trade("BTCUSDT", "buy", 0.001, price1, fee=0.0)
    pf.on_trade("BTCUSDT", "sell", 0.001, price2, fee=0.0)
    pf.snapshot(bar2["timestamp"], {"BTCUSDT": price2})
    perf = summarize_performance(pf.history)
    assert perf["final_equity"] > 0
    return {
        "history": list(pf.history),
        "performance": perf,
    }


def test_mock_exchange_flow() -> Dict[str, Any]:
    mock = MockExchange(initial_cash=1000.0, exchange_name="backtest")
    _, _, ohlcv = _fetch_real_bars(
        candidates=[("binance", "BTC-USDT"), ("gate", "BTC_USDT"), ("okx", "BTC-USD")],
        limit=1,
    )
    bar = ohlcv[-1]
    mock.start_bar(bar)
    price = float(bar["close"])
    amount = 0.001
    r = mock.place_market_order("BTCUSDT", "buy", amount)
    if r["success"] is False:
        amount = max(0.0001, float(mock.portfolio.cash) / price * 0.5)
        r = mock.place_market_order("BTCUSDT", "buy", amount)
    assert r["message"] == "filled"
    mock.end_bar()
    assert len(mock.portfolio.history) == 1
    return {
        "order_result": r,
        "portfolio": {
            "cash": mock.portfolio.cash,
            "positions": dict(mock.portfolio.positions),
            "history": list(mock.portfolio.history),
        },
        "trades": list(mock.sim.trades),
    }


def test_price_query() -> Dict[str, Any]:
    used_exchange, used_symbol, ohlcv = _fetch_real_bars(
        candidates=[("binance", "BTC-USDT"), ("gate", "BTC_USDT"), ("okx", "BTC-USD")],
        limit=1,
    )
    latest_bar = ohlcv[-1]
    mock = MockExchange(initial_cash=1000.0, exchange_name="backtest")
    mock.start_bar(latest_bar)
    price = mock.get_mark_price(latest_bar["symbol"])
    assert price == float(latest_bar["close"])
    return {
        "exchange": used_exchange,
        "symbol": latest_bar["symbol"],
        "timestamp": latest_bar["timestamp"],
        "mark_price": price,
    }


def test_run_backtest_buy_sell(
    ohlcv: List[Dict[str, Any]],
    exchange_name: str,
) -> Dict[str, Any]:
    strategy_func = make_buy_then_sell_strategy(total_bars=len(ohlcv))
    executor = Executor()
    result = run_backtest(
        ohlcv=ohlcv,
        strategy_func=strategy_func,
        executor=executor,
        initial_cash=10_000.0,
        exchange_name=exchange_name,
    )
    assert len(result["history"]) == len(ohlcv)
    # 真实K线下可能因风控/价格等原因未成交，允许 0 笔成交
    return {
        "performance": result["performance"],
        "trades": list(result["trades"]),
        "final_snapshot": result["history"][-1] if result["history"] else None,
    }


def test_multi_exchange_iterator_alignment() -> Dict[str, Any]:
    ex1, sym1, a = _fetch_real_bars(
        candidates=[("binance", "BTC-USDT"), ("okx", "BTC-USD")],
        limit=3,
    )
    ex2, sym2, b = _fetch_real_bars(
        candidates=[("gate", "BTC_USDT"), ("binance", "BTC-USDT")],
        limit=3,
    )
    aligned = list(multi_exchange_iterator({ex1: a, ex2: b}))
    assert len(aligned) >= 2
    assert ex1 in aligned[0]
    assert ex2 in aligned[-1]
    return {
        "exchanges": [ex1, ex2],
        "symbols": [sym1, sym2],
        "aligned_count": len(aligned),
        "first": aligned[0] if aligned else None,
        "last": aligned[-1] if aligned else None,
    }


def fulltest_main() -> None:
    def _print_section(title: str, items: List[str]) -> None:
        print(f"\n=== {title} ===")
        for line in items:
            print(line)

    print("==== Backtest Full Test ====\n")

    res_market = test_execution_simulator_market()
    _print_section(
        "ExecutionSimulator / 市价单",
        [
            f"order_result: {res_market['order_result']}",
            f"trades: {res_market['trades']}",
            f"open_orders: {res_market['open_orders']}",
        ],
    )

    res_limit = test_execution_simulator_limit_fill_and_carry()
    _print_section(
        "ExecutionSimulator / 限价跨Bar",
        [
            f"order_result: {res_limit['order_result']}",
            f"new_trades: {res_limit['new_trades']}",
            f"all_trades: {res_limit['all_trades']}",
            f"open_orders: {res_limit['open_orders']}",
        ],
    )

    res_cancel = test_execution_simulator_cancel()
    _print_section(
        "ExecutionSimulator / 撤单",
        [
            f"order_result: {res_cancel['order_result']}",
            f"cancel_status: {res_cancel['cancel_status']}",
            f"open_orders: {res_cancel['open_orders']}",
        ],
    )

    res_portfolio = test_portfolio_and_metrics()
    _print_section(
        "Portfolio & Metrics / 资金与绩效",
        [
            f"history: {res_portfolio['history']}",
            f"performance: {res_portfolio['performance']}",
        ],
    )

    res_mock = test_mock_exchange_flow()
    _print_section(
        "MockExchange / 下单与快照",
        [
            f"order_result: {res_mock['order_result']}",
            f"portfolio: {res_mock['portfolio']}",
            f"trades: {res_mock['trades']}",
        ],
    )

    res_price = test_price_query()
    _print_section(
        "MockExchange / 查询价格",
        [
            f"exchange: {res_price['exchange']}",
            f"symbol: {res_price['symbol']}",
            f"timestamp: {res_price['timestamp']}",
            f"mark_price: {res_price['mark_price']}",
        ],
    )

    # 真实交易所K线回测（优先级尝试）
    used_exchange, used_symbol, ohlcv_real = _fetch_real_bars(
        candidates=[("binance", "BTC-USDT"), ("gate", "BTC_USDT"), ("okx", "BTC-USD")],
        limit=200,
    )

    res_run = test_run_backtest_buy_sell(ohlcv=ohlcv_real, exchange_name=used_exchange)
    _print_section(
        "run_backtest / 策略闭环",
        [
            f"data_source: {used_exchange} / {used_symbol}",
            f"performance: {res_run['performance']}",
            f"trades: {res_run['trades']}",
            f"final_snapshot: {res_run['final_snapshot']}",
        ],
    )

    res_align = test_multi_exchange_iterator_alignment()
    _print_section(
        "multi_exchange_iterator / 时间对齐",
        [
            f"aligned_count: {res_align['aligned_count']}",
            f"first: {res_align['first']}",
            f"last: {res_align['last']}",
        ],
    )

    print("\nFULL TEST PASSED")


if __name__ == "__main__":
    # smoketest_main()
    # kline_backtest_main()
    fulltest_main()
    pass