import json
import asyncio
import requests
import websockets
from typing import List, Dict, Optional, Any



BASE_URL = "https://fapi.binance.com"
WS_URL = "wss://fstream.binance.com/ws"

# REST 快照部分
def get_symbols(inst_type: str = "SWAP",
                base_currencies: list[str] | None = None,
                quote_currency: str | None = "USDT") -> list[str]:
    """
    获取 Binance 的交易对 symbol 列表
    """
    url = f"{BASE_URL}/fapi/v1/exchangeInfo"
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f"Error fetching symbols: {e}")
        return []

    symbols = []
    for item in data.get("symbols", []):
        # 筛选合约类型: SWAP 对应 Binance 的 PERPETUAL
        if inst_type == "SWAP" and item.get("contractType") != "PERPETUAL":
            continue
        if item.get("status") != "TRADING":
            continue
        
        # 筛选 Quote Currency
        if quote_currency and item.get("quoteAsset") != quote_currency:
            continue
        
        # 筛选 Base Currency
        if base_currencies and item.get("baseAsset") not in base_currencies:
            continue
        
        symbols.append(item["symbol"])
    
    return symbols


# WebSocket 实时部分
async def subscribe_tickers(symbols: list[str]):
    """
    订阅指定交易对的实时ticker（行情）数据
    """
    async with websockets.connect(WS_URL) as ws:
        # 构造订阅请求
        # Binance stream name format: <symbol>@ticker (lowercase)
        params = [f"{s.lower()}@ticker" for s in symbols]
        sub_msg = {
            "method": "SUBSCRIBE",
            "params": params,
            "id": 1
        }
        await ws.send(json.dumps(sub_msg))
        print(f"已订阅: {symbols}")

        # 持续接收推送数据
        while True:
            try:
                msg = await ws.recv()
                data = json.loads(msg)
                
                # Binance ticker event
                # {"e":"24hrTicker", "s":"BTCUSDT", "c":"last", "v":"vol", ...}
                if data.get("e") == "24hrTicker":
                    inst = data["s"]
                    last = data["c"]
                    vol = data["v"] # base asset volume
                    print(f"{inst} 最新价: {last}  24h成交量: {vol}")
                elif "result" in data and data["result"] is None:
                    # Subscription confirmation
                    pass
            except Exception as e:
                print(f"WebSocket 错误: {e}")
                break

def contract_information(symbol: str, client=None) -> dict:
    """
    获取 Binance 永续合约的详细信息
    参数:
        symbol: 交易对名称，格式为 "BTC-USDT"
        client: 未使用，保持接口一致性
    返回:
        合约信息的字典，包含合约的所有详细信息
        如果获取失败，返回空字典 {}
    """
    clean_symbol = symbol.replace("-", "").upper()
    url = f"{BASE_URL}/fapi/v1/exchangeInfo"
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        # 遍历寻找指定 symbol
        for item in data.get("symbols", []):
            if item.get("symbol") == clean_symbol:
                return item
        return {}
    except Exception as e:
        print(f"Error fetching contract info: {e}")
        return {}


def orderbook(symbol: str) -> dict:
    '''
    返回一个静态的订单簿
    格式要求：
    输入：symbol 交易对名称，比如"BTC-USDT" "ETH-USDT" "OKB-USDT"
    输出：一个字典（dictionary）
    {
        "bids":[                  # 10个买单列表（按价格从高到低排序）
            [price:(float), size:(float)],
            [price:(float), size:(float)],
            ...
        ],
        "asks":[                  # 10个卖单列表（按价格从低到高排序）
            [price:(float), size:(float)],
            [price:(float), size:(float)],
            ...
        ]
    }
    注意：
    -------
    - 若无法获取订单簿（比如请求失败），请返回空结构：
        {"bids": [], "asks": []}
    - 此函数应返回 Python 字典对象（dict），不要返回 JSON 字符串。
    '''
    # Binance API requires symbol without hyphens, e.g. BTCUSDT
    clean_symbol = symbol.replace("-", "").upper()
    url = f"{BASE_URL}/fapi/v1/depth"
    params = {"symbol": clean_symbol, "limit": 10}
    
    try:
        resp = requests.get(url, params=params, timeout=5)
        resp.raise_for_status()
        data = resp.json()
        
        # 格式化为统一结构
        bids = [[float(p), float(q)] for p, q in data.get("bids", [])]
        asks = [[float(p), float(q)] for p, q in data.get("asks", [])]
        
        return {
            "bids": bids,
            "asks": asks
        }
    except Exception as e:
        print(f"获取订单簿失败 {symbol}: {e}")
        return {"bids": [], "asks": []}


