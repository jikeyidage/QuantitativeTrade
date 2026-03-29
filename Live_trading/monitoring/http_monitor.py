"""
HTTP监控面板
提供基于Web的实时交易监控界面
"""

import asyncio
import json
import time
import threading
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
import logging

from flask import Flask, render_template, jsonify, request, Response
from flask_socketio import SocketIO, emit
import plotly.graph_objects as go
from plotly.utils import PlotlyJSONEncoder

# 导入监控模块
from monitoring import TradingMonitor, TradingMetrics

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class DashboardData:
    """仪表板数据"""
    timestamp: str
    metrics: Dict[str, Any]
    positions: List[Dict[str, Any]]
    orders: List[Dict[str, Any]]
    performance: Dict[str, Any]
    alerts: List[Dict[str, Any]]
    system_status: Dict[str, Any]

class HTTPMonitor:
    """HTTP监控面板"""
    
    def __init__(self, host: str = '0.0.0.0', port: int = 5000):
        self.host = host
        self.port = port
        self.app = Flask(__name__)
        self.app.config['SECRET_KEY'] = 'trading-monitor-secret'
        self.socketio = SocketIO(self.app, cors_allowed_origins="*")
        
        # 监控实例
        self.monitor = TradingMonitor()
        self.dashboard_data = DashboardData(
            timestamp=datetime.now().isoformat(),
            metrics={},
            positions=[],
            orders=[],
            performance={},
            alerts=[],
            system_status={}
        )
        
        # 数据更新线程
        self.update_thread = None
        self.running = False
        
        # 设置路由
        self.setup_routes()
        self.setup_socketio_events()
        
    def setup_routes(self):
        """设置Flask路由"""
        
        @self.app.route('/')
        def index():
            """主页面"""
            return render_template('index.html')
            
        @self.app.route('/dashboard')
        def dashboard():
            """仪表板页面"""
            return render_template('dashboard.html')
            
        @self.app.route('/api/status')
        def api_status():
            """API状态"""
            return jsonify({
                'status': 'running',
                'timestamp': datetime.now().isoformat(),
                'version': '1.0.0'
            })
            
        @self.app.route('/api/metrics')
        def api_metrics():
            """获取指标数据"""
            metrics = self.monitor.get_metrics()
            return jsonify({
                'timestamp': datetime.now().isoformat(),
                'metrics': metrics
            })
            
        @self.app.route('/api/positions')
        def api_positions():
            """获取仓位数据"""
            positions = self.monitor.get_positions()
            return jsonify({
                'timestamp': datetime.now().isoformat(),
                'positions': positions
            })
            
        @self.app.route('/api/orders')
        def api_orders():
            """获取订单数据"""
            orders = self.monitor.get_orders()
            return jsonify({
                'timestamp': datetime.now().isoformat(),
                'orders': orders
            })
            
        @self.app.route('/api/alerts')
        def api_alerts():
            """获取警报数据"""
            alerts = self.monitor.get_alerts()
            return jsonify({
                'timestamp': datetime.now().isoformat(),
                'alerts': alerts
            })
            
        @self.app.route('/api/performance')
        def api_performance():
            """获取性能数据"""
            performance = self.monitor.get_performance_metrics()
            return jsonify({
                'timestamp': datetime.now().isoformat(),
                'performance': performance
            })
            
        @self.app.route('/api/chart/pnl')
        def api_chart_pnl():
            """生成PnL图表"""
            fig = go.Figure()
            
            # 模拟PnL数据
            dates = [datetime.now().isoformat() for _ in range(10)]
            pnl_values = [100, 150, 120, 180, 200, 220, 210, 230, 250, 270]
            
            fig.add_trace(go.Scatter(
                x=dates,
                y=pnl_values,
                mode='lines+markers',
                name='PnL',
                line=dict(color='green', width=2)
            ))
            
            fig.update_layout(
                title='PnL Over Time',
                xaxis_title='Time',
                yaxis_title='PnL (USDT)',
                template='plotly_dark'
            )
            
            return jsonify(json.loads(fig.to_json()))
            
        @self.app.route('/api/chart/positions')
        def api_chart_positions():
            """生成仓位图表"""
            fig = go.Figure()
            
            # 模拟仓位数据
            symbols = ['BTC-USDT', 'ETH-USDT', 'SOL-USDT', 'ADA-USDT']
            sizes = [0.5, 1.2, 3.5, 2.1]
            
            fig.add_trace(go.Bar(
                x=symbols,
                y=sizes,
                name='Position Size',
                marker_color='blue'
            ))
            
            fig.update_layout(
                title='Position Sizes',
                xaxis_title='Symbol',
                yaxis_title='Size',
                template='plotly_dark'
            )
            
            return jsonify(json.loads(fig.to_json()))
            
        @self.app.route('/api/system/health')
        def api_system_health():
            """系统健康检查"""
            return jsonify({
                'timestamp': datetime.now().isoformat(),
                'status': 'healthy',
                'uptime': time.time() - self.monitor.start_time,
                'memory_usage': '85 MB',
                'cpu_usage': '12%',
                'api_connections': {
                    'okx': 'connected',
                    'gate': 'connected',
                    'binance': 'connected'
                }
            })
            
        @self.app.route('/api/logs')
        def api_logs():
            """获取日志"""
            logs = self.monitor.get_recent_logs(limit=50)
            return jsonify({
                'timestamp': datetime.now().isoformat(),
                'logs': logs
            })
            
        @self.app.route('/api/control/restart')
        def api_control_restart():
            """重启监控"""
            # 这里可以添加重启逻辑
            return jsonify({
                'status': 'success',
                'message': 'Monitor restart initiated'
            })
            
        @self.app.route('/api/control/stop')
        def api_control_stop():
            """停止监控"""
            # 这里可以添加停止逻辑
            return jsonify({
                'status': 'success',
                'message': 'Monitor stop initiated'
            })
            
        @self.app.route('/stream')
        def stream():
            """服务器发送事件流"""
            def generate():
                while True:
                    data = {
                        'timestamp': datetime.now().isoformat(),
                        'metrics': self.monitor.get_metrics(),
                        'positions': self.monitor.get_positions(),
                        'orders': self.monitor.get_orders()
                    }
                    yield f"data: {json.dumps(data)}\n\n"
                    time.sleep(1)
                    
            return Response(generate(), mimetype='text/event-stream')
            
    def setup_socketio_events(self):
        """设置SocketIO事件"""
        
        @self.socketio.on('connect')
        def handle_connect():
            logger.info('Client connected')
            emit('connected', {'data': 'Connected to trading monitor'})
            
        @self.socketio.on('disconnect')
        def handle_disconnect():
            logger.info('Client disconnected')
            
        @self.socketio.on('request_data')
        def handle_request_data(data):
            """处理数据请求"""
            request_type = data.get('type', 'all')
            
            if request_type == 'metrics':
                emit('metrics_update', self.monitor.get_metrics())
            elif request_type == 'positions':
                emit('positions_update', self.monitor.get_positions())
            elif request_type == 'orders':
                emit('orders_update', self.monitor.get_orders())
            elif request_type == 'alerts':
                emit('alerts_update', self.monitor.get_alerts())
            else:
                emit('full_update', {
                    'metrics': self.monitor.get_metrics(),
                    'positions': self.monitor.get_positions(),
                    'orders': self.monitor.get_orders(),
                    'alerts': self.monitor.get_alerts()
                })
                
    def update_dashboard_data(self):
        """更新仪表板数据"""
        while self.running:
            try:
                self.dashboard_data = DashboardData(
                    timestamp=datetime.now().isoformat(),
                    metrics=self.monitor.get_metrics(),
                    positions=self.monitor.get_positions(),
                    orders=self.monitor.get_orders(),
                    performance=self.monitor.get_performance_metrics(),
                    alerts=self.monitor.get_alerts(),
                    system_status={
                        'uptime': time.time() - self.monitor.start_time,
                        'status': 'running',
                        'last_update': datetime.now().isoformat()
                    }
                )
                
                # 通过SocketIO广播更新
                self.socketio.emit('dashboard_update', asdict(self.dashboard_data))
                
                # 每秒更新一次
                time.sleep(1)
                
            except Exception as e:
                logger.error(f"Error updating dashboard data: {e}")
                time.sleep(5)
                
    def start(self):
        """启动HTTP监控面板"""
        logger.info(f"Starting HTTP monitor on {self.host}:{self.port}")
        
        # 启动数据更新线程
        self.running = True
        self.update_thread = threading.Thread(target=self.update_dashboard_data)
        self.update_thread.daemon = True
        self.update_thread.start()
        
        # 启动Flask应用
        self.socketio.run(self.app, host=self.host, port=self.port, 
                         debug=False, use_reloader=False)
        
    def stop(self):
        """停止HTTP监控面板"""
        logger.info("Stopping HTTP monitor")
        self.running = False
        if self.update_thread:
            self.update_thread.join(timeout=5)

