"""金额处理：内部一律使用整数「分」，只在展示/输入边界做转换。

浮点数不能直接表示 0.1 这类十进制小数，直接 ``float`` 存取会出现
``0.1 + 0.2 == 0.30000000000000004`` 之类误差，因此：
- 存入 SQLite：``amount_cents``（INTEGER，单位分）
- 用户输入/CSV：``Decimal`` 解析后 ``quantize`` 到 0.01，四舍五入
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from src.config import MAX_AMOUNT_CENTS
from src.exceptions import ValidationError

CENT = Decimal("0.01")
HUNDRED = Decimal(100)

# 中文输入法常见「全角」字符，统一折算成半角
_FULLWIDTH_MAP = {
    "．": ".",
    "。": ".",
    "，": ",",
    "、": ",",
    "￥": "¥",
    "　": " ",
    "－": "-",
    "−": "-",
}


def normalize_amount_text(value: object) -> str:
    """把全角数字/句点等归一化为半角，便于 Decimal 解析。

    中文输入法在「全角」状态下打出的 ``１００`` 无法直接转数字，
    这是「输入整数却记不上账」最常见的原因。
    """
    text = str(value)
    chars: list[str] = []
    for char in text:
        code = ord(char)
        if 0xFF10 <= code <= 0xFF19:  # 全角 ０-９
            chars.append(chr(code - 0xFEE0))
        else:
            chars.append(_FULLWIDTH_MAP.get(char, char))
    return "".join(chars)


def parse_amount(value: object, *, field: str = "金额") -> Decimal:
    """把用户输入解析成两位小数的 Decimal，非法输入抛 ValidationError。"""
    if value is None:
        raise ValidationError(f"{field}不能为空")
    text = normalize_amount_text(value).strip()
    for token in ("¥", ",", " "):
        text = text.replace(token, "")
    if not text:
        raise ValidationError(f"{field}不能为空")
    try:
        amount = Decimal(text)
    except (InvalidOperation, ValueError) as exc:
        raise ValidationError(f"{field}必须是数字，例如 12.50") from exc
    if not amount.is_finite():
        raise ValidationError(f"{field}必须是有限数字")
    if amount != amount.quantize(CENT):
        raise ValidationError(f"{field}最多保留两位小数")
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def yuan_to_cents(value: object, *, field: str = "金额") -> int:
    """元 -> 分（整数）。"""
    amount = parse_amount(value, field=field)
    cents = int((amount * HUNDRED).to_integral_value(rounding=ROUND_HALF_UP))
    if abs(cents) > MAX_AMOUNT_CENTS:
        raise ValidationError(f"{field}超出范围（单笔不超过 {MAX_AMOUNT_CENTS // 100:,} 元）")
    return cents


def cents_to_yuan(cents: int) -> Decimal:
    """分 -> 元（Decimal，两位小数）。"""
    return (Decimal(int(cents)) / HUNDRED).quantize(CENT)


def format_cents(cents: int, *, symbol: str = "¥") -> str:
    """格式化为 ``¥1,234.50`` 形式，负数显示为 ``-¥1,234.50``。"""
    value = cents_to_yuan(abs(int(cents)))
    sign = "-" if int(cents) < 0 else ""
    return f"{sign}{symbol}{value:,.2f}"
