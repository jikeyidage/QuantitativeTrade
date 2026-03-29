## 回测系统使用指南（置顶）

本回测系统**使用真实交易所K线数据**作为行情输入，但**撮合/成交在本地模拟**（MockExchange）。
如果你需要实盘交易，请不要启用 MockExchange（见下文“实盘模式”）。

> 你要实现的目标可以理解为：
>
> - 行情/合约信息：尽可能用真实交易所数据
> - 下单/成交/账户：不触达交易所，但接口与实盘一致，便于同一套策略与执行逻辑无缝切换

### 快速开始（推荐）

1. **运行全量测试（含真实交易所K线）**

- 入口文件：项目根目录 [backtest_test.py](../backtest_test.py)
- 执行效果：拉取真实交易所K线 + 完整回测链路测试 + 输出详细状态

2. **仅跑真实K线回测**

- 在 [backtest_test.py](../backtest_test.py) 中启用 `kline_backtest_main()`
- 自动从 binance/gate/okx 拉取 1m K线（按优先级）

3. **运行“可直接改策略”的示例脚本（单交易所 + 多交易所套利）**

- 入口文件：Backtest/script.py
- 内容：
  - 单交易所：真实K线回测闭环（能看到 performance/trades）
  - 多交易所：binance vs gate 对齐 + 套利策略执行 + 价差诊断输出

运行（项目根目录下）：

```bash
python Backtest/script.py
# 或
python -m Backtest.script
```

### 回测系统的“真实”和“模拟”边界

- **真实**：K线数据来自交易所API（binance/gate/okx）
- **模拟**：成交撮合与账户资金由 `MockExchange` 在本地模拟（不会下单到交易所）

### 接口一致性

- 回测模式：`Executor.order_sender.set_mock_exchange(mock)` 后，`Executor` 的下单会走 MockExchange。
- 实盘模式：不设置 mock，则 `Executor` 会调用 `Executor/exchanges/*` 真实下单。
- 策略接口：策略不关心回测/实盘，它只生成 signal（下单指令）。

---

## 1) 回测要怎么跑（最常用）

### A. 直接运行全量测试（推荐）

该测试会：

- 拉取真实交易所 1m K线（binance/gate/okx 按优先级）
- 用真实K线驱动回测主循环（Executor → MockExchange → Portfolio → metrics）
- 打印每个模块的关键状态（下单回执、成交列表、资金/持仓/净值等）

运行：

```bash
python ../backtest_test.py
```

### B. 在你自己的脚本里跑一次回测

最小示例：

```python
from Backtest.data_generator import fetch_ohlcv_from_exchange
from Backtest.runner import run_backtest
from Executor.executor import Executor


def my_strategy(bar: dict) -> dict:
  # 例：看到第一根bar就买一点
  return {"action": "buy", "amount": 0.001, "order_type": "market"}


ohlcv = fetch_ohlcv_from_exchange(exchange="binance", symbol="BTC-USDT", interval="1m", limit=200)
executor = Executor()
result = run_backtest(ohlcv=ohlcv, strategy_func=my_strategy, executor=executor, initial_cash=10_000, exchange_name="binance")

print(result["performance"])
print("num_trades:", len(result["trades"]))
```

---

## 2) 如何调整/编写策略（Strategy）

### 2.1 单交易所策略函数签名

回测主循环会对每根 K 线调用策略：

```python
def strategy(bar: dict) -> dict:
  ...
```

其中 `bar` 是统一OHLCV结构（由 data_generator 输出）：

- `timestamp`: datetime（UTC naive）
- `exchange`: 交易所名（如 "binance"）
- `symbol`: 合约/交易对（如 "BTCUSDT" 或 "BTC_USDT"，取决于数据源）
- `open/high/low/close`: float
- `volume`: float

### 2.2 signal（下单指令）格式

策略返回的 `signal: dict` 会交给 `Executor.execute_signal(...)`：

```python
{
  "action": "buy" | "sell" | "close",
  "amount": float,
  "order_type": "market" | "limit",
  "price": float,        # 仅 limit 必需
}
```

常见注意点：

- 回测里建议优先用 `market`，因为限价是否成交取决于 `high/low`。
- `amount` 建议按资金动态计算：`amount = cash * risk_pct / price`。

### 2.3 策略参数化（方便调参）

推荐写法：用工厂函数返回策略函数，便于传入参数：

