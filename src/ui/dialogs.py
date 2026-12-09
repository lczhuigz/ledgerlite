"""对话框：新增/编辑记录、修改密码，以及统一的提示封装。"""

from __future__ import annotations

from datetime import date

from PyQt6.QtCore import QDate, QRegularExpression, Qt
from PyQt6.QtGui import QRegularExpressionValidator
from PyQt6.QtWidgets import (
    QButtonGroup,
    QDateEdit,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.exceptions import LedgerError, ValidationError
from src.models import Record, User
from src.service.context import ServiceContainer
from src.ui import theme
from src.ui.widgets import divider
from src.utils.dates import current_month
from src.utils.validators import AMOUNT_INPUT_PATTERN, validate_record_date


def show_error(parent: QWidget | None, message: str, title: str = "提示") -> None:
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle(title)
    box.setText(message)
    box.setStandardButtons(QMessageBox.StandardButton.Ok)
    box.button(QMessageBox.StandardButton.Ok).setText("知道了")
    box.exec()


def show_info(parent: QWidget | None, message: str, title: str = "提示") -> None:
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Information)
    box.setWindowTitle(title)
    box.setText(message)
    box.setStandardButtons(QMessageBox.StandardButton.Ok)
    box.button(QMessageBox.StandardButton.Ok).setText("好的")
    box.exec()


def ask_confirm(parent: QWidget | None, message: str, title: str = "请确认") -> bool:
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Question)
    box.setWindowTitle(title)
    box.setText(message)
    box.setStandardButtons(
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
    )
    box.setDefaultButton(QMessageBox.StandardButton.No)
    box.button(QMessageBox.StandardButton.Yes).setText("确定")
    box.button(QMessageBox.StandardButton.No).setText("取消")
    return box.exec() == QMessageBox.StandardButton.Yes


class _FormDialog(QDialog):
    """统一对话框骨架：标题 + 表单 + 错误行 + 底部按钮。"""

    def __init__(self, title: str, subtitle: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(420)
        self.setStyleSheet(f"QDialog {{ background: {theme.SURFACE}; }}")

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(14)

        heading = QLabel(title)
        heading.setStyleSheet(
            f"font-size: 18px; font-weight: 700; color: {theme.TEXT};"
        )
        root.addWidget(heading)
        if subtitle:
            sub = QLabel(subtitle)
            sub.setObjectName("cardHint")
            root.addWidget(sub)

        root.addWidget(divider())

        self.form = QVBoxLayout()
        self.form.setSpacing(10)
        root.addLayout(self.form)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet(f"color: {theme.DANGER}; font-size: 12px;")
        self.error_label.setWordWrap(True)
        root.addWidget(self.error_label)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.cancel_button = QPushButton("取消")
        self.cancel_button.setObjectName("ghost")
        self.cancel_button.clicked.connect(self.reject)
        self.submit_button = QPushButton("保存")
        self.submit_button.setObjectName("primary")
        self.submit_button.setDefault(True)
        self.submit_button.clicked.connect(self._on_submit)
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.submit_button)
        root.addLayout(buttons)

        self._submit_handler = None

    def set_submit_handler(self, handler) -> None:
        self._submit_handler = handler

    def _on_submit(self) -> None:
        self.error_label.setText("")
        if self._submit_handler is None:
            self.accept()
            return
        try:
            self._submit_handler()
        except LedgerError as exc:
            self.error_label.setText(exc.message)
        except Exception as exc:  # 兜底：不让界面因未预期异常直接崩溃
            self.error_label.setText(f"操作失败：{exc}")


def _field_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setStyleSheet(f"color: {theme.MUTED}; font-size: 12px;")
    return label


