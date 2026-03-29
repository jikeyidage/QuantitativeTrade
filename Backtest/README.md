## Backtest 回测子系统设计

本回测子系统的目标：**完全复用 Executor 的逻辑，通过 MockExchange 替换真实交易所，确保回测和实盘的逻辑完全一致**。

### 核心设计理念

- **完全复用 Executor**：RiskManager、PositionManager、OrderManager 等所有逻辑都在回测中复用
- **MockExchange 适配器**：实现和真实交易所相同的接口，内部使用 ExecutionSimulator 和 Portfolio 模拟交易
- **无缝切换**：通过修改 `Executor/order_sender.py`，可以在回测和实盘模式间无缝切换

### 整体流程

1. **历史数据**：从本地 CSV / Data_collector 导出的原始数据中生成统一格式的 OHLCV 列表
2. **策略信号**：沿用 `Strategy` 中的接口，策略函数接收行情，返回 `signal: Dict`
3. **Executor 执行**：通过 Executor 执行信号，Executor 内部会调用 RiskManager、PositionManager 等进行风险检查和仓位管理
4. **模拟交易所**：MockExchange 模拟真实交易所，根据历史 K 线价格撮合订单
5. **组合记账**：Portfolio 根据成交更新现金和持仓，并记录每个时间步的净值
6. **绩效评估**：metrics 模块根据净值序列计算总收益、最大回撤、夏普比率等

### 目录与核心文件

- `data_generator.py`

  - 负责：加载 / 生成历史数据，统一成 OHLCV 列表
  - 关键函数：
    - `load_ohlcv_from_csv(...) -> List[Dict]`：从 CSV 读取历史 K 线（需按你的实际数据格式实现）
    - `load_from_datacollector_format(...) -> List[Dict]`：预留与 `Data_collector` 输出对接的转换函数
    - `ohlcv_iterator(ohlcv_list, start_time, end_time)`：将 K 线列表按时间顺序迭代
    - `multi_exchange_iterator(ohlcv_dict)`：多交易所数据时间对齐迭代器
- `mock_exchange.py`

  - 负责：模拟交易所适配器，实现和真实交易所相同的接口
  - 核心类：`MockExchange`
    - 实现与 `Executor/exchanges/*` 相同的函数签名：
      - `place_limit_order(symbol, side, amount, price) -> Dict`
      - `place_market_order(symbol, side, amount) -> Dict`
      - `cancel_order(symbol, order_id) -> Dict`
      - `get_order_status(symbol, order_id) -> Dict`
      - `get_open_orders(symbol) -> List[Dict]`
      - `get_account_info() -> Dict`
      - `get_positions(symbol) -> List[Dict]`
    - 内部使用 `ExecutionSimulator` 和 `Portfolio` 来模拟交易
- `execution_simulator.py`

  - 负责：模拟撮合（本地"虚拟交易所"）
  - 核心类：`ExecutionSimulator`（被 MockExchange 内部使用）
- `portfolio.py`

  - 负责：回测期间的**现金 + 仓位 + 净值**记账
  - 核心类：`Portfolio`（被 MockExchange 内部使用）
- `metrics.py`

  - 负责：根据 `Portfolio.history` 计算绩效指标
  - 关键函数：
    - `compute_returns(equity_series)`：从净值序列计算每期收益率
    - `max_drawdown(equity_series)`：最大回撤（比例）
    - `sharpe_ratio(returns, risk_free, periods_per_year)`：夏普比率
    - `summarize_performance(history)`：综合输出 `{initial_equity, final_equity, total_return, max_drawdown, sharpe_ratio}`
- `runner.py`

  - 负责：回测主控制器，完全复用 Executor 的逻辑
  - 核心函数：
    - `run_backtest(ohlcv, strategy_func, executor, initial_cash=10000, exchange_name="backtest")`
      - 输入：
        - `ohlcv`: 历史 K 线数据（List[Dict]）
        - `strategy_func`: 策略函数
        - `executor`: Executor 实例（复用风控/仓位/订单管理等逻辑）
        - `exchange_name`: 用于标识交易所名称（日志/回执用）
      - 流程：
        1. 创建 MockExchange 和 Executor
        2. 对每个 bar，调用策略得到 signal
        3. 通过 Executor 执行 signal（Executor 内部会进行风险检查、仓位管理等）
        4. MockExchange 模拟撮合，更新 Portfolio
        5. 记录资产快照
      - 输出：
        - `{"performance": {...}, "history": [...], "trades": [...] }`

### 和现有模块的关系