```python
def make_strategy(risk_pct: float = 0.1):
  state = {"entered": False}

  def strategy(bar: dict) -> dict:
    if state["entered"]:
      return {}
    state["entered"] = True
    # 示例：固定比例下单（这里只演示，不代表最优）
    return {"action": "buy", "amount": 0.001, "order_type": "market"}

  return strategy

  ---

  ## 2.4 如何在 Backtest/script.py 里“换策略/调参数”

  Backtest/script.py 里主要有两块：

  ### A) 单交易所策略怎么换

  你只要把：

  - `strategy_func=make_simple_demo_strategy()`

  换成你自己的策略函数即可，例如：

  ```python
  from Strategy.my_strategy import make_strategy

  result = run_single_exchange_from_real_kline(
    exchange="binance",
    symbol="BTC-USDT",
    interval="1m",
    limit=500,
    initial_cash=10_000.0,
    strategy_func=make_strategy(risk_pct=0.1),
  )
  ```

  注意：

  - 回测里建议优先用 `market`（避免限价单因为 high/low 没触达导致长期不成交）。
  - `Executor` 里对 `market` 订单不会走 RiskManager（RiskManager 会调用真实交易所账户接口，回测不需要）。

  ### B) 多交易所套利策略怎么换（不改策略代码）

  Backtest/script.py 默认使用现成的多交易所套利策略：

  - [Strategy/arbitrage.py](../Strategy/arbitrage.py) 的 `strategy(market_data)`

  你只需要保持：

  - `strategy_func=arbitrage_strategy`

  即可。

  为什么你可能会看到 `trades_total=0`：

  - 500 根 1m K 线里，价差绝大部分时间都没超过阈值（脚本会打印 `bars_over_threshold`）。
    - 在“不改策略代码”的前提下，你能做的就是：拉更长时间（增大 `limit`）、换更波动的时段、或把对比交易所加入 okx（策略里本身就支持 gate/okx）。
  - 当前 MockExchange 是现货式记账：**不允许无仓卖出**。套利信号里包含 `gate sell` 时，如果 gate 账户没有 BTC，会被拒单。
    - 现货套利：需要库存（或者你在初始化时给每个交易所预置一部分 BTC）。
    - 永续/保证金套利：需要你扩展回测的“做空/保证金/杠杆”模型（目前未实现）。
```

---

## 3) “模拟交易所”模拟（MockExchange / ExecutionSimulator）

### 3.1 定价与撮合规则

当前回测撮合规则（见 [mock_exchange.py](mock_exchange.py) 与 [execution_simulator.py](execution_simulator.py)）：

- 市价单：按当前 bar 的 `close` 成交
- 限价单：
  - buy：当 bar `low <= limit_price` 成交
  - sell：当 bar `high >= limit_price` 成交
- 跨 bar：未成交的限价单会在后续 bar 中继续尝试撮合

### 3.2 资金/持仓约束（更贴近真实）

MockExchange 已增加基础校验：

- buy：现金不足会拒单
- sell：持仓不足会拒单

这意味着：你不能用 1000 USDT 买 1 BTC（会直接返回 `success=False`）。

### 3.3 查询价格

回测中的 `mark_price` 默认取当前 bar 的 `close`（用于记账/净值）：

- `MockExchange.get_mark_price(symbol)`

> 如果你希望更接近实盘（盘口中间价/指数价/最新成交价），需要扩展数据源或引入 orderbook/ticker。

### 3.4 手续费/滑点/冲击成本

当前示例里 `fee=0.0`、无滑点。
要更真实：

- 手续费：在 `Portfolio.on_trade(... fee=...)` 里传入费率
- 滑点：在撮合时对 `exec_price` 做调整（例如 `exec_price *= (1+slippage)`）

---

## 4) 如何使用真实交易所数据（Data_collector → data_generator）

### 4.1 拉取K线（推荐入口）

使用 [data_generator.py](data_generator.py) 的统一入口：

- `fetch_ohlcv_from_exchange(exchange, symbol, interval, start_time, end_time, limit)`

交易所与 symbol 约定：

- binance："BTC-USDT" 或 "BTCUSDT"（内部会标准化）
- gate："BTC_USDT"（下划线）
- okx：示例使用 "BTC-USD"（指数K线接口），按需要替换为你想要的 instId

### 4.2 多交易所时间对齐

`multi_exchange_iterator({exchange: ohlcv_list, ...})` 会对齐时间戳输出：

```python
for aligned in multi_exchange_iterator({"binance": a, "gate": b}):
  # aligned: {"binance": bar, "gate": bar}
  ...
```

---

## 5) 实盘模式（提醒）

回测与实盘的切换点只有一个：是否设置 mock。

- 回测：`set_mock_exchange(mock)`
- 实盘：不要调用 `set_mock_exchange`（或运行前 `clear_mock_exchange()`）

实盘会真实下单，需要你配置交易所API Key，并确保 `Executor/exchanges/*` 的实现可用。

### 回测核心流程

K线（真实） → 策略信号 → Executor（风控/仓位/下单） → MockExchange撮合 → Portfolio记账 → metrics评估

---
