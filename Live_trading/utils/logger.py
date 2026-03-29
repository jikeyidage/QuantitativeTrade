#!/usr/bin/env python3
"""
日志工具模块
提供统一的日志配置和管理
"""

import logging
import logging.handlers
import os
import sys
from datetime import datetime
from pathlib import Path


class TradingLogger:
    """交易系统日志管理器"""
    
    def __init__(self, name="trading_system", log_dir="logs"):
        """
        初始化日志管理器
        
        Args:
            name: 日志名称
            log_dir: 日志目录
        """
        self.name = name
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)
        
        # 设置日志格式
        self.formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        # 创建logger
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.INFO)
        
        # 清除现有处理器
        self.logger.handlers.clear()
        
        # 添加控制台处理器
        self._add_console_handler()
        
        # 添加文件处理器
        self._add_file_handler()
    
    def _add_console_handler(self):
        """添加控制台日志处理器"""
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(self.formatter)
        self.logger.addHandler(console_handler)
    
    def _add_file_handler(self):
        """添加文件日志处理器"""
        # 按日期分割日志文件
        date_str = datetime.now().strftime('%Y-%m-%d')
        log_file = self.log_dir / f"{self.name}_{date_str}.log"
        
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=10*1024*1024,  # 10MB
            backupCount=7
        )
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(self.formatter)
        self.logger.addHandler(file_handler)
    
    def info(self, message):
        """记录信息日志"""
        self.logger.info(message)
    
    def warning(self, message):
        """记录警告日志"""
        self.logger.warning(message)
    
    def error(self, message):
        """记录错误日志"""
        self.logger.error(message)
    
    def debug(self, message):
        """记录调试日志"""
        self.logger.debug(message)
    
    def critical(self, message):
        """记录严重错误日志"""
        self.logger.critical(message)
    
    def set_level(self, level):
        """设置日志级别"""
        level_map = {
            'debug': logging.DEBUG,
            'info': logging.INFO,
            'warning': logging.WARNING,
            'error': logging.ERROR,
            'critical': logging.CRITICAL
        }
        
        if level.lower() in level_map:
            self.logger.setLevel(level_map[level.lower()])
            for handler in self.logger.handlers:
                handler.setLevel(level_map[level.lower()])


# 全局日志实例
def get_logger(name="trading_system", log_dir="logs"):
    """
    获取日志实例
    
    Args:
        name: 日志名称
        log_dir: 日志目录
    
    Returns:
        TradingLogger实例
    """
    return TradingLogger(name, log_dir)


# 测试代码
if __name__ == "__main__":
    logger = get_logger()
    
    logger.info("日志系统测试开始")
    logger.debug("这是一条调试信息")
    logger.warning("这是一条警告信息")
    logger.error("这是一条错误信息")
    logger.critical("这是一条严重错误信息")
    
    print("日志系统测试完成，请检查logs目录下的日志文件")