import time
import hmac
import hashlib
import base64
import json
import os
import requests
from typing import Dict, List, Optional

# ================== 选择交易环境 ==================
#EXCHANGE_NAME = "okx_testnet" 
EXCHANGE_NAME = "okx" 
# =================================================

# ---------- 读取配置 ----------
current_dir = os.path.dirname(os.path.abspath(__file__))
config_path = os.path.join(current_dir, "config.json")

with open(config_path, "r", encoding="utf-8") as f:
    config_json = json.load(f)

cfg = config_json[EXCHANGE_NAME]

api_key = cfg["api_key"]
api_secret = cfg["api_secret"]
passphrase = cfg["passphrase"]
base_url = "https://www.okx.com"
is_demo = cfg["simulated"]


# ================== OKX Client ==================
class OKXClient:
    def __init__(
        self,
        api_key: str,
        api_secret: str,
        passphrase: str,
        base_url: str,
        is_demo: bool = False
    ):
        self.api_key = api_key
        self.api_secret = api_secret
        self.passphrase = passphrase
        self.base_url = base_url
        self.is_demo = is_demo

    def _get_timestamp(self) -> str:
        return time.strftime('%Y-%m-%dT%H:%M:%S.000Z', time.gmtime())

    def _sign(self, timestamp: str, method: str, request_path: str, body_str: str = "") -> str:
        msg = f"{timestamp}{method.upper()}{request_path}{body_str}"
        mac = hmac.new(
            self.api_secret.encode("utf-8"),
            msg.encode("utf-8"),
            hashlib.sha256
        )
        return base64.b64encode(mac.digest()).decode()

    def _request(self, method: str, path: str, body: dict = None, params: dict = None):
        timestamp = self._get_timestamp()
        body_str = json.dumps(body, separators=(',', ':')) if body else ""

        if params:
            query = "&".join(f"{k}={v}" for k, v in params.items())
            request_path = f"{path}?{query}"
        else:
            request_path = path

        sign = self._sign(timestamp, method, request_path, body_str)

        headers = {
            "OK-ACCESS-KEY": self.api_key,
            "OK-ACCESS-SIGN": sign,
            "OK-ACCESS-TIMESTAMP": timestamp,
            "OK-ACCESS-PASSPHRASE": self.passphrase,
            "Content-Type": "application/json"
        }

        # 模拟交易关键 Header
        if self.is_demo:
            headers["x-simulated-trading"] = "1"

        url = self.base_url + request_path
        resp = requests.request(
            method,
            url,
            headers=headers,
            data=body_str if body else None,
            timeout=10
        )
        return resp.json()


okx = OKXClient(api_key, api_secret, passphrase, base_url, is_demo)

