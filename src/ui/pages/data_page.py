"""数据管理页：月度预算、CSV 导入导出、数据库备份、账户安全。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QRegularExpression, Qt, QUrl
from PyQt6.QtGui import QDesktopServices, QRegularExpressionValidator
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.exceptions import LedgerError
from src.ui import theme
from src.ui.dialogs import ChangePasswordDialog, ask_confirm, show_error, show_info
from src.ui.pages.base import BasePage
from src.ui.widgets import Card, divider
from src.utils.dates import month_label
from src.utils.validators import AMOUNT_INPUT_PATTERN
from src.utils.money import format_cents


class DataPage(BasePage):
    def build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        content.setObjectName("scrollContent")
        content.setStyleSheet("QWidget#scrollContent { background: transparent; }")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 6, 8)
        layout.setSpacing(16)
        layout.addWidget(self._build_budget_card())
        layout.addWidget(self._build_transfer_card())
        layout.addWidget(self._build_backup_card())
        layout.addWidget(self._build_account_card())
        layout.addStretch(1)

        scroll.setWidget(content)
        outer.addWidget(scroll)

    # ------------------------------------------------------------------ 预算
    def _build_budget_card(self) -> QWidget:
        card = Card("月度预算", "达到 80% 提醒，超过 100% 判定超支")

        row = QHBoxLayout()
        row.setSpacing(10)
        self.budget_month_label = QLabel(month_label(self.month))
        self.budget_month_label.setStyleSheet(
            f"color: {theme.TEXT}; font-size: 13px; font-weight: 600;"
        )

        self.budget_edit = QLineEdit()
        self.budget_edit.setPlaceholderText("例如 3000")
        self.budget_edit.setValidator(
            QRegularExpressionValidator(QRegularExpression(AMOUNT_INPUT_PATTERN))
        )
        self.budget_edit.setMaximumWidth(180)
        self.budget_edit.returnPressed.connect(self._save_budget)

        self.save_budget_button = QPushButton("保存预算")
        self.save_budget_button.setObjectName("primary")
        self.save_budget_button.clicked.connect(self._save_budget)

        self.clear_budget_button = QPushButton("清除")
        self.clear_budget_button.setObjectName("ghost")
        self.clear_budget_button.clicked.connect(self._clear_budget)

        row.addWidget(self.budget_month_label)
        row.addWidget(self.budget_edit)
        row.addWidget(self.save_budget_button)
        row.addWidget(self.clear_budget_button)
        row.addStretch(1)
        card.add_layout(row)

        self.budget_bar = QProgressBar()
        self.budget_bar.setTextVisible(False)
        self.budget_bar.setFixedHeight(10)
        card.add_widget(self.budget_bar)

        self.budget_status_label = QLabel("尚未设置本月预算")
        self.budget_status_label.setObjectName("cardHint")
        card.add_widget(self.budget_status_label)
        return card

    def _save_budget(self) -> None:
        month = self.month
        try:
            status = self.ctx.budgets.set_budget(self.user_id, month, self.budget_edit.text())
        except LedgerError as exc:
            show_error(self, exc.message, "预算保存失败")
            return
        self._refresh_budget(month)
        self.data_changed.emit()
        level_text = {
            "normal": "当前支出在预算范围内",
            "warning": "本月支出已接近预算上限",
            "exceeded": "本月支出已超出预算",
        }.get(status.level, "预算已更新")
        self.budget_status_label.setText(f"{level_text} · {status.message}")

    def _clear_budget(self) -> None:
        month = self.month
        if not ask_confirm(self, f"确定清除 {month_label(month)} 的预算吗？", "清除预算"):
            return
        self.ctx.budgets.clear_budget(self.user_id, month)
        self._refresh_budget(month)
        self.data_changed.emit()

    def _refresh_budget(self, month: str | None = None) -> None:
        target = month or self.month
        self.budget_month_label.setText(month_label(target))
        status = self.ctx.budgets.status(self.user_id, target)
        if status.has_budget:
            if not self.budget_edit.hasFocus():
                self.budget_edit.setText(f"{status.limit_cents / 100:.2f}")
            self.budget_bar.setValue(int(status.progress * 100))
            color = {
                "normal": theme.ACCENT,
                "warning": theme.WARNING,
                "exceeded": theme.DANGER,
            }[status.level]
            self.budget_bar.setStyleSheet(
                f"QProgressBar::chunk {{ background: {color}; border-radius: 5px; }}"
            )
            self.budget_status_label.setText(
                f"预算 {format_cents(status.limit_cents)}  ·  "
                f"已支出 {format_cents(status.spent_cents)}  ·  "
                f"剩余 {format_cents(status.remaining_cents)}（已用 {status.ratio:.0%}）"
            )
        else:
            if not self.budget_edit.hasFocus():
                self.budget_edit.clear()
            self.budget_bar.setValue(0)
            self.budget_bar.setStyleSheet(
                f"QProgressBar::chunk {{ background: {theme.ACCENT}; border-radius: 5px; }}"
            )
            self.budget_status_label.setText("尚未设置本月预算，支出将不触发预警")

    # ------------------------------------------------------------------ CSV
    def _build_transfer_card(self) -> QWidget:
        card = Card("数据导入导出", "CSV 列：日期,类型,分类,金额,备注")

        row = QHBoxLayout()
        row.setSpacing(10)
        self.export_month_button = QPushButton("导出本月 CSV")
        self.export_month_button.setObjectName("primary")
        self.export_month_button.clicked.connect(lambda: self._export(month_only=True))

        self.export_all_button = QPushButton("导出全部")
        self.export_all_button.clicked.connect(lambda: self._export(month_only=False))

        self.import_button = QPushButton("导入 CSV")
        self.import_button.clicked.connect(self._import)

        row.addWidget(self.export_month_button)
        row.addWidget(self.export_all_button)
        row.addWidget(self.import_button)
        row.addStretch(1)
        card.add_layout(row)

        hint = QLabel(
            "导出文件为 UTF-8 带 BOM，可直接用 Excel 打开；"
            "导入时逐行校验，分类不存在会自动创建，失败行会给出原因。"
        )
        hint.setObjectName("cardHint")
        hint.setWordWrap(True)
        card.add_widget(hint)

        self.transfer_result = QLabel("")
        self.transfer_result.setObjectName("cardHint")
        self.transfer_result.setWordWrap(True)
        card.add_widget(self.transfer_result)
        return card

    def _export(self, *, month_only: bool) -> None:
        month = self.month if month_only else None
        default_name = (
            self.ctx.data.default_export_path(month)
            if month
            else self.ctx.data.export_dir / f"账目_全部_{datetime.now():%Y%m%d}.csv"
        )
        path, _ = QFileDialog.getSaveFileName(
            self, "导出 CSV", str(default_name), "CSV 文件 (*.csv)"
        )
        if not path:
            return
        try:
            target, count = self.ctx.data.export_csv(self.user_id, path, month=month)
        except LedgerError as exc:
            show_error(self, exc.message, "导出失败")
            return
        except Exception as exc:
            show_error(self, f"导出失败：{exc}", "导出失败")
            return
        self.transfer_result.setText(f"已导出 {count} 条记录到 {target}")
        show_info(self, f"已导出 {count} 条记录\n{target}", "导出完成")

    def _import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "选择 CSV 文件", str(self.ctx.data.export_dir), "CSV 文件 (*.csv);;所有文件 (*)"
        )
        if not path:
            return
        if not ask_confirm(
            self,
            "导入会把文件中的记录追加到当前账号，\n不会覆盖已有账目。是否继续？",
            "导入确认",
        ):
            return
        try:
            result = self.ctx.data.import_csv(self.user_id, path)
        except LedgerError as exc:
            show_error(self, exc.message, "导入失败")
            return
        except Exception as exc:
            show_error(self, f"导入失败：{exc}", "导入失败")
            return

        self.refresh()
        self.data_changed.emit()
        self.transfer_result.setText(result.summary)

        message = result.summary
        if result.errors:
            preview = "\n".join(result.errors[:8])
            message += f"\n\n未导入的行：\n{preview}"
            if len(result.errors) > 8:
                message += f"\n… 另有 {len(result.errors) - 8} 行未显示"
        if result.success:
            show_info(self, message, "导入完成")
        else:
            show_error(self, message, "没有导入任何记录")

    # ------------------------------------------------------------------ 备份
    def _build_backup_card(self) -> QWidget:
        card = Card("数据库备份", "")

        row = QHBoxLayout()
        row.setSpacing(10)
        self.backup_button = QPushButton("立即备份")
        self.backup_button.setObjectName("primary")
        self.backup_button.clicked.connect(self._backup)
        self.open_backup_dir_button = QPushButton("打开备份目录")
        self.open_backup_dir_button.setObjectName("ghost")
        self.open_backup_dir_button.clicked.connect(self._open_backup_dir)
        row.addWidget(self.backup_button)
        row.addWidget(self.open_backup_dir_button)
        row.addStretch(1)
        card.add_layout(row)

        self.backup_table = QTableWidget(0, 3)
        self.backup_table.setHorizontalHeaderLabels(["备份时间", "大小", "文件"])
        self.backup_table.verticalHeader().setVisible(False)
        self.backup_table.setShowGrid(False)
        self.backup_table.setAlternatingRowColors(True)
        self.backup_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.backup_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.backup_table.verticalHeader().setDefaultSectionSize(34)
        self.backup_table.setFixedHeight(148)
        header = self.backup_table.horizontalHeader()
        header.setHighlightSections(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.backup_table.setColumnWidth(0, 160)
        self.backup_table.setColumnWidth(1, 90)
        self.backup_table.doubleClicked.connect(lambda *_: self._open_selected_backup())
        card.add_widget(self.backup_table, 1)
        self.backup_card = card
        return card

    def _backup(self) -> None:
        try:
            info = self.ctx.data.backup_database()
        except LedgerError as exc:
            show_error(self, exc.message, "备份失败")
            return
        except Exception as exc:
            show_error(self, f"备份失败：{exc}", "备份失败")
            return
        self._refresh_backups()
        show_info(self, f"备份完成\n{info.path}\n大小 {info.size_text}", "备份成功")

    def _refresh_backups(self) -> None:
        backups = self.ctx.data.list_backups()
        self.backup_table.setUpdatesEnabled(False)
        self.backup_table.clearContents()
        self.backup_table.setRowCount(len(backups))
        for row, info in enumerate(backups):
            time_item = QTableWidgetItem(info.created_at)
            time_item.setData(Qt.ItemDataRole.UserRole, str(info.path))
            size_item = QTableWidgetItem(info.size_text)
            size_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            path_item = QTableWidgetItem(info.path.name)
            path_item.setToolTip(str(info.path))
            for column, cell in enumerate((time_item, size_item, path_item)):
                self.backup_table.setItem(row, column, cell)
        self.backup_table.setUpdatesEnabled(True)
        if hasattr(self, "backup_card"):
            self.backup_card.hint_label.setText(
                f"共 {len(backups)} 个备份 · 保存在 backups/"
                if backups
                else "还没有备份，建议每周备份一次"
            )

    def _open_backup_dir(self) -> None:
        directory = self.ctx.data.backup_dir
        directory.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory)))

    def _open_selected_backup(self) -> None:
        row = self.backup_table.currentRow()
        if row < 0:
            return
        item = self.backup_table.item(row, 0)
        if item is None:
            return
        path = Path(str(item.data(Qt.ItemDataRole.UserRole)))
        if path.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))

    # ------------------------------------------------------------------ 账户
    def _build_account_card(self) -> QWidget:
        card = Card("账户安全", "")
        row = QHBoxLayout()
        row.setSpacing(10)

        self.account_label = QLabel("当前账号：-")
        self.account_label.setStyleSheet(f"color: {theme.MUTED}; font-size: 12px;")
        self.change_password_button = QPushButton("修改密码")
        self.change_password_button.clicked.connect(self._change_password)

        row.addWidget(self.account_label)
        row.addStretch(1)
        row.addWidget(self.change_password_button)
        card.add_layout(row)
        card.add_widget(divider())

        storage = QLabel(f"数据库文件：{self.ctx.db.path}")
        storage.setObjectName("cardHint")
        storage.setWordWrap(True)
        card.add_widget(storage)
        return card

    def _change_password(self) -> None:
        user = self.ctx.auth.current_user
        if user is None:
            return
        dialog = ChangePasswordDialog(self.ctx, user, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            show_info(self, "密码已更新，下次登录请使用新密码", "修改成功")

    # ------------------------------------------------------------------ 刷新
    def refresh(self) -> None:
        self._refresh_budget(self.month)
        self._refresh_backups()
        user = self.ctx.auth.current_user
        if user and hasattr(self, "account_label"):
            self.account_label.setText(f"当前账号：{user.username}")

    def set_month(self, year_month: str) -> None:
        self.month = year_month
        self._refresh_budget(year_month)
