# Methodology, data contract and limitations

## Evidence acquisition and lineage

The primary data source is the SEC. All snapshot amounts are reported financial figures transcribed from the consolidated financial statements or the directly corresponding cash-flow totals in official 10-Ks. `snapshot_filings.csv` is the authoritative source register for the supplied dataset; URLs are official SEC archive URLs, not invented API responses. `snapshot_facts.csv` retains the source figure in millions of USD, original sign as printed, scale, sign multiplier, supplying filing accession, report date, filing date, extraction date, source location and reporting period. Labels are descriptive normalized labels, not guaranteed verbatim taxonomy concepts. The data were manually transcribed; independent second-person source tie-out is outstanding. No claim is made that original HTML bytes were retained for snapshot mode.

Live mode gets SEC submissions metadata, identifies original 10-Ks and amendments, acquires their HTML, and gets SEC Companyfacts JSON. Only mapped US-GAAP tags are processed, but every observation for those tags is retained with its original JSON including `frame`, `fy`, `fp` where supplied, unit, value, accession, source location and extraction timestamp. Custom tags and dimensional facts outside Companyfacts are not parsed. Original filing HTML is evidence, not the parser input. Unknown metadata is not accepted. The cache manifest records the original byte hash and filename for each fetched document. Source cutoff is an inclusive date; post-cutoff facts cannot be selected. SEC Companyfacts may revise available historical data, so a replay depends on the exact cache, not just cutoff date.

## Selection controls

1. Establish annual dates from distinct original 10-K reporting periods; require the previous fiscal year-end to derive each period start. Reject unusual transition periods instead of guessing. In snapshot mode dates are explicit.
2. For duration metrics require an exact start/end and 350–380 days; instant metrics require the exact balance sheet end and no start date. Apple FY2023 has 371 days; no calendarization or quarterly summation. Class labels identify quarter/YTD candidates by length; exact annual selection is stricter.
3. Accept only USD or USD/shares according to taxonomy mapping, validated finite numbers, annual forms, verified metadata, and filing dates within cutoff. No FX conversion, no zero imputation. Store payments as positive outflow magnitudes by explicit sign multiplier for printed negative values; signed cash-flow totals remain signed.
4. Identify identical duplicate candidates within accession/concept/period/unit/value; keep all raw rows. Latest policy prefers most recent eligible filing date and only selects if values agree within the preferred date, including aliases. Original policy restricts to original accession. No fallback behind conflicting preferred evidence. Different aliases can represent distinct semantics; manual review is necessary.
5. Same concept/period/unit, different values across filings creates `changed_comparative`; not automatic restatement attribution. This control does not detect every restatement, changes expressed through a different taxonomy concept, or changes absent from Companyfacts. No assertion about formal accounting restatement without reading issuer disclosures.
6. NULL missing/quarantined cells, issue severity (core/high versus optional/info), and explicit coverage counts. Rejected observations for targeted ends have row-level decisions in transformation log; non-target period observations remain classified in raw table and receive an exclusion decision. Fact IDs are SHA-256 hashes of the observation record including source ordinal and metadata. Stable across same snapshot/cache, not across fresh captures.
7. SQL primary keys, foreign keys from selected to raw and periods, integrity checks, manifest file hashes. Numeric normalized value in SQLite uses NUMERIC affinity; exact source and scale are also retained as text. Ratios use floating point; statement dollar values in the snapshot are integral and within exact double representation.

## Comparability and limitations

- FY2026 for Microsoft/Apple is not the same calendar interval as FY2025 for the other three. Peer comparisons are descriptive, not calendar-aligned. 52/53-week effects and sector/business-model differences matter; no annualization or currency conversion is made.
- Cost-of-revenue labels are issuer-specific; a gross-profit proxy is arithmetic, not an independently reported GAAP subtotal. Amazon's cost-of-sales excludes some separate operating cost categories, which limits comparisons. Do not equate Amazon's broad technology and infrastructure expense with pure R&D.
- Amazon's total liabilities were not independently observed in the offline face statements; the balance-sheet equation test is NOT_TESTED instead of calculating liabilities from assets minus equity and circularly passing the check. Amazon's combined accounts receivable and other line is not mapped to trade receivables in this snapshot. Missing inventories of service firms are not presumed zero.
- Meta's FY2023 PP&E purchase line differs between FY2023 10-K (27,266 million outflow) and FY2025 comparative (27,045 million). The earlier filing separately lists 221 million disposal proceeds; the difference is consistent with presentation/netting, not a confirmed restatement. Preserve both, flag, and suppress adjacent purchase-line growth checks. Later period PP&E purchases are as presented; never assert perfectly comparable gross capex across issuers. FCF proxy = CFO less selected reported purchase line, not company-defined FCF, which may account for proceeds, leases and other items.
- The snapshot uses later comparative figures with the actual supplying accession. It is not a full set of original-year 10-Ks and has no captured XBRL payload. Live pipeline still requires internet integration validation. SEC API coverage, taxonomy alias semantic equivalence, amendments, custom tags, share classes and consolidated equity scope require professional review. Bulk SEC financial statement data set ingestion is not implemented.
- Source-period fiscal-year identification is based on period end, not the unreliable `fy` field in comparative observations. An as-of run does not reconstruct historical API versions.
- No inference of formal fraud, audit assurance, statutory compliance or materiality from flags. No employer endorsement. No actual user credentials included.

## Data dictionary

| Table / CSV | Grain | Key / principal fields |
|---|---|---|
| companies | issuer | ticker, CIK, name |
| periods | issuer fiscal period | ticker, period_end; start, days, original accession if known |
| filings | supplying/target filing | ticker, accession; filed/report date, source URL, extracted date, cache hash (live) |
| raw_facts | original mapped observation | fact_id; source type, reported value/unit, sign, scale, accession, JSON, original URL |
| standardized_facts | issuer/year/metric | ticker, period_end, metric; normalized value, unit, selected fact_id, status |
| transformation_log | candidate decision | fact ID, target metric/period, action, reason |
| dq_issues | exception | metric, issuer/period, code, severity, evidence IDs, detail |
| analytics | issuer/year | wide statements, ratios, growth, comparison note |
| audit_results | issuer/year/procedure | status, observed, threshold, assertion, rationale, evidence IDs, review fields |
| coverage | metric | available, expected, coverage percent |
| run_metadata / manifest | execution | cutoff, mode, selection, configuration hash, counts; file checksums in manifest |

Use `v_statement_lineage` to connect normalized cells back to original evidence; `v_audit_flags` filters flagged procedures. Full file checksums are in `run_manifest.json` (manifest excludes itself). Rebuild CSV files are deterministic; timestamps in manifest, SQLite metadata and dashboard may differ.
