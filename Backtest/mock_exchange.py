from __future__ import annotations
from typing import Dict, Any, List, Optional
from Backtest.execution_simulator import ExecutionSimulator
from Backtest.portfolio import Portfolio


class MockExchange:
    """
    适配 Executor/exchanges/* 的接口，供 Executor/order_sender.py 调用。

    关键约束：
    - runner 每根K线必须先调用 start_bar(bar)，这样 place_*_order 才有 current_bar 定价/撮合
    - 跨bar成交（遗留 open limit 单）在 start_bar 里撮合并记账
    """

    def __init__(self, initial_cash: float = 10000.0, exchange_name: str = "backtest"):
        self.exchange_name = exchange_name
        self.sim = ExecutionSimulator()
        self.portfolio = Portfolio(initial_cash=initial_cash)
        self._current_bar: Optional[Dict[str, Any]] = None
        self._mark_prices: Dict[str, float] = {}

    def start_bar(self, bar: Dict[str, Any]) -> None:
        """每根K线开始：更新当前bar，并撮合历史遗留的 open orders。"""
        self._current_bar = bar

        symbol = bar["symbol"]
        self._mark_prices[symbol] = float(bar["close"])

        # 撮合跨bar未成交的限价单，并记账
        new_trades = self.sim.on_bar(bar)
        for t in new_trades:
            self.portfolio.on_trade(
                t["symbol"], t["side"], float(t["amount"]), float(t["price"]), fee=0.0
            )

    def end_bar(self) -> None:
        """每根K线结束：记录净值快照。"""
        if self._current_bar is None:
            return
        self.portfolio.snapshot(self._current_bar.get("timestamp"), self._mark_prices)

    # ===== 供 Executor/order_sender 调用的接口 =====
    def place_limit_order(self, symbol: str, side: str, amount: float, price: float) -> Dict[str, Any]:
        if self._current_bar is None:
            return {
                "success": False,
                "order_id": None,
                "symbol": symbol,
                "side": side,
                "amount": float(amount),
                "price": float(price),
                "message": "no current bar (did you call start_bar?)",
            }

        amount = float(amount)
        price = float(price)
        if side == "buy":
            need_cash = amount * price
            if self.portfolio.cash < need_cash:
                return {
                    "success": False,
                    "order_id": None,
                    "symbol": symbol,
                    "side": side,
                    "amount": amount,
                    "price": price,
                    "message": f"insufficient cash: need {need_cash}, have {self.portfolio.cash}",
                }
        elif side == "sell":
            pos_qty = float(self.portfolio.positions.get(symbol, 0.0))
            if pos_qty < amount:
                return {
                    "success": False,
                    "order_id": None,
                    "symbol": symbol,
                    "side": side,
                    "amount": amount,
                    "price": price,
                    "message": f"insufficient position: need {amount}, have {pos_qty}",
                }

        r = self.sim.place_order(
            exchange_name=self.exchange_name,
            symbol=symbol,
            side=side,
            order_type="limit",
            amount=amount,
            price=price,
            current_bar=self._current_bar,
        )

        # 如果当根bar就成交：sim 已经记录 trade，这里需要立刻记账
        if r.get("message") == "filled" and self.sim.trades:
            last_trade = self.sim.trades[-1]
            self.portfolio.on_trade(
                last_trade["symbol"],
                last_trade["side"],
                float(last_trade["amount"]),
                float(last_trade["price"]),
                fee=0.0,
            )

        return r

    def place_market_order(self, symbol: str, side: str, amount: float) -> Dict[str, Any]:
        if self._current_bar is None:
            return {
                "success": False,
                "order_id": None,
                "symbol": symbol,
                "side": side,
                "amount": float(amount),
                "price": None,
                "message": "no current bar (did you call start_bar?)",
            }

        amount = float(amount)
        market_price = float(self._current_bar["close"])
        if side == "buy":
            need_cash = amount * market_price
            if self.portfolio.cash < need_cash:
                return {
                    "success": False,
                    "order_id": None,
                    "symbol": symbol,
                    "side": side,
                    "amount": amount,
                    "price": None,
                    "message": f"insufficient cash: need {need_cash}, have {self.portfolio.cash}",
                }
        elif side == "sell":
            pos_qty = float(self.portfolio.positions.get(symbol, 0.0))
            if pos_qty < amount:
                return {
                    "success": False,
                    "order_id": None,
                    "symbol": symbol,
                    "side": side,
                    "amount": amount,
                    "price": None,
                    "message": f"insufficient position: need {amount}, have {pos_qty}",
                }

        r = self.sim.place_order(
            exchange_name=self.exchange_name,
            symbol=symbol,
            side=side,
            order_type="market",
            amount=amount,
            price=None,
            current_bar=self._current_bar,
        )

        # 市价单按设计必然当根成交：立刻记账
        if r.get("message") == "filled" and self.sim.trades:
            last_trade = self.sim.trades[-1]
            self.portfolio.on_trade(
                last_trade["symbol"],
                last_trade["side"],
                float(last_trade["amount"]),
                float(last_trade["price"]),
                fee=0.0,
            )

        return r

    def cancel_order(self, symbol: str, order_id: str) -> Dict[str, Any]:
        return self.sim.cancel_order(order_id)

    def get_order_status(self, symbol: str, order_id: str) -> Dict[str, Any]:
        return self.sim.get_order_status(order_id)

    def get_open_orders(self, symbol: str) -> List[Dict[str, Any]]:
        return self.sim.get_open_orders(symbol)

    def get_account_info(self) -> Dict[str, Any]:
        return {
            "cash": float(self.portfolio.cash),
            "equity": float(self.portfolio.equity(self._mark_prices)),
        }

    def get_mark_price(self, symbol: str) -> Optional[float]:
        return self._mark_prices.get(symbol)

    def get_history(self) -> List[Dict[str, Any]]:
        """返回投资组合的历史记录。"""
        return self.portfolio.history

    def get_positions(self, symbol: str) -> List[Dict[str, Any]]:
        return [{"symbol": symbol, "qty": float(self.portfolio.positions.get(symbol, 0.0))}]

