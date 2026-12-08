"""SQLite 连接管理。

设计要点：
1. 单连接 + 可重入锁：桌面端单进程使用，够用且避免多连接写锁冲突；
2. ``isolation_level=None`` 即 SQLite 自动提交模式，写操作由 :meth:`Database.transaction` 显式控制；
3. 金额一律存整数「分」，见 :mod:`src.utils.money`。
"""

from __future__ import annotations

import logging
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Iterator, Sequence

from src.config import DB_PATH, resource_path

logger = logging.getLogger(__name__)

SCHEMA_FILE = resource_path("src", "db", "schema.sql")


class Database:
    """轻量 SQLite 封装，供 DAO 层使用。"""

    def __init__(self, path: str | Path = DB_PATH) -> None:
        self.path = ":memory:" if str(path) == ":memory:" else str(path)
        self._conn: sqlite3.Connection | None = None
        self._lock = threading.RLock()
        self._tx_depth = 0
        self._schema_ready = False

    # ------------------------------------------------------------------ 连接
    def connect(self) -> sqlite3.Connection:
        """返回（必要时创建）唯一连接。"""
        if self._conn is None:
            with self._lock:
                if self._conn is None:
                    if self.path != ":memory:":
                        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
                    conn = sqlite3.connect(
                        self.path, timeout=10.0, check_same_thread=False, isolation_level=None
                    )
                    conn.row_factory = sqlite3.Row
                    conn.execute("PRAGMA foreign_keys = ON")
                    if self.path != ":memory:":
                        conn.execute("PRAGMA journal_mode = WAL")
                    self._conn = conn
                    logger.debug("已连接数据库：%s", self.path)
        return self._conn

    @property
    def is_open(self) -> bool:
        return self._conn is not None

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None
                self._schema_ready = False
                logger.debug("已关闭数据库连接：%s", self.path)

    # ------------------------------------------------------------------ 执行
    def execute(self, sql: str, params: Sequence[Any] = ()) -> sqlite3.Cursor:
        with self._lock:
            return self.connect().execute(sql, params)

    def executemany(self, sql: str, rows: Iterable[Sequence[Any]]) -> sqlite3.Cursor:
        with self._lock:
            return self.connect().executemany(sql, rows)

    def query(self, sql: str, params: Sequence[Any] = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self.connect().execute(sql, params).fetchall()

    def query_one(self, sql: str, params: Sequence[Any] = ()) -> sqlite3.Row | None:
        with self._lock:
            return self.connect().execute(sql, params).fetchone()

    def scalar(self, sql: str, params: Sequence[Any] = (), default: Any = 0) -> Any:
        row = self.query_one(sql, params)
        if row is None or row[0] is None:
            return default
        return row[0]

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """事务块，可重入（内层直接复用外层事务）。"""
        conn = self.connect()
        with self._lock:
            outer = self._tx_depth == 0
            if outer:
                conn.execute("BEGIN IMMEDIATE")
            self._tx_depth += 1
            try:
                yield conn
            except BaseException:
                self._tx_depth -= 1
                if outer:
                    conn.rollback()
                raise
            else:
                self._tx_depth -= 1
                if outer:
                    conn.commit()

    # ------------------------------------------------------------------ 结构
    def init_schema(self) -> None:
        """建表并写入预置分类（幂等）。"""
        script = SCHEMA_FILE.read_text(encoding="utf-8")
        with self._lock:
            # executescript 会隐式提交事务，故不套 transaction()，DDL 自带 IF NOT EXISTS 幂等保证
            self.connect().executescript(script)
        self._schema_ready = True
        logger.debug("数据库结构已就绪：%s", SCHEMA_FILE.name)

    def ensure_schema(self) -> "Database":
        if not self._schema_ready:
            self.init_schema()
        return self

    # ------------------------------------------------------------------ 备份
    def backup_to(self, target: str | Path) -> Path:
        """使用 SQLite 在线备份 API 复制整库（比文件复制安全，含 WAL 内容）。"""
        target_path = Path(target)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        if target_path.exists():
            target_path.unlink()
        dest = sqlite3.connect(str(target_path))
        try:
            with self._lock:
                self.connect().backup(dest)
            dest.commit()
        finally:
            dest.close()
        return target_path

    def table_exists(self, name: str) -> bool:
        row = self.query_one(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
        )
        return row is not None

    def __repr__(self) -> str:  # pragma: no cover - 调试用
        return f"<Database path={self.path!r} open={self.is_open}>"
