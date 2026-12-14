# 轻账本 LedgerLite

> 一个跑在本地的个人记账管理系统：Python + PyQt6 + SQLite，分层架构，密码加盐哈希，账目只留在自己电脑上，可打包成 Windows exe 键运行。

轻账本面向「想认真记账但不想注册云账号」的人：打开即用，记一笔只要三秒，月底能看清钱花在哪。

## 功能一览

| 模块 | 能力 |
| --- | --- |
| 登录 | 账号注册 / 登录 / 修改密码，密码 PBKDF2-HMAC-SHA256 加盐哈希，不存明文 |
| 记账 | 收入 / 支出逐笔记录，分类九宫格点选，金额、日期、备注校验，支持搜索与类型筛选 |
| 表格页 | 按月查看明细，双击编辑，删除前二次确认 |
| 图表页 | matplotlib 饼图（本月支出结构）+ 柱状图（近 6 个月收支）+ 分类明细 |
| 预算 | 按月设置支出预算，用到 80% 提醒、超过 100% 判定超支并弹窗预警 |
| 数据 | CSV 导入 / 导出、数据库一键备份、备份文件列表 |
| 工程 | 分层架构、统一异常体系、滚动日志、82 条 pytest 用例、PyInstaller 打包 |

## 界面预览

截图取自本仓库 `data/ledger.db` 里的 `demo` 账号（149 条演示记录，由 `tools/seed_demo.py` 生成），
不是效果图 —— 跑起来看到的就是这些数据。

| 登录 | 记账明细 |
| --- | --- |
| ![登录](screenshots/01-login.png) | ![记账明细](screenshots/02-records.png) |

| 图表分析 | 数据管理 |
| --- | --- |
| ![图表](screenshots/03-charts.png) | ![数据管理](screenshots/04-data.png) |

## 技术栈

- Python 3.13（>= 3.11）
- PyQt6 —— 桌面界面
- matplotlib —— 统计图表（QtAgg 后端嵌入）
- SQLite —— 本地单文件数据库
- hashlib / PBKDF2 —— 密码加盐哈希
- uv —— 依赖与虚拟环境管理
- pytest —— 测试
- PyInstaller —— 打包 Windows exe

## 目录结构

```
ledgerlite/
├── main.py                     # 启动入口（含 --selftest / --version）
├── pyproject.toml
├── uv.lock
├── ledgerlite.spec             # PyInstaller 打包配置
├── AGENT.md                    # AI 协作约束文档（改代码前先读）
├── src/                        # 源码根目录
│   ├── config.py               # 路径解析（开发 / 打包两种模式）、业务常量
│   ├── models.py               # 领域模型（dataclass）
│   ├── exceptions.py           # 异常体系
│   ├── db/                     # 数据库层：连接、建表
│   │   ├── connection.py
│   │   └── schema.sql
│   ├── dao/                    # 数据访问层：只写 SQL
│   │   ├── user_dao.py
│   │   ├── category_dao.py
│   │   ├── record_dao.py
│   │   └── budget_dao.py
│   ├── service/                # 业务层：校验与规则编排
│   │   ├── auth_service.py
│   │   ├── record_service.py
│   │   ├── stats_service.py
│   │   ├── budget_service.py
│   │   ├── data_service.py
│   │   └── context.py          # 服务容器（装配根）
│   ├── ui/                     # 界面层：PyQt6
│   │   ├── theme.py            # 配色与全局 QSS
│   │   ├── widgets.py
│   │   ├── dialogs.py
│   │   ├── login_window.py     # 登录页
│   │   ├── main_window.py      # 主界面
│   │   └── pages/              # 表格页 / 图表页 / 数据管理页
│   └── utils/                  # 工具：加密、日志、金额、校验、日期、图表样式
├── tests/                      # pytest 用例（82 条）
├── tools/
│   ├── seed_demo.py            # 演示数据脚本
│   └── make_icon.py            # 生成应用图标
├── scripts/build_exe.py        # 一键打包
├── assets/                     # 图标
├── screenshots/                # 界面截图
├── data/                       # 运行后生成：ledger.db
├── logs/                       # 运行后生成：ledgerlite.log
├── exports/                    # CSV 导出目录
└── backups/                    # 数据库备份目录
```

## 快速开始

```bash
# 1. 安装依赖（自动创建 .venv）
uv sync

# 2. 启动
uv run main.py
```

> 依赖源说明：`uv.lock` 中的 registry 指向清华镜像，国内网络下 `uv sync` 只需几秒。
> 如需官方源，执行 `uv lock --default-index https://pypi.org/simple` 后重新 `uv sync`。

首次启动会自动建库（`data/ledger.db`）并进入注册模式；也可以直接用仓库里已有的演示账号
`demo / demo123` 登录，想清空重来删掉 `data/ledger.db` 即可。

## 打包为 exe

```bash
# 目录版（推荐）：启动快，便于排查
uv run python scripts/build_exe.py
# 产物：dist/LedgerLite/LedgerLite.exe

# 单文件版：方便发给别人，首次启动会解压 2~4 秒
uv run python scripts/build_exe.py --onefile
# 产物：dist/LedgerLite.exe
```

