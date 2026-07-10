# Nifty 100 — Sprint 1: Data Foundation (Days 01–07)

Status: **Complete** — all exit criteria passed.

## What's in this delivery

```
db/schema.sql                  11-table SQLite DDL (PK/FK, UNIQUE, indexes)
db/nifty100.db                 Built database — all 12 source files loaded
src/etl/normaliser.py          normalize_year(), normalize_ticker()
src/etl/loader.py              12 load functions, FK-safe load order, audit trail
src/etl/validator.py           DQ-01 .. DQ-16 rule implementations
tests/etl/test_normaliser.py   43 unit tests (year + ticker normalisation)
tests/etl/test_loader.py       11 integration tests against the built DB
tests/etl/test_validator.py    9 crafted-violation tests for the DQ rules
notebooks/exploratory_queries.sql   10 SQL queries (row counts, coverage, trends)
output/load_audit.csv          Per-table load statistics
output/validation_failures.csv All 615 DQ findings (0 CRITICAL)
output/exploratory_results.txt Sample output of the 10 exploratory queries
Makefile, requirements.txt, .env.template
```
63 total test cases pass (target was 35+).

## How to run it yourself

```bash
pip install -r requirements.txt --break-system-packages   # or use a venv
make load        # rebuilds db/nifty100.db from data/raw/*.xlsx, writes load_audit.csv
make validate     # runs all 16 DQ rules, writes validation_failures.csv
make test         # runs the full pytest suite
```

## Exit criteria — verified

| Criterion | Result |
|---|---|
| `SELECT COUNT(*) FROM companies` | **92** ✅ |
| `PRAGMA foreign_key_check` | **0 rows** ✅ |
| `load_audit.csv` zero CRITICAL rejections | ✅ |
| 35+ ETL unit tests pass | **63 pass** ✅ |
| `validation_failures.csv` zero CRITICAL | **0 CRITICAL / 615 WARNING** ✅ |
| profitandloss / balancesheet / cashflow ≥ 1,000 rows | 1,073 / 1,140 / 1,056 ✅ |
| stock_prices exact count | **5,520** ✅ |

## Load audit summary

| File | Source rows | Inserted | Rejected | Status |
|---|---|---|---|---|
| sectors.xlsx | 92 | 92 | 0 | OK |
| companies.xlsx | 92 | 92 | 0 | OK |
| profitandloss.xlsx | 1,276 | 1,073 | 203 | WARNING |
| balancesheet.xlsx | 1,312 | 1,140 | 172 | WARNING |
| cashflow.xlsx | 1,187 | 1,056 | 131 | WARNING |
| analysis.xlsx | 20 | 16 | 4 | OK |
| documents.xlsx | 1,585 | 1,457 | 128 | OK |
| prosandcons.xlsx | 16 | 14 | 2 | OK |
| stock_prices.xlsx | 5,520 | 5,520 | 0 | OK |
| market_cap.xlsx | 552 | 552 | 0 | OK |
| financial_ratios.xlsx | 1,184 | 1,041 | 143 | WARNING |
| peer_groups.xlsx | 56 | 56 | 0 | OK |

**Note on rejections:** these are not loader bugs — they are genuine data quality
findings surfaced by the pipeline:
- **91 orphan rows** in profitandloss/balancesheet/cashflow reference 8 tickers
  (e.g. WIPRO, ZOMATO, VEDL, ULTRACEMCO) that appear in the time-series files
  but are **absent from `companies.xlsx`'s 92-company master list**. These are
  correctly rejected by the FK-safe loader (DQ-03) and logged.
- **100 rows** in profitandloss carry `year = 'TTM'` (trailing-twelve-months),
  which is not a fiscal year label and is correctly rejected (DQ-07).
- The remaining rejections are duplicate `(company_id, year)` pairs collapsed
  during normalisation (kept last occurrence, per DQ-02).

## Data quality findings (Day 06 manual review highlight)

The validator surfaced one specific data-integrity issue worth flagging to
the team: **COALINDIA's `expenses` and `opm_percentage` columns in the raw
`profitandloss.xlsx`** look shifted/corrupted for all 12 of its fiscal years
(e.g. FY24: sales=₹142,324 Cr but expenses=₹819 Cr and opm_percentage=47,971%,
which is not a valid percentage). DQ-05 (OPM cross-check) flagged all 12 rows
automatically. Recommend the source-data owner re-export this company's row
in the next refresh; in the meantime the Ratio Engine (Sprint 2) should
prefer the *computed* OPM over the source column for this ticker, per the
rule's documented remediation ("use computed OPM in Ratio Engine; keep
source for reference").

Full breakdown of all 615 WARNING-level findings by rule:

| Rule | Count | Meaning |
|---|---|---|
| DQ-05 OPM cross-check | 216 | Source opm_percentage vs. computed OPM differ >1pp |
| DQ-11 Tax rate range | 90 | tax_percentage outside [0, 60] |
| DQ-13 URL validity | 296 | Malformed / literal "Null" URLs in documents & companies |
| DQ-06 Positive sales | 1 | One row with sales ≤ 0 |
| DQ-09 Net cash check | 1 | net_cash_flow doesn't reconcile to CFO+CFI+CFF |
| DQ-12 Dividend payout cap | 5 | Payout > 200% |
| DQ-14 EPS sign consistency | 3 | EPS sign disagrees with net_profit sign |
| DQ-16 Coverage check | 3 | Company has < 5 years of history |

Zero CRITICAL findings (DQ-01, DQ-02, DQ-03, DQ-07, DQ-08) — the schema,
key uniqueness, and referential integrity are all clean.

## Notes / scope decisions

- Followed the documented `header=1` convention for the 7 core files and
  `header=0` for the 5 supplementary files.
- Loaded **all 12 source files into 12 tables**, including `market_cap`
  (the two project documents you supplied disagree on whether market_cap
  gets its own table — the original Project Execution Plan lists it as a
  supplementary dataset with its own schema, so it's included here).
- `normalize_year()` additionally handles a `2024.5` decimal-garbage case
  found in the real `balancesheet.xlsx` data (truncates to `2024-03`) and
  correctly rejects non-fiscal-year labels like `'TTM'`.
- DQ-13 (URL validity) is checked structurally (`http(s)://` prefix) rather
  than via live HTTP HEAD requests, since this environment has no outbound
  network access — swap in `requests.head()` when running with connectivity.
