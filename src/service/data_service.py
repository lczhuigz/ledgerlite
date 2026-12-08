"""数据管理服务：CSV 导入 / 导出、数据库备份。

CSV 契约（与 :data:`src.config.CSV_HEADERS` 一致）::

    日期,类型,分类,金额,备注
    2026-12-01,支出,餐饮,32.50,午饭

- 导出用 ``utf-8-sig``，Excel 直接打开不乱码；
- 导入逐行校验，非法行不会入库，最终返回成功/失败明细；
- 合法行在一个事务内写入，避免中途失败留下半截数据。
"""

from __future__ import annotations

import csv
import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from src.config import BACKUP_DIR, CSV_HEADERS, EXPORT_DIR
from src.dao.category_dao import CategoryDao
from src.dao.record_dao import RecordDao
from src.db.connection import Database
from src.exceptions import DataTransferError, ValidationError
from src.utils.dates import current_month
from src.utils.money import cents_to_yuan
from src.utils.validators import (
    TYPE_LABELS,
    validate_amount,
    validate_note,
    validate_record_date,
    validate_type,
)

TYPE_ALIASES = {
    "收入": "income",
    "支出": "expense",
    "income": "income",
    "expense": "expense",
}


@dataclass(frozen=True, slots=True)
class ImportResult:
    total: int = 0
    success: int = 0
    created_categories: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def failed(self) -> int:
        return self.total - self.success

    @property
    def summary(self) -> str:
        text = f"共 {self.total} 行，成功导入 {self.success} 行"
        if self.failed:
            text += f"，失败 {self.failed} 行"
        if self.created_categories:
            text += f"，自动新建分类 {self.created_categories} 个"
        return text


@dataclass(frozen=True, slots=True)
class BackupInfo:
    path: Path
    size_bytes: int
    created_at: str

    @property
    def size_text(self) -> str:
        size = self.size_bytes
        if size < 1024:
            return f"{size} B"
        if size < 1024 * 1024:
            return f"{size / 1024:.1f} KB"
        return f"{size / 1024 / 1024:.2f} MB"


