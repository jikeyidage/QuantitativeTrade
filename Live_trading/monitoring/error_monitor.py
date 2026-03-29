"""
错误监控和异常处理模块
增强API错误处理、网络监控和异常警报
"""

import time
import json
import traceback
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, asdict
from enum import Enum
import requests
from functools import wraps

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class ErrorSeverity(Enum):
    """错误严重程度"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"

class ErrorCategory(Enum):
    """错误类别"""
    API_ERROR = "api_error"
    NETWORK_ERROR = "network_error"
    DATA_ERROR = "data_error"
    CONFIG_ERROR = "config_error"
    TIMEOUT_ERROR = "timeout_error"
    RATE_LIMIT = "rate_limit"
    AUTH_ERROR = "auth_error"
    SYSTEM_ERROR = "system_error"

@dataclass
class ErrorRecord:
    """错误记录"""
    timestamp: str
    category: str
    severity: str
    source: str
    message: str
    details: Dict[str, Any]
    traceback: Optional[str] = None
    resolved: bool = False
    resolution: Optional[str] = None

@dataclass
class PerformanceMetrics:
    """性能指标"""
    timestamp: str
    api_latency: Dict[str, float]  # 交易所 -> 延迟(ms)
    success_rate: Dict[str, float]  # 交易所 -> 成功率
    error_rate: Dict[str, float]  # 交易所 -> 错误率
    request_count: Dict[str, int]  # 交易所 -> 请求计数
    network_quality: float  # 网络质量评分 0-100

class ErrorMonitor:
    """错误监控器"""
    
    def __init__(self, max_error_history: int = 1000, alert_threshold: int = 10):
        self.error_history: List[ErrorRecord] = []
        self.max_error_history = max_error_history
        self.alert_threshold = alert_threshold
        self.performance_metrics = PerformanceMetrics(
            timestamp=datetime.now().isoformat(),
            api_latency={},
            success_rate={},
            error_rate={},
            request_count={},
            network_quality=100.0
        )
        
        # 错误统计
        self.error_stats = {
            category.value: 0 for category in ErrorCategory
        }
        self.severity_stats = {
            severity.value: 0 for severity in ErrorSeverity
        }
        
        # 警报配置
        self.alerts_enabled = True
        self.last_alert_time = {}
        
    def record_error(self, category: ErrorCategory, severity: ErrorSeverity,
                    source: str, message: str, details: Dict[str, Any] = None,
                    exc_info: Optional[Exception] = None) -> ErrorRecord:
        """记录错误"""
        
        if details is None:
            details = {}
            
        # 获取堆栈跟踪
        tb = None
        if exc_info:
            if isinstance(exc_info, Exception):
                tb = ''.join(traceback.format_exception(
                    type(exc_info), exc_info, exc_info.__traceback__
                ))
            else:
                tb = traceback.format_exc()
        
        # 创建错误记录
        error = ErrorRecord(
            timestamp=datetime.now().isoformat(),
            category=category.value,
            severity=severity.value,
            source=source,
            message=message,
            details=details,
            traceback=tb
        )
        
        # 添加到历史记录
        self.error_history.append(error)
        if len(self.error_history) > self.max_error_history:
            self.error_history.pop(0)
            
        # 更新统计
        self.error_stats[category.value] += 1
        self.severity_stats[severity.value] += 1
        
        # 记录日志
        log_message = f"[{category.value}] {source}: {message}"
        if severity == ErrorSeverity.ERROR:
            logger.error(log_message)
        elif severity == ErrorSeverity.WARNING:
            logger.warning(log_message)
        elif severity == ErrorSeverity.CRITICAL:
            logger.critical(log_message)
        else:
            logger.info(log_message)
            
        # 检查是否需要发送警报
        self._check_alerts(error)
        
        return error
        
    def _check_alerts(self, error: ErrorRecord):
        """检查是否需要发送警报"""
        if not self.alerts_enabled:
            return
            
        # 检查错误频率
        recent_errors = self.get_recent_errors(minutes=5)
        if len(recent_errors) >= self.alert_threshold:
            # 避免频繁发送相同警报
            alert_key = f"{error.category}_{error.source}"
            current_time = time.time()
            last_alert = self.last_alert_time.get(alert_key, 0)
            
            if current_time - last_alert > 300:  # 5分钟冷却
                self.send_alert(
                    title="High Error Frequency Alert",
                    message=f"Detected {len(recent_errors)} errors in last 5 minutes",
                    level=ErrorSeverity.WARNING,
                    details={
                        "error_count": len(recent_errors),
                        "category": error.category,
                        "source": error.source
                    }
                )
                self.last_alert_time[alert_key] = current_time
                
        # 检查严重错误
        if error.severity in [ErrorSeverity.ERROR.value, ErrorSeverity.CRITICAL.value]:
            self.send_alert(
                title=f"{error.severity.upper()} Alert",
                message=f"{error.source}: {error.message}",
                level=ErrorSeverity(error.severity),
                details=error.details
            )
            
    def send_alert(self, title: str, message: str, level: ErrorSeverity,
                  details: Dict[str, Any] = None):
        """发送警报"""
        alert = {
            "timestamp": datetime.now().isoformat(),
            "title": title,
            "message": message,
            "level": level.value,
            "details": details or {}
        }
        
        # 这里可以集成到通知系统（邮件、Slack、Telegram等）
        logger.warning(f"ALERT: {title} - {message}")
        
        # 保存到文件
        self._save_alert_to_file(alert)
        
        return alert
        
    def _save_alert_to_file(self, alert: Dict[str, Any]):
        """保存警报到文件"""
        try:
            with open("alerts.json", "a") as f:
                f.write(json.dumps(alert) + "\n")
        except Exception as e:
            logger.error(f"Failed to save alert: {e}")
            
    def get_recent_errors(self, minutes: int = 60) -> List[ErrorRecord]:
        """获取最近发生的错误"""
        cutoff_time = datetime.now() - timedelta(minutes=minutes)
        return [
            error for error in self.error_history
            if datetime.fromisoformat(error.timestamp) > cutoff_time
        ]
        
    def get_error_summary(self) -> Dict[str, Any]:
        """获取错误摘要"""
        recent_errors = self.get_recent_errors(minutes=60)
        
        return {
            "timestamp": datetime.now().isoformat(),
            "total_errors": len(self.error_history),
            "recent_errors": len(recent_errors),
            "error_stats": self.error_stats,
            "severity_stats": self.severity_stats,
            "top_sources": self._get_top_error_sources(),
            "top_categories": self._get_top_error_categories()
        }
        
    def _get_top_error_sources(self, limit: int = 5) -> List[Dict[str, Any]]:
        """获取错误最多的来源"""
        source_counts = {}
        for error in self.error_history[-100:]:  # 最近100个错误
            source_counts[error.source] = source_counts.get(error.source, 0) + 1
            
        return [
            {"source": source, "count": count}
            for source, count in sorted(
                source_counts.items(), key=lambda x: x[1], reverse=True
            )[:limit]
        ]
        
    def _get_top_error_categories(self, limit: int = 5) -> List[Dict[str, Any]]:
        """获取错误最多的类别"""
        return [
            {"category": category, "count": count}
            for category, count in sorted(
                self.error_stats.items(), key=lambda x: x[1], reverse=True
            )[:limit]
        ]
        
    def update_performance_metrics(self, exchange: str, latency: float,
                                  success: bool):
        """更新性能指标"""
        current_time = datetime.now().isoformat()
        
        # 初始化交易所数据
        if exchange not in self.performance_metrics.api_latency:
            self.performance_metrics.api_latency[exchange] = []
            self.performance_metrics.success_rate[exchange] = []
            self.performance_metrics.error_rate[exchange] = []
            self.performance_metrics.request_count[exchange] = 0
            
        # 更新延迟数据（保留最近100个）
        self.performance_metrics.api_latency[exchange].append(latency)
        if len(self.performance_metrics.api_latency[exchange]) > 100:
            self.performance_metrics.api_latency[exchange].pop(0)
            
        # 更新成功率
        self.performance_metrics.success_rate[exchange].append(1.0 if success else 0.0)
        if len(self.performance_metrics.success_rate[exchange]) > 100:
            self.performance_metrics.success_rate[exchange].pop(0)
            
        # 更新请求计数
        self.performance_metrics.request_count[exchange] += 1
        
        # 更新网络质量评分
        self._update_network_quality()
        
        # 更新时间戳
        self.performance_metrics.timestamp = current_time
        
    def _update_network_quality(self):
        """更新网络质量评分"""
        total_latency = 0
        total_success = 0
        count = 0
        
        for exchange in self.performance_metrics.api_latency:
            latencies = self.performance_metrics.api_latency[exchange]
            successes = self.performance_metrics.success_rate[exchange]
            
            if latencies:
                avg_latency = sum(latencies) / len(latencies)
                total_latency += avg_latency
                count += 1
                
            if successes:
                success_rate = sum(successes) / len(successes) * 100
                total_success += success_rate
                
        if count > 0:
            avg_latency = total_latency / count
            avg_success = total_success / count if total_success > 0 else 100
            
            # 计算网络质量评分（基于延迟和成功率）
            latency_score = max(0, 100 - (avg_latency / 10))  # 每10ms扣1分
            success_score = avg_success
            
            self.performance_metrics.network_quality = (latency_score + success_score) / 2
        else:
            self.performance_metrics.network_quality = 100.0
            
    def get_performance_report(self) -> Dict[str, Any]:
        """获取性能报告"""
        report = {
            "timestamp": self.performance_metrics.timestamp,
            "network_quality": self.performance_metrics.network_quality,
            "exchanges": {}
        }
        
        for exchange in self.performance_metrics.api_latency:
            latencies = self.performance_metrics.api_latency[exchange]
            successes = self.performance_metrics.success_rate[exchange]
            
            if latencies:
                avg_latency = sum(latencies) / len(latencies)
                min_latency = min(latencies)
                max_latency = max(latencies)
            else:
                avg_latency = min_latency = max_latency = 0
                
            if successes:
                success_rate = sum(successes) / len(successes) * 100
            else:
                success_rate = 100
                
            report["exchanges"][exchange] = {
                "avg_latency_ms": round(avg_latency, 2),
                "min_latency_ms": round(min_latency, 2),
                "max_latency_ms": round(max_latency, 2),
                "success_rate": round(success_rate, 2),
                "request_count": self.performance_metrics.request_count.get(exchange, 0)
            }
            
        return report

# 装饰器：API错误处理
def api_error_handler(func: Callable) -> Callable:
    """API错误处理装饰器"""
    
    @wraps(func)
    def wrapper(*args, **kwargs):
        error_monitor = kwargs.get('error_monitor') or ErrorMonitor()
        source = f"{func.__module__}.{func.__name__}"
        
        try:
            start_time = time.time()
            result = func(*args, **kwargs)
            end_time = time.time()
            
            # 记录性能指标
            if 'exchange' in kwargs:
                error_monitor.update_performance_metrics(
                    kwargs['exchange'], (end_time - start_time) * 1000, True
                )
                
            return result
            
        except requests.exceptions.ConnectionError as e:
            error_monitor.record_error(
                category=ErrorCategory.NETWORK_ERROR,
                severity=ErrorSeverity.ERROR,
                source=source,
                message="Network connection error",
                details={"url": kwargs.get('url', 'unknown')},
                exc_info=e
            )
            raise
            
        except requests.exceptions.Timeout as e:
            error_monitor.record_error(
                category=ErrorCategory.TIMEOUT_ERROR,
                severity=ErrorSeverity.WARNING,
                source=source,
                message="API request timeout",
                details={"timeout": kwargs.get('timeout', 'unknown')},
                exc_info=e
            )
            raise
            
        except requests.exceptions.HTTPError as e:
            status_code = e.response.status_code if hasattr(e, 'response') else 'unknown'
            
            if status_code == 429:
                category = ErrorCategory.RATE_LIMIT
                severity = ErrorSeverity.WARNING
            elif status_code == 401 or status_code == 403:
                category = ErrorCategory.AUTH_ERROR
                severity = ErrorSeverity.ERROR
            else:
                category = ErrorCategory.API_ERROR
                severity = ErrorSeverity.ERROR
                
            error_monitor.record_error(
                category=category,
                severity=severity,
                source=source,
                message=f"HTTP error {status_code}",
                details={"status_code": status_code},
                exc_info=e
            )
            raise
            
        except Exception as e:
            error_monitor.record_error(
                category=ErrorCategory.API_ERROR,
                severity=ErrorSeverity.ERROR,
                source=source,
                message="Unexpected API error",
                details={},
                exc_info=e
            )
            raise
            
    return wrapper

# 装饰器：重试机制
def retry_on_failure(max_retries: int = 3, delay: float = 1.0,
                    backoff_factor: float = 2.0):
    """失败重试装饰器"""
    
    def decorator(func: Callable) -> Callable:
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            error_monitor = kwargs.get('error_monitor') or ErrorMonitor()
            source = f"{func.__module__}.{func.__name__}"
            
            last_exception = None
            current_delay = delay
            
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                    
                except (requests.exceptions.ConnectionError,
                       requests.exceptions.Timeout,
                       requests.exceptions.HTTPError) as e:
                    
                    last_exception = e
                    
                    if attempt < max_retries:
                        # 记录重试
                        error_monitor.record_error(
                            category=ErrorCategory.NETWORK_ERROR,
                            severity=ErrorSeverity.WARNING,
                            source=source,
                            message=f"Retry {attempt + 1}/{max_retries} after error",
                            details={
                                "attempt": attempt + 1,
                                "max_retries": max_retries,
                                "delay": current_delay
                            },
                            exc_info=e
                        )
                        
                        # 等待后重试
                        time.sleep(current_delay)
                        current_delay *= backoff_factor
                        
                    else:
                        # 所有重试都失败
                        error_monitor.record_error(
                            category=ErrorCategory.NETWORK_ERROR,
                            severity=ErrorSeverity.ERROR,
                            source=source,
                            message=f"All {max_retries} retries failed",
                            details={"max_retries": max_retries},
                            exc_info=e
                        )
                        raise
                        
                except Exception as e:
                    # 其他错误不重试
                    raise
                    
            raise last_exception
            
        return wrapper
        
    return decorator

# 主函数：测试错误监控
def main():
    """测试错误监控"""
    monitor = ErrorMonitor()
    
    print("=== 错误监控系统测试 ===")
    
    # 记录一些测试错误
    monitor.record_error(
        category=ErrorCategory.API_ERROR,
        severity=ErrorSeverity.WARNING,
        source="test.exchange_api",
        message="Test API warning",
        details={"test": True}
    )
    
    monitor.record_error(
        category=ErrorCategory.NETWORK_ERROR,
        severity=ErrorSeverity.ERROR,
        source="test.network",
        message="Test network error",
        details={"test": True}
    )
    
    # 更新性能指标
    monitor.update_performance_metrics("okx", 150.5, True)
    monitor.update_performance_metrics("gate", 89.2, True)
    monitor.update_performance_metrics("binance", 210.3, False)
    
    # 显示错误摘要
    print