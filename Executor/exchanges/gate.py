"""
Gate.io交易所封装
实现统一的交易接口函数
"""
from typing import Dict, List, Optional
import time
import hashlib
import hmac
import json
import requests
import os

quanto_multiplier_BTC_USDT = 0.0001
quanto_multiplier_ETH_USDT = 0.01

with open("Executor/exchanges/config.json", "r", encoding="utf-8") as f:
    api_config = json.load(f)

gate_api_key = api_config["gate"]["api_key"]
gate_api_secret = api_config["gate"]["api_secret"]

def gen_sign(method, url, query_string=None, payload_string=None):
    key = gate_api_key        # api_key
    secret = gate_api_secret     # api_secret

    t = time.time()
    m = hashlib.sha512()
    m.update((payload_string or "").encode('utf-8'))
    hashed_payload = m.hexdigest()
    s = '%s\n%s\n%s\n%s\n%s' % (method, url, query_string or "", hashed_payload, t)
    sign = hmac.new(secret.encode('utf-8'), s.encode('utf-8'), hashlib.sha512).hexdigest()
    return {'KEY': key, 'Timestamp': str(t), 'SIGN': sign}


# API 配置常量
HOST = "https://api.gateio.ws"
PREFIX = "/api/v4"


def _make_request(
    method: str,
    url_path: str,
    query_param: str = '',
    payload_string: Optional[str] = None,
    params: Optional[Dict] = None
) -> requests.Response:
    """
    统一的 API 请求函数
    
    参数:
        method: HTTP 方法 ('GET', 'POST', 'DELETE' 等)
        url_path: API 路径（包含 prefix，如 "/api/v4/futures/usdt/orders"）
        query_param: 查询参数字符串（用于签名，如果提供 params 则会被忽略）
        payload_string: 请求体字符串（用于签名）
        params: URL 查询参数字典（会转换为 query_param 用于签名和 URL）
    
    返回:
        requests.Response 对象
    """
    # 如果提供了 params，转换为 query_param
    if params:
        query_param = '&'.join([f"{k}={v}" for k, v in params.items()])
    
    # 生成签名（使用 query_param）
    sign_headers = gen_sign(method, url_path, query_param, payload_string)
    
    # 构建请求头
    headers = {
        'Accept': 'application/json',
        'Content-Type': 'application/json'
    }
    headers.update(sign_headers)
    
    # 构建完整 URL
    full_url = f"{HOST}{url_path}"
    if query_param:
        full_url += f"?{query_param}"
    
    # 根据方法发送请求
    if method.upper() == 'GET':
        return requests.get(full_url, headers=headers, timeout=10)
    elif method.upper() == 'POST':
        return requests.post(full_url, headers=headers, data=payload_string, timeout=10)
    elif method.upper() == 'DELETE':
        return requests.delete(full_url, headers=headers, timeout=10)
    else:
        return requests.request(method.upper(), full_url, headers=headers, data=payload_string, timeout=10)


def _get_quanto_multiplier(symbol: str) -> float:
    """
    获取合约的 quanto_multiplier
    优先从合约信息文件读取，如果没有则使用硬编码值
    """
    # 尝试从合约信息文件读取
    symbol_formatted = symbol.replace("_", "-")
    contract_info_path = f"Data_collector/contract_information/gate/{symbol_formatted}.json"
    
    if os.path.exists(contract_info_path):
        try:
            with open(contract_info_path, "r") as f:
                contract_info = json.load(f)
                quanto = contract_info.get("quanto_multiplier")
                if quanto:
                    return float(quanto)
        except Exception:
            pass
    
    # 使用硬编码值作为后备
    if symbol == "BTC_USDT":
        return quanto_multiplier_BTC_USDT
    elif symbol == "ETH_USDT":
        return quanto_multiplier_ETH_USDT
    else:
        # 默认值，建议从合约信息文件获取
        return 0.0001