- **Data_collector**：

  - 负责实盘 / 历史原始数据采集
  - 回测端通过 `data_generator.load_from_datacollector_format` 把这些原始数据转成 OHLCV 标准格式
- **Strategy**：

  - 策略函数接收行情数据，返回 `signal: Dict`
  - 单交易所模式：`strategy(bar: Dict) -> Dict`
  - 多交易所模式：`strategy(market_data: Dict[str, Dict]) -> Union[Dict, List[Dict]]`
  - 策略函数可以直接接入回测 `run_backtest`，也可以给实盘 Executor 使用
- **Executor**：

  - 完全复用 Executor 的所有逻辑（RiskManager、PositionManager、OrderManager 等）
  - 通过修改 `Executor/order_sender.py` 支持模拟交易所，实现回测和实盘的无缝切换

### 使用方式

#### 1. 回测/实盘切换（已内置）

本项目已在 `Executor/order_sender.py` 内置回测切换：

- 回测：由 `Backtest.runner.run_backtest(...)` 内部创建 `MockExchange` 并调用 `set_mock_exchange(mock)`
- 实盘：不要设置 mock（或运行前 `clear_mock_exchange()`）

你通常不需要再手动修改 `order_sender.py`。

#### 2. 准备历史数据

两种方式：

- **推荐：直接拉取交易所K线**：用 [data_generator.py](data_generator.py) 的 `fetch_ohlcv_from_exchange(...)`
- **离线：本地CSV**：用 `load_ohlcv_from_csv(...)`

#### 3. 运行回测（单交易所）

```python
from Backtest.data_generator import fetch_ohlcv_from_exchange
from Backtest.runner import run_backtest
from Executor.executor import Executor


def strategy(bar: dict) -> dict:
  # 示例：仅演示信号格式
  return {}


ohlcv = fetch_ohlcv_from_exchange(exchange="binance", symbol="BTC-USDT", interval="1m", limit=200)
executor = Executor()
result = run_backtest(ohlcv=ohlcv, strategy_func=strategy, executor=executor, initial_cash=10000, exchange_name="binance")

# 输出结果
print(f"总收益率: {result['performance'].get('total_return', 0):.2%}")
print(f"最大回撤: {result['performance'].get('max_drawdown', 0):.2%}")
print(f"夏普比率: {result['performance'].get('sharpe_ratio', 0):.2f}")
```

#### 4. 多交易所套利回测

目前 `Backtest.runner.run_backtest(...)` 以**单交易所 bar** 为主。

多交易所套利策略（如 [Strategy/arbitrage.py](../Strategy/arbitrage.py)）需要输入：

- `{exchange_name: bar}`（同一时间点对齐后的多交易所 bar）

你可以用 `multi_exchange_iterator(...)` 做对齐，然后在循环里调用策略与 Executor。

示例（伪代码/模板，按你实际的“多交易所下单路由”扩展）：

```python
from Backtest.data_generator import fetch_ohlcv_from_exchange, multi_exchange_iterator
from Executor.executor import Executor
from Strategy.arbitrage import strategy as arb_strategy


binance = fetch_ohlcv_from_exchange("binance", "BTC-USDT", interval="1m", limit=500)
gate = fetch_ohlcv_from_exchange("gate", "BTC_USDT", interval="1m", limit=500)

executor = Executor()

for aligned in multi_exchange_iterator({"binance": binance, "gate": gate}):
  # aligned: {"binance": bar, "gate": bar}
  signals = arb_strategy(aligned)  # List[Dict]
  for sig in signals:
    # TODO: 这里需要你定义“该信号下到哪个交易所的 mock”
    # 当前项目的单 MockExchange 设计更偏向单交易所；
    # 多交易所建议：每个交易所各自一个 MockExchange，并在 order_sender 做按 exchange 路由。
    pass
```

如果你希望我把多交易所回测也做成和单交易所一样的 `run_backtest_multi(...)` 统一入口，并补齐“按 exchange 路由到不同 MockExchange”的设计，我可以继续实现。

### 关键优势

1. **逻辑一致性**：回测和实盘使用完全相同的 Executor 逻辑，避免回测通过但实盘出问题
2. **风险控制**：RiskManager 的所有风控逻辑在回测中完全生效
3. **仓位管理**：PositionManager 的仓位管理逻辑在回测中完全复用
4. **易于维护**：只需要修改 `order_sender.py` 一个文件，其他逻辑无需改动

> 说明：当前仓库已内置 mock 切换，你通常不需要再改 `order_sender.py`。

### 人员分工

王子 ymh
