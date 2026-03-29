'''
arbitrage.py
捕捉"乌龙指"（Fat-Finger）的跨交易所套利策略。

策略逻辑:
1.  **监控阶段 (MONITORING)**:
    - 综合计算多个交易所（如 OKX, Gate, Binance）的市场平均价。
    - 在平均价的上下方（如 ±5%）设定虚拟的买入和卖出挂单价。
    - 每隔一段时间（如 1 分钟）更新一次挂单价。
    - 持续监控各交易所的最新价格是否触及这些虚拟挂单。

2.  **触发与验证**:
    - 当某个交易所A的价格异常波动，触及了我们的买单（价格暴跌）或卖单（价格暴涨）时，触发开仓逻辑。
    - **验证是否为乌龙指**: 立即检查其他交易所（B和C）的价格，看它们是否也出现了同方向的大幅波动。
        - **是乌龙指**: 如果其他交易所价格保持相对稳定，则确认为交易所A的局部异常事件。策略进入持仓阶段。
        - **非乌龙指**: 如果其他交易所也同步大幅波动，则认为是市场整体行情，非套利机会，忽略此次触发。

3.  **持仓阶段 (IN_POSITION)**:
    - **开仓**: 确认是乌龙指后，在价格异常的交易所A执行反向操作（低价买入或高价卖出），建立套利仓位。
    - **监控价格回归**: 持续监控仓位，等待交易所A的价格回归到与其他交易所一致的正常水平。
    - **平仓**: 当价格回归到预设的阈值内时，执行平仓操作，锁定利润。
    - **重置**: 平仓后，策略状态重置为“监控阶段”，等待下一次机会。
'''
import time
from typing import Dict, List, Optional

