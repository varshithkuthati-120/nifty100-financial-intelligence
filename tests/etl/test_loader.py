"""
tests/etl/test_loader.py — integration tests against a freshly-built
nifty100.db. Requires `make load` (or `python -m src.etl.loader`) to have
been run first so that db/nifty100.db and output/load_audit.csv exist.
"""
import csv
import sqlite3
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "db" / "nifty100.db"
AUDIT_PATH = PROJECT_ROOT / "output" / "load_audit.csv"

EXPECTED_TABLES = {
    "sectors", "companies", "profitandloss", "balancesheet", "cashflow",
    "analysis", "documents", "prosandcons", "stock_prices", "market_cap",
    "financial_ratios", "peer_groups",
}


@pytest.fixture(scope="module")
def conn():
    assert DB_PATH.exists(), "nifty100.db not found — run `make load` first"
    c = sqlite3.connect(DB_PATH)
    c.execute("PRAGMA foreign_keys = ON")
    yield c
    c.close()


def test_schema_completeness(conn):
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()}
    missing = EXPECTED_TABLES - tables
    assert not missing, f"Missing tables: {missing}"


def test_company_count(conn):
    (count,) = conn.execute("SELECT COUNT(*) FROM companies").fetchone()
    assert count == 92, f"Expected 92 companies, found {count}"


def test_fk_integrity(conn):
    violations = conn.execute("PRAGMA foreign_key_check").fetchall()
    assert len(violations) == 0, f"FK violations: {violations}"


def test_profitandloss_volume(conn):
    (count,) = conn.execute("SELECT COUNT(*) FROM profitandloss").fetchone()
    assert count >= 1000, f"Expected >=1000 P&L rows, found {count}"


def test_balancesheet_volume(conn):
    (count,) = conn.execute("SELECT COUNT(*) FROM balancesheet").fetchone()
    assert count >= 1000, f"Expected >=1000 BS rows, found {count}"


def test_cashflow_volume(conn):
    (count,) = conn.execute("SELECT COUNT(*) FROM cashflow").fetchone()
    assert count >= 1000, f"Expected >=1000 CF rows, found {count}"


def test_stock_prices_exact_count(conn):
    (count,) = conn.execute("SELECT COUNT(*) FROM stock_prices").fetchone()
    assert count == 5520, f"Expected exactly 5520 stock price rows, found {count}"


def test_audit_file_exists():
    assert AUDIT_PATH.exists(), "output/load_audit.csv not found"


def test_audit_completeness():
    with open(AUDIT_PATH) as f:
        rows = list(csv.DictReader(f))
    tables_in_audit = {r["table"] for r in rows}
    missing = EXPECTED_TABLES - tables_in_audit
    assert not missing, f"Tables missing from audit: {missing}"


def test_audit_no_critical_status():
    with open(AUDIT_PATH) as f:
        rows = list(csv.DictReader(f))
    critical = [r for r in rows if r["status"] not in ("OK", "WARNING")]
    assert not critical, f"Unexpected non-OK/WARNING statuses in audit: {critical}"


def test_no_duplicate_company_year_pl(conn):
    dupes = conn.execute(
        "SELECT company_id, year, COUNT(*) c FROM profitandloss GROUP BY company_id, year HAVING c > 1"
    ).fetchall()
    assert not dupes, f"Duplicate (company_id, year) in profitandloss: {dupes}"
