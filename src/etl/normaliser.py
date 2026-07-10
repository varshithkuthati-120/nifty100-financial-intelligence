"""
normaliser.py — Sprint 1, Nifty 100 Financial Intelligence Platform
Two canonical transformation functions used by every loader function:
    normalize_year(raw)   -> 'YYYY-MM' fiscal-year label
    normalize_ticker(raw) -> canonical uppercase NSE ticker string
"""
from __future__ import annotations

import re
import unicodedata

# --------------------------------------------------------------------------
# normalize_year
# --------------------------------------------------------------------------

_MONTH_MAP = {
    "jan": "01", "january": "01",
    "feb": "02", "february": "02",
    "mar": "03", "march": "03",
    "apr": "04", "april": "04",
    "may": "05",
    "jun": "06", "june": "06",
    "jul": "07", "july": "07",
    "aug": "08", "august": "08",
    "sep": "09", "sept": "09", "september": "09",
    "oct": "10", "october": "10",
    "nov": "11", "november": "11",
    "dec": "12", "december": "12",
}

# Pre-built FY-shorthand lookup table for O(1) common-case resolution.
_FY_TEXT_MAP = {f"fy{yy:02d}": f"20{yy:02d}-03" for yy in range(0, 31)}
_FY_TEXT_MAP.update({f"fy20{yy:02d}": f"20{yy:02d}-03" for yy in range(0, 31)})

_RANGE_RE = re.compile(r"(?:fy\.?\s*)?(\d{4}|\d{2})\s*[-/]\s*(\d{4}|\d{2})")
_MONTH_YEAR_RE = re.compile(
    r"([a-zA-Z]{3,9})\.?\s*[-\s]?\s*(\d{4}|\d{2})"
)
_YEAR_ONLY_RE = re.compile(r"^\d{4}$")
_TWO_DIGIT_RE = re.compile(r"^\d{2}$")


def _clean_text(raw: str) -> str:
    """Unicode-normalise, strip zero-width space / BOM, collapse separators."""
    text = unicodedata.normalize("NFKD", raw)
    text = text.replace("\u200b", "").replace("\ufeff", "")
    text = text.strip()
    text = re.sub(r"[.\s]+", " ", text)
    return text


def normalize_year(raw) -> str:
    """
    Normalise any of the common Indian-financial-data fiscal year
    representations into a canonical 'YYYY-MM' string, where MM is the
    fiscal year-end month (e.g. '03' for a March year-end).

    Accepts: int (2024, 24), float (2023.0), str ('2024', '23', 'FY 2024',
    'fy23', 'FY 2023-24', '23-24', 'Mar 2024', 'Mar-24', 'Dec 2012', ...).

    Raises ValueError if the input cannot be parsed, or resolves outside
    the sane 2000-2030 range.
    """
    if raw is None:
        raise ValueError("normalize_year: input is None")

    # --- numeric inputs -----------------------------------------------
    if isinstance(raw, (int, float)):
        if isinstance(raw, float):
            if raw != raw:  # NaN
                raise ValueError("normalize_year: NaN input")
            raw = int(raw)  # truncate, e.g. 2023.7 -> 2023
        year = raw
        if 0 <= year <= 99:
            year = 2000 + year if year <= 30 else 1900 + year
        if not (2000 <= year <= 2030):
            raise ValueError(f"normalize_year: year {year} out of range")
        return f"{year}-03"

    if not isinstance(raw, str):
        raise ValueError(f"normalize_year: unsupported type {type(raw)}")

    # decimal-year garbage e.g. '2024.5' must be checked on the raw string
    # before separator-collapsing normalisation destroys the decimal point.
    m_decimal = re.match(r"^\s*(\d{4})\.\d+\s*$", raw)
    if m_decimal:
        year = int(m_decimal.group(1))
        if 2000 <= year <= 2030:
            return f"{year}-03"

    text = _clean_text(raw)
    if not text:
        raise ValueError("normalize_year: empty string")

    lower = text.lower().replace(" ", "")

    # --- 1. exact FY shorthand map --------------------------------------
    if lower in _FY_TEXT_MAP:
        return _FY_TEXT_MAP[lower]

    # --- 2. range pattern e.g. 'FY 2023-24', '23-24' --------------------
    m = _RANGE_RE.search(lower)
    if m:
        end = m.group(2)
        end_year = int(end)
        if end_year <= 99:
            end_year = 2000 + end_year if end_year <= 30 else 1900 + end_year
        if 2000 <= end_year <= 2030:
            return f"{end_year}-03"

    # --- 3. month + year pattern e.g. 'Mar 2024', 'Mar-24', 'Dec 2012' --
    m = _MONTH_YEAR_RE.search(text.replace("-", " "))
    if m:
        mon_raw, yr_raw = m.group(1).lower(), m.group(2)
        month = _MONTH_MAP.get(mon_raw[:3]) or _MONTH_MAP.get(mon_raw)
        if month:
            year = int(yr_raw)
            if year <= 99:
                year = 2000 + year if year <= 30 else 1900 + year
            if 2000 <= year <= 2030:
                return f"{year}-{month}"

    # --- 4. plain 4-digit year ------------------------------------------
    if _YEAR_ONLY_RE.match(lower):
        year = int(lower)
        if 2000 <= year <= 2030:
            return f"{year}-03"

    # --- 5. bare 2-digit fallback ----------------------------------------
    if _TWO_DIGIT_RE.match(lower):
        year = int(lower)
        year = 2000 + year if year <= 30 else 1900 + year
        if 2000 <= year <= 2030:
            return f"{year}-03"

    raise ValueError(f"normalize_year: unparsable value {raw!r}")