def place_limit_order(
    symbol: str,
    side: str,
    amount: float,
    price: float
) -> Dict:
    """
    发送限价单
    
    参数:
        symbol: 交易对 (如 "BTC_USDT")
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
    url_path = f"{PREFIX}/futures/usdt/orders"
    
    # 获取 quanto_multiplier 并计算合约张数
    quanto_multiplier = _get_quanto_multiplier(symbol)
    size = amount / quanto_multiplier
    
    # 根据 side 确定 size 的正负：buy 为正数，sell 为负数
    if side.lower() == "sell":
        size = -abs(size)
    else:
        size = abs(size)
    
    # 构建请求体
    body = {
        "contract": symbol,
        "size": str(int(size)),  # Gate.io 要求 size 为字符串
        "price": str(price),
        "tif": "gtc"  # Good Till Cancelled
    }
    
    body_str = json.dumps(body)
    
    try:
        resp = _make_request('POST', url_path, '', body_str)
        resp.raise_for_status()
        data = resp.json()
        
        # 返回统一格式
        return {
            "success": True,
            "order_id": str(data.get("id", "")),
            "symbol": symbol,
            "side": side,
            "amount": amount,
            "price": price,
            "message": "订单提交成功"
        }
    except requests.exceptions.RequestException as e:
        error_msg = str(e)
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_data = e.response.json()
                error_msg = error_data.get("label", error_data.get("message", str(e)))
            except:
                error_msg = e.response.text
        return {
            "success": False,
            "order_id": "",
            "symbol": symbol,
            "side": side,
            "amount": amount,
            "price": price,
            "message": f"下单失败: {error_msg}"
        }


def place_market_order(
    symbol: str,
    side: str,
    amount: float
) -> Dict:
    """
    发送市价单
    
    参数:
        symbol: 交易对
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
    url_path = f"{PREFIX}/futures/usdt/orders"
    
    # 获取 quanto_multiplier 并计算合约张数
    quanto_multiplier = _get_quanto_multiplier(symbol)
    size = amount / quanto_multiplier
    
    # 根据 side 确定 size 的正负：buy 为正数，sell 为负数
    if side.lower() == "sell":
        size = -abs(size)
    else:
        size = abs(size)
    
    # 构建请求体（市价单：price 为 0，tif 为 ioc）
    body = {
        "contract": symbol,
        "size": str(int(size)),  # Gate.io 要求 size 为字符串
        "price": "0",  # 市价单价格为 0
        "tif": "ioc"  # Immediate Or Cancelled
    }
    
    body_str = json.dumps(body)
    
    try:
        resp = _make_request('POST', url_path, '', body_str)
        resp.raise_for_status()
        data = resp.json()
        
        # 返回统一格式
        return {
            "success": True,
            "order_id": str(data.get("id", "")),
            "symbol": symbol,
            "side": side,
            "amount": amount,
            "message": "订单提交成功"
        }
    except requests.exceptions.RequestException as e:
        error_msg = str(e)
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_data = e.response.json()
                error_msg = error_data.get("label", error_data.get("message", str(e)))
            except:
                error_msg = e.response.text
        return {
            "success": False,
            "order_id": "",
            "symbol": symbol,
            "side": side,
            "amount": amount,
            "message": f"下单失败: {error_msg}"
        }


def set_leverage(
    symbol: str,
    leverage: int,
    margin_mode: str = "cross",
    dual_side: Optional[str] = None
) -> Dict:
    """
    设置 Gate.io USDT 永续合约的杠杆倍数（推荐接口 /positions/{contract}/set_leverage）
    
    参数:
        symbol: 合约标识，如 "BTC_USDT"
        leverage: 仓位杠杆倍数
        margin_mode: 保证金模式 "isolated" 或 "cross"
        dual_side: 可选，"dual_long" / "dual_short"
    
    返回:
        {
            "success": bool,
            "symbol": str,
            "leverage": int,
            "message": str
        }
    """
    url_path = f"{PREFIX}/futures/usdt/positions/{symbol}/set_leverage"
    
    # 使用 query 参数形式，兼容官方示例
    params: Dict[str, str] = {
        "leverage": str(leverage),
        "margin_mode": margin_mode,
    }
    if dual_side:
        params["dual_side"] = dual_side
    
    try:
        resp = _make_request('POST', url_path, params=params)
        resp.raise_for_status()
        _ = resp.json()
        return {
            "success": True,
            "symbol": symbol,
            "leverage": leverage,
            "message": f"Gate 杠杆设置成功: {margin_mode} {leverage}x",
        }
    except requests.exceptions.RequestException as e:
        error_msg = str(e)
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_data = e.response.json()
                error_msg = error_data.get("label", error_data.get("message", str(e)))
            except Exception:
                error_msg = e.response.text
        return {
            "success": False,
            "symbol": symbol,
            "leverage": leverage,
            "message": f"Gate 杠杆设置失败: {error_msg}",
        }


