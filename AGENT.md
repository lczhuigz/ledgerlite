# AGENT.md —— 轻账本 AI 协作约束

> 本文档是 AI 助手（以及新加入的人类开发者）修改本仓库时必须遵守的规则。
> 规则与代码冲突时，以本文档为准；确需突破，先改文档并在 PR/变更说明里写清理由。

---

## 1. 项目定位

轻账本是**单机、单用户运行时、多账号登录**的个人记账桌面应用：

- 技术栈：Python 3.11+ / PyQt6 / SQLite / matplotlib
- 数据全部落在本机 `data/ledger.db`，**不联网、不上传、不做云同步**
- 目标用户是个人，不是企业财务；不要引入审批流、多币种、多组织等重业务概念

不是本项目要做的事：Web 端、移动端、多端同步、多人协作、支付对接。收到这类需求先确认是否换项目。

---

## 2. 环境与命令（唯一入口是 uv）

```bash
uv sync                        # 安装/同步依赖（唯一正确的装依赖方式）
uv run main.py                 # 启动应用
uv run pytest                  # 跑全部测试
uv run pytest -v tests/test_record_service.py   # 跑单个文件
uv run python tools/seed_demo.py                # 灌演示数据
uv run main.py --selftest                       # 自检（打包验收同样用它）
uv run python scripts/build_exe.py              # 打包 exe
uv add <package>               # 新增依赖（会写回 pyproject.toml 与 uv.lock）
```

硬性要求：

1. **禁止** `pip install`、`python -m venv`、`conda`、手工改 `.venv`；
2. **禁止**手改 `uv.lock`，它由 uv 生成；
3. 修改依赖必须同步提交 `pyproject.toml` 和 `uv.lock`；
4. 没有充分理由不要新增第三方依赖。能用标准库解决的（csv、hashlib、sqlite3、logging、decimal）一律用标准库；
5. 不要改 `requires-python`，不要使用 3.11 以下不支持的语法；
6. 项目本体**不作为可安装包**（`[tool.uv] package = false`），源码目录是 `src/`，靠项目根目录在
   `sys.path` 上（pytest 用 `pythonpath = ["."]`）。不要重新引入 hatchling/build-system。

### 打包相关硬性要求（改入口/资源前必读）

1. 只读资源（`src/db/schema.sql`、图标等）必须同时加进 `ledgerlite.spec` 的 `datas`，
   否则 exe 里读不到；
2. 代码读取只读资源**只能**用 `src.config.resource_path(...)`，禁止 `Path(__file__).parent/...`
   —— 打包后 `__file__` 指向临时解包目录，必然失效；
3. 用户数据（数据库、日志、导出、备份）**只能**走 `config.BASE_DIR` 派生的路径；
   打包后 `BASE_DIR` 是 exe 所在目录，实现「绿色版」；
4. 新增依赖后要重新打包并跑 `--selftest`，确认没漏 hiddenimport；
5. `build/`、`dist/`、`data/`、`logs/`、`exports/`、`backups/` 都是产物，不得提交。

---

## 3. 分层架构（硬约束）

```
ui  ──►  service  ──►  dao  ──►  db
 │           │           │
 └───────────┴───────────┴──►  utils / models / exceptions / config
```

依赖只能**自上而下**，反向依赖一律禁止：

| 层 | 目录 | 可以依赖 | 绝对不可以 |
| --- | --- | --- | --- |
| 界面层 | `src/ui/` | service、models、utils、config、exceptions | 写 SQL、直接 import `dao`/`db`、做金额/日期校验 |
| 业务层 | `src/service/` | dao、models、utils、config、exceptions | import PyQt6、拼 SQL、弹窗 |
| 数据访问层 | `src/dao/` | db、models、exceptions | 做业务判断（如“金额必须>0”）、import service/ui |
| 数据库层 | `src/db/` | config | 依赖任何上层 |
| 工具层 | `src/utils/` | config、exceptions | import 任何业务模块 |

判断标准：如果 `service/` 里出现 `from PyQt6...`，就是架构违规，必须改。

### 各层职责

- **ui**：收集输入、调用 service、展示结果与错误。所有 `LedgerError` 都要捕获并转成可读文案，不能把 traceback 抛给用户。
- **service**：唯一的业务规则落点。输入校验、权限（user_id 归属）、预算判断、事务边界都在这里。
- **dao**：只写 SQL 与行到模型的转换，一个方法一件事，不做校验。
- **db**：连接、事务、建表、备份。
- **utils**：无状态纯函数，可被任何层调用。

---

## 4. 领域模型与不变量

模型定义在 `src/models.py`，全部是 `@dataclass(frozen=True, slots=True)`，**不要改成可变对象**。

