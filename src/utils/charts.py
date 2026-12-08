"""matplotlib 视觉规范：中文字体、配色、坐标轴样式。

所有图表必须经过 :func:`apply_chart_style`，保证全局风格一致。
"""

from __future__ import annotations

from typing import Any

INK = "#1f2937"
MUTED = "#6b7280"
GRID = "#e8edf3"
SURFACE = "#ffffff"

INCOME = "#2e9e6b"  # 收入：绿色
EXPENSE = "#e4572e"  # 支出：红橙
ACCENT = "#2f6fed"

PALETTE: tuple[str, ...] = (
    "#2f6fed",
    "#e4572e",
    "#f2a93b",
    "#2e9e6b",
    "#8b5cf6",
    "#ec4899",
    "#0ea5e9",
    "#84cc16",
    "#f97316",
    "#14b8a6",
    "#a855f7",
    "#64748b",
)

CJK_FONTS = [
    "Microsoft YaHei",
    "微软雅黑",
    "SimHei",
    "PingFang SC",
    "Hiragino Sans GB",
    "Noto Sans CJK SC",
    "Source Han Sans SC",
    "WenQuanYi Micro Hei",
    "sans-serif",
]


def apply_chart_style() -> None:
    """设置 rcParams（需在创建 Figure 前调用）。"""
    import matplotlib

    matplotlib.rcParams["font.sans-serif"] = CJK_FONTS
    matplotlib.rcParams["font.family"] = "sans-serif"
    matplotlib.rcParams["axes.unicode_minus"] = False
    matplotlib.rcParams["figure.facecolor"] = SURFACE
    matplotlib.rcParams["axes.facecolor"] = SURFACE
    matplotlib.rcParams["savefig.facecolor"] = SURFACE
    matplotlib.rcParams["axes.edgecolor"] = GRID
    matplotlib.rcParams["axes.labelcolor"] = MUTED
    matplotlib.rcParams["axes.titlecolor"] = INK
    matplotlib.rcParams["text.color"] = INK
    matplotlib.rcParams["xtick.color"] = MUTED
    matplotlib.rcParams["ytick.color"] = MUTED
    matplotlib.rcParams["axes.grid"] = False


def style_axes(ax: Any, *, grid_axis: str | None = "y") -> None:
    """去掉上/右边框，弱化网格与刻度。"""
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(length=0, labelsize=9)
    if grid_axis:
        ax.grid(axis=grid_axis, color=GRID, linewidth=0.8, alpha=0.9)
        ax.set_axisbelow(True)


def color_for(index: int) -> str:
    return PALETTE[index % len(PALETTE)]
