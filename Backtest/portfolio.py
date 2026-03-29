from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, Any, List


@dataclass
class Portfolio:
    initial_cash: float = 10000.0
    cash: float = 10000.0
    positions: Dict[str, float] = field(default_factory=dict)  # symbol -> qty
    history: List[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.cash = float(self.initial_cash)

    def on_trade(self, symbol: str, side: str, amount: float, price: float, fee: float = 0.0) -> None:
        amount = float(amount)
        price = float(price)
        fee = float(fee)

        if side == "buy":
            self.cash -= amount * price + fee
            self.positions[symbol] = self.positions.get(symbol, 0.0) + amount
        elif side == "sell":
            self.cash += amount * price - fee
            self.positions[symbol] = self.positions.get(symbol, 0.0) - amount
        else:
            raise ValueError(f"unknown side: {side}")

    def equity(self, mark_prices: Dict[str, float]) -> float:
        eq = float(self.cash)
        for sym, qty in self.positions.items():
            eq += float(qty) * float(mark_prices.get(sym, 0.0))
        return float(eq)

    def snapshot(self, ts: Any, mark_prices: Dict[str, float]) -> None:
        self.history.append(
            {
                "timestamp": ts,
                "cash": float(self.cash),
                "positions": dict(self.positions),
                "equity": self.equity(mark_prices),
            }
        )



