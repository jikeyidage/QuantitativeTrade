"""
图表生成模块
生成交易相关的图表和可视化
"""

import os
import json
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime
from typing import Dict, List, Optional
from pathlib import Path
import numpy as np

class TradingChartGenerator:
    """交易图表生成器"""
    
    def __init__(self, output_dir: str = "charts"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        
    def generate_pnl_chart(self, pnl_data: List[Dict], title: str = "PnL曲线") -> str:
        """生成PnL图表"""
        if not pnl_data:
            return "无PnL数据"
            
        try:
            # 提取数据
            timestamps = []
            pnl_values = []
            
            for data in pnl_data:
                if 'timestamp' in data and 'pnl' in data:
                    try:
                        ts = datetime.fromisoformat(data['timestamp'])
                        timestamps.append(ts)
                        pnl_values.append(float(data['pnl']))
                    except (ValueError, TypeError):
                        continue
                        
            if not timestamps:
                return "有效数据不足"
                
            # 创建图表
            fig, ax = plt.subplots(figsize=(12, 6))
            
            # 计算累计PnL
            cumulative_pnl = np.cumsum(pnl_values)
            
            # 绘制曲线
            ax.plot(timestamps, cumulative_pnl, 'b-', linewidth=2, label='累计PnL')
            
            # 标记正负区域
            ax.fill_between(timestamps, 0, cumulative_pnl, 
                           where=cumulative_pnl >= 0, 
                           color='green', alpha=0.3, label='盈利')
            ax.fill_between(timestamps, 0, cumulative_pnl,
                           where=cumulative_pnl < 0,
                           color='red', alpha=0.3, label='亏损')
            
            # 设置标题和标签
            ax.set_title(title, fontsize=14, fontweight='bold')
            ax.set_xlabel('时间', fontsize=12)
            ax.set_ylabel('累计PnL (USDT)', fontsize=12)
            ax.grid(True, alpha=0.3)
            ax.legend()
            
            # 格式化x轴时间
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d %H:%M'))
            ax.xaxis.set_major_locator(mdates.AutoDateLocator())
            fig.autofmt_xdate()
            
            # 保存图表
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"pnl_chart_{timestamp}.png"
            filepath = os.path.join(self.output_dir, filename)
            plt.tight_layout()
            plt.savefig(filepath, dpi=150)
            plt.close()
            
            return filepath
            
        except Exception as e:
            return f"生成PnL图表失败: {str(e)}"
            
    def generate_trade_distribution(self, trades_data: List[Dict], title: str = "交易分布") -> str:
        """生成交易分布图表"""
        if not trades_data:
            return "无交易数据"
            
        try:
            # 按交易所统计
            exchange_counts = {}
            side_counts = {'buy': 0, 'sell': 0}
            
            for trade in trades_data:
                # 交易所统计
                exchange = trade.get('exchange', 'unknown')
                exchange_counts[exchange] = exchange_counts.get(exchange, 0) + 1
                
                # 买卖方向统计
                side = trade.get('side', '').lower()
                if side in ['buy', 'sell']:
                    side_counts[side] += 1
                    
            # 创建子图
            fig, axes = plt.subplots(1, 2, figsize=(14, 6))
            
            # 交易所分布饼图
            if exchange_counts:
                ax1 = axes[0]
                labels = list(exchange_counts.keys())
                sizes = list(exchange_counts.values())
                colors = plt.cm.Set3(np.linspace(0, 1, len(labels)))
                
                ax1.pie(sizes, labels=labels, colors=colors, autopct='%1.1f%%',
                       startangle=90, shadow=True)
                ax1.set_title('交易所分布', fontsize=12, fontweight='bold')
                ax1.axis('equal')
                
            # 买卖方向柱状图
            if any(side_counts.values()):
                ax2 = axes[1]
                sides = list(side_counts.keys())
                counts = [side_counts[s] for s in sides]
                colors = ['green' if s == 'buy' else 'red' for s in sides]
                
                bars = ax2.bar(sides, counts, color=colors, alpha=0.7)
                ax2.set_title('买卖方向分布', fontsize=12, fontweight='bold')
                ax2.set_ylabel('交易次数')
                ax2.set_xlabel('方向')
                
                # 添加数值标签
                for bar, count in zip(bars, counts):
                    height = bar.get_height()
                    ax2.text(bar.get_x() + bar.get_width()/2., height,
                            f'{count}', ha='center', va='bottom')
                    
            # 设置总标题
            fig.suptitle(title, fontsize=14, fontweight='bold')
            plt.tight_layout()
            
            # 保存图表
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"trade_distribution_{timestamp}.png"
            filepath = os.path.join(self.output_dir, filename)
            plt.savefig(filepath, dpi=150)
            plt.close()
            
            return filepath
            
        except Exception as e:
            return f"生成交易分布图表失败: {str(e)}"
            
    def generate_price_spread_chart(self, spread_data: List[Dict], title: str = "价差监控") -> str:
        """生成价差监控图表"""
        if not spread_data:
            return "无价差数据"
            
        try:
            # 提取数据
            timestamps = []
            spreads = []
            exchanges = []
            
            for data in spread_data:
                if 'timestamp' in data and 'spread' in data and 'exchange' in data:
                    try:
                        ts = datetime.fromisoformat(data['timestamp'])
                        timestamps.append(ts)
                        spreads.append(float(data['spread']))
                        exchanges.append(data['exchange'])
                    except (ValueError, TypeError):
                        continue
                        
            if not timestamps:
                return "有效数据不足"
                
            # 创建图表
            fig, ax = plt.subplots(figsize=(12, 6))
            
            # 按交易所分组
            unique_exchanges = list(set(exchanges))
            colors = plt.cm.tab10(np.linspace(0, 1, len(unique_exchanges)))
            
            for i, exchange in enumerate(unique_exchanges):
                # 筛选该交易所的数据
                ex_timestamps = []
                ex_spreads = []
                
                for ts, spread, ex in zip(timestamps, spreads, exchanges):
                    if ex == exchange:
                        ex_timestamps.append(ts)
                        ex_spreads.append(spread)
                        
                if ex_timestamps:
                    ax.plot(ex_timestamps, ex_spreads, 'o-', 
                           color=colors[i], label=exchange, alpha=0.7)
                    
            # 设置标题和标签
            ax.set_title(title, fontsize=14, fontweight='bold')
            ax.set_xlabel('时间', fontsize=12)
            ax.set_ylabel('价差 (%)', fontsize=12)
            ax.grid(True, alpha=0.3)
            ax.legend()
            
            # 添加水平参考线
            ax.axhline(y=0.1, color='red', linestyle='--', alpha=0.5, label='0.1% 阈值')
            ax.axhline(y=0.05, color='orange', linestyle='--', alpha=0.5, label='0.05% 阈值')
            
            # 格式化x轴时间
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
            ax.xaxis.set_major_locator(mdates.AutoDateLocator())
            fig.autofmt_xdate()
            
            # 保存图表
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"spread_chart_{timestamp}.png"
            filepath = os.path.join(self.output_dir, filename)
            plt.tight_layout()
            plt.savefig(filepath, dpi=150)
            plt.close()
            
            return filepath
            
        except Exception as e:
            return f"生成价差图表失败: {str(e)}"
            
    def generate_daily_report(self, log_dir: str = "logs") -> str:
        """生成日报表"""
        try:
            # 读取当天的日志文件
            today = datetime.now().strftime("%Y%m%d")
            trades_file = os.path.join(log_dir, f"trades_{today}.json")
            orders_file = os.path.join(log_dir, f"orders_{today}.json")
            
            trades_data = []
            orders_data = []
            
            # 读取交易数据
            if os.path.exists(trades_file):
                with open(trades_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        try:
                            trades_data.append(json.loads(line.strip()))
                        except json.JSONDecodeError:
                            continue
                            
            # 读取订单数据
            if os.path.exists(orders_file):
                with open(orders_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        try:
                            orders_data.append(json.loads(line.strip()))
                        except json.JSONDecodeError:
                            continue
                            
            # 生成多个图表
            charts = []
            
            # 1. 交易分布图
            if trades_data:
                chart1 = self.generate_trade_distribution(trades_data, "今日交易分布")
                if chart1 and not chart1.startswith("生成"):
                    charts.append(chart1)
                    
            # 2. 价差图（如果有价差数据）
            # 这里需要从其他来源获取价差数据
            
            # 3. 创建汇总报告
            report_file = os.path.join(self.output_dir, f"daily_report_{today}.txt")
            
            with open(report_file, 'w', encoding='utf-8') as f:
                f.write(f"交易日报表 - {datetime.now().strftime('%Y-%m-%d')}\n")
                f.write("="*50 + "\n\n")
                
                f.write("📊 交易统计:\n")
                f.write(f"  总交易次数: {len(trades_data)}\n")
                f.write(f"  总订单次数: {len(orders_data)}\n")
                
                # 按交易所统计
                exchange_stats = {}
                for trade in trades_data:
                    exchange = trade.get('exchange', 'unknown')
                    exchange_stats[exchange] = exchange_stats.get(exchange, 0) + 1
                    
                if exchange_stats:
                    f.write("\n📈 交易所分布:\n")
                    for exchange, count in exchange_stats.items():
                        f.write(f"  {exchange}: {count} 次\n")
                        
                # 计算总交易量
                total_volume = sum(float(trade.get('amount', 0)) for trade in trades_data)
                f.write(f"\n💰 总交易量: {total_volume:.6f} BTC\n")
                
                # 计算平均价格
                prices = [float(trade.get('price', 0)) for trade in trades_data if trade.get('price')]
                if prices:
                    avg_price = sum(prices) / len(prices)
                    f.write(f"📈 平均价格: ${avg_price:.2f}\n")
                    
                f.write(f"\n📋 生成的图表:\n")
                for chart in charts:
                    f.write(f"  {os.path.basename(chart)}\n")
                    
                f.write("\n" + "="*50 + "\n")
                f.write("报告生成时间: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S") + "\n")
                
            return report_file
            
        except Exception as e:
            return f"生成日报表失败: {str(e)}"

# 全局图表生成器实例
chart_generator = TradingChartGenerator()

if __name__ == "__main__":
    # 测试图表生成
    print("测试图表生成...")
    
    # 测试数据
    test_pnl_data = [
        {"timestamp": "2024-01-01T10:00:00", "pnl": 10.5},
        {"timestamp": "2024-01-01T10:30:00", "pnl": -5.2},
        {"timestamp": "2024-01-01T11:00:00", "pnl": 8.3},
        {"timestamp": "2024-01-01T11:30:00", "pnl": 12.1},
    ]
    
    test_trades_data = [
        {"exchange": "binance", "side": "buy", "amount": 0.001, "price": 50000},
        {"exchange": "gate", "side": "sell", "amount": 0.001, "price": 50100},
        {"exchange": "okx", "side": "buy", "amount": 0.002, "price": 49900},
        {"exchange": "binance", "side": "sell", "amount": 0.001, "price": 50200},
    ]
    
    # 生成图表
    pnl_chart = chart_generator.generate_pnl_chart(test_pnl_data)
    print(f"PnL图表: {pnl_chart}")
    
    trade_chart = chart_generator.generate_trade_distribution(test_trades_data)
    print(f"交易分布图表: {trade_chart}")
    
    # 生成日报表
    report = chart_generator.generate_daily_report()
    print(f"日报表: {report}")