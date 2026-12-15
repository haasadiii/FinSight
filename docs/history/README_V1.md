# FinSight
### Automated Financial Statement Intelligence & Audit Analytics

**Hamid Asadi** · Master's in Digital Transformation and FinTech, University of Luxembourg · Expected graduation: July 2027  
**Portfolio project 04** · Target: Junior Audit & Technology Specialist · Luxembourg financial institutions and Big Four (KPMG, PwC, Deloitte, EY)

FinSight is a Python/SQLite financial reporting analytics pipeline for US-listed issuers. It complements FundAudit (fund valuation/NAV), RegTech (risk and compliance), and AuditFlow (transaction testing) by focusing on annual financial statements, XBRL normalization and evidence-led analytical procedures.

## Quick start (no external dependencies)

Python 3.10+ and a web browser are sufficient. Extract the ZIP and open a terminal in the `FinSight/` folder. No installation, account, API key, or network is required for the supplied demonstration.

```bash
python -m finsight --mode snapshot --out outputs/rebuilt
python -m unittest discover -s tests -v
```

Open `outputs/rebuilt/dashboard.html` in a browser. The executed baseline is also included at `outputs/snapshot/dashboard.html`. The default CLI output is `outputs/rebuilt`; choose a fresh directory on subsequent runs. On Windows use `py` instead of `python` if necessary.

**Important evidence distinction:** the included snapshot contains manually transcribed reported figures from 15 authentic SEC 10-Ks (including comparative columns), not downloaded XBRL API responses or original filing files. Direct SEC API and original-document downloads were unavailable in the build environment. The live acquisition implementation and parser are supplied, but a real online execution remains to be verified on a machine with SEC access. Unit tests use explicitly labeled synthetic inputs only to test control logic; no synthetic financial observations are included in the portfolio dataset.

## Executed demonstration

Evidence cutoff: **2026-12-14**. Fiscal year means each issuer's own fiscal year ending in that calendar year, not calendar-year alignment.

| Issuer | Annual reporting periods | Fiscal year-end |
|---|---|---|
| Microsoft (MSFT) | FY2022–FY2026 | June 30 |
| Apple (AAPL) | FY2022–FY2026 | Last Saturday in September |
| Alphabet (GOOGL) | FY2021–FY2025 | December 31 |
| Amazon (AMZN) | FY2021–FY2025 | December 31 |
| Meta Platforms (META) | FY2021–FY2025 | December 31 |

- 25 issuer-years, 546 raw source observations, 15 source filings; 501 selected cells of 700 mapped cells (71.6%).
- 28 mapped metrics; 13 principal metrics have 25/25 observations, including revenue, cost of revenue, operating income, net income, assets, equity, current assets/liabilities cash, and cash-flow totals (operating/investing/financing) plus reported PP&E purchases.
- 225 procedure results: 149 PASS, 24 FLAG, 52 NOT_TESTED. These are screening outputs, not audit conclusions.
- 199 unavailable mapped cells; 1 changed comparative identified. See coverage and DQ reports. Missing values are not zero and unperformed tests are not passed.
- A later comparative may supply an earlier period. The source accession is always retained; the original-period accession is blank where not verified in the snapshot. Live mode downloads original annual filings for all selected periods.

## Live XBRL acquisition and exact cache replay