def get_candlesticks(
    contract: str,
    settle: str = "usdt",
    interval: str = "1m",
    from_time: Optional[int] = None,
    to_time: Optional[int] = None,
    limit: Optional[int] = None,
    timezone: str = "utc0",
    client=None
) -> List[Dict[str, Any]]:
    """
    获取 Binance 合约市场 K 线数据，用于回测

    参数:
        contract: 合约标识，如 "BTCUSDT" 或 "BTC-USDT" (都可)
        settle: 结算货币 (Binance恒为"usdt"，为接口一致性保留)
        interval: K线周期，Binance 支持 "1m", "3m", "5m", "15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d", "3d", "1w", "1M"
        from_time: 起始时间（秒级 UTC 时间戳），可选
        to_time: 结束时间（秒级 UTC 时间戳），可选
        limit: K线数量, 最大 1500，默认 500。若指定, from/to_time 只影响起始
        timezone: 时区 (占位参数)，未实际作用
        client: requests.Session 对象，若为 None 自动创建

    返回:
        List[Dict]: K 线数据列表（按开盘时间升序排列），结构:
        [
            {
                "timestamp": datetime,  # UTC naive datetime
                "exchange": "binance",
                "symbol": str,          # 如 "BTCUSDT"
                "open": float,
                "high": float,
                "low": float,
                "close": float,
                "volume": float,
            },
            ...
        ]

    注意:
        - 若无法获取, 返回空 []
        - timestamp 与 Backtest/data_generator 的约定一致 (UTC naive)
    """
    from datetime import datetime, timezone

    if client is None:
        import requests
        client = requests.Session()
    # 标准化 symbol（移除-, 全大写）
    symbol = contract.replace("-", "").upper()
    url = f"{BASE_URL}/fapi/v1/klines"
    params = {
        "symbol": symbol,
        "interval": interval,
    }
    if from_time is not None:
        params["startTime"] = str(int(from_time) * 1000)  # 秒转毫秒
    if to_time is not None:
        params["endTime"] = str(int(to_time) * 1000)      # 秒转毫秒
    if limit is not None:
        params["limit"] = str(min(1500, int(limit)))
    try:
        resp = client.get(url, params=params, timeout=8)
        resp.raise_for_status()
        arr = resp.json()
        result = []
        for item in arr:
            open_time = int(item[0]) // 1000
            ts = datetime.utcfromtimestamp(open_time)
            result.append({
                "timestamp": ts,
                "exchange": "binance",
                "symbol": symbol,
                "open": float(item[1]),
                "high": float(item[2]),
                "low": float(item[3]),
                "close": float(item[4]),
                "volume": float(item[5]),
            })
        return result
    except Exception as e:
        print(f"获取K线数据失败 {contract}: {e}")
        return []


if __name__ == "__main__":
    print("=== 开始 Binance 模块全功能测试 ===")
    
    # 1. 测试获取交易对
    base_coins = ["BTC", "ETH", "SOL"]
    print(f"\n[1] 测试 get_symbols (Base: {base_coins})...")
    symbols = get_symbols(inst_type="SWAP", base_currencies=base_coins)
    print(f"结果: 获取到 {len(symbols)} 个交易对 -> {symbols}")

    if symbols:
        target_symbol = symbols[0]
        # 模拟带横杠的输入格式 (如 BTC-USDT) 来测试兼容性
        test_input = target_symbol[:-4] + "-" + target_symbol[-4:] if target_symbol.endswith("USDT") else target_symbol
        print(f"选取测试标的: {target_symbol} (输入格式: {test_input})")

        # 2. 测试合约信息获取
        print(f"\n[2] 测试 contract_information...")
        info = contract_information(test_input)
        if info:
            print("获取成功:")
            print(f"   Symbol: {info.get('symbol')}")
            print(f"   Status: {info.get('status')}")
            print(f"   Base Asset: {info.get('baseAsset')}")
            print(f"   Quote Asset: {info.get('quoteAsset')}")
            print(f"   Tick Size: {next((f['tickSize'] for f in info.get('filters', []) if f['filterType'] == 'PRICE_FILTER'), 'N/A')}")
        else:
            print("获取合约信息失败 (返回为空)")

        # 3. 测试 Restful 订单簿
        print(f"\n[3] 测试 orderbook 快照...")
        ob = orderbook(test_input)
        bids = ob.get("bids", [])
        asks = ob.get("asks", [])
        
        print(f"订单簿状态: Bids={len(bids)}, Asks={len(asks)}")
        if len(bids) > 0 and len(asks) > 0:
            best_bid = bids[0]
            best_ask = asks[0]
            spread = best_ask[0] - best_bid[0]
            print(f"数据校验通过:")
            print(f"   Best Bid: {best_bid}")
            print(f"   Best Ask: {best_ask}")
            print(f"   Spread: {spread:.6f}")
        else:
            print("订单簿数据异常 (为空)")

        # 4. 测试 WebSocket 订阅
        ws_symbols = symbols[:2]
        print(f"\n[4] 测试 WebSocket 订阅 (Targets: {ws_symbols})...")
        print("   >>> 将运行 10 秒钟以验证实时数据接收...")
        
        async def run_timed_ws():
            try:
                # 设置 10 秒超时，用于自动结束测试
                await asyncio.wait_for(subscribe_tickers(ws_symbols), timeout=10.0)
            except asyncio.TimeoutError:
                print("\nWebSocket 测试自动结束 (10秒超时达成)")
            except Exception as e:
                print(f"\nWebSocket 测试出错: {e}")

        try:
            asyncio.run(run_timed_ws())
        except KeyboardInterrupt:
            print("用户中断测试。")
    else:
        print("未获取到任何符合条件的交易对，中止测试。")

    print("\n=== 测试结束 ===")
