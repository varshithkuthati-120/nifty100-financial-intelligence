"""
tests/etl/test_validator.py — crafted-violation tests for the DQ rules.
Each test builds a minimal in-memory SQLite db with a single planted
violation and asserts the corresponding rule fires with correct severity.
"""
import sqlite3
from pathlib import Path

import pytest

from src.etl import validator as v

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "db" / "schema.sql"


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:")
    c.execute("PRAGMA foreign_keys = ON")
    c.executescript(SCHEMA_PATH.read_text())
    c.execute("INSERT INTO companies (id, company_name) VALUES ('TCS', 'Tata Consultancy Services')")
    c.commit()
    yield c
    c.close()


def test_dq04_bs_balance_triggers(conn):
    conn.execute(
        "INSERT INTO balancesheet (company_id, year, total_assets, total_liabilities) VALUES ('TCS','2023-03', 1000, 1020)"
    )
    conn.commit()
    failures = v.dq04_bs_balance(conn)
    assert len(failures) == 1
    assert failures[0]["severity"] == v.WARNING


def test_dq06_zero_sales_triggers(conn):
    conn.execute("INSERT INTO profitandloss (company_id, year, sales) VALUES ('TCS','2023-03', 0)")
    conn.commit()
    failures = v.dq06_positive_sales(conn)
    assert len(failures) == 1


def test_dq05_opm_crosscheck_triggers(conn):
    conn.execute(
        "INSERT INTO profitandloss (company_id, year, sales, operating_profit, opm_percentage) "
        "VALUES ('TCS','2023-03', 1000, 200, 50.0)"
    )
    conn.commit()
    failures = v.dq05_opm_crosscheck(conn)
    assert len(failures) == 1


def test_dq09_net_cash_check_triggers(conn):
    conn.execute(
        "INSERT INTO cashflow (company_id, year, operating_activity, investing_activity, financing_activity, net_cash_flow) "
        "VALUES ('TCS','2023-03', 100, -50, -20, 500)"
    )
    conn.commit()
    failures = v.dq09_net_cash_check(conn)
    assert len(failures) == 1


def test_dq11_tax_rate_out_of_range_triggers(conn):
    conn.execute("INSERT INTO profitandloss (company_id, year, tax_percentage) VALUES ('TCS','2023-03', 95.0)")
    conn.commit()
    failures = v.dq11_tax_rate_range(conn)
    assert len(failures) == 1


def test_dq12_dividend_payout_cap_triggers(conn):
    conn.execute("INSERT INTO profitandloss (company_id, year, dividend_payout) VALUES ('TCS','2023-03', 250.0)")
    conn.commit()
    failures = v.dq12_dividend_payout_cap(conn)
    assert len(failures) == 1


def test_dq14_eps_sign_inconsistency_triggers(conn):
    conn.execute("INSERT INTO profitandloss (company_id, year, eps, net_profit) VALUES ('TCS','2023-03', 5.0, -100)")
    conn.commit()
    failures = v.dq14_eps_sign_consistency(conn)
    assert len(failures) == 1


def test_dq16_coverage_check_triggers(conn):
    for yr in ["2020-03", "2021-03"]:
        conn.execute(f"INSERT INTO profitandloss (company_id, year) VALUES ('TCS','{yr}')")
    conn.commit()
    failures = v.dq16_coverage_check(conn)
    pl_failures = [f for f in failures if f["table"] == "profitandloss"]
    assert len(pl_failures) == 1


def test_all_rules_pass_on_clean_data(conn):
    """No violations should be raised against a single clean, complete row."""
    conn.execute(
        "INSERT INTO profitandloss (company_id, year, sales, operating_profit, opm_percentage, tax_percentage, dividend_payout, eps, net_profit) "
        "VALUES ('TCS','2023-03', 1000, 200, 20.0, 25.0, 40.0, 10.0, 100)"
    )
    conn.execute(
        "INSERT INTO balancesheet (company_id, year, total_assets, total_liabilities, fixed_assets) "
        "VALUES ('TCS','2023-03', 1000, 1000, 500)"
    )
    conn.commit()
    failures = v.dq04_bs_balance(conn) + v.dq05_opm_crosscheck(conn) + v.dq06_positive_sales(conn) + \
        v.dq10_non_negative_fixed_assets(conn) + v.dq11_tax_rate_range(conn) + v.dq12_dividend_payout_cap(conn) + \
        v.dq14_eps_sign_consistency(conn)
    assert failures == []
