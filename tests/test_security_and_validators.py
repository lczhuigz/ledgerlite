"""密码哈希、金额换算、输入校验的单元测试。"""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.exceptions import ValidationError
from src.utils import security
from src.utils.money import cents_to_yuan, format_cents, parse_amount, yuan_to_cents
from src.utils.validators import (
    validate_amount,
    validate_note,
    validate_password,
    validate_record_date,
    validate_username,
)


# --------------------------------------------------------------------- 密码哈希
def test_password_hash_has_no_plaintext():
    stored = security.hash_password("secret123")
    assert stored.startswith("pbkdf2_sha256$")
    assert len(stored.split("$")) == 4
    assert "secret123" not in stored


def test_same_password_produces_different_hash():
    first = security.hash_password("secret123")
    second = security.hash_password("secret123")
    assert first != second, "每个密码都应有独立随机盐"


def test_verify_password_accepts_correct_secret():
    stored = security.hash_password("secret123")
    assert security.verify_password("secret123", stored) is True


def test_verify_password_rejects_wrong_secret():
    stored = security.hash_password("secret123")
    assert security.verify_password("secret124", stored) is False


@pytest.mark.parametrize("stored", ["", None, "plain-text", "md5$1$aa$bb", "pbkdf2_sha256$x$aa$bb"])
def test_verify_password_tolerates_broken_hash(stored):
    assert security.verify_password("secret123", stored) is False


def test_needs_rehash_for_weak_iterations():
    weak = security.hash_password("secret123", iterations=500)
    strong = security.hash_password("secret123", iterations=security.ITERATIONS)
    assert security.needs_rehash(weak) is True
    assert security.needs_rehash(strong) is False


# --------------------------------------------------------------------- 金额
def test_yuan_to_cents_is_exact():
    assert yuan_to_cents("0.1") == 10
    assert yuan_to_cents("0.2") == 20
    assert yuan_to_cents("0.1") + yuan_to_cents("0.2") == yuan_to_cents("0.3")
    assert yuan_to_cents("12.34") == 1234
    assert yuan_to_cents("1,234.50") == 123450


def test_amount_rejects_more_than_two_decimals():
    with pytest.raises(ValidationError):
        yuan_to_cents("1.234")


def test_amount_rejects_non_numeric():
    with pytest.raises(ValidationError):
        parse_amount("abc")


def test_amount_rejects_zero_and_negative():
    with pytest.raises(ValidationError):
        validate_amount("0")
    with pytest.raises(ValidationError):
        validate_amount("-5")


def test_integer_amount_is_accepted():
    """整数（不写小数位）必须能正常入账。"""
    assert validate_amount("100") == 10_000
    assert validate_amount("1") == 100
    assert validate_amount("12000") == 1_200_000


def test_amount_supports_fullwidth_digits():
    """中文输入法全角数字（１００）也应能识别，否则会被误判为「记不上账」。"""
    assert yuan_to_cents("１００") == 10_000
    assert yuan_to_cents("１２．５") == 1_250
    assert yuan_to_cents("１，０００") == 100_000


def test_cents_to_yuan_and_format():
    assert cents_to_yuan(123456) == Decimal("1234.56")
    assert format_cents(123456) == "¥1,234.56"
    assert format_cents(-500) == "-¥5.00"


# --------------------------------------------------------------------- 字段校验
@pytest.mark.parametrize("name", ["ab", "a" * 21, "bad name", "tab\tname"])
def test_username_rejects_invalid(name):
    with pytest.raises(ValidationError):
        validate_username(name)


def test_username_accepts_chinese_and_underscore():
    assert validate_username("小明_2026") == "小明_2026"


def test_password_too_short():
    with pytest.raises(ValidationError):
        validate_password("12345")


def test_note_too_long():
    with pytest.raises(ValidationError):
        validate_note("备" * 101)
    assert validate_note(" 午饭 ") == "午饭"


def test_record_date_accepts_slash_format():
    assert validate_record_date("2026/03/05") == "2026-03-05"
    assert validate_record_date("2026-3-5") == "2026-03-05"


def test_record_date_rejects_garbage():
    with pytest.raises(ValidationError):
        validate_record_date("2026年3月5日")