# ================== 交易接口 ==================
def place_limit_order(
    symbol: str,
    side: str,
    amount: float,
    price: float
) -> Dict:
    """
    发送限价单

    参数:
      symbol: 交易对 (如 "BTC-USDT-SWAP")
      side: 方向 ("buy" 或 "sell")
      amount: 数量
      price: 价格

    返回:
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
    if side not in ("buy", "sell"):
        return {
            "success": False,
            "order_id": "",
            "symbol": symbol,
            "side": side,
            "amount": amount,
            "price": price,
            "message": f"invalid side: {side}"
        }

    # === 核心修复点 ===
    pos_side = "long" if side == "buy" else "short"

    body = {
        "instId": symbol,
        "tdMode": "cross",       # 必须和账户一致
        "side": side,
        "posSide": pos_side,    # 双向持仓必须
        "ordType": "limit",
        "sz": str(amount),
        "px": str(price)
    }

    res = okx._request("POST", "/api/v5/trade/order", body)

    if res.get("code") != "0":
        # 把真实错误吐出来，方便你以后排错
        detail = ""
        if res.get("data"):
            detail = res["data"][0].get("sMsg", "")
        return {
            "success": False,
            "order_id": "",
            "symbol": symbol,
            "side": side,
            "amount": amount,
            "price": price,
            "message": detail or res.get("msg", "")
        }

    data = res["data"][0]

    return {
        "success": True,
        "order_id": data.get("ordId", ""),
        "symbol": symbol,
        "side": side,
        "amount": amount,
        "price": price,
        "message": "ok"
    }


def set_leverage(
    symbol: str,
    leverage: int,
    margin_mode: str = "cross",
    pos_side: Optional[str] = None,
    ccy: Optional[str] = None,
) -> Dict:
    """
    设置 OKX 杠杆倍数，使用 /api/v5/account/set-leverage。

    常用场景：
        - 永续合约全仓:   instId=symbol, mgnMode=\"cross\"
        - 永续合约逐仓:   instId=symbol, mgnMode=\"isolated\"

    参数:
        symbol: OKX 产品ID，例如 \"BTC-USDT-SWAP\"
        leverage: 杠杆倍数
        margin_mode: \"isolated\" 或 \"cross\"
        pos_side: 可选，仅在逐仓开平仓模式下需要 \"long\" / \"short\"
        ccy: 可选，仅在币种维度设置杠杆时需要
    """
    body: Dict[str, str] = {
        "lever": str(leverage),
        "mgnMode": margin_mode,
    }
    # 产品维度
    if symbol:
        body["instId"] = symbol
    # 币种维度
    if ccy:
        body["ccy"] = ccy
    if pos_side:
        body["posSide"] = pos_side

    try:
        data = okx._request("POST", "/api/v5/account/set-leverage", body=body)
        code = data.get("code")
        msg = data.get("msg", "")
        if code != "0":
            return {
                "success": False,
                "symbol": symbol,
                "leverage": leverage,
                "message": f"OKX 杠杆设置失败: {code} {msg}",
            }
        return {
            "success": True,
            "symbol": symbol,
            "leverage": leverage,
            "message": f"OKX 杠杆设置成功: {margin_mode} {leverage}x",
        }
    except Exception as e:
        return {
            "success": False,
            "symbol": symbol,
            "leverage": leverage,
            "message": f"OKX 杠杆设置异常: {e}",
        }


def place_market_order(
    symbol: str,
    side: str,
    amount: float
) -> Dict:
    """
    发送市价单

    参数:
        symbol: 交易对 (如 "BTC-USDT-SWAP")
        side: 方向 ("buy" 或 "sell")
        amount: 数量

    返回:
        {
            "success": bool,
            "order_id": str,
            "symbol": str,
            "side": str,
            "amount": float,
            "message": str
        }
    """

    if side not in ("buy", "sell"):
        return {
            "success": False,
            "order_id": "",
            "symbol": symbol,
            "side": side,
            "amount": amount,
            "message": f"invalid side: {side}"
        }

    # === 关键：双向持仓模式必须指定 posSide ===
    pos_side = "long" if side == "buy" else "short"

    body = {
        "instId": symbol,
        "tdMode": "cross",       # 全仓（与你账户一致）
        "side": side,
        "posSide": pos_side,    # ⭐ 必须
        "ordType": "market",
        "sz": str(amount)
    }

    res = okx._request("POST", "/api/v5/trade/order", body)

    if res.get("code") != "0":
        detail = ""
        if res.get("data"):
            detail = res["data"][0].get("sMsg", "")
        return {
            "success": False,
            "order_id": "",
            "symbol": symbol,
            "side": side,
            "amount": amount,
            "message": detail or res.get("msg", "")
        }

    data = res["data"][0]

    return {
        "success": True,
        "order_id": data.get("ordId", ""),
        "symbol": symbol,
        "side": side,
        "amount": amount,
        "message": "ok"
    }


def cancel_order(symbol: str, order_id: str) -> Dict:
    """
    撤销单个订单

    参数:
        symbol: 交易对
        order_id: 订单ID

    返回:
        {
            "success": bool,
            "order_id": str,
            "message": str
        }
    """

    body = {
        "instId": symbol,
        "ordId": order_id
    }

    res = okx._request("POST", "/api/v5/trade/cancel-order", body)

    # OKX 成功：code == "0"
    if res.get("code") == "0":
        data = res.get("data", [{}])[0]
        return {
            "success": True,
            "order_id": data.get("ordId", order_id),
            "message": "ok"
        }

    # 失败情况
    return {
        "success": False,
        "order_id": order_id,
        "message": res.get("msg", "cancel order failed")
    }

def cancel_all_orders(
    symbol: Optional[str] = None
) -> Dict:
    """
    撤销所有订单（或指定交易对的所有订单）

    参数:
        symbol: 交易对，如果为None则撤销所有交易对的订单

    返回:
        {
          "success": bool,
          "cancelled_count": int,
          "message": str
        }
    """

    try:
        # ===== 1. 查询未成交订单 =====
        params = {}
        if symbol:
            params["instId"] = symbol

        resp = okx._request(
            method="GET",
            path="/api/v5/trade/orders-pending",
            params=params
        )

        if resp.get("code") != "0":
            return {
                "success": False,
                "cancelled_count": 0,
                "message": resp.get("msg", "Failed to query open orders")
            }

        orders = resp.get("data", [])
        if not orders:
            return {
                "success": True,
                "cancelled_count": 0,
                "message": "No open orders"
            }

        # ===== 2. 组装批量撤单请求（OKX 限制最多 20 个）=====
        cancel_list = []
        for o in orders[:20]:
            cancel_list.append({
                "instId": o["instId"],
                "ordId": o["ordId"]
            })

        cancel_resp = okx._request(
            method="POST",
            path="/api/v5/trade/cancel-batch-orders",
            body=cancel_list
        )

        if cancel_resp.get("code") != "0":
            return {
                "success": False,
                "cancelled_count": 0,
                "message": cancel_resp.get("msg", "Cancel orders failed")
            }

        # ===== 3. 统计成功撤销数量 =====
        success_count = 0
        for r in cancel_resp.get("data", []):
            if r.get("sCode") == "0":
                success_count += 1

        return {
            "success": True,
            "cancelled_count": success_count,
            "message": "Cancel all orders finished"
        }

    except Exception as e:
        return {
            "success": False,
            "cancelled_count": 0,
            "message": f"Exception: {str(e)}"
        }

def get_order_status(
    symbol: str,
    order_id: str
) -> Dict:
    """
    查询订单状态

    参数:
    symbol: 交易对
    order_id: 订单ID

    返回:
    {
      "success": bool,
      "order_id": str,
      "symbol": str,
      "side": str,
      "type": str,
      "amount": float,
      "filled": float,
      "price": float,
      "status": str,  # "pending", "filled", "cancelled", "rejected"
      "message": str
    }
    """
    try:
        params = {
            "instId": symbol,
            "ordId": order_id
        }

        res = okx._request("GET", "/api/v5/trade/order", params=params)

        if res.get("code") != "0":
            return {
                "success": False,
                "order_id": order_id,
                "symbol": symbol,
                "side": "",
                "type": "",
                "amount": 0.0,
                "filled": 0.0,
                "price": 0.0,
                "status": "",
                "message": res.get("msg", "query order failed")
            }

        data = res.get("data", [])
        if not data:
            return {
                "success": False,
                "order_id": order_id,
                "symbol": symbol,
                "side": "",
                "type": "",
                "amount": 0.0,
                "filled": 0.0,
                "price": 0.0,
                "status": "",
                "message": "order not found"
            }

        d = data[0]

        # -------- 状态映射 --------
        okx_state = d.get("state", "")
        if okx_state in ("live", "partially_filled"):
            status = "pending"
        elif okx_state == "filled":
            status = "filled"
        elif okx_state == "canceled":
            status = "cancelled"
        elif okx_state == "failed":
            status = "rejected"
        else:
            status = okx_state  # 兜底

        return {
            "success": True,
            "order_id": d.get("ordId", ""),
            "symbol": d.get("instId", ""),
            "side": d.get("side", ""),
            "type": d.get("ordType", ""),
            "amount": float(d.get("sz", 0)),
            "filled": float(d.get("accFillSz", 0)),
            "price": float(d.get("px", 0)) if d.get("px") not in ("", None) else 0.0,
            "status": status,
            "message": "ok"
        }

    except Exception as e:
        return {
            "success": False,
            "order_id": order_id,
            "symbol": symbol,
            "side": "",
            "type": "",
            "amount": 0.0,
            "filled": 0.0,
            "price": 0.0,
            "status": "",
            "message": str(e)
        }

def get_open_orders(symbol: Optional[str] = None) -> List[Dict]:
    """
    获取未成交订单列表

    参数:
        symbol: 交易对，如果为None则返回所有交易对的未成交订单

    返回:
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

    params = {}
    if symbol:
        params["instId"] = symbol

    res = okx._request("GET", "/api/v5/trade/orders-pending", params=params)

    orders: List[Dict] = []

    for d in res.get("data", []):
        orders.append({
            "order_id": d.get("ordId", ""),
            "symbol": d.get("instId", ""),
            "side": d.get("side", ""),
            "type": d.get("ordType", ""),
            "amount": float(d.get("sz", 0)),
            "filled": float(d.get("accFillSz", 0)),
            "price": float(d.get("px", 0)) if d.get("px") not in ("", None) else 0.0,
            "status": d.get("state", "")
        })

    return orders

