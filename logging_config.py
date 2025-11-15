"""
日志配置模块
配置系统的日志输出格式和级别，支持控制台和文件输出
"""
import logging
import logging.handlers
import sys
import os
from datetime import datetime

def setup_logging(log_level=logging.INFO, log_dir="logs"):
    """
    设置系统日志配置
    
    Args:
        log_level: 日志级别，默认为INFO
        log_dir: 日志文件存储目录
    """
    # 确保日志目录存在
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)
    
    # 创建彩色控制台格式器
    class ColoredFormatter(logging.Formatter):
        """彩色日志格式器"""
        
        # 颜色代码
        COLORS = {
            'DEBUG': '\033[36m',    # 青色
            'INFO': '\033[32m',     # 绿色
            'WARNING': '\033[33m',  # 黄色
            'ERROR': '\033[31m',    # 红色
            'CRITICAL': '\033[35m', # 紫色
            'RESET': '\033[0m'      # 重置
        }
        
        def format(self, record):
            """格式化日志记录"""
            # 获取颜色
            color = self.COLORS.get(record.levelname, self.COLORS['RESET'])
            reset = self.COLORS['RESET']
            
            # 格式化时间
            timestamp = datetime.fromtimestamp(record.created).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
            
            # 构建日志消息
            log_message = f"{color}[{timestamp}] [{record.levelname:8}] {record.getMessage()}{reset}"
            
            return log_message
    
    # 创建文件格式器
    class FileFormatter(logging.Formatter):
        """文件日志格式器"""
        
        def format(self, record):
            """格式化日志记录"""
            # 格式化时间
            timestamp = datetime.fromtimestamp(record.created).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
            
            # 构建日志消息（包含日志器名称）
            log_message = f"[{timestamp}] [{record.levelname:8}] [{record.name}] {record.getMessage()}"
            
            return log_message
    
    # 配置根日志器
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    
    # 清除现有处理器
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # 创建控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(ColoredFormatter())
    root_logger.addHandler(console_handler)
    
    # 创建文件处理器（按日期和大小轮转）
    today = datetime.now().strftime('%Y-%m-%d')
    log_file = os.path.join(log_dir, f'system_{today}.log')
    
    file_handler = logging.handlers.RotatingFileHandler(
        log_file,
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(FileFormatter())
    root_logger.addHandler(file_handler)
    
    # 创建错误日志文件处理器
    error_log_file = os.path.join(log_dir, f'errors_{today}.log')
    error_handler = logging.handlers.RotatingFileHandler(
        error_log_file,
        maxBytes=5*1024*1024,   # 5MB
        backupCount=3,
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(FileFormatter())
    root_logger.addHandler(error_handler)
    
    return root_logger

def get_logger(name):
    """
    获取指定名称的日志器
    
    Args:
        name: 日志器名称
        
    Returns:
        logging.Logger: 配置好的日志器
    """
    return logging.getLogger(name)

# 预定义的日志器
system_logger = get_logger('SYSTEM')
agent_logger = get_logger('AGENT')
trust_logger = get_logger('TRUST')
blockchain_logger = get_logger('BLOCKCHAIN')
security_logger = get_logger('SECURITY')