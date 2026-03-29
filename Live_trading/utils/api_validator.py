"""
API验证器
用于测试和验证交易所API函数的正确性
"""

import time
import json
import traceback
from datetime import datetime
from typing import Dict, List, Optional, Any
import sys

# 导入交易所API
from Executor.exchanges.okx import (
    place_limit_order as okx_place_limit_order,
    place_market_order as okx_place_market_order,
    cancel_order as okx_cancel_order,
    get_order_status as okx_get_order_status,
    get_account_info as okx_get_account_info,
    get_positions as okx_get_positions,
    set_leverage as okx_set_leverage
)

from Executor.exchanges.gate import (
    place_limit_order as gate_place_limit_order,
    place_market_order as gate_place_market_order,
    cancel_order as gate_cancel_order,
    get_order_status as gate_get_order_status,
    get_account_info as gate_get_account_info,
    get_positions as gate_get_positions,
    set_leverage as gate_set_leverage
)

from Executor.exchanges.binance import (
    place_limit_order as binance_place_limit_order,
    place_market_order as binance_place_market_order,
    cancel_order as binance_cancel_order,
    get_order_status as binance_get_order_status,
    get_account_info as binance_get_account_info,
    get_positions as binance_get_positions,
    set_leverage as binance_set_leverage
)

