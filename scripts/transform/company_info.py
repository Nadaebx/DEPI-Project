"""
============================================================
SILVER LAYER — Transform: Company Info / Dimension
============================================================
Reads info.json files from Bronze layer and builds a clean
company dimension table with key metadata.
Saves to: data/silver/company_info.parquet
"""

import pandas as pd
import json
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
        logging.FileHandler("data/logs/transform_company.log", encoding="utf-8")
    ]
)
log = logging.getLogger(__name__)

with open("configs/config.yaml", "r") as f:
    config = yaml.safe_load(f)

bronze_path = config["paths"]["bronze"]
silver_path = config["paths"]["silver"]
Path(silver_path).mkdir(parents=True, exist_ok=True)

log.info("=== STARTING Company Info Transform ===")

# -------------------------------------------------------
# READ INFO JSON FILES
# -------------------------------------------------------
bronze_dir = Path(f"{bronze_path}/yahoo_finance")
json_files  = list(bronze_dir.rglob("info.json"))
log.info(f"Found {len(json_files)} info.json files")

rows = []
for jf in json_files:
    try:
        with open(jf, "r", encoding="utf-8") as f:
            info = json.load(f)

        ceo_name = ""
        for off in info.get("companyOfficers", []):
            if "CEO" in str(off.get("title", "")):
                ceo_name = off.get("name", "")
                break

        rows.append({
            "symbol":              info.get("_symbol", ""),
            "sector":              info.get("_sector", ""),
            "company_name":        info.get("shortName",        info.get("longName", "")),
            "ceo":                 ceo_name,
            "industry":            info.get("industry",         ""),
            "country":             info.get("country",          ""),
            "currency":            info.get("currency",         "USD"),
            "exchange":            info.get("exchange",         ""),
            "market_cap":          info.get("marketCap",        None),
            "employees":           info.get("fullTimeEmployees", None),
            "website":             info.get("website",          ""),
            "description":         info.get("longBusinessSummary", "")[:500],
            "pe_ratio":            info.get("trailingPE",       None),
            "dividend_yield":      info.get("dividendYield",    None),
            "52w_high":            info.get("fiftyTwoWeekHigh", None),
            "52w_low":             info.get("fiftyTwoWeekLow",  None),
            "avg_volume":          info.get("averageVolume",    None),
            "extracted_at":        info.get("_extracted_at",    ""),
            "transformed_at":      datetime.now().isoformat()
        })
    except Exception as e:
        log.warning(f"  Could not read {jf}: {e}")

df = pd.DataFrame(rows)

# Keep only latest record per symbol (most recent extracted_at)
df.sort_values("extracted_at", ascending=False, inplace=True)
df.drop_duplicates(subset=["symbol"], keep="first", inplace=True)

output_path = Path(silver_path) / "company_info.parquet"
df.to_parquet(output_path, index=False)

log.info(f"=== DONE: {len(df)} companies saved to {output_path} ===")
log.info(f"Companies: {df['symbol'].tolist()}")
