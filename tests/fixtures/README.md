# Test fixtures

## `sec_reduced/`

A reduced copy of the ten SEC JSON files (Companyfacts and Submissions for MSFT, AAPL, GOOGL, AMZN and META) that the pipeline was originally run on. The full files are large and are not stored in the repository, so CI runs the complete pipeline on this copy instead.

How it is built (`python scripts/build_test_fixture.py`):

- Every observation in the published evidence model (`outputs/latest/demo.json`) is put back at its original position in its concept/unit list. Source pointers and fact IDs therefore match the published release exactly.
- Positions that were not part of the published evidence are filled with placeholder observations (`form: PLACEHOLDER`, dated 1900-01-01). The pipeline keeps them as raw rows and excludes them, because they fall outside every selected fiscal period.
- Submissions files list the annual 10-K filings that came from the original Submissions JSON. Older filings come from `data/verified_filing_indexes_v3.csv`, as they do in a full run.

What the tests check with it:

- All 12 published result tables (selected facts, audit results, ratios, anomaly screen, reconciliation and others) are reproduced from it, line for line.
- The two raw tables (`raw_facts`, `transformation_log`) contain fewer rows than a full run. Their hash checks only run when the full bundle is present in `sources/sec/`.

This is test data derived from public SEC filings. It is not a source of record; use the original SEC files for any analysis.
