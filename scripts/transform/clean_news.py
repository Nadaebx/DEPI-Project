"""
============================================================
SILVER LAYER — Transform: Clean News + Sentiment Analysis
============================================================
Reads all Bronze news Parquet files and:
  - Deduplicates articles by URL
  - Cleans text fields
  - Parses publishedAt dates
  - Adds sentiment score via TextBlob (polarity -1 to +1)
  - Adds sentiment_label (positive / neutral / negative)
Saves to: data/silver/news_articles.parquet
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
import re
import yaml
import logging
import sys

try:
    from transformers import pipeline
    # Load FinBERT model for financial sentiment
    finbert = pipeline("sentiment-analysis", model="ProsusAI/finbert")
    AI_AVAILABLE = True
except ImportError:
    AI_AVAILABLE = False
    finbert = None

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
        logging.FileHandler("data/logs/transform_news.log", encoding="utf-8")
    ]
)
log = logging.getLogger(__name__)

with open("configs/config.yaml", "r") as f:
    config = yaml.safe_load(f)

bronze_path = config["paths"]["bronze"]
silver_path = config["paths"]["silver"]
Path(silver_path).mkdir(parents=True, exist_ok=True)

log.info(f"=== STARTING News Silver Transform | AI (FinBERT): {AI_AVAILABLE} ===")

# -------------------------------------------------------
# READ ALL BRONZE NEWS FILES
# -------------------------------------------------------
bronze_dir   = Path(f"{bronze_path}/news")
parquet_files = list(bronze_dir.rglob("articles.parquet"))
log.info(f"Found {len(parquet_files)} article files in Bronze layer")

if not parquet_files:
    log.error("No news parquet files found! Run news_api.py extract first.")
    sys.exit(1)

dfs = []
for f in parquet_files:
    try:
        df = pd.read_parquet(f)
        dfs.append(df)
    except Exception as e:
        log.warning(f"  Could not read {f}: {e}")

df_all = pd.concat(dfs, ignore_index=True)
log.info(f"Raw articles loaded: {len(df_all)}")

# -------------------------------------------------------
# CLEAN
# -------------------------------------------------------
# Drop duplicates by URL
before = len(df_all)
df_all.drop_duplicates(subset=["url"], inplace=True)
log.info(f"Dropped {before - len(df_all)} duplicate articles")

# Parse dates
df_all["published_date"] = pd.to_datetime(df_all["publishedAt"], errors="coerce", utc=True)
df_all["published_date"] = df_all["published_date"].dt.date
df_all.drop(columns=["publishedAt"], inplace=True, errors="ignore")

# Fill empty strings
for col in ["title", "description", "content", "author", "source"]:
    if col in df_all.columns:
        df_all[col] = df_all[col].fillna("").str.strip()

# Drop rows with no title
df_all = df_all[df_all["title"] != ""].copy()

# Clean title text (remove [+N chars] suffix from NewsAPI)
df_all["title"] = df_all["title"].str.replace(r"\[\+\d+ chars\]", "", regex=True).str.strip()
df_all["description"] = df_all["description"].str.replace(r"\[\+\d+ chars\]", "", regex=True).str.strip()

# -------------------------------------------------------
# SENTIMENT ANALYSIS
# -------------------------------------------------------
def get_sentiment(text: str) -> dict:
    """Returns dict with label (positive/negative/neutral) and score (confidence)"""
    if not text or not AI_AVAILABLE:
        return {"label": "neutral", "score": 0.0}
    try:
        # FinBERT expects max 512 tokens, we truncate the input safely
        result = finbert(text[:1500], truncation=True, max_length=512)[0]
        return {"label": result["label"].lower(), "score": result["score"]}
    except Exception as e:
        log.warning(f"Sentiment error: {e}")
        return {"label": "neutral", "score": 0.0}

log.info("Running advanced AI sentiment analysis (FinBERT)...")

# Use title + description for sentiment
df_all["text_for_sentiment"] = (df_all["title"] + " " + df_all["description"]).str.strip()

# Apply AI model
sentiment_results = df_all["text_for_sentiment"].apply(get_sentiment)
df_all["sentiment_label"] = sentiment_results.apply(lambda x: x["label"])

# Convert confidence score to a polarity-like score (-1 to +1) for the charts
def map_score(res):
    if res["label"] == "positive": return res["score"]
    if res["label"] == "negative": return -res["score"]
    return 0.0

df_all["sentiment_score"]    = sentiment_results.apply(map_score).round(4)
df_all.drop(columns=["text_for_sentiment"], inplace=True)

log.info(f"Sentiment distribution:\n{df_all['sentiment_label'].value_counts().to_string()}")

# -------------------------------------------------------
# FINAL COLUMNS & SAVE
# -------------------------------------------------------
df_all["transformed_at"] = datetime.now().isoformat()

output_path = Path(silver_path) / "news_articles.parquet"
df_all.to_parquet(output_path, index=False)

log.info(f"=== DONE: {len(df_all)} articles saved to {output_path} ===")
log.info(f"Categories: {df_all['category'].nunique()} | Date range: {df_all['published_date'].min()} → {df_all['published_date'].max()}")