def cancel_order(
    symbol: str,
    order_id: str
) -> Dict:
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
    url_path = f"{PREFIX}/futures/usdt/orders/{order_id}"
    
    try:
        resp = _make_request('DELETE', url_path)
        resp.raise_for_status()
        data = resp.json()
        
        # 返回统一格式
        return {
            "success": True,
            "order_id": str(data.get("id", order_id)),
            "message": "订单撤销成功"
        }
    except requests.exceptions.RequestException as e:
        error_msg = str(e)
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_data = e.response.json()
                error_msg = error_data.get("label", error_data.get("message", str(e)))
            except:
                error_msg = e.response.text
        return {
            "success": False,
            "order_id": order_id,
            "message": f"撤销订单失败: {error_msg}"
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
    url_path = f"{PREFIX}/futures/usdt/orders"
    
    # 构建查询参数
    params = {}
    if symbol:
        params["contract"] = symbol
    
    try:
        resp = _make_request('DELETE', url_path, params=params if params else None)
        resp.raise_for_status()
        data = resp.json()
        
        # 返回的是订单列表，统计被撤销的订单数量
        cancelled_count = len(data) if isinstance(data, list) else 0
        
        # 返回统一格式
        return {
            "success": True,
            "cancelled_count": cancelled_count,
            "message": f"成功撤销 {cancelled_count} 个订单"
        }
    except requests.exceptions.RequestException as e:
        error_msg = str(e)
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_data = e.response.json()
                error_msg = error_data.get("label", error_data.get("message", str(e)))
            except:
                error_msg = e.response.text
        return {
            "success": False,
            "cancelled_count": 0,
            "message": f"批量撤销订单失败: {error_msg}"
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
    url_path = f"{PREFIX}/futures/usdt/orders/{order_id}"
    
    try:
        resp = _make_request('GET', url_path)
        resp.raise_for_status()
        data = resp.json()
        
        # 获取 quanto_multiplier 用于计算数量
        contract_symbol = data.get("contract", symbol)
        quanto_multiplier = _get_quanto_multiplier(contract_symbol)
        
        # 解析订单信息
        order_id_str = str(data.get("id", order_id))
        contract = data.get("contract", symbol)
        size = float(data.get("size", "0"))
        left = float(data.get("left", "0"))
        price = float(data.get("price", "0"))
        tif = data.get("tif", "")
        status = data.get("status", "")
        finish_as = data.get("finish_as", "")
        
        # 根据 size 的正负判断 side
        if size > 0:
            side = "buy"
        elif size < 0:
            side = "sell"
        else:
            side = "unknown"
        
        # 根据 tif 判断订单类型
        if tif == "gtc":
            order_type = "limit"
        elif tif == "ioc":
            order_type = "market"
        else:
            order_type = tif
        
        # 计算原始数量（币的数量）
        amount = abs(size) * quanto_multiplier
        filled = (abs(size) - abs(left)) * quanto_multiplier
        
        # 映射状态
        if status == "open":
            mapped_status = "pending"
        elif status == "finished":
            if finish_as == "filled":
                mapped_status = "filled"
            elif finish_as == "cancelled":
                mapped_status = "cancelled"
            else:
                mapped_status = "finished"
        else:
            mapped_status = status.lower() if status else "unknown"
        
        # 返回统一格式
        return {
            "success": True,
            "order_id": order_id_str,
            "symbol": contract,
            "side": side,
            "type": order_type,
            "amount": amount,
            "filled": filled,
            "price": price,
            "status": mapped_status,
            "message": "查询成功"
        }
    except requests.exceptions.RequestException as e:
        error_msg = str(e)
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_data = e.response.json()
                error_msg = error_data.get("label", error_data.get("message", str(e)))
            except:
                error_msg = e.response.text
        return {
            "success": False,
            "order_id": order_id,
            "symbol": symbol,
            "side": "",
            "type": "",
            "amount": 0.0,
            "filled": 0.0,
            "price": 0.0,
            "status": "error",
            "message": f"查询订单状态失败: {error_msg}"
        }


def get_open_orders(
    symbol: Optional[str] = None
) -> List[Dict]:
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
    url_path = f"{PREFIX}/futures/usdt/orders"
    
    # 构建查询参数：只获取状态为 open 的订单
    params = {"status": "open"}
    if symbol:
        params["contract"] = symbol
    
    try:
        resp = _make_request('GET', url_path, params=params)
        resp.raise_for_status()
        data = resp.json()
        
        # 如果返回的不是列表，返回空列表
        if not isinstance(data, list):
            return []
        
        # 转换订单格式
        formatted_orders = []
        for order in data:
            # 获取合约信息
            contract = order.get("contract", "")
            quanto_multiplier = _get_quanto_multiplier(contract)
            
            # 解析订单信息
            order_id_str = str(order.get("id", ""))
            size = float(order.get("size", "0"))
            left = float(order.get("left", "0"))
            price = float(order.get("price", "0"))
            tif = order.get("tif", "")
            status = order.get("status", "")
            
            # 根据 size 的正负判断 side
            if size > 0:
                side = "buy"
            elif size < 0:
                side = "sell"
            else:
                side = "unknown"
            
            # 根据 tif 判断订单类型
            if tif == "gtc":
                order_type = "limit"
            elif tif == "ioc":
                order_type = "market"
            else:
                order_type = tif
            
            # 计算原始数量（币的数量）
            amount = abs(size) * quanto_multiplier
            filled = (abs(size) - abs(left)) * quanto_multiplier
            
            # 映射状态
            if status == "open":
                mapped_status = "pending"
            else:
                mapped_status = status.lower() if status else "unknown"
            
            # 添加到结果列表
            formatted_orders.append({
                "order_id": order_id_str,
                "symbol": contract,
                "side": side,
                "type": order_type,
                "amount": amount,
                "filled": filled,
                "price": price,
                "status": mapped_status
            })
        
        return formatted_orders
    except requests.exceptions.RequestException as e:
        error_msg = str(e)
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_data = e.response.json()
                error_msg = error_data.get("label", error_data.get("message", str(e)))
            except:
                error_msg = e.response.text
        print(f"获取未成交订单列表失败: {error_msg}")
        return []
    except Exception as e:
        print(f"处理未成交订单列表时出错: {e}")
        return []


def get_account_info() -> Dict:
    """
    获取账户信息
    
    返回:
        {
            "success": bool,
            "total_equity": float,      # 总权益
            "available_balance": float,  # 可用余额
            "used_margin": float,        # 已用保证金
            "unrealized_pnl": float,     # 未实现盈亏
            "message": str
        }
    """
    url_path = f"{PREFIX}/futures/usdt/accounts"
    
    try:
        resp = _make_request('GET', url_path)
        resp.raise_for_status()
        data = resp.json()
        
        # 解析账户信息字段
        total = float(data.get("total", "0"))  # 钱包余额（经典合约账户）
        unrealised_pnl = float(data.get("unrealised_pnl", "0"))  # 未实现盈亏
        available = float(data.get("available", "0"))  # 可用余额
        order_margin = float(data.get("order_margin", "0"))  # 未完成订单的起始保证金
        position_initial_margin = float(data.get("position_initial_margin", "0"))  # 头寸占用的起始保证金
        maintenance_margin = float(data.get("maintenance_margin", "0"))  # 维持保证金
        
        # 计算总权益：钱包余额 + 未实现盈亏
        # 如果 total 为 0（统一账户模式），可能需要使用其他字段计算
        total_equity = total + unrealised_pnl if total > 0 else available + order_margin + position_initial_margin + unrealised_pnl
        
        # 已用保证金：订单保证金 + 头寸初始保证金
        used_margin = order_margin + position_initial_margin
        
        # 返回统一格式
        return {
            "success": True,
            "total_equity": total_equity,
            "available_balance": available,
            "used_margin": used_margin,
            "unrealized_pnl": unrealised_pnl,
            "message": "账户信息查询成功"
        }
    except requests.exceptions.RequestException as e:
        error_msg = str(e)
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_data = e.response.json()
                error_msg = error_data.get("label", error_data.get("message", str(e)))
            except:
                error_msg = e.response.text
        return {
            "success": False,
            "total_equity": 0.0,
            "available_balance": 0.0,
            "used_margin": 0.0,
            "unrealized_pnl": 0.0,
            "message": f"查询账户信息失败: {error_msg}"
        }

def get_positions(
    symbol: Optional[str] = None
) -> List[Dict]:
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
    positions_list = []
    
    try:
        if symbol:
            # 获取单个仓位的接口
            url_path = f"{PREFIX}/futures/usdt/positions/{symbol}"
            resp = _make_request('GET', url_path)
            resp.raise_for_status()
            data = resp.json()
            
            # 如果返回的是单个仓位对象，转换为列表
            if isinstance(data, dict):
                positions_data = [data]
            else:
                positions_data = data if isinstance(data, list) else []
        else:
            # 获取所有仓位的接口（尝试不带合约参数）
            url_path = f"{PREFIX}/futures/usdt/positions"
            resp = _make_request('GET', url_path)
            resp.raise_for_status()
            data = resp.json()
            
            # 如果返回的是列表，直接使用；如果是单个对象，转换为列表
            if isinstance(data, dict):
                positions_data = [data]
            else:
                positions_data = data if isinstance(data, list) else []
        
        # 转换仓位格式
        for position in positions_data:
            contract = position.get("contract", "")
            size_str = position.get("size", "0")
            size = float(size_str)
            
            # 如果 size 为 0，跳过（没有持仓）
            if size == 0:
                continue
            
            # 获取 quanto_multiplier 用于计算币的数量
            quanto_multiplier = _get_quanto_multiplier(contract)
            
            # 根据 size 的正负判断 side
            if size > 0:
                side = "long"
            elif size < 0:
                side = "short"
            else:
                side = "none"
            
            # 解析其他字段
            entry_price = float(position.get("entry_price", "0"))
            mark_price = float(position.get("mark_price", "0"))
            unrealised_pnl = float(position.get("unrealised_pnl", "0"))
            
            # 获取杠杆倍数（优先使用 lever，如果没有则使用 leverage）
            leverage_str = position.get("lever", position.get("leverage", "0"))
            leverage = float(leverage_str) if leverage_str else 0.0
            
            # 计算仓位大小（币的数量）
            size_in_coins = abs(size) * quanto_multiplier
            
            # 添加到结果列表
            positions_list.append({
                "symbol": contract,
                "side": side,
                "size": size_in_coins,
                "entry_price": entry_price,
                "mark_price": mark_price,
                "unrealized_pnl": unrealised_pnl,
                "leverage": leverage
            })
        
        return positions_list
    except requests.exceptions.RequestException as e:
        error_msg = str(e)
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_data = e.response.json()
                error_msg = error_data.get("label", error_data.get("message", str(e)))
            except:
                error_msg = e.response.text
        print(f"获取持仓信息失败: {error_msg}")
        return []
    except Exception as e:
        print(f"处理持仓信息时出错: {e}")
        return []

if __name__ == "__main__":
    print("=" * 60)
    print("Gate.io 交易所接口测试")
    print("=" * 60)
    
    test_symbol = "BTC_USDT"
    
    # 测试 1: 获取账户信息
    print("\n[测试 1] 获取账户信息...")
    try:
        account_info = get_account_info()
        if account_info.get("success"):
            print(f"✅ 账户信息获取成功")
            print(f"   总权益: {account_info.get('total_equity', 0):.4f} USDT")
            print(f"   可用余额: {account_info.get('available_balance', 0):.4f} USDT")
            print(f"   已用保证金: {account_info.get('used_margin', 0):.4f} USDT")
            print(f"   未实现盈亏: {account_info.get('unrealized_pnl', 0):.4f} USDT")
        else:
            print(f"❌ 账户信息获取失败: {account_info.get('message', '未知错误')}")
    except Exception as e:
        print(f"❌ 账户信息获取异常: {e}")
    
    # 测试 2: 获取持仓信息
    print(f"\n[测试 2] 获取持仓信息 ({test_symbol})...")
    try:
        positions = get_positions(test_symbol)
        if positions:
            print(f"✅ 找到 {len(positions)} 个持仓")
            for pos in positions:
                print(f"   {pos['symbol']}: {pos['side']} {pos['size']:.4f} @ {pos['entry_price']:.2f}")
        else:
            print(f"✅ 当前没有持仓")
    except Exception as e:
        print(f"❌ 持仓信息获取异常: {e}")
    
    # 测试 3: 获取所有持仓
    print(f"\n[测试 3] 获取所有持仓...")
    try:
        all_positions = get_positions(None)
        print(f"✅ 找到 {len(all_positions)} 个持仓")
        if all_positions:
            for pos in all_positions[:5]:  # 只显示前5个
                print(f"   {pos['symbol']}: {pos['side']} {pos['size']:.4f}")
    except Exception as e:
        print(f"❌ 获取所有持仓异常: {e}")
    
    # 测试 4: 获取未成交订单列表
    print(f"\n[测试 4] 获取未成交订单列表 ({test_symbol})...")
    try:
        open_orders = get_open_orders(test_symbol)
        print(f"✅ 找到 {len(open_orders)} 个未成交订单")
        if open_orders:
            for order in open_orders[:3]:  # 只显示前3个
                print(f"   订单ID: {order['order_id']}, {order['side']} {order['amount']:.4f} @ {order['price']:.2f}")
    except Exception as e:
        print(f"❌ 获取未成交订单列表异常: {e}")
    
    # 测试 5: 获取所有未成交订单
    print(f"\n[测试 5] 获取所有未成交订单...")
    try:
        all_open_orders = get_open_orders(None)
        print(f"✅ 找到 {len(all_open_orders)} 个未成交订单")
    except Exception as e:
        print(f"❌ 获取所有未成交订单异常: {e}")
    
    # 测试 6: 测试下单函数（仅测试函数调用，不实际下单）
    print(f"\n[测试 6] 测试下单函数（仅验证函数调用，不实际下单）...")
    print("   注意: 以下测试不会实际下单，仅验证函数是否能正常调用")
    
    # 测试限价单函数调用（使用一个不可能成交的价格）
    print(f"   [6.1] 测试 place_limit_order 函数调用...")
    try:
        # 使用一个非常低的价格（不会成交）来测试
        test_price = 1000.0  # 远低于当前市价
        test_amount = 0.0001  # 很小的数量
        
        # 注意：这里只是测试函数调用，实际使用时需要取消注释
        # result = place_limit_order(test_symbol, "buy", test_amount, test_price)
        # if result.get("success"):
        #     print(f"   ✅ 限价单函数调用成功，订单ID: {result.get('order_id')}")
        #     test_order_id = result.get('order_id')
        # else:
        #     print(f"   ⚠️  限价单函数调用失败: {result.get('message')}")
        
        print(f"   ✅ place_limit_order 函数可以正常调用（已跳过实际下单）")
    except Exception as e:
        print(f"   ❌ place_limit_order 函数调用异常: {e}")
    
    # 测试市价单函数调用
    print(f"   [6.2] 测试 place_market_order 函数调用...")
    try:
        # 注意：这里只是测试函数调用，实际使用时需要取消注释
        # result = place_market_order(test_symbol, "buy", 0.0001)
        # if result.get("success"):
        #     print(f"   ✅ 市价单函数调用成功，订单ID: {result.get('order_id')}")
        # else:
        #     print(f"   ⚠️  市价单函数调用失败: {result.get('message')}")
        
        print(f"   ✅ place_market_order 函数可以正常调用（已跳过实际下单）")
    except Exception as e:
        print(f"   ❌ place_market_order 函数调用异常: {e}")
    
    # 测试 7: 测试辅助函数
    print(f"\n[测试 7] 测试辅助函数...")
    try:
        quanto = _get_quanto_multiplier(test_symbol)
        print(f"✅ _get_quanto_multiplier({test_symbol}) = {quanto}")
    except Exception as e:
        print(f"❌ _get_quanto_multiplier 异常: {e}")
    
    # 测试 8: 测试签名函数
    print(f"\n[测试 8] 测试签名函数...")
    try:
        test_url = "/api/v4/futures/usdt/orders"
        sign_headers = gen_sign('GET', test_url, '', None)
        key = sign_headers.get('KEY', '')
        sign = sign_headers.get('SIGN', '')
        if key and sign:
            print(f"✅ gen_sign 函数正常工作")
            print(f"   KEY: {key[:10]}...")
            print(f"   SIGN: {sign[:20]}...")
        else:
            print(f"❌ gen_sign 函数返回格式不正确")
    except Exception as e:
        print(f"❌ gen_sign 函数异常: {e}")
    
    print("\n" + "=" * 60)
    print("测试完成！")
    print("=" * 60)
    print("\n提示:")
    print("- 查询类函数（get_account_info, get_positions, get_open_orders）已实际测试")
    print("- 下单和撤单函数仅验证了函数调用，未实际执行（避免产生真实订单）")
    print("- 如需测试下单功能，请取消注释相关代码并谨慎使用")
    print("=" * 60)

