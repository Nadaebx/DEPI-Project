"""
============================================================
GOLD LAYER — Load: Build SQLite Warehouse (Star Schema)
============================================================
Reads Silver Parquet files and loads them into SQLite:
  - dim_company
  - dim_date
  - dim_category
  - fact_stock_prices (daily + historical)
  - fact_news (daily + historical)
Then creates analytical views.
"""

import pandas as pd
import numpy as np
import sqlite3
from pathlib import Path
from datetime import datetime, date, timedelta
import yaml
import logging
import sys

# -------------------------------------------------------
# SETUP
# -------------------------------------------------------
Path("data/logs").mkdir(parents=True, exist_ok=True)
if hasattr(sys, 'stdout') and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("data/logs/load_gold.log", encoding="utf-8")
    ]
)
log = logging.getLogger(__name__)

with open("configs/config.yaml", "r") as f:
    config = yaml.safe_load(f)

silver_path = config["paths"]["silver"]
db_path     = config["database"]["path"]
Path("data/gold").mkdir(parents=True, exist_ok=True)

log.info(f"=== STARTING Gold Load → SQLite: {db_path} ===")

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# -------------------------------------------------------
# CREATE SCHEMA
# -------------------------------------------------------
log.info("Creating schema...")
with open("sql/create_tables.sql", "r") as f:
    schema_sql = f.read()

for stmt in schema_sql.split(";"):
    stmt = stmt.strip()
    if stmt:
        cursor.execute(stmt)
conn.commit()

