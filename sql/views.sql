-- ============================================================
-- GOLD LAYER — SQLite Analytical Views
-- ============================================================

-- -------------------------------------------------------
-- VIEW 1: Daily Stock Summary
-- -------------------------------------------------------
CREATE VIEW IF NOT EXISTS vw_daily_stock_summary AS
SELECT
    f.trade_date,
    f.symbol,
    f.sector,
    c.company_name,
    f.open_price,
    f.close_price,
    f.high_price,
    f.low_price,
    f.volume,
    f.daily_return_pct,
    f.price_change,
    f.price_range,
    f.volume_ma_7
FROM fact_stock_prices f
LEFT JOIN dim_company c ON f.symbol = c.symbol
ORDER BY f.trade_date DESC, f.symbol;

-- -------------------------------------------------------
-- VIEW 2: Top Movers (biggest daily % change)
-- -------------------------------------------------------
CREATE VIEW IF NOT EXISTS vw_top_movers AS
SELECT
    trade_date,
    symbol,
    sector,
    close_price,
    daily_return_pct,
    price_change,
    volume,
    CASE
        WHEN daily_return_pct > 0 THEN 'gainer'
        WHEN daily_return_pct < 0 THEN 'loser'
        ELSE 'flat'
    END AS direction
FROM fact_stock_prices
WHERE trade_date = (SELECT MAX(trade_date) FROM fact_stock_prices)
ORDER BY ABS(daily_return_pct) DESC;

-- -------------------------------------------------------
-- VIEW 3: Sector Performance
-- -------------------------------------------------------
CREATE VIEW IF NOT EXISTS vw_sector_performance AS
SELECT
    sector,
    trade_date,
    COUNT(DISTINCT symbol)      AS num_stocks,
    ROUND(AVG(daily_return_pct), 4) AS avg_daily_return,
    ROUND(AVG(close_price), 2)  AS avg_close_price,
    SUM(volume)                 AS total_volume
FROM fact_stock_prices
GROUP BY sector, trade_date
ORDER BY trade_date DESC, avg_daily_return DESC;

-- -------------------------------------------------------
-- VIEW 4: News Sentiment by Category
-- -------------------------------------------------------
CREATE VIEW IF NOT EXISTS vw_news_by_category AS
SELECT
    category,
    published_date,
    COUNT(*)                              AS total_articles,
    ROUND(AVG(sentiment_score), 4)        AS avg_sentiment,
    SUM(CASE WHEN sentiment_label='positive' THEN 1 ELSE 0 END) AS positive_count,
    SUM(CASE WHEN sentiment_label='neutral'  THEN 1 ELSE 0 END) AS neutral_count,
    SUM(CASE WHEN sentiment_label='negative' THEN 1 ELSE 0 END) AS negative_count
FROM fact_news
GROUP BY category, published_date
ORDER BY published_date DESC, category;

-- -------------------------------------------------------
-- VIEW 5: Market Overview (latest close per symbol)
-- -------------------------------------------------------
CREATE VIEW IF NOT EXISTS vw_market_overview AS
SELECT
    f.symbol,
    f.sector,
    c.company_name,
    c.ceo,
    f.close_price                    AS latest_price,
    f.daily_return_pct               AS latest_return_pct,
    f.volume                         AS latest_volume,
    f.trade_date                     AS latest_date,
    c.market_cap,
    c.pe_ratio,
    c.week_52_high,
    c.week_52_low
FROM fact_stock_prices f
LEFT JOIN dim_company c ON f.symbol = c.symbol
WHERE f.trade_date = (
    SELECT MAX(trade_date)
    FROM fact_stock_prices f2
    WHERE f2.symbol = f.symbol
)
ORDER BY f.sector, f.symbol;

-- -------------------------------------------------------
-- VIEW 6: Recent News Feed
-- -------------------------------------------------------
CREATE VIEW IF NOT EXISTS vw_recent_news AS
SELECT
    n.published_date,
    n.category,
    c.symbol,
    c.sector,
    n.source,
    n.title,
    n.description,
    n.url,
    n.sentiment_score,
    n.sentiment_label
FROM fact_news n
LEFT JOIN dim_company c ON 
    n.title LIKE '%' || c.symbol || '%' OR 
    n.title LIKE '%' || SUBSTR(c.company_name, 1, INSTR(c.company_name || ' ', ' ') - 1) || '%' OR
    n.description LIKE '%' || SUBSTR(c.company_name, 1, INSTR(c.company_name || ' ', ' ') - 1) || '%'
ORDER BY n.published_date DESC
LIMIT 500;
