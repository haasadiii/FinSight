# Changelog

## 4.1.0 (2026-12-15): repository restructure

No financial result changed. Before the restructure, a regression harness captured every output of every entry point: the current pipeline with four configurations including the upload path, the legacy V1–V3 runners, the web app run, the scenario API and the dashboard. All 120 output files are identical afterwards.

- Modules are named by purpose: `engine`, `sources`, `facts`, `analytics`, `ratios`, `reconciliation`, `scenarios`, `sec_client`, `pdf_report`. Earlier runners moved to `finsight/legacy/`. `python -m finsight` now runs the current pipeline.
- Added a reduced SEC test fixture (`tests/fixtures/sec_reduced`). The 17 integration tests that were skipped without the original data now run in CI. A new test reproduces all 12 published result tables line for line.
- Code is formatted and linted with ruff. CI checks lint, formatting and tests on Python 3.10 and 3.12.
- Validation failures in the evidence database now raise `ValidationError` instead of using `assert`, so the checks also run under `python -O`.
- Added GitHub Pages deployment of the dashboard, `pyproject.toml` and a rewritten README.
- Published outputs moved from `outputs/v4` to `outputs/latest`. The manual 10-K baseline moved from `outputs/v2` to `data/manual_baseline`.
- Earlier READMEs, logs, validation records and superseded scripts moved to `docs/history/`. Superseded V2/V3 deliverables and Power BI folders were removed; they remain in the git history.

## 4.0.0: professional application

- Reproduced V3 from the same ten SEC inputs; nine baseline CSVs byte-identical.
- Configurable local processing (cutoff, years, policy, companies), CIK-based uploads and an SEC refresh entry point. The V3 taxonomy remains authoritative.
- Loopback browser application and standalone offline dashboard: financial views, evidence drill-down, comparisons, audit and data quality, hypothetical scenarios, saved runs, reviewer history, attachments and optional reports.
- Ten additional ratios, a prior-years-only robust OCF anomaly screen, a scenario example, normalized SQL evidence bridges and independent SQL calculations. All 15 procedures and outcomes preserved.
- 50 tests, offline browser DOM checks and screenshots, a fresh-process benchmark, extended Excel working papers, Power BI import assets and PDF reports.

## 3.0.0

- Local ingestion of ten SEC JSON files with CIK and hash verification, plus seven verified SEC index metadata records.
- 39 metrics, exact-period reconciliation against the V2 manual baseline, 768 selected values, 32 tests.
- Rebuilt all 15 procedures, Excel, PDF, dashboard, SQLite and Power BI assets.

## 2.0.0 (2026-12-14)

Local Companyfacts/Submissions ingestion, evidence additions, strict alias comparison, six new procedures, Excel, Power BI and PDF deliverables, expanded tests and a benchmark.

## 1.0.0

Offline snapshot of 28 metrics, nine audit procedures and an SEC live/cache client.
