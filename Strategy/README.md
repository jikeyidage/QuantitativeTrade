# Strategy

## 唯一目标

生成如下格式的 `signal` 字典或列表：

### 单交易所模式

```python
signal: Dict  # {"action": "buy/sell/close", "amount": float, "price": float, "order_type": str}
```

### 多交易所模式（跨交易所套利）

```python
signal: Dict  # 单个信号
# 或
signals: List[Dict]  # 多个信号（可同时在多个交易所下单）

# 每个 signal 格式：
{
    "action": "buy/sell/close",
    "exchange": str,  # 交易所名称（如 "gate", "binance"），多交易所模式必须
    "amount": float,
    "price": float,
    "order_type": "limit" | "market"
}
```

其中：
- `action`：下单动作，可选 `"buy"`、`"sell"`、`"close"`
- `exchange`：交易所名称（多交易所模式必须，单交易所模式可选）
- `amount`：下单数量，float 类型
- `price`：下单价格（若是限价单），float 类型
- `order_type`：订单类型，可选 `"limit"` 或 `"market"`，默认值为 `"limit"`

## 策略函数签名

### 单交易所模式

```python
def strategy(bar: Dict) -> Dict:
    """
    参数:
        bar: 单个 K 线数据 {"timestamp", "open", "high", "low", "close", "volume", ...}
    
    返回:
        signal: {"action", "amount", "price", "order_type"}
    """
    pass
```

### 多交易所模式（跨交易所套利）

```python
def strategy(market_data: Dict[str, Dict]) -> Union[Dict, List[Dict]]:
    """
    参数:
        market_data: {exchange_name: bar} 例如 {"gate": {...}, "binance": {...}}
    
    返回:
        - 单个 signal Dict 或
        - List[Dict]（支持同时在多个交易所下单）
        
    示例：
        # 当 gate 价格低于 binance 时，在 gate 买入，在 binance 卖出
        gate_price = market_data["gate"]["close"]
        binance_price = market_data["binance"]["close"]
        if binance_price > gate_price * 1.001:  # 0.1% 价差
            return [
                {"action": "buy", "exchange": "gate", "amount": 0.001, "price": gate_price, "order_type": "market"},
                {"action": "sell", "exchange": "binance", "amount": 0.001, "price": binance_price, "order_type": "market"}
            ]
    """
    pass
```

## 文件形式

一个策略一个python文件，也就是说，我们的套利策略只需要一个python文件，核心函数返回signal即可

为方便后续的多策略形式，每个python文件的核心函数统一命名为 `strategy()`

## 人员分工
柯基