# FinSight V3.0 | Genuine XBRL reconciliation

Author: Hamid Asadi, University of Luxembourg. Evidence cutoff: 2026-12-14 (same as V2). The ten original uploaded files are byte-preserved under `sources/sec`, normalized by CIK and JSON structure; `upload_manifest.json` maps filenames and `sha256.json` verifies local integrity. Download timestamps are unknown. No direct HTTPS acquisition is claimed. The hashes establish integrity of the supplied bytes, not independent authentication at download time.

## Executed comparison

| Metric | V2 snapshot | V3 local XBRL |
|---|---:|---:|
| Companies / annual periods | 5 / 25 | 5 / 25 |
| Raw mapped observations (includes historical and rejected observations in V3) | 628 | 27,003 |
| Original 28 metrics | 556/700 | 613/700 |
| Comparable 32 metrics | 583/800 (72.875%) | 659/800 (82.375%) |
| All mapped cells | 583/800 | 768/975 (78.77%) |
| Mapped metrics | 32 | 39 |
| Audit procedures / outcomes | 15 / 375 | 15 / 375 |
| Pass / flag / not tested | 228 / 44 / 103 | 244 / 43 / 88 |
| Cash flow checks passed | 11 | 20 |
| Tests passed | 22 | 32 |
| Formula comparison rows | 200 | 400 |
| 10-K source sample reconciled | 92 historical checks | 92/92 exact selected and same-filing XBRL matches |

## Reconciliation of 800 like-for-like cells

561 exact normalized matches, 96 new reported XBRL cells, 20 V2-only cells (each has an equal eligible value under a distinct-scope tag), two unequal overlapping cells, 121 missing in both. Net comparable increase: 76 cells. 563 overlapping populated cells; 561/563 exact matches (99.64%). The seven new separate concepts add 109 values out of 175 possible cells. No V2 manual observation supplies V3 financial values.

### Two unequal shared cells

- Alphabet FY2023 noncurrent debt: V2 $13.253bn; V3 $11.870bn (`LongTermDebtNoncurrent`, FY2024 filing). The original FY2023 filing reports $13.253bn under `LongTermDebtAndCapitalLeaseObligations`; FY2024 comparative uses $11.870bn under both tags. Scope and changed comparative are documented; the separate combined debt/lease metric retains both source observations. Difference -$1.383bn is not a confirmed restatement or misstatement. Source: https://www.sec.gov/Archives/edgar/data/1652044/000165204424000022/goog-20231231.htm and https://www.sec.gov/Archives/edgar/data/1652044/000165204425000014/goog-20241231.htm.
- Meta FY2022 PP&E cash purchases: $31.431bn in FY2022 and FY2023 filings; $31.186bn in FY2024 comparative for the same tag. V3 latest policy selects $31.186bn; V2 $31.431bn is supported by its supplying filing. Difference -$245m. Affected growth tests are suppressed. Presentation/recast cause requires filing-note review; no confirmed restatement claim. Source: https://www.sec.gov/Archives/edgar/data/1326801/000132680123000013/meta-20221231.htm and https://www.sec.gov/Archives/edgar/data/1326801/000132680125000017/meta-20241231.htm.

### Twenty V2-only cells (not data loss)

Five Amazon PP&E purchase-line values are tagged as broader productive-asset purchases; two older Alphabet debt cells are debt plus finance leases; one Alphabet PP&E cell includes finance lease ROU assets; twelve Microsoft/Alphabet cash-only cells use restricted-cash scope tags. Exact-value alternatives and IDs appear in `outputs/v3/v2_v3_comparison.csv`. These are not treated as identical accounting concepts. Amazon liabilities remain NULL where the independently reported tag is unavailable (not derived from assets less equity). No fabricated zero, assumed FX, or inferred tax amounts.

## Metadata and accounting controls

Three issuers had sufficient recent submission history. Alphabet and Meta required older SEC filing details: seven individual index records were checked externally and recorded in `data/verified_filing_indexes_v3.csv` with URLs and source basis. The original submissions JSON is unchanged. Archive JSON endpoints were inaccessible through web retrieval. Download `https://data.sec.gov/submissions/CIK0001652044-submissions-001.json` and `https://data.sec.gov/submissions/CIK0001326801-submissions-001.json` if full archived submissions provenance is desired; V3 can ingest them when present (update SHA-256 manifest for newly added files). All 25 annual periods were aligned exactly, including Apple's 371-day FY2023. Only 10-K/10-K/A facts with matched accession, filed date, exact start/end and correct unit are selected. Historical unverified observations remain in raw evidence but are rejected for selection. Seven changed-comparative issues remain review indicators. The two added cash scope aliases are explicit: restricted-cash change including FX, and FX including disposal/discontinued operations. Same accession is required for CFS reconciliation; broad FX scope is disclosed, no missing FX is assumed zero. Extra concepts keep PP&E/finance leases, debt/finance leases, productive assets, depreciation, amortization, payables and operating leases distinct. Peer analysis retains exact year-end gate and minimum two peers. Illustrative thresholds are not audit materiality.

## Validation and release limitations

32 tests passed: 22 legacy/synthetic/regression checks plus ten genuine-data integration tests. Every selected value is validated directly against its source JSON pointer and filing metadata. 92 previously verified statement values were matched to selected XBRL and to the exact supplying accession; this is a recheck of the V2 source sample, not a new independent external assurance engagement. SQLite integrity, foreign keys, output hashes, deterministic CSV reproduction and JS syntax checked. 400 formula rows: 312 numerical matches and 88 intentionally blank; 1,286 formulas and no cached error cells. NOT_TESTED gates and peer membership use pipeline decisions; workbook recomputes arithmetic, not independent eligibility review. Power BI CSV keys tested; M/DAX and PBIX execution not performed. The complete package contains uploaded source data and full raw/SQL outputs; lightweight GitHub package omits large reproducible V3 inputs/outputs and can rebuild them when sources are restored. Direct browser interaction not independently tested. Audit flags are risk indicators, not confirmed misstatements.

Original-only policy was also executed: 754 selected cells, 241 pass, 43 flag and 91 not tested. The row-wise differences from latest policy are in `original_vs_latest_v3.csv`. Latest policy is the published basis; original-only selection is a sensitivity run, not a replacement.

Performance: the new full-suite test run completed successfully (elapsed time in `test_execution_v3.txt`). The optional multi-run V2/V3 benchmark was attempted but timed out in this runtime; no V3 benchmark timing is asserted. `scripts/benchmark_v3.py` is provided for local measurement; the original V2 benchmark remains preserved.
