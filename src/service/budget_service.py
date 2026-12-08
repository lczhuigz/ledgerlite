"""预算服务：按月设定支出预算，并在记账后给出超支预警。

预警分三档（阈值见 config）：
- normal   已用 < 80%
- warning  80% <= 已用 < 100%
- exceeded 已用 >= 100%（超支）
"""

from __future__ import annotations

import logging

from src.dao.budget_dao import BudgetDao
from src.dao.record_dao import RecordDao
from src.exceptions import ValidationError
from src.models import BudgetStatus
from src.utils.dates import current_month
from src.utils.money import yuan_to_cents
from src.utils.validators import validate_month


class BudgetService:
    def __init__(self, budget_dao: BudgetDao, record_dao: RecordDao) -> None:
        self.budget_dao = budget_dao
        self.record_dao = record_dao
        self.log = logging.getLogger("LedgerLite.service.Budget")

    def set_budget(self, user_id: int, year_month: str | None, amount: object) -> BudgetStatus:
        """设定月度支出预算；金额传 0 表示清除预算。"""
        month = validate_month(year_month or current_month())
        cents = yuan_to_cents(amount, field="预算金额")
        if cents < 0:
            raise ValidationError("预算金额不能为负数")
        if cents == 0:
            self.budget_dao.delete(user_id, month)
            self.log.info("清除预算 user=%s month=%s", user_id, month)
        else:
            self.budget_dao.upsert(user_id, month, cents)
            self.log.info("设置预算 user=%s month=%s %.2f 元", user_id, month, cents / 100)
        return self.status(user_id, month)

    def clear_budget(self, user_id: int, year_month: str | None = None) -> None:
        month = validate_month(year_month or current_month())
        self.budget_dao.delete(user_id, month)

    def limit(self, user_id: int, year_month: str | None = None) -> int:
        month = validate_month(year_month or current_month())
        return self.budget_dao.get(user_id, month) or 0

    def status(self, user_id: int, year_month: str | None = None) -> BudgetStatus:
        month = validate_month(year_month or current_month())
        limit_cents = self.budget_dao.get(user_id, month) or 0
        spent_cents = self.record_dao.totals(user_id, month)["expense"]
        return BudgetStatus(
            year_month=month, limit_cents=limit_cents, spent_cents=spent_cents
        )

    @staticmethod
    def alert_message(status: BudgetStatus) -> str | None:
        """需要弹窗提醒时返回文案，正常/未设预算返回 None。"""
        if status.level == "exceeded":
            return f"本月支出已超预算！{status.message}"
        if status.level == "warning":
            return f"注意：{status.message}"
        return None
