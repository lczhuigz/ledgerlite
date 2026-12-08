"""图表页：本月支出结构（饼图）+ 近 6 个月收支（柱状图）+ 分类明细。"""

from __future__ import annotations

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.ui import theme
from src.ui.pages.base import BasePage
from src.ui.widgets import Card
from src.utils import charts
from src.utils.dates import short_month_label
from src.utils.money import format_cents

TREND_MONTHS = 6


class ChartPage(BasePage):
    def build(self) -> None:
        charts.apply_chart_style()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        top = QHBoxLayout()
        top.setSpacing(16)
        top.addWidget(self._build_pie_card(), 1)
        top.addWidget(self._build_bar_card(), 1)
        root.addLayout(top, 3)
        root.addWidget(self._build_detail_card(), 2)

    # ------------------------------------------------------------------ 饼图
    def _build_pie_card(self) -> QWidget:
        card = Card("本月支出结构", "按分类占比")
        self.pie_figure = Figure(figsize=(4.6, 3.4), dpi=100, facecolor=theme.SURFACE)
        self.pie_canvas = FigureCanvas(self.pie_figure)
        self.pie_canvas.setMinimumHeight(300)
        card.add_widget(self.pie_canvas, 1)
        return card

    # ------------------------------------------------------------------ 柱状图
    def _build_bar_card(self) -> QWidget:
        card = Card("近 6 个月收支", "单位：元")
        self.bar_figure = Figure(figsize=(4.6, 3.4), dpi=100, facecolor=theme.SURFACE)
        self.bar_canvas = FigureCanvas(self.bar_figure)
        self.bar_canvas.setMinimumHeight(300)
        card.add_widget(self.bar_canvas, 1)
        return card

    # ------------------------------------------------------------------ 明细表
    def _build_detail_card(self) -> QWidget:
        self.detail_card = Card("分类明细", "")
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["分类", "金额", "占比", "笔数"])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setDefaultSectionSize(34)
        header = self.table.horizontalHeader()
        header.setHighlightSections(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in (1, 2, 3):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(1, 140)
        self.table.setColumnWidth(2, 90)
        self.table.setColumnWidth(3, 80)
        self.detail_card.add_widget(self.table, 1)
        return self.detail_card

    # ------------------------------------------------------------------ 刷新
    def refresh(self) -> None:
        summary = self.ctx.stats.monthly_summary(self.user_id, self.month)
        self._draw_pie(summary)
        self._draw_bars()
        self._fill_detail(summary)

    def _draw_pie(self, summary) -> None:
        figure = self.pie_figure
        figure.clear()
        ax = figure.add_subplot(111)
        ax.set_facecolor(theme.SURFACE)

        stats = [item for item in summary.expense_by_category if item.total_cents > 0]
        if not stats:
            ax.axis("off")
            ax.text(
                0.5,
                0.5,
                "本月暂无支出记录",
                ha="center",
                va="center",
                fontsize=12,
                color=charts.MUTED,
                transform=ax.transAxes,
            )
            figure.subplots_adjust(left=0.02, right=0.98, top=0.98, bottom=0.04)
            self.pie_canvas.draw_idle()
            return

        total = sum(item.total_cents for item in stats)
        values = [item.total_cents / 100 for item in stats]
        colors = [charts.color_for(index) for index in range(len(stats))]
        labels = [item.category_name for item in stats]

        wedges, _texts, autotexts = ax.pie(
            values,
            colors=colors,
            startangle=90,
            counterclock=False,
            wedgeprops={"width": 0.42, "edgecolor": theme.SURFACE, "linewidth": 2},
            autopct=lambda pct: f"{pct:.0f}%" if pct >= 5 else "",
            pctdistance=0.79,
            textprops={"fontsize": 8.5, "color": "#ffffff", "fontweight": "bold"},
        )
        for text in autotexts:
            text.set_color("#ffffff")

        ax.text(
            0,
            0.08,
            format_cents(total),
            ha="center",
            va="center",
            fontsize=13,
            fontweight="bold",
            color=charts.INK,
        )
        ax.text(0, -0.16, "总支出", ha="center", va="center", fontsize=9, color=charts.MUTED)
        ax.set_aspect("equal")

        legend_labels = []
        for item in stats:
            share = item.total_cents / total
            text = "<1%" if 0 < share < 0.01 else f"{share:.0%}"
            legend_labels.append(f"{item.category_name}  {text}")
        ax.legend(
            wedges,
            legend_labels,
            loc="center left",
            bbox_to_anchor=(1.0, 0.5),
            frameon=False,
            fontsize=8.5,
            labelcolor=charts.INK,
            handlelength=1.0,
            handletextpad=0.5,
            borderaxespad=0.2,
        )
        figure.subplots_adjust(left=0.01, right=0.66, top=0.98, bottom=0.03)
        self.pie_canvas.draw_idle()

    def _draw_bars(self) -> None:
        figure = self.bar_figure
        figure.clear()
        ax = figure.add_subplot(111)
        ax.set_facecolor(theme.SURFACE)

        points = self.ctx.stats.trend(self.user_id, TREND_MONTHS, self.month)
        labels = [short_month_label(point.year_month) for point in points]
        income = [point.income_cents / 100 for point in points]
        expense = [point.expense_cents / 100 for point in points]

        if not any(income) and not any(expense):
            ax.axis("off")
            ax.text(
                0.5,
                0.5,
                "近 6 个月暂无数据",
                ha="center",
                va="center",
                fontsize=12,
                color=charts.MUTED,
                transform=ax.transAxes,
            )
            figure.subplots_adjust(left=0.02, right=0.98, top=0.98, bottom=0.04)
            self.bar_canvas.draw_idle()
            return

        positions = list(range(len(labels)))
        width = 0.36
        bars_income = ax.bar(
            [x - width / 2 for x in positions],
            income,
            width,
            label="收入",
            color=charts.INCOME,
            zorder=3,
        )
        bars_expense = ax.bar(
            [x + width / 2 for x in positions],
            expense,
            width,
            label="支出",
            color=charts.EXPENSE,
            zorder=3,
        )

        ax.set_xticks(positions)
        ax.set_xticklabels(labels)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _pos: f"{value:,.0f}"))
        charts.style_axes(ax, grid_axis="y")
        ax.set_ylim(0, max(max(income), max(expense)) * 1.26 or 1)
        ax.legend(
            loc="upper right",
            frameon=False,
            fontsize=9,
            ncol=2,
            handlelength=1.0,
            columnspacing=1.2,
        )

        for bars in (bars_income, bars_expense):
            for bar in bars:
                height = bar.get_height()
                if height <= 0:
                    continue
                ax.annotate(
                    f"{height:,.0f}",
                    xy=(bar.get_x() + bar.get_width() / 2, height),
                    xytext=(0, 6),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=7.5,
                    color=charts.MUTED,
                    zorder=6,
                    clip_on=False,
                )

        figure.subplots_adjust(left=0.14, right=0.97, top=0.92, bottom=0.12)
        self.bar_canvas.draw_idle()

    def _fill_detail(self, summary) -> None:
        stats = summary.expense_by_category
        total = summary.expense_cents
        self.table.setUpdatesEnabled(False)
        self.table.clearContents()
        self.table.setRowCount(len(stats))
        for row, item in enumerate(stats):
            name = QTableWidgetItem(item.category_name)
            amount = QTableWidgetItem(format_cents(item.total_cents))
            amount.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            share = QTableWidgetItem(
                f"{item.ratio_of(total):.1%}" if total else "0.0%"
            )
            share.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            count = QTableWidgetItem(str(item.count))
            count.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            for column, cell in enumerate((name, amount, share, count)):
                self.table.setItem(row, column, cell)
        self.table.setUpdatesEnabled(True)

        if stats:
            top_item = stats[0]
            hint = (
                f"本月支出 {format_cents(total)}，"
                f"最大类别 {top_item.category_name}（{top_item.ratio_of(total):.0%}）"
            )
        else:
            hint = "本月还没有支出记录"
        self.detail_card.hint_label.setText(hint)
