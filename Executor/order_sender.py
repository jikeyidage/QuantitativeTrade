"""
挂单执行器
负责发送订单的功能

回测和实盘模式使用指南：
1. 回测模式下，先调用 `set_mock_exchange(mock_exchange_instance)` 设置 MockExchange 实例。
   这样所有的下单请求都会通过 MockExchange 处理，模拟真实交易所的行为。
2. 实盘模式下，不调用 `set_mock_exchange`，则所有的下单请求会直接发送到对应的真实交易所。
eg:
    # 回测模式
    mock_exchange = MockExchange()
    set_mock_exchange(mock_exchange)
    place_order("binance", "BTCUSDT", "buy", "limit", 0.01, price=30000)
    clear_mock_exchange()  # 切换回实盘模式
    place_order("binance", "BTCUSDT", "buy", "limit", 0.01, price=30000)
"""
import time
from typing import Dict, Optional
from Executor.exchanges.okx import place_limit_order as okx_place_limit_order, place_market_order as okx_place_market_order
from Executor.exchanges.binance import place_limit_order as binance_place_limit_order, place_market_order as binance_place_market_order
from Executor.exchanges.gate import place_limit_order as gate_place_limit_order, place_market_order as gate_place_market_order
# from Executor.exchanges.dYdX import place_limit_order as dYdX_place_limit_order, place_market_order as dYdX_place_market_order
# from Executor.exchanges.hyperliquid import place_limit_order as hyperliquid_place_limit_order, place_market_order as hyperliquid_place_market_order
# from Executor.exchanges.serum import place_limit_order as serum_place_limit_order, place_market_order as serum_place_market_order
from Backtest.mock_exchange import MockExchange

def adapt_order_params(
    exchange_name: str,
    symbol: str,
    side: str,
    order_type: str,
    amount: float,
    price: Optional[float],
) -> Dict:
    """
    将标准化订单参数，转换为各交易所适用的参数
    返回 dict，直接用于调用交易所下单函数
    """

    exchange_name = exchange_name.lower()
    side = side.lower()

    if exchange_name == "binance":
        return {
            "symbol": symbol.replace("-", "").upper(),   # BTC-USDT -> BTCUSDT
            "side": side.upper(),                        # buy -> BUY
            "order_type": order_type,
            "amount": float(amount),
            "price": float(price) if price is not None else None,
        }

    elif exchange_name == "okx":
        return {
            "symbol": f"{symbol}-SWAP",                    # BTC-USDT
            "side": side,                                # buy / sell
            "order_type": order_type,
            "amount": float(amount),
            "price": float(price) if price is not None else None,
        }

    elif exchange_name == "gate":
        return {
            "symbol": symbol.replace("-", "_").upper(),  # BTC-USDT -> BTC_USDT
            "side": side,                                # buy / sell
            "order_type": order_type,
            "amount": float(amount),
            "price": float(price) if price is not None else None,
        }

    else:
        raise ValueError(f"不支持的交易所: {exchange_name}")

_mock_exchange: Optional[MockExchange] = None

def set_mock_exchange(mock: MockExchange) -> None:
    global _mock_exchange
    _mock_exchange = mock

def clear_mock_exchange() -> None:
    global _mock_exchange
    _mock_exchange = None

# 交易所下单函数映射
PLACE_LIMIT_ORDER_FUNCS = {
    "okx": okx_place_limit_order,
    "binance": binance_place_limit_order,
    "gate": gate_place_limit_order,
    # "dYdX": dYdX_place_limit_order,
    # "hyperliquid": hyperliquid_place_limit_order,
    # "serum": serum_place_limit_order,
}

PLACE_MARKET_ORDER_FUNCS = {
    "okx": okx_place_market_order,
    "binance": binance_place_market_order,
    "gate": gate_place_market_order,
    # "dYdX": dYdX_place_market_order,
    # "hyperliquid": hyperliquid_place_market_order,
    # "serum": serum_place_market_order,
}


def place_order(
    exchange_name: str,
    symbol: str,
    side: str,           # "buy" 或 "sell"
    order_type: str,     # "limit", "market", "stop", "take_profit"
    amount: float,       # 数量
    price: Optional[float] = None, # 价格（限价单必需）
    stop_price: Optional[float] = None  # 止损/止盈价格
) -> Dict:
    """
    发送订单
    
    参数:
        exchange_name: 交易所名称
        symbol: 交易对
        side: 方向 ("buy" 或 "sell")
        order_type: 订单类型 ("limit", "market", "stop", "take_profit")
        amount: 数量
        price: 价格（限价单必需）
        stop_price: 止损/止盈价格（止损/止盈单必需）
    
    返回:
        {
            "success": bool,
            "order_id": str,      # 订单ID（成功时）
            "symbol": str,
            "side": str,
            "amount": float,
            "price": float,
            "message": str        # 错误信息（如果失败）
        }
    """
    # 回测模式：优先使用 MockExchange
    if _mock_exchange is not None:
        if order_type == "limit":
            if price is None:
                return {
                    "success": False,
                    "order_id": None,
                    "symbol": symbol,
                    "side": side,
                    "amount": float(amount),
                    "price": None,
                    "message": "限价单必须指定价格",
                }
            return _mock_exchange.place_limit_order(symbol, side, float(amount), float(price))

        if order_type == "market":
            return _mock_exchange.place_market_order(symbol, side, float(amount))

        return {
            "success": False,
            "order_id": None,
            "symbol": symbol,
            "side": side,
            "amount": float(amount),
            "price": float(price) if price is not None else None,
            "message": f"MockExchange 暂不支持订单类型: {order_type}",
        }

        # ===== 实盘模式 =====

    # 实盘模式：
    try:
        adapted = adapt_order_params(
            exchange_name=exchange_name,
            symbol=symbol,
            side=side,
            order_type=order_type,
            amount=amount,
            price=price,
        )
    except Exception as e:
        return {
            "success": False,
            "order_id": None,
            "symbol": symbol,
            "side": side,
            "amount": float(amount),
            "price": price,
            "message": f"参数适配失败: {str(e)}",
        }

    if order_type == "limit":
        if price is None:
            return {
                "success": False,
                "order_id": None,
                "symbol": symbol,
                "side": side,
                "amount": float(amount),
                "price": None,
                "message": "限价单必须指定价格",
            }

        place_func = PLACE_LIMIT_ORDER_FUNCS.get(exchange_name)
        if place_func is None:
            return {
                "success": False,
                "order_id": None,
                "symbol": symbol,
                "side": side,
                "amount": float(amount),
                "price": price,
                "message": f"不支持的交易所: {exchange_name}",
            }

        try:
            return place_func(
                adapted["symbol"],
                adapted["side"],
                adapted["amount"],
                adapted["price"],
            )
        except Exception as e:
            return {
                "success": False,
                "order_id": None,
                "symbol": adapted["symbol"],
                "side": adapted["side"],
                "amount": adapted["amount"],
                "price": adapted["price"],
                "message": f"下单异常: {str(e)}",
            }

    if order_type == "market":
        place_func = PLACE_MARKET_ORDER_FUNCS.get(exchange_name)
        if place_func is None:
            return {
                "success": False,
                "order_id": None,
                "symbol": symbol,
                "side": side,
                "amount": float(amount),
                "price": None,
                "message": f"不支持的交易所: {exchange_name}",
            }

        try:
            return place_func(
                adapted["symbol"],
                adapted["side"],
                adapted["amount"],
            )
        except Exception as e:
            return {
                "success": False,
                "order_id": None,
                "symbol": adapted["symbol"],
                "side": adapted["side"],
                "amount": adapted["amount"],
                "price": None,
                "message": f"下单异常: {str(e)}",
            }

if __name__ == "__main__":
    # ===== 确保是实盘模式 =====
    clear_mock_exchange()

    exchange = "okx"
    symbol = "BTC-USDT"

    # ===============================
    # 1️⃣ 测试限价买单
    # ===============================
    print("=" * 60)
    print("【TEST 1】OKX 限价买单 BTC-USDT")
    print("=" * 60)

    limit_price = 40000      # ⚠️ 改成明显偏离市价的价格
    amount = 0.01

    limit_result = place_order(
        exchange_name=exchange,
        symbol=symbol,
        side="buy",
        order_type="limit",
        amount=amount,
        price=limit_price,
    )

    print("限价单返回结果：")
    print(limit_result)

    if not limit_result["success"]:
        print("❌ 限价单失败，终止测试")
        

    # 给交易所一点时间处理
    time.sleep(2)

    # ===============================
    # 2️⃣ 测试市价卖单
    # ===============================
    print("\n" + "=" * 60)
    print("【TEST 2】OKX 市价卖单 BTC-USDT")
    print("=" * 60)

    market_result = place_order(
        exchange_name=exchange,
        symbol=symbol,
        side="sell",
        order_type="market",
        amount=amount,
    )

    print("市价单返回结果：")
    print(market_result)

    if market_result["success"]:
        print("✅ 市价单测试成功")
    else:
        print("❌ 市价单测试失败")