class FatFingerArbitrage:
    """
    实现捕捉"乌龙指"套利策略的策略类。
    该类维护策略的状态，包括是处于监控阶段还是持仓阶段。
    """
    
    def __init__(self,
                 exchanges: Optional[List[str]] = None,
                 threshold_percent: float = 0.05,
                 revert_threshold_percent: float = 0.005,
                 trade_amount: float = 0.001,
                 update_interval_seconds: int = 60,
                 hedge_exchange: Optional[str] = "binance"):
        """
        初始化策略参数。

        :param exchanges: 参与交易的交易所列表。
        :param threshold_percent: 触发乌龙指检测的价格偏离百分比（例如 0.05 表示 5%）。
        :param revert_threshold_percent: 价格被认为已回归的阈值（例如 0.005 表示 0.5%）。
        :param trade_amount: 单次套利交易的数量。
        :param update_interval_seconds: 更新挂单价格的间隔时间（秒）。
        """
        self.exchanges = exchanges if exchanges else ["okx", "gate", "binance"]
        self.threshold = threshold_percent
        self.revert_threshold = revert_threshold_percent
        self.amount = trade_amount
        self.update_interval = update_interval_seconds
        # 对冲使用的基准交易所（用于在确认乌龙指后做反向单锁利润）
        self.hedge_exchange = hedge_exchange

        # --- 策略状态 ---
        # self.state = "MONITORING"  # 移除全局状态，改为支持多仓位并行
        self.positions: List[Dict] = []  # 改为列表，支持多交易所同时持仓, e.g., [{"exchange": "gate", ...}, ...]
        self.active_orders: Dict = {}  # 模拟的挂单
        self.last_update_time: float = 0

    def run(self, market_data: Dict[str, Dict]) -> List[Dict]:
        """
        策略的主入口函数。

        :param market_data: {exchange_name: bar} 的字典。
        :return: 交易信号列表。
        """
        # 数据有效性检查
        if not all(ex in market_data for ex in self.exchanges):
            return []

        # 1. 始终更新虚拟挂单 (即使有持仓也要更新，保持对市场均价的敏感度)
        self._update_virtual_orders(market_data)

        signals = []

        # 2. 检查已持有的仓位是否需要平仓 (Handle Exits)
        if self.positions:
            exit_signals = self._check_exits(market_data)
            signals.extend(exit_signals)

        # 3. 检查是否有新的开仓机会 (Handle Entries)
        # 即使有持仓，只要还有未持仓的交易所，就继续监视
        if self.active_orders:
            entry_signals = self._check_entries(market_data)
            signals.extend(entry_signals)
        
        return signals

    def _get_current_price(self, data: Dict) -> float:
        """
        从市场数据中提取当前价格。
        兼容 K线数据 (优先取 'close') 和 Orderbook数据 (Calculated Mid Price).
        """
        # 1. 优先尝试 K线数据 / 简单 Ticker
        if "close" in data:
            return float(data["close"])
        
        # 2. 尝试 Orderbook 数据 (假设格式包含 'bids' 和 'asks' 列表)
        # 格式示例: {'bids': [[price, qty], ...], 'asks': [[price, qty], ...]}
        if "bids" in data and "asks" in data:
            bids = data["bids"]
            asks = data["asks"]
            if bids and asks:
                # 取买一和卖一的中间价
                try:
                    bid_price = float(bids[0][0])
                    ask_price = float(asks[0][0])
                    return (bid_price + ask_price) / 2
                except (IndexError, ValueError):
                    pass
                    
        # 3. 尝试 'price' 或 'last' (某些Ticker接口)
        if "price" in data:
            return float(data["price"])
        if "last" in data:
            return float(data["last"])

        return 0.0

    def _update_virtual_orders(self, market_data: Dict[str, Dict]):
        """根据当前市场情况，更新虚拟挂单的价格。"""
        current_time = time.time()
        if current_time - self.last_update_time < self.update_interval:
            return # 未到更新时间

        # 使用 _get_current_price 兼容不同数据格式
        prices = [self._get_current_price(market_data[ex]) for ex in self.exchanges if ex in market_data]
        valid_prices = [p for p in prices if p > 0]
        if not valid_prices:
            return

        avg_price = sum(valid_prices) / len(valid_prices)
        
        self.active_orders["buy_price"] = avg_price * (1 - self.threshold)
        self.active_orders["sell_price"] = avg_price * (1 + self.threshold)
        self.last_update_time = current_time
        # print(f"[{time.strftime('%H:%M:%S')}] 更新虚拟挂单: Buy at {self.active_orders['buy_price']:.2f}, Sell at {self.active_orders['sell_price']:.2f}")

    def _check_entries(self, market_data: Dict[str, Dict]) -> List[Dict]:
        """处理开仓逻辑（原 _handle_monitoring）。"""
        # 注意：虚拟挂单已在 run 中更新

        if not self.active_orders:
            return []

        buy_price_level = self.active_orders["buy_price"]
        sell_price_level = self.active_orders["sell_price"]
        signals = []

        for ex in self.exchanges:
            # 如果该交易所已有持仓，则跳过监视，避免重复开仓或锁仓
            if any(p['exchange'] == ex for p in self.positions):
                continue
            
            price = self._get_current_price(market_data[ex])
            if price <= 0:
                continue
            
            # 检查是否触发低价买入（捕获到多头乌龙指）
            if price < buy_price_level:
                if self._is_fat_finger(ex, "long", market_data):
                    print(f"✅ 发现乌龙指 [做多]! 交易所: {ex}, 价格: {price}")
                    # 1) 在乌龙指交易所开多仓
                    main_position = {"exchange": ex, "side": "long", "price": price, "amount": self.amount}
                    self.positions.append(main_position)
                    signals.append(self._create_signal(ex, "buy", price))

                    # 2) 在对冲交易所做空锁利润
                    hedge_ex = None
                    # 优先使用配置的 hedge_exchange
                    if self.hedge_exchange and self.hedge_exchange in market_data and self.hedge_exchange != ex:
                        hedge_ex = self.hedge_exchange
                    else:
                        # 否则从其他交易所中选一个有价格的
                        for candidate in self.exchanges:
                            if candidate == ex:
                                continue
                            if candidate in market_data:
                                hedge_ex = candidate
                                break
                    if hedge_ex:
                        hedge_price = self._get_current_price(market_data[hedge_ex])
                        if hedge_price > 0:
                            print(f"🔒 对冲 [做空基准]! 交易所: {hedge_ex}, 价格: {hedge_price}")
                            hedge_position = {"exchange": hedge_ex, "side": "short", "price": hedge_price, "amount": self.amount}
                            self.positions.append(hedge_position)
                            signals.append(self._create_signal(hedge_ex, "sell", hedge_price))
            
            # 检查是否触发高价卖出（捕获到空头乌龙指）
            elif price > sell_price_level:
                if self._is_fat_finger(ex, "short", market_data):
                    print(f"✅ 发现乌龙指 [做空]! 交易所: {ex}, 价格: {price}")
                    # 1) 在乌龙指交易所开空仓
                    main_position = {"exchange": ex, "side": "short", "price": price, "amount": self.amount}
                    self.positions.append(main_position)
                    signals.append(self._create_signal(ex, "sell", price))

                    # 2) 在对冲交易所做多锁利润
                    hedge_ex = None
                    if self.hedge_exchange and self.hedge_exchange in market_data and self.hedge_exchange != ex:
                        hedge_ex = self.hedge_exchange
                    else:
                        for candidate in self.exchanges:
                            if candidate == ex:
                                continue
                            if candidate in market_data:
                                hedge_ex = candidate
                                break
                    if hedge_ex:
                        hedge_price = self._get_current_price(market_data[hedge_ex])
                        if hedge_price > 0:
                            print(f"🔒 对冲 [做多基准]! 交易所: {hedge_ex}, 价格: {hedge_price}")
                            hedge_position = {"exchange": hedge_ex, "side": "long", "price": hedge_price, "amount": self.amount}
                            self.positions.append(hedge_position)
                            signals.append(self._create_signal(hedge_ex, "buy", hedge_price))
        
        return signals

    def _is_fat_finger(self, triggered_ex: str, side: str, market_data: Dict[str, Dict]) -> bool:
        """验证这是否是一个真实的乌龙指，而不是市场共识。"""
        other_exchanges = [ex for ex in self.exchanges if ex != triggered_ex]
        
        for other_ex in other_exchanges:
            # 使用 _get_current_price 替换直接访问 "close"
            other_price = self._get_current_price(market_data[other_ex])
            # 如果是做多（价格暴跌），检查其他交易所是否也暴跌
            if side == "long" and other_price < self.active_orders["buy_price"]:
                print(f"❌ 非乌龙指: {other_ex} 价格 {other_price} 也跌破了买入阈值。")
                return False
            # 如果是做空（价格暴涨），检查其他交易所是否也暴涨
            if side == "short" and other_price > self.active_orders["sell_price"]:
                print(f"❌ 非乌龙指: {other_ex} 价格 {other_price} 也突破了卖出阈值。")
                return False
        
        return True

    def _check_exits(self, market_data: Dict[str, Dict]) -> List[Dict]:
        """处理平仓逻辑（原 _handle_in_position），支持多仓位。"""
        signals = []
        
        # 使用副本迭代，因为可能在循环中移除 positions 元素
        for position in list(self.positions):
            pos_ex = position["exchange"]
            pos_side = position["side"]
            
            current_price = self._get_current_price(market_data[pos_ex])
            if current_price <= 0: continue

            # 计算其他“正常”交易所的平均价
            # 注意：这里的“正常”交易所可能包含其他正在持仓的交易所，
            # 这是一个简化的假设：认为只要不是自己，就是参考系。
            # 更严格的逻辑可能需要排除掉所有在 self.positions 里的交易所，但这可能导致参考源不足。
            other_exchanges = [ex for ex in self.exchanges if ex != pos_ex]
            other_prices = [self._get_current_price(market_data[ex]) for ex in other_exchanges]
            valid_other_prices = [p for p in other_prices if p > 0]
            
            if not valid_other_prices:
                continue
                
            normal_price = sum(valid_other_prices) / len(valid_other_prices)

            # 检查价格是否回归
            price_reverted = False
            if pos_side == "long":
                # 如果是多仓（低价买入），等待价格涨回正常范围
                if current_price >= normal_price * (1 - self.revert_threshold):
                    price_reverted = True
            elif pos_side == "short":
                # 如果是空仓（高价卖出），等待价格跌回正常范围
                if current_price <= normal_price * (1 + self.revert_threshold):
                    price_reverted = True

            if price_reverted:
                print(f"📈 价格回归! 在 {pos_ex} 平仓。开仓价: {position['price']}, 平仓价: {current_price}")
                # 生成平仓信号
                close_action = "sell" if pos_side == "long" else "buy"
                signal = self._create_signal(pos_ex, close_action, current_price)
                
                signals.append(signal)
                self.positions.remove(position) # 移除持仓
                
                # 平仓后不需要重置 active_orders，因为 run 循环中每次都会更新
            
        return signals

    def _create_signal(self, exchange: str, action: str, price: float) -> Dict:
        """创建一个标准格式的交易信号。"""
        return {
            "action": action,
            "exchange": exchange,
            "amount": self.amount,
            "price": price,
            "order_type": "market" # 乌龙指机会转瞬即逝，使用市价单确保成交
        }

# --- 回测兼容层 ---

# 创建一个 FatFingerArbitrage 类的单例。
# 这里的参数可以根据回测需求进行调整。
# exchanges 列表将由回测脚本在运行时动态确定，这里暂时留空或使用默认值。
_strategy_instance = FatFingerArbitrage(
    exchanges=["binance", "gate", "okx"], # 示例交易所
    threshold_percent=0.05,
    revert_threshold_percent=0.005,
    trade_amount=0.001,
    update_interval_seconds=60
)

def strategy(market_data: Dict[str, Dict]) -> List[Dict]:
    """
    一个简单的、无状态的函数，作为回测框架和有状态的策略类之间的桥梁。
    
    :param market_data: {exchange_name: bar} 的字典。
    :return: 交易信号列表。
    """
    # 动态更新策略实例所关注的交易所列表，以匹配当前回测数据
    current_exchanges = list(market_data.keys())
    if set(_strategy_instance.exchanges) != set(current_exchanges):
        _strategy_instance.exchanges = current_exchanges
        print(f"策略交易所已更新为: {current_exchanges}")

    return _strategy_instance.run(market_data)
