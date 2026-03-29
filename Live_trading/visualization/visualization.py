#!/usr/bin/env python3
"""
可视化模块入口
提供交易数据的可视化功能
"""

from chart_generator import TradingChartGenerator
import os
import json
from typing import Dict, List, Optional
from pathlib import Path


class TradingVisualization:
    """交易可视化管理器"""
    
    def __init__(self, output_dir: str = "charts"):
        """
        初始化可视化管理器
        
        Args:
            output_dir: 图表输出目录
        """
        self.output_dir = output_dir
        self.chart_generator = TradingChartGenerator(output_dir)
        
        # 创建输出目录
        os.makedirs(output_dir, exist_ok=True)
    
    def generate_all_charts(self, trading_data: Dict) -> Dict[str, str]:
        """
        生成所有图表
        
        Args:
            trading_data: 交易数据字典
            
        Returns:
            图表文件路径字典
        """
        chart_paths = {}
        
        # 生成PnL图表
        if 'pnl_history' in trading_data:
            pnl_chart = self.chart_generator.generate_pnl_chart(
                trading_data['pnl_history'],
                title="交易PnL曲线"
            )
            chart_paths['pnl'] = pnl_chart
        
        # 生成持仓图表
        if 'position_history' in trading_data:
            position_chart = self.chart_generator.generate_position_chart(
                trading_data['position_history'],
                title="持仓变化"
            )
            chart_paths['position'] = position_chart
        
        # 生成交易信号图表
        if 'trade_signals' in trading_data:
            signal_chart = self.chart_generator.generate_signal_chart(
                trading_data['trade_signals'],
                title="交易信号"
            )
            chart_paths['signals'] = signal_chart
        
        # 生成风险图表
        if 'risk_metrics' in trading_data:
            risk_chart = self.chart_generator.generate_risk_chart(
                trading_data['risk_metrics'],
                title="风险指标"
            )
            chart_paths['risk'] = risk_chart
        
        return chart_paths
    
    def generate_dashboard(self, trading_data: Dict, dashboard_name: str = "trading_dashboard") -> str:
        """
        生成交易仪表板
        
        Args:
            trading_data: 交易数据
            dashboard_name: 仪表板名称
            
        Returns:
            仪表板HTML文件路径
        """
        # 生成所有图表
        chart_paths = self.generate_all_charts(trading_data)
        
        # 创建仪表板HTML
        dashboard_html = self._create_dashboard_html(chart_paths, trading_data)
        
        # 保存仪表板
        dashboard_path = os.path.join(self.output_dir, f"{dashboard_name}.html")
        with open(dashboard_path, 'w', encoding='utf-8') as f:
            f.write(dashboard_html)
        
        return dashboard_path
    
    def _create_dashboard_html(self, chart_paths: Dict[str, str], trading_data: Dict) -> str:
        """创建仪表板HTML"""
        
        # 获取模板
        template_dir = os.path.join(os.path.dirname(__file__), 'templates')
        template_path = os.path.join(template_dir, 'dashboard_template.html')
        
        if os.path.exists(template_path):
            with open(template_path, 'r', encoding='utf-8') as f:
                template = f.read()
        else:
            # 默认模板
            template = """
            <!DOCTYPE html>
            <html lang="zh-CN">
            <head>
                <meta charset="UTF-8">
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
                <title>交易仪表板</title>
                <style>
                    body { font-family: Arial, sans-serif; margin: 20px; }
                    .header { text-align: center; margin-bottom: 30px; }
                    .chart-container { margin: 20px 0; border: 1px solid #ddd; padding: 15px; }
                    .chart-title { font-size: 18px; font-weight: bold; margin-bottom: 10px; }
                    .chart-img { max-width: 100%; height: auto; }
                    .metrics { display: flex; flex-wrap: wrap; gap: 20px; margin-bottom: 30px; }
                    .metric-card { border: 1px solid #ddd; padding: 15px; border-radius: 5px; min-width: 200px; }
                    .metric-value { font-size: 24px; font-weight: bold; }
                    .metric-label { color: #666; }
                </style>
            </head>
            <body>
                <div class="header">
                    <h1>交易仪表板</h1>
                    <p>生成时间: {{timestamp}}</p>
                </div>
                
                <div class="metrics">
                    {% for metric in metrics %}
                    <div class="metric-card">
                        <div class="metric-label">{{metric.label}}</div>
                        <div class="metric-value">{{metric.value}}</div>
                    </div>
                    {% endfor %}
                </div>
                
                {% for chart in charts %}
                <div class="chart-container">
                    <div class="chart-title">{{chart.title}}</div>
                    <img src="{{chart.path}}" alt="{{chart.title}}" class="chart-img">
                </div>
                {% endfor %}
            </body>
            </html>
            """
        
        # 准备数据
        from datetime import datetime
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # 提取指标
        metrics = []
        if 'summary' in trading_data:
            summary = trading_data['summary']
            metrics.extend([
                {'label': '总收益', 'value': f"{summary.get('total_pnl', 0):.2f}"},
                {'label': '胜率', 'value': f"{summary.get('win_rate', 0):.1f}%"},
                {'label': '交易次数', 'value': summary.get('total_trades', 0)},
                {'label': '最大回撤', 'value': f"{summary.get('max_drawdown', 0):.2f}%"}
            ])
        
        # 准备图表数据
        charts = []
        for chart_type, chart_path in chart_paths.items():
            if chart_path and os.path.exists(chart_path):
                chart_title = {
                    'pnl': 'PnL曲线',
                    'position': '持仓变化',
                    'signals': '交易信号',
                    'risk': '风险指标'
                }.get(chart_type, chart_type)
                
                charts.append({
                    'title': chart_title,
                    'path': os.path.basename(chart_path)
                })
        
        # 替换模板变量
        html = template
        html = html.replace('{{timestamp}}', timestamp)
        
        # 简单替换（实际应该使用模板引擎）
        import json
        metrics_json = json.dumps(metrics, ensure_ascii=False)
        charts_json = json.dumps(charts, ensure_ascii=False)
        
        # 这里简化处理，实际应该使用Jinja2等模板引擎
        html = html.replace('{% for metric in metrics %}', '')
        html = html.replace('{% endfor %}', '')
        
        return html
    
    def test_visualization(self):
        """测试可视化功能"""
        print("测试可视化功能...")
        
        # 创建测试数据
        test_data = {
            'pnl_history': [
                {'timestamp': '2026-03-08 10:00', 'pnl': 100},
                {'timestamp': '2026-03-08 11:00', 'pnl': 150},
                {'timestamp': '2026-03-08 12:00', 'pnl': 120},
                {'timestamp': '2026-03-08 13:00', 'pnl': 180},
                {'timestamp': '2026-03-08 14:00', 'pnl': 200}
            ],
            'position_history': [
                {'timestamp': '2026-03-08 10:00', 'position': 1},
                {'timestamp': '2026-03-08 11:00', 'position': 0},
                {'timestamp': '2026-03-08 12:00', 'position': -1},
                {'timestamp': '2026-03-08 13:00', 'position': 1},
                {'timestamp': '2026-03-08 14:00', 'position': 0}
            ],
            'summary': {
                'total_pnl': 200,
                'win_rate': 60.5,
                'total_trades': 10,
                'max_drawdown': 15.2
            }
        }
        
        # 生成图表
        chart_paths = self.generate_all_charts(test_data)
        
        print("生成的图表:")
        for chart_type, chart_path in chart_paths.items():
            if chart_path:
                print(f"  {chart_type}: {chart_path}")
        
        # 生成仪表板
        dashboard_path = self.generate_dashboard(test_data, "test_dashboard")
        print(f"仪表板已生成: {dashboard_path}")
        
        return chart_paths


# 全局可视化实例
def get_visualizer(output_dir: str = "charts"):
    """
    获取可视化实例
    
    Args:
        output_dir: 输出目录
    
    Returns:
        TradingVisualization实例
    """
    return TradingVisualization(output_dir)


# 测试代码
if __name__ == "__main__":
    visualizer = get_visualizer()
    visualizer.test_visualization()
    print("可视化测试完成")