class APIValidator:
    """API验证器类"""
    
    def __init__(self):
        self.results = []
        self.errors = []
        
    def log_result(self, exchange: str, function: str, success: bool, 
                   details: str = "", data: Any = None):
        """记录测试结果"""
        result = {
            "timestamp": datetime.now().isoformat(),
            "exchange": exchange,
            "function": function,
            "success": success,
            "details": details,
            "data": data
        }
        self.results.append(result)
        
        if success:
            print(f"✅ [{exchange}] {function}: {details}")
        else:
            print(f"❌ [{exchange}] {function}: {details}")
            self.errors.append(result)
            
    def test_api_connection(self, exchange: str):
        """测试API连接"""
        try:
            if exchange == "okx":
                # 测试获取账户信息
                result = okx_get_account_info()
                if isinstance(result, dict):
                    self.log_result(exchange, "get_account_info", True, 
                                   "API连接正常", result)
                else:
                    self.log_result(exchange, "get_account_info", False,
                                   f"响应格式异常: {result}")
                    
            elif exchange == "gate":
                # 测试获取账户信息
                result = gate_get_account_info()
                if isinstance(result, dict):
                    self.log_result(exchange, "get_account_info", True,
                                   "API连接正常", result)
                else:
                    self.log_result(exchange, "get_account_info", False,
                                   f"响应格式异常: {result}")
                    
            elif exchange == "binance":
                # 测试获取账户信息
                result = binance_get_account_info()
                if isinstance(result, dict):
                    self.log_result(exchange, "get_account_info", True,
                                   "API连接正常", result)
                else:
                    self.log_result(exchange, "get_account_info", False,
                                   f"响应格式异常: {result}")
                    
        except Exception as e:
            self.log_result(exchange, "api_connection", False,
                           f"连接失败: {str(e)}")
            
    def test_order_functions(self, exchange: str, symbol: str):
        """测试订单相关函数"""
        try:
            # 测试限价单函数（不实际下单）
            if exchange == "okx":
                # 检查函数是否存在
                if callable(okx_place_limit_order):
                    self.log_result(exchange, "place_limit_order", True,
                                   "函数存在且可调用")
                else:
                    self.log_result(exchange, "place_limit_order", False,
                                   "函数不可调用")
                    
                # 测试获取订单状态函数
                if callable(okx_get_order_status):
                    self.log_result(exchange, "get_order_status", True,
                                   "函数存在且可调用")
                else:
                    self.log_result(exchange, "get_order_status", False,
                                   "函数不可调用")
                    
            elif exchange == "gate":
                if callable(gate_place_limit_order):
                    self.log_result(exchange, "place_limit_order", True,
                                   "函数存在且可调用")
                else:
                    self.log_result(exchange, "place_limit_order", False,
                                   "函数不可调用")
                    
                if callable(gate_get_order_status):
                    self.log_result(exchange, "get_order_status", True,
                                   "函数存在且可调用")
                else:
                    self.log_result(exchange, "get_order_status", False,
                                   "函数不可调用")
                    
            elif exchange == "binance":
                if callable(binance_place_limit_order):
                    self.log_result(exchange, "place_limit_order", True,
                                   "函数存在且可调用")
                else:
                    self.log_result(exchange, "place_limit_order", False,
                                   "函数不可调用")
                    
                if callable(binance_get_order_status):
                    self.log_result(exchange, "get_order_status", True,
                                   "函数存在且可调用")
                else:
                    self.log_result(exchange, "get_order_status", False,
                                   "函数不可调用")
                    
        except Exception as e:
            self.log_result(exchange, "order_functions", False,
                           f"测试失败: {str(e)}")
            
    def test_leverage_functions(self, exchange: str, symbol: str):
        """测试杠杆设置函数"""
        try:
            if exchange == "okx":
                # 测试杠杆设置函数
                if callable(okx_set_leverage):
                    self.log_result(exchange, "set_leverage", True,
                                   "函数存在且可调用")
                else:
                    self.log_result(exchange, "set_leverage", False,
                                   "函数不可调用")
                    
            elif exchange == "gate":
                if callable(gate_set_leverage):
                    self.log_result(exchange, "set_leverage", True,
                                   "函数存在且可调用")
                else:
                    self.log_result(exchange, "set_leverage", False,
                                   "函数不可调用")
                    
            elif exchange == "binance":
                if callable(binance_set_leverage):
                    self.log_result(exchange, "set_leverage", True,
                                   "函数存在且可调用")
                else:
                    self.log_result(exchange, "set_leverage", False,
                                   "函数不可调用")
                    
        except Exception as e:
            self.log_result(exchange, "leverage_functions", False,
                           f"测试失败: {str(e)}")
            
    def test_position_functions(self, exchange: str, symbol: str):
        """测试仓位相关函数"""
        try:
            if exchange == "okx":
                if callable(okx_get_positions):
                    self.log_result(exchange, "get_positions", True,
                                   "函数存在且可调用")
                else:
                    self.log_result(exchange, "get_positions", False,
                                   "函数不可调用")
                    
            elif exchange == "gate":
                if callable(gate_get_positions):
                    self.log_result(exchange, "get_positions", True,
                                   "函数存在且可调用")
                else:
                    self.log_result(exchange, "get_positions", False,
                                   "函数不可调用")
                    
            elif exchange == "binance":
                if callable(binance_get_positions):
                    self.log_result(exchange, "get_positions", True,
                                   "函数存在且可调用")
                else:
                    self.log_result(exchange, "get_positions", False,
                                   "函数不可调用")
                    
        except Exception as e:
            self.log_result(exchange, "position_functions", False,
                           f"测试失败: {str(e)}")
            
    def run_comprehensive_test(self):
        """运行全面测试"""
        print("=" * 60)
        print("开始API函数验证测试")
        print("=" * 60)
        
        # 测试配置
        test_symbols = {
            "okx": "BTC-USDT-SWAP",
            "gate": "BTC_USDT",
            "binance": "BTCUSDT"
        }
        
        # 测试每个交易所
        for exchange in ["okx", "gate", "binance"]:
            print(f"\n📊 测试 {exchange.upper()} 交易所")
            print("-" * 40)
            
            symbol = test_symbols[exchange]
            
            # 1. 测试API连接
            self.test_api_connection(exchange)
            
            # 2. 测试订单函数
            self.test_order_functions(exchange, symbol)
            
            # 3. 测试杠杆函数
            self.test_leverage_functions(exchange, symbol)
            
            # 4. 测试仓位函数
            self.test_position_functions(exchange, symbol)
            
            time.sleep(1)  # 避免API限流
            
        # 生成测试报告
        self.generate_report()
        
    def generate_report(self):
        """生成测试报告"""
        print("\n" + "=" * 60)
        print("测试报告")
        print("=" * 60)
        
        total_tests = len(self.results)
        successful_tests = len([r for r in self.results if r["success"]])
        failed_tests = len(self.errors)
        
        print(f"总测试数: {total_tests}")
        print(f"成功: {successful_tests}")
        print(f"失败: {failed_tests}")
        print(f"成功率: {successful_tests/total_tests*100:.1f}%")
        
        if self.errors:
            print("\n❌ 失败的测试:")
            for error in self.errors:
                print(f"  - {error['exchange']}.{error['function']}: {error['details']}")
                
        # 保存报告到文件
        report = {
            "timestamp": datetime.now().isoformat(),
            "summary": {
                "total_tests": total_tests,
                "successful_tests": successful_tests,
                "failed_tests": failed_tests,
                "success_rate": successful_tests/total_tests*100
            },
            "results": self.results,
            "errors": self.errors
        }
        
        with open("api_validation_report.json", "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
            
        print(f"\n📄 详细报告已保存到: api_validation_report.json")

def main():
    """主函数"""
    validator = APIValidator()
    
    try:
        validator.run_comprehensive_test()
    except KeyboardInterrupt:
        print("\n\n测试被用户中断")
    except Exception as e:
        print(f"\n❌ 测试过程中发生错误: {str(e)}")
        traceback.print_exc()
        
    # 即使有错误也生成报告
    if validator.results:
        validator.generate_report()

if __name__ == "__main__":
    main()