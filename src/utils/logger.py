"""日志配置：控制台 + 滚动文件双通道。

- 文件默认写入 ``logs/ledgerlite.log``，单文件 2MB，保留 5 个历史文件；
- 统一 UTF-8 编码，Windows 下不会出现中文乱码；
- :func:`setup_logging` 幂等，重复调用不会重复挂载 handler。
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from src.config import APP_EN_NAME, LOG_PATH

_LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)-28s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
_MAX_BYTES = 2 * 1024 * 1024
_BACKUP_COUNT = 5

_configured = False


def setup_logging(
    *, level: int = logging.INFO, log_file: str | Path | None = LOG_PATH, console: bool = True
) -> logging.Logger:
    """初始化根日志器。"""
    global _configured
    root = logging.getLogger(APP_EN_NAME)
    root.setLevel(level)
    root.propagate = False

    if _configured:
        return root

    formatter = logging.Formatter(_LOG_FORMAT, _DATE_FORMAT)

    if log_file is not None:
        path = Path(log_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            path, maxBytes=_MAX_BYTES, backupCount=_BACKUP_COUNT, encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(level)
        root.addHandler(file_handler)

    # 打包成窗口程序时 sys.stderr 为 None，此时只写文件日志
    if console and sys.stderr is not None:
        stream_handler = logging.StreamHandler(sys.stderr)
        stream_handler.setFormatter(formatter)
        stream_handler.setLevel(level)
        root.addHandler(stream_handler)

    # 第三方库只保留告警，避免日志被 matplotlib 字体噪声淹没
    for noisy in ("matplotlib", "PIL", "fontTools"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    _configured = True
    root.info("日志系统已启动，级别 %s", logging.getLevelName(level))
    return root


def get_logger(name: str | None = None) -> logging.Logger:
    """业务代码统一通过此函数取 logger。"""
    if not _configured:
        setup_logging()
    return logging.getLogger(name or APP_EN_NAME)


def reset_logging() -> None:
    """仅供测试使用：卸载所有 handler。"""
    global _configured
    root = logging.getLogger(APP_EN_NAME)
    for handler in list(root.handlers):
        handler.close()
        root.removeHandler(handler)
    _configured = False
