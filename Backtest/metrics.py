"""
回测绩效指标计算模块

目标：
- 根据 Portfolio.history 计算收益、最大回撤、夏普比率等
"""

from __future__ import annotations
from typing import List, Dict, Any
import math


def compute_returns(equity: List[float]) -> List[float]:
    r: List[float] = []
    for i in range(1, len(equity)):
        prev = equity[i - 1]
        cur = equity[i]
        r.append(cur / prev - 1.0 if prev else 0.0)
    return r


def max_drawdown(equity: List[float]) -> float:
    peak = -float("inf")
    mdd = 0.0
    for v in equity:
        peak = max(peak, v)
        if peak > 0:
            mdd = min(mdd, v / peak - 1.0)
    return abs(mdd)


def sharpe_ratio(returns: List[float], periods_per_year: int = 365) -> float:
    if len(returns) < 2:
        return 0.0
    mean = sum(returns) / len(returns)
    var = sum((x - mean) ** 2 for x in returns) / (len(returns) - 1)
    std = math.sqrt(var)
    return (mean / std) * math.sqrt(periods_per_year) if std > 0 else 0.0


def summarize_performance(history: List[Dict[str, Any]]) -> Dict[str, Any]:
    eq = [float(h["equity"]) for h in history] if history else []
    if not eq:
        return {"initial_equity": 0.0, "final_equity": 0.0, "total_return": 0.0, "max_drawdown": 0.0, "sharpe": 0.0}

    rets = compute_returns(eq)
    return {
        "initial_equity": eq[0],
        "final_equity": eq[-1],
        "total_return": eq[-1] / eq[0] - 1.0 if eq[0] else 0.0,
        "max_drawdown": max_drawdown(eq),
        "sharpe": sharpe_ratio(rets),
    }



