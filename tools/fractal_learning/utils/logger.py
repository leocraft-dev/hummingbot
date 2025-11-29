"""
日志系统

提供统一的日志记录功能
"""

import logging
from pathlib import Path
from datetime import datetime
from typing import Optional


def setup_logger(name: str, config: dict, log_file: Optional[str] = None) -> logging.Logger:
    """
    设置日志记录器
    
    Args:
        name: 日志记录器名称
        config: 配置字典
        log_file: 可选的日志文件名（不含路径）
        
    Returns:
        配置好的日志记录器
    """
    logger = logging.getLogger(name)
    
    # 清除所有现有的handlers（防止重复输出）
    if logger.handlers:
        logger.handlers.clear()
    
    # 禁用向父logger传播（防止根logger重复处理）
    logger.propagate = False
    
    logger.setLevel(config.get('system', {}).get('log_level', 'INFO'))
    
    # 文件处理器
    log_dir = Path(config.get('system', {}).get('log_dir', 'logs'))
    log_dir.mkdir(parents=True, exist_ok=True)
    
    if log_file is None:
        timestamp = datetime.now().strftime('%Y%m%d')
        log_file = f"{name}_{timestamp}.log"
    
    file_handler = logging.FileHandler(log_dir / log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    
    # 控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    
    # 格式化
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger


def get_logger(name: str) -> logging.Logger:
    """
    获取已存在的日志记录器
    
    Args:
        name: 日志记录器名称
        
    Returns:
        日志记录器
    """
    return logging.getLogger(name)
