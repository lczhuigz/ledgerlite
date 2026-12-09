"""输入校验规则（业务边界唯一入口）。

约定：所有面向用户输入的校验都收敛在这里，service 与 ui 不得各写一套，
避免「界面放过、入库报错」的双标行为。
"""

from __future__ import annotations

import re
from datetime import date, datetime

from src.config import MAX_NOTE_LEN, MIN_PASSWORD_LEN
from src.exceptions import ValidationError
from src.utils.money import yuan_to_cents

USERNAME_RE = re.compile(r"^[A-Za-z0-9_\u4e00-\u9fa5]{3,20}$")
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
VALID_TYPES = ("income", "expense")
TYPE_LABELS = {"income": "收入", "expense": "支出"}

# 金额输入框使用的正则：允许半角与全角数字（中文输入法容易打出全角），最多两位小数。
# 真正的数值校验仍由 utils.money.parse_amount 完成，这里只做「能不能输入」的实时过滤。
AMOUNT_INPUT_PATTERN = r"^[0-9０-９]{0,8}([.．][0-9０-９]{0,2})?$"


def validate_username(username: object) -> str:
    """用户名：3-20 位，字母/数字/下划线/中文。"""
    text = str(username or "").strip()
    if not text:
        raise ValidationError("用户名不能为空")
    if not USERNAME_RE.match(text):
        raise ValidationError("用户名需为 3-20 位字母、数字、下划线或中文")
    return text


def validate_password(password: object) -> str:
    """密码：至少 6 位，不限制字符种类，但禁止首尾空白。"""
    text = "" if password is None else str(password)
    if not text:
        raise ValidationError("密码不能为空")
    if text != text.strip():
        raise ValidationError("密码首尾不能包含空格")
    if len(text) < MIN_PASSWORD_LEN:
        raise ValidationError(f"密码长度不能少于 {MIN_PASSWORD_LEN} 位")
    return text


def validate_amount(value: object, *, allow_zero: bool = False) -> int:
    """金额校验：数字、两位小数、正数、不超过上限。返回「分」。"""
    cents = yuan_to_cents(value)
    if cents <= 0 and not allow_zero:
        raise ValidationError("金额必须大于 0")
    return cents


def validate_note(note: object) -> str:
    """备注：可空，最长 100 字。"""
    text = "" if note is None else str(note).strip()
    if len(text) > MAX_NOTE_LEN:
        raise ValidationError(f"备注不能超过 {MAX_NOTE_LEN} 个字符")
    return text


def validate_record_date(value: object) -> str:
    """记账日期：接受 date/datetime 或 YYYY-MM-DD 字符串，返回标准字符串。"""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value or "").strip()
    if not text:
        raise ValidationError("请选择记账日期")
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValidationError("日期格式应为 YYYY-MM-DD")


def validate_month(value: object) -> str:
    """月份：YYYY-MM。"""
    text = str(value or "").strip()
    if not MONTH_RE.match(text):
        raise ValidationError("月份格式应为 YYYY-MM")
    return text


def validate_type(value: object) -> str:
    """收支类型：income / expense。"""
    text = str(value or "").strip().lower()
    if text not in VALID_TYPES:
        raise ValidationError("类型只能是收入(income)或支出(expense)")
    return text


def month_of(record_date: str) -> str:
    """从 YYYY-MM-DD 取出 YYYY-MM。"""
    return record_date[:7]


def type_label(value: str) -> str:
    return TYPE_LABELS.get(value, value)