class RecordDialog(_FormDialog):
    """新增 / 编辑记账记录。"""

    def __init__(
        self,
        ctx: ServiceContainer,
        user_id: int,
        record: Record | None = None,
        default_month: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        title = "编辑记录" if record else "记一笔"
        subtitle = "金额、分类、日期为必填项" if not record else f"记录编号 #{record.id}"
        super().__init__(title, subtitle, parent)
        self.ctx = ctx
        self.user_id = user_id
        self.record = record
        self.saved_record: Record | None = None
        self.submit_button.setText("保存修改" if record else "保存")

        # 类型：分段按钮（只有两种，下拉反而多点一次）
        self.form.addWidget(_field_label("类型"))
        type_row = QHBoxLayout()
        type_row.setSpacing(8)
        self.type_group = QButtonGroup(self)
        self.type_group.setExclusive(True)
        for text, value in (("支出", "expense"), ("收入", "income")):
            button = QPushButton(text)
            button.setObjectName("segment")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setProperty("recordType", value)
            self.type_group.addButton(button)
            type_row.addWidget(button, 1)
        self.form.addLayout(type_row)

        # 分类：九宫格，一眼看全，不用再点开弹层
        self.form.addWidget(_field_label("分类"))
        self.category_box = QWidget()
        self.category_box.setMinimumHeight(122)
        self.category_grid = QGridLayout(self.category_box)
        self.category_grid.setContentsMargins(0, 0, 0, 0)
        self.category_grid.setSpacing(8)
        self.category_grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.category_group = QButtonGroup(self)
        self.category_group.setExclusive(True)
        self._category_buttons: dict[int, QPushButton] = {}
        self.form.addWidget(self.category_box)

        # 金额
        self.amount_edit = QLineEdit()
        self.amount_edit.setPlaceholderText("0.00")
        self.amount_edit.setValidator(
            QRegularExpressionValidator(QRegularExpression(AMOUNT_INPUT_PATTERN))
        )
        self.form.addWidget(_field_label("金额（元）"))
        self.form.addWidget(self.amount_edit)

        # 日期
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.form.addWidget(_field_label("日期"))
        self.form.addWidget(self.date_edit)

        # 备注
        self.note_edit = QLineEdit()
        self.note_edit.setPlaceholderText("选填，最多 100 字")
        self.note_edit.setMaxLength(100)
        self.form.addWidget(_field_label("备注"))
        self.form.addWidget(self.note_edit)

        self.type_group.buttonClicked.connect(lambda *_: self._reload_categories())
        self._init_values(default_month)
        self.set_submit_handler(self._save)
        self.amount_edit.setFocus()

    # ------------------------------------------------------------------ 初始化
    def _current_type(self) -> str:
        for button in self.type_group.buttons():
            if button.isChecked():
                return str(button.property("recordType"))
        return "expense"

    def _select_type(self, record_type: str) -> None:
        for button in self.type_group.buttons():
            if button.property("recordType") == record_type:
                button.setChecked(True)
                return

    def _selected_category_id(self) -> int | None:
        for category_id, button in self._category_buttons.items():
            if button.isChecked():
                return category_id
        return None

    def _init_values(self, default_month: str | None) -> None:
        if self.record:
            self._select_type(self.record.type)
            self._reload_categories(self.record.category_id)
            self.amount_edit.setText(f"{self.record.amount_cents / 100:.2f}")
            parsed = QDate.fromString(self.record.record_date, "yyyy-MM-dd")
            self.date_edit.setDate(parsed if parsed.isValid() else QDate.currentDate())
            self.note_edit.setText(self.record.note)
            return

        self._select_type("expense")
        self._reload_categories()
        self.date_edit.setDate(self._default_date(default_month))

    @staticmethod
    def _default_date(default_month: str | None) -> QDate:
        """默认日期：看的是本月就取今天，看的是历史月份就取该月 1 号。"""
        if default_month and default_month != current_month():
            try:
                first_day = validate_record_date(f"{default_month}-01")
                parsed = QDate.fromString(first_day, "yyyy-MM-dd")
                if parsed.isValid():
                    return parsed
            except LedgerError:
                pass
        return QDate.currentDate()

    def _reload_categories(self, keep_id: int | None = None) -> None:
        """按当前类型重建分类格子；keep_id 用于编辑时保留原分类。"""
        while self.category_grid.count():
            item = self.category_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                self.category_group.removeButton(widget)
                # 必须先断开父子关系，否则 deleteLater 生效前旧按钮仍会留在界面上
                widget.setParent(None)
                widget.deleteLater()
        self._category_buttons.clear()

        for index, category in enumerate(self.ctx.categories.list_all(self._current_type())):
            button = QPushButton(category.name)
            button.setObjectName("chip")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setProperty("categoryId", category.id)
            self.category_group.addButton(button)
            self.category_grid.addWidget(button, index // 3, index % 3)
            self._category_buttons[category.id] = button

        target = keep_id if keep_id in self._category_buttons else None
        if target is None and self._category_buttons:
            target = next(iter(self._category_buttons))
        if target is not None:
            self._category_buttons[target].setChecked(True)

    # ------------------------------------------------------------------ 提交
    def _save(self) -> None:
        category_id = self._selected_category_id()
        if category_id is None:
            raise ValidationError("请选择分类")
        amount = self.amount_edit.text().strip()
        note = self.note_edit.text()
        selected_date: date = self.date_edit.date().toPyDate()

        if self.record is None:
            self.saved_record = self.ctx.records.add_record(
                user_id=self.user_id,
                category_id=category_id,
                amount=amount,
                record_date=selected_date,
                note=note,
            )
        else:
            self.saved_record = self.ctx.records.update_record(
                user_id=self.user_id,
                record_id=self.record.id,
                category_id=category_id,
                amount=amount,
                record_date=selected_date,
                note=note,
            )
        self.accept()


class ChangePasswordDialog(_FormDialog):
    """修改登录密码。"""

    def __init__(self, ctx: ServiceContainer, user: User, parent: QWidget | None = None) -> None:
        super().__init__("修改密码", "新密码至少 6 位，请勿使用生日等易猜组合", parent)
        self.ctx = ctx
        self.user = user

        self.old_edit = QLineEdit()
        self.old_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.new_edit = QLineEdit()
        self.new_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_edit = QLineEdit()
        self.confirm_edit.setEchoMode(QLineEdit.EchoMode.Password)

        for label, widget in (
            ("原密码", self.old_edit),
            ("新密码", self.new_edit),
            ("确认新密码", self.confirm_edit),
        ):
            self.form.addWidget(_field_label(label))
            self.form.addWidget(widget)

        self.set_submit_handler(self._save)
        self.old_edit.setFocus()

    def _save(self) -> None:
        if self.new_edit.text() != self.confirm_edit.text():
            raise LedgerError("两次输入的新密码不一致")
        self.ctx.auth.change_password(
            self.user, self.old_edit.text(), self.new_edit.text()
        )
        self.accept()
