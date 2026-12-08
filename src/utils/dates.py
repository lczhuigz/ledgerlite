"""日期与月份工具。

账本里所有「按月」语义都用 ``YYYY-MM`` 字符串表达，便于 SQL 直接比较与索引。
"""

from __future__ import annotations

from datetime import date

from src.exceptions import ValidationError
from src.utils.validators import validate_month


def today() -> date:
    return date.today()


def current_month() -> str:
    return today().strftime("%Y-%m")


def month_of(value: date) -> str:
    return value.strftime("%Y-%m")


def shift_month(year_month: str, delta: int) -> str:
    """月份加减，例如 shift_month("2026-01", -1) == "2025-12"。"""
    ym = validate_month(year_month)
    year, month = int(ym[:4]), int(ym[5:])
    index = year * 12 + (month - 1) + delta
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def recent_months(end_month: str, count: int = 6) -> list[str]:
    """返回以 end_month 结尾、按时间升序排列的 count 个月份。"""
    if count <= 0:
        return []
    ym = validate_month(end_month)
    return [shift_month(ym, offset) for offset in range(-(count - 1), 1)]


def month_label(year_month: str) -> str:
    """``2026-12`` -> ``2026年12月``。"""
    ym = validate_month(year_month)
    return f"{ym[:4]}年{int(ym[5:])}月"


def short_month_label(year_month: str) -> str:
    """``2026-12`` -> ``12月``（年份变化时用于紧凑坐标轴）。"""
    ym = validate_month(year_month)
    return f"{int(ym[5:])}月"


def month_bounds(year_month: str) -> tuple[str, str]:
    """返回该月的闭开区间 ``(首日, 次月首日)``，用于 ``>= AND <`` 查询。"""
    ym = validate_month(year_month)
    start = f"{ym}-01"
    end = f"{shift_month(ym, 1)}-01"
    return start, end


def parse_date(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"无法解析日期：{text}") from exc
