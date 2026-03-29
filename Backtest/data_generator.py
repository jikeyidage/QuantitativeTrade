"""
历史数据生成与加载模块

目标：
- 为回测提供统一格式的 K 线 / Tick / OrderBook 历史数据
- 支持从本地 CSV/JSON 加载数据
- 预留从 Data_collector 导出的数据转换接口
"""
from typing import Iterator, Dict, List, Optional, Any
import datetime as dt
import csv
import os

def _parse_timestamp(x) -> dt.datetime:
    """
    支持：
    - int/float/数字字符串：秒/毫秒时间戳
    - ISO字符串：2025-01-01 00:00:00 / 2025-01-01T00:00:00 / 带Z
    返回：UTC naive datetime（避免与 naive start_time/end_time 比较时报错）
    """
    if x is None:
        raise ValueError("timestamp is None")

    # 数字时间戳
    if isinstance(x, (int, float)):
        ts = float(x)
        # 粗略判断毫秒
        if ts > 1e12:
            ts /= 1000.0
        return dt.datetime.utcfromtimestamp(ts)

    s = str(x).strip()
    if s == "":
        raise ValueError("timestamp is empty")

    # 纯数字字符串
    if s.isdigit():
        ts = float(s)
        if ts > 1e12:
            ts /= 1000.0
        return dt.datetime.utcfromtimestamp(ts)

    # ISO / 常见日期格式
    s2 = s.replace("Z", "+00:00")
    try:
        # Python 3.11+ 支持很多格式；带+00:00会变成 aware
        t = dt.datetime.fromisoformat(s2)
        # 统一转 naive UTC
        if t.tzinfo is not None:
            t = t.astimezone(dt.timezone.utc).replace(tzinfo=None)
        return t
    except Exception:
        # 再试几个常见格式
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                return dt.datetime.strptime(s, fmt)
            except Exception:
                pass
        raise ValueError(f"unsupported timestamp format: {s}")


