"""
============================================================
BRONZE LAYER — Extract: Yahoo Finance Stock Data
============================================================
Reads tickers from config.yaml and downloads:
  - Historical price data (3 months, daily)
  - Company info/metadata
Saves raw data to: data/bronze/yahoo_finance/sector=X/symbol=Y/YYYY-MM-DD/
"""

import yfinance as yf
import pandas as pd
from pathlib import Path
from datetime import datetime
import json
import yaml
import logging
import time
import sys

# -------------------------------------------------------
# SETUP LOGGING
# -------------------------------------------------------
Path("data/logs").mkdir(parents=True, exist_ok=True)
if hasattr(sys, 'stdout') and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("data/logs/extract_stocks.log", encoding="utf-8")
    ]
)
log = logging.getLogger(__name__)

# -------------------------------------------------------
# LOAD CONFIG
# -------------------------------------------------------
with open("configs/config.yaml", "r") as f:
    config = yaml.safe_load(f)

tickers_config = config["tickers"]
yf_config      = config["yahoo_finance"]
bronze_path    = config["paths"]["bronze"]
run_date       = datetime.now().strftime("%Y-%m-%d")

log.info(f"=== STARTING Yahoo Finance Extract | Date: {run_date} ===")

# -------------------------------------------------------
# EXTRACT
# -------------------------------------------------------
success_count = 0
fail_count    = 0

for sector, symbols in tickers_config.items():
    for symbol in symbols:
        try:
            log.info(f"  Downloading [{sector}] {symbol} ...")

            output_dir = Path(f"{bronze_path}/yahoo_finance/sector={sector}/symbol={symbol}/{run_date}")
            output_dir.mkdir(parents=True, exist_ok=True)

            ticker = yf.Ticker(symbol)

            # --- Historical prices ---
            hist = ticker.history(
                period=yf_config["period"],
                interval=yf_config["interval"]
            )

            if hist.empty:
                log.warning(f"  No price data for {symbol}, skipping.")
                fail_count += 1
                continue

            hist = hist.reset_index()
            hist["symbol"] = symbol
            hist["sector"] = sector
            hist["extracted_at"] = datetime.now().isoformat()

            # Flatten column names (handle MultiIndex)
            hist.columns = [str(c) for c in hist.columns]

            hist.to_parquet(output_dir / "prices.parquet", index=False)
            log.info(f"    Saved prices.parquet ({len(hist)} rows)")

            # --- Company metadata ---
            info = ticker.info
            info["_symbol"]       = symbol
            info["_sector"]       = sector
            info["_extracted_at"] = datetime.now().isoformat()

            with open(output_dir / "info.json", "w", encoding="utf-8") as f:
                json.dump(info, f, indent=2, default=str, ensure_ascii=False)

            log.info(f"    Saved info.json")

            success_count += 1
            time.sleep(0.5)  # polite delay

        except Exception as e:
            log.error(f"  FAILED {symbol}: {e}")
            fail_count += 1

log.info(f"=== DONE: {success_count} succeeded, {fail_count} failed ===")
