"""
validator.py — Sprint 1, Nifty 100 Financial Intelligence Platform
Implements DQ-01 through DQ-16 against the loaded nifty100.db and writes
output/validation_failures.csv with one row per violation.
"""
from __future__ import annotations

import csv
import os
import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = Path(os.environ.get("DB_PATH", PROJECT_ROOT / "db" / "nifty100.db"))
OUTPUT_DIR = Path(os.environ.get("OUTPUT_DIR", PROJECT_ROOT / "output"))

CRITICAL = "CRITICAL"
WARNING = "WARNING"
INFO = "INFO"


def _row(rule_id, severity, table, company_id, year, field, issue, value):
    return {
        "rule_id": rule_id,
        "severity": severity,
        "table": table,
        "company_id": company_id or "",
        "year": year or "",
        "field": field or "",
        "issue": issue,
        "value": value if value is not None else "",
    }


# --------------------------------------------------------------------
# DQ-01 .. DQ-16
# --------------------------------------------------------------------

def dq01_company_pk_uniqueness(conn):
    """CRITICAL: companies.id must be unique (enforced by PK, double-checked here)."""
    rows = conn.execute(
        "SELECT id, COUNT(*) c FROM companies GROUP BY id HAVING c > 1"
    ).fetchall()
    return [
        _row("DQ-01", CRITICAL, "companies", cid, None, "id", "Duplicate company ticker", c)
        for cid, c in rows
    ]


def dq02_annual_pk_uniqueness(conn):
    """CRITICAL: (company_id, year) must be unique in P&L, BS, CF, ratios, market_cap."""
    out = []
    for table in ["profitandloss", "balancesheet", "cashflow", "financial_ratios", "market_cap"]:
        rows = conn.execute(
            f"SELECT company_id, year, COUNT(*) c FROM {table} GROUP BY company_id, year HAVING c > 1"
        ).fetchall()
        for cid, yr, c in rows:
            out.append(_row("DQ-02", CRITICAL, table, cid, yr, "company_id,year", "Duplicate (company_id, year) pair", c))
    return out


def dq03_fk_integrity(conn):
    """CRITICAL: PRAGMA foreign_key_check — every child company_id must exist in companies."""
    violations = conn.execute("PRAGMA foreign_key_check").fetchall()
    out = []
    for table, rowid, parent, fkid in violations:
        out.append(_row("DQ-03", CRITICAL, table, None, None, "company_id", f"Orphan FK reference (rowid={rowid}) to {parent}", None))
    return out


def dq04_bs_balance(conn):
    """WARNING: |total_assets - total_liabilities| / total_assets < 1%."""
    rows = conn.execute(
        "SELECT company_id, year, total_assets, total_liabilities FROM balancesheet WHERE total_assets IS NOT NULL AND total_assets != 0"
    ).fetchall()
    out = []
    for cid, yr, ta, tl in rows:
        if ta and tl is not None:
            diff = abs(ta - tl) / abs(ta)
            if diff >= 0.01:
                out.append(_row("DQ-04", WARNING, "balancesheet", cid, yr, "total_assets/total_liabilities",
                                 f"BS imbalance {diff*100:.2f}%", f"assets={ta}, liab={tl}"))
    return out


def dq05_opm_crosscheck(conn):
    """WARNING: |opm_percentage - computed OPM| < 1pp."""
    rows = conn.execute(
        "SELECT company_id, year, sales, operating_profit, opm_percentage FROM profitandloss "
        "WHERE sales IS NOT NULL AND sales != 0 AND operating_profit IS NOT NULL AND opm_percentage IS NOT NULL"
    ).fetchall()
    out = []
    for cid, yr, sales, op, opm in rows:
        computed = (op / sales) * 100
        if abs(opm - computed) >= 1.0:
            out.append(_row("DQ-05", WARNING, "profitandloss", cid, yr, "opm_percentage",
                             f"OPM mismatch: source={opm:.2f} computed={computed:.2f}", opm))
    return out


