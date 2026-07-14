# StockPulse — Sector-Based Stock Market Dashboard & Data Pipeline

> **Graduation Project** | Data Engineering Track
> A production-grade ETL pipeline and Full-Stack Dashboard that tracks 16 companies across 6 market sectors. It utilizes a **Medallion Architecture** (Bronze → Silver → Gold) to ingest raw financial data, calculate historical impacts of major global crises, and perform NLP sentiment analysis on recent market news.

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    DATA SOURCES                          │
│   Yahoo Finance (yfinance)    NewsAPI.org                │
│   16 stocks across 6 sectors  8 categories, 30+ topics  │
└──────────────┬───────────────────────────┬──────────────┘
               │                           │
               ▼                           ▼
┌─────────────────────────────────────────────────────────┐
│  BRONZE LAYER — Raw Data (Parquet + JSON)               │
│  data/bronze/yahoo_finance/sector=X/symbol=Y/DATE/      │
│  data/bronze/news/category=X/topic=Y/DATE/              │
└───────────────────────────┬─────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────┐
│  SILVER LAYER — Cleaned & Enriched (Parquet)            │
│  data/silver/stock_prices.parquet   (OHLCV + features)  │
│  data/silver/news_articles.parquet  (+ sentiment score) │
│  data/silver/company_info.parquet   (extracts CEO/Info) │
└───────────────────────────┬─────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────┐
│  GOLD LAYER — Star Schema (SQLite)                      │
│  data/gold/warehouse.db                                 │
│  ├── dim_company    ├── dim_date    ├── dim_category     │
│  ├── fact_stock_prices             ├── fact_news         │
│  └── Views: vw_sector_performance, vw_recent_news, ...  │
└───────────────────────────┬─────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────┐
│  DASHBOARDS — Flask API + HTML/CSS/JS (Vanilla)         │
│  ├── index.html   (Macro Sector Overview)               │
│  ├── sector.html  (Sector Specifics & Components)       │
│  └── company.html (Deep Dive & Historical Impact)       │
└─────────────────────────────────────────────────────────┘
```

---

## Key Features

1. **Sector-First Navigation**: Drill down from the macro economy (Sectors) to specific industries, and finally to individual company profiles.
2. **Historical Event Impact Engine**: Advanced backend API logic that dynamically maps 10 major global crises (Dot-com Bubble, 2008 Crash, COVID-19, Ukraine War) to the exact date a stock/sector was impacted, revealing precise price drops and daily return percentages.
3. **Optimized Fast-Load Architecture**: The Historical Event logic is offloaded to the SQLite backend via custom endpoints (`/api/company_events`), minimizing frontend JSON payloads and allowing instant page rendering.
4. **NLP News Sentiment**: Uses `TextBlob` to assign Positive/Neutral/Negative badges to all company/sector news.
5. **Dynamic CEO Tracking**: Automates the extraction of company executive metadata directly from `yfinance` payloads.

---

## Project Structure

```text
stock_pipeline/
├── configs/
│   └── config.yaml              # All settings (tickers, topics, paths)
├── dags/
│   └── daily_pipeline.py        # Daily scheduler
├── dashboards/
│   ├── index.html               # Homepage (Market Sectors)
│   ├── sector.html              # Sector Dashboard
│   └── company.html             # Company Deep-Dive Dashboard
├── data/
│   ├── bronze/                  # Raw extracted data
│   ├── silver/                  # Cleaned parquet files
│   └── gold/                    # SQLite warehouse
├── scripts/
│   ├── extract/
│   │   ├── yahoo_finance.py     # Stock & metadata extractor
│   │   └── news_api.py          # Financial news extractor
│   ├── transform/
│   │   ├── clean_stock.py       # Stock cleaning + tech indicators
│   │   ├── clean_news.py        # News cleaning + sentiment
│   │   └── company_info.py      # Company dimension & CEO extraction
│   ├── load/
│   │   └── load_sqlite.py       # Star Schema loader
│   └── serve_api.py             # Flask REST API
├── sql/
│   ├── create_tables.sql        # SQLite schema (DDL)
│   └── views.sql                # Analytical views
├── .env                         # API keys (not committed)
├── requirements.txt
├── run_pipeline.py              # Main orchestrator
└── README.md
```

---

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
python -m textblob.download_corpora   # Download NLTK corpora for Sentiment Analysis
```

### 2. Run the Full Pipeline
```bash
# From the root directory:
python run_pipeline.py
```
This runs all 3 Medallion phases in order:
- **Extract** → Bronze layer (Yahoo Finance OHLCV + NewsAPI)
- **Transform** → Silver layer (cleaning + moving averages + NLP sentiment)
- **Load** → Gold layer (SQLite warehouse creation & upserts)

### 3. Start the Dashboard API
```bash
python scripts/serve_api.py
```

### 4. Open the Dashboard
Open `dashboards/index.html` in your browser.

---

## Core API Endpoints

| Endpoint | Description |
|---|---|
| `GET /api/sectors` | Sector performance and market overview stats |
| `GET /api/company?symbol=AAPL` | Detailed company metadata (Name, Sector, CEO, Market Cap) |
| `GET /api/history?symbol=AAPL&limit=1200` | Historical OHLCV data for charting |
| `GET /api/company_events?symbol=AAPL` | Calculates impact of 10 historical crises on the specific stock |
| `GET /api/sector_events?sector=Finance` | Calculates impact of historical crises on the sector average |
| `GET /api/news?symbol=AAPL&limit=50` | Recent news articles with NLP sentiment scores |

---

## Database Schema (Star Schema)

```text
dim_company ──┐
              ├──► fact_stock_prices
dim_date ─────┘

dim_category ─────► fact_news
```

### Key Features
- **Incremental loads** with `INSERT OR REPLACE` mapping
- **Pre-computed SQL Views** (`vw_sector_performance`, `vw_recent_news`) for sub-millisecond API response times.
- **Dynamic Event Handling:** Event queries dynamically filter out crises that occurred before a company's IPO date.

---

## Scheduling (Daily Update)

To run the pipeline daily automatically:
```bash
python dags/daily_pipeline.py
```
Or use **Windows Task Scheduler / Cron**:
- Program: `python`
- Arguments: `/path/to/stock_pipeline/dags/daily_pipeline.py`
- Trigger: Daily at 07:00 AM

---

## Tech Stack

| Domain | Technology |
|---|---|
| Language | Python 3.10+ |
| Extraction | `yfinance`, `requests`, `NewsAPI` |
| Processing | `pandas`, `numpy` |
| Storage | `pyarrow` (Parquet), `sqlite3` |
| Machine Learning | `textblob` (NLP Sentiment) |
| Backend API | `flask`, `flask-cors` |
| Frontend | HTML5, CSS3, JavaScript, `Chart.js` |
| Config Management| `PyYAML`, `python-dotenv` |
