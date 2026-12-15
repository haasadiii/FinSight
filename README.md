# FinSight: evidence-linked audit analytics on SEC XBRL data

[![CI](https://github.com/haasadiii/FinSight/actions/workflows/ci.yml/badge.svg)](https://github.com/haasadiii/FinSight/actions/workflows/ci.yml)
[![Live demo](https://img.shields.io/badge/live%20demo-dashboard-1a7f7a)](https://haasadiii.github.io/FinSight/)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab)
![No dependencies](https://img.shields.io/badge/core%20dependencies-none-success)
[![License: MIT](https://img.shields.io/badge/license-MIT-lightgrey)](LICENSE)

FinSight turns the SEC XBRL filings of five large US companies into standardized financial statements, ratios and 15 analytical audit procedures. **Every number can be traced to the filing, XBRL tag and JSON position it came from.** When the evidence is missing or ambiguous, the value is left blank and the reason is recorded. Nothing is guessed.

**[▶ Open the live dashboard](https://haasadiii.github.io/FinSight/)**. It runs in the browser with nothing to install.

![FinSight dashboard: Microsoft FY2026 overview](docs/screenshots/01_offline_overview.png)

## Why I built it

Financial data taken from XBRL goes wrong in quiet ways. A fiscal-year label can point at the wrong period. A comparative figure can be restated in a later filing. Two tags that look alike can have different scope, for example debt with and without leases. In audit work those mistakes matter more than speed. FinSight follows the rule an auditor would: **use only evidence that fits exactly, and show where every number came from.**

## What it does

- **Ingests** SEC Companyfacts and Submissions JSON for MSFT, AAPL, GOOGL, AMZN and META, and hashes every source file (SHA-256).
- **Builds exact fiscal periods**, including 53-week years. It selects one reported value per metric and period, and **quarantines** changed or conflicting comparatives instead of picking one.
- **Runs 15 analytical audit procedures**: balance-sheet and gross-profit checks, a cash-flow reconciliation, leverage, tax-rate, trend, accrual and peer screens. Each result is `PASS`, `FLAG` or `NOT_TESTED`.
- **Reconciles** the XBRL values with an independent manual extraction from the 10-K statements, and explains every difference.
- **Adds** 10 more ratios, a robust anomaly screen (modified Z-score on operating cash flow margin) and a hypothetical scenario model.
- **Outputs** CSVs, a SQLite evidence database with lineage views, an offline HTML dashboard, Excel working papers, Power BI assets and PDF reports.
- **Includes a local web app** for re-running with other cutoffs, companies or selection policies, and for recording reviewer notes and evidence attachments.

## Results at a glance

Evidence cutoff 14 December 2026, five fiscal years per company:

| | |
|---|---|
| Companies / annual periods | 5 / 25 |
| Raw XBRL observations retained | 27,003 |
| Financial cells (39 metrics) | 975: **768 reported**, 207 left blank on purpose (missing or quarantined) |
| Audit procedure results | 375: **244 PASS · 43 FLAG · 88 NOT_TESTED** |
| Reconciliation with the manual 10-K extraction | 561 exact matches, 2 differences explained, 20 scope cases documented |

What the evidence shows:

- **Microsoft FY2026: cash flow reconciles exactly.** Operating 182,935 − investing 139,500 − financing 52,546 − FX 196 = −9,307, the reported change in cash (USD m). All five figures come from one filing.
- **Amazon 2024: flagged for review.** Operating cash flow margin was 18.2% against a prior median of 9.9%, a modified Z-score of 7.3. This is a screening signal for follow-up, not a conclusion.
- **Meta capex 2021–2023: different values in later filings.** These values are marked as changed comparatives for review, not assumed to be restatements. Trend tests over them are suppressed instead of comparing two different bases.
- **Alphabet 2023 noncurrent debt: two scopes kept apart.** The manual extraction (USD 13.25bn) matches a debt-*including*-leases tag. The XBRL debt line is USD 11.87bn. The two are reported side by side and not silently remapped.

## Design principles

| Principle | In practice |
|---|---|
| Blank is not zero | Missing inputs give `NOT_TESTED`. Nothing is imputed. |
| Exact periods, not labels | Annual values must match exact start and end dates. Fiscal-year labels are not trusted. |
| Scope is never coerced | Capex and productive-asset purchases, or debt with and without leases, stay separate metrics. |
| Point-in-time | A cutoff never uses a fact filed after it. |
| Independent cross-checks | Every run recomputes balance residuals, margins and two ratios in SQL and compares them with Python. |
| Honest outcomes | `PASS` is not assurance, `FLAG` is not a finding of misstatement, and `NOT_TESTED` is not `PASS`. |

## Quick start

Requires Python 3.10+. The core pipeline, web app and dashboard use only the standard library.

```bash
git clone https://github.com/haasadiii/FinSight.git
cd FinSight

# Local web app at http://127.0.0.1:8501 (runs on the SEC test data in the repo)
python -m finsight.app --source tests/fixtures/sec_reduced
```

Command-line pipeline:

```bash
python -m finsight --source tests/fixtures/sec_reduced --out outputs/demo_run

# Other cutoffs, companies or policies, e.g. Apple as first reported, one year:
python -m finsight --source tests/fixtures/sec_reduced --out outputs/apple_2025 \
    --tickers AAPL --as-of 2025-12-31 --years 1 --policy original
```

Each run writes a new folder with CSVs, `finsight.sqlite`, `dashboard.html` and a `run_manifest.json` that holds hashes of every input and output. For PDF issuer reports, run `pip install -r requirements-reporting.txt`.

## Testing and quality

- **51 tests**, run in CI on Python 3.10 and 3.12, plus `ruff` lint and format checks.
- **End-to-end reproduction in CI.** The full pipeline runs on a reduced copy of the SEC data, and the tests check that all **12 published result tables are reproduced line for line**. See [`tests/fixtures/README.md`](tests/fixtures/README.md).
- Security tests for the web app cover CSRF tokens, cross-origin requests, path traversal and SQL injection attempts.

```bash
python -m unittest discover -s tests -v
```

## Data

- **Source:** SEC EDGAR XBRL APIs (Companyfacts and Submissions). See [`DATA_LICENSE.md`](DATA_LICENSE.md).
- **Original files:** the ten source JSON files (about 20 MB) are not stored in the repo. Their URLs are in [`data/sec_download_urls.csv`](data/sec_download_urls.csv). `python scripts/restore_sec_sources.py <files>` puts them in `sources/sec/` and checks them against the recorded SHA-256 hashes.
- **Refresh from the SEC:** set `SEC_USER_AGENT="Your Name you@example.com"`, then run `python -m finsight --refresh --source sources/new_capture --out outputs/new_capture`. The client is rate-limited, cached and retries on errors. It has not yet been tested end to end against the live API.

## Repository layout

```
finsight/              the pipeline package
  engine.py            end-to-end run; entry point for `python -m finsight`
  sources.py           loading, upload checks and refresh of SEC JSON
  facts.py             fiscal periods and conservative fact selection
  analytics.py         the 15 analytical audit procedures
  ratios.py            additional ratios and the anomaly screen
  reconciliation.py    XBRL vs. manual 10-K baseline
  scenarios.py         hypothetical scenario model
  app.py               local web app (standard-library HTTP server)
  web/index.html       dashboard template
  legacy/              earlier V1–V3 runners, kept for reproducibility
data/                  taxonomy mapping, thresholds, manual 10-K baseline
outputs/latest/        published results: CSVs, evidence model, dashboard
deliverables/          PDF reports and Excel working papers
powerbi/               Power BI datasets, Power Query (M) and DAX measures
sql/                   lineage and reconciliation queries
tests/                 unit, integration and app tests; SEC test fixture
docs/                  methodology and procedures; docs/history holds earlier versions
```

## Documentation

- [Methodology and data contract](docs/methodology.md)
- [Audit procedure register](docs/audit_procedures.md) and [review guide](docs/audit_review_guide.md)
- [Financial ratio methodology](docs/financial_ratio_methodology.md) · [Scenario model](docs/scenario_methodology.md)
- [XBRL tag mapping](docs/xbrl_mapping.csv) · [Data provenance](docs/data_provenance.md) · [Security review](docs/security.md)
- [Known limitations](KNOWN_LIMITATIONS.md) · [Changelog](CHANGELOG.md)

## Scope and limitations

This is a portfolio project, not an audit engagement, investment advice or a certified production system. Thresholds are illustrative screens, not engagement materiality. Five companies are not a representative sample. The web app is built for one local user and must not be exposed to a network. More detail is in [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## About

**Hamid Asadi**, Master's in Digital Transformation and FinTech, University of Luxembourg (expected July 2027). I built this independent portfolio project for audit and technology roles, with AI coding assistance. The methodology and design decisions are documented in [`docs/`](docs/).

Code under the [MIT License](LICENSE). Source data remains subject to its own terms ([`DATA_LICENSE.md`](DATA_LICENSE.md)).
