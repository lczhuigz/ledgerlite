"""灌入演示数据，方便首次体验图表与预算预警。

用法：``uv run python tools/seed_demo.py``
账号：demo / demo123
"""

from __future__ import annotations

import random
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import ensure_dirs  # noqa: E402
from src.service.context import ServiceContainer  # noqa: E402
from src.utils.dates import current_month, shift_month  # noqa: E402

EXPENSE_PLAN = {
    "餐饮": (18, 88, ["午饭", "晚饭", "咖啡", "外卖", "聚餐"]),
    "交通": (4, 45, ["地铁", "打车", "公交", "加油"]),
    "购物": (60, 620, ["日用品", "衣服", "数码配件", "超市采购"]),
    "居住": (1200, 1500, ["房租", "水电费", "物业费"]),
    "娱乐": (30, 260, ["电影", "展览", "游戏", "周末出游"]),
    "医疗": (30, 380, ["感冒药", "体检", "牙科"]),
    "学习": (39, 320, ["技术书", "网课", "考试报名"]),
    "人情": (100, 600, ["朋友生日", "婚礼红包", "请客吃饭"]),
}


def seed() -> None:
    ensure_dirs()
    ctx = ServiceContainer.create()
    try:
        user = ctx.users.get_by_username("demo")
        if user is None:
            user = ctx.auth.register("demo", "demo123")
            print("已创建演示账号：demo / demo123")
        else:
            print("演示账号已存在，继续补充数据")

        if ctx.records.count(user.id) > 0:
            print("演示账号已有数据，跳过灌入，避免重复。")
            return

        rng = random.Random(42)
        months = [shift_month(current_month(), offset) for offset in range(-5, 1)]
        expense_categories = {
            category.name: category
            for category in ctx.categories.list_all("expense")
        }
        salary = ctx.categories.find_by_name("工资", "income")
        bonus = ctx.categories.find_by_name("奖金", "income")
        assert salary and bonus

        for month in months:
            year, mon = int(month[:4]), int(month[5:])
            ctx.records.add_record(user.id, salary.id, 12000, date(year, mon, 10), "月度工资")
            if mon in (1, 7):
                ctx.records.add_record(user.id, bonus.id, 3000, date(year, mon, 15), "季度奖金")

            for name, (low, high, notes) in EXPENSE_PLAN.items():
                count = rng.randint(2, 5) if name != "居住" else 1
                for _ in range(count):
                    day = rng.randint(1, 28)
                    amount = round(rng.uniform(low, high), 2)
                    category = expense_categories[name]
                    ctx.records.add_record(
                        user.id, category.id, f"{amount:.2f}", date(year, mon, day), rng.choice(notes)
                    )

        # 本月预算刻意设得比实际支出低，用于演示超支预警
        ctx.budgets.set_budget(user.id, current_month(), 3000)
        summary = ctx.stats.monthly_summary(user.id, current_month())
        print(
            f"完成：共 {ctx.records.count(user.id)} 条记录；"
            f"本月支出 {summary.expense_cents / 100:.2f} 元，预算 3000 元"
        )
    finally:
        ctx.close()


if __name__ == "__main__":
    seed()
