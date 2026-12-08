"""路径解析与内置资源测试（打包相关逻辑的护栏）。"""

from __future__ import annotations

import sys

from src import config
from src.db.connection import SCHEMA_FILE


def test_schema_resource_exists():
    """schema.sql 必须能找到，否则 exe 首次启动会建表失败。"""
    assert SCHEMA_FILE.exists()
    assert "CREATE TABLE" in SCHEMA_FILE.read_text(encoding="utf-8")


def test_home_env_overrides_base_dir(monkeypatch, tmp_path):
    monkeypatch.setenv("LEDGERLITE_HOME", str(tmp_path))
    assert config._resolve_base_dir() == tmp_path.resolve()


def test_frozen_mode_uses_executable_dir(monkeypatch, tmp_path):
    """打包后数据必须落在 exe 同级目录，而不是临时解包目录。"""
    exe = tmp_path / "LedgerLite.exe"
    monkeypatch.delenv("LEDGERLITE_HOME", raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    assert config._resolve_base_dir() == tmp_path.resolve()


def test_derived_dirs_live_under_base_dir():
    assert config.DATA_DIR.parent == config.BASE_DIR
    assert config.DB_PATH == config.DATA_DIR / "ledger.db"
    assert config.LOG_PATH.parent == config.LOG_DIR