def dq06_positive_sales(conn):
    """WARNING: sales must be > 0."""
    rows = conn.execute(
        "SELECT company_id, year, sales FROM profitandloss WHERE sales IS NOT NULL AND sales <= 0"
    ).fetchall()
    return [
        _row("DQ-06", WARNING, "profitandloss", cid, yr, "sales", "Non-positive sales", sales)
        for cid, yr, sales in rows
    ]


def dq07_year_format(conn):
    """CRITICAL: every stored year value in annual tables must match YYYY-MM."""
    import re
    pat = re.compile(r"^\d{4}-\d{2}$")
    out = []
    for table in ["profitandloss", "balancesheet", "cashflow", "financial_ratios"]:
        rows = conn.execute(f"SELECT DISTINCT company_id, year FROM {table}").fetchall()
        for cid, yr in rows:
            if not yr or not pat.match(str(yr)):
                out.append(_row("DQ-07", CRITICAL, table, cid, yr, "year", "Year not in YYYY-MM format", yr))
    return out


def dq08_ticker_format(conn):
    """CRITICAL: company_id must be 2-12 chars, uppercase, stripped."""
    rows = conn.execute("SELECT id FROM companies").fetchall()
    out = []
    for (cid,) in rows:
        if cid != cid.strip().upper() or not (2 <= len(cid) <= 12):
            out.append(_row("DQ-08", CRITICAL, "companies", cid, None, "id", "Ticker format violation", cid))
    return out


def dq09_net_cash_check(conn):
    """WARNING: |net_cash_flow - (CFO+CFI+CFF)| <= 10 Cr tolerance."""
    rows = conn.execute(
        "SELECT company_id, year, operating_activity, investing_activity, financing_activity, net_cash_flow "
        "FROM cashflow WHERE net_cash_flow IS NOT NULL"
    ).fetchall()
    out = []
    for cid, yr, cfo, cfi, cff, net in rows:
        cfo, cfi, cff = cfo or 0, cfi or 0, cff or 0
        computed = cfo + cfi + cff
        if abs(net - computed) > 10:
            out.append(_row("DQ-09", WARNING, "cashflow", cid, yr, "net_cash_flow",
                             f"Net cash mismatch: stored={net}, computed={computed:.1f}", net))
    return out


def dq10_non_negative_fixed_assets(conn):
    """WARNING: fixed_assets must be >= 0."""
    rows = conn.execute(
        "SELECT company_id, year, fixed_assets FROM balancesheet WHERE fixed_assets IS NOT NULL AND fixed_assets < 0"
    ).fetchall()
    return [
        _row("DQ-10", WARNING, "balancesheet", cid, yr, "fixed_assets", "Negative fixed assets", fa)
        for cid, yr, fa in rows
    ]


def dq11_tax_rate_range(conn):
    """WARNING: 0 <= tax_percentage <= 60."""
    rows = conn.execute(
        "SELECT company_id, year, tax_percentage FROM profitandloss WHERE tax_percentage IS NOT NULL "
        "AND (tax_percentage < 0 OR tax_percentage > 60)"
    ).fetchall()
    return [
        _row("DQ-11", WARNING, "profitandloss", cid, yr, "tax_percentage", "Tax rate out of range [0,60]", tp)
        for cid, yr, tp in rows
    ]


def dq12_dividend_payout_cap(conn):
    """WARNING: dividend_payout <= 200%."""
    rows = conn.execute(
        "SELECT company_id, year, dividend_payout FROM profitandloss WHERE dividend_payout IS NOT NULL AND dividend_payout > 200"
    ).fetchall()
    return [
        _row("DQ-12", WARNING, "profitandloss", cid, yr, "dividend_payout", "Dividend payout exceeds 200%", dp)
        for cid, yr, dp in rows
    ]


