# FinSight V4 Professional
**Financial statement intelligence, XBRL engineering & automated audit analytics**

Hamid Asadi | Master's in Digital Transformation and FinTech, University of Luxembourg (expected July 2027). Independent AI-assisted technical portfolio project for Junior Audit & Technology Specialist roles. Not a formal audit engagement, investment advisory service or certified production system.

## Start in one command

Requires Python 3.10+; core ingestion, SQLite, HTTP application and offline dashboard use only the standard library.

```bash
python -m finsight.app
```

Open **http://127.0.0.1:8501/** in your browser. The app binds only to loopback. `Ctrl+C` stops it. If port is occupied use `--port 8502`. On Windows use `py -m finsight.app` if Python is installed via the launcher. No external deployment or payment is required.

The standalone recruiter demonstration is `outputs/v4/dashboard.html`: open directly in a modern browser, no server or CDN. The thin GitHub release includes this HTML, a compact evidence model and the prebuilt Excel workbook. For interactive ingestion/review persistence, use the Python app instead.

![Actual offline dashboard rendering](docs/screenshots/01_offline_overview.png)

## Verified baseline and V4 additions

All ten user-provided SEC JSON files were hashed against the original uploads and V3 manifest. V3 was reproduced before any upgrade: 5 issuers, 25 exact annual periods, 27,003 retained mapped observations, 768/975 reported values, 375 analytical results (244 PASS / 43 FLAG / 88 NOT_TESTED) and 32 tests. V4 independently rebuilt the same result and **nine key financial/evidence CSVs are byte-identical**. No change in taxonomy scope or false coverage gain. V4 adds 250 advanced ratio rows (186 calculated / 64 not tested), 25 historical anomaly-screen rows (9 within screen / 1 review / 15 not tested), 3 hypothetical scenario examples, normalized evidence bridges and an interactive application. Full test suite: 50 passed. See the measured logs in `docs/`.

## Demonstration workflow
1. Select an issuer and fiscal end. Overview provides USD billions, margins, coverage and trends.
2. Statements: click Evidence for original value, unit, XBRL tag, exact SEC JSON pointer, accession, source hash and selection decision.
3. Ratios: reported inputs and formulas; unavailable inputs remain blank. Peers: choose metric, compare fiscal-year labels with exact dates visible. PEER-01 uses exact ends and duration tolerance, not this descriptive grouping.
4. Audit: open a procedure to inspect its observed value, threshold, rationale and source facts. In the server app enter a reviewer, notes, status, resolution rationale and optional attachment; append-only app history is stored in a separate SQLite database under `local_state/` (not the SEC evidence database). Resolve only with rationale. Evidence JSON packs can be downloaded; reviewer attachment bytes are separately downloadable with a recorded hash.
5. Scenarios: change hypothetical revenue growth, margins, capex, incremental working capital, debt and rate; compare downside/base/upside. Export current view CSV. Scenario outputs are not actuals or forecasts.
6. Run & export: select cutoff, years 1–5, latest/original policy and issuer scope. Re-run local SEC inputs, upload complete issuer JSON pairs, or refresh from SEC if configured. Saved runs can be reloaded. Export the prebuilt baseline workbook; fresh workbook generation uses optional `artifact_tool`. Generate a selected issuer PDF using optional ReportLab. Browser Print is available for any current workspace.

## Run genuine local ingestion

Complete release includes the original ten JSON files in `sources/sec/` with their original SHA-256 manifest. Original V3 archive is recoverable under `baseline/` in the complete release. The application stores each new run separately (never overwrites the baseline).

```bash
python -m finsight.v4 --source sources/sec --out outputs/rebuilt_v4
python -m unittest discover -s tests -v
```

A different supported period/issuer configuration:

```bash
python -m finsight.v4 --source sources/sec --out outputs/apple_original_2025 --tickers AAPL --as-of 2025-12-31 --years 1 --policy original
```

Periods require one preceding annual end; if the supplied Submissions history is insufficient, supply the relevant SEC historical archive JSON and update the SHA-256 manifest. A cutoff never selects a fact filed after that date. Raw evidence retains rejected historical/future candidates for lineage; the compact UI model includes only cutoff-eligible evidence. Historical trend screens use the selected cutoff's reported vintage, not a series of point-in-time portfolio backtests.

For the thin release, restore the original 10 files (e.g. original downloads with renamed filenames):

```bash
python scripts/restore_sec_sources.py /path/to/your/downloads/*.json
```

Use a new directory for changed/new data, not the original baseline:

```bash
python scripts/restore_sec_sources.py /path/to/new/*.json --new-data --dest sources/refreshed
python -m finsight.app --source sources/refreshed
```

Alternatively upload 2–10 main JSON files (both types for each issuer) directly in the app. It classifies by CIK and JSON structure; input names are ignored, original bytes retained, sizes capped at 12 MiB/file and 40 MiB decoded total. The upload UI processes the uploaded issuer set. The CLI also supports official paginated submissions files when placed in the submissions folder and hashed in the manifest.

