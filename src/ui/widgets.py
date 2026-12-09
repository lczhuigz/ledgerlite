"""通用界面组件：卡片、统计卡、月份选择器。"""

from __future__ import annotations

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QStyle,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
)

from src.ui import theme
from src.utils.dates import current_month, month_label, shift_month


class Card(QFrame):
    """白底圆角卡片，自带标题区与内容区。"""

    def __init__(self, title: str = "", hint: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)

        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(18, 16, 18, 18)
        self._outer.setSpacing(12)

        self.header = QHBoxLayout()
        self.header.setSpacing(8)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("cardTitle")
        self.hint_label = QLabel(hint)
        self.hint_label.setObjectName("cardHint")
        if title:
            self.header.addWidget(self.title_label)
        self.header.addWidget(self.hint_label)
        self.header.addStretch(1)
        if title or hint:
            self._outer.addLayout(self.header)

        self.body = QVBoxLayout()
        self.body.setSpacing(10)
        self._outer.addLayout(self.body, 1)

    def add_widget(self, widget: QWidget, stretch: int = 0) -> None:
        self.body.addWidget(widget, stretch)

    def add_layout(self, layout, stretch: int = 0) -> None:
        self.body.addLayout(layout, stretch)

    def add_header_widget(self, widget: QWidget) -> None:
        self.header.addWidget(widget)


class StatCard(QFrame):
    """顶部指标卡：标题 + 大号数值 + 说明。"""

    def __init__(
        self, label: str, value: str = "¥0.00", hint: str = "", tone: str = "default"
    ) -> None:
        super().__init__()
        self.setObjectName("card")
        self.setMinimumHeight(96)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)

        self.label = QLabel(label)
        self.label.setObjectName("statLabel")
        self.value = QLabel(value)
        self.value.setObjectName("statValue")
        self.hint = QLabel(hint)
        self.hint.setObjectName("statHint")

        layout.addWidget(self.label)
        layout.addWidget(self.value)
        layout.addWidget(self.hint)
        self.set_tone(tone)

    def set_tone(self, tone: str) -> None:
        colors = {
            "default": theme.TEXT,
            "income": theme.SUCCESS,
            "expense": theme.DANGER,
            "accent": theme.ACCENT,
        }
        self.value.setStyleSheet(f"color: {colors.get(tone, theme.TEXT)};")

    def set_value(self, value: str, tone: str | None = None, hint: str | None = None) -> None:
        self.value.setText(value)
        if tone:
            self.set_tone(tone)
        if hint is not None:
            self.hint.setText(hint)

    def set_hint(self, hint: str) -> None:
        self.hint.setText(hint)


class ComboItemDelegate(QStyledItemDelegate):
    """QComboBox 弹层行绘制器。

    不用 QSS 的 ``selection-background-color``：一旦由样式表接管选中项绘制，
    Qt 会顺带画一圈 1px 焦点边框（就是「选中项外面多一个框」的来源）。
    这里自己画圆角选中块，同时把行高从 24px 提到 32px，更好点。
    """

    ROW_HEIGHT = 32
    H_INSET = 5

    def sizeHint(self, option, index) -> QSize:  # noqa: N802 - Qt 命名
        hint = super().sizeHint(option, index)
        return QSize(hint.width(), self.ROW_HEIGHT)

    def paint(self, painter: QPainter, option, index) -> None:  # noqa: N802
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        rect = option.rect.adjusted(self.H_INSET, 1, -self.H_INSET, -1)

        if selected:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.ACCENT_SOFT))
            painter.drawRoundedRect(rect, 6, 6)

        painter.setPen(QColor(theme.ACCENT if selected else theme.TEXT))
        painter.drawText(
            rect.adjusted(8, 0, -8, 0),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            str(index.data() or ""),
        )
        painter.restore()


def polish_combo(combo: QComboBox, *, visible_items: int = 12) -> None:
    """统一 QComboBox 弹层外观。

    Qt 对 QComboBox 内部列表的「应用级 QSS padding」不生效，选中状态也不要用
    ``selection-background-color``（会带出多余边框），统一交给 :class:`ComboItemDelegate` 绘制。
    """
    view = combo.view()
    # 必须用 QComboBox.setItemDelegate：弹层容器是懒创建的，
    # 直接给 combo.view() 设委托会在弹层出现时被 Qt 换回默认委托。
    combo.setItemDelegate(ComboItemDelegate(combo))
    view.setStyleSheet(
        f"QListView {{ background: {theme.SURFACE}; border: none; outline: 0; }}"
    )
    combo.setMaxVisibleItems(visible_items)


class MonthSelector(QComboBox):
    """月份下拉：过去 N 个月 + 未来 12 个月，支持跳转到任意指定月份。"""

    monthChanged = pyqtSignal(str)

    def __init__(self, months_back: int = 36, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(140)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._build(months_back)
        polish_combo(self, visible_items=12)
        self.currentTextChanged.connect(self._emit_change)

    def _build(self, months_back: int) -> None:
        end = current_month()
        # 未来 12 个月也列出来：偶尔会预记下个月账单，历史数据也可能落在未来月份
        offsets = list(range(-(months_back - 1), 13))
        months = [shift_month(end, offset) for offset in offsets]
        self.blockSignals(True)
        for month in months:
            self.addItem(month_label(month), month)
        self.blockSignals(False)
        self.setCurrentIndex(offsets.index(0))

    def _emit_change(self, _text: str) -> None:
        self.monthChanged.emit(self.selected_month())

    def selected_month(self) -> str:
        data = self.currentData()
        return str(data) if data else current_month()

    def set_month(self, year_month: str) -> None:
        index = self.findData(year_month)
        if index < 0:
            self.addItem(month_label(year_month), year_month)
            index = self.count() - 1
        self.setCurrentIndex(index)


class SectionTitle(QLabel):
    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.setObjectName("pageTitle")


def divider() -> QFrame:
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setStyleSheet(f"color: {theme.BORDER}; background: {theme.BORDER}; max-height: 1px;")
    return line


def hbox(*widgets: QWidget, spacing: int = 8) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setSpacing(spacing)
    for widget in widgets:
        layout.addWidget(widget)
    return layout
