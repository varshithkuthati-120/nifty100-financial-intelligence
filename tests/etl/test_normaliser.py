"""
tests/etl/test_normaliser.py — 35+ unit tests for normalize_year() (20)
and normalize_ticker() (15+), per Sprint 1 exit criteria.
"""
import pytest

from src.etl.normaliser import normalize_ticker, normalize_year


# ======================================================================
# normalize_year — 20 tests
# ======================================================================

@pytest.mark.parametrize("raw,expected", [
    (2024, "2024-03"),
    (2015, "2015-03"),
    (2000, "2000-03"),
    (2030, "2030-03"),
])
def test_year_integer_4digit(raw, expected):
    assert normalize_year(raw) == expected


def test_year_integer_2digit():
    assert normalize_year(24) == "2024-03"


@pytest.mark.parametrize("raw,expected", [
    (2023.0, "2023-03"),
    (2023.7, "2023-03"),
])
def test_year_float(raw, expected):
    assert normalize_year(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("2024", "2024-03"),
    ("23", "2023-03"),
    ("2000", "2000-03"),
    ("2030", "2030-03"),
])
def test_year_string_plain(raw, expected):
    assert normalize_year(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("FY 2024", "2024-03"),
    ("FY24", "2024-03"),
    ("fy23", "2023-03"),
    ("F.Y. 2024", "2024-03"),
])
def test_year_string_fy_prefix(raw, expected):
    assert normalize_year(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("FY 2023-24", "2024-03"),
    ("23-24", "2024-03"),
])
def test_year_string_fy_range(raw, expected):
    assert normalize_year(raw) == expected


def test_year_string_month_prefix():
    assert normalize_year("Mar 2024") == "2024-03"


def test_year_string_month_dec():
    assert normalize_year("Dec 2012") == "2012-12"


def test_year_string_month_hyphen():
    assert normalize_year("Mar-13") == "2013-03"


def test_year_whitespace_handling():
    assert normalize_year(" 2021 ") == "2021-03"


def test_year_decimal_garbage():
    assert normalize_year("2024.5") == "2024-03"


def test_year_error_case_none():
    with pytest.raises(ValueError):
        normalize_year(None)


def test_year_error_case_unparsable():
    with pytest.raises(ValueError):
        normalize_year("garbage-value")


def test_year_error_case_ttm():
    with pytest.raises(ValueError):
        normalize_year("TTM")


def test_year_out_of_range():
    with pytest.raises(ValueError):
        normalize_year(1899)


# ======================================================================
# normalize_ticker — 15+ tests
# ======================================================================

@pytest.mark.parametrize("raw,expected", [
    ("RELIANCE", "RELIANCE"),
    ("LT", "LT"),
    ("M&M", "M&M"),
])
def test_ticker_canonical_passthrough(raw, expected):
    assert normalize_ticker(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("RELIANCE.NS", "RELIANCE"),
    ("TCS-NSE", "TCS"),
    ("SBIN EQ", "SBIN"),
])
def test_ticker_exchange_suffix_stripping(raw, expected):
    assert normalize_ticker(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("infosys", "INFY"),
    ("reliance industries", "RELIANCE"),
    ("Tata Motors", "TATAMOTORS"),
    ("hdfcbank", "HDFCBANK"),
])
def test_ticker_alias_resolution(raw, expected):
    assert normalize_ticker(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    (" SBIN ", "SBIN"),
    ("tCs", "TCS"),
])
def test_ticker_whitespace_and_case(raw, expected):
    assert normalize_ticker(raw) == expected


def test_ticker_unicode_zero_width_space():
    assert normalize_ticker("TCS\u200b") == "TCS"


def test_ticker_hyphenated_valid_symbol():
    assert normalize_ticker("BAJAJ-AUTO") == "BAJAJ-AUTO"


def test_ticker_ampersand_preserved():
    assert normalize_ticker("M&M") == "M&M"


def test_ticker_error_none():
    with pytest.raises(ValueError):
        normalize_ticker(None)


def test_ticker_error_empty_string():
    with pytest.raises(ValueError):
        normalize_ticker("")
