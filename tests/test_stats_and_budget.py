"""统计与预算测试：按月汇总、趋势补零、80%/100% 两档预警。"""

from __future__ import annotations

import pytest

from src.exceptions import ValidationError
from src.models import Category, User
from src.service.context import ServiceContainer


@pytest.fixture()
def march_data(
    ctx: ServiceContainer, user: User, expense_category: Category, income_category: Category
):
    ctx.records.add_record(user.id, income_category.id, "12000", "2026-03-10", "工资")
    ctx.records.add_record(user.id, expense_category.id, "50", "2026-03-05", "午饭")
    ctx.records.add_record(user.id, expense_category.id, "30", "2026-03-06", "晚饭")
    ctx.records.add_record(user.id, expense_category.id, "20", "2026-02-10", "上月")
    return user


# --------------------------------------------------------------------- 统计
def test_monthly_summary_totals(ctx: ServiceContainer, march_data: User):
    summary = ctx.stats.monthly_summary(march_data.id, "2026-03")
    assert summary.income_cents == 1_200_000
    assert summary.expense_cents == 8_000
    assert summary.balance_cents == 1_192_000
    assert summary.record_count == 3


def test_monthly_summary_groups_by_category(ctx: ServiceContainer, march_data: User):
    summary = ctx.stats.monthly_summary(march_data.id, "2026-03")
    assert len(summary.expense_by_category) == 1
    item = summary.expense_by_category[0]
    assert item.category_name == "餐饮"
    assert item.total_cents == 8_000
    assert item.count == 2
    assert item.ratio_of(summary.expense_cents) == 1.0


def test_summary_of_empty_month_is_zero(ctx: ServiceContainer, user: User):
    summary = ctx.stats.monthly_summary(user.id, "2026-01")
    assert summary.income_cents == 0
    assert summary.expense_cents == 0
    assert summary.record_count == 0
    assert summary.expense_by_category == []


def test_trend_fills_missing_months(ctx: ServiceContainer, march_data: User):
    points = ctx.stats.trend(march_data.id, months=6, end_month="2026-03")
    assert len(points) == 6
    assert [p.year_month for p in points] == [
        "2025-10",
        "2025-11",
        "2025-12",
        "2026-01",
        "2026-02",
        "2026-03",
    ]
    assert points[0].income_cents == 0
    assert points[-2].expense_cents == 2_000  # 2026-02
    assert points[-1].expense_cents == 8_000  # 2026-03


def test_top_categories_respects_limit(ctx: ServiceContainer, march_data: User):
    top = ctx.stats.top_categories(march_data.id, "2026-03", limit=1)
    assert len(top) == 1
    assert top[0].category_name == "餐饮"


# --------------------------------------------------------------------- 预算
def test_budget_none_when_not_set(ctx: ServiceContainer, march_data: User):
    status = ctx.budgets.status(march_data.id, "2026-03")
    assert status.has_budget is False
    assert status.level == "none"
    assert ctx.budgets.alert_message(status) is None


def test_budget_normal_below_threshold(ctx: ServiceContainer, march_data: User):
    status = ctx.budgets.set_budget(march_data.id, "2026-03", "1000")
    assert status.level == "normal"
    assert status.spent_cents == 8_000
    assert ctx.budgets.alert_message(status) is None


def test_budget_warning_at_80_percent(ctx: ServiceContainer, march_data: User):
    ctx.budgets.set_budget(march_data.id, "2026-03", "100")
    status = ctx.budgets.status(march_data.id, "2026-03")
    assert status.spent_cents == 8_000
    assert status.ratio == 0.8
    assert status.level == "warning"
    assert ctx.budgets.alert_message(status) is not None


def test_budget_exceeded_and_message(ctx: ServiceContainer, march_data: User, expense_category: Category):
    ctx.budgets.set_budget(march_data.id, "2026-03", "50")
    status = ctx.budgets.status(march_data.id, "2026-03")
    assert status.spent_cents == 8_000
    assert status.level == "exceeded"
    assert status.remaining_cents == -3_000
    message = ctx.budgets.alert_message(status)
    assert message is not None and "超预算" in message


def test_budget_zero_clears(ctx: ServiceContainer, march_data: User):
    ctx.budgets.set_budget(march_data.id, "2026-03", "1000")
    assert ctx.budgets.limit(march_data.id, "2026-03") == 100_000
    ctx.budgets.set_budget(march_data.id, "2026-03", "0")
    assert ctx.budgets.limit(march_data.id, "2026-03") == 0


def test_budget_is_month_scoped(ctx: ServiceContainer, march_data: User):
    ctx.budgets.set_budget(march_data.id, "2026-03", "1000")
    assert ctx.budgets.status(march_data.id, "2026-04").has_budget is False


def test_budget_rejects_negative(ctx: ServiceContainer, user: User):
    with pytest.raises(ValidationError):
        ctx.budgets.set_budget(user.id, "2026-03", "-100")