# -------------------------------------------------------
# LOAD dim_company
# -------------------------------------------------------
log.info("Loading dim_company...")
company_file = Path(silver_path) / "company_info.parquet"
if company_file.exists():
    df_co = pd.read_parquet(company_file)
    for _, row in df_co.iterrows():
        cursor.execute("""
            INSERT OR REPLACE INTO dim_company
            (symbol, sector, company_name, ceo, industry, country, currency, exchange,
             market_cap, employees, website, pe_ratio, dividend_yield,
             week_52_high, week_52_low, avg_volume, description, updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            row.get("symbol"), row.get("sector"), row.get("company_name"), row.get("ceo"),
            row.get("industry"), row.get("country"), row.get("currency", "USD"),
            row.get("exchange"), row.get("market_cap"), row.get("employees"),
            row.get("website"), row.get("pe_ratio"), row.get("dividend_yield"),
            row.get("52w_high"), row.get("52w_low"), row.get("avg_volume"),
            row.get("description"), datetime.now().isoformat()
        ))
    conn.commit()
    log.info(f"  Loaded {len(df_co)} companies")
else:
    log.warning("company_info.parquet not found, skipping dim_company")

# -------------------------------------------------------
# COMBINE PIPELINE AND HISTORICAL DATA
# -------------------------------------------------------
def load_and_combine(regular_file, hist_file):
    dfs = []
    if Path(regular_file).exists():
        dfs.append(pd.read_parquet(regular_file))
    if Path(hist_file).exists():
        dfs.append(pd.read_parquet(hist_file))
    
    if not dfs:
        return None
    return pd.concat(dfs, ignore_index=True)

df_st = load_and_combine(Path(silver_path) / "stock_prices.parquet", Path(silver_path) / "historical_stock_prices.parquet")
if df_st is not None and not df_st.empty:
    # Fix Boundary Problem: Recalculate metrics on the unified dataset chronologically
    df_st.sort_values(["symbol", "trade_date"], inplace=True)
    df_st["daily_return_pct"] = (df_st.groupby("symbol")["close_price"].pct_change() * 100).round(4)
    df_st["price_change"] = (df_st["close_price"] - df_st["open_price"]).round(4)
    df_st["price_range"] = (df_st["high_price"] - df_st["low_price"]).round(4)
    df_st["volume_ma_7"] = (df_st.groupby("symbol")["volume"].transform(lambda x: x.rolling(7, min_periods=1).mean())).round(0)

df_news = load_and_combine(Path(silver_path) / "news_articles.parquet", Path(silver_path) / "historical_news_articles.parquet")

# -------------------------------------------------------
# LOAD dim_date (generate full date range)
# -------------------------------------------------------
log.info("Loading dim_date...")
if df_st is not None and not df_st.empty:
    df_st["trade_date"] = pd.to_datetime(df_st["trade_date"])
    min_date = df_st["trade_date"].min()
    max_date = df_st["trade_date"].max()
else:
    min_date = datetime.now() - timedelta(days=90)
    max_date = datetime.now()

day_range = pd.date_range(start=min_date, end=max_date, freq="D")
month_names = {1:"January",2:"February",3:"March",4:"April",5:"May",6:"June",
               7:"July",8:"August",9:"September",10:"October",11:"November",12:"December"}
day_names   = {0:"Monday",1:"Tuesday",2:"Wednesday",3:"Thursday",4:"Friday",5:"Saturday",6:"Sunday"}

for d in day_range:
    cursor.execute("""
        INSERT OR IGNORE INTO dim_date
        (full_date, year, quarter, month, month_name, week, day_of_month, day_of_week, day_name, is_weekend)
        VALUES (?,?,?,?,?,?,?,?,?,?)
    """, (
        d.strftime("%Y-%m-%d"), d.year, (d.month - 1) // 3 + 1, d.month,
        month_names[d.month], d.isocalendar()[1], d.day, d.weekday(),
        day_names[d.weekday()], 1 if d.weekday() >= 5 else 0
    ))
conn.commit()
log.info(f"  Generated {len(day_range)} date records")

# -------------------------------------------------------
# LOAD dim_category
# -------------------------------------------------------
log.info("Loading dim_category...")
if df_news is not None and not df_news.empty:
    for cat in df_news["category"].dropna().unique():
        cursor.execute("""
            INSERT OR IGNORE INTO dim_category (category_name) VALUES (?)
        """, (cat,))
    conn.commit()
    log.info(f"  Loaded {df_news['category'].nunique()} categories")

# -------------------------------------------------------
# LOAD fact_stock_prices (BULK INSERT)
# -------------------------------------------------------
log.info("Loading fact_stock_prices...")
if df_st is not None and not df_st.empty:
    df_st["trade_date"] = pd.to_datetime(df_st["trade_date"]).dt.strftime("%Y-%m-%d")
    df_st["loaded_at"]  = datetime.now().isoformat()
    df_st = df_st.replace({np.nan: None})

    records = df_st[[
        "trade_date", "symbol", "sector", "open_price", "high_price", "low_price",
        "close_price", "volume", "daily_return_pct", "price_change", "price_range",
        "volume_ma_7", "loaded_at"
    ]].values.tolist()

    cursor.executemany("""
        INSERT OR REPLACE INTO fact_stock_prices
        (trade_date, symbol, sector, open_price, high_price, low_price,
         close_price, volume, daily_return_pct, price_change, price_range,
         volume_ma_7, loaded_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, records)
    conn.commit()
    log.info(f"  Loaded {len(records)} stock price rows")

# -------------------------------------------------------
# LOAD fact_news (BULK INSERT)
# -------------------------------------------------------
log.info("Loading fact_news...")
if df_news is not None and not df_news.empty:
    df_news["published_date"] = df_news["published_date"].astype(str)
    df_news["loaded_at"]      = datetime.now().isoformat()
    df_news = df_news.replace({np.nan: None})
    
    # Ensure all required columns exist, fill with defaults if missing
    expected_cols = ["published_date", "category", "keyword", "source", "author", "title", "description", "url", "sentiment_score", "sentiment_label", "loaded_at"]
    for col in expected_cols:
        if col not in df_news.columns:
            df_news[col] = "" if col != "sentiment_score" else 0.0

    records = df_news[expected_cols].values.tolist()

    cursor.executemany("""
        INSERT OR IGNORE INTO fact_news
        (published_date, category, keyword, source, author, title,
         description, url, sentiment_score, sentiment_label, loaded_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)
    """, records)
    conn.commit()
    log.info(f"  Loaded {len(records)} news articles")

# -------------------------------------------------------
# CREATE VIEWS
# -------------------------------------------------------
log.info("Creating analytical views...")
with open("sql/views.sql", "r") as f:
    views_sql = f.read()

try:
    cursor.executescript(views_sql)
except sqlite3.OperationalError as e:
    log.warning(f"  View error: {e}")
conn.commit()

# -------------------------------------------------------
# SUMMARY
# -------------------------------------------------------
tables = ["dim_company", "dim_date", "dim_category", "fact_stock_prices", "fact_news"]
log.info("=== GOLD LAYER SUMMARY ===")
for t in tables:
    count = cursor.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    log.info(f"  {t}: {count:,} rows")

conn.close()
log.info("=== DONE: SQLite Warehouse loaded successfully ===")
