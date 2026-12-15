# FinSight V4 | Test and performance report

## Executed verification

- V3 ZIP digest matched its supplied checksum; all ten original source bytes matched both the V3 SHA-256 manifest and the current conversation uploads. V3 local baseline rebuilt with 27,003 raw mapped observations, 768 selected values and 375 outcomes (244 PASS, 43 FLAG, 88 NOT_TESTED). Original suite: 32/32 passed, 4.348 seconds (`test_execution_v3_reproduced.txt`).
- V4 genuine full dataset re-run: nine key CSVs byte-identical to V3 (periods, raw, selected, audit, analytics, transformations, DQ, coverage, V2/V3 comparison). Baseline hashes are preserved in `v3_baseline_hashes.json`. All previous and new tests passed: **50 run, 50 passed, 0 failed, 0 skipped** in the complete run; exact execution log in `test_execution_v4.txt`. Tests include actual selected-source pointers, annual date/cutoff, original policy, genuine upload pair, independently calculated values, SQLite keys, review/attachments, CSRF/SQL/path inputs, saved runs, baseline XLSX download and generated issuer PDF. Code/statement coverage percentage was not measured.
- SQL: `PRAGMA integrity_check=ok`, zero FK violations; 1,055 audit evidence links, 493 advanced ratio links, 150 anomaly links and ten source manifest rows. Every raw source URL/hash joins; independent balance residual and margin calculations compared against Python, plus eligible OCF margin and working capital.
- Excel (artifact_tool): 400 inherited comparisons: 312 numerical matches and 88 intentionally blank. 250 additional ratio rows: 186 numerical matches and 64 intentionally blank. 975 statement cells verified (including missing), 21 scenario cells matched, 2,789 formulas in OOXML, zero cached error cells, ZIP integrity pass. Fresh one-issuer Apple FY2026 workbook from application service: 33 selected reported values; 16 procedure/operating-margin comparisons (8 numerical, 8 blank), 10 advanced rows (7 numerical, 3 blank), 39 statement cells and 21 scenario cells matched; no discrepancies. This validates arithmetic, not independent eligibility or reviewer judgment. Excel Desktop not executed; artifact_tool warm-up emitted an internal warning, but export and all arithmetic/ZIP checks succeeded.
- Browser: six actual offline Chromium DOM checks passed using HTML `set_content`; issuer/period filter, financial evidence drill-down, audit evidence, 10% scenario arithmetic, peer metric selection and CSV serialization. Four actual screenshots in `screenshots/`. Normal local HTTP and file navigation were blocked by browser policy; full browser-server interaction and browser download transport remain blocked. Python HTTP tests independently exercised server and download responses.
- Power BI: Python dataset primary keys, period keys and evidence foreign keys verified. No Desktop execution or PBIX; M/DAX scripts remain implementation assets.

## Measured benchmark
Three alternating fresh subprocess runs each; Python 3.13.5, Linux x86_64. Filesystem caches not cleared. Scope: local SEC JSON through extraction, selection, analytics, CSV, SQLite, HTML and manifest. V4 also writes extra ratios, compact data and normalized SQL bridges. No network, workbook/PDF or browser startup.

| Version | Samples (seconds) | Median | Min | Max |
|---|---|---:|---:|---:|
| V3 | 4.258, 3.587, 3.983 | 3.983 | 3.587 | 4.258 |
| V4 | 3.920, 4.037, 4.082 | 4.037 | 3.920 | 4.082 |

V4 and V3 are similar in this tiny benchmark, not a performance improvement claim. Raw times: `benchmark_v4.json`. Run `python scripts/benchmark_v4.py` to repeat on the complete dataset. A separate single V4 run recorded internal processing wall time (not the same scope as fresh subprocess): see `outputs/v4/run_manifest.json`.

## Blocked / not executed
SEC live HTTP (DNS probe failed; no network response fabricated), Power BI Desktop/M/DAX, Microsoft Excel Desktop, normal browser navigation/file-download transport and public deployment. No formal independent human QA, penetration test or code coverage percentage. Optional QA scripts included. In thin release, genuine-source tests explicitly skip until all originals restored; application demo still works and reports its static basis.

## Clean lightweight checkout
Executed `python -m unittest discover -s tests -v` in a separately extracted lightweight archive: 50 discovered, 33 passed, 17 skipped because raw SEC sources were absent, zero failures (1.607 seconds). See `test_execution_thin_v4.txt`. Git ignore rules were checked in an initialized clean checkout; the standalone V4 and V3 dashboards are not ignored. The source restoration command was separately exercised using the ten original uploads.
