"""
============================================================
FLASK API — Serve Stock & News Data to Dashboard
============================================================
Endpoints:
  GET /api/stocks          - All stock prices (optional ?symbol=AAPL)
  GET /api/news            - All news articles (optional ?category=X)
  GET /api/summary         - Market overview (latest price per stock)
  GET /api/movers          - Top movers (biggest daily % change)
  GET /api/sectors         - Sector performance
  GET /api/sentiment       - News sentiment by category
  GET /api/price_history   - Price history for a specific symbol (?symbol=AAPL)
  GET /api/companies       - Company info / dimension table
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
import sqlite3
import yaml
import logging

# -------------------------------------------------------
# SETUP
# -------------------------------------------------------
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger(__name__)

with open("configs/config.yaml", "r") as f:
    config = yaml.safe_load(f)

DB_PATH  = config["database"]["path"]
API_HOST = config["api"]["host"]
API_PORT = config["api"]["port"]

app = Flask(__name__)
CORS(app)  # Allow frontend to call the API

# -------------------------------------------------------
# HELPER: DB QUERY
# -------------------------------------------------------
def query_db(sql: str, params: tuple = ()) -> list[dict]:
    """Run a query and return results as list of dicts."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        rows = [dict(row) for row in cursor.fetchall()]
        return rows
    finally:
        conn.close()

def api_response(data, message="OK"):
    return jsonify({"status": "success", "count": len(data), "data": data})

# -------------------------------------------------------
# ENDPOINTS
# -------------------------------------------------------

@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "database": DB_PATH})


@app.route("/api/stocks")
def get_stocks():
    symbol = request.args.get("symbol")
    limit  = int(request.args.get("limit", 500))
    if symbol:
        rows = query_db(
            "SELECT * FROM vw_daily_stock_summary WHERE symbol=? ORDER BY trade_date DESC LIMIT ?",
            (symbol.upper(), limit)
        )
    else:
        rows = query_db(
            "SELECT * FROM vw_daily_stock_summary ORDER BY trade_date DESC LIMIT ?",
            (limit,)
        )
    return api_response(rows)


@app.route("/api/summary")
def get_summary():
    rows = query_db("SELECT * FROM vw_market_overview ORDER BY sector, symbol")
    return api_response(rows)


@app.route("/api/movers")
def get_movers():
    limit = int(request.args.get("limit", 10))
    rows  = query_db(
        "SELECT * FROM vw_top_movers LIMIT ?", (limit,)
    )
    return api_response(rows)


@app.route("/api/sectors")
def get_sectors():
    sector = request.args.get("sector")
    limit = int(request.args.get("limit", 200))
    if sector:
        rows = query_db(
            "SELECT * FROM vw_sector_performance WHERE sector=? ORDER BY trade_date DESC LIMIT ?",
            (sector, limit)
        )
    else:
        rows = query_db(
            "SELECT * FROM vw_sector_performance ORDER BY trade_date DESC LIMIT ?",
            (limit,)
        )
    return api_response(rows)


@app.route("/api/news")
def get_news():
    category = request.args.get("category")
    sector   = request.args.get("sector")
    symbol   = request.args.get("symbol")
    limit    = int(request.args.get("limit", 100))
    
    if symbol:
        rows = query_db("SELECT * FROM vw_recent_news WHERE symbol=? LIMIT ?", (symbol.upper(), limit))
    elif sector:
        rows = query_db("SELECT * FROM vw_recent_news WHERE sector=? LIMIT ?", (sector, limit))
    elif category:
        rows = query_db("SELECT * FROM vw_recent_news WHERE category=? LIMIT ?", (category, limit))
    else:
        rows = query_db("SELECT * FROM vw_recent_news LIMIT ?", (limit,))
    return api_response(rows)


@app.route("/api/sentiment")
def get_sentiment():
    rows = query_db(
        "SELECT * FROM vw_news_by_category ORDER BY published_date DESC, category LIMIT 200"
    )
    return api_response(rows)


@app.route("/api/price_history")
@app.route("/api/history")
def get_price_history():
    symbol = request.args.get("symbol", "AAPL").upper()
    limit = int(request.args.get("limit", 1200)) # Default to ~5 years of trading days
    rows   = query_db(
        """
        SELECT trade_date, close_price, open_price, high_price, low_price,
               volume, daily_return_pct, volume_ma_7, price_change, price_range
        FROM fact_stock_prices
        WHERE symbol = ?
        ORDER BY trade_date DESC
        LIMIT ?
        """,
        (symbol, limit)
    )
    # The chart expects ascending order, so reverse the result
    rows.reverse()
    return api_response(rows)


@app.route("/api/companies")
def get_companies():
    rows = query_db("SELECT * FROM dim_company ORDER BY sector, symbol")
    return api_response(rows)


