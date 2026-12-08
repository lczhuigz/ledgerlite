"""密码安全：PBKDF2-HMAC-SHA256 加盐哈希。

存储格式（单字段，便于迁移）::

    pbkdf2_sha256$200000$<salt_hex>$<hash_hex>

- 每个用户独立随机盐（16 字节），杜绝彩虹表与「同密码同哈希」；
- 使用 :func:`hmac.compare_digest` 做恒定时间比较，防时序侧信道；
- 数据库里永远不出现明文密码，日志里也不允许打印密码字段。
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets

ALGORITHM = "pbkdf2_sha256"
DEFAULT_ITERATIONS = 200_000
SALT_BYTES = 16


def _resolve_iterations() -> int:
    """迭代次数可通过环境变量下调（仅测试用，生产保持默认）。"""
    raw = os.environ.get("LEDGERLITE_PBKDF2_ITERATIONS")
    if not raw:
        return DEFAULT_ITERATIONS
    try:
        return max(1_000, int(raw))
    except ValueError:
        return DEFAULT_ITERATIONS


ITERATIONS = _resolve_iterations()


def generate_salt() -> str:
    """生成随机盐（十六进制字符串）。"""
    return secrets.token_hex(SALT_BYTES)


def hash_password(
    password: str, *, salt: str | None = None, iterations: int = ITERATIONS
) -> str:
    """把明文密码转成可入库的哈希串。"""
    if not isinstance(password, str) or not password:
        raise ValueError("密码不能为空")
    salt = salt or generate_salt()
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations
    )
    return f"{ALGORITHM}${iterations}${salt}${digest.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    """校验明文密码与库中哈希是否匹配；格式异常一律视为不匹配。"""
    if not password or not stored:
        return False
    try:
        algorithm, iterations_text, salt, expected = str(stored).split("$")
        if algorithm != ALGORITHM:
            return False
        iterations = int(iterations_text)
        if iterations <= 0:
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations
        ).hex()
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def needs_rehash(stored: str | None) -> bool:
    """迭代次数低于当前标准时建议重算（未来升级参数用）。"""
    try:
        algorithm, iterations_text, _, _ = str(stored).split("$")
        return algorithm != ALGORITHM or int(iterations_text) < ITERATIONS
    except (ValueError, TypeError):
        return True


def mask_secret(value: str, keep: int = 2) -> str:
    """日志脱敏，例如 ``abc123`` -> ``ab****``。"""
    if not value:
        return ""
    head = value[:keep] if len(value) > keep else ""
    return f"{head}{'*' * 6}"
