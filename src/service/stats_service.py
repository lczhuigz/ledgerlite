"""统计服务：按月汇总、多月份趋势、分类排行（图表数据来源）。"""

from __future__ import annotations

import logging
from typing import Sequence

from src.dao.record_dao import RecordDao
from src.models import CategoryStat, MonthlySummary, MonthPoint
from src.utils.dates import current_month, recent_months
from src.utils.validators import validate_month


class StatsService:
    def __init__(self, record_dao: RecordDao) -> None:
        self.record_dao = record_dao
        self.log = logging.getLogger("LedgerLite.service.Stats")

    def monthly_summary(self, user_id: int, year_month: str | None = None) -> MonthlySummary:
        """单月收支汇总 + 分类明细（饼图/柱状图共用）。"""
        month = validate_month(year_month or current_month())
        totals = self.record_dao.totals(user_id, month)
        return MonthlySummary(
            year_month=month,
            income_cents=totals["income"],
            expense_cents=totals["expense"],
            record_count=self.record_dao.count(user_id, month),
            expense_by_category=self.record_dao.sum_by_category(user_id, month, "expense"),
            income_by_category=self.record_dao.sum_by_category(user_id, month, "income"),
        )

    def trend(
        self, user_id: int, months: int = 6, end_month: str | None = None
    ) -> list[MonthPoint]:
        """近 N 个月收支趋势，按时间升序返回（无数据的月份补 0）。"""
        end = validate_month(end_month or current_month())
        month_list: Sequence[str] = recent_months(end, months)
        totals = self.record_dao.monthly_totals(user_id, month_list)
        return [
            MonthPoint(
                year_month=month,
                income_cents=totals.get(month, {}).get("income", 0),
                expense_cents=totals.get(month, {}).get("expense", 0),
            )
            for month in month_list
        ]

    def top_categories(
        self, user_id: int, year_month: str | None = None, limit: int = 5, record_type: str = "expense"
    ) -> list[CategoryStat]:
        month = validate_month(year_month or current_month())
        stats = self.record_dao.sum_by_category(user_id, month, record_type)
        return stats[: max(limit, 0)]
