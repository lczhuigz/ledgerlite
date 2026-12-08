"""收支记录表访问。

所有查询都带 ``user_id`` 条件，保证多用户数据隔离（防止越权读到他人账目）。
"""

from __future__ import annotations

import sqlite3
from typing import Any, Sequence

from src.dao.base import BaseDao
from src.models import CategoryStat, Record
from src.utils.dates import month_bounds

_SELECT_WITH_CATEGORY = """
    SELECT r.id, r.user_id, r.category_id, r.type, r.amount_cents, r.record_date,
           r.note, r.created_at, c.name AS category_name
      FROM records r
      JOIN categories c ON c.id = r.category_id
"""


class RecordDao(BaseDao):
    @staticmethod
    def _to_model(row: sqlite3.Row) -> Record:
        return Record(
            id=row["id"],
            user_id=row["user_id"],
            category_id=row["category_id"],
            category_name=row["category_name"],
            type=row["type"],
            amount_cents=row["amount_cents"],
            record_date=row["record_date"],
            note=row["note"],
            created_at=row["created_at"],
        )

    # ------------------------------------------------------------------ 写
    def add(
        self,
        user_id: int,
        category_id: int,
        record_type: str,
        amount_cents: int,
        record_date: str,
        note: str = "",
    ) -> int:
        cursor = self._execute(
            """
            INSERT INTO records (user_id, category_id, type, amount_cents, record_date, note)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, category_id, record_type, amount_cents, record_date, note),
        )
        return int(cursor.lastrowid)

    def update(
        self,
        record_id: int,
        user_id: int,
        category_id: int,
        record_type: str,
        amount_cents: int,
        record_date: str,
        note: str = "",
    ) -> int:
        cursor = self._execute(
            """
            UPDATE records
               SET category_id = ?, type = ?, amount_cents = ?, record_date = ?, note = ?,
                   updated_at = datetime('now', 'localtime')
             WHERE id = ? AND user_id = ?
            """,
            (category_id, record_type, amount_cents, record_date, note, record_id, user_id),
        )
        return cursor.rowcount

    def delete(self, record_id: int, user_id: int) -> int:
        cursor = self._execute(
            "DELETE FROM records WHERE id = ? AND user_id = ?", (record_id, user_id)
        )
        return cursor.rowcount

    # ------------------------------------------------------------------ 读
    def get(self, record_id: int, user_id: int) -> Record | None:
        row = self._query_one(
            _SELECT_WITH_CATEGORY + " WHERE r.id = ? AND r.user_id = ?",
            (record_id, user_id),
        )
        return self._to_model(row) if row else None

    def list(
        self,
        user_id: int,
        *,
        month: str | None = None,
        record_type: str | None = None,
        category_id: int | None = None,
        keyword: str | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> list[Record]:
        sql = _SELECT_WITH_CATEGORY + " WHERE r.user_id = ?"
        params: list[Any] = [user_id]
        if month:
            start, end = month_bounds(month)
            sql += " AND r.record_date >= ? AND r.record_date < ?"
            params.extend([start, end])
        if record_type:
            sql += " AND r.type = ?"
            params.append(record_type)
        if category_id:
            sql += " AND r.category_id = ?"
            params.append(category_id)
        if keyword:
            sql += " AND (r.note LIKE ? OR c.name LIKE ?)"
            like = f"%{keyword.strip()}%"
            params.extend([like, like])
        sql += " ORDER BY r.record_date DESC, r.id DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        return [self._to_model(row) for row in self._query(sql, params)]

    def totals(self, user_id: int, month: str) -> dict[str, int]:
        """该月收入/支出合计（分）。"""
        start, end = month_bounds(month)
        rows = self._query(
            """
            SELECT type, COALESCE(SUM(amount_cents), 0) AS total
              FROM records
             WHERE user_id = ? AND record_date >= ? AND record_date < ?
             GROUP BY type
            """,
            (user_id, start, end),
        )
        totals = {"income": 0, "expense": 0}
        for row in rows:
            totals[row["type"]] = int(row["total"])
        return totals

    def sum_by_category(self, user_id: int, month: str, record_type: str) -> list[CategoryStat]:
        start, end = month_bounds(month)
        rows = self._query(
            """
            SELECT c.id AS category_id, c.name AS category_name, r.type,
                   SUM(r.amount_cents) AS total, COUNT(*) AS cnt
              FROM records r
              JOIN categories c ON c.id = r.category_id
             WHERE r.user_id = ? AND r.type = ?
               AND r.record_date >= ? AND r.record_date < ?
             GROUP BY c.id, c.name, r.type
             ORDER BY total DESC
            """,
            (user_id, record_type, start, end),
        )
        return [
            CategoryStat(
                category_id=row["category_id"],
                category_name=row["category_name"],
                type=row["type"],
                total_cents=int(row["total"]),
                count=int(row["cnt"]),
            )
            for row in rows
        ]

    def monthly_totals(self, user_id: int, months: Sequence[str]) -> dict[str, dict[str, int]]:
        """批量取多个月份的收支合计，返回 {YYYY-MM: {income, expense}}。"""
        if not months:
            return {}
        placeholders = ",".join("?" for _ in months)
        rows = self._query(
            f"""
            SELECT substr(record_date, 1, 7) AS ym, type, COALESCE(SUM(amount_cents), 0) AS total
              FROM records
             WHERE user_id = ? AND substr(record_date, 1, 7) IN ({placeholders})
             GROUP BY ym, type
            """,
            [user_id, *months],
        )
        result = {month: {"income": 0, "expense": 0} for month in months}
        for row in rows:
            result[row["ym"]][row["type"]] = int(row["total"])
        return result

    def count(self, user_id: int, month: str | None = None) -> int:
        if month:
            start, end = month_bounds(month)
            return int(
                self.db.scalar(
                    "SELECT COUNT(*) FROM records WHERE user_id = ? AND record_date >= ? AND record_date < ?",
                    (user_id, start, end),
                )
            )
        return int(
            self.db.scalar("SELECT COUNT(*) FROM records WHERE user_id = ?", (user_id,))
        )

    def count_by_category(self, category_id: int) -> int:
        return int(
            self.db.scalar(
                "SELECT COUNT(*) FROM records WHERE category_id = ?", (category_id,)
            )
        )
