"""登录 / 注册页面。

首次启动（库中无用户）自动切到注册模式，降低上手门槛。
"""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src import __version__, config
from src.exceptions import LedgerError
from src.models import User
from src.service.context import ServiceContainer
from src.ui import theme


class LoginWindow(QWidget):
    logged_in = pyqtSignal(object)  # User

    def __init__(self, ctx: ServiceContainer) -> None:
        super().__init__()
        self.ctx = ctx
        self._mode = "login"
        self.setWindowTitle(f"{config.APP_NAME} · 登录")
        self.setMinimumSize(880, 540)
        self.resize(940, 580)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_brand_panel(), 4)
        root.addWidget(self._build_form_panel(), 6)

        if ctx.users.count() == 0:
            self._switch_mode("register")
        else:
            self._switch_mode("login")

    # ------------------------------------------------------------------ 左侧品牌区
    def _build_brand_panel(self) -> QWidget:
        panel = QFrame()
        panel.setStyleSheet(
            "QFrame { background: qlineargradient(x1:0, y1:0, x2:1, y2:1,"
            " stop:0 #182231, stop:1 #263d59); border: none; }"
            "QLabel { background: transparent; }"
        )
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(40, 44, 40, 40)
        layout.setSpacing(0)

        logo = QLabel("轻")
        logo.setFixedSize(52, 52)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet(
            f"background: {theme.ACCENT}; color: #ffffff; border-radius: 14px;"
            "font-size: 24px; font-weight: 700;"
        )
        layout.addWidget(logo)
        layout.addSpacing(22)

        name = QLabel("轻账本")
        name.setStyleSheet(
            "color: #ffffff; font-size: 30px; font-weight: 700; letter-spacing: 2px;"
        )
        layout.addWidget(name)

        english = QLabel("LedgerLite")
        english.setStyleSheet(
            "color: #7f93ab; font-size: 13px; letter-spacing: 3px; margin-top: 4px;"
        )
        layout.addWidget(english)
        layout.addSpacing(26)

        slogan = QLabel("把每一笔都记清楚，\n让钱花得明白一点。")
        slogan.setStyleSheet("color: #c9d5e5; font-size: 15px; line-height: 180%;")
        layout.addWidget(slogan)
        layout.addSpacing(34)

        for title, desc in (
            ("本地存储", "账目只保存在本机 SQLite，不上传云端"),
            ("预算预警", "月度预算用到 80% 提醒，超支立刻告警"),
            ("收支可视", "饼图看结构，柱状图看趋势"),
        ):
            item = QVBoxLayout()
            item.setSpacing(2)
            title_label = QLabel(f"· {title}")
            title_label.setStyleSheet("color: #ffffff; font-size: 13px; font-weight: 600;")
            desc_label = QLabel(f"   {desc}")
            desc_label.setStyleSheet("color: #7f93ab; font-size: 12px;")
            item.addWidget(title_label)
            item.addWidget(desc_label)
            layout.addLayout(item)
            layout.addSpacing(14)

        layout.addStretch(1)
        version = QLabel(f"v{__version__}  ·  Python + PyQt6 + SQLite")
        version.setStyleSheet("color: #56677d; font-size: 11px;")
        layout.addWidget(version)
        panel.setMinimumWidth(340)
        return panel

    # ------------------------------------------------------------------ 右侧表单区
    def _build_form_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("loginForm")
        panel.setStyleSheet(f"QWidget#loginForm {{ background: {theme.SURFACE}; }}")
        outer = QVBoxLayout(panel)
        outer.setContentsMargins(64, 48, 64, 36)
        outer.setSpacing(0)
        outer.addStretch(1)

        self.heading = QLabel("欢迎回来")
        self.heading.setStyleSheet(
            f"color: {theme.TEXT}; font-size: 26px; font-weight: 700;"
        )
        outer.addWidget(self.heading)

        self.subheading = QLabel("登录后继续管理你的账目")
        self.subheading.setStyleSheet(
            f"color: {theme.MUTED}; font-size: 13px; margin-top: 8px;"
        )
        outer.addWidget(self.subheading)
        outer.addSpacing(28)

        outer.addWidget(self._field_label("用户名"))
        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText("3-20 位字母、数字、下划线或中文")
        self.username_edit.setMinimumHeight(40)
        outer.addWidget(self.username_edit)
        outer.addSpacing(14)

        outer.addWidget(self._field_label("密码"))
        self.password_edit = QLineEdit()
        self.password_edit.setPlaceholderText("至少 6 位")
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setMinimumHeight(40)
        outer.addWidget(self.password_edit)

        self.confirm_label = self._field_label("确认密码")
        self.confirm_edit = QLineEdit()
        self.confirm_edit.setPlaceholderText("再输入一次密码")
        self.confirm_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_edit.setMinimumHeight(40)
        outer.addSpacing(14)
        outer.addWidget(self.confirm_label)
        outer.addWidget(self.confirm_edit)

        self.error_label = QLabel("")
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet(
            f"color: {theme.DANGER}; font-size: 12px; margin-top: 10px;"
        )
        outer.addWidget(self.error_label)

        self.submit_button = QPushButton("登 录")
        self.submit_button.setObjectName("primary")
        self.submit_button.setMinimumHeight(42)
        self.submit_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.submit_button.clicked.connect(self._submit)
        outer.addSpacing(8)
        outer.addWidget(self.submit_button)

        switch_row = QHBoxLayout()
        switch_row.setSpacing(4)
        switch_row.addStretch(1)
        self.switch_hint = QLabel("还没有账号？")
        self.switch_hint.setStyleSheet(f"color: {theme.MUTED}; font-size: 12px;")
        self.switch_button = QPushButton("立即注册")
        self.switch_button.setObjectName("link")
        self.switch_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.switch_button.clicked.connect(self._toggle_mode)
        switch_row.addWidget(self.switch_hint)
        switch_row.addWidget(self.switch_button)
        switch_row.addStretch(1)
        outer.addSpacing(14)
        outer.addLayout(switch_row)

        outer.addStretch(1)
        footer = QLabel(f"数据存储位置：{config.DB_PATH}")
        footer.setStyleSheet(f"color: #9aa4b2; font-size: 11px;")
        footer.setWordWrap(True)
        outer.addWidget(footer)

        for edit in (self.username_edit, self.password_edit, self.confirm_edit):
            edit.returnPressed.connect(self._submit)
        return panel

    @staticmethod
    def _field_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setStyleSheet(
            f"color: {theme.MUTED}; font-size: 12px; font-weight: 600; margin-bottom: 6px;"
        )
        return label

    # ------------------------------------------------------------------ 交互
    def _toggle_mode(self) -> None:
        self._switch_mode("register" if self._mode == "login" else "login")

    def _switch_mode(self, mode: str) -> None:
        self._mode = mode
        registering = mode == "register"
        self.heading.setText("创建账号" if registering else "欢迎回来")
        self.subheading.setText(
            "只需用户名和密码，数据全部留在本机"
            if registering
            else "登录后继续管理你的账目"
        )
        self.submit_button.setText("注 册" if registering else "登 录")
        self.confirm_label.setVisible(registering)
        self.confirm_edit.setVisible(registering)
        self.switch_hint.setText("已有账号？" if registering else "还没有账号？")
        self.switch_button.setText("去登录" if registering else "立即注册")
        self.error_label.setText("")
        (self.confirm_edit if registering else self.username_edit).setFocus()

    def _submit(self) -> None:
        self.error_label.setText("")
        username = self.username_edit.text()
        password = self.password_edit.text()
        try:
            if self._mode == "register":
                user = self.ctx.auth.register(username, password, self.confirm_edit.text())
                self.ctx.auth.login(user.username, password)
            else:
                user = self.ctx.auth.login(username, password)
        except LedgerError as exc:
            self.error_label.setText(exc.message)
            return
        except Exception as exc:  # 数据库异常等兜底
            self.error_label.setText(f"登录失败：{exc}")
            return
        self._on_success(user)

    def _on_success(self, user: User) -> None:
        self.password_edit.clear()
        self.confirm_edit.clear()
        self.logged_in.emit(user)
        self.close()
