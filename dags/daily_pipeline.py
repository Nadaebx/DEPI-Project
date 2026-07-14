"""
============================================================
DAGS / Scheduled Pipeline — daily_pipeline.py
============================================================
Run this script daily to refresh all data.
Uses Windows Task Scheduler or cron (Linux/Mac).

Usage:
  python dags/daily_pipeline.py

Schedule (Windows Task Scheduler):
  Action:  python D:\stock_pipeline\dags\daily_pipeline.py
  Trigger: Daily at 07:00 AM
"""

import subprocess
import sys
import logging
from datetime import datetime
from pathlib import Path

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
        logging.FileHandler("data/logs/daily_pipeline.log", encoding="utf-8")
    ]
)
log = logging.getLogger(__name__)

# -------------------------------------------------------
# RUN FULL PIPELINE
# -------------------------------------------------------
log.info("=" * 60)
log.info(f"DAILY PIPELINE START — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
log.info("=" * 60)

result = subprocess.run(
    [sys.executable, "run_pipeline.py", "--step", "all"],
    cwd=str(Path(__file__).parent.parent),
    capture_output=False
)

if result.returncode == 0:
    log.info("✅ Daily pipeline completed successfully!")
else:
    log.error(f"❌ Daily pipeline failed with exit code {result.returncode}")

log.info("=" * 60)
