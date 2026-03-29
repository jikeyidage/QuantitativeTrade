"""
简化版HTTP监控面板
提供基于Web的实时交易监控界面
"""

import json
import time
import threading
from datetime import datetime
from typing import Dict, List, Any
from http.server import HTTPServer, BaseHTTPRequestHandler
import socketserver

# 导入监控模块
from monitoring import TradingMonitor

class TradingHTTPHandler(BaseHTTPRequestHandler):
    """HTTP请求处理器"""
    
    monitor = TradingMonitor()
    
    def do_GET(self):
        """处理GET请求"""
        if self.path == '/':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            self.wfile.write(self.get_index_html().encode())
            
        elif self.path == '/api/metrics':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            metrics = self.monitor.get_metrics()
            response = {
                'timestamp': datetime.now().isoformat(),
                'metrics': metrics
            }
            self.wfile.write(json.dumps(response).encode())
            
        elif self.path == '/api/positions':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            positions = self.monitor.get_positions()
            response = {
                'timestamp': datetime.now().isoformat(),
                'positions': positions
            }
            self.wfile.write(json.dumps(response).encode())
            
        elif self.path == '/api/orders':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            orders = self.monitor.get_orders()
            response = {
                'timestamp': datetime.now().isoformat(),
                'orders': orders
            }
            self.wfile.write(json.dumps(response).encode())
            
        elif self.path == '/api/alerts':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            alerts = self.monitor.get_alerts()
            response = {
                'timestamp': datetime.now().isoformat(),
                'alerts': alerts
            }
            self.wfile.write(json.dumps(response).encode())
            
        elif self.path == '/api/status':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            response = {
                'status': 'running',
                'timestamp': datetime.now().isoformat(),
                'version': '1.0.0',
                'uptime': time.time() - self.monitor.start_time
            }
            self.wfile.write(json.dumps(response).encode())
            
        elif self.path == '/api/dashboard':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            response = {
                'timestamp': datetime.now().isoformat(),
                'metrics': self.monitor.get_metrics(),
                'positions': self.monitor.get_positions(),
                'orders': self.monitor.get_orders(),
                'alerts': self.monitor.get_alerts(),
                'performance': self.monitor.get_performance_metrics(),
                'system_status': {
                    'uptime': time.time() - self.monitor.start_time,
                    'status': 'running',
                    'last_update': datetime.now().isoformat()
                }
            }
            self.wfile.write(json.dumps(response).encode())
            
        elif self.path == '/stream':
            self.send_response(200)
            self.send_header('Content-type', 'text/event-stream')
            self.send_header('Cache-Control', 'no-cache')
            self.send_header('Connection', 'keep-alive')
            self.end_headers()
            
            # 发送初始数据
            data = {
                'timestamp': datetime.now().isoformat(),
                'metrics': self.monitor.get_metrics(),
                'positions': self.monitor.get_positions(),
                'orders': self.monitor.get_orders()
            }
            self.wfile.write(f"data: {json.dumps(data)}\n\n".encode())
            self.wfile.flush()
            
        else:
            self.send_response(404)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            self.wfile.write(b'404 Not Found')
            
    def get_index_html(self):
        """生成HTML页面"""
        return """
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
            max-width: 1200px;
            margin: 0 auto;
        }
        
        .header {
            text-align: center;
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
            margin-bottom: 10px;
        }
        
        .status-indicator {
            display: inline-flex;
            align-items: center;
            gap: 10px;
            padding: 8px 16px;
            background: rgba(16, 185, 129, 0.2);
            border-radius: 20px;
            border: 1px solid #10b981;
        }
        
        .status-dot {
            width: 10px;
            height: 10px;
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
            font-size: 1.8rem;
            font-weight: 700;
        }
        
        .positive {
            color: #10b981;
        }
        
        .negative {
            color: #ef4444;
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
            padding: 10px;
            background: rgba(55, 65, 81, 0.5);
            color: #9ca3af;
            font-weight: 600;
            font-size: 0.9rem;
        }
        
        td {
            padding: 10px;
            border-bottom: 1px solid #374151;
        }
        
        .alert {
            padding: 10px;
            border-radius: 6px;
            margin-bottom: 8px;
            background: rgba(59, 130, 246, 0.2);
            border-left: 4px solid #3b82f6;
        }
        
        .controls {
            display: flex;
            gap: 10px;
            justify-content: center;
            margin-top: 20px;
        }
        
        .btn {
            padding: 10px 20px;
            border: none;
            border-radius: 6px;
            cursor: pointer;
            font-weight: 600;
            background: linear-gradient(90deg, #00b4db, #0083b0);
            color: white;
        }
        
        .btn:hover {
            opacity: 0.9;
        }
        
        .footer {
            text-align: center;
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #2d3748;
            color: #9ca3af;
            font-size: 0.9rem;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📈 Trading Monitor Dashboard</h1>
            <div class="status-indicator">
                <div class="status-dot"></div>
                <span>Live Monitoring</span>
                <span id="timestamp">--:--:--</span>
            </div>
        </div>
        
        <div class="dashboard-grid">
            <div class="card">
                <div class="card-header">
                    <div class="card-title">Total PnL</div>
                    <div class="card-value positive" id="total-pnl">$0.00</div>
                </div>
                <div>Realized + Unrealized Profit & Loss</div>
            </div>
            
            <div class="card">
                <div class="card-header">
                    <div class="card-title">Active Positions</div>
                    <div class="card-value" id="positions-count">0</div>
                </div>
                <div class="table-container">
                    <table>
                        <thead>
                            <tr>
                                <th>Symbol</th>
                                <th>Size</th>
                                <th>PnL</th>
                            </tr>
                        </thead>
                        <tbody id="positions-body">
                            <tr><td colspan="3" style="text-align: center;">No positions</td></tr>
                        </tbody>
                    </table>
                </div>
            </div>
            
            <div class="card">
                <div class="card-header">
                    <div class="card-title">Active Orders</div>
                    <div class="card-value" id="orders-count">0</div>
                </div>
                <div class="table-container">
                    <table>
                        <thead>
                            <tr>
                                <th>Symbol</th>
                                <th>Side</th>
                                <th>Status</th>
                            </tr>
                        </thead>
                        <tbody id="orders-body">
                            <tr><td colspan="3" style="text-align: center;">No orders</td></tr>
                        </tbody>
                    </table>
                </div>
            </div>
            
            <div class="card">
                <div class="card-header">
                    <div class="card-title">System Status</div>
                </div>
                <div>
                    <div>Uptime: <span id="uptime">0s</span></div>
                    <div>Last Update: <span id="last-update">--:--:--</span></div>
                    <div>API Status: <span id="api-status" class="positive">Connected</span></div>
                </div>
            </div>
        </div>
        
        <div class="controls">
            <button class="btn" onclick="refreshData()">Refresh Data</button>
            <button class="btn" onclick="startStream()">Start Live Stream</button>
        </div>
        
        <div class="footer">
            <p>Trading Monitor Dashboard v1.0.0 | Real-time monitoring system</p>
        </div>
    </div>
    
    <script>
        // Update timestamp
        function updateTimestamp() {
            const now = new Date();
            document.getElementById('timestamp').textContent = now.toLocaleTimeString();
        }
        
        // Format currency
        function formatCurrency(value) {
            return '$' + parseFloat(value).toFixed(2);
        }
        
        // Format uptime
        function formatUptime(seconds) {
            const hours = Math.floor(seconds / 3600);
            const minutes = Math.floor((seconds % 3600) / 60);
            const secs = Math.floor(seconds % 60);
            
            if (hours > 0) {
                return `${hours}h ${minutes}m ${secs}s`;
            } else if (minutes > 0) {
                return `${minutes}m ${secs}s`;
            } else {
                return `${secs}s`;
            }
        }
        
        // Fetch and update dashboard data
        async function refreshData() {
            try {
                const response = await fetch('/api/dashboard');
                const data = await response.json();
                updateDashboard(data);
            } catch (error) {
                console.error('Error fetching data:', error);
            }
        }
        
        // Update dashboard with data
        function updateDashboard(data) {
            // Update metrics
            if (data.metrics) {
                document.getElementById('total-pnl').textContent = 
                    formatCurrency(data.metrics.total_pnl || 0);
                document.getElementById('positions-count').textContent = 
                    data.metrics.active_positions || 0;
                document.getElementById('orders-count').textContent = 
                    data.metrics.active_orders || 0;
            }
            
            // Update positions table
            if (data.positions && Array.isArray(data.positions) && data.positions.length > 0) {
                const positionsBody = document.getElementById('positions-body');
                positionsBody.innerHTML = '';
                
                data.positions.forEach(position => {
                    const row = document.createElement('tr');
                    const pnlClass = (position.pnl || 0) >= 0 ? 'positive' : 'negative';
                    
                    row.innerHTML = `
                        <td>${position.symbol || 'N/A'}</td>
                        <td>${position.size || '0'}</td>
                        <td class="${pnlClass}">${formatCurrency(position.pnl || 0)}</td>
                    `;
                    positionsBody.appendChild(row);
                });
            }
            
            // Update orders table
            if (data.orders && Array.isArray(data.orders) && data.orders.length > 0) {
                const ordersBody = document.getElementById('orders-body');
                ordersBody.innerHTML = '';
                
                data.orders.forEach(order => {
                    const row = document.createElement('tr');
                    const sideClass = order.side === 'buy' ? 'positive' : 'negative';
                    
                    row.innerHTML = `
                        <td>${order.symbol || 'N/A'}</td>
                        <td class="${sideClass}">${order.side || 'N/A'}</td>
                        <td>${order.status || 'pending'}</td>
                    `;
                    ordersBody.appendChild(row);
                });
            }
            
            // Update system status
            if (data.system_status) {
                document.getElementById('uptime').textContent = 
                    formatUptime(data.system_status.uptime || 0);
                document.getElementById('last-update').textContent = 
                    new Date(data.system_status.last_update).toLocaleTimeString();
            }
            
            updateTimestamp();
        }
        
        // Start server-sent events stream
        function startStream() {
            const eventSource = new EventSource('/stream');
            
            eventSource.onmessage = function(event) {
                const data = JSON.parse(event.data);
                updateDashboard(data);
            };
            
            eventSource.onerror = function(error) {
                console.error('EventSource failed:', error);
                eventSource.close();
            };
            
            alert('Live stream started! Data will update automatically.');
        }
        
        // Initial load
        document.addEventListener('DOMContentLoaded', function() {
            updateTimestamp();
            refreshData();
            
            // Update timestamp every second
            setInterval(updateTimestamp, 1000);
            
            // Auto-refresh every 10 seconds
            setInterval(refreshData, 10000);
        });
    </script>
</body>
</html>
        """
        
    def log_message(self, format, *args):
        """重写日志方法，减少输出"""
        pass

class SimpleHTTPMonitor:
    """简化版HTTP监控面板"""
    
    def __init__(self, host: str = '0.0.0.0', port: int = 8080):
        self.host = host
        self.port = port
        self.server = None
        
    def start(self):
        """启动HTTP服务器"""
        print(f"Starting HTTP monitor on http://{self.host}:{self.port}")
        print("Press Ctrl+C to stop")
        
        try:
            self.server = HTTPServer((self.host, self.port), TradingHTTPHandler)
            self.server.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down HTTP monitor...")
        except Exception as e:
            print(f"Error starting HTTP monitor: {e}")
            
    def stop(self):
        """停止HTTP服务器"""
        if self.server:
            self.server.shutdown()
            print("HTTP monitor stopped")

def main():
    """主函数"""
    monitor = SimpleHTTPMonitor(host='0.0.0.0', port=8080)
    
    try:
        monitor.start()
    except KeyboardInterrupt:
        monitor.stop()

if __name__ == "__main__":
    main()