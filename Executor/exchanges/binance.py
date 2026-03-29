"""
Binance交易所封装
实现统一的交易接口函数
所有函数返回的 `dict` 应该包含：

- `success`: bool - 操作是否成功
- `data`: dict/list - 实际数据
- `message`: str - 错误信息（失败时）
"""
from typing import Dict, List, Optional
import hashlib
import hmac
import os
import time
from urllib.parse import urlencode
import json
import requests
import importlib


# 获取当前脚本所在目录
current_dir = os.path.dirname(os.path.abspath(__file__))
config_path = os.path.join(current_dir, "config.json")

try:
    with open(config_path, "r", encoding="utf-8") as f:
        api_config = json.load(f)
except FileNotFoundError:
    print(f"严重错误: 找不到配置文件。请在 {current_dir} 下创建 config.json")
    raise

# 使用主网配置（USDT 本位永续合约）
binance_api_key = api_config["binance"]["api_key"]
binance_api_secret = api_config["binance"]["api_secret"]

# 合约 (USDT 本位永续) API 基础 URL
BASE_URL = "https://fapi.binance.com"  # /fapi/v1/...
FAPI_BASE_URL = BASE_URL

def g_signature(params: Dict[str, str]) -> str:
    """生成签名"""
    query_string = urlencode(params)
    return hmac.new(
        binance_api_secret.encode('utf-8'),
        query_string.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()


# 下单
def place_limit_order(symbol: str, side: str, amount: float, price: float) -> dict:
    """
    发送限价单 (Limit Order)
    
    :param symbol: 交易对，例如 'BTCUSDT'
    :param side: 交易方向，'BUY' 或 'SELL'
    :param amount: 下单数量 (对应文档中的 quantity)
    :param price: 下单价格 (对应文档中的 price)
    :return: 
        {
            "success": bool,
            "order_id": str,
            "symbol": str,
            "side": str,
            "amount": float,
            "price": float,
            "message": str
        }
    """
    # 合约下单接口：POST /fapi/v1/order
    endpoint = "/fapi/v1/order"
    params = {
        "symbol": symbol,
        "side": side.upper(),  # BUY/SELL
        "type": "LIMIT",
        "timeInForce": "GTC",
        "quantity": amount,
        "price": price,
        "timestamp": int(time.time() * 1000),
    }
    params["signature"] = g_signature(params)
    headers = {"X-MBX-APIKEY": binance_api_key}
    result = {
        "success": False,
        "order_id": "",
        "symbol": symbol,
        "side": side,
        "amount": amount,
        "price": price,
        "message": ""
    }
    try:
        response = requests.post(BASE_URL + endpoint, headers=headers, params=params, timeout=10)
        response.raise_for_status() 
        data = response.json()
        
        return {
            "success": True,
            "order_id": str(data.get("orderId")),
            "symbol": data.get("symbol"),
            "side": data.get("side"),
            "amount": float(data.get("origQty", 0.0)),
            "price": float(data.get("price", 0.0)),
            "message": f"Futures limit order placed: {data.get('status')}",
        }
    except requests.exceptions.HTTPError as err:
        print(f"HTTP Error: {err}")
        print(f"Response: {response.text}")
        result["message"] = f"HTTP Error: {response.text}"
        return result
    except Exception as e:
        print(f"An error occurred: {e}")
        result["message"] = str(e)
        return result
    

def place_market_order(symbol: str, side: str, amount: float) -> dict:
    """
    发送市价单 (Market Order)
    
    :param symbol: 交易对，例如 'BTCUSDT'
    :param side: 交易方向，'BUY' 或 'SELL'
    :param amount: 下单数量 (对应文档中的 quantity)
    :return: 
        {
            "success": bool,
            "order_id": str,
            "symbol": str,
            "side": str,
            "amount": float,
            "message": str
        }
    """
    # 合约市价单接口：POST /fapi/v1/order
    endpoint = "/fapi/v1/order"
    params = {
        "symbol": symbol,
        "side": side.upper(),  # BUY/SELL
        "type": "MARKET",
        "quantity": amount,
        "timestamp": int(time.time() * 1000),
    }
    params["signature"] = g_signature(params)
    headers = {"X-MBX-APIKEY": binance_api_key}
    result = {
        "success": False,
        "order_id": "",
        "symbol": symbol,
        "side": side,
        "amount": amount,
        "message": ""
    }
    try:
        response = requests.post(BASE_URL + endpoint, headers=headers, params=params, timeout=10)
        response.raise_for_status() 
        data = response.json()
        
        return {
            "success": True,
            "order_id": str(data.get("orderId")),
            "symbol": data.get("symbol"),
            "side": data.get("side"),
            "amount": float(data.get("executedQty", 0.0)),
            "message": f"Futures market order placed: {data.get('status')}",
        }
    except requests.exceptions.HTTPError as err:
        print(f"HTTP Error: {err}")
        print(f"Response: {response.text}")
        result["message"] = f"HTTP Error: {response.text}"
        return result
    except Exception as e:
        print(f"An error occurred: {e}")
        result["message"] = str(e)
        return result


# 撤单
def cancel_order(symbol: str, order_id: str) -> dict:
    """
    取消订单

    :param symbol: 交易对，例如 'BTCUSDT'
    :param order_id: 订单ID
    :return: 
        {
            "success": bool,
            "order_id": str,
            "message": str
        }
    """
    # 合约撤单接口：DELETE /fapi/v1/order
    endpoint = "/fapi/v1/order"
    params = {
        "symbol": symbol,
        "orderId": order_id,
        "timestamp": int(time.time() * 1000),
    }
    params["signature"] = g_signature(params)
    headers = {"X-MBX-APIKEY": binance_api_key}
    result = {
        "success": False,
        "order_id": str(order_id),
        "message": ""
    }

    try:
        response = requests.delete(BASE_URL + endpoint, headers=headers, params=params, timeout=10)
        response.raise_for_status() 
        data = response.json()
        return {
            "success": True,
            "order_id": str(data.get("orderId")),
            "message": f"Futures order cancelled: {data.get('status')}",
        }
    except requests.exceptions.HTTPError as err:
        print(f"HTTP Error: {err}")
        print(f"Response: {response.text}")
        result["message"] = f"HTTP Error: {response.text}"
        return result
    except Exception as e:
        print(f"An error occurred: {e}")
        result["message"] = str(e)
        return result


def cancel_all_orders(symbol: str = None) -> dict:
    """
    取消所有未成交订单

    :param symbol: 交易对，例如 'BTCUSDT' (必填：futures 接口要求 symbol)
    """
    if not symbol:
        return {
            "success": False,
            "cancelled_count": 0,
            "message": "symbol is required for futures cancel_all_orders",
        }

    # Futures 批量撤单接口：DELETE /fapi/v1/allOpenOrders
    endpoint = "/fapi/v1/allOpenOrders"
    params: Dict[str, str] = {
        "symbol": symbol,
        "timestamp": str(int(time.time() * 1000)),
    }
    params["signature"] = g_signature(params)
    headers = {"X-MBX-APIKEY": binance_api_key}

    try:
        resp = requests.delete(BASE_URL + endpoint, headers=headers, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        cancelled_count = len(data) if isinstance(data, list) else 0
        return {
            "success": True,
            "cancelled_count": cancelled_count,
            "message": f"Futures cancel_all_orders success, cancelled {cancelled_count}",
        }
    except requests.exceptions.RequestException as e:
        msg = str(e)
        if hasattr(e, "response") and e.response is not None:
            try:
                err_data = e.response.json()
                msg = err_data.get("msg", msg)
            except Exception:
                msg = e.response.text
        return {
            "success": False,
            "cancelled_count": 0,
            "message": f"Futures cancel_all_orders failed: {msg}",
        }


def set_leverage(symbol: str, leverage: int) -> Dict:
    """
    设置 Binance 合约 (USDT 本位永续) 杠杆倍数，使用 POST /fapi/v1/leverage。

    注意:
        - 该接口属于 futures API，需确保当前 API Key 已开通合约权限。
        - 当前 binance 下单函数使用的是现货测试网 BASE_URL；如果你在现货环境下交易，
          这个杠杆设置不会影响现货订单，只影响合约账户。
    """
    endpoint = "/fapi/v1/leverage"
    params: Dict[str, str] = {
        "symbol": symbol,
        "leverage": str(leverage),
        "timestamp": str(int(time.time() * 1000)),
    }
    params["signature"] = g_signature(params)

    headers = {
        "X-MBX-APIKEY": binance_api_key,
    }

    try:
        resp = requests.post(BASE_URL + endpoint, params=params, headers=headers, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        return {
            "success": True,
            "symbol": data.get("symbol", symbol),
            "leverage": int(data.get("leverage", leverage)),
            "message": "Binance 杠杆设置成功",
        }
    except requests.exceptions.RequestException as e:
        msg = str(e)
        if hasattr(e, "response") and e.response is not None:
            try:
                err_data = e.response.json()
                msg = err_data.get("msg", msg)
            except Exception:
                msg = e.response.text
        return {
            "success": False,
            "symbol": symbol,
            "leverage": leverage,
            "message": f"Binance 杠杆设置失败: {msg}",
        }


# 查询订单
def get_order_status(symbol: str, order_id: str) -> dict:
    """
    查询订单状态，只能查找自身账户下的订单
    
    :param symbol: 交易对
    :param order_id: 订单ID
    :return: 
        {
            "success": bool,
            "order_id": str,
            "symbol": str,
            "side": str,
            "type": str,
            "amount": float,
            "filled": float,
            "price": float,
            "status": str,  # "pending", "filled", "cancelled", "rejected", "new", "partially_filled"
            "message": str
        }
    """
    # 合约查询订单接口：GET /fapi/v1/order
    endpoint = "/fapi/v1/order"
    params = {
        "symbol": symbol,
        "orderId": order_id,
        "timestamp": int(time.time() * 1000),
    }
    params["signature"] = g_signature(params)
    headers = {"X-MBX-APIKEY": binance_api_key}
    result = {
        "success": False,
        "order_id": str(order_id),
        "symbol": symbol,
        "side": "",
        "type": "",
        "amount": 0.0,
        "filled": 0.0,
        "price": 0.0,
        "status": "",
        "message": ""
    }

    try:
        response = requests.get(BASE_URL + endpoint, headers=headers, params=params, timeout=10)
        response.raise_for_status() 
        data = response.json()
        
        status = data.get("status", "").lower()
        
        return {
            "success": True,
            "order_id": str(data.get("orderId")),
            "symbol": data.get("symbol"),
            "side": data.get("side"),
            "type": data.get("type"),
            "amount": float(data.get("origQty", 0.0)),
            "filled": float(data.get("executedQty", 0.0)),
            "price": float(data.get("price", 0.0)),
            "status": status,
            "message": "Futures order query successful",
        }
    except requests.exceptions.HTTPError as err:
        print(f"HTTP Error: {err}")
        print(f"Response: {response.text}")
        result["message"] = f"HTTP Error: {response.text}"
        return result
    except Exception as e:
        print(f"An error occurred: {e}")
        result["message"] = str(e)
        return result


def get_open_orders(symbol: str = None) -> list:
    """
    获取当前未成交订单列表
    
    :param symbol: 交易对 (可选)
    :return: 
        [
            {
                "order_id": str,
                "symbol": str,
                "side": str,
                "type": str,
                "amount": float,
                "filled": float,
                "price": float,
                "status": str
            },
            ...
        ]
    """
    # 合约未成交订单接口：GET /fapi/v1/openOrders
    endpoint = "/fapi/v1/openOrders"
    params = {
        "timestamp": int(time.time() * 1000),
    }
    if symbol:
        params["symbol"] = symbol
    params["signature"] = g_signature(params)
    headers = {"X-MBX-APIKEY": binance_api_key}
    try:
        response = requests.get(BASE_URL + endpoint, headers=headers, params=params, timeout=10)
        response.raise_for_status() 
        data = response.json()
        
        formatted_orders = []
        for order in data:
            formatted_orders.append({
                "order_id": str(order.get("orderId")),
                "symbol": order.get("symbol"),
                "side": order.get("side"),
                "type": order.get("type"),
                "amount": float(order.get("origQty", 0.0)),
                "filled": float(order.get("executedQty", 0.0)),
                "price": float(order.get("price", 0.0)),
                "status": order.get("status", "").lower()
            })
            
        return formatted_orders
    except requests.exceptions.HTTPError as err:
        print(f"HTTP Error: {err}")
        print(f"Response: {response.text}")
        return []
    except Exception as e:
        print(f"An error occurred: {e}")
        return []


# 账户信息
def get_account_info() -> dict:
    """
    获取合约账户信息（USDT 本位永续），使用 GET /fapi/v2/account。

    返回:
        {
            "success": bool,
            "total_equity": float,      # 总权益 totalWalletBalance
            "available_balance": float, # 可用余额 availableBalance
            "used_margin": float,       # 已用保证金 totalInitialMargin 或 totalPositionInitialMargin
            "unrealized_pnl": float,    # 未实现盈亏 totalUnrealizedProfit
            "message": str,
        }
    """
    endpoint = "/fapi/v2/account"
    params = {
        "timestamp": int(time.time() * 1000),
    }
    params["signature"] = g_signature(params)
    headers = {"X-MBX-APIKEY": binance_api_key}

    result = {
        "success": False,
        "total_equity": 0.0,
        "available_balance": 0.0,
        "used_margin": 0.0,
        "unrealized_pnl": 0.0,
        "message": "",
    }

    try:
        response = requests.get(BASE_URL + endpoint, headers=headers, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        total_equity = float(data.get("totalWalletBalance", 0.0))
        available = float(data.get("availableBalance", 0.0))
        used_margin = float(data.get("totalInitialMargin", 0.0))
        unrealized_pnl = float(data.get("totalUnrealizedProfit", 0.0))

        return {
            "success": True,
            "total_equity": total_equity,
            "available_balance": available,
            "used_margin": used_margin,
            "unrealized_pnl": unrealized_pnl,
            "message": "Futures account info retrieved successfully",
        }

    except requests.exceptions.RequestException as err:
        print(f"HTTP Error: {err}")
        msg = ""
        if err.response is not None:
            try:
                msg = err.response.text
            except Exception:
                msg = str(err)
        result["message"] = f"HTTP Error: {msg}"
        return result
    except Exception as e:
        print(f"An error occurred: {e}")
        result["message"] = str(e)
        return result


def get_positions(symbol: str = None) -> list:
    """
    获取合约持仓信息（USDT 本位永续），使用 GET /fapi/v2/positionRisk。

    :param symbol: 交易对，例如 'BTCUSDT' (可选)，如果为 None 则返回所有非零持仓
    :return:
        [
            {
                "symbol": str,
                "side": str,          # "long", "short"
                "size": float,        # 仓位大小（张数对应的币数量）
                "entry_price": float,
                "mark_price": float,
                "unrealized_pnl": float,
                "leverage": float,
            },
            ...
        ]
    """
    endpoint = "/fapi/v2/positionRisk"
    params = {
        "timestamp": int(time.time() * 1000),
    }
    if symbol:
        params["symbol"] = symbol
    params["signature"] = g_signature(params)
    headers = {"X-MBX-APIKEY": binance_api_key}

    positions_list: list = []

    try:
        response = requests.get(BASE_URL + endpoint, headers=headers, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        for item in data:
            pos_symbol = item.get("symbol")
            pos_amt = float(item.get("positionAmt", 0.0))
            if pos_amt == 0:
                continue

            entry_price = float(item.get("entryPrice", 0.0))
            mark_price = float(item.get("markPrice", 0.0))
            unrealized_pnl = float(item.get("unRealizedProfit", 0.0))
            lev = float(item.get("leverage", 0.0))

            side = "long" if pos_amt > 0 else "short"

            positions_list.append(
                {
                    "symbol": pos_symbol,
                    "side": side,
                    "size": abs(pos_amt),
                    "entry_price": entry_price,
                    "mark_price": mark_price,
                    "unrealized_pnl": unrealized_pnl,
                    "leverage": lev,
                }
            )
    except requests.exceptions.RequestException as err:
        print(f"HTTP Error: {err}")
    except Exception as e:
        print(f"An error occurred: {e}")

    return positions_list




if __name__ == "__main__":
    print("=== 开始 Binance API 接口完整测试 ===\n")
    
    # 辅助函数：获取当前市场价格
    def get_test_price(symbol_chk):
        try:
            r = requests.get(BASE_URL + '/fapi/v1/ticker/price', params={'symbol': symbol_chk})
            return float(r.json()['price'])
        except:
            return 0.0

    test_symbol = "BTCUSDT"
    current_price = get_test_price(test_symbol)
    print(f"当前 {test_symbol} 价格: {current_price}")

    if current_price == 0:
        print("无法获取价格，停止测试")
        exit()

    time.sleep(1) # 稍作停顿

    # 1. 测试账户信息
    print("\n--- 1. 测试 get_account_info (等待 2s) ---")
    acc_info = get_account_info()
    print(f"账户权益: {acc_info.get('total_equity')}, 可用余额: {acc_info.get('available_balance')}")
    time.sleep(2)

    # 2. 测试持仓查询
    print("\n--- 2. 测试 get_positions (等待 2s) ---")
    positions = get_positions(test_symbol)
    if not positions:
        print("当前无持仓")
    else:
        print(f"当前持仓: {positions}")
    time.sleep(2)

    # 3. 测试限价下单 (Place Limit Order)
    print("\n--- 3. 测试 place_limit_order (挂远低价买单) ---")
    # 挂一个非常低的价格(当前价格的80%)，保证不成交，方便测试撤单
    limit_price = round(current_price * 0.8, 2)
    buy_qty = 0.001
    print(f"尝试挂单: 买入 {buy_qty} {test_symbol} @ {limit_price}")
    
    order_res = place_limit_order(test_symbol, "BUY", buy_qty, limit_price)
    print(f"下单结果: {order_res}")
    time.sleep(2) # 等待订单进入系统
    
    if order_res['success']:
        order_id = order_res['order_id']
        
        # 4. 测试查询订单状态 (Get Order Status)
        print("\n--- 4. 测试 get_order_status (等待 2s) ---")
        status_res = get_order_status(test_symbol, order_id)
        print(f"订单 {order_id} 状态: {status_res.get('status')}")
        time.sleep(2)

        # 5. 测试查询未成交订单 (Get Open Orders)
        print("\n--- 5. 测试 get_open_orders (等待 2s) ---")
        open_orders = get_open_orders(test_symbol)
        print(f"当前挂单数量: {len(open_orders)}")
        found = any(o['order_id'] == str(order_id) for o in open_orders)
        print(f"新订单是否在列表中: {found}")
        time.sleep(2)

        # 6. 测试撤单 (Cancel Order)
        print("\n--- 6. 测试 cancel_order (等待 2s) ---")
        cancel_res = cancel_order(test_symbol, order_id)
        print(f"撤单结果: {cancel_res}")

    # 7. 测试市价下单 (Place Market Order)
    print("\n--- 7. 测试 place_market_order (买入市价单) ---")
    market_buy_qty = 0.001
    market_order_res = place_market_order(test_symbol, "BUY", market_buy_qty)
    print(f"市价单结果: {market_order_res}")

    # 8. 测试取消所有订单 (Cancel All Orders)
    print("\n--- 8. 测试 cancel_all_orders (等待 2s) ---")
    print("\n创建多个挂单以测试取消所有订单功能...")
    # 创建多个挂单
    for i in range(3):
        price = round(current_price * (0.8 + i * 0.01), 2)
        place_limit_order(test_symbol, "BUY", 0.001, price)
        time.sleep(1)
    # 现有挂单数目
    open_orders = get_open_orders(test_symbol)
    print(f"当前挂单数量: {len(open_orders)}")
    time.sleep(2)
    # 取消所有挂单
    cancel_all_res = cancel_all_orders(test_symbol)
    print(f"取消所有挂单结果: {cancel_all_res}")

    print("\n=== Binance API 接口测试结束 ===")