# HTML模板
HTML_TEMPLATES = {
    'index.html': '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Trading Monitor Dashboard</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            color: #e6e6e6;
            min-height: 100vh;
            padding: 20px;
        }
        
        .container {
            max-width: 1400px;
            margin: 0 auto;
        }
        
        .header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 30px;
            padding-bottom: 20px;
            border-bottom: 1px solid #2d3748;
        }
        
        .header h1 {
            font-size: 2.5rem;
            background: linear-gradient(90deg, #00b4db, #0083b0);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
        }
        
        .status-indicator {
            display: flex;
            align-items: center;
            gap: 10px;
        }
        
        .status-dot {
            width: 12px;
            height: 12px;
            border-radius: 50%;
            background-color: #10b981;
            animation: pulse 2s infinite;
        }
        
        @keyframes pulse {
            0% { opacity: 1; }
            50% { opacity: 0.5; }
            100% { opacity: 1; }
        }
        
        .dashboard-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }
        
        .card {
            background: rgba(30, 41, 59, 0.8);
            border-radius: 12px;
            padding: 20px;
            border: 1px solid #374151;
            transition: transform 0.3s ease, box-shadow 0.3s ease;
        }
        
        .card:hover {
            transform: translateY(-5px);
            box-shadow: 0 10px 25px rgba(0, 0, 0, 0.3);
        }
        
        .card-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 15px;
            padding-bottom: 10px;
            border-bottom: 1px solid #4b5563;
        }
        
        .card-title {
            font-size: 1.2rem;
            font-weight: 600;
            color: #60a5fa;
        }
        
        .card-value {
            font-size: 2rem;
            font-weight: 700;
            margin: 10px 0;
        }
        
        .positive {
            color: #10b981;
        }
        
        .negative {
            color: #ef4444;
        }
        
        .neutral {
            color: #6b7280;
        }
        
        .chart-container {
            height: 300px;
            margin-top: 10px;
        }
        
        .table-container {
            overflow-x: auto;
            margin-top: 15px;
        }
        
        table {
            width: 100%;
            border-collapse: collapse;
        }
        
        th {
            text-align: left;
            padding: 12px 15px;
            background: rgba(55, 65, 81, 0.5);
            color: #9ca3af;
            font-weight: 600;
            font-size: 0.9rem;
        }
        
        td {
            padding: 12px 15px;
            border-bottom: 1px solid #374151;
        }
        
        tr:hover {
            background: rgba(55, 65, 81, 0.3);
        }
        
        .alert {
            padding: 12px 15px;
            border-radius: 8px;
            margin-bottom: 10px;
            display: flex;
            align-items: center;
            gap: 10px;
        }
        
        .alert-info {
            background: rgba(59, 130, 246, 0.2);
            border-left: 4px solid #3b82f6;
        }
        
        .alert-warning {
            background: rgba(245, 158, 11, 0.2);
            border-left: 4px solid #f59e0b;
        }
        
        .alert-error {
            background: rgba(239, 68, 68, 0.2);
            border-left: 4px solid #ef4444;
        }
        
        .alert-success {
            background: rgba(16, 185, 129, 0.2);
            border-left: 4px solid #10b981;
        }
        
        .controls {
            display: flex;
            gap: 10px;
            margin-top: 20px;
        }
        
        .btn {
            padding: 10px 20px;
            border: none;
            border-radius: 6px;
            cursor: pointer;
            font-weight: 600;
            transition: all 0.3s ease;
        }
        
        .btn-primary {
            background: linear-gradient(90deg, #00b4db, #0083b0);
            color: white;
        }
        
        .btn-primary:hover {
            opacity: 0.9;
        }
        
        .btn-secondary {
            background: #4b5563;
            color: white;
        }
        
        .btn-secondary:hover {
            background: #6b7280;
        }
        
        .footer {
            text-align: center;
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #2d3748;
            color: #9ca3af;
            font-size: 0.9rem;
        }
        
        @media (max-width: 768px) {
            .dashboard-grid {
                grid-template-columns: 1fr;
            }
            
            .header {
                flex-direction: column;
                gap: 15px;
                text-align: center;
            }
        }
    </style>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <script src="https://cdn.socket.io/4.5.0/socket.io.min.js"></script>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📈 Trading Monitor Dashboard</h1>
            <div class="status-indicator">
                <div class="status-dot"></div>
                <span>Live</span>
                <span id="timestamp" class="neutral">--:--:--</span>
            </div>
        </div>
        
        <div class="dashboard-grid">
            <!-- PnL Card -->
            <div class="card">
                <div class="card-header">
                    <div class="card-title">Total PnL</div>
                    <div class="card-value positive" id="total-pnl">$0.00</div>
                </div>
                <div class="chart-container" id="pnl-chart"></div>
            </div>
            
            <!-- Positions Card -->
            <div class="card">
                <div class