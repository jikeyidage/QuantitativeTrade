# 增强版实盘交易系统

## 概述

本系统在原实盘交易系统的基础上，增加了完整的监控、日志记录和可视化功能，解决了原系统"黑盒运行"的问题。

## 主要改进

### 1. 增强的日志系统
- 结构化日志记录（信号、订单、成交、错误）
- 按日期自动分割日志文件
- JSON格式存储便于分析
- 实时控制台输出

### 2. 实时监控面板
- 终端状态显示
- HTTP监控接口（端口8080）
- TUI图形界面监控
- 实时统计信息

### 3. 可视化图表
- PnL曲线图
- 交易分布图
- 价差监控图
- 自动日报表生成

### 4. 错误处理和报警
- 结构化错误记录
- 错误计数和阈值报警
- API异常捕获
- 网络错误处理

## 文件结构

```
QuantitativeTrade/
├── live_trading_enhanced.py      # 增强版主程序
├── monitoring.py                 # 监控系统核心
├── tui_monitor.py               # TUI监控界面
├── chart_generator.py           # 图表生成模块
├── start_trading.sh             # 启动脚本
├── monitoring_config.yaml       # 配置文件
├── logs/                        # 日志目录（自动创建）
│   ├── trading_YYYYMMDD.log     # 文本日志
│   ├── trades_YYYYMMDD.json     # 成交记录
│   └── orders_YYYYMMDD.json     # 订单记录
└── charts/                      # 图表目录（自动创建）
    ├── pnl_chart_*.png          # PnL图表
    ├── trade_distribution_*.png # 交易分布图
    └── daily_report_*.txt       # 日报表
```

## 快速开始

### 方法1：使用启动脚本（推荐）

```bash
# 添加执行权限
chmod +x start_trading.sh

# 运行启动脚本
./start_trading.sh
```

然后选择监控模式：
- 1: 基础模式 - 仅日志记录
- 2: 增强模式 - 日志 + 终端监控
- 3: 完整模式 - 日志 + 终端监控 + HTTP监控
- 4: TUI模式 - 终端图形界面监控
- 5: 仅生成日报表

### 方法2：直接运行

```bash
# 基础运行
python3 live_trading_enhanced.py

# 启用HTTP监控
python3 -c "from monitoring import monitoring_system; monitoring_system.start()" &
python3 live_trading_enhanced.py

# 仅运行TUI监控
python3 tui_monitor.py
```

## 监控功能详解

### 1. 日志系统
- **信号日志**: 记录所有策略生成的交易信号
- **订单日志**: 记录订单提交、状态变化
- **成交日志**: 记录实际成交详情
- **错误日志**: 记录所有异常和错误
- **市场数据日志**: 可选记录市场行情数据

### 2. HTTP监控接口
访问 `http://localhost:8080/status` 获取JSON格式的实时状态：

```json
{
  "timestamp": "2024-01-01T10:00:00",
  "signals_count": 15,
  "orders_count": 10,
  "trades_count": 8,
  "recent_signals": [...],
  "recent_orders": [...],
  "recent_trades": [...]
}
```

### 3. TUI监控界面
终端图形界面，实时显示：
- 统计信息
- 最近信号
- 最近订单
- 最近成交
- 错误计数

### 4. 图表功能
- **自动生成**: 交易结束后自动生成图表
- **手动生成**: 随时运行图表生成脚本
- **日报表**: 每日自动生成交易总结

## 配置说明

编辑 `monitoring_config.yaml` 文件调整设置：

```yaml
# 日志级别
logging:
  level: "INFO"  # DEBUG, INFO, WARNING, ERROR

# 监控设置
monitoring:
  enable_http: true
  http_port: 8080
  
# 报警阈值
alerts:
  error_threshold: 10
```

## 集成到现有系统

### 方式1：替换主文件
```python
# 将原来的 live_trading.py 替换为：
from monitoring import logger

# 在关键位置添加日志
logger.log_signal(exchange, symbol, action, amount, price)
logger.log_order(exchange, symbol, order_id, side, amount, price, status)
logger.log_error(exchange, symbol, error_type, error_message)
```

### 方式2：逐步集成
1. 先运行监控系统测试
2. 逐步添加日志记录点
3. 启用HTTP监控
4. 添加图表生成

## 故障排除

### 常见问题

1. **HTTP监控无法访问**
   - 检查端口8080是否被占用
   - 检查防火墙设置
   - 修改配置文件中的端口号

2. **TUI界面显示异常**
   - 确保终端支持curses
   - 调整终端大小
   - 使用基础模式替代

3. **日志文件过大**
   - 调整日志级别为WARNING
   - 定期清理旧日志
   - 修改配置文件中的日志设置

4. **图表生成失败**
   - 安装matplotlib: `pip install matplotlib`
   - 检查文件写入权限
   - 确保有足够的数据

### 调试模式

```bash
# 启用调试日志
export LOG_LEVEL=DEBUG
python3 live_trading_enhanced.py

# 查看详细错误
tail -f logs/trading_*.log
```

## 性能考虑

1. **日志性能**: JSON日志写入可能影响高频交易
2. **监控开销**: HTTP服务增加少量资源占用
3. **内存使用**: 记录缓存占用内存，可调整max_records
4. **磁盘空间**: 定期清理旧日志和图表文件

## 安全建议

1. **HTTP监控**: 不要将监控端口暴露到公网
2. **日志文件**: 包含敏感信息，妥善保管
3. **配置文件**: 不要提交API密钥到版本控制
4. **访问控制**: 限制对监控接口的访问

## 扩展开发

### 添加新的监控指标
```python
# 在monitoring.py中添加
def log_custom_metric(self, metric_name: str, value: float, tags: Dict):
    """记录自定义指标"""
    pass
```

### 集成外部监控系统
- Prometheus metrics
- Grafana仪表板
- 邮件/短信报警
- Slack/钉钉通知

### 自定义图表
```python
# 在chart_generator.py中添加
def generate_custom_chart(self, data: List[Dict]) -> str:
    """生成自定义图表"""
    pass
```

## 版本历史

### v1.0.0 (当前)
- 基础监控系统
- HTTP监控接口
- TUI界面
- 图表生成
- 日报表功能

### 计划功能
- [ ] 实时Web仪表板
- [ ] 手机端监控
- [ ] 自动报警通知
- [ ] 性能优化
- [ ] 更多图表类型

## 技术支持

如有问题，请检查：
1. 日志文件中的错误信息
2. 系统资源使用情况
3. 网络连接状态
4. API密钥和权限

或联系开发团队获取支持。