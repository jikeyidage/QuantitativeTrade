# 🚀 实盘交易系统 - 5分钟快速上手

## 第1步：环境准备 (1分钟)
```bash
# 进入项目目录
cd /home/jikey/QuantitativeTrade/Live_trading

# 安装依赖
pip install -r config/requirements.txt
```

## 第2步：配置API (1分钟)
```bash
# 编辑API配置文件
vim ../Executor/exchanges/config.json

# 或使用示例配置
cp config/api_config_example.json ../Executor/exchanges/config.json
# 然后编辑文件填入你的API密钥
```

## 第3步：一键启动 (1分钟)
```bash
# 运行启动脚本
./start.sh
```

**选择启动模式：**
- 按 `1` - 基础模式 (仅交易)
- 按 `2` - 增强模式 (交易 + 终端监控) ✅ **推荐**
- 按 `3` - 完整模式 (交易 + 终端 + Web监控)

## 第4步：监控交易 (1分钟)

### 终端监控界面
```
┌─────────────────────────────────────────────────────┐
│               实盘交易监控系统 v1.0.0               │
├─────────────────────────────────────────────────────┤
│ 统计信息:                                          │
│   • 运行时间: 00:05:23                             │
│   • 信号数量: 15                                   │
│   • 订单数量: 10                                   │
│   • 成交数量: 8                                    │
│   • 错误数量: 0                                    │
│                                                     │
│ 最近信号:                                          │
│   • BTC/USDT BUY @ 50000.00                        │
│   • ETH/USDT SELL @ 3000.00                        │
│                                                     │
│ 快捷键: q=退出 r=刷新 l=日志 c=清除                │
└─────────────────────────────────────────────────────┘
```

### Web监控界面
访问: http://localhost:8080

## 第5步：查看结果 (1分钟)

### 查看日志
```bash
# 查看交易日志
tail -f logs/trading_*.log

# 查看错误日志
tail -f logs/error_*.log
```

### 查看图表
```bash
# 查看生成的图表
ls -la charts/

# 打开图表文件
# (在支持图片查看的终端中)
```

## 📊 核心功能速览

### 1. 实时监控
- ✅ 终端TUI界面
- ✅ Web监控页面
- ✅ 实时状态更新
- ✅ 错误警报

### 2. 可视化
- ✅ 自动图表生成
- ✅ 交易数据可视化
- ✅ 日报表生成

### 3. 错误处理
- ✅ 自动重试机制
- ✅ 错误日志记录
- ✅ 异常警报

### 4. 日志系统
- ✅ 结构化日志
- ✅ 多级别日志
- ✅ 日志轮转

## 🔧 常用命令速查

### 启动命令
```bash
# 一键启动菜单
./start.sh

# 直接启动交易
python3 core/live_trading_enhanced.py

# 启动终端监控
python3 monitoring/tui_monitor.py

# 启动Web监控
python3 monitoring/simple_http_monitor.py
```

### 状态检查
```bash
# 查看系统状态
./start.sh status

# 查看进程状态
ps aux | grep live_trading

# 查看端口占用
netstat -tlnp | grep 8080
```

### 停止服务
```bash
# 停止所有服务
./start.sh stop

# 或使用菜单
./start.sh
# 然后选择 8 (停止模式)
```

## 🐛 快速排错

### 问题1：端口8080被占用
```bash
# 修改端口号
sed -i 's/port: 8080/port: 8888/' config/monitoring_config.yaml
```

### 问题2：缺少依赖包
```bash
# 重新安装依赖
pip install -r config/requirements.txt --upgrade
```

### 问题3：API连接失败
```bash
# 验证API配置
python3 utils/api_validator.py
```

### 问题4：权限问题
```bash
# 添加执行权限
chmod +x start.sh utils/*.sh
```

## 📈 进阶使用

### 自定义配置
```bash
# 编辑监控配置
vim config/monitoring_config.yaml

# 编辑交易配置
vim core/Executor/exchanges/config.json
```

### 生成日报表
```bash
# 手动生成日报表
python3 -c "from visualization.chart_generator import generate_daily_report; generate_daily_report()"
```

### 数据备份
```bash
# 备份重要数据
tar -czf backup_$(date +%Y%m%d).tar.gz logs/ charts/ data/
```

## 💡 使用技巧

### 技巧1：调试模式
```bash
# 启用调试日志
export LOG_LEVEL=DEBUG
python3 core/live_trading_enhanced.py
```

### 技巧2：性能监控
```bash
# 监控系统资源
top -p $(pgrep -f "python.*live_trading")
```

### 技巧3：日志跟踪
```bash
# 实时查看所有日志
tail -f logs/*.log
```

### 技巧4：快速重启
```bash
# 停止所有服务
./start.sh stop

# 等待2秒
sleep 2

# 重新启动
./start.sh
```

## 🎯 下一步

### 1. 阅读详细文档
```bash
cat README.md
```

### 2. 查看改进报告
```bash
cat IMPROVEMENT_REPORT.md
```

### 3. 探索代码结构
```bash
find . -name "*.py" | head -10
```

### 4. 运行测试
```bash
python3 utils/test_monitoring.py
```

## 📞 获取帮助

### 查看帮助
```bash
./start.sh help
```

### 查看示例
```bash
# 查看示例配置文件
cat config/quick_config.yaml

# 查看示例日志
cat logs/example_trading.log
```

### 常见问题
1. **Q: 如何修改交易策略？**
   A: 编辑 `../Strategy/arbitrage.py`

2. **Q: 如何添加新的交易所？**
   A: 在 `../Executor/exchanges/` 添加新文件

3. **Q: 如何调整监控频率？**
   A: 修改 `config/monitoring_config.yaml` 中的 `update_interval`

---

**🎉 恭喜！** 你现在已经掌握了实盘交易系统的基本使用。

**⚠️ 重要提醒：**
- 实盘交易有风险，请充分测试
- 定期备份重要数据
- 监控系统运行状态
- 及时更新API密钥

**📅 最后更新：** 2026-03-08  
**👤 维护团队：** 量化交易开发组