## SEC refresh (network-dependent, not live-verified)

Set `SEC_USER_AGENT` to your own name/organization and a real contact email. Example (replace with your real contact, do not commit it):

```bash
export SEC_USER_AGENT='Your Name your-real-contact@example.com'
python -m finsight.v4 --refresh --source sources/new_capture --cache cache/sec_v4 --out outputs/new_capture
```

PowerShell: `$env:SEC_USER_AGENT='Your Name your-real-contact@example.com'`. The existing SEC client handles sequential rate limiting (~0.55 s between request starts), retries/backoff and SHA-256 cache checks; archive names are validated. Use a fresh cache when intentionally refreshing data; a cache is a reproducible snapshot, not an always-live feed. A DNS probe in the execution environment failed (`docs/v4_live_probe.txt`); no actual HTTP acquisition is claimed. The app requires contact configuration before refresh. No synthetic data or silent fallback is used. See SEC docs: https://www.sec.gov/search-filings/edgar-application-programming-interfaces and https://www.sec.gov/about/developer-resources.

## Optional exports & QA tools
- Prebuilt reports and Excel in `deliverables/` work without Python dependencies. `pip install -r requirements-reporting.txt` enables selected-issuer PDF export (ReportLab). `scripts/build_workpapers_v4.py` uses the artifact_tool calculation engine; artifact_tool was available in the authoring runtime, and fresh Apple working papers were generated/checked. This engine may not be publicly installable on every machine. Without it, use the prebuilt workbook and CSV export; fresh XLSX generation reports the missing dependency rather than fabricating a file. Microsoft Excel Desktop not executed.
- `python scripts/build_powerbi_v4.py outputs/v4` regenerates import CSVs and M scripts from a full run. See `powerbi_v4/README.md` for DAX, relationships and acceptance checks. No native PBIX or Power BI Desktop execution claimed.
- `python scripts/benchmark_v4.py` runs three fresh subprocesses each (V3/V4). Browser QA scripts use optional Playwright and Chromium. In this environment navigation to both local HTTP and file:// was blocked; six offline DOM checks and screenshots used actual HTML loaded via `set_content`. Local HTTP APIs were independently tested by Python, including ingestion, review/attachments, scenario, workbook download, PDF generation and saved runs. No actual full browser-server interaction is claimed.

## Repository map
```
finsight/              legacy V1–V3 engine plus v4.py, app.py, v4_reporting.py, web/index.html
sources/sec/           original JSON + hashes (raw omitted from thin release)
data/                  taxonomy, thresholds, verified historical filing metadata
outputs/v3/            preserved V3 baseline; full version has original raw/SQL
outputs/v4/            V4 CSVs, SQLite, demo.json, dashboard, run manifest
powerbi_v4/            CSVs, typed Power Query M, DAX, model instructions
scripts/               restore, benchmark, workbook, reports, Power BI, browser QA
tests/                 legacy, genuine-data, security and application tests
docs/                  test logs, methodology, source verification, screenshots, career learning
sql/                   parameterized lineage and independent SQL reconciliations
baseline/              original V3 archive and hash (full release only)
```

![Architecture](docs/architecture.svg)

## Accounting and security boundaries

US GAAP Companyfacts tags cover consolidated reported concepts; issuer extensions/dimensions may be missing, and some values cannot be mapped without accounting judgment. Preserve exact fiscal dates, units and concepts. Never derive missing reported liabilities, assume missing FX zero, conflate productive-asset purchases with narrow PP&E, or equate debt including leases with debt excluding leases. Comparative changes are indicators, not formal restatements. The 15 thresholds are illustrative analytical screens, not engagement materiality. Ratios are screening measures; a PASS does not constitute audit assurance, a FLAG does not prove wrongdoing, and NOT_TESTED does not mean PASS. Historical anomaly samples are very small and exploratory; no ML training or Beneish/Altman score is claimed.

Loopback app is single-user/single-process. It uses bounded uploads, canonical paths, parameterized review queries, per-process anti-CSRF token, same-origin/Host checks, escaped HTML and attachment hashes. It is not authenticated, hardened for public deployment, tamper-proof or malware-scanning. See `KNOWN_LIMITATIONS.md` and `docs/security_v4.md`. Do not deploy publicly or upload confidential data. Code under MIT; original SEC/issuer data is governed by its source terms, see `DATA_LICENSE.md`.

## Further reading
`docs/financial_ratio_methodology.md`, `docs/audit_procedures_v4.md`, `docs/xbrl_mapping_v4.csv`, `docs/v4_comparison.md`, `docs/scenario_methodology.md`, `docs/test_report_v4.md`, `PROGRESS.md`. Earlier version documentation remains `README_V1.md`, `README_V2.md`, `README_V3.md`.
