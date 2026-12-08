"""数据管理测试：CSV 导出/导入、非法行处理、数据库备份。"""

from __future__ import annotations

import csv
import sqlite3

import pytest

from src.config import CSV_HEADERS
from src.exceptions import DataTransferError
from src.models import Category, User
from src.service.context import ServiceContainer

HEADER = ",".join(CSV_HEADERS)


def write_csv(path, rows: list[str], encoding: str = "utf-8-sig"):
    path.write_text("\n".join([HEADER, *rows]) + "\n", encoding=encoding)
    return path


@pytest.fixture()
def two_records(
    ctx: ServiceContainer, user: User, expense_category: Category, income_category: Category
):
    ctx.records.add_record(user.id, expense_category.id, "32.50", "2026-03-01", "午饭")
    ctx.records.add_record(user.id, income_category.id, "12000", "2026-03-10", "工资")
    return user


# --------------------------------------------------------------------- 导出
def test_export_csv_writes_expected_rows(ctx: ServiceContainer, two_records: User, tmp_path):
    path, count = ctx.data.export_csv(two_records.id, tmp_path / "out.csv", month="2026-03")
    assert count == 2
    assert path.exists()

    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == CSV_HEADERS
    assert len(rows) == 3
    assert rows[1] == ["2026-03-10", "收入", "工资", "12000.00", "工资"]
    assert rows[2] == ["2026-03-01", "支出", "餐饮", "32.50", "午饭"]


def test_export_all_includes_every_month(
    ctx: ServiceContainer, two_records: User, expense_category: Category, tmp_path
):
    ctx.records.add_record(two_records.id, expense_category.id, "9.90", "2026-02-01", "上月")
    _, count = ctx.data.export_csv(two_records.id, tmp_path / "all.csv")
    assert count == 3


# --------------------------------------------------------------------- 导入
def test_import_valid_csv(ctx: ServiceContainer, user: User, tmp_path):
    path = write_csv(
        tmp_path / "in.csv",
        [
            "2026-03-01,支出,餐饮,32.50,午饭",
            "2026-03-02,支出,通讯,58,话费",
        ],
    )
    result = ctx.data.import_csv(user.id, path)
    assert result.total == 2
    assert result.success == 2
    assert result.failed == 0
    assert ctx.records.count(user.id) == 2
    # 不存在的分类自动创建
    assert ctx.categories.find_by_name("通讯", "expense") is not None
    assert result.created_categories >= 1


def test_import_reports_invalid_rows(ctx: ServiceContainer, user: User, tmp_path):
    path = write_csv(
        tmp_path / "bad.csv",
        [
            "2026-03-01,支出,餐饮,12.00,正常",
            "2026-03-02,支出,餐饮,abc,金额非法",
            "2026-03-03,支出,,10,分类缺失",
            "2026年3月4日,支出,餐饮,10,日期非法",
        ],
    )
    result = ctx.data.import_csv(user.id, path)
    assert result.total == 4
    assert result.success == 1
    assert result.failed == 3
    assert len(result.errors) == 3
    assert all(error.startswith("第 ") for error in result.errors)
    assert ctx.records.count(user.id) == 1


def test_import_rejects_unknown_category_when_strict(ctx: ServiceContainer, user: User, tmp_path):
    path = write_csv(tmp_path / "in.csv", ["2026-03-01,支出,不存在分类,10,测试"])
    result = ctx.data.import_csv(user.id, path, allow_new_categories=False)
    assert result.success == 0
    assert result.failed == 1
    assert "不存在" in result.errors[0]


def test_import_requires_expected_headers(ctx: ServiceContainer, user: User, tmp_path):
    path = tmp_path / "broken.csv"
    path.write_text("date,amount\n2026-03-01,10\n", encoding="utf-8")
    with pytest.raises(DataTransferError):
        ctx.data.import_csv(user.id, path)


def test_import_supports_gbk_encoding(ctx: ServiceContainer, user: User, tmp_path):
    path = write_csv(tmp_path / "gbk.csv", ["2026-03-01,支出,餐饮,8.00,豆浆"], encoding="gb18030")
    result = ctx.data.import_csv(user.id, path)
    assert result.success == 1


def test_import_missing_file_raises(ctx: ServiceContainer, user: User, tmp_path):
    with pytest.raises(DataTransferError):
        ctx.data.import_csv(user.id, tmp_path / "nope.csv")


# --------------------------------------------------------------------- 备份
def test_backup_creates_queryable_copy(ctx: ServiceContainer, two_records: User):
    info = ctx.data.backup_database()
    assert info.path.exists()
    assert info.size_bytes > 0
    assert info.path.parent == ctx.data.backup_dir

    connection = sqlite3.connect(str(info.path))
    try:
        total = connection.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        users = connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    finally:
        connection.close()
    assert total == 2
    assert users == 1


def test_backup_list_is_sorted_desc(ctx: ServiceContainer, two_records: User):
    ctx.data.backup_database()
    backups = ctx.data.list_backups()
    assert len(backups) == 1
    assert backups[0].path.name.startswith("ledger_")
    assert backups[0].size_text