@app.route("/api/sector")
def get_sector_companies():
    sector = request.args.get("name")
    if sector:
        rows = query_db("SELECT * FROM vw_market_overview WHERE sector = ? ORDER BY symbol", (sector,))
    else:
        rows = query_db("SELECT * FROM vw_market_overview ORDER BY sector, symbol")
    return api_response(rows)


@app.route("/api/company")
def get_company():
    symbol = request.args.get("symbol")
    if symbol:
        rows = query_db("SELECT * FROM vw_market_overview WHERE symbol = ?", (symbol.upper(),))
    else:
        rows = []
    return api_response(rows)


@app.route("/api/stats")
def get_stats():
    """Quick stats for the dashboard header."""
    stocks_count   = query_db("SELECT COUNT(DISTINCT symbol) AS c FROM fact_stock_prices")[0]["c"]
    articles_count = query_db("SELECT COUNT(*) AS c FROM fact_news")[0]["c"]
    latest_date    = query_db("SELECT MAX(trade_date) AS d FROM fact_stock_prices")[0]["d"]
    avg_sentiment  = query_db("SELECT ROUND(AVG(sentiment_score),4) AS s FROM fact_news")[0]["s"]
    return jsonify({
        "status": "success",
        "data": {
            "stocks_tracked":   stocks_count,
            "news_articles":    articles_count,
            "latest_trade_date": latest_date,
            "avg_news_sentiment": avg_sentiment
        }
    })


# -------------------------------------------------------
# MAIN
# -------------------------------------------------------
MAJOR_EVENTS = [
    {"date": "2000-03-10", "title": "Dot-com Bubble Burst"},
    {"date": "2001-09-17", "title": "September 11 Markets Reopen"},
    {"date": "2008-09-15", "title": "Lehman Brothers Collapse (2008 Crisis)"},
    {"date": "2010-05-06", "title": "The Flash Crash"},
    {"date": "2011-08-08", "title": "US Credit Rating Downgrade"},
    {"date": "2016-06-24", "title": "Brexit Referendum"},
    {"date": "2020-03-16", "title": "COVID-19 Market Crash"},
    {"date": "2021-01-27", "title": "Meme Stock Squeeze"},
    {"date": "2022-02-24", "title": "Russia-Ukraine War Starts"},
    {"date": "2023-03-10", "title": "Silicon Valley Bank Collapse"}
]

@app.route("/api/company_events")
def get_company_events():
    symbol = request.args.get("symbol", "").upper()
    if not symbol: return api_response([])
    
    # Get the earliest trade date for this company
    earliest_row = query_db("SELECT MIN(trade_date) as earliest_date FROM fact_stock_prices WHERE symbol=?", (symbol,))
    if not earliest_row or not earliest_row[0]["earliest_date"]: return api_response([])
    earliest_date = earliest_row[0]["earliest_date"]
    
    results = []
    for evt in MAJOR_EVENTS:
        if evt["date"] < earliest_date:
            continue # Event happened before company started trading
            
        # Find the exact date or the next available trade date
        row = query_db("""
            SELECT trade_date, close_price, daily_return_pct 
            FROM fact_stock_prices 
            WHERE symbol=? AND trade_date >= ? 
            ORDER BY trade_date ASC LIMIT 1
        """, (symbol, evt["date"]))
        
        if row:
            results.append({
                "event_date": evt["date"],
                "title": evt["title"],
                "impact_date": row[0]["trade_date"],
                "close_price": row[0]["close_price"],
                "daily_return_pct": row[0]["daily_return_pct"]
            })
            
    return api_response(results)

@app.route("/api/sector_events")
def get_sector_events():
    sector = request.args.get("sector", "")
    if not sector: return api_response([])
    
    earliest_row = query_db("SELECT MIN(trade_date) as earliest_date FROM vw_sector_performance WHERE sector=?", (sector,))
    if not earliest_row or not earliest_row[0]["earliest_date"]: return api_response([])
    earliest_date = earliest_row[0]["earliest_date"]
    
    results = []
    for evt in MAJOR_EVENTS:
        if evt["date"] < earliest_date:
            continue
            
        row = query_db("""
            SELECT trade_date, avg_close_price, avg_daily_return 
            FROM vw_sector_performance 
            WHERE sector=? AND trade_date >= ? 
            ORDER BY trade_date ASC LIMIT 1
        """, (sector, evt["date"]))
        
        if row:
            results.append({
                "event_date": evt["date"],
                "title": evt["title"],
                "impact_date": row[0]["trade_date"],
                "avg_close_price": row[0]["avg_close_price"],
                "avg_daily_return": row[0]["avg_daily_return"]
            })
            
    return api_response(results)

if __name__ == "__main__":
    log.info(f"Starting API server on http://{API_HOST}:{API_PORT}")
    app.run(host=API_HOST, port=API_PORT, debug=config["api"]["debug"])
