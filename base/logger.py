"""日志模块"""

import logging
import os

from .config import config


def setup_logging() -> logging.Logger:
    """配置并返回日志器"""
    # 使用绝对路径，基于项目根目录
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    log_file = os.path.join(base_dir, config.log.file)

    # 创建日志目录
    os.makedirs(os.path.dirname(log_file), exist_ok=True)

    # 获取日志器
    logger = logging.getLogger("EduRAG")
    logger.setLevel(getattr(logging, config.log.level))

    # 避免重复添加处理器
    if not logger.handlers:
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )

        # 文件处理器
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        # 控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    return logger


logger = setup_logging()
