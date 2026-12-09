"""记账对话框的界面逻辑测试（离屏运行，不弹窗）。

守住的回归点：
- 默认选中「支出」与第一个分类，避免用户漏选分类；
- 切换收入/支出会重建分类格子，且不留残余按钮；
- 编辑记录时能回显原分类；
- 保存走的是 service，金额按「分」入库。
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from src.models import Category, User  # noqa: E402
from src.service.context import ServiceContainer  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app


def test_dialog_defaults_to_first_expense_category(
    ctx: ServiceContainer, user: User, qapp
):
    from src.ui.dialogs import RecordDialog

    dialog = RecordDialog(ctx, user.id)
    first = ctx.categories.list_all("expense")[0]

    assert dialog._current_type() == "expense"
    assert dialog._selected_category_id() == first.id
    assert len(dialog._category_buttons) == len(ctx.categories.list_all("expense"))


def test_switching_type_rebuilds_category_grid(ctx: ServiceContainer, user: User, qapp):
    from src.ui.dialogs import RecordDialog

    dialog = RecordDialog(ctx, user.id)
    dialog._select_type("income")
    dialog._reload_categories()

    income_ids = {category.id for category in ctx.categories.list_all("income")}
    assert set(dialog._category_buttons) == income_ids
    assert dialog._selected_category_id() in income_ids


def test_dialog_saves_expense_record(
    ctx: ServiceContainer, user: User, qapp, expense_category: Category
):
    from src.ui.dialogs import RecordDialog

    dialog = RecordDialog(ctx, user.id)
    dialog.amount_edit.setText("23.50")
    dialog.note_edit.setText("界面保存测试")
    dialog._save()

    assert dialog.saved_record is not None
    record = ctx.records.list_records(user.id)[0]
    assert record.amount_cents == 2350
    assert record.type == "expense"
    assert record.note == "界面保存测试"
    assert record.category_id == dialog.saved_record.category_id


def test_dialog_preselects_category_when_editing(
    ctx: ServiceContainer, user: User, qapp, income_category: Category
):
    from src.ui.dialogs import RecordDialog

    record = ctx.records.add_record(user.id, income_category.id, "888", "2026-03-08", "奖金")
    dialog = RecordDialog(ctx, user.id, record=record)

    assert dialog._current_type() == "income"
    assert dialog._selected_category_id() == income_category.id
    assert dialog.amount_edit.text() == "888.00"


def test_default_date_is_today_when_viewing_current_month(
    ctx: ServiceContainer, user: User, qapp
):
    from PyQt6.QtCore import QDate

    from src.ui.dialogs import RecordDialog
    from src.utils.dates import current_month

    dialog = RecordDialog(ctx, user.id, default_month=current_month())
    assert dialog.date_edit.date() == QDate.currentDate()


def test_default_date_is_first_day_when_viewing_other_month(
    ctx: ServiceContainer, user: User, qapp
):
    from src.ui.dialogs import RecordDialog
    from src.utils.dates import current_month, shift_month

    target = shift_month(current_month(), -3)
    dialog = RecordDialog(ctx, user.id, default_month=target)
    assert dialog.date_edit.date().toString("yyyy-MM-dd") == f"{target}-01"


def test_month_selector_covers_past_and_future(qapp):
    """月份下拉要能到达未来月份，否则记到未来的账目会「找不到」。"""
    from src.ui.widgets import MonthSelector
    from src.utils.dates import current_month, shift_month

    selector = MonthSelector()
    current = current_month()
    assert selector.selected_month() == current
    assert selector.findData(shift_month(current, -35)) >= 0
    assert selector.findData(shift_month(current, 12)) >= 0