# --------------------------------------------------------------------------
# normalize_ticker
# --------------------------------------------------------------------------

_SUFFIXES = sorted(
    [".NS", ".BO", ".NSE", ".EQ", "-NSE", "-EQ", "-BO", " NSE", " EQ", " BO"],
    key=len,
    reverse=True,
)

_ALIAS_MAP = {
    "infosys": "INFY",
    "reliance": "RELIANCE",
    "reliance industries": "RELIANCE",
    "tata motors": "TATAMOTORS",
    "hdfcbank": "HDFCBANK",
    "hdfc bank": "HDFCBANK",
    "tcs": "TCS",
    "tata consultancy services": "TCS",
    "icici bank": "ICICIBANK",
    "state bank of india": "SBIN",
    "sbi": "SBIN",
    "bajaj auto": "BAJAJ-AUTO",
    "mahindra & mahindra": "M&M",
    "m and m": "M&M",
    "hindustan unilever": "HINDUNILVR",
    "hul": "HINDUNILVR",
    "larsen": "LT",
    "l&t": "LT",
}

_CLEAN_RE = re.compile(r"[^A-Za-z0-9&.\-]")


def normalize_ticker(raw: str) -> str:
    """
    Normalise a raw ticker / company-name string into a canonical
    uppercase NSE ticker symbol.

    Pipeline: strip exchange suffix -> clean non-alphanumerics (preserving
    '&' and '.') -> alias lookup -> uppercase.

    Raises ValueError for None or empty input, or if the cleaned result is
    outside the 2-12 character sane range.
    """
    if raw is None:
        raise ValueError("normalize_ticker: input is None")
    if not isinstance(raw, str):
        raw = str(raw)

    text = unicodedata.normalize("NFKD", raw)
    text = text.replace("\u200b", "").replace("\ufeff", "")
    text = text.strip()
    if not text:
        raise ValueError("normalize_ticker: empty string")

    # stage 1: strip known exchange suffixes (case-insensitive)
    upper = text.upper()
    for suf in _SUFFIXES:
        if upper.endswith(suf):
            text = text[: -len(suf)]
            upper = text.upper()
            break

    # stage 2: alias lookup on the *lowercased raw text* before cleaning
    alias_key = text.strip().lower()
    if alias_key in _ALIAS_MAP:
        return _ALIAS_MAP[alias_key]

    # stage 3: clean non-alphanumerics, preserving & and .
    cleaned = _CLEAN_RE.sub("", text)
    cleaned = cleaned.strip()

    # stage 4: uppercase and validate length
    result = cleaned.upper()
    if not (2 <= len(result) <= 12):
        raise ValueError(f"normalize_ticker: {raw!r} -> {result!r} out of length range")
    return result
