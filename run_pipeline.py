"""
============================================================
MAIN PIPELINE ORCHESTRATOR — run_pipeline.py
============================================================
Runs the full ETL pipeline in order:
  1. EXTRACT Bronze: Yahoo Finance + NewsAPI
  2. TRANSFORM Silver: Clean stocks + news + company info
  3. LOAD Gold: Build SQLite warehouse

Usage:
  python run_pipeline.py              # run all steps
  python run_pipeline.py --step extract
  python run_pipeline.py --step transform
  python run_pipeline.py --step load
"""

import subprocess
import sys
import logging
import argparse
from datetime import datetime
from pathlib import Path

# -------------------------------------------------------
# SETUP
# -------------------------------------------------------
Path("data/logs").mkdir(parents=True, exist_ok=True)

# Reconfigure stdout to support emojis on Windows
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("data/logs/pipeline.log", encoding="utf-8")
    ]
)
log = logging.getLogger(__name__)

# -------------------------------------------------------
# STEPS
# -------------------------------------------------------
STEPS = {
    "extract": [
        ("Yahoo Finance",  "scripts/extract/yahoo_finance.py"),
        ("NewsAPI",        "scripts/extract/news_api.py"),
    ],
    "transform": [
        ("Clean Stocks",   "scripts/transform/clean_stock.py"),
        ("Clean News",     "scripts/transform/clean_news.py"),
        ("Company Info",   "scripts/transform/company_info.py"),
    ],
    "load": [
        ("Load SQLite",    "scripts/load/load_sqlite.py"),
    ]
}

# -------------------------------------------------------
# RUN STEP
# -------------------------------------------------------
def run_script(name: str, script_path: str) -> bool:
    log.info(f"  ▶ Running: {name} ({script_path})")
    start = datetime.now()
    result = subprocess.run(
        [sys.executable, script_path],
        capture_output=False,
        text=True
    )
    elapsed = (datetime.now() - start).seconds
    if result.returncode == 0:
        log.info(f"  ✅ {name} — DONE ({elapsed}s)")
        return True
    else:
        log.error(f"  ❌ {name} — FAILED (exit code {result.returncode})")
        return False

# -------------------------------------------------------
# MAIN
# -------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Stock Pipeline Orchestrator")
    parser.add_argument(
        "--step",
        choices=["extract", "transform", "load", "all"],
        default="all",
        help="Which step to run (default: all)"
    )
    args = parser.parse_args()

    run_steps = list(STEPS.keys()) if args.step == "all" else [args.step]

    log.info("=" * 60)
    log.info(f"STOCK MARKET DATA PIPELINE — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    log.info(f"Steps to run: {run_steps}")
    log.info("=" * 60)

    total_success = 0
    total_fail    = 0

    for step in run_steps:
        log.info(f"\n{'='*40}")
        log.info(f"PHASE: {step.upper()}")
        log.info(f"{'='*40}")

        for name, script in STEPS[step]:
            ok = run_script(name, script)
            if ok:
                total_success += 1
            else:
                total_fail += 1

    log.info(f"\n{'='*60}")
    log.info(f"PIPELINE COMPLETE — ✅ {total_success} succeeded | ❌ {total_fail} failed")
    log.info(f"{'='*60}")

    if total_fail == 0:
        log.info("🎉 All steps completed successfully!")
        log.info("👉 Start the dashboard API: python scripts/serve_api.py")
    else:
        log.warning("⚠️  Some steps failed — check logs in data/logs/")


if __name__ == "__main__":
    main()
