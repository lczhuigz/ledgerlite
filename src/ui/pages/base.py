"""页面基类：统一持有上下文、当前月份与刷新契约。"""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QWidget

from src.service.context import ServiceContainer
from src.utils.dates import current_month


class BasePage(QWidget):
    """所有主页面的父类。

    - ``month`` 由主窗口的月份选择器驱动；
    - ``data_changed`` 用于通知其他页面（记账后图表需要重算）；
    - ``month_change_requested`` 让页面可以请求主窗口切换月份（例如记到了别的月份）。
    """

    data_changed = pyqtSignal()
    month_change_requested = pyqtSignal(str)

    def __init__(self, ctx: ServiceContainer, user_id: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.user_id = user_id
        self.month = current_month()
        self.build()

    # 子类实现
    def build(self) -> None:  # pragma: no cover - 抽象
        raise NotImplementedError

    def refresh(self) -> None:  # pragma: no cover - 抽象
        raise NotImplementedError

    def set_month(self, year_month: str) -> None:
        self.month = year_month
        self.refresh()
