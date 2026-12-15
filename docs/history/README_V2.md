# FinSight 2.0 — Automated Financial Statement Intelligence & Audit Analytics
Hamid Asadi | MSc Digital Transformation and FinTech, University of Luxembourg | July 2027 | Portfolio 04 — Junior Audit & Technology Specialist

FinSight V2 is a reproducible financial statement analytics and audit-screening project. Five public US technology issuers, 25 fiscal years, reported values with accession-level lineage. Built to complement FundAudit, RegTech and AuditFlow. Not an audit opinion.

## Quick start (Python 3.10+; core standard library only)
```
python -m finsight.v2 --mode snapshot --out outputs/rebuilt_v2
python -m unittest discover -s tests -v
python scripts/benchmark.py
python scripts/build_powerbi.py outputs/rebuilt_v2
```
Open `outputs/rebuilt_v2/dashboard.html` in a browser. CSV, SQLite, data quality, transformation log, source evidence and SHA-256 manifest are generated in a new directory. Existing output directories are never overwritten by the core pipeline. Re-run V1 with `python -m finsight --mode snapshot --out outputs/rebuilt_v1`. V1 README and outputs preserved. For Excel generation install artifact_tool in an environment where it is available and run `python scripts/build_workpapers.py outputs/rebuilt_v2`; the workbook is already supplied. Power BI setup is in `powerbi/README.md`.

## Results and limitations
V2 snapshot: 556/700 original mapped cells vs 501/700 V1, 583/800 with new metrics. 375 analytical procedure outcomes (228 pass, 44 flag, 103 not tested); 22 software tests pass. 92 source verification comparisons, all matched. 37 exact original-year comparisons plus 55 comparative observations; final exact counts in `docs/source_verification.md`. Data were manually transcribed from official 10-K statements. No genuine Companyfacts response retrieved: DNS failed in this environment. See `docs/local_sec.md` for exact URLs, folder structure, local ingestion and live/cache commands. Local JSON support is integration-tested with temporary synthetic inputs only; no synthetic financial data in supplied dataset.

## Deliverables
- `deliverables/`: Excel workpapers, executive report and two-page portfolio case study.
- `outputs/v2/`: executed snapshot, dashboard, audit register, SQL and manifest.
- `powerbi/`: import CSV, Power Query M, DAX, relationships and acceptance checks (not a PBIX).
- `docs/`: comparison, verification report, test execution and benchmark; V1 methodology remains relevant to core ingestion.
- `data/`: original snapshot, supplement, verification register, taxonomy, exact SEC URLs.

Accounting boundaries: strict annual duration, 52/53-week support, valid unit and filing metadata; no silent zero imputation. CFS requires same cash scope and accession and reported FX. Peers use same exact period end, minimum two other issuers; exploratory only, different business models. LEV-01 total liabilities/equity; LEV-02 noncurrent debt/assets (not total debt). Tax ratio only when pretax positive. Inventory growth gap requires consecutive periods. Changed comparative or alias change is a review item, not confirmed restatement. SG&A components not summed into a reported figure; D&A and other combined lines not treated as pure D&A. Reported payment lines may include dividend equivalents. No recommendation or statutory assurance.

All report outputs and source-register figures are for educational portfolio demonstration. Keep contact details, private data and SEC caches out of Git. GitHub Actions executes both versions. See `docs/v2_comparison.md` and `docs/local_sec.md`.

Optional PDF regeneration: install `reportlab`, run `python scripts/build_reports.py` from repository root after producing `outputs/v2` and benchmark/workbook validation files. The supplied PDFs have two pages each. For exact V2 snapshot runs, compare generated CSV bytes (manifest timestamps and database metadata may differ). `docs/release_validation.txt` records release verification. No license chosen on the author's behalf; select an appropriate license before public distribution.
