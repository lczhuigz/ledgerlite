"""分类表访问（分类为全局共享，不分用户）。"""

from __future__ import annotations

import sqlite3

from src.dao.base import BaseDao
from src.models import Category


class CategoryDao(BaseDao):
    @staticmethod
    def _to_model(row: sqlite3.Row) -> Category:
        return Category(
            id=row["id"],
            name=row["name"],
            type=row["type"],
            is_preset=bool(row["is_preset"]),
            sort_order=row["sort_order"],
        )

    def list_all(self, record_type: str | None = None) -> list[Category]:
        if record_type:
            rows = self._query(
                "SELECT * FROM categories WHERE type = ? ORDER BY sort_order, id",
                (record_type,),
            )
        else:
            rows = self._query(
                "SELECT * FROM categories ORDER BY type DESC, sort_order, id"
            )
        return [self._to_model(row) for row in rows]

    def get(self, category_id: int) -> Category | None:
        row = self._query_one("SELECT * FROM categories WHERE id = ?", (category_id,))
        return self._to_model(row) if row else None

    def find_by_name(self, name: str, record_type: str) -> Category | None:
        row = self._query_one(
            "SELECT * FROM categories WHERE name = ? AND type = ?", (name, record_type)
        )
        return self._to_model(row) if row else None

    def create(self, name: str, record_type: str, sort_order: int = 500) -> Category:
        cursor = self._execute(
            "INSERT INTO categories (name, type, is_preset, sort_order) VALUES (?, ?, 0, ?)",
            (name, record_type, sort_order),
        )
        created = self.get(int(cursor.lastrowid))
        assert created is not None
        return created
