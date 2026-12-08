"""认证服务：注册、登录、改密。

安全约定：
- 密码只以 PBKDF2 加盐哈希入库，任何日志、异常信息都不得包含明文；
- 登录失败统一提示「用户名或密码错误」，避免用户名枚举；
- 用户不存在时也做一次等价哈希运算，抹平时间差。
"""

from __future__ import annotations

import logging

from src.dao.user_dao import UserDao
from src.exceptions import AuthError, ValidationError
from src.models import User
from src.utils.security import hash_password, needs_rehash, verify_password
from src.utils.validators import validate_password, validate_username

_DUMMY_HASH = hash_password("ledgerlite-dummy-password")


class AuthService:
    def __init__(self, user_dao: UserDao) -> None:
        self.user_dao = user_dao
        self.log = logging.getLogger("LedgerLite.service.Auth")
        self._current_user: User | None = None

    # ------------------------------------------------------------------ 状态
    @property
    def current_user(self) -> User | None:
        return self._current_user

    def logout(self) -> None:
        if self._current_user:
            self.log.info("用户退出登录：%s", self._current_user.username)
        self._current_user = None

    # ------------------------------------------------------------------ 注册
    def register(self, username: str, password: str, confirm: str | None = None) -> User:
        name = validate_username(username)
        secret = validate_password(password)
        if confirm is not None and secret != confirm:
            raise ValidationError("两次输入的密码不一致")
        user = self.user_dao.create(name, hash_password(secret))
        self.log.info("注册成功：%s (id=%s)", user.username, user.id)
        return user

    # ------------------------------------------------------------------ 登录
    def login(self, username: str, password: str) -> User:
        name = str(username or "").strip()
        secret = "" if password is None else str(password)
        if not name or not secret:
            raise AuthError("请输入用户名和密码")

        credentials = self.user_dao.get_credentials(name)
        if credentials is None:
            verify_password(secret, _DUMMY_HASH)  # 抹平时间差
            self.log.warning("登录失败（用户不存在）：%s", name)
            raise AuthError("用户名或密码错误")

        user, stored_hash = credentials
        if not verify_password(secret, stored_hash):
            self.log.warning("登录失败（密码错误）：%s", name)
            raise AuthError("用户名或密码错误")

        # 迭代次数升级后自动重算哈希
        if needs_rehash(stored_hash):
            self.user_dao.update_password(user.id, hash_password(secret))
            self.log.info("已升级密码哈希强度：%s", user.username)

        self._current_user = user
        self.log.info("登录成功：%s (id=%s)", user.username, user.id)
        return user

    # ------------------------------------------------------------------ 改密
    def change_password(self, user: User, old_password: str, new_password: str) -> None:
        credentials = self.user_dao.get_credentials(user.username)
        if credentials is None:
            raise AuthError("用户不存在")
        _, stored_hash = credentials
        if not verify_password(str(old_password or ""), stored_hash):
            raise AuthError("原密码不正确")
        secret = validate_password(new_password)
        if secret == old_password:
            raise ValidationError("新密码不能与原密码相同")
        self.user_dao.update_password(user.id, hash_password(secret))
        self.log.info("修改密码成功：%s", user.username)