def get_account_info() -> Dict:
    """
    获取账户信息

    返回:
        {
            "success": bool,
            "total_equity": float,        # 总权益
            "available_balance": float,   # 可用余额
            "used_margin": float,         # 已用保证金
            "unrealized_pnl": float,      # 未实现盈亏
            "message": str
        }
    """

    res = okx._request("GET", "/api/v5/account/balance")

    if res.get("code") != "0":
        return {
            "success": False,
            "total_equity": 0.0,
            "available_balance": 0.0,
            "used_margin": 0.0,
            "unrealized_pnl": 0.0,
            "message": res.get("msg", "")
        }

    total_equity = 0.0
    available_balance = 0.0
    used_margin = 0.0
    unrealized_pnl = 0.0

    # OKX 账户层是数组，一般只有一个元素
    for acc in res.get("data", []):
        # 账户维度（更可靠）
        total_equity = float(acc.get("totalEq", 0))
        available_balance = float(acc.get("availEq", 0))
        unrealized_pnl = float(acc.get("upl", 0))

        # 各币种保证金汇总
        for d in acc.get("details", []):
            used_margin += float(d.get("mgnUsed", 0))

    return {
        "success": True,
        "total_equity": total_equity,
        "available_balance": available_balance,
        "used_margin": used_margin,
        "unrealized_pnl": unrealized_pnl,
        "message": ""
    }

