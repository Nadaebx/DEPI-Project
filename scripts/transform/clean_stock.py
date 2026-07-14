"""
============================================================
SILVER LAYER — Transform: Clean Stock Price Data
============================================================
Reads all Bronze Parquet files (prices.parquet) and:
  - Standardizes column names
  - Drops duplicates & nulls
  - Adds calculated features:
      * daily_return_pct
      * price_change
      * volume_ma_7 (7-day moving average)
      * price_range (high - low)
Saves to: data/silver/stock_prices.parquet
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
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
        logging.FileHandler("data/logs/transform_stocks.log", encoding="utf-8")
    ]
)
log = logging.getLogger(__name__)

with open("configs/config.yaml", "r") as f:
    config = yaml.safe_load(f)

bronze_path = config["paths"]["bronze"]
silver_path = config["paths"]["silver"]
Path(silver_path).mkdir(parents=True, exist_ok=True)

log.info("=== STARTING Stock Silver Transform ===")

# -------------------------------------------------------
# READ ALL BRONZE PRICE FILES
# -------------------------------------------------------
bronze_dir = Path(f"{bronze_path}/yahoo_finance")
parquet_files = list(bronze_dir.rglob("prices.parquet"))
log.info(f"Found {len(parquet_files)} price files in Bronze layer")

if not parquet_files:
    log.error("No parquet files found! Run extract first.")
    sys.exit(1)

dfs = []
for f in parquet_files:
    try:
        df = pd.read_parquet(f)
        dfs.append(df)
    except Exception as e:
        log.warning(f"  Could not read {f}: {e}")

df_all = pd.concat(dfs, ignore_index=True)
log.info(f"Raw rows loaded: {len(df_all)}")

# -------------------------------------------------------
# STANDARDIZE COLUMNS
# -------------------------------------------------------
df_all.columns = df_all.columns.str.lower().str.replace(" ", "_")

# Rename columns to standard names
rename_map = {
    "date":       "trade_date",
    "open":       "open_price",
    "high":       "high_price",
    "low":        "low_price",
    "close":      "close_price",
    "volume":     "volume",
    "dividends":  "dividends",
    "stock_splits": "stock_splits"
}
df_all.rename(columns={k: v for k, v in rename_map.items() if k in df_all.columns}, inplace=True)

# -------------------------------------------------------
# CLEAN
# -------------------------------------------------------
# Parse dates
df_all["trade_date"] = pd.to_datetime(df_all["trade_date"], utc=True).dt.date

# Keep essential columns
keep_cols = ["trade_date", "symbol", "sector", "open_price", "high_price",
             "low_price", "close_price", "volume"]
available = [c for c in keep_cols if c in df_all.columns]
df_all = df_all[available].copy()

# Drop duplicates
before = len(df_all)
df_all.drop_duplicates(subset=["trade_date", "symbol"], inplace=True)
log.info(f"Dropped {before - len(df_all)} duplicate rows")

# Drop rows missing critical values
df_all.dropna(subset=["trade_date", "symbol", "close_price"], inplace=True)

# Sort
df_all.sort_values(["symbol", "trade_date"], inplace=True)

# -------------------------------------------------------
# FEATURE ENGINEERING
# -------------------------------------------------------
df_all["trade_date"] = pd.to_datetime(df_all["trade_date"])

# Daily return %
df_all["daily_return_pct"] = (
    df_all.groupby("symbol")["close_price"]
    .pct_change() * 100
).round(4)

# Price change (absolute)
df_all["price_change"] = (
    df_all["close_price"] - df_all["open_price"]
).round(4)

# Price range
df_all["price_range"] = (
    df_all["high_price"] - df_all["low_price"]
).round(4)

# 7-day volume moving average
df_all["volume_ma_7"] = (
    df_all.groupby("symbol")["volume"]
    .transform(lambda x: x.rolling(7, min_periods=1).mean())
).round(0)

# Add transform timestamp
df_all["transformed_at"] = datetime.now().isoformat()

# -------------------------------------------------------
# SAVE TO SILVER
# -------------------------------------------------------
output_path = Path(silver_path) / "stock_prices.parquet"
df_all.to_parquet(output_path, index=False)

log.info(f"=== DONE: {len(df_all)} rows saved to {output_path} ===")
log.info(f"Symbols: {df_all['symbol'].nunique()} | Date range: {df_all['trade_date'].min()} → {df_all['trade_date'].max()}")