class DataService:
    def __init__(
        self,
        db: Database,
        record_dao: RecordDao,
        category_dao: CategoryDao,
        *,
        export_dir: Path = EXPORT_DIR,
        backup_dir: Path = BACKUP_DIR,
    ) -> None:
        self.db = db
        self.record_dao = record_dao
        self.category_dao = category_dao
        self.export_dir = Path(export_dir)
        self.backup_dir = Path(backup_dir)
        self.log = logging.getLogger("LedgerLite.service.Data")

    # ------------------------------------------------------------------ 导出
    def default_export_path(self, year_month: str | None = None) -> Path:
        month = year_month or current_month()
        return self.export_dir / f"账目_{month}.csv"

    def export_csv(
        self, user_id: int, path: str | Path | None = None, *, month: str | None = None
    ) -> tuple[Path, int]:
        """导出账目为 CSV，返回 (文件路径, 条数)。"""
        target = Path(path) if path else self.default_export_path(month)
        if target.suffix.lower() != ".csv":
            target = target.with_suffix(".csv")
        target.parent.mkdir(parents=True, exist_ok=True)

        records = self.record_dao.list(
            user_id, month=month, limit=1_000_000, offset=0
        )
        try:
            with target.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(CSV_HEADERS)
                for record in records:
                    writer.writerow(
                        [
                            record.record_date,
                            TYPE_LABELS[record.type],
                            record.category_name,
                            f"{cents_to_yuan(record.amount_cents):.2f}",
                            record.note,
                        ]
                    )
        except OSError as exc:
            self.log.exception("导出 CSV 失败：%s", target)
            raise DataTransferError(f"导出失败：{exc}") from exc

        self.log.info("导出 CSV 成功：%s 共 %s 条", target, len(records))
        return target, len(records)

    # ------------------------------------------------------------------ 导入
    def import_csv(
        self,
        user_id: int,
        path: str | Path,
        *,
        allow_new_categories: bool = True,
        dry_run: bool = False,
    ) -> ImportResult:
        """从 CSV 导入账目。非法行跳过并记录原因。"""
        source = Path(path)
        if not source.exists():
            raise DataTransferError(f"文件不存在：{source}")

        rows = self._read_csv(source)
        if not rows:
            return ImportResult()

        prepared: list[tuple[int, int, str, int, str, str]] = []
        errors: list[str] = []
        created_categories = 0
        category_cache: dict[tuple[str, str], int] = {}

        for line_no, raw in rows:
            try:
                record_date = validate_record_date(raw.get("日期", ""))
                record_type = self._parse_type(raw.get("类型", ""))
                category_name = str(raw.get("分类", "") or "").strip()
                if not category_name:
                    raise ValidationError("分类必选，该行分类为空")
                amount_cents = validate_amount(raw.get("金额", ""))
                note = validate_note(raw.get("备注", ""))

                key = (category_name, record_type)
                category_id = category_cache.get(key)
                if category_id is None:
                    category = self.category_dao.find_by_name(category_name, record_type)
                    if category is None:
                        if not allow_new_categories:
                            raise ValidationError(f"分类「{category_name}」不存在")
                        category = self.category_dao.create(category_name, record_type)
                        created_categories += 1
                        self.log.info("导入时新建分类：%s(%s)", category_name, record_type)
                    category_id = category.id
                    category_cache[key] = category_id

                prepared.append(
                    (user_id, category_id, record_type, amount_cents, record_date, note)
                )
            except ValidationError as exc:
                errors.append(f"第 {line_no} 行：{exc.message}")

        if dry_run:
            return ImportResult(
                total=len(rows),
                success=len(prepared),
                created_categories=created_categories,
                errors=errors,
            )

        if prepared:
            try:
                with self.db.transaction() as conn:
                    conn.executemany(
                        """
                        INSERT INTO records
                            (user_id, category_id, type, amount_cents, record_date, note)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        prepared,
                    )
            except Exception as exc:  # sqlite3.Error 及意外错误统一转成业务异常
                self.log.exception("导入 CSV 写库失败：%s", source)
                raise DataTransferError(f"导入失败，已回滚：{exc}") from exc

        result = ImportResult(
            total=len(rows),
            success=len(prepared),
            created_categories=created_categories,
            errors=errors,
        )
        self.log.info("导入 CSV 完成：%s %s", source, result.summary)
        return result

    def _read_csv(self, source: Path) -> list[tuple[int, dict[str, str]]]:
        """读取 CSV，返回 [(行号, 行字典)]，自动兼容 utf-8-sig / GBK。"""
        last_error: Exception | None = None
        for encoding in ("utf-8-sig", "gb18030"):
            try:
                with source.open("r", encoding=encoding, newline="") as handle:
                    reader = csv.DictReader(handle)
                    headers = [(name or "").strip() for name in (reader.fieldnames or [])]
                    missing = [col for col in ("日期", "类型", "分类", "金额") if col not in headers]
                    if missing:
                        raise DataTransferError(
                            "CSV 表头缺少列：" + "、".join(missing) + f"（需要 {','.join(CSV_HEADERS)}）"
                        )
                    rows: list[tuple[int, dict[str, str]]] = []
                    for index, row in enumerate(reader, start=2):
                        cleaned = {
                            (key or "").strip(): (value or "") for key, value in row.items()
                        }
                        if not any(str(value).strip() for value in cleaned.values()):
                            continue
                        rows.append((index, cleaned))
                    return rows
            except UnicodeDecodeError as exc:
                last_error = exc
                continue
            except OSError as exc:
                raise DataTransferError(f"读取文件失败：{exc}") from exc
        raise DataTransferError(f"无法识别文件编码，请另存为 UTF-8 或 GBK：{last_error}")

    @staticmethod
    def _parse_type(value: object) -> str:
        text = str(value or "").strip()
        if text in TYPE_ALIASES:
            return TYPE_ALIASES[text]
        return validate_type(text)

    # ------------------------------------------------------------------ 备份
    def backup_database(self, target_dir: str | Path | None = None) -> BackupInfo:
        directory = Path(target_dir) if target_dir else self.backup_dir
        directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target = directory / f"ledger_{stamp}.db"
        try:
            self.db.backup_to(target)
        except Exception as exc:
            self.log.exception("数据库备份失败：%s", target)
            raise DataTransferError(f"备份失败：{exc}") from exc
        self.log.info("数据库备份成功：%s", target)
        return self._to_backup_info(target)

    def list_backups(self) -> list[BackupInfo]:
        if not self.backup_dir.exists():
            return []
        files = sorted(
            self.backup_dir.glob("ledger_*.db"), key=lambda p: p.stat().st_mtime, reverse=True
        )
        return [self._to_backup_info(path) for path in files]

    @staticmethod
    def _to_backup_info(path: Path) -> BackupInfo:
        stat = path.stat()
        return BackupInfo(
            path=path,
            size_bytes=stat.st_size,
            created_at=datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        )