Review [SEC API documentation](https://www.sec.gov/search-filings/edgar-application-programming-interfaces), [SEC developer fair access](https://www.sec.gov/about/developer-resources), and [SEC financial statement datasets](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets). Companyfacts and submissions APIs are primary; the quarterly bulk datasets are documented but not ingested. Original 10-K HTML is acquired as evidence; the fact parser uses Companyfacts JSON, not an inline-XBRL HTML parser.

Set your actual name/organization and contact email in the User-Agent before live mode (replace the example address with your real contact; do not commit it).

```bash
# macOS/Linux
export SEC_USER_AGENT='Hamid Asadi hamid@example.com'
python -m finsight --mode live --as-of 2026-12-14 --years 5 --cache cache/sec_20261214 --out outputs/live_20261214
# No network needed after a successful complete cache capture
python -m finsight --mode cache --as-of 2026-12-14 --years 5 --cache cache/sec_20261214 --out outputs/replay_20261214
```

```powershell
# Windows PowerShell
$env:SEC_USER_AGENT = 'Hamid Asadi hamid@example.com'
python -m finsight --mode live --as-of 2026-12-14 --years 5 --cache cache/sec_20261214 --out outputs/live_20261214
```

The client makes sequential requests with at least 0.55 seconds between starts (below SEC's published 10 requests/second limit), uses a declared contact, caches and verifies SHA-256, applies retry/backoff for temporary failures, and stops on access denial. It never substitutes invented API data. Use a new cache directory to retrieve a fresh version; an existing cache represents its capture date, not guaranteed current data. Do not run multiple parallel clients against the SEC. If the run fails, no completed output directory is published; cached successful requests may remain. `--tickers MSFT AAPL` limits scope; `--policy original` requires a known original-period accession and may reduce coverage, especially in snapshot mode. `--as-of` is an inclusive filing-date cutoff, not a reconstruction of historical API state.

## Architecture

```mermaid
flowchart LR
  S[SEC submissions + Companyfacts] --> C[Rate-limited evidence cache]
  O[Original 10-K HTML] --> C
  C --> R[Raw mapped XBRL observations]
  M[Transcribed 10-K snapshot] --> R
  R --> V[Exact fiscal periods / unit / filing gates]
  V --> P[Deduplication + comparative conflict review]
  P --> F[Standardized facts and NULLs]
  P --> L[Transformation log + DQ issues]
  F --> A[Financial ratios + analytical procedures]
  F --> D[(SQLite)]
  L --> D
  A --> D
  D --> H[CSV / dashboard / workpaper / manifest]
```

| Path | Purpose |
|---|---|
| `finsight/sec.py` | Rate-limited SEC access, validated cache and submissions discovery |
| `finsight/pipeline.py` | Fiscal periods, source ingestion, selection, raw lineage, quality issues |
| `data/taxonomy.json` | 28 US GAAP mapping rules, expected unit and duration/instant kind |
| `data/snapshot_*.csv` | Genuine source-linked offline transcription and filing/period metadata |
| `data/thresholds.json` | Editable illustrative audit thresholds |
| `finsight/analytics.py` | Ratios, prior-year analytics and evidence-linked procedures |
| `finsight/storage.py` | CSV/SQLite tables, constraints and evidence views |
| `finsight/report.py` | Standalone interactive browser dashboard and workpaper summary |
| `finsight/__main__.py` | CLI orchestration, run metadata, atomic publish and checksums |
| `outputs/snapshot/` | Executed result, SQLite, raw and selected facts, logs, dashboard |
| `tests/` | Regression, synthetic control tests and deterministic rebuild |
| `sql/analysis.sql` | Interview-ready SQL queries for lineage and exception review |
| `docs/` | Methodology, controls, interpretation, limitations |
| `.github/workflows/ci.yml` | Offline automated test job |

## What the outputs demonstrate

- Income statement: revenue, cost of revenue, independently reported gross profit where present, operating income, net income, pretax income, taxes, R&D and additional mapped metrics.
- Balance sheet: reported assets/equity/liabilities where available, liquidity balances, cash, receivables, inventory, PPE, noncurrent debt.
- Cash flow: operating, investing, financing flows, reported purchase line, and mapped D&A, SBC, dividends and repurchases.
- Horizontal analysis, gross/operating/net margin, current ratio, liabilities/assets, ROA/ROE on average balances, operating cash conversion, accruals, PP&E purchase intensity, FCF proxy.
- Nine audit procedures per period; evidence IDs, reviewer status, notes, thresholds, explicit exceptions and missing-data worklist.

The snapshot covers a subset of the taxonomy, not every line in every annual statement. The `coverage.csv` makes this visible; live mode attempts all mapped concepts, with conservative nulls when unavailable. See [methodology](docs/methodology.md) and [audit procedures](docs/audit_workpaper.md).

## SQL walkthrough

Use the SQLite CLI if installed: `sqlite3 outputs/snapshot/finsight.sqlite` then `.read sql/analysis.sql`. Alternatively Python's built-in `sqlite3` is sufficient:

```python
import sqlite3
with sqlite3.connect('outputs/snapshot/finsight.sqlite') as db:
    for row in db.execute('SELECT ticker, fiscal_year, procedure, observed, threshold FROM v_audit_flags ORDER BY ticker, fiscal_year'):
        print(row)
```

## Professional positioning

Describe this project in interviews as an **executed offline financial-reporting analytics prototype with a live SEC XBRL ingestion implementation**. Be explicit that online acquisition has not been validated in this build environment. Demonstrate the evidence explorer, comparative exception and a SQL lineage query. The work is a portfolio demonstration and not an audit performed under professional standards, a valuation opinion, or an endorsement by any listed employer.
