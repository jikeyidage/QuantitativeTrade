"""
撮合 / 模拟交易模块

目标：
- 在回测环境中模拟交易所成交
- 接收策略 / Executor 的下单指令，基于历史价格撮合
- 生成类似 Executor 里交易所适配器的返回格式
"""
from typing import Dict, List, Optional


class ExecutionSimulator:
    """
    简单撮合引擎：
    - 维护 open_orders，可跨 bar 撮合
    - market: 按当前 bar close 成交
    - limit:
        buy: low <= price 成交
        sell: high >= price 成交
    """

    def __init__(self):
        self.orders: List[Dict] = []
        self.trades: List[Dict] = []
        self._seq = 0

    def on_bar(self, current_bar: Dict) -> List[Dict]:
        """每根K线到来时，尝试撮合所有未成交(open)的限价单。返回本bar新增成交列表。"""
        new_trades: List[Dict] = []
        for o in self.orders:
            if o["status"] != "open":
                continue

            # 只撮合限价单（市价单下单时就会立刻成交）
            if o["type"] == "limit":
                trade = self._try_fill_order(o, current_bar)
                if trade is not None:
                    new_trades.append(trade)

        return new_trades

    def place_order(
        self,
        exchange_name: str,
        symbol: str,
        side: str,        # "buy" / "sell"
        order_type: str,  # "limit" / "market"
        amount: float,
        price: Optional[float],
        current_bar: Dict,
    ) -> Dict:
        executed = False
        exec_price: Optional[float] = None

        self._seq += 1
        order_id = f"backtest_{self._seq}"

        order_info = {
            "order_id": order_id,
            "exchange": exchange_name,
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "amount": float(amount),
            "price": float(price) if price is not None else None,
            "status": "open",  # open / filled / canceled
        }
        self.orders.append(order_info)

        if order_type == "market":
            executed = True
            exec_price = float(current_bar["close"])
            self._record_fill(order_info, exec_price, current_bar)
        else:
            assert price is not None, "限价单必须提供 price"
            trade = self._try_fill_order(order_info, current_bar)
            if trade is not None:
                executed = True
                exec_price = float(trade["price"])

        return {
            "success": True,
            "order_id": order_id,
            "symbol": symbol,
            "side": side,
            "amount": float(amount),
            "price": exec_price if executed else float(price or 0.0),
            "message": "filled" if executed else "open",
        }

    def cancel_order(self, order_id: str) -> Dict:
        o = self._find_order(order_id)
        if o is None:
            return {"success": False, "order_id": order_id, "status": None, "message": "order not found"}

        if o["status"] == "open":
            o["status"] = "canceled"

        return {"success": True, "order_id": order_id, "status": o["status"]}

    def get_order_status(self, order_id: str) -> Dict:
        o = self._find_order(order_id)
        if o is None:
            return {"success": False, "order_id": order_id, "status": None, "message": "order not found"}
        return {"success": True, "order_id": order_id, "status": o["status"]}

    def get_open_orders(self, symbol: Optional[str] = None) -> List[Dict]:
        out = [o for o in self.orders if o["status"] == "open"]
        if symbol is not None:
            out = [o for o in out if o.get("symbol") == symbol]
        return out

    def _try_fill_order(self, order_info: Dict, current_bar: Dict) -> Optional[Dict]:
        side = order_info["side"]
        price = order_info["price"]
        if price is None:
            return None

        high = float(current_bar["high"])
        low = float(current_bar["low"])

        if side == "buy" and low <= float(price):
            self._record_fill(order_info, float(price), current_bar)
            return self.trades[-1]

        if side == "sell" and high >= float(price):
            self._record_fill(order_info, float(price), current_bar)
            return self.trades[-1]

        return None

    def _record_fill(self, order_info: Dict, exec_price: float, current_bar: Dict) -> None:
        order_info["status"] = "filled"
        trade = {
            "order_id": order_info["order_id"],
            "symbol": order_info["symbol"],
            "side": order_info["side"],
            "amount": float(order_info["amount"]),
            "price": float(exec_price),
            "timestamp": current_bar["timestamp"],
        }
        self.trades.append(trade)

    def _find_order(self, order_id: str) -> Optional[Dict]:
        for o in self.orders:
            if o.get("order_id") == order_id:
                return o
        return None



