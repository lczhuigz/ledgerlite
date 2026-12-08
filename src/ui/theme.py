"""视觉主题：配色、字体、全局 QSS。

改颜色只改这里，不要在页面里写死色值。
"""

from __future__ import annotations

BG = "#f4f6fa"
SURFACE = "#ffffff"
SIDEBAR = "#182231"
SIDEBAR_TEXT = "#93a1b5"
BORDER = "#e5eaf2"
TEXT = "#111827"
MUTED = "#6b7280"
ACCENT = "#2f6fed"
ACCENT_DARK = "#2559d0"
ACCENT_SOFT = "#eaf1ff"
SUCCESS = "#2e9e6b"
SUCCESS_SOFT = "#e8f6ef"
DANGER = "#e4572e"
DANGER_SOFT = "#fdeee9"
WARNING = "#b45309"
WARNING_SOFT = "#fdf3e3"

FONT_FAMILY = '"Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", sans-serif'


def stylesheet() -> str:
    return f"""
    * {{
        font-family: {FONT_FAMILY};
        outline: none;
    }}
    QWidget {{
        color: {TEXT};
        font-size: 13px;
    }}
    QWidget#root, QMainWindow, QDialog {{
        background: {BG};
    }}

    /* ---------- 侧边栏 ---------- */
    QFrame#sidebar {{
        background: {SIDEBAR};
        border: none;
    }}
    QLabel#brand {{
        color: #ffffff;
        font-size: 19px;
        font-weight: 700;
        letter-spacing: 1px;
    }}
    QLabel#brandSub {{
        color: {SIDEBAR_TEXT};
        font-size: 11px;
    }}
    QLabel#navGroup {{
        color: #5f7189;
        font-size: 11px;
        font-weight: 600;
        padding: 14px 14px 6px 14px;
    }}
    QPushButton#nav {{
        text-align: left;
        padding: 10px 14px;
        border: none;
        border-radius: 8px;
        color: {SIDEBAR_TEXT};
        font-size: 14px;
        background: transparent;
    }}
    QPushButton#nav:hover {{
        background: rgba(255, 255, 255, 0.07);
        color: #ffffff;
    }}
    QPushButton#nav:checked {{
        background: {ACCENT};
        color: #ffffff;
        font-weight: 600;
    }}
    QLabel#userName {{
        color: #ffffff;
        font-size: 13px;
        font-weight: 600;
    }}
    QLabel#userHint {{
        color: #6d7d92;
        font-size: 11px;
    }}
    QPushButton#linkLight {{
        border: none;
        background: transparent;
        color: {SIDEBAR_TEXT};
        font-size: 12px;
        text-align: left;
        padding: 4px 0;
    }}
    QPushButton#linkLight:hover {{
        color: #ffffff;
    }}

    /* ---------- 卡片 ---------- */
    QFrame#card {{
        background: {SURFACE};
        border: 1px solid {BORDER};
        border-radius: 12px;
    }}
    QLabel#cardTitle {{
        font-size: 14px;
        font-weight: 700;
        color: {TEXT};
    }}
    QLabel#cardHint {{
        font-size: 12px;
        color: {MUTED};
    }}
    QLabel#statLabel {{
        font-size: 12px;
        color: {MUTED};
    }}
    QLabel#statValue {{
        font-size: 24px;
        font-weight: 700;
    }}
    QLabel#statHint {{
        font-size: 11px;
        color: {MUTED};
    }}

    /* ---------- 页头 ---------- */
    QLabel#pageTitle {{
        font-size: 22px;
        font-weight: 700;
        color: {TEXT};
    }}
    QLabel#pageSub {{
        font-size: 12px;
        color: {MUTED};
    }}
    QLabel#badge {{
        background: {ACCENT_SOFT};
        color: {ACCENT};
        border-radius: 9px;
        padding: 2px 10px;
        font-size: 11px;
        font-weight: 600;
    }}

    /* ---------- 输入控件 ---------- */
    QLineEdit, QComboBox, QDateEdit, QSpinBox, QDoubleSpinBox {{
        background: {SURFACE};
        border: 1px solid #dde4ee;
        border-radius: 8px;
        padding: 8px 12px;
        min-height: 20px;
        selection-background-color: {ACCENT_SOFT};
        selection-color: {TEXT};
    }}
    QLineEdit:focus, QComboBox:focus, QDateEdit:focus {{
        border: 1px solid {ACCENT};
    }}
    QLineEdit:disabled, QComboBox:disabled {{
        background: #f1f4f9;
        color: #9aa4b2;
    }}
    QLineEdit#search {{
        padding-left: 12px;
    }}
    QComboBox::drop-down {{
        border: none;
        width: 26px;
    }}
    QComboBox QAbstractItemView {{
        background: {SURFACE};
        border: none;
        padding: 0;
        outline: 0;
        selection-background-color: {ACCENT_SOFT};
        selection-color: {TEXT};
    }}
    QComboBox QAbstractItemView::item {{
        min-height: 32px;
        padding: 0 12px;
        border: none;
    }}
    QComboBox QAbstractItemView::item:selected {{
        background: {ACCENT_SOFT};
        color: {TEXT};
        border: none;
    }}
    QDateEdit::drop-down {{
        border: none;
        width: 26px;
    }}
    QCalendarWidget QWidget {{
        alternate-background-color: #f7f9fc;
    }}
    QCalendarWidget QAbstractItemView:enabled {{
        selection-background-color: {ACCENT};
        selection-color: #ffffff;
    }}

    /* ---------- 按钮 ---------- */
    QPushButton {{
        background: {SURFACE};
        border: 1px solid #dde4ee;
        border-radius: 8px;
        padding: 8px 16px;
        color: {TEXT};
        font-weight: 500;
    }}
    QPushButton:hover {{
        border-color: #c6d1e2;
        background: #f8fafd;
    }}
    QPushButton:pressed {{
        background: #eef2f9;
    }}
    QPushButton:disabled {{
        color: #a9b3c1;
        background: #f2f4f8;
        border-color: #e6eaf1;
    }}
    QPushButton#primary {{
        background: {ACCENT};
        border: 1px solid {ACCENT};
        color: #ffffff;
        font-weight: 600;
        padding: 9px 20px;
    }}
    QPushButton#primary:hover {{
        background: {ACCENT_DARK};
        border-color: {ACCENT_DARK};
    }}
    QPushButton#primary:pressed {{
        background: #1e4cbb;
    }}
    QPushButton#danger {{
        background: {DANGER};
        border: 1px solid {DANGER};
        color: #ffffff;
        font-weight: 600;
    }}
    QPushButton#danger:hover {{
        background: #c9491f;
        border-color: #c9491f;
    }}
    QPushButton#ghost {{
        background: transparent;
        border: 1px solid {BORDER};
        color: {MUTED};
    }}
    QPushButton#ghost:hover {{
        color: {TEXT};
        border-color: #c6d1e2;
        background: #f8fafd;
    }}
    QPushButton#link {{
        background: transparent;
        border: none;
        color: {ACCENT};
        padding: 2px 4px;
        font-weight: 600;
    }}
    QPushButton#link:hover {{
        color: {ACCENT_DARK};
        text-decoration: underline;
    }}

    /* 分段按钮（支出/收入切换） */
    QPushButton#segment {{
        background: {SURFACE};
        border: 1px solid #dde4ee;
        border-radius: 8px;
        padding: 8px 0;
        color: {MUTED};
        font-weight: 500;
    }}
    QPushButton#segment:hover {{
        border-color: #c6d1e2;
        background: #f8fafd;
    }}
    QPushButton#segment:checked {{
        background: {ACCENT_SOFT};
        border: 1px solid {ACCENT};
        color: {ACCENT};
        font-weight: 700;
    }}

    /* 分类格子 */
    QPushButton#chip {{
        background: {SURFACE};
        border: 1px solid {BORDER};
        border-radius: 8px;
        padding: 7px 10px;
        color: #374151;
    }}
    QPushButton#chip:hover {{
        border-color: #c6d1e2;
        background: #f8fafd;
    }}
    QPushButton#chip:checked {{
        background: {ACCENT_SOFT};
        border: 1px solid {ACCENT};
        color: {ACCENT};
        font-weight: 600;
    }}

    /* ---------- 表格 ---------- */
    QTableWidget, QTableView {{
        background: {SURFACE};
        border: none;
        gridline-color: #f1f5f9;
        selection-background-color: {ACCENT_SOFT};
        selection-color: {TEXT};
        alternate-background-color: #fbfcfe;
    }}
    QTableWidget::item, QTableView::item {{
        padding: 6px 8px;
        border-bottom: 1px solid #f2f5f9;
    }}
    QTableWidget::item:selected, QTableView::item:selected {{
        background: {ACCENT_SOFT};
        color: {TEXT};
    }}
    QHeaderView::section {{
        background: #f8fafc;
        color: {MUTED};
        border: none;
        border-bottom: 1px solid {BORDER};
        padding: 9px 8px;
        font-size: 12px;
        font-weight: 600;
    }}
    QTableCornerButton::section {{
        background: #f8fafc;
        border: none;
    }}

    /* ---------- 其他 ---------- */
    QProgressBar {{
        background: #eef2f8;
        border: none;
        border-radius: 5px;
        height: 10px;
        text-align: center;
    }}
    QProgressBar::chunk {{
        background: {ACCENT};
        border-radius: 5px;
    }}
    QScrollArea {{
        border: none;
        background: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 10px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: #cfd8e6;
        border-radius: 5px;
        min-height: 30px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: #b6c2d4;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 10px;
    }}
    QScrollBar::handle:horizontal {{
        background: #cfd8e6;
        border-radius: 5px;
        min-width: 30px;
    }}
    QToolTip {{
        background: {SIDEBAR};
        color: #ffffff;
        border: none;
        padding: 6px 8px;
        border-radius: 6px;
    }}
    QMessageBox {{
        background: {SURFACE};
    }}
    QMessageBox QLabel {{
        color: {TEXT};
        font-size: 13px;
    }}
    """
