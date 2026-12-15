# FinSight 3.0 — Automated Financial Statement Intelligence & Audit Analytics

**Hamid Asadi** | MSc Digital Transformation and FinTech, University of Luxembourg | Expected graduation July 2027 | Target: Junior Audit & Technology Specialist | Portfolio 04

V3 is the executed genuine SEC Companyfacts local ingestion release. The prior V1/V2 source data, code and published outputs are retained; V3 is a separate entry point. Scope: Microsoft, Apple, Alphabet, Amazon, Meta, five annual years each, cutoff 2026-12-14. No manual financial values are used to fill the V3 dataset.

## Reproduce
Python 3.10+; core standard library only. From the `FinSight` directory:

```sh
python -m finsight.v3 --mode local --source sources/sec --out outputs/rebuilt_v3
python -m unittest discover -s tests -v
python scripts/build_powerbi_v3.py outputs/rebuilt_v3
```

Fresh output directories required. For original-filing-only selection add `--policy original`. For the earlier releases use `python -m finsight.v2 --mode snapshot --out outputs/rebuilt_v2` or `python -m finsight --mode snapshot --out outputs/rebuilt_v1`. Tests are 22 legacy/synthetic/regression plus ten genuine input tests. In the lightweight package the latter skip explicitly until the raw sources are restored. CI uses the legacy tests and executes the genuine integration suite when inputs exist. `outputs/v2` is required as the comparison baseline.

## Source files
Full release includes ten byte-identical uploaded JSONs in `sources/sec/{companyfacts,submissions}/CIK##########.json` with `sha256.json` and `upload_manifest.json`. For lightweight source restoration, download using `data/sec_download_urls.csv` or copy the exact original bytes from the full release. To reproduce the published result use the original uploads, not newly revised API responses. Verify SHA-256 against the retained manifest. Two historical submissions archive pages were not included; V3 uses seven separately verified SEC filing-index records, recorded in `data/verified_filing_indexes_v3.csv`, without changing the source JSON. Details and archive URLs: `docs/v3_comparison.md`. Do not replace the supplied JSON with synthetic fixtures.

## Outputs
- `outputs/v3`: full executed evidence CSVs, standardization/transformation logs, SQLite database, all 375 audit results, HTML dashboard, reconciliation register and output manifest.
- `deliverables`: executive report, two-page case study, Excel workpapers (six sheets; 400 formula checks).
- `powerbi_v3`: typed CSV datasets, M queries, DAX measures, relationships and acceptance checks; Power BI Desktop not executed.
- `docs/v3_comparison.md`: detailed discrepancies and coverage; `docs/v3_source_verification.csv`: 92 prior source checks reconciled to XBRL; `docs/v2_v3_audit_comparison.csv`: procedure-by-procedure comparison; `docs/original_vs_latest_v3.csv`: policy sensitivity; `docs/test_execution_v3.txt`: actual test log; `docs/release_validation_v3.json`: validation results.
- `sql/analysis_v3.sql`: read-only V3 queries.

Optional artifact regeneration: `python scripts/build_workpapers_v3.py outputs/v3` (artifact_tool); `python scripts/build_reports_v3.py` (reportlab); `PYTHONPATH=. python scripts/validate_v3_release.py` (Node for JS check). These are separate from dependency-free core. The Excel gate uses pipeline eligibility, while arithmetic is recalculated independently. Do not equate workbook formula validation with independent eligibility approval.

## Results and limitations
768 / 975 selected facts; 659 / 800 comparable cells vs 583 / 800 in V2. 561 / 563 overlapping populated cells match exactly. Two differing overlapping cells and 20 scope-separated V2 values are explicitly retained in the reconciliation. 244 pass, 43 flag, 88 not tested. No missing value imputed. Seven changed-comparative issues require review. Local ingestion is verified against the uploaded bytes, not a direct HTTP capture; hash integrity does not prove authenticity at download. Original SEC filing metadata supplements are transcribed from verified index pages; original HTML files are not bundled. Flags are analytical screening only. No audit opinion, audit materiality conclusion or confirmed restatement is asserted. Power BI Desktop and Microsoft Excel Desktop not executed. Dashboard JS syntax checked, not browser-interaction tested.

See `README_V2.md` and `README_V1.md` for earlier releases.
