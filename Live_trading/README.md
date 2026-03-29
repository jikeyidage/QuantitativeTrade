# 实盘交易系统 - Live Trading

## 项目概述

这是一个增强版的实盘交易系统，具有完整的监控、可视化和错误处理功能。系统解决了原实盘系统"黑盒运行"的问题，提供了全面的可观测性。

## 系统架构

```
Live_trading/
├── core/                    # 核心交易模块
│   ├── live_trading.py          # 基础实盘交易程序
│   ├── live_trading_enhanced.py # 增强版实盘交易程序
│   # 注意：Executor/ 和 Strategy/ 目录在上级目录中，不在此处重复
│
├── monitoring/              # 监控系统
│   ├── monitoring.py            # 监控核心
│   ├── error_monitor.py         # 错误监控
│   ├── tui_monitor.py           # 终端监控界面
│   ├── http_monitor.py          # HTTP监控服务
│   └── simple_http_monitor.py   # 简化版HTTP监控
│
├── visualization/           # 可视化模块
│   ├── chart_generator.py       # 图表生成器
│   └── templates/               # HTML模板
│       └── index.html           # Web监控界面
│
├── utils/                  # 工具脚本
│   ├── api_validator.py        # API验证工具
│   ├── start_monitoring.sh     # 监控启动脚本
│   ├── start_trading.sh        # 交易启动脚本
│   ├── test_monitoring.py      # 监控测试
│   └── backtest_test.py        # 回测测试
│
├── config/                 # 配置文件
│   ├── monitoring_config.yaml  # 监控配置
│   └── requirements.txt        # 依赖包列表
│
├── logs/                   # 日志目录（运行时自动创建）
├── charts/                 # 图表目录（运行时自动创建）
│
├── README.md               # 本文件
├── README_ENHANCED.md      # 增强版详细说明
└── IMPROVEMENT_REPORT.md   # 改进报告
```

## 快速开始

### 1. 环境准备

```bash
# 进入项目目录
cd /home/jikey/QuantitativeTrade/Live_trading

# 安装依赖
pip install -r config/requirements.txt
```

### 2. 配置API密钥

编辑交易所配置文件：
```bash
vim ../Executor/exchanges/config.json
```

### 3. 启动交易系统

#### 方法一：使用启动脚本（推荐）

```bash
# 添加执行权限
chmod +x utils/start_trading.sh

# 运行启动脚本
./utils/start_trading.sh
```

选择监控模式：
- 1: 基础模式 - 仅日志记录
- 2: 增强模式 - 日志 + 终端监控
- 3: 完整模式 - 日志 + 终端监控 + HTTP监控
- 4: TUI模式 - 终端图形界面监控
- 5: 仅生成日报表

#### 方法二：直接运行

```bash
# 基础运行
python3 core/live_trading.py

# 增强版运行
python3 core/live_trading_enhanced.py

# 启用HTTP监控
python3 -c "from monitoring import monitoring_system; monitoring_system.start()" &
python3 core/live_trading_enhanced.py

# 仅运行TUI监控
python3 monitoring/tui_monitor.py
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

编辑 `config/monitoring_config.yaml` 文件调整设置：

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

## 使用示例

### 示例1：完整监控模式

```bash
# 启动所有监控组件
./utils/start_monitoring.sh start all

# 查看状态
./utils/start_monitoring.sh status

# 查看日志
./utils/start_monitoring.sh logs http
```

### 示例2：API验证

```bash
# 验证交易所API
python3 utils/api_validator.py

# 查看验证报告
cat api_validation_report.json
```

### 示例3：错误监控

```bash
# 启动错误监控
python3 monitoring/error_monitor.py

# 查看错误统计
curl http://localhost:8080/api/errors
```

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
python3 core/live_trading_enhanced.py

# 查看详细错误
tail -f logs/trading_*.log
```

## 性能优化建议

1. **高频交易场景**:
   - 调整日志级别为WARNING或ERROR
   - 减少监控数据采集频率
   - 使用内存缓存替代频繁磁盘写入

2. **资源受限环境**:
   - 禁用HTTP监控服务
   - 使用简化版监控
   - 定期清理日志文件

3. **生产环境部署**:
   - 配置日志轮转
   - 设置监控告警
   - 定期备份重要数据

## 扩展开发

### 添加新的交易所支持

1. 在 `core/Executor/exchanges/` 目录下创建新的交易所文件
2. 实现标准的API接口
3. 在 `config.json` 中添加配置

### 添加新的监控指标

```python
# 在monitoring.py中添加
def log_custom_metric(self, metric_name: str, value: float, tags: Dict):
    """记录自定义指标"""
    pass
```

### 集成外部系统

- Prometheus metrics
- Grafana仪表板
- 邮件/短信报警
- Slack/钉钉通知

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

---
**最后更新**: 2026-03-08
**版本**: 1.0.0
**状态**: 生产就绪