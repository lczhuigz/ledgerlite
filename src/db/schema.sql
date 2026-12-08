-- 轻账本表结构
-- 金额统一以「分」为单位的整数存储，避免浮点误差。
-- 时间统一以 TEXT 存储：日期 YYYY-MM-DD，月份 YYYY-MM，时间戳 YYYY-MM-DD HH:MM:SS。

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS categories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL,
    type       TEXT    NOT NULL CHECK (type IN ('income', 'expense')),
    is_preset  INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0,
    UNIQUE (name, type)
);

CREATE TABLE IF NOT EXISTS records (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    category_id  INTEGER NOT NULL REFERENCES categories (id) ON DELETE RESTRICT,
    type         TEXT    NOT NULL CHECK (type IN ('income', 'expense')),
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    record_date  TEXT    NOT NULL,
    note         TEXT    NOT NULL DEFAULT '',
    created_at   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_records_user_date ON records (user_id, record_date);
CREATE INDEX IF NOT EXISTS idx_records_category ON records (category_id);

CREATE TABLE IF NOT EXISTS budgets (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    year_month   TEXT    NOT NULL,
    amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0),
    updated_at   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (user_id, year_month)
);

-- 预置分类（幂等：重复初始化不会插入重复数据）
INSERT OR IGNORE INTO categories (name, type, is_preset, sort_order) VALUES
    ('餐饮',     'expense', 1, 10),
    ('交通',     'expense', 1, 20),
    ('购物',     'expense', 1, 30),
    ('居住',     'expense', 1, 40),
    ('娱乐',     'expense', 1, 50),
    ('医疗',     'expense', 1, 60),
    ('学习',     'expense', 1, 70),
    ('人情',     'expense', 1, 80),
    ('其他支出', 'expense', 1, 90),
    ('工资',     'income',  1, 10),
    ('奖金',     'income',  1, 20),
    ('理财收益', 'income',  1, 30),
    ('兼职',     'income',  1, 40),
    ('红包',     'income',  1, 50),
    ('其他收入', 'income',  1, 90);
