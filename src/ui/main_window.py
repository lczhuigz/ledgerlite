"""主界面：左侧导航 + 顶部工具条 + 页面栈。"""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src import config
from src.models import User
from src.service.context import ServiceContainer
from src.ui import theme
from src.ui.dialogs import ask_confirm
from src.ui.pages.chart_page import ChartPage
from src.ui.pages.data_page import DataPage
from src.ui.pages.record_page import RecordPage
from src.ui.widgets import MonthSelector
from src.utils.dates import current_month, month_label

NAV_ITEMS = (
    ("记账明细", "逐笔记录收支，支持搜索与编辑"),
    ("图表分析", "看清钱花在了哪里"),
    ("数据管理", "预算、导入导出与备份"),
)


class MainWindow(QMainWindow):
    logout_requested = pyqtSignal()

    def __init__(self, ctx: ServiceContainer, user: User) -> None:
        super().__init__()
        self.ctx = ctx
        self.user = user
        self.setWindowTitle(f"{config.APP_NAME} · {user.username}")
        self.setMinimumSize(1060, 700)
        self.resize(1220, 780)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_sidebar())

        content = QWidget()
        content.setObjectName("root")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(26, 20, 26, 22)
        content_layout.setSpacing(16)
        content_layout.addLayout(self._build_header())
        self.stack = QStackedWidget()
        content_layout.addWidget(self.stack, 1)
        layout.addWidget(content, 1)

        self.pages = [
            RecordPage(ctx, user.id),
            ChartPage(ctx, user.id),
            DataPage(ctx, user.id),
        ]
        for page in self.pages:
            self.stack.addWidget(page)
            page.data_changed.connect(self._on_data_changed)
            page.month_change_requested.connect(self.month_selector.set_month)

        self._current_index = 0
        self.nav_buttons[0].setChecked(True)
        self._show_page(0)

        shortcut_new = QShortcut(QKeySequence("Ctrl+N"), self)
        shortcut_new.activated.connect(self._new_record)
        shortcut_refresh = QShortcut(QKeySequence("F5"), self)
        shortcut_refresh.activated.connect(self._refresh_current)

    # ------------------------------------------------------------------ 侧边栏
    def _build_sidebar(self) -> QWidget:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(216)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 22, 16, 18)
        layout.setSpacing(4)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo = QLabel("轻")
        logo.setFixedSize(34, 34)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet(
            f"background: {theme.ACCENT}; color: #ffffff; border-radius: 9px;"
            "font-size: 16px; font-weight: 700;"
        )
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        brand = QLabel("轻账本")
        brand.setObjectName("brand")
        brand_sub = QLabel("LedgerLite")
        brand_sub.setObjectName("brandSub")
        brand_text.addWidget(brand)
        brand_text.addWidget(brand_sub)
        brand_row.addWidget(logo)
        brand_row.addLayout(brand_text)
        brand_row.addStretch(1)
        layout.addLayout(brand_row)
        layout.addSpacing(18)

        group_label = QLabel("记账管理")
        group_label.setObjectName("navGroup")
        layout.addWidget(group_label)

        self.nav_buttons: list[QPushButton] = []
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        for index, (title, _desc) in enumerate(NAV_ITEMS):
            button = QPushButton(title)
            button.setObjectName("nav")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked, i=index: self._show_page(i))
            self.nav_group.addButton(button, index)
            self.nav_buttons.append(button)
            layout.addWidget(button)

        layout.addStretch(1)

        user_box = QFrame()
        user_box.setStyleSheet(
            "QFrame { background: rgba(255,255,255,0.05); border-radius: 10px; }"
        )
        user_layout = QVBoxLayout(user_box)
        user_layout.setContentsMargins(12, 12, 12, 10)
        user_layout.setSpacing(6)

        user_row = QHBoxLayout()
        user_row.setSpacing(10)
        avatar = QLabel(self.user.username[:1].upper())
        avatar.setFixedSize(32, 32)
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar.setStyleSheet(
            "background: #2b3d55; color: #ffffff; border-radius: 16px;"
            "font-size: 14px; font-weight: 600;"
        )
        name_box = QVBoxLayout()
        name_box.setSpacing(0)
        name = QLabel(self.user.username)
        name.setObjectName("userName")
        hint = QLabel("本地账号")
        hint.setObjectName("userHint")
        name_box.addWidget(name)
        name_box.addWidget(hint)
        user_row.addWidget(avatar)
        user_row.addLayout(name_box)
        user_row.addStretch(1)
        user_layout.addLayout(user_row)

        logout = QPushButton("退出登录")
        logout.setObjectName("linkLight")
        logout.setCursor(Qt.CursorShape.PointingHandCursor)
        logout.clicked.connect(self._logout)
        user_layout.addWidget(logout)

        layout.addWidget(user_box)
        return sidebar

    # ------------------------------------------------------------------ 顶部工具条
    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setSpacing(12)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        self.page_title = QLabel(NAV_ITEMS[0][0])
        self.page_title.setObjectName("pageTitle")
        self.page_sub = QLabel(NAV_ITEMS[0][1])
        self.page_sub.setObjectName("pageSub")
        title_box.addWidget(self.page_title)
        title_box.addWidget(self.page_sub)
        header.addLayout(title_box)
        header.addStretch(1)

        self.today_button = QPushButton("回到本月")
        self.today_button.setObjectName("ghost")
        self.today_button.clicked.connect(self._back_to_today)

        self.month_selector = MonthSelector()
        self.month_selector.monthChanged.connect(self._on_month_changed)

        header.addWidget(self.today_button)
        header.addWidget(self.month_selector)
        return header

    # ------------------------------------------------------------------ 交互
    def _show_page(self, index: int) -> None:
        self._current_index = index
        self.stack.setCurrentIndex(index)
        title, subtitle = NAV_ITEMS[index]
        self.page_title.setText(title)
        self.page_sub.setText(subtitle)
        self.nav_buttons[index].setChecked(True)
        self.pages[index].refresh()

    def _on_month_changed(self, year_month: str) -> None:
        for page in self.pages:
            page.set_month(year_month)

    def _back_to_today(self) -> None:
        self.month_selector.set_month(current_month())
        self._refresh_current()

    def _on_data_changed(self) -> None:
        sender = self.sender()
        for page in self.pages:
            if page is not sender:
                page.refresh()

    def _refresh_current(self) -> None:
        self.pages[self._current_index].refresh()

    def _new_record(self) -> None:
        if self._current_index != 0:
            self._show_page(0)
        self.pages[0].open_new_record()

    def _logout(self) -> None:
        if not ask_confirm(self, "确定退出当前账号吗？", "退出登录"):
            return
        self.ctx.auth.logout()
        self.logout_requested.emit()
        self.close()

    def current_month_label(self) -> str:
        return month_label(self.month_selector.selected_month())