def dq13_url_validity(conn):
    """WARNING: Annual_Report / website must look like a valid http(s) URL. (No live HEAD requests — network disabled offline.)"""
    out = []
    rows = conn.execute("SELECT company_id, report_year, annual_report FROM documents WHERE annual_report IS NOT NULL").fetchall()
    for cid, yr, url in rows:
        if not str(url).startswith(("http://", "https://")):
            out.append(_row("DQ-13", WARNING, "documents", cid, yr, "annual_report", "Malformed report URL", url))
    rows = conn.execute("SELECT id, website FROM companies WHERE website IS NOT NULL").fetchall()
    for cid, url in rows:
        if not str(url).startswith(("http://", "https://")):
            out.append(_row("DQ-13", WARNING, "companies", cid, None, "website", "Malformed website URL", url))
    return out


def dq14_eps_sign_consistency(conn):
    """WARNING: eps > 0 whenever net_profit > 0 (and vice versa for negative)."""
    rows = conn.execute(
        "SELECT company_id, year, eps, net_profit FROM profitandloss WHERE eps IS NOT NULL AND net_profit IS NOT NULL"
    ).fetchall()
    out = []
    for cid, yr, eps, np_ in rows:
        if (eps > 0 and np_ < 0) or (eps < 0 and np_ > 0):
            out.append(_row("DQ-14", WARNING, "profitandloss", cid, yr, "eps", "EPS sign inconsistent with net_profit", f"eps={eps}, net_profit={np_}"))
    return out


def dq15_bse_balance_strict(conn):
    """INFO: strict 0.5% BS balance tolerance — informational counter only."""
    rows = conn.execute(
        "SELECT company_id, year, total_assets, total_liabilities FROM balancesheet WHERE total_assets IS NOT NULL AND total_assets != 0"
    ).fetchall()
    out = []
    for cid, yr, ta, tl in rows:
        if ta and tl is not None:
            diff = abs(ta - tl) / abs(ta)
            if diff >= 0.005:
                out.append(_row("DQ-15", INFO, "balancesheet", cid, yr, "total_assets/total_liabilities",
                                 f"Strict BS imbalance {diff*100:.2f}%", f"assets={ta}, liab={tl}"))
    return out


def dq16_coverage_check(conn):
    """WARNING: each company should have >= 5 years of P&L, BS, CF records."""
    out = []
    for table in ["profitandloss", "balancesheet", "cashflow"]:
        rows = conn.execute(
            f"SELECT company_id, COUNT(DISTINCT year) c FROM {table} GROUP BY company_id HAVING c < 5"
        ).fetchall()
        for cid, c in rows:
            out.append(_row("DQ-16", WARNING, table, cid, None, "year", f"Coverage below 5 years ({c} found)", c))
    return out


ALL_RULES = [
    dq01_company_pk_uniqueness,
    dq02_annual_pk_uniqueness,
    dq03_fk_integrity,
    dq04_bs_balance,
    dq05_opm_crosscheck,
    dq06_positive_sales,
    dq07_year_format,
    dq08_ticker_format,
    dq09_net_cash_check,
    dq10_non_negative_fixed_assets,
    dq11_tax_rate_range,
    dq12_dividend_payout_cap,
    dq13_url_validity,
    dq14_eps_sign_consistency,
    dq15_bse_balance_strict,
    dq16_coverage_check,
]


def run_all_validations(db_path: Path = DB_PATH) -> list[dict]:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    failures: list[dict] = []
    for rule_fn in ALL_RULES:
        failures.extend(rule_fn(conn))
    conn.close()
    return failures


def write_validation_report(failures: list[dict]) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / "validation_failures.csv"
    fieldnames = ["rule_id", "severity", "table", "company_id", "year", "field", "issue", "value"]
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(failures)
    return path


if __name__ == "__main__":
    failures = run_all_validations()
    path = write_validation_report(failures)
    critical = [f for f in failures if f["severity"] == CRITICAL]
    warning = [f for f in failures if f["severity"] == WARNING]
    info = [f for f in failures if f["severity"] == INFO]
    print(f"Validation complete: {len(failures)} total findings "
          f"({len(critical)} CRITICAL, {len(warning)} WARNING, {len(info)} INFO)")
    print(f"Report written to {path}")
    if critical:
        print("CRITICAL failures detected — must be resolved before Sprint 1 exit.")
