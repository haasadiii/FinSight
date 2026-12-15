# FinSight V3 versus V4 Professional

V3 is the recoverable financial engine baseline, not a disposable prototype. Original ZIP digest `247f901d500275d2d1d439cfd7e5a593dbabf952cb660e41ad9f0a2e6b67fea9`; ten original source hashes matched. V4 reuses the V3 mapping and legacy analytics, preserves the underlying V2 reconciliation, and independently executes local mode. Nine core outputs are byte-identical. Additional analyses are explicitly derived or hypothetical, not added reported values.

| Measure | V3 | V4 |
|---|---:|---:|
| Companies / annual periods | 5 / 25 | 5 / 25 |
| Retained mapped XBRL observations | 27,003 | 27,003 |
| Mapped financial metrics | 39 | 39 |
| Reported cells / mapped cells | 768 / 975 | 768 / 975 |
| Coverage | 78.77% | 78.77% |
| Missing/quarantined cells | 207 | 207 |
| Analytical procedures / results | 15 / 375 | 15 / 375 |
| PASS / FLAG / NOT_TESTED | 244 / 43 / 88 | 244 / 43 / 88 |
| Changed-comparative issues | 7 | 7 |
| Additional evidence-linked ratio rows | — | 250 (186 calculated) |
| Exploratory historical OCF screen | — | 25 rows (10 screened; 1 review) |
| Hypothetical scenario rows | — | 3 default example; interactive custom |
| Normalized audit / ratio / anomaly evidence links | — | 1055 / 493 / 150 |
| Software tests executed and passed | 32 | 50 |
| Formula comparison rows (procedure + advanced ratio) | 400 | 650 |
| Other formula validation | — | 975 statement + 21 scenario cells |
| Fresh subprocess median (3 runs each in V4 benchmark) | 3.983s | 4.037s |
| Application | Offline HTML | Local Python HTTP app + offline interactive HTML |
| Review history | Static reviewer fields | Separate append-only SQLite event log + attachment hashes |
| Power BI | V3 import files | V4 extended CSV/M/DAX + normalized bridges; not Desktop-tested |
| Genuine local SEC acquisition | Executed | Reproduced; upload and configurable cutoff executed |
| Live SEC HTTP | Unverified | Still unverified (DNS blocked); refresh entrypoint |

## Why coverage and flags did not change
No unsupported taxonomy aliases were introduced to raise coverage. The 39 mapped metrics and all 15 procedures are preserved. V3's 561/563 exact matches to overlapping V2 values, two unequal values and 20 V2-only scope differences remain unchanged. Alphabet FY2023 debt and Meta FY2022 capex remain documented accounting-basis/changed-comparative issues; no formal restatement claim. The previous 92-value source verification register remains available. New calculated ratios do not overwrite reported facts; scenario projections are labeled hypothetical. The additional historical OCF screen flagged a review on Amazon FY2024, not a financial misstatement or a 44th audit flag; only 3 prior eligible observations support that score. See ratio and anomaly registers.

## New application and data controls
- Five supported issuers, exact annual windows and latest/original policy. Uploaded complete pairs classified by CIK and hashed; path/size/structure/duplicate checks. Saved runs under new directories; reviewer events separate from source evidence.
- Financial statement views, trends, peer metric selection, audit evidence drill-down, data quality, annual filing history, scenario calculator, CSV/evidence downloads, optional PDF and XLSX. Offline HTML displays executed outputs and local scenario formula. Local server APIs were tested; normal browser navigation blocked, so no complete browser-server interaction claim.
- Additive SQL normalized audit/ratio/anomaly bridges and independent SQL/Python check. Additional reporting and career guide. No unnecessary DuckDB/FastAPI/Docker given existing standard-library application.

## Remaining validation
Genuine local pipeline and complete test suite verified. Live SEC HTTP, normal browser navigation/download, Power BI Desktop and Excel Desktop remain unverified. Optional artifact_tool required for newly generated XLSX; prebuilt workbook and CSV work without it. Review history is not tamper-proof; local app not authenticated/public-ready. No new external 10-K source-check sample or financial assurance engagement. See `KNOWN_LIMITATIONS.md` and `docs/test_report_v4.md`.
