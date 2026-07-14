-- ============================================================
-- GOLD LAYER — SQLite Schema: Star Schema
-- ============================================================
-- Run this once to create the database structure.
-- Then use create_fact_tables.py to load data.
-- ============================================================


-- -------------------------------------------------------
-- DIMENSION: Companies
-- -------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_company (
    company_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol        TEXT    NOT NULL UNIQUE,
    sector        TEXT,
    company_name  TEXT,
    ceo           TEXT,
    industry      TEXT,
    country       TEXT,
    currency      TEXT    DEFAULT 'USD',
    exchange      TEXT,
    market_cap    REAL,
    employees     INTEGER,
    website       TEXT,
    pe_ratio      REAL,
    dividend_yield REAL,
    week_52_high  REAL,
    week_52_low   REAL,
    avg_volume    REAL,
    description   TEXT,
    updated_at    TEXT
);

-- -------------------------------------------------------
-- DIMENSION: Date
-- -------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_date (
    date_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    full_date     TEXT    NOT NULL UNIQUE,
    year          INTEGER,
    quarter       INTEGER,
    month         INTEGER,
    month_name    TEXT,
    week          INTEGER,
    day_of_month  INTEGER,
    day_of_week   INTEGER,
    day_name      TEXT,
    is_weekend    INTEGER DEFAULT 0
);

-- -------------------------------------------------------
-- DIMENSION: News Category
-- -------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_category (
    category_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    category_name TEXT    NOT NULL UNIQUE,
    description   TEXT
);

-- -------------------------------------------------------
-- FACT: Stock Prices (daily OHLCV)
-- -------------------------------------------------------
CREATE TABLE IF NOT EXISTS fact_stock_prices (
    price_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    trade_date        TEXT    NOT NULL,
    symbol            TEXT    NOT NULL,
    sector            TEXT,
    open_price        REAL,
    high_price        REAL,
    low_price         REAL,
    close_price       REAL    NOT NULL,
    volume            INTEGER,
    daily_return_pct  REAL,
    price_change      REAL,
    price_range       REAL,
    volume_ma_7       REAL,
    loaded_at         TEXT,
    UNIQUE(trade_date, symbol)
);

-- -------------------------------------------------------
-- FACT: News Articles
-- -------------------------------------------------------
CREATE TABLE IF NOT EXISTS fact_news (
    news_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    published_date   TEXT,
    category         TEXT,
    keyword          TEXT,
    source           TEXT,
    author           TEXT,
    title            TEXT,
    description      TEXT,
    url              TEXT    UNIQUE,
    sentiment_score  REAL    DEFAULT 0.0,
    sentiment_label  TEXT    DEFAULT 'neutral',
    loaded_at        TEXT
);

-- -------------------------------------------------------
-- INDEXES for performance
-- -------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_stock_symbol      ON fact_stock_prices(symbol);
CREATE INDEX IF NOT EXISTS idx_stock_date        ON fact_stock_prices(trade_date);
CREATE INDEX IF NOT EXISTS idx_stock_sector      ON fact_stock_prices(sector);
CREATE INDEX IF NOT EXISTS idx_news_date         ON fact_news(published_date);
CREATE INDEX IF NOT EXISTS idx_news_category     ON fact_news(category);
CREATE INDEX IF NOT EXISTS idx_news_sentiment    ON fact_news(sentiment_label);
