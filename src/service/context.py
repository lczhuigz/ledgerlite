"""服务容器：一次性装配 db -> dao -> service，UI 只依赖这个入口。"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from src import config
from src.dao.budget_dao import BudgetDao
from src.dao.category_dao import CategoryDao
from src.dao.record_dao import RecordDao
from src.dao.user_dao import UserDao
from src.db.connection import Database
from src.service.auth_service import AuthService
from src.service.budget_service import BudgetService
from src.service.data_service import DataService
from src.service.record_service import RecordService
from src.service.stats_service import StatsService


@dataclass
class ServiceContainer:
    db: Database
    users: UserDao
    categories: CategoryDao
    records_dao: RecordDao
    budgets_dao: BudgetDao
    auth: AuthService
    records: RecordService
    stats: StatsService
    budgets: BudgetService
    data: DataService

    @property
    def log(self) -> logging.Logger:
        return logging.getLogger("LedgerLite.container")

    @classmethod
    def create(
        cls,
        db_path: str | Path | None = None,
        *,
        export_dir: str | Path | None = None,
        backup_dir: str | Path | None = None,
        init_schema: bool = True,
    ) -> "ServiceContainer":
        # 只创建实际会用到的目录；不要在测试时污染项目根目录
        export_path = Path(export_dir or config.EXPORT_DIR)
        backup_path = Path(backup_dir or config.BACKUP_DIR)
        export_path.mkdir(parents=True, exist_ok=True)
        backup_path.mkdir(parents=True, exist_ok=True)

        db = Database(db_path or config.DB_PATH)
        if init_schema:
            db.init_schema()

        users = UserDao(db)
        categories = CategoryDao(db)
        records_dao = RecordDao(db)
        budgets_dao = BudgetDao(db)

        return cls(
            db=db,
            users=users,
            categories=categories,
            records_dao=records_dao,
            budgets_dao=budgets_dao,
            auth=AuthService(users),
            records=RecordService(records_dao, categories),
            stats=StatsService(records_dao),
            budgets=BudgetService(budgets_dao, records_dao),
            data=DataService(
                db,
                records_dao,
                categories,
                export_dir=Path(export_dir or config.EXPORT_DIR),
                backup_dir=Path(backup_dir or config.BACKUP_DIR),
            ),
        )

    def close(self) -> None:
        self.db.close()
