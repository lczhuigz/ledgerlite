"""领域模型（不可变数据类）。

DAO 负责把数据库行转成这些对象，service/UI 只依赖它们，不接触 sqlite3.Row。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

RecordType = Literal["income", "expense"]


@dataclass(frozen=True, slots=True)
class User:
    id: int
    username: str
    created_at: str = ""


@dataclass(frozen=True, slots=True)
class Category:
    id: int
    name: str
    type: RecordType
    is_preset: bool = False
    sort_order: int = 0

    @property
    def label(self) -> str:
        return f"{self.name}（{'收入' if self.type == 'income' else '支出'}）"


@dataclass(frozen=True, slots=True)
class Record:
    id: int
    user_id: int
    category_id: int
    category_name: str
    type: RecordType
    amount_cents: int
    record_date: str
    note: str = ""
    created_at: str = ""

    @property
    def month(self) -> str:
        return self.record_date[:7]

    @property
    def signed_cents(self) -> int:
        return self.amount_cents if self.type == "income" else -self.amount_cents


@dataclass(frozen=True, slots=True)
class CategoryStat:
    category_id: int
    category_name: str
    type: RecordType
    total_cents: int
    count: int

    def ratio_of(self, total_cents: int) -> float:
        return self.total_cents / total_cents if total_cents > 0 else 0.0


@dataclass(frozen=True, slots=True)
class MonthlySummary:
    """单月汇总：收入、支出、结余 + 分类明细。"""

    year_month: str
    income_cents: int = 0
    expense_cents: int = 0
    record_count: int = 0
    expense_by_category: list[CategoryStat] = field(default_factory=list)
    income_by_category: list[CategoryStat] = field(default_factory=list)

    @property
    def balance_cents(self) -> int:
        return self.income_cents - self.expense_cents

    @property
    def by_category(self) -> list[CategoryStat]:
        """支出分类明细（饼图数据源），按金额降序。"""
        return self.expense_by_category


@dataclass(frozen=True, slots=True)
class MonthPoint:
    """图表用：某月的收支点数。"""

    year_month: str
    income_cents: int
    expense_cents: int

    @property
    def balance_cents(self) -> int:
        return self.income_cents - self.expense_cents


@dataclass(frozen=True, slots=True)
class BudgetStatus:
    """预算状态快照。level: none / normal / warning / exceeded。"""

    year_month: str
    limit_cents: int
    spent_cents: int

    @property
    def has_budget(self) -> bool:
        return self.limit_cents > 0

    @property
    def ratio(self) -> float:
        if self.limit_cents <= 0:
            return 0.0
        return self.spent_cents / self.limit_cents

    @property
    def remaining_cents(self) -> int:
        return self.limit_cents - self.spent_cents

    @property
    def level(self) -> str:
        from src.config import BUDGET_DANGER_RATIO, BUDGET_WARN_RATIO

        if not self.has_budget:
            return "none"
        if self.ratio >= BUDGET_DANGER_RATIO:
            return "exceeded"
        if self.ratio >= BUDGET_WARN_RATIO:
            return "warning"
        return "normal"

    @property
    def is_exceeded(self) -> bool:
        return self.level == "exceeded"

    @property
    def message(self) -> str:
        if not self.has_budget:
            return "本月尚未设置预算"
        if self.is_exceeded:
            return f"本月已超支 {abs(self.remaining_cents) / 100:.2f} 元"
        return f"本月预算剩余 {self.remaining_cents / 100:.2f} 元（已用 {self.ratio:.0%}）"

    @property
    def progress(self) -> float:
        """进度条取值，超出时按 1.0 截断。"""
        return min(self.ratio, 1.0)
