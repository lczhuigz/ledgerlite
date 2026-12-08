"""记账服务测试：金额/分类校验、类型跟随分类、删除确认、用户隔离。"""

from __future__ import annotations

import pytest

from src.exceptions import ConfirmRequiredError, NotFoundError, ValidationError
from src.models import Category, User
from src.service.context import ServiceContainer


def test_add_record_uses_category_type(
    ctx: ServiceContainer, user: User, income_category: Category
):
    record = ctx.records.add_record(user.id, income_category.id, "12000", "2026-03-10", "工资")
    assert record.type == "income"
    assert record.amount_cents == 1_200_000
    assert record.category_name == "工资"
    assert record.record_date == "2026-03-10"


def test_amount_is_stored_in_cents(
    ctx: ServiceContainer, user: User, expense_category: Category
):
    record = ctx.records.add_record(user.id, expense_category.id, "0.30", "2026-03-01")
    assert record.amount_cents == 30
    assert ctx.records.get_record(user.id, record.id).amount_cents == 30


def test_category_is_required(ctx: ServiceContainer, user: User):
    with pytest.raises(ValidationError, match="请选择分类"):
        ctx.records.add_record(user.id, None, "10", "2026-03-01")


def test_unknown_category_rejected(ctx: ServiceContainer, user: User):
    with pytest.raises(ValidationError, match="分类不存在"):
        ctx.records.add_record(user.id, 99999, "10", "2026-03-01")


@pytest.mark.parametrize("amount", ["0", "-1", "abc", "1.234", ""])
def test_invalid_amount_rejected(
    ctx: ServiceContainer, user: User, expense_category: Category, amount: str
):
    with pytest.raises(ValidationError):
        ctx.records.add_record(user.id, expense_category.id, amount, "2026-03-01")


def test_delete_requires_confirmation(
    ctx: ServiceContainer, user: User, expense_category: Category
):
    record = ctx.records.add_record(user.id, expense_category.id, "18", "2026-03-02")
    with pytest.raises(ConfirmRequiredError):
        ctx.records.delete_record(user.id, record.id)
    assert ctx.records.count(user.id) == 1

    ctx.records.delete_record(user.id, record.id, confirm=True)
    assert ctx.records.count(user.id) == 0


def test_update_record_changes_amount_and_category(
    ctx: ServiceContainer, user: User, expense_category: Category, income_category: Category
):
    record = ctx.records.add_record(user.id, expense_category.id, "18", "2026-03-02", "午饭")
    updated = ctx.records.update_record(
        user.id, record.id, income_category.id, "99.50", "2026-03-03", "改错了"
    )
    assert updated.amount_cents == 9950
    assert updated.type == "income"
    assert updated.category_name == "工资"
    assert updated.record_date == "2026-03-03"
    assert updated.note == "改错了"


def test_update_missing_record_raises(
    ctx: ServiceContainer, user: User, expense_category: Category
):
    with pytest.raises(NotFoundError):
        ctx.records.update_record(user.id, 123456, expense_category.id, "10", "2026-03-01")


def test_records_are_isolated_between_users(
    ctx: ServiceContainer, user: User, expense_category: Category
):
    other = ctx.auth.register("mallory", "pass1234")
    record = ctx.records.add_record(user.id, expense_category.id, "66", "2026-03-04")

    with pytest.raises(NotFoundError):
        ctx.records.get_record(other.id, record.id)
    with pytest.raises(NotFoundError):
        ctx.records.delete_record(other.id, record.id, confirm=True)
    assert ctx.records.count(user.id) == 1


def test_list_records_filters_by_month_and_keyword(
    ctx: ServiceContainer, user: User, expense_category: Category
):
    ctx.records.add_record(user.id, expense_category.id, "20", "2026-03-01", "早餐")
    ctx.records.add_record(user.id, expense_category.id, "30", "2026-03-15", "晚饭")
    ctx.records.add_record(user.id, expense_category.id, "40", "2026-02-15", "上月的饭")

    march = ctx.records.list_records(user.id, month="2026-03")
    assert len(march) == 2
    assert march[0].record_date == "2026-03-15", "应按日期倒序"

    keyword = ctx.records.list_records(user.id, month="2026-03", keyword="晚")
    assert len(keyword) == 1
    assert keyword[0].note == "晚饭"
