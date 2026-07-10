-- =====================================================================
-- schema.sql — Nifty 100 Financial Intelligence Platform, Sprint 1
-- SQLite DDL for the 11-table data foundation.
-- company_id (ticker) is the platform-wide natural primary key; all
-- child tables reference companies.id. Composite (company_id, year)
-- uniqueness is enforced on every annual time-series table.
-- =====================================================================
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS peer_groups;
DROP TABLE IF EXISTS financial_ratios;
DROP TABLE IF EXISTS market_cap;
DROP TABLE IF EXISTS stock_prices;
DROP TABLE IF EXISTS prosandcons;
DROP TABLE IF EXISTS documents;
DROP TABLE IF EXISTS analysis;
DROP TABLE IF EXISTS cashflow;
DROP TABLE IF EXISTS balancesheet;
DROP TABLE IF EXISTS profitandloss;
DROP TABLE IF EXISTS companies;
DROP TABLE IF EXISTS sectors;

-- ---------------------------------------------------------------------
-- sectors — root lookup table (loaded first, no FK dependency)
-- ---------------------------------------------------------------------
CREATE TABLE sectors (
    company_id          TEXT PRIMARY KEY,
    broad_sector         TEXT NOT NULL,
    sub_sector            TEXT,
    index_weight_pct     REAL,
    market_cap_category  TEXT
);

-- ---------------------------------------------------------------------
-- companies — master entity table (92 rows)
-- ---------------------------------------------------------------------
CREATE TABLE companies (
    id                TEXT PRIMARY KEY,      -- NSE ticker
    company_logo      TEXT,
    company_name      TEXT NOT NULL,
    chart_link        TEXT,
    about_company     TEXT,
    website           TEXT,
    nse_profile       TEXT,
    bse_profile       TEXT,
    face_value        REAL,
    book_value        REAL,
    roce_percentage   REAL,
    roe_percentage    REAL
);

-- ---------------------------------------------------------------------
-- profitandloss — annual P&L statements
-- ---------------------------------------------------------------------
CREATE TABLE profitandloss (
    row_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id         TEXT NOT NULL REFERENCES companies(id),
    year               TEXT NOT NULL,        -- 'YYYY-MM'
    sales              REAL,
    expenses           REAL,
    operating_profit   REAL,
    opm_percentage     REAL,
    other_income       REAL,
    interest           REAL,
    depreciation       REAL,
    profit_before_tax  REAL,
    tax_percentage     REAL,
    net_profit         REAL,
    eps                REAL,
    dividend_payout    REAL,
    UNIQUE(company_id, year)
);

-- ---------------------------------------------------------------------
-- balancesheet — annual balance sheet
-- ---------------------------------------------------------------------
CREATE TABLE balancesheet (
    row_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id         TEXT NOT NULL REFERENCES companies(id),
    year               TEXT NOT NULL,
    equity_capital     REAL,
    reserves           REAL,
    borrowings         REAL,
    other_liabilities  REAL,
    total_liabilities  REAL,
    fixed_assets       REAL,
    cwip               REAL,
    investments        REAL,
    other_asset        REAL,
    total_assets       REAL,
    UNIQUE(company_id, year)
);

-- ---------------------------------------------------------------------
-- cashflow — annual cash flow statement
-- ---------------------------------------------------------------------
CREATE TABLE cashflow (
    row_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id          TEXT NOT NULL REFERENCES companies(id),
    year                TEXT NOT NULL,
    operating_activity  REAL,
    investing_activity  REAL,
    financing_activity  REAL,
    net_cash_flow       REAL,
    UNIQUE(company_id, year)
);

-- ---------------------------------------------------------------------
-- analysis — pre-computed growth metrics (partial coverage, text parsed)
-- ---------------------------------------------------------------------
CREATE TABLE analysis (
    row_id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id                 TEXT NOT NULL REFERENCES companies(id),
    compounded_sales_growth    TEXT,
    compounded_profit_growth   TEXT,
    stock_price_cagr           TEXT,
    roe                        TEXT
);

