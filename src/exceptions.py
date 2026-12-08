"""领域异常（共享内核）。

分层约定：dao / service / utils 均可抛出这里的异常，
ui 层只捕获并展示，不向用户暴露 traceback。
"""

from __future__ import annotations


class LedgerError(Exception):
    """所有业务异常的基类。"""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ValidationError(LedgerError):
    """输入校验失败（金额非法、字段缺失等）。"""


class AuthError(LedgerError):
    """认证失败（用户名或密码错误）。"""


class DuplicateError(LedgerError):
    """唯一性冲突（用户名已存在等）。"""


class NotFoundError(LedgerError):
    """数据不存在。"""


class DataTransferError(LedgerError):
    """CSV 导入导出、数据库备份等数据搬运失败。"""


class ConfirmRequiredError(LedgerError):
    """敏感操作未确认（如删除记录）。"""
