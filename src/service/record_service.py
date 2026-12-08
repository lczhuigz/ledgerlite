"""记账服务：一条记录能落库，必须同时通过金额、分类、日期、备注四道校验。

业务规则集中在此，UI 只负责收集输入和展示错误。
"""

from __future__ import annotations

import logging

from src.dao.category_dao import CategoryDao
from src.dao.record_dao import RecordDao
from src.exceptions import ConfirmRequiredError, NotFoundError, ValidationError
from src.models import Category, Record
from src.utils.dates import today
from src.utils.validators import (
    validate_amount,
    validate_note,
    validate_record_date,
)


class RecordService:
    def __init__(self, record_dao: RecordDao, category_dao: CategoryDao) -> None:
        self.record_dao = record_dao
        self.category_dao = category_dao
        self.log = logging.getLogger("LedgerLite.service.Record")

    # ------------------------------------------------------------------ 校验
    def _resolve_category(self, category_id: object) -> Category:
        """分类必选：空值、非数字、不存在都拒绝。收支类型由分类决定。"""
        if category_id is None or category_id == "":
            raise ValidationError("请选择分类")
        try:
            cid = int(category_id)
        except (TypeError, ValueError) as exc:
            raise ValidationError("请选择有效的分类") from exc
        category = self.category_dao.get(cid)
        if category is None:
            raise ValidationError("分类不存在，请重新选择")
        return category

    # ------------------------------------------------------------------ 增
    def add_record(
        self,
        user_id: int,
        category_id: object,
        amount: object,
        record_date: object | None = None,
        note: object = "",
    ) -> Record:
        category = self._resolve_category(category_id)
        cents = validate_amount(amount)
        day = validate_record_date(record_date or today())
        clean_note = validate_note(note)

        record_id = self.record_dao.add(
            user_id=user_id,
            category_id=category.id,
            record_type=category.type,
            amount_cents=cents,
            record_date=day,
            note=clean_note,
        )
        record = self.record_dao.get(record_id, user_id)
        if record is None:  # pragma: no cover
            raise NotFoundError("记录创建失败")
        self.log.info(
            "新增记录 id=%s user=%s %s %s %.2f 元",
            record.id,
            user_id,
            record.record_date,
            category.name,
            cents / 100,
        )
        return record

    # ------------------------------------------------------------------ 改
    def update_record(
        self,
        user_id: int,
        record_id: int,
        category_id: object,
        amount: object,
        record_date: object,
        note: object = "",
    ) -> Record:
        existing = self.record_dao.get(int(record_id), user_id)
        if existing is None:
            raise NotFoundError("记录不存在或已被删除")

        category = self._resolve_category(category_id)
        cents = validate_amount(amount)
        day = validate_record_date(record_date)
        clean_note = validate_note(note)

        affected = self.record_dao.update(
            record_id=existing.id,
            user_id=user_id,
            category_id=category.id,
            record_type=category.type,
            amount_cents=cents,
            record_date=day,
            note=clean_note,
        )
        if affected == 0:
            raise NotFoundError("记录不存在或已被删除")
        updated = self.record_dao.get(existing.id, user_id)
        if updated is None:  # pragma: no cover
            raise NotFoundError("记录更新后无法读取")
        self.log.info("修改记录 id=%s user=%s %.2f 元", existing.id, user_id, cents / 100)
        return updated

    # ------------------------------------------------------------------ 删
    def delete_record(self, user_id: int, record_id: int, *, confirm: bool = False) -> None:
        """删除必须显式二次确认，避免误触导致账目丢失。"""
        if not confirm:
            raise ConfirmRequiredError("删除记录需要二次确认")
        existing = self.record_dao.get(int(record_id), user_id)
        if existing is None:
            raise NotFoundError("记录不存在或已被删除")
        affected = self.record_dao.delete(existing.id, user_id)
        if affected == 0:  # pragma: no cover
            raise NotFoundError("记录不存在或已被删除")
        self.log.info("删除记录 id=%s user=%s", existing.id, user_id)

    # ------------------------------------------------------------------ 查
    def list_records(
        self,
        user_id: int,
        *,
        month: str | None = None,
        record_type: str | None = None,
        category_id: int | None = None,
        keyword: str | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> list[Record]:
        return self.record_dao.list(
            user_id,
            month=month,
            record_type=record_type,
            category_id=category_id,
            keyword=keyword,
            limit=limit,
            offset=offset,
        )

    def get_record(self, user_id: int, record_id: int) -> Record:
        record = self.record_dao.get(int(record_id), user_id)
        if record is None:
            raise NotFoundError("记录不存在或已被删除")
        return record

    def count(self, user_id: int, month: str | None = None) -> int:
        return self.record_dao.count(user_id, month)
