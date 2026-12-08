"""DAO 基类：持有数据库引用，统一把这些 SQL 细节收敛在此。"""

from __future__ import annotations

import logging
import sqlite3
from typing import Any, Sequence

from src.db.connection import Database


class BaseDao:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.log = logging.getLogger(f"LedgerLite.dao.{self.__class__.__name__}")

    # 便捷代理，减少子类里 self.db.xxx 的噪音
    def _query(self, sql: str, params: Sequence[Any] = ()) -> list[sqlite3.Row]:
        return self.db.query(sql, params)

    def _query_one(self, sql: str, params: Sequence[Any] = ()) -> sqlite3.Row | None:
        return self.db.query_one(sql, params)

    def _execute(self, sql: str, params: Sequence[Any] = ()) -> sqlite3.Cursor:
        return self.db.execute(sql, params)