-- ---------------------------------------------------------------------
-- documents — annual report link repository
-- ---------------------------------------------------------------------
CREATE TABLE documents (
    row_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id      TEXT NOT NULL REFERENCES companies(id),
    report_year     INTEGER NOT NULL,
    annual_report   TEXT
);

-- ---------------------------------------------------------------------
-- prosandcons — qualitative investment insights (partial coverage)
-- ---------------------------------------------------------------------
CREATE TABLE prosandcons (
    row_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id      TEXT NOT NULL REFERENCES companies(id),
    pros            TEXT,
    cons            TEXT
);

-- ---------------------------------------------------------------------
-- stock_prices — monthly OHLCV (simulated)
-- ---------------------------------------------------------------------
CREATE TABLE stock_prices (
    row_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id       TEXT NOT NULL REFERENCES companies(id),
    date             TEXT NOT NULL,
    open_price       REAL,
    high_price       REAL,
    low_price        REAL,
    close_price      REAL,
    volume           INTEGER,
    adjusted_close   REAL,
    UNIQUE(company_id, date)
);

-- ---------------------------------------------------------------------
-- market_cap — annual valuation multiples (simulated)
-- ---------------------------------------------------------------------
CREATE TABLE market_cap (
    row_id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id               TEXT NOT NULL REFERENCES companies(id),
    year                     INTEGER NOT NULL,
    market_cap_crore         REAL,
    enterprise_value_crore   REAL,
    pe_ratio                 REAL,
    pb_ratio                 REAL,
    ev_ebitda                REAL,
    dividend_yield_pct       REAL,
    UNIQUE(company_id, year)
);

-- ---------------------------------------------------------------------
-- financial_ratios — pre-computed KPI table
-- ---------------------------------------------------------------------
CREATE TABLE financial_ratios (
    row_id                          INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id                      TEXT NOT NULL REFERENCES companies(id),
    year                            TEXT NOT NULL,
    net_profit_margin_pct           REAL,
    operating_profit_margin_pct     REAL,
    return_on_equity_pct            REAL,
    debt_to_equity                  REAL,
    interest_coverage               REAL,
    asset_turnover                  REAL,
    free_cash_flow_cr               REAL,
    capex_cr                        REAL,
    earnings_per_share              REAL,
    book_value_per_share            REAL,
    dividend_payout_ratio_pct       REAL,
    total_debt_cr                   REAL,
    cash_from_operations_cr         REAL,
    UNIQUE(company_id, year)
);

-- ---------------------------------------------------------------------
-- peer_groups — manually-defined peer comparison groups (partial: 46/92)
-- ---------------------------------------------------------------------
CREATE TABLE peer_groups (
    row_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    peer_group_name   TEXT NOT NULL,
    company_id        TEXT NOT NULL REFERENCES companies(id),
    is_benchmark      INTEGER NOT NULL DEFAULT 0,
    UNIQUE(peer_group_name, company_id)
);

-- ---------------------------------------------------------------------
-- Indexes — support the standard join / lookup patterns
-- ---------------------------------------------------------------------
CREATE INDEX idx_pl_company        ON profitandloss(company_id);
CREATE INDEX idx_pl_year           ON profitandloss(year);
CREATE INDEX idx_bs_company        ON balancesheet(company_id);
CREATE INDEX idx_bs_year           ON balancesheet(year);
CREATE INDEX idx_cf_company        ON cashflow(company_id);
CREATE INDEX idx_cf_year           ON cashflow(year);
CREATE INDEX idx_sp_company        ON stock_prices(company_id);
CREATE INDEX idx_sp_date           ON stock_prices(date);
CREATE INDEX idx_fr_company        ON financial_ratios(company_id);
CREATE INDEX idx_fr_year           ON financial_ratios(year);
CREATE INDEX idx_mc_company        ON market_cap(company_id);
CREATE INDEX idx_doc_company       ON documents(company_id);
CREATE INDEX idx_pc_company        ON prosandcons(company_id);
CREATE INDEX idx_pg_group          ON peer_groups(peer_group_name);
CREATE INDEX idx_sectors_broad     ON sectors(broad_sector);