def get_positions(symbol: Optional[str] = None) -> List[Dict]:
    """
    获取持仓信息

    参数:
        symbol: 交易对，如果为None则返回所有持仓

    返回:
        [
            {
                "symbol": str,
                "side": str,          # "long", "short", "none"
                "size": float,        # 仓位大小
                "entry_price": float, # 开仓均价
                "mark_price": float,  # 标记价格
                "unrealized_pnl": float,
                "leverage": float
            },
            ...
        ]
    """

    params = {}
    if symbol:
        params["instId"] = symbol

    res = okx._request("GET", "/api/v5/account/positions", params=params)

    positions: List[Dict] = []

    for p in res.get("data", []):
        pos_size = float(p.get("pos", 0))

        # OKX 的方向判断逻辑
        if pos_size == 0:
            side = "none"
        else:
            # 单向 / 双向账户都兼容
            pos_side = p.get("posSide", "")
            if pos_side == "long":
                side = "long"
            elif pos_side == "short":
                side = "short"
            else:
                # 单向账户下，根据正负号判断
                side = "long" if pos_size > 0 else "short"

        positions.append({
            "symbol": p.get("instId", ""),
            "side": side,
            "size": abs(pos_size),
            "entry_price": float(p.get("avgCost", 0)),
            "mark_price": float(p.get("markPx", 0)),
            "unrealized_pnl": float(p.get("upl", 0)),
            "leverage": float(p.get("lever", 0))
        })

    return positions

# ================== 测试 ==================

