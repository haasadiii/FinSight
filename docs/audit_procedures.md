# Analytical audit register | retained 15 procedures

The existing V3 engine is reused unchanged. Results identify a screening exception only. Review notes live in a separate database. A flagged value is not a misstatement; no audit opinion. Thresholds are illustrative and configurable in the legacy threshold configuration where implemented, not engagement materiality. Insufficient evidence is NOT_TESTED.

| ID | Calculation | Threshold / flag rule |
|---|---|---|
| BAL-01 | independently reported assets − liabilities − equity | absolute residual > USD 2m |
| INC-01 | revenue − cost of revenue − independently reported gross profit | absolute residual > USD 2m |
| ANA-01 | revenue YoY | abs > 20% |
| ANA-02 | operating margin change | abs > 5 percentage points |
| ANA-03 | narrow capex YoY, suppress basis changes | abs > 50% |
| ANA-04 | (net income − CFO) / average assets | abs > 10% |
| ANA-05 | CFO / positive net income | < 0.8x |
| ANA-06 | current assets / positive current liabilities | < 1x |
| ANA-07 | receivables YoY − revenue YoY | > 20 pp (positive gap) |
| CFS-01 | CFO + CFI + CFF + FX − reported cash change | abs > USD 2m; same cash scope and same accession, never assume FX=0 |
| LEV-01 | total liabilities / positive equity | > 2x |
| LEV-02 | narrow noncurrent debt / assets | > 40% |
| TAX-01 | income tax / positive pretax income | < 0% or > 35% |
| INV-01 | inventory YoY − revenue YoY | abs > 20 pp |
| PEER-01 | operating margin − other eligible issuer median | abs > 15 pp; exact fiscal end, duration within 7 days, minimum 2 peers |

Every row contains the status, observed value, threshold, rationale, assertion category and financial fact IDs. For history-based checks the IDs include prior periods; peer evidence includes other issuers. V4 creates a normalized SQL bridge and the UI evidence pack. Select CFS-01 Microsoft FY2026 for worked example: 182,935 − 139,500 − 52,546 − 196 − (−9,307) = 0 (USD millions). Do not confuse cash restricted-scope movements with balance-sheet cash. All five values use one supplying filing accession.
