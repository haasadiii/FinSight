# V1 versus V2
| Metric | V1 | V2 snapshot |
|---|---:|---:|
| Issuers / annual periods | 5 / 25 | 5 / 25 |
| Original 28 metrics populated | 501 / 700 (71.57%) | 556 / 700 (79.43%) |
| All mapped cells | 501 / 700 | 583 / 800 (72.88%) |
| Retained raw observations | 546 | 628 |
| Analytical procedures per period | 9 | 15 |
| Audit procedure results | 225 | 375 |
| Pass / flagged / not tested | 149 / 24 / 52 | 228 / 44 / 103 |
| Unit/integration tests | 12 | 22 |
| Original filing source rechecks | Selected revenue per independent reviewer | 92 matched (37 original-year; 55 comparative) |
| Local JSON | cache required | local Companyfacts + submissions, SHA-256 |
| Excel / Power BI | none | 200 formula check rows / typed CSV, M and DAX |

V1 source snapshot and published output remain in `data/snapshot*` (excluding v2 additions) and `outputs/snapshot`. Original entry point `python -m finsight --mode snapshot --out outputs/v1_rebuilt` remains. V2 entry point is `python -m finsight.v2`. V2 adds same-scope FX/cash change concepts, tighter net-income tag, cross-alias comparative-change review, and suppresses affected trends. V2 snapshot is still manual 10-K evidence; genuine API integration is pending. Local import was exercised using explicitly synthetic temporary fixtures, never included as demo data. The 15-procedure result count is not audit assurance. Thresholds for new procedures are illustrative and documented in code; V1 thresholds retained. No Power BI Desktop runtime validation. Benchmark is local offline wall time only, not a network or scale benchmark.
