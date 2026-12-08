"""月度预算表访问（每用户每月一条）。"""

from __future__ import annotations

from src.dao.base import BaseDao


class BudgetDao(BaseDao):
    def get(self, user_id: int, year_month: str) -> int | None:
        row = self._query_one(
            "SELECT amount_cents FROM budgets WHERE user_id = ? AND year_month = ?",
            (user_id, year_month),
        )
        return int(row["amount_cents"]) if row else None

    def upsert(self, user_id: int, year_month: str, amount_cents: int) -> None:
        self._execute(
            """
            INSERT INTO budgets (user_id, year_month, amount_cents)
            VALUES (?, ?, ?)
            ON CONFLICT (user_id, year_month)
            DO UPDATE SET amount_cents = excluded.amount_cents,
                          updated_at = datetime('now', 'localtime')
            """,
            (user_id, year_month, amount_cents),
        )

    def delete(self, user_id: int, year_month: str) -> int:
        cursor = self._execute(
            "DELETE FROM budgets WHERE user_id = ? AND year_month = ?",
            (user_id, year_month),
        )
        return cursor.rowcount