| 模型 | 关键字段 | 不变量 |
| --- | --- | --- |
| `User` | id, username, created_at | username 全局唯一，3-20 位 |
| `Category` | id, name, type, is_preset | (name, type) 唯一；type ∈ {income, expense} |
| `Record` | id, user_id, category_id, type, amount_cents, record_date, note | amount_cents > 0；type 必须与所属分类一致；record_date 为 `YYYY-MM-DD` |
| `BudgetStatus` | year_month, limit_cents, spent_cents | level ∈ {none, normal, warning, exceeded} |
| `MonthlySummary` | income_cents, expense_cents, by_category | balance = income − expense |

新增字段时：先改 `models.py` → `db/schema.sql` → dao → service → ui，顺序不能反。

---

## 5. 金额与日期（最容易出错的地方）

### 金额

- **数据库只存整数「分」**，字段名必须以 `_cents` 结尾；
- **禁止用 float 表示金额**，禁止 `round(x, 2)` 处理金额；
- 输入解析统一走 `src.utils.money.yuan_to_cents()`，内部用 `Decimal` 并 `quantize(0.01)`；
- 展示统一走 `format_cents()`（带千分位、带 `¥`）；
- 比较、求和一律在整数分上做。

```python
# 正确
cents = yuan_to_cents("12.34")      # 1234
# 错误
cents = int(float("12.34") * 100)   # 浮点误差，禁止
```

### 日期

- 数据库存字符串：日期 `YYYY-MM-DD`，月份 `YYYY-MM`，时间戳 `YYYY-MM-DD HH:MM:SS`；
- 按月查询统一用 `month_bounds()` 生成左闭右开区间 `record_date >= start AND record_date < end`，不要用 `LIKE '2026-03%'`；
- 月份运算用 `shift_month()`，不要自己写 `month + 1`。

---

## 6. 数据库规则

1. 表结构唯一来源是 `db/schema.sql`，**改表必须同时改这里**；
2. 只允许参数化查询 `?`，禁止 f-string / `%` / `+` 拼接 SQL 值；
3. 每条涉及账目的 SQL 都必须带 `user_id` 条件（数据隔离），主键查询也不例外；
4. 多语句写入必须包在 `with db.transaction():` 里；
5. 金额、类型、日期加 `CHECK` 约束，唯一性加 `UNIQUE`，外键加 `REFERENCES`；
6. 加索引的原则：出现在 `WHERE` / `ORDER BY` 高频字段上，例如 `(user_id, record_date)`；
7. 会破坏已有数据结构的改动（重命名列、删列）必须提供迁移脚本与说明，**不允许**让用户删库重建。

---

## 7. 安全规则（红线）

1. 密码只允许 `hashlib.pbkdf2_hmac` + 随机盐 + 恒定时间比较，格式 `pbkdf2_sha256$iterations$salt$hash`；
2. **任何日志、异常信息、界面上都不允许出现明文密码或哈希值**；
3. 登录失败统一提示「用户名或密码错误」，不得区分「用户不存在」和「密码错误」；
4. 日志脱敏用 `security.mask_secret()`；
5. SQL 只能参数化；不允许 `executescript` 执行外部传入的字符串；
6. 不允许把 `data/ledger.db` 提交到仓库，也不允许上传到任何第三方。

---

## 8. 异常与日志

- 业务异常一律继承 `LedgerError`（`exceptions.py`），必须带**面向用户的中文 message**；
- `ValidationError`：输入不合法；`AuthError`：认证失败；`NotFoundError`：数据不存在；`DuplicateError`：唯一冲突；`ConfirmRequiredError`：未确认；`DataTransferError`：导入导出/备份失败；
- **禁止** `except Exception: pass`；捕获后要么处理，要么记日志并转换成业务异常；
- 三层捕获策略：
  - dao：让 `sqlite3.IntegrityError` 转成 `DuplicateError` 等业务异常；
  - service：校验失败抛 `ValidationError`，不吞异常；
  - ui：捕获 `LedgerError` 展示 `exc.message`，未预期异常记 `logger.exception` 后兜底提示；
- 日志用 `logging.getLogger("LedgerLite.xxx")`，不要 `print`；
- 级别约定：`info` 关键业务动作（登录、增删改、导入导出、备份）、`warning` 可恢复异常（登录失败、CSV 非法行）、`exception` 未预期错误（自动带堆栈）、`debug` 调试细节。

---

## 9. 界面规范

1. 颜色、字体、圆角只在 `ui/theme.py` 维护，页面里**禁止写死色值**；
2. 新页面继承 `ui/pages/base.py::BasePage`，实现 `build()` 与 `refresh()`；
3. 页面之间不直接互相调用，通过 `data_changed` 信号让主窗口协调刷新；
4. 文案统一简体中文、口语化、不用感叹号堆砌；不使用 emoji；
5. 提交按钮要防重复点击；耗时操作（导入/备份）完成后要给出明确结果；
6. 破坏性操作（删除记录、清预算、退出）必须二次确认；
7. 表格列宽、对齐方式参考 `record_page.py`：金额右对齐，日期/备注左对齐。