打包后的行为：

- **数据跟着 exe 走**：`data/ logs/ exports/ backups/` 建在 exe 同级目录，整个 `dist/LedgerLite`
  文件夹可以拷到别的电脑直接用（绿色版）；换机器只拷 exe 会丢账目，记得带上 `data/ledger.db`；
- **只读资源打进包内**：`src/db/schema.sql`、图标由 `ledgerlite.spec` 的 `datas` 带入，
  运行时通过 `src.config.resource_path()` 读取；
- **自检**：`dist\LedgerLite\LedgerLite.exe --selftest` 会在不开界面的情况下检查依赖、
  数据库与内置资源，结果写入 `logs/selftest.log`，退出码 0 表示通过；
- 体积主要在 Qt6 与 matplotlib；如需进一步瘦身，可在 spec 的 `excludes` 里继续裁剪 Qt 插件。

## 测试

```bash
uv run pytest              # 全部用例（82 passed）
uv run pytest -v           # 带用例名
```

## 数据存放

| 内容 | 开发运行 | 打包后 |
| --- | --- | --- |
| 数据库 | `data/ledger.db` | `dist/LedgerLite/data/ledger.db` |
| 日志 | `logs/ledgerlite.log`（2MB 滚动，保留 5 份） | 同级 `logs/` |
| CSV 导出 | `exports/` | 同级 `exports/` |
| 数据库备份 | `backups/ledger_YYYYMMDD_HHMMSS.db` | 同级 `backups/` |

所有路径可通过环境变量 `LEDGERLITE_HOME` 重定向（便携模式、多实例）。

## CSV 格式

导出与导入使用同一套表头，UTF-8 带 BOM，Excel 可直接打开：

```csv
日期,类型,分类,金额,备注
2026-12-01,支出,餐饮,32.50,午饭
2026-12-05,收入,工资,12000.00,11 月工资
```

导入规则：

- `日期` 支持 `YYYY-MM-DD` / `YYYY/MM/DD`；
- `类型` 接受 `收入` / `支出`（也接受 `income` / `expense`）；
- `金额` 必须大于 0，最多两位小数；
- `分类` 必填，不存在的分类会自动创建；
- 校验通过的行在一个事务内写入，失败行会给出「第 N 行：原因」。

## 业务规则

1. **金额校验**：正数、整数或最多两位小数均可（全角数字自动识别），单笔不超过 1 亿元；
   内部一律以整数「分」存储，杜绝浮点误差。
2. **分类必选**：记录必须绑定有效分类，收支类型由分类决定，避免「分类是餐饮、类型是收入」这类脏数据。
3. **删除确认**：`delete_record` 必须显式传 `confirm=True`，界面会再弹一次确认框。
4. **预算预警**：按月统计支出，达到预算 80% 提醒，达到/超过 100% 判定超支，记账后立即弹窗。
5. **按月统计**：所有统计以 `YYYY-MM` 为口径，通过 `record_date` 的范围查询实现，可走索引；
   记账时若日期落在其它月份，界面会自动切到那个月份，避免「记完看不到」。
6. **数据隔离**：所有账目查询都带 `user_id` 条件，多账号互不可见。

## 设计参考与取舍

界面与分层不是凭空设计的，动手前看了几个同类开源项目，只借鉴结构与经验，没有复制代码：

| 项目 | 借鉴点 |
| --- | --- |
| [bilalyazicioglu/moneyhandler](https://github.com/bilalyazicioglu/moneyhandler)（PyQt6 + SQLite） | `controllers / models / views / data` 分层、`build.spec` 打包方式、数据独立于程序目录 |
| [duma520/Finance_App](https://github.com/duma520/Finance_App)（PySide6 记账） | 「本地优先 + CSV 导出 + 手动备份」的产品取舍，以及功能边界 |
| [mani-masteali/accounting-ap](https://github.com/mani-masteali/accounting-ap)（PyQt6，ui/logic/db） | 校验集中在 logic 层（本项目对应 service 层）、UI 不写业务规则 |

刻意**没有**引入的东西及原因：

- **SQLAlchemy / ORM**：需求明确要 dao 层写 SQL，手写更透明，也少一层依赖；
- **pandas**：CSV 用标准库 `csv` 足够，pandas 会让 exe 再大一圈；
- **passlib**：需求指定 `hashlib`，直接用 `hashlib.pbkdf2_hmac` 更可控；
- **qt-material 等主题库**：配色要贴合中文账本场景，自己维护 `theme.py` 更灵活。

## 快捷键

| 快捷键 | 作用 |
| --- | --- |
| `Ctrl + N` | 记一笔 |
| `F5` | 刷新当前页 |
| `Enter` | 对话框内提交 |

## 已知取舍

- 单机单进程，SQLite 采用单连接 + WAL，不做并发写入优化；
- 备份只做「复制出去」，不支持界面上一键还原（避免误操作毁库），恢复请手动替换 `data/ledger.db`；
- 不提供分类管理界面，内置 15 个常用分类，导入时可自动扩展；
- 打包产物未做代码签名，Windows SmartScreen 可能提示「未知发布者」。

## 许可

MIT，见 [license](license)。仅用于学习与个人使用。
