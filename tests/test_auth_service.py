"""认证服务测试：注册、登录、改密、密码不落明文。"""

from __future__ import annotations

import pytest

from src.exceptions import AuthError, DuplicateError, ValidationError
from src.service.context import ServiceContainer


def test_register_then_login(ctx: ServiceContainer):
    created = ctx.auth.register("bob", "pass1234")
    logged = ctx.auth.login("bob", "pass1234")
    assert logged.id == created.id
    assert ctx.auth.current_user is not None
    assert ctx.auth.current_user.username == "bob"


def test_duplicate_username_rejected(ctx: ServiceContainer, user):
    with pytest.raises(DuplicateError):
        ctx.auth.register(user.username, "another123")


def test_login_with_wrong_password(ctx: ServiceContainer, user):
    with pytest.raises(AuthError):
        ctx.auth.login(user.username, "wrong-password")


def test_login_with_unknown_user(ctx: ServiceContainer):
    with pytest.raises(AuthError):
        ctx.auth.login("nobody", "whatever123")


def test_password_confirmation_must_match(ctx: ServiceContainer):
    with pytest.raises(ValidationError):
        ctx.auth.register("carol", "pass1234", "pass12345")


def test_password_is_not_stored_in_plaintext(ctx: ServiceContainer, user):
    row = ctx.db.query_one(
        "SELECT password_hash FROM users WHERE username = ?", (user.username,)
    )
    assert row is not None
    stored = row["password_hash"]
    assert "secret123" not in stored
    assert stored.startswith("pbkdf2_sha256$")


def test_change_password_invalidates_old_one(ctx: ServiceContainer, user):
    ctx.auth.change_password(user, "secret123", "newsecret456")
    with pytest.raises(AuthError):
        ctx.auth.login(user.username, "secret123")
    assert ctx.auth.login(user.username, "newsecret456").id == user.id


def test_change_password_requires_old_password(ctx: ServiceContainer, user):
    with pytest.raises(AuthError):
        ctx.auth.change_password(user, "not-the-old-one", "newsecret456")


def test_logout_clears_current_user(ctx: ServiceContainer, user):
    ctx.auth.login(user.username, "secret123")
    ctx.auth.logout()
    assert ctx.auth.current_user is None
