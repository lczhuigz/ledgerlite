"""表格页：本月收支明细，支持增删改查。"""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.models import Record
from src.ui import theme
from src.ui.dialogs import RecordDialog, ask_confirm, show_error
from src.ui.pages.base import BasePage
from src.ui.widgets import Card, StatCard, polish_combo
from src.utils.money import format_cents
from src.utils.validators import type_label

COLUMNS = ("日期", "类型", "分类", "金额", "备注")

# 预算档位排序，用于判断是否「升档」（只在升档时提醒一次）
BUDGET_LEVEL_RANK = {"none": 0, "normal": 1, "warning": 2, "exceeded": 3}


class RecordPage(BasePage):
    def build(self) -> None:
        self._budget_levels: dict[str, str] = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        root.addLayout(self._build_stats())
        root.addWidget(self._build_table_card(), 1)

    # ------------------------------------------------------------------ 顶部指标
    def _build_stats(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(14)
        self.income_card = StatCard("本月收入", tone="income", hint="本月累计")
        self.expense_card = StatCard("本月支出", tone="expense", hint="本月累计")
        self.balance_card = StatCard("本月结余", tone="accent", hint="收入 − 支出")
        self.budget_card = StatCard("预算余额", hint="未设置预算")
        for card in (self.income_card, self.expense_card, self.balance_card, self.budget_card):
            row.addWidget(card, 1)
        return row

    # ------------------------------------------------------------------ 表格卡片
    def _build_table_card(self) -> QWidget:
        self.card = Card("账目明细", "")
        self.card.hint_label.setObjectName("cardHint")

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("search")
        self.search_edit.setPlaceholderText("搜索分类或备注…")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setMaximumWidth(240)
        self.search_edit.textChanged.connect(lambda *_: self.refresh())

        self.type_filter = QComboBox()
        self.type_filter.addItem("全部类型", None)
        self.type_filter.addItem("仅支出", "expense")
        self.type_filter.addItem("仅收入", "income")
        self.type_filter.setMaximumWidth(120)
        polish_combo(self.type_filter, visible_items=6)
        self.type_filter.currentIndexChanged.connect(lambda *_: self.refresh())

        self.add_button = QPushButton("记一笔")
        self.add_button.setObjectName("primary")
        self.add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_button.clicked.connect(self._add_record)

        self.edit_button = QPushButton("编辑")
        self.edit_button.setObjectName("ghost")
        self.edit_button.setEnabled(False)
        self.edit_button.clicked.connect(self._edit_record)

        self.delete_button = QPushButton("删除")
        self.delete_button.setObjectName("ghost")
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(self._delete_record)

        toolbar.addWidget(self.search_edit)
        toolbar.addWidget(self.type_filter)
        toolbar.addStretch(1)
        toolbar.addWidget(self.edit_button)
        toolbar.addWidget(self.delete_button)
        toolbar.addWidget(self.add_button)
        self.card.add_layout(toolbar)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(list(COLUMNS))
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.table.doubleClicked.connect(lambda *_: self._edit_record())
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        self.table.verticalHeader().setDefaultSectionSize(42)

        header = self.table.horizontalHeader()
        header.setHighlightSections(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 108)
        self.table.setColumnWidth(1, 78)
        self.table.setColumnWidth(2, 120)
        self.table.setColumnWidth(3, 130)

        self.empty_hint = self._build_empty_hint()
        self.stack = QStackedWidget()
        self.stack.addWidget(self.table)
        self.stack.addWidget(self.empty_hint)
        self.card.add_widget(self.stack, 1)
        return self.card

    def _build_empty_hint(self) -> QWidget:
        wrapper = QWidget()
        layout = QVBoxLayout(wrapper)
        layout.setContentsMargins(0, 40, 0, 40)
        layout.setSpacing(8)
        layout.addStretch(1)
        title = QLabel("这个月还没有记录")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(f"color: {theme.MUTED}; font-size: 15px; font-weight: 600;")
        subtitle = QLabel("点击右上角「记一笔」，或切换月份查看历史账目")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet(f"color: #9aa4b2; font-size: 12px;")
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addStretch(1)
        return wrapper

    # ------------------------------------------------------------------ 刷新
    def refresh(self) -> None:
        keyword = self.search_edit.text().strip() or None
        record_type = self.type_filter.currentData()

        summary = self.ctx.stats.monthly_summary(self.user_id, self.month)
        self.income_card.set_value(format_cents(summary.income_cents), "income")
        self.expense_card.set_value(format_cents(summary.expense_cents), "expense")
        self.balance_card.set_value(
            format_cents(summary.balance_cents),
            "income" if summary.balance_cents >= 0 else "expense",
        )
        self.expense_card.set_hint(f"共 {summary.record_count} 笔记录")

        status = self.ctx.budgets.status(self.user_id, self.month)
        self._budget_levels[self.month] = status.level
        if status.has_budget:
            self.budget_card.set_value(
                format_cents(status.remaining_cents),
                "income" if status.remaining_cents >= 0 else "expense",
                status.message,
            )
        else:
            self.budget_card.set_value("未设置", "default", "在「数据管理」设置月度预算")

        records = self.ctx.records.list_records(
            self.user_id, month=self.month, record_type=record_type, keyword=keyword
        )
        self._records = records
        self._fill_table(records)

        total = f"共 {len(records)} 条"
        if keyword:
            total += f" · 搜索「{keyword}」"
        self.card.hint_label.setText(total)
        self.stack.setCurrentWidget(self.table if records else self.empty_hint)
        self._on_selection_changed()

    def _fill_table(self, records: list[Record]) -> None:
        self.table.setUpdatesEnabled(False)
        self.table.clearContents()
        self.table.setRowCount(len(records))
        for row, record in enumerate(records):
            date_item = QTableWidgetItem(record.record_date)
            date_item.setForeground(QColor(theme.MUTED))
            date_item.setData(Qt.ItemDataRole.UserRole, record.id)

            is_income = record.type == "income"
            type_item = QTableWidgetItem(type_label(record.type))
            type_item.setForeground(QColor(theme.SUCCESS if is_income else theme.DANGER))

            category_item = QTableWidgetItem(record.category_name)

            sign = "+" if is_income else "−"
            amount_item = QTableWidgetItem(f"{sign}{format_cents(record.amount_cents)}")
            amount_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            amount_item.setForeground(QColor(theme.SUCCESS if is_income else theme.DANGER))

            note_item = QTableWidgetItem(record.note or "—")
            if not record.note:
                note_item.setForeground(QColor("#9aa4b2"))

            for column, item in enumerate(
                (date_item, type_item, category_item, amount_item, note_item)
            ):
                self.table.setItem(row, column, item)
        self.table.setUpdatesEnabled(True)

    def _on_selection_changed(self) -> None:
        has_selection = self._selected_record() is not None
        self.edit_button.setEnabled(has_selection)
        self.delete_button.setEnabled(has_selection)

    def _selected_record(self) -> Record | None:
        row = self.table.currentRow()
        if row < 0 or row >= len(getattr(self, "_records", [])):
            return None
        if not self.table.selectionModel().hasSelection():
            return None
        return self._records[row]

    # ------------------------------------------------------------------ 增删改
    def open_new_record(self) -> None:
        """供主窗口快捷键调用的公开入口。"""
        self._add_record()

    def _add_record(self) -> None:
        dialog = RecordDialog(self.ctx, self.user_id, default_month=self.month, parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted or dialog.saved_record is None:
            return
        record = dialog.saved_record
        previous = self._budget_levels.get(record.month)
        # 记到了别的月份，直接切过去，否则用户会以为「没记上」
        if record.month != self.month:
            self.month_change_requested.emit(record.month)
        self.refresh()
        self.data_changed.emit()
        self._alert_budget(record, previous)

    def _edit_record(self) -> None:
        record = self._selected_record()
        if record is None:
            return
        dialog = RecordDialog(
            self.ctx, self.user_id, record=record, default_month=self.month, parent=self
        )
        if dialog.exec() != QDialog.DialogCode.Accepted or dialog.saved_record is None:
            return
        previous = self._budget_levels.get(dialog.saved_record.month)
        self.refresh()
        self.data_changed.emit()
        self._alert_budget(dialog.saved_record, previous)

    def _delete_record(self) -> None:
        record = self._selected_record()
        if record is None:
            return
        message = (
            f"确定删除这条记录吗？\n\n"
            f"{record.record_date}  {record.category_name}  "
            f"{format_cents(record.amount_cents)}\n\n删除后不可恢复。"
        )
        if not ask_confirm(self, message, "删除确认"):
            return
        try:
            self.ctx.records.delete_record(self.user_id, record.id, confirm=True)
        except Exception as exc:
            show_error(self, getattr(exc, "message", str(exc)), "删除失败")
            return
        self.refresh()
        self.data_changed.emit()

    def _alert_budget(self, record: Record, previous_level: str | None) -> None:
        """预算提示只在「升档」时弹一次。

        以前每次记账都判断一遍，一旦本月已超支，之后每记一笔都会弹窗，
        很容易被误认为「记不上账」。现在 normal -> warning -> exceeded 才提醒。
        """
        if record.type != "expense":
            return
        status = self.ctx.budgets.status(self.user_id, record.month)
        self._budget_levels[record.month] = status.level

        before = BUDGET_LEVEL_RANK.get(previous_level or "normal", 1)
        after = BUDGET_LEVEL_RANK.get(status.level, 0)
        if after > before:
            message = self.ctx.budgets.alert_message(status)
            if message:
                show_error(self, message, "预算提醒")
