"""
loader.py — Sprint 1, Nifty 100 Financial Intelligence Platform
Reads all 12 source Excel files, normalises company_id / year fields,
and loads the cleaned data into nifty100.db (SQLite) in FK-safe order.

Produces output/load_audit.csv with per-table load statistics.
"""
from __future__ import annotations

import csv
import os
import sqlite3
import time
from pathlib import Path

import pandas as pd

from src.etl.normaliser import normalize_ticker, normalize_year

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("DATA_DIR", PROJECT_ROOT / "data" / "raw"))
DB_PATH = Path(os.environ.get("DB_PATH", PROJECT_ROOT / "db" / "nifty100.db"))
SCHEMA_PATH = PROJECT_ROOT / "db" / "schema.sql"
OUTPUT_DIR = Path(os.environ.get("OUTPUT_DIR", PROJECT_ROOT / "output"))

_audit_rows: list[dict] = []


def _record_audit(file, table, source_rows, rows_inserted, rows_rejected, status, runtime_s):
    _audit_rows.append(
        {
            "file": file,
            "table": table,
            "source_rows": source_rows,
            "rows_inserted": rows_inserted,
            "rows_rejected": rows_rejected,
            "status": status,
            "runtime_s": round(runtime_s, 4),
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
    )


def _write_audit():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / "load_audit.csv"
    fieldnames = ["file", "table", "source_rows", "rows_inserted", "rows_rejected", "status", "runtime_s", "timestamp"]
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(_audit_rows)
    return path


def build_schema(conn: sqlite3.Connection):
    sql = SCHEMA_PATH.read_text()
    conn.executescript(sql)
    conn.commit()


def _safe_ticker(raw):
    try:
        return normalize_ticker(raw)
    except Exception:
        return None


def _safe_year(raw):
    try:
        return normalize_year(raw)
    except Exception:
        return None


# --------------------------------------------------------------------
# Individual table loaders
# --------------------------------------------------------------------

def load_sectors(conn):
    t0 = time.time()
    df = pd.read_excel(DATA_DIR / "sectors.xlsx", header=0)
    src = len(df)
    df["company_id"] = df["company_id"].apply(_safe_ticker)
    df = df.dropna(subset=["company_id"])
    rows = list(df[["company_id", "broad_sector", "sub_sector", "index_weight_pct", "market_cap_category"]].itertuples(index=False, name=None))
    cur = conn.cursor()
    cur.executemany(
        "INSERT OR IGNORE INTO sectors (company_id, broad_sector, sub_sector, index_weight_pct, market_cap_category) VALUES (?,?,?,?,?)",
        rows,
    )
    conn.commit()
    inserted = cur.rowcount if cur.rowcount != -1 else len(rows)
    rejected = src - len(rows)
    _record_audit("sectors.xlsx", "sectors", src, len(rows), rejected, "OK", time.time() - t0)


def load_companies(conn):
    t0 = time.time()
    df = pd.read_excel(DATA_DIR / "companies.xlsx", header=1)
    src = len(df)
    df["id"] = df["id"].apply(_safe_ticker)
    before = len(df)
    df = df.dropna(subset=["id"])
    df = df.drop_duplicates(subset=["id"], keep="last")
    rejected = src - len(df)
    cols = ["id", "company_logo", "company_name", "chart_link", "about_company",
            "website", "nse_profile", "bse_profile", "face_value", "book_value",
            "roce_percentage", "roe_percentage"]
    rows = list(df[cols].itertuples(index=False, name=None))
    cur = conn.cursor()
    cur.executemany(
        f"INSERT OR IGNORE INTO companies ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})",
        rows,
    )
    conn.commit()
    _record_audit("companies.xlsx", "companies", src, len(rows), rejected, "OK", time.time() - t0)


def _load_annual_table(conn, filename, table, sheet_cols, header=1):
    """Generic loader for annual time-series tables keyed on (company_id, year)."""
    t0 = time.time()
    df = pd.read_excel(DATA_DIR / filename, header=header)
    src = len(df)
    df["company_id"] = df["company_id"].apply(_safe_ticker)
    df["year"] = df["year"].apply(_safe_year)
    df = df.dropna(subset=["company_id", "year"])
    df = df.drop_duplicates(subset=["company_id", "year"], keep="last")
    rejected = src - len(df)

    # reject orphan FKs against companies already loaded
    valid_ids = {r[0] for r in conn.execute("SELECT id FROM companies").fetchall()}
    before_fk = len(df)
    df = df[df["company_id"].isin(valid_ids)]
    rejected += before_fk - len(df)

    cols = ["company_id", "year"] + sheet_cols
    rows = list(df[cols].itertuples(index=False, name=None))
    cur = conn.cursor()
    cur.executemany(
        f"INSERT OR IGNORE INTO {table} ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})",
        rows,
    )
    conn.commit()
    status = "OK" if rejected == 0 else "WARNING"
    _record_audit(filename, table, src, len(rows), rejected, status, time.time() - t0)


def load_profitandloss(conn):
    cols = ["sales", "expenses", "operating_profit", "opm_percentage", "other_income",
            "interest", "depreciation", "profit_before_tax", "tax_percentage",
            "net_profit", "eps", "dividend_payout"]
    _load_annual_table(conn, "profitandloss.xlsx", "profitandloss", cols, header=1)


def load_balancesheet(conn):
    cols = ["equity_capital", "reserves", "borrowings", "other_liabilities",
            "total_liabilities", "fixed_assets", "cwip", "investments",
            "other_asset", "total_assets"]
    _load_annual_table(conn, "balancesheet.xlsx", "balancesheet", cols, header=1)


def load_cashflow(conn):
    cols = ["operating_activity", "investing_activity", "financing_activity", "net_cash_flow"]
    _load_annual_table(conn, "cashflow.xlsx", "cashflow", cols, header=1)


def load_analysis(conn):
    t0 = time.time()
    df = pd.read_excel(DATA_DIR / "analysis.xlsx", header=1)
    src = len(df)
    df["company_id"] = df["company_id"].apply(_safe_ticker)
    df = df.dropna(subset=["company_id"])
    valid_ids = {r[0] for r in conn.execute("SELECT id FROM companies").fetchall()}
    df = df[df["company_id"].isin(valid_ids)]
    rejected = src - len(df)
    cols = ["company_id", "compounded_sales_growth", "compounded_profit_growth", "stock_price_cagr", "roe"]
    rows = list(df[cols].itertuples(index=False, name=None))
    cur = conn.cursor()
    cur.executemany(
        f"INSERT INTO analysis ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})",
        rows,
    )
    conn.commit()
    _record_audit("analysis.xlsx", "analysis", src, len(rows), rejected, "OK", time.time() - t0)


def load_documents(conn):
    t0 = time.time()
    df = pd.read_excel(DATA_DIR / "documents.xlsx", header=1)
    src = len(df)
    df["company_id"] = df["company_id"].apply(_safe_ticker)
    df = df.dropna(subset=["company_id", "Year"])
    valid_ids = {r[0] for r in conn.execute("SELECT id FROM companies").fetchall()}
    df = df[df["company_id"].isin(valid_ids)]
    rejected = src - len(df)
    cols_src = ["company_id", "Year", "Annual_Report"]
    rows = list(df[cols_src].itertuples(index=False, name=None))
    cur = conn.cursor()
    cur.executemany(
        "INSERT INTO documents (company_id, report_year, annual_report) VALUES (?,?,?)",
        rows,
    )
    conn.commit()
    _record_audit("documents.xlsx", "documents", src, len(rows), rejected, "OK", time.time() - t0)


def load_prosandcons(conn):
    t0 = time.time()
    df = pd.read_excel(DATA_DIR / "prosandcons.xlsx", header=1)
    src = len(df)
    df["company_id"] = df["company_id"].apply(_safe_ticker)
    df = df.dropna(subset=["company_id"])
    valid_ids = {r[0] for r in conn.execute("SELECT id FROM companies").fetchall()}
    df = df[df["company_id"].isin(valid_ids)]
    rejected = src - len(df)
    cols = ["company_id", "pros", "cons"]
    rows = list(df[cols].itertuples(index=False, name=None))
    cur = conn.cursor()
    cur.executemany(
        "INSERT INTO prosandcons (company_id, pros, cons) VALUES (?,?,?)",
        rows,
    )
    conn.commit()
    _record_audit("prosandcons.xlsx", "prosandcons", src, len(rows), rejected, "OK", time.time() - t0)


def load_stock_prices(conn):
    t0 = time.time()
    df = pd.read_excel(DATA_DIR / "stock_prices.xlsx", header=0)
    src = len(df)
    df["company_id"] = df["company_id"].apply(_safe_ticker)
    df = df.dropna(subset=["company_id", "date"])
    df = df.drop_duplicates(subset=["company_id", "date"], keep="last")
    valid_ids = {r[0] for r in conn.execute("SELECT id FROM companies").fetchall()}
    before_fk = len(df)
    df = df[df["company_id"].isin(valid_ids)]
    rejected = src - len(df)
    cols = ["company_id", "date", "open_price", "high_price", "low_price", "close_price", "volume", "adjusted_close"]
    rows = list(df[cols].itertuples(index=False, name=None))
    cur = conn.cursor()
    cur.executemany(
        f"INSERT OR IGNORE INTO stock_prices ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})",
        rows,
    )
    conn.commit()
    status = "OK" if rejected == 0 else "WARNING"
    _record_audit("stock_prices.xlsx", "stock_prices", src, len(rows), rejected, status, time.time() - t0)


def load_market_cap(conn):
    t0 = time.time()
    df = pd.read_excel(DATA_DIR / "market_cap.xlsx", header=0)
    src = len(df)
    df["company_id"] = df["company_id"].apply(_safe_ticker)
    df = df.dropna(subset=["company_id", "year"])
    df = df.drop_duplicates(subset=["company_id", "year"], keep="last")
    valid_ids = {r[0] for r in conn.execute("SELECT id FROM companies").fetchall()}
    df = df[df["company_id"].isin(valid_ids)]
    rejected = src - len(df)
    cols = ["company_id", "year", "market_cap_crore", "enterprise_value_crore", "pe_ratio", "pb_ratio", "ev_ebitda", "dividend_yield_pct"]
    rows = list(df[cols].itertuples(index=False, name=None))
    cur = conn.cursor()
    cur.executemany(
        f"INSERT OR IGNORE INTO market_cap ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})",
        rows,
    )
    conn.commit()
    status = "OK" if rejected == 0 else "WARNING"
    _record_audit("market_cap.xlsx", "market_cap", src, len(rows), rejected, status, time.time() - t0)


def load_financial_ratios(conn):
    t0 = time.time()
    df = pd.read_excel(DATA_DIR / "financial_ratios.xlsx", header=0)
    src = len(df)
    df["company_id"] = df["company_id"].apply(_safe_ticker)
    df["year"] = df["year"].apply(_safe_year)
    df = df.dropna(subset=["company_id", "year"])
    df = df.drop_duplicates(subset=["company_id", "year"], keep="last")
    valid_ids = {r[0] for r in conn.execute("SELECT id FROM companies").fetchall()}
    df = df[df["company_id"].isin(valid_ids)]
    rejected = src - len(df)
    cols = ["company_id", "year", "net_profit_margin_pct", "operating_profit_margin_pct",
            "return_on_equity_pct", "debt_to_equity", "interest_coverage", "asset_turnover",
            "free_cash_flow_cr", "capex_cr", "earnings_per_share", "book_value_per_share",
            "dividend_payout_ratio_pct", "total_debt_cr", "cash_from_operations_cr"]
    rows = list(df[cols].itertuples(index=False, name=None))
    cur = conn.cursor()
    cur.executemany(
        f"INSERT OR IGNORE INTO financial_ratios ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})",
        rows,
    )
    conn.commit()
    status = "OK" if rejected == 0 else "WARNING"
    _record_audit("financial_ratios.xlsx", "financial_ratios", src, len(rows), rejected, status, time.time() - t0)


def load_peer_groups(conn):
    t0 = time.time()
    df = pd.read_excel(DATA_DIR / "peer_groups.xlsx", header=0)
    src = len(df)
    df["company_id"] = df["company_id"].apply(_safe_ticker)
    df = df.dropna(subset=["company_id"])
    valid_ids = {r[0] for r in conn.execute("SELECT id FROM companies").fetchall()}
    df = df[df["company_id"].isin(valid_ids)]
    rejected = src - len(df)
    df["is_benchmark"] = df["is_benchmark"].astype(bool).astype(int)
    cols = ["peer_group_name", "company_id", "is_benchmark"]
    rows = list(df[cols].itertuples(index=False, name=None))
    cur = conn.cursor()
    cur.executemany(
        "INSERT OR IGNORE INTO peer_groups (peer_group_name, company_id, is_benchmark) VALUES (?,?,?)",
        rows,
    )
    conn.commit()
    status = "OK" if rejected == 0 else "WARNING"
    _record_audit("peer_groups.xlsx", "peer_groups", src, len(rows), rejected, status, time.time() - t0)


# --------------------------------------------------------------------
# Orchestration
# --------------------------------------------------------------------

# FK-safe load order: sectors + companies first, then all dependents.
LOAD_ORDER = [
    load_sectors,
    load_companies,
    load_profitandloss,
    load_balancesheet,
    load_cashflow,
    load_analysis,
    load_documents,
    load_prosandcons,
    load_stock_prices,
    load_market_cap,
    load_financial_ratios,
    load_peer_groups,
]


def run_full_load(db_path: Path = DB_PATH) -> Path:
    global _audit_rows
    _audit_rows = []

    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    build_schema(conn)

    for fn in LOAD_ORDER:
        fn(conn)

    fk_violations = conn.execute("PRAGMA foreign_key_check").fetchall()
    conn.close()

    audit_path = _write_audit()
    print(f"Loaded {len(LOAD_ORDER)} tables into {db_path}")
    print(f"Audit written to {audit_path}")
    print(f"PRAGMA foreign_key_check violations: {len(fk_violations)}")
    return db_path


if __name__ == "__main__":
    run_full_load()
