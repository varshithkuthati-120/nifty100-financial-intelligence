-- ======================================================================
-- exploratory_queries.sql — Sprint 1, Nifty 100 Financial Intelligence
-- 10 queries covering row counts, null checks, year coverage, and basic
-- analytical patterns. Run with: sqlite3 db/nifty100.db < notebooks/exploratory_queries.sql
-- ======================================================================

-- Q1: Row count per table (data completeness snapshot)
SELECT 'companies' AS tbl, COUNT(*) AS rows FROM companies
UNION ALL SELECT 'sectors', COUNT(*) FROM sectors
UNION ALL SELECT 'profitandloss', COUNT(*) FROM profitandloss
UNION ALL SELECT 'balancesheet', COUNT(*) FROM balancesheet
UNION ALL SELECT 'cashflow', COUNT(*) FROM cashflow
UNION ALL SELECT 'analysis', COUNT(*) FROM analysis
UNION ALL SELECT 'documents', COUNT(*) FROM documents
UNION ALL SELECT 'prosandcons', COUNT(*) FROM prosandcons
UNION ALL SELECT 'stock_prices', COUNT(*) FROM stock_prices
UNION ALL SELECT 'market_cap', COUNT(*) FROM market_cap
UNION ALL SELECT 'financial_ratios', COUNT(*) FROM financial_ratios
UNION ALL SELECT 'peer_groups', COUNT(*) FROM peer_groups;

-- Q2: Companies with fewer than 5 years of P&L history (coverage gap, DQ-16)
SELECT company_id, COUNT(DISTINCT year) AS year_count
FROM profitandloss
GROUP BY company_id
HAVING year_count < 5
ORDER BY year_count;

-- Q3: Null / missing-value audit for key P&L columns
SELECT
    SUM(CASE WHEN sales IS NULL THEN 1 ELSE 0 END)            AS null_sales,
    SUM(CASE WHEN net_profit IS NULL THEN 1 ELSE 0 END)       AS null_net_profit,
    SUM(CASE WHEN eps IS NULL THEN 1 ELSE 0 END)              AS null_eps,
    SUM(CASE WHEN opm_percentage IS NULL THEN 1 ELSE 0 END)   AS null_opm
FROM profitandloss;

-- Q4: Year-over-year revenue growth per company (window function)
SELECT
    company_id,
    year,
    sales,
    LAG(sales) OVER (PARTITION BY company_id ORDER BY year) AS prior_year_sales,
    ROUND(
        (sales - LAG(sales) OVER (PARTITION BY company_id ORDER BY year))
        / NULLIF(LAG(sales) OVER (PARTITION BY company_id ORDER BY year), 0) * 100, 2
    ) AS yoy_growth_pct
FROM profitandloss
ORDER BY company_id, year;

-- Q5: Top 10 companies by latest-year (per company) operating profit margin
SELECT company_id, year, opm_percentage
FROM profitandloss p1
WHERE year = (SELECT MAX(year) FROM profitandloss p2 WHERE p2.company_id = p1.company_id)
ORDER BY opm_percentage DESC
LIMIT 10;

-- Q6: High-leverage companies (debt_to_equity > 2.0), latest year per company
SELECT company_id, year, debt_to_equity
FROM financial_ratios f1
WHERE debt_to_equity > 2.0
  AND year = (SELECT MAX(year) FROM financial_ratios f2 WHERE f2.company_id = f1.company_id)
ORDER BY debt_to_equity DESC;

-- Q7: Average P/E ratio by broad sector (most recent common reporting year)
SELECT s.broad_sector, ROUND(AVG(m.pe_ratio), 2) AS avg_pe
FROM market_cap m
JOIN sectors s ON m.company_id = s.company_id
WHERE m.year = (SELECT year FROM market_cap GROUP BY year ORDER BY COUNT(*) DESC, year DESC LIMIT 1)
GROUP BY s.broad_sector
ORDER BY avg_pe DESC;

-- Q8: Most-traded stocks by total volume (stock_prices)
SELECT company_id, SUM(volume) AS total_volume
FROM stock_prices
GROUP BY company_id
ORDER BY total_volume DESC
LIMIT 10;

-- Q9: Companies with negative cash from operations in the latest cash flow year
SELECT company_id, year, operating_activity
FROM cashflow
WHERE operating_activity < 0
  AND year = (SELECT MAX(year) FROM cashflow c2 WHERE c2.company_id = cashflow.company_id)
ORDER BY operating_activity;

-- Q10: Sector-level average ROE (proxy for median; SQLite lacks native MEDIAN), most recent common year
SELECT s.broad_sector, ROUND(AVG(f.return_on_equity_pct), 2) AS avg_roe, COUNT(*) AS n_companies
FROM financial_ratios f
JOIN sectors s ON f.company_id = s.company_id
WHERE f.year = (SELECT year FROM financial_ratios GROUP BY year ORDER BY COUNT(*) DESC, year DESC LIMIT 1)
GROUP BY s.broad_sector
ORDER BY avg_roe DESC;
