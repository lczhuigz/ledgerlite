"""全局配置：路径、常量。

路径解析优先级：
1. 环境变量 ``LEDGERLITE_HOME``（测试、多实例、便携部署）；
2. 打包运行（PyInstaller）时使用 exe 所在目录，做到「绿色版」：数据和程序在一起；
3. 开发运行时使用项目根目录。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "轻账本"
APP_EN_NAME = "LedgerLite"
APP_VERSION = "0.1.0"


def _resolve_base_dir() -> Path:
    env_home = os.environ.get("LEDGERLITE_HOME")
    if env_home:
        return Path(env_home).expanduser().resolve()
    if getattr(sys, "frozen", False):  # PyInstaller 打包后
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


# 用户数据根目录（可写）
BASE_DIR = _resolve_base_dir()

DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"
EXPORT_DIR = BASE_DIR / "exports"
BACKUP_DIR = BASE_DIR / "backups"

DB_PATH = DATA_DIR / "ledger.db"
LOG_PATH = LOG_DIR / "ledgerlite.log"

# 业务常量
MIN_PASSWORD_LEN = 6
MAX_NOTE_LEN = 100
MAX_AMOUNT_CENTS = 100_000_000_00  # 单笔金额上限：1 亿元
PAGE_SIZE = 200

# 预算预警阈值
BUDGET_WARN_RATIO = 0.8  # 达到 80% 触发提醒
BUDGET_DANGER_RATIO = 1.0  # 超过 100% 判定超支

# CSV 表头（导入导出统一契约）
CSV_HEADERS = ["日期", "类型", "分类", "金额", "备注"]


def resource_path(*parts: str) -> Path:
    """随程序分发的只读资源（如 schema.sql）。

    - 开发时：相对项目根目录；
    - PyInstaller 运行时：相对解包目录 ``sys._MEIPASS``。
    """
    bundle_root = getattr(sys, "_MEIPASS", None)
    root = Path(bundle_root) if bundle_root else BASE_DIR
    return root.joinpath(*parts)


def ensure_dirs() -> None:
    """确保运行期目录存在（只由程序入口调用，避免测试污染项目目录）。"""
    for directory in (DATA_DIR, LOG_DIR, EXPORT_DIR, BACKUP_DIR):
        directory.mkdir(parents=True, exist_ok=True)
