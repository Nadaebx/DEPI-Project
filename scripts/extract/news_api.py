"""
============================================================
BRONZE LAYER — Extract: Financial News via NewsAPI
============================================================
Reads topics from config.yaml, fetches news for last N days.
Saves raw data to: data/bronze/news/category=X/topic=Y/YYYY-MM-DD/
"""

import requests
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
import json
import yaml
import logging
import time
import sys
import os
from dotenv import load_dotenv

# -------------------------------------------------------
# SETUP
# -------------------------------------------------------
load_dotenv()
Path("data/logs").mkdir(parents=True, exist_ok=True)

if hasattr(sys, 'stdout') and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("data/logs/extract_news.log", encoding="utf-8")
    ]
)
log = logging.getLogger(__name__)

# -------------------------------------------------------
# LOAD CONFIG
# -------------------------------------------------------
with open("configs/config.yaml", "r") as f:
    config = yaml.safe_load(f)

news_config = config["news_api"]
topics      = config["topics"]
bronze_path = config["paths"]["bronze"]

NEWS_API_KEY = os.getenv("NEWS_API_KEY", "71cfd17a96b9419bb6add03d8876b889")
run_date     = datetime.now().strftime("%Y-%m-%d")
from_date    = (datetime.now() - timedelta(days=news_config["days_back"])).strftime("%Y-%m-%d")

log.info(f"=== STARTING NewsAPI Extract | Date: {run_date} | From: {from_date} ===")

# -------------------------------------------------------
# FETCH FUNCTION
# -------------------------------------------------------
def fetch_news(query: str) -> dict:
    params = {
        "q":        query,
        "language": news_config["language"],
        "sortBy":   news_config["sort_by"],
        "pageSize": news_config["page_size"],
        "searchIn": news_config["search_in"],
        "from":     from_date,
        "to":       run_date,
        "apiKey":   NEWS_API_KEY
    }
    for attempt in range(3):
        try:
            r = requests.get(news_config["base_url"], params=params, timeout=30)
            r.raise_for_status()
            return r.json()
        except requests.exceptions.RequestException as e:
            log.warning(f"    Attempt {attempt+1} failed: {e}")
            time.sleep(2)
    return {"articles": [], "totalResults": 0}

# -------------------------------------------------------
# RUN
# -------------------------------------------------------
success_count = 0
fail_count    = 0

for category, keywords in topics.items():
    for keyword in keywords:
        try:
            safe_keyword = keyword.replace(" ", "_").replace("/", "_")[:50]
            log.info(f"  Fetching [{category}] — {keyword}")

            output_dir = Path(f"{bronze_path}/news/category={category}/topic={safe_keyword}/{run_date}")
            output_dir.mkdir(parents=True, exist_ok=True)

            data = fetch_news(keyword)

            # Save raw JSON
            with open(output_dir / "news.json", "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

            articles = data.get("articles", [])
            log.info(f"    Got {len(articles)} articles")

            if articles:
                rows = []
                for a in articles:
                    rows.append({
                        "category":    category,
                        "keyword":     keyword,
                        "source":      a.get("source", {}).get("name", ""),
                        "author":      a.get("author", ""),
                        "title":       a.get("title", ""),
                        "description": a.get("description", ""),
                        "url":         a.get("url", ""),
                        "publishedAt": a.get("publishedAt", ""),
                        "content":     a.get("content", ""),
                        "extracted_at": datetime.now().isoformat()
                    })

                df = pd.DataFrame(rows)
                df.to_parquet(output_dir / "articles.parquet", index=False)
                log.info(f"    Saved articles.parquet ({len(df)} rows)")

            success_count += 1
            time.sleep(0.3)  # polite delay

        except Exception as e:
            log.error(f"  FAILED [{category}] {keyword}: {e}")
            fail_count += 1

log.info(f"=== DONE: {success_count} succeeded, {fail_count} failed ===")
