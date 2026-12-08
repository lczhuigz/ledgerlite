"""pytest 公共夹具。

注意：必须在导入 src 之前调低 PBKDF2 迭代次数，
否则每个用例都要花 ~80ms 做真实强度的哈希。
"""

from __future__ import annotations

import os

os.environ.setdefault("LEDGERLITE_PBKDF2_ITERATIONS", "1000")

import pytest  # noqa: E402

from src.models import Category, User  # noqa: E402
from src.service.context import ServiceContainer  # noqa: E402

USERNAME = "alice"
PASSWORD = "secret123"


@pytest.fixture()
def ctx(tmp_path) -> ServiceContainer:
    container = ServiceContainer.create(
        tmp_path / "test.db",
        export_dir=tmp_path / "exports",
        backup_dir=tmp_path / "backups",
    )
    yield container
    container.close()


@pytest.fixture()
def user(ctx: ServiceContainer) -> User:
    return ctx.auth.register(USERNAME, PASSWORD)


@pytest.fixture()
def expense_category(ctx: ServiceContainer) -> Category:
    category = ctx.categories.find_by_name("餐饮", "expense")
    assert category is not None
    return category


@pytest.fixture()
def income_category(ctx: ServiceContainer) -> Category:
    category = ctx.categories.find_by_name("工资", "income")
    assert category is not None
    return category
