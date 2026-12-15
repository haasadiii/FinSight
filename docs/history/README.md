# Project history

Records from earlier FinSight versions (V1–V4.0), kept for transparency and reproducibility. They describe the project as it was at each release, so file paths and module names inside them refer to the old layout. For example, `finsight.v4` is now `finsight.engine`, `outputs/v4` is now `outputs/latest`, and `outputs/v2` is now `data/manual_baseline`.

| Path | Contents |
|---|---|
| `README_V1.md`, `README_V2.md`, `README_V3.md` | Release notes of earlier versions |
| `PROGRESS_V4.md`, `release_manifest_v4.0.json` | V4.0 checkpoints and the per-file hash manifest of the V4.0 release |
| `test_execution*.txt`, `test_report_v4.md` | Test logs of earlier releases |
| `v2_comparison.md`, `v3_comparison.md`, `v4_comparison.md` | What changed between versions and how results were reconciled |
| `v3_baseline_hashes.json` | Hashes of V3 result tables; used by `tests/test_engine.py` |
| `*_validation*.json`, `benchmark*.json`, `security_scan_v4.json` | Validation, benchmark and security scan records |
| `baseline/` | Hash of the original V3 release archive |
| `scripts/build_reports_v4.py` | Script that produced the V4.0 PDF deliverables |