---

## 10. 测试要求

1. **新增或修改业务规则必须同时新增/更新测试**，只改代码不补测试视为未完成；
2. 测试只允许操作临时库（`tmp_path`），禁止读写 `data/ledger.db`；
3. 测试用 `LEDGERLITE_PBKDF2_ITERATIONS=1000` 降低哈希开销（已由 `tests/conftest.py` 设置）；
4. 不允许为了让测试通过而删断言、放宽断言、改 `pytest.ini` 忽略失败；
5. 断言要具体到值与文案关键字，例如 `pytest.raises(ValidationError, match="请选择分类")`；
6. 当前覆盖范围（新增功能请往对应文件补）：
   - `test_security_and_validators.py`：哈希、盐、金额换算、字段校验
   - `test_auth_service.py`：注册、登录、改密、密码不落明文
   - `test_record_service.py`：金额/分类校验、类型跟随分类、删除确认、用户隔离
   - `test_stats_and_budget.py`：月度汇总、趋势补零、80%/100% 预警
   - `test_data_service.py`：CSV 导入导出、非法行、备份可读
7. 提交前必须 `uv run pytest` 全绿。

---

## 11. 常见任务配方

### 新增一个业务字段（例如「支付方式」）

1. `db/schema.sql` 加列（带默认值）；
2. `models.Record` 加字段；
3. `dao/record_dao.py` 的 SELECT / INSERT / UPDATE 同步；
4. `service/record_service.py` 加校验（新校验函数放 `utils/validators.py`）；
5. `ui/dialogs.py` 加输入控件；`ui/pages/record_page.py` 加列；
6. `service/data_service.py` 的 CSV 表头与导入导出同步（**契约变更要在 README 更新**）；
7. `tests/` 补用例。

### 新增统计维度

1. `dao/record_dao.py` 加聚合查询（必须带 user_id 与月份边界）；
2. `service/stats_service.py` 组装成模型返回；
3. `ui/pages/chart_page.py` 画图，样式统一用 `utils/charts.py` 的调色板与 `style_axes()`；
4. 补测试：空数据、单条、跨月三种场景。

### 新增页面

1. `ui/pages/xxx_page.py` 继承 `BasePage`；
2. `ui/main_window.py` 的 `NAV_ITEMS` 加一项，`self.pages` 加实例；
3. 记得在 `refresh()` 里处理「当前月无数据」的空态。

---

## 12. 明确禁止（Do Not）

- 禁止在 `ui/` 里写 SQL、在 `dao/` 里弹窗、在 `service/` 里 import PyQt6；
- 禁止用 `float` 存金额、用 `REAL` 建金额列；
- 禁止裸 `except:` / `except Exception: pass`；
- 禁止 `print()` 调试（用 logger）；
- 禁止把密码、哈希、完整 DB 路径写进日志或提交到仓库；
- 禁止删除/弱化已有测试来「让 CI 变绿」；
- 禁止无理由重构无关模块、批量改格式、改文件名；
- 禁止擅自升级 PyQt6 / matplotlib 大版本（可能破坏 Qt 后端）；
- 禁止删除 `data/`、`logs/`、`backups/` 目录里的用户数据（这些是运行期产物，已被 `.gitignore` 忽略）。

---

## 13. 代码风格

- 每个文件开头写模块 docstring，说明“做什么、为什么这样设计”；
- 公开函数写 docstring，参数复杂时说明单位（分/元）；
- 全部使用类型注解，开启 `from __future__ import annotations`；
- 命名：`UserDao` / `RecordService` / `RecordPage` / `yuan_to_cents` / 私有方法前缀 `_`；
- 单行不超过 100 字符；一个函数不超过 60 行，超了就拆；
- import 顺序：标准库 → 第三方 → 本项目，组间空一行；
- 注释解释「为什么」，不复述「是什么」。

---

## 14. 提交前检查清单

- [ ] `uv run pytest` 全绿
- [ ] `uv run main.py` 能启动，登录→记账→图表→导出→备份主流程可用
- [ ] 新增/修改的逻辑有对应测试
- [ ] 没有硬编码色值、没有 `print`、没有明文密码
- [ ] 分层依赖没有反向引用
- [ ] 改了表结构就改了 `schema.sql`；改了 CSV 契约就改了 README
- [ ] 日志里没有敏感信息

---

## 15. 与 AI 协作的约定

1. 动手前先读本文件 + 目标文件所在层的相邻实现，**沿用既有写法**，不要另起一套；
2. 一次只做一件事：先给定方案，再改代码，改完自测；
3. 不确定业务口径（如“超支”是否含等于）先问，不要猜；
4. 汇报时说明：改了哪些文件、为什么、怎么验证的；
5. 不要把“能跑”当“做完”——异常路径、空数据、越权访问同样要覆盖。

---

_最后更新：2026-12，随代码演进同步维护。_
