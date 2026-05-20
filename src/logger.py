"""
院感指标SPC告警系统 - 日志模块
提供结构化日志系统：分级日志、日志文件输出、控制台彩色输出、日志轮转
"""

import logging
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler
from typing import Optional


# 全局logger注册表
_loggers = {}


def setup_logger(
    name: str = "infection_spc",
    level: str = "INFO",
    log_file: Optional[str] = None,
    log_dir: Optional[str] = None
) -> logging.Logger:
    """
    配置日志系统

    Args:
        name: logger名称
        level: 日志级别 (DEBUG/INFO/WARNING/ERROR/CRITICAL)
        log_file: 日志文件名（若为None则使用默认的 app.log）
        log_dir: 日志目录（若为None则使用 logs/）

    Returns:
        配置好的logger实例
    """
    # 如果已经配置过，直接返回
    if name in _loggers and _loggers[name].handlers:
        return _loggers[name]

    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))

    # 清除已有的handlers
    logger.handlers.clear()

    log_level = getattr(logging, level.upper())

    # 确定日志目录和文件
    if log_dir is None:
        log_dir = Path("logs")
    else:
        log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    if log_file is None:
        log_file = "app.log"
    log_path = log_dir / log_file

    # 文件handler（带轮转，10MB大小）
    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(file_formatter)

    # 控制台handler（带颜色）
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_formatter = logging.Formatter('%(levelname)s: %(message)s')
    console_handler.setFormatter(console_formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    _loggers[name] = logger
    return logger


def get_logger(name: str = "infection_spc") -> logging.Logger:
    """
    获取logger实例

    Args:
        name: logger名称

    Returns:
        logger实例
    """
    if name not in _loggers:
        return setup_logger(name)
    return _loggers[name]


def set_log_level(name: str, level: str) -> None:
    """
    动态设置日志级别

    Args:
        name: logger名称
        level: 日志级别 (DEBUG/INFO/WARNING/ERROR/CRITICAL)
    """
    logger = get_logger(name)
    logger.setLevel(getattr(logging, level.upper()))
    for handler in logger.handlers:
        handler.setLevel(getattr(logging, level.upper()))


def add_file_handler(
    logger: logging.Logger,
    log_file: str,
    level: str = "DEBUG",
    format_string: Optional[str] = None
) -> logging.Handler:
    """
    为logger添加文件handler

    Args:
        logger: logger实例
        log_file: 日志文件路径
        level: 日志级别
        format_string: 格式化字符串

    Returns:
        添加的handler
    """
    handler = RotatingFileHandler(
        log_file,
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
        encoding='utf-8'
    )
    handler.setLevel(getattr(logging, level.upper()))

    if format_string is None:
        format_string = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'

    formatter = logging.Formatter(format_string, datefmt='%Y-%m-%d %H:%M:%S')
    handler.setFormatter(formatter)

    logger.addHandler(handler)
    return handler


def add_console_handler(
    logger: logging.Logger,
    level: str = "INFO",
    format_string: Optional[str] = None
) -> logging.Handler:
    """
    为logger添加控制台handler

    Args:
        logger: logger实例
        level: 日志级别
        format_string: 格式化字符串

    Returns:
        添加的handler
    """
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(getattr(logging, level.upper()))

    if format_string is None:
        format_string = '%(levelname)s: %(message)s'

    formatter = logging.Formatter(format_string)
    handler.setFormatter(formatter)

    logger.addHandler(handler)
    return handler


class LogContext:
    """日志上下文管理器，用于临时设置日志级别"""

    def __init__(self, logger: logging.Logger, level: str):
        self.logger = logger
        self.new_level = getattr(logging, level.upper())
        self.old_level = None

    def __enter__(self):
        self.old_level = self.logger.level
        self.logger.setLevel(self.new_level)
        return self.logger

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.logger.setLevel(self.old_level)
        return False