def load_ohlcv_from_csv(
    path: str,
    symbol: str,
    exchange: str,
    time_col: str = "timestamp",
    open_col: str = "open",
    high_col: str = "high",
    low_col: str = "low",
    close_col: str = "close",
    volume_col: str = "volume",
) -> List[Dict]:
    """
    从 CSV 文件加载 OHLCV 数据，返回列表形式。

    CSV 至少需要包含：timestamp/open/high/low/close
    volume 可选（没有就置 0）
    """
    out: List[Dict] = []

    with open(path, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            raise ValueError("CSV 没有表头（fieldnames is None）")

        for i, row in enumerate(reader, start=1):
            try:
                ts = _parse_timestamp(row.get(time_col))
                o = float(row[open_col])
                h = float(row[high_col])
                l = float(row[low_col])
                c = float(row[close_col])

                v_raw = row.get(volume_col)
                v = float(v_raw) if (v_raw is not None and str(v_raw).strip() != "") else 0.0

                out.append(
                    {
                        "timestamp": ts,
                        "exchange": exchange,
                        "symbol": symbol,
                        "open": o,
                        "high": h,
                        "low": l,
                        "close": c,
                        "volume": v,
                    }
                )
            except Exception as e:
                raise ValueError(f"解析CSV第 {i} 行失败: {e}. row={row}") from e

    out.sort(key=lambda x: x["timestamp"])
    return out


def ohlcv_iterator(
    ohlcv_list: List[Dict],
    start_time: Optional[dt.datetime] = None,
    end_time: Optional[dt.datetime] = None,
) -> Iterator[Dict]:
    """
    将 OHLCV 列表转为迭代器，按时间顺序依次产出 K 线。

    用于回测主循环：每次迭代对应一个时间步。
    """
    for bar in ohlcv_list:
        ts = bar.get("timestamp")
        if ts is None:
            continue
        if start_time is not None and ts < start_time:
            continue
        if end_time is not None and ts > end_time:
            break
        yield bar


def multi_exchange_iterator(
    ohlcv_dict: Dict[str, List[Dict]],
    start_time: Optional[dt.datetime] = None,
    end_time: Optional[dt.datetime] = None,
) -> Iterator[Dict[str, Dict]]:
    """
    多交易所数据时间对齐迭代器。
    
    参数:
        ohlcv_dict: {exchange_name: [bar1, bar2, ...]} 多个交易所的 OHLCV 数据
        start_time: 开始时间
        end_time: 结束时间
    
    返回:
        每次迭代返回 {exchange_name: bar}，所有交易所的数据对齐到同一时间点
    """
    # 收集所有时间戳并排序
    all_timestamps = set()
    for exchange, bars in ohlcv_dict.items():
        for bar in bars:
            ts = bar.get("timestamp")
            if ts:
                all_timestamps.add(ts)
    
    sorted_timestamps = sorted(all_timestamps)
    
    # 为每个交易所建立时间索引
    exchange_indexes = {}
    for exchange, bars in ohlcv_dict.items():
        exchange_indexes[exchange] = {bar.get("timestamp"): bar for bar in bars if bar.get("timestamp")}
    
    # 按时间顺序迭代，对齐数据
    for ts in sorted_timestamps:
        if start_time is not None and ts < start_time:
            continue
        if end_time is not None and ts > end_time:
            break
        
        aligned_data = {}
        for exchange in ohlcv_dict.keys():
            # 找到该交易所最接近的时间点数据（如果精确匹配不存在，使用前一个）
            if ts in exchange_indexes[exchange]:
                aligned_data[exchange] = exchange_indexes[exchange][ts]
            else:
                # 找前一个时间点的数据
                prev_ts = None
                for prev in sorted_timestamps:
                    if prev < ts and prev in exchange_indexes[exchange]:
                        prev_ts = prev
                    elif prev >= ts:
                        break
                if prev_ts:
                    aligned_data[exchange] = exchange_indexes[exchange][prev_ts]
        
        if aligned_data:
            yield aligned_data


def load_from_datacollector_format(
    raw_path: str,
    symbol: str,
    exchange: str,
) -> List[Dict]:
    """
    预留：将 Data_collector 导出的历史数据转换为统一 OHLCV 格式。

    后续可以在这里解析你实际存的 JSON / OrderBook / Tick 数据，然后聚合成 K 线。
    """
    raise NotImplementedError("load_from_datacollector_format 需要根据 Data_collector 的实际输出实现")


def _to_timestamp_seconds(t: Optional[dt.datetime]) -> Optional[int]:
    """
    将 datetime 转为秒级 UTC 时间戳（int）。
    若传入 None，返回 None。
    """
    if t is None:
        return None
    if t.tzinfo is not None:
        t = t.astimezone(dt.timezone.utc).replace(tzinfo=None)
    return int(t.timestamp())


def fetch_ohlcv_from_exchange(
    exchange: str,
    symbol: str,
    interval: str = "1m",
    start_time: Optional[dt.datetime] = None,
    end_time: Optional[dt.datetime] = None,
    limit: Optional[int] = None,
    client: Any = None,
) -> List[Dict[str, Any]]:
    """
    从 Data_collector 的交易所模块获取 K 线数据（统一格式）。

    参数:
        exchange: "binance" | "gate" | "okx"
        symbol: 交易对名称
        interval: K线周期（按各交易所支持的周期）
        start_time/end_time: datetime (UTC naive 或 aware)
        limit: 最大K线数量（交易所限制不同）
        client: requests.Session（可选）

    返回:
        统一格式的 OHLCV 列表（timestamp 为 UTC naive datetime）
    """
    ex = exchange.lower().strip()
    from_time = _to_timestamp_seconds(start_time)
    to_time = _to_timestamp_seconds(end_time)

    if ex == "binance":
        from Data_collector.exchanges.binance_orderbook import get_candlesticks as _get_klines
        contract = symbol.replace("_", "-")
        return _get_klines(
            contract=contract,
            interval=interval,
            from_time=from_time,
            to_time=to_time,
            limit=limit,
            client=client,
        )

    if ex == "gate":
        from Data_collector.exchanges.gate_orderbook import get_candlesticks as _get_klines
        contract = symbol.replace("-", "_")
        return _get_klines(
            contract=contract,
            interval=interval,
            from_time=from_time,
            to_time=to_time,
            limit=limit,
            client=client,
        )

    if ex == "okx":
        from Data_collector.exchanges.okx_orderbook import get_candlesticks as _get_klines
        contract = symbol.replace("_", "-")

        return _get_klines(
            contract=contract,
            interval=interval,
            from_time=from_time,
            to_time=to_time,
            limit=None,   # 可以不传
        )

    raise ValueError(f"unsupported exchange: {exchange}")


def fetch_multi_exchange_ohlcv(
    exchange_symbols: Dict[str, str],
    interval: str = "1m",
    start_time: Optional[dt.datetime] = None,
    end_time: Optional[dt.datetime] = None,
    limit: Optional[int] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    """
    批量拉取多个交易所的 K 线数据，返回 {exchange: ohlcv_list}。
    """
    result: Dict[str, List[Dict[str, Any]]] = {}
    for ex, sym in exchange_symbols.items():
        result[ex] = fetch_ohlcv_from_exchange(
            exchange=ex,
            symbol=sym,
            interval=interval,
            start_time=start_time,
            end_time=end_time,
            limit=limit,
        )
    return result

def save_multi_exchange_ohlcv_to_csv(
    ohlcv_dict: Dict[str, List[Dict[str, Any]]],
    base_dir: str = "data",
) -> None:
    """
    将多个交易所的 OHLCV 数据保存为 CSV 文件。

    每个交易所生成一个文件：
        data/{exchange}_{symbol}_{interval}.csv
    """

    os.makedirs(base_dir, exist_ok=True)

    for exchange, bars in ohlcv_dict.items():
        if not bars:
            print(f"[WARN] {exchange} 没有数据，跳过")
            continue

        symbol = bars[0]["symbol"]
        interval = bars[0].get("interval", "unknown")

        filename = f"{exchange}_{symbol}_1m.csv"
        path = os.path.join(base_dir, filename)

        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "timestamp",
                    "exchange",
                    "symbol",
                    "open",
                    "high",
                    "low",
                    "close",
                    "volume",
                ],
            )
            writer.writeheader()

            for bar in bars:
                row = bar.copy()

                # datetime 转字符串（否则CSV不好看）
                if isinstance(row["timestamp"], dt.datetime):
                    row["timestamp"] = row["timestamp"].strftime(
                        "%Y-%m-%d %H:%M:%S"
                    )

                writer.writerow(row)

        print(f"[OK] 已保存 {exchange} 数据到 {path}")    

if __name__ == "__main__":
    import datetime as dt

    print("=== 开始拉取多交易所K线数据 ===")

    exchange_symbols = {
        "binance": "BTCUSDT",
        "okx": "BTC-USDT",
        "gate": "BTC_USDT",
    }

    start_time = dt.datetime(2026, 3, 1, tzinfo=dt.timezone.utc)
    end_time   = dt.datetime(2026, 3, 3, tzinfo=dt.timezone.utc)

    interval = "1m"

    data = fetch_multi_exchange_ohlcv(
        exchange_symbols=exchange_symbols,
        interval=interval,
        start_time=start_time,
        end_time=end_time,
        limit=1000,
    )

    save_multi_exchange_ohlcv_to_csv(data)

    print("=== 数据拉取并保存完成 ===")