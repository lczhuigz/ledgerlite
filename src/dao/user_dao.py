"""用户表访问。"""

from __future__ import annotations

import sqlite3

from src.dao.base import BaseDao
from src.exceptions import DuplicateError, NotFoundError
from src.models import User


class UserDao(BaseDao):
    @staticmethod
    def _to_model(row: sqlite3.Row) -> User:
        return User(id=row["id"], username=row["username"], created_at=row["created_at"])

    def create(self, username: str, password_hash: str) -> User:
        try:
            cursor = self._execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (username, password_hash),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateError(f"用户名「{username}」已被注册") from exc
        user = self.get(int(cursor.lastrowid))
        if user is None:  # pragma: no cover - 插入成功却查不到属于异常
            raise NotFoundError("用户创建后无法读取")
        self.log.info("新建用户 id=%s username=%s", user.id, user.username)
        return user

    def get(self, user_id: int) -> User | None:
        row = self._query_one("SELECT * FROM users WHERE id = ?", (user_id,))
        return self._to_model(row) if row else None

    def get_by_username(self, username: str) -> User | None:
        row = self._query_one("SELECT * FROM users WHERE username = ?", (username,))
        return self._to_model(row) if row else None

    def get_credentials(self, username: str) -> tuple[User, str] | None:
        """返回 (用户, 密码哈希)，仅供认证服务使用。"""
        row = self._query_one(
            "SELECT id, username, created_at, password_hash FROM users WHERE username = ?",
            (username,),
        )
        if row is None:
            return None
        return self._to_model(row), row["password_hash"]

    def update_password(self, user_id: int, password_hash: str) -> None:
        cursor = self._execute(
            "UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id)
        )
        if cursor.rowcount == 0:
            raise NotFoundError("用户不存在")

    def count(self) -> int:
        return int(self.db.scalar("SELECT COUNT(*) FROM users", default=0))
