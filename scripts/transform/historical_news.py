"""
============================================================
SILVER LAYER — Transform: Historical News
============================================================
Reads abcnews-date-text.csv
Saves to data/silver/historical_news_articles.parquet
"""
import pandas as pd
from pathlib import Path
from datetime import datetime
import yaml
import logging
import sys
from textblob import TextBlob

Path("data/logs").mkdir(parents=True, exist_ok=True)
if hasattr(sys, 'stdout') and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler("data/logs/historical_news.log", encoding="utf-8")])
log = logging.getLogger(__name__)

with open("configs/config.yaml", "r") as f:
    config = yaml.safe_load(f)

silver_path = config["paths"]["silver"]
Path(silver_path).mkdir(parents=True, exist_ok=True)

log.info("=== STARTING Historical News Silver Transform ===")
file_path = "uncleaned historical data/abcnews-date-text.csv"
if not Path(file_path).exists():
    log.error(f"File not found: {file_path}")
    sys.exit(1)

df = pd.read_csv(file_path)
log.info(f"Loaded {len(df)} rows from historical news dataset.")

# Filter for the last year of data (2021) to make processing reasonable
df = df[df["publish_date"] >= 20210101].copy()
log.info(f"Filtered down to {len(df)} rows (Year 2021).")

# Parse date
df["published_date"] = pd.to_datetime(df["publish_date"], format="%Y%m%d").dt.date

# Mapping to Silver Schema
df["title"] = df["headline_text"]
df["description"] = df["headline_text"]
df["category"] = "Historical"
df["keyword"] = ""
df["source"] = "ABC News"
df["author"] = ""
df["url"] = "historical://abcnews/" + df.index.astype(str)

log.info("Running fast Sentiment Analysis via TextBlob...")
def get_textblob_sentiment(text):
    try:
        score = TextBlob(text).sentiment.polarity
        if score > 0.05: return "positive", score
        elif score < -0.05: return "negative", score
        else: return "neutral", score
    except:
        return "neutral", 0.0

sentiments = df["title"].apply(get_textblob_sentiment)
df["sentiment_label"] = [x[0] for x in sentiments]
df["sentiment_score"] = [round(x[1], 4) for x in sentiments]

df["transformed_at"] = datetime.now().isoformat()

keep_cols = ["published_date", "category", "keyword", "source", "author", "title", "description", "url", "sentiment_score", "sentiment_label", "transformed_at"]
df = df[keep_cols].copy()

output_path = Path(silver_path) / "historical_news_articles.parquet"
df.to_parquet(output_path, index=False)
log.info(f"=== DONE: {len(df)} articles saved to {output_path} ===")
