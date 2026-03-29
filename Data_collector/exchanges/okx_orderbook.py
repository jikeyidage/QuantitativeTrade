import json
import asyncio
import requests
import websockets
from typing import List, Dict, Optional, Any
from datetime import datetime, timezone as dt_timezone
from typing import List, Dict, Optional, Any


BASE_URL = "https://www.okx.com"
WS_URL = "wss://ws.okx.com:8443/ws/v5/public"


# === 获取交易对 ===
def get_symbols(inst_type: str = "SWAP",
                base_currencies: list[str] | None = None,
                quote_currency: str | None = "USDT") -> dict:
    """
    获取 OKX 的交易对 symbol 映射
    返回格式：
        {
            "BTC-USDT": "BTC-USDT-SWAP",
            "ETH-USDT": "ETH-USDT-SWAP"
        }
    """
    url = f"{BASE_URL}/api/v5/public/instruments?instType={inst_type}"
    resp = requests.get(url)
    data = resp.json()

    if data.get("code") != "0":
        raise Exception(f"Error fetching symbols: {data}")

    instruments = data["data"]

    if base_currencies:
        instruments = [
            i for i in instruments
            if i["instId"].split("-")[0] in base_currencies
            and i["instId"].split("-")[1] == quote_currency
        ]

    mapping = {}
    for i in instruments:
        okx_symbol = i["instId"]
        base, quote = okx_symbol.split("-")[0], okx_symbol.split("-")[1]
        std_symbol = f"{base}-{quote}"
        mapping[std_symbol] = okx_symbol

    return mapping


# === 获取合约信息 ===
def contract_information(symbol: str, client=None) -> dict:
    """
    获取 OKX 永续合约的详细信息
    参数:
        symbol: 交易对名称，格式为 "BTC-USDT"
        client: 未使用，保持接口一致性
    返回:
        合约信息的字典，包含合约的所有详细信息
        如果获取失败，返回空字典 {}
    """
    try:
        # 1. 获取所有永续合约
        url = f"{BASE_URL}/api/v5/public/instruments?instType=SWAP"
        resp = requests.get(url, timeout=5)
        data = resp.json()

        if data.get("code") != "0":
            print(f"❌ 获取合约信息失败: {data}")
            return {}

        instruments = data.get("data", [])

        # 2. 构造 OKX 的 instId
        # 标准 symbol: BTC-USDT → BTC-USDT-SWAP
        okx_inst_id = f"{symbol}-SWAP"

        # 3. 查找对应合约
        for inst in instruments:
            if inst.get("instId") == okx_inst_id:
                return inst  # ✅ 原样返回，不做任何裁剪

        # 4. 未找到
        print(f"⚠️ 未找到合约信息: {symbol}")
        return {}

    except Exception as e:
        print(f"⚠️ 请求合约信息时发生错误: {e}")
        return {}



# === 获取订单簿 ===
def orderbook(symbol: str) -> dict:
    """
    返回一个静态订单簿（自动完成 symbol 映射）
    输入: "BTC-USDT"
    输出: {
        "bids": [[price, size], ...],
        "asks": [[price, size], ...]
    }
    """
    # Step 1: 建立映射（缓存静态变量以避免多次请求）
    if not hasattr(orderbook, "_symbol_map"):
        try:
            print("🔄 初始化交易对映射中...")
            orderbook._symbol_map = get_symbols(inst_type="SWAP")
            print("✅ 交易对映射完成")
        except Exception as e:
            print(f"❌ 获取 symbol 映射失败: {e}")
            return {"bids": [], "asks": []}

    symbol_map = orderbook._symbol_map
    okx_symbol = symbol_map.get(symbol, symbol)

    # Step 2: 获取订单簿快照
    url = f"{BASE_URL}/api/v5/market/books?instId={okx_symbol}&sz=10"
    try:
        resp = requests.get(url, timeout=5)
        data = resp.json()
        if data.get("code") != "0":
            print(f"❌ 获取订单簿失败: {data}")
            return {"bids": [], "asks": []}

        book = data["data"][0]
        bids = [[float(p), float(s)] for p, s, *_ in book["bids"][:10]]
        asks = [[float(p), float(s)] for p, s, *_ in book["asks"][:10]]

        return {"bids": bids, "asks": asks}

    except Exception as e:
        print(f"⚠️ 请求订单簿时发生错误: {e}")
        return {"bids": [], "asks": []}


# === WebSocket 实时行情 ===
async def subscribe_tickers(symbol_map: dict):
    async with websockets.connect(WS_URL) as ws:
        params = [{"channel": "tickers", "instId": v} for v in symbol_map.values()]
        sub_msg = {"op": "subscribe", "args": params}
        await ws.send(json.dumps(sub_msg))
        print(f"✅ 已订阅: {list(symbol_map.keys())}")

        while True:
            msg = await ws.recv()
            data = json.loads(msg)
            if "data" in data:
                for item in data["data"]:
                    inst = item["instId"]
                    std_symbol = next((k for k, v in symbol_map.items() if v == inst), inst)
                    last = item["last"]
                    vol = item["vol24h"]
                    print(f"{std_symbol} 最新价: {last}  24h成交量: {vol}")



def get_candlesticks(
    contract: str,
    interval: str = "1m",
    from_time: Optional[int] = None,   # 秒级时间戳
    to_time: Optional[int] = None,     # 秒级时间戳
    limit: Optional[int] = None,
    client=None
) -> List[Dict[str, Any]]:
    """
    获取 OKX K线数据并确保全局升序排列。
    使用 'after' 参数向过去回溯，通过头部拼接保持时间连续性。
    """
    if client is None:
        client = requests.Session()

    url = "https://www.okx.com/api/v5/market/history-candles"
    MAX_PER_REQUEST = 100
    all_data = []

    # === 1. 初始化游标与参数 ===
    if limit is not None and from_time is None and to_time is None:
        # 模式A：拉取最近 N 根
        remaining = limit
        current_after_ms = None
        start_ms = None
    elif from_time is not None and to_time is not None:
        # 模式B：指定时间区间
        remaining = 999999  # 区间模式由时间戳控制跳出
        current_after_ms = (to_time * 1000) + 1  # +1是为了包含to_time那一毫秒
        start_ms = from_time * 1000
    else:
        # 默认模式：拉取最近 100 根
        return get_candlesticks(contract, interval, limit=100, client=client)

    # === 2. 分页拉取循环 ===
    while remaining > 0:
        batch_size = min(MAX_PER_REQUEST, remaining)
        params = {
            "instId": contract,
            "bar": interval,
            "limit": str(batch_size)
        }
        if current_after_ms:
            params["after"] = str(current_after_ms)

        try:
            resp = client.get(url, params=params, timeout=10)
            res_json = resp.json()
            if res_json.get("code") != "0":
                print(f"❌ API报错: {res_json.get('msg')}")
                break
            
            raw = res_json.get("data", []) # OKX返回格式：[最新, ..., 最旧]
            if not raw:
                break

            # === 3. 逆序转换批次 (从 [新->旧] 变为 [旧->新]) ===
            batch = []
            # 使用 range 逆向遍历 raw 列表
            for i in range(len(raw) - 1, -1, -1):
                item = raw[i]
                ts_ms = int(item[0])
                
                # 时间区间模式：剔除早于 start_ms 的数据
                if start_ms and ts_ms < start_ms:
                    continue
                
                # 剔除晚于 to_time 的数据 (如果因为 current_after_ms + 1 导致多出数据)
                if to_time and ts_ms > (to_time * 1000):
                    continue

                ts = datetime.fromtimestamp(ts_ms / 1000, tz=dt_timezone.utc).replace(tzinfo=None)
                batch.append({
                    "timestamp": ts,
                    "exchange": "okx",
                    "symbol": contract,
                    "open": float(item[1]),
                    "high": float(item[2]),
                    "low": float(item[3]),
                    "close": float(item[4]),
                    "volume": float(item[5]),
                })

            # === 4. 头部拼接 ===
            # 因为我们是往过去拉取，新生成的 batch 在时间轴上更靠前
            if batch:
                all_data = batch + all_data
            
            # 更新游标（使用本批次最旧的一根时间戳）
            oldest_ts_ms = int(raw[-1][0])
            current_after_ms = oldest_ts_ms
            remaining -= len(batch)

            # 停止条件：如果本批次已经触及或早于 start_ms
            if start_ms and oldest_ts_ms <= start_ms:
                break
                
        except Exception as e:
            print(f"⚠️ 请求发生异常: {e}")
            break

    # === 5. 结果裁剪 ===
    # 对于 limit 模式，由于分页可能导致多取，最后做一次精确裁剪
    if limit:
        return all_data[-limit:]
    return all_data   


# === 测试 ===
if __name__ == "__main__":
    import csv
    import os
    import time
    from datetime import datetime, timedelta

    print("=== 测试 get_candlesticks (time 模式) ===")

    contract = "BTC-USDT-SWAP"
    interval = "1m"
    start_dt = datetime(2026, 3, 1, 0, 0, 0)
    end_dt   = datetime(2026, 3, 2, 0, 0, 0)

    # 转换成秒级时间戳
    from_time = int(start_dt.timestamp())
    to_time   = int(end_dt.timestamp())

    limit = 1000
    print(f"时间区间: {datetime.fromtimestamp(from_time)} -> {datetime.fromtimestamp(to_time)}")

    # ========= 调用 time 模式 =========
    klines = get_candlesticks(
        contract=contract,
        interval=interval,
        from_time=from_time,
        to_time=to_time
    )

    if not klines:
        print("❌ 未获取到K线数据")
        exit()

    print(f"✅ 获取到 {len(klines)} 条K线数据")

    # ========= 保存 =========
    project_root = os.getcwd()
    data_dir = os.path.join(project_root, "Data")
    os.makedirs(data_dir, exist_ok=True)

    filename = f"okx_{contract}_{interval}_time.csv"
    filepath = os.path.join(data_dir, filename)

    with open(filepath, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)

        writer.writerow([
            "timestamp",
            "exchange",
            "symbol",
            "open",
            "high",
            "low",
            "close",
            "volume"
        ])

        for row in klines:
            writer.writerow([
                row["timestamp"],
                row["exchange"],
                row["symbol"],
                row["open"],
                row["high"],
                row["low"],
                row["close"],
                row["volume"]
            ])
    # ========= 保存 =========
    project_root = os.getcwd()
    data_dir = os.path.join(project_root, "Data")
    os.makedirs(data_dir, exist_ok=True)

    filename = f"okx_{contract}_{interval}_time.csv"
    filepath = os.path.join(data_dir, filename)

    with open(filepath, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)

        writer.writerow([
            "timestamp",
            "exchange",
            "symbol",
            "open",
            "high",
            "low",
            "close",
            "volume"
        ])

        for row in klines:
            writer.writerow([
                row["timestamp"],
                row["exchange"],
                row["symbol"],
                row["open"],
                row["high"],
                row["low"],
                row["close"],
                row["volume"]
            ])
    print(f"📁 已保存到: {filepath}")

    # 打印前5条
    print("\n前5条K线预览:")
    for row in klines[:5]:
        print(row)

    # 打印最后5条
    print("\n最后5条K线预览:")
    for row in klines[-5:]:
        print(row)