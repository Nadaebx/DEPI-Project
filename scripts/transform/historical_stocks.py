"""
============================================================
SILVER LAYER — Transform: Historical Stocks
============================================================
Reads uncleaned historical data/World-Stock-Prices-Dataset.csv
Cleans and formats to match stock_prices.parquet
Saves to data/silver/historical_stock_prices.parquet
"""
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
import yaml
import logging
import sys

Path("data/logs").mkdir(parents=True, exist_ok=True)
if hasattr(sys, 'stdout') and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler("data/logs/historical_stocks.log", encoding="utf-8")])
log = logging.getLogger(__name__)

with open("configs/config.yaml", "r") as f:
    config = yaml.safe_load(f)

silver_path = config["paths"]["silver"]
Path(silver_path).mkdir(parents=True, exist_ok=True)
tracked_tickers = [t for sector in config['tickers'].values() for t in sector]
sector_map = {t: sector for sector, tickers in config['tickers'].items() for t in tickers}

log.info("=== STARTING Historical Stock Silver Transform ===")
file_path = "uncleaned historical data/World-Stock-Prices-Dataset.csv"
if not Path(file_path).exists():
    log.error(f"File not found: {file_path}")
    sys.exit(1)

df = pd.read_csv(file_path)
log.info(f"Loaded {len(df)} rows from historical dataset.")

# Filter to tracked tickers
df = df[df["Ticker"].isin(tracked_tickers)].copy()
log.info(f"Filtered down to {len(df)} rows matching tracked tickers.")

# Map sector
df["sector"] = df["Ticker"].map(sector_map)

# Rename columns
rename_map = {
    "Date": "trade_date",
    "Ticker": "symbol",
    "Open": "open_price",
    "High": "high_price",
    "Low": "low_price",
    "Close": "close_price",
    "Volume": "volume"
}
df.rename(columns=rename_map, inplace=True)

# Parse Date
df["trade_date"] = pd.to_datetime(df["trade_date"], utc=True).dt.date

keep_cols = ["trade_date", "symbol", "sector", "open_price", "high_price", "low_price", "close_price", "volume"]
df = df[keep_cols].copy()

# Drop duplicates & nulls
df.drop_duplicates(subset=["trade_date", "symbol"], inplace=True)
df.dropna(subset=["trade_date", "symbol", "close_price"], inplace=True)
df.sort_values(["symbol", "trade_date"], inplace=True)

# Feature engineering
df["trade_date"] = pd.to_datetime(df["trade_date"])
df["daily_return_pct"] = (df.groupby("symbol")["close_price"].pct_change() * 100).round(4)
df["price_change"] = (df["close_price"] - df["open_price"]).round(4)
df["price_range"] = (df["high_price"] - df["low_price"]).round(4)
df["volume_ma_7"] = (df.groupby("symbol")["volume"].transform(lambda x: x.rolling(7, min_periods=1).mean())).round(0)
df["transformed_at"] = datetime.now().isoformat()

output_path = Path(silver_path) / "historical_stock_prices.parquet"
df.to_parquet(output_path, index=False)
log.info(f"=== DONE: {len(df)} rows saved to {output_path} ===")