'''
#测试get_order_status
if __name__ == "__main__":
    print("=" * 60)
    print(f" OKX API MAIN TEST | ENV = {EXCHANGE_NAME} ")
    print("=" * 60)

    symbol = "BTC-USDT-SWAP"

    # ---------- 1. 账户信息 ----------
    print("\n[1] get_account_info()")
    acc = get_account_info()
    print(acc)

    if not acc["success"]:
        print("❌ 获取账户信息失败")
        exit(1)

    # ---------- 2. 查询持仓 ----------
    print("\n[2] get_positions()")
    pos = get_positions(symbol)
    print(pos)

    # ---------- 3. 查询未成交订单（下单前） ----------
    print("\n[3] get_open_orders() BEFORE")
    orders_before = get_open_orders(symbol)
    print(orders_before)

    # ---------- 4. 下限价单（远离市价，避免成交） ----------
    print("\n[4] place_limit_order()")
    order = place_limit_order(
        symbol=symbol,
        side="buy",
        amount=1,
        price=1000   # BTC 极低价，确保不会成交
    )
    print(order)

    if not order["success"]:
        print("❌ 下单失败，终止测试")
        exit(1)

    order_id = order["order_id"]

    # ---------- 5. 查询订单状态 ----------
    time.sleep(1)
    print("\n[5] get_order_status()")
    status = get_order_status(symbol, order_id)
    print(status)

    # ---------- 6. 查询未成交订单（下单后） ----------
    print("\n[6] get_open_orders() AFTER")
    orders_after = get_open_orders(symbol)
    print(orders_after)

    # ---------- 7. 撤单 ----------
    print("\n[7] cancel_order()")
    cancel = cancel_order(symbol, order_id)
    print(cancel)

    # ---------- 8. 再次查询订单状态 ----------
    time.sleep(1)
    print("\n[8] get_order_status() AFTER CANCEL")
    status_after_cancel = get_order_status(symbol, order_id)
    print(status_after_cancel)

    print("\n✅ MAIN TEST FINISHED")
'''

'''
# 测试全部功能
if __name__ == "__main__":
    print("=" * 60)
    print(f" OKX API MAIN TEST | ENV = {EXCHANGE_NAME} ")
    print("=" * 60)

    # ---------- 1. 账户信息 ----------
    print("\n[1] get_account_info()")
    acc = get_account_info()
    print(acc)

    # ---------- 2. 查询持仓 ----------
    print("\n[2] get_positions()")
    pos = get_positions()
    print(pos)

    # ---------- 3. 查询未成交订单（下单前） ----------
    print("\n[3] get_open_orders() BEFORE")
    orders_before = get_open_orders("BTC-USDT-SWAP")
    print(orders_before)

    # ---------- 4. 下限价单 ----------
    print("\n[4] place_limit_order()")
    order = place_limit_order(
        symbol="BTC-USDT-SWAP",
        side="buy",
        amount=1,
        price=20000   
    )
    print(order)

    if not order["success"]:
        print("❌ 下单失败，终止测试")
        exit(1)

    order_id = order["order_id"]

    # ---------- 5. 再查未成交订单 ----------
    time.sleep(1)
    print("\n[5] get_open_orders() AFTER")
    orders_after = get_open_orders("BTC-USDT-SWAP")
    print(orders_after)

    # ---------- 6. 撤单 ----------
    print("\n[6] cancel_order()")
    cancel = cancel_order("BTC-USDT-SWAP", order_id)
    print(cancel)

    # ---------- 7. 再查未成交订单 ----------
    time.sleep(1)
    print("\n[7] get_open_orders() AFTER CANCEL")
    orders_after_cancel = get_open_orders("BTC-USDT-SWAP")
    print(orders_after_cancel)
    # ---------- 8. 下市价单 ----------
    print("\n[8] place_market_order()")
    market_order = place_market_order(
        symbol="BTC-USDT-SWAP",
        side="buy",
        amount=1
    )
    print(market_order)

    if not market_order["success"]:
        print("❌ 市价单下单失败")
    else:
        print("✅ 市价单下单成功")

    # ---------- 9. 市价单后查询持仓 ----------
    time.sleep(1)
    print("\n[9] get_positions() AFTER MARKET ORDER")
    pos_after_market = get_positions("BTC-USDT-SWAP")
    print(pos_after_market)

    # ---------- 10. 撤销所有订单 ----------
    print("[TEST] cancel_all_orders")

    res = cancel_all_orders()
    print(res)

    if res["success"]:
        print(f"✅ 成功撤销 {res['cancelled_count']} 个订单")
    else:
        print("❌ 撤单失败:", res["message"])

    print("\n✅ MAIN TEST FINISHED")
'''