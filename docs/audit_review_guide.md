# Analytical audit procedures and review guide

Portfolio demonstration designed around financial statement analytical risk screening. Illustrative procedures are inspired by the purpose of risk assessment and analytical procedures, not a claim of compliance with ISA 315 or ISA 520 or that audit evidence is sufficient. Thresholds are adjustable hypotheses, not engagement materiality. No assertions are certified by a PASS.

| Code | Procedure / expectation | Default trigger |
|---|---|---|
| BAL-01 | Independent reported assets − liabilities − equity | Absolute difference > USD 2m (illustrative rounding tolerance) |
| INC-01 | Revenue − cost − independently reported gross profit | Absolute difference > USD 2m |
| ANA-01 | Year-on-year revenue growth | Absolute movement > 20% |
| ANA-02 | Operating margin change | Absolute movement > 5 percentage points |
| ANA-03 | Reported PP&E purchase line YoY | Absolute movement > 50%; skip on identified adjacent comparative change |
| ANA-04 | (Net income − CFO) / average assets | Absolute > 10% |
| ANA-05 | CFO / positive net income | Below 0.8x |
| ANA-06 | Current assets / positive current liabilities | Below 1.0x |
| ANA-07 | Receivables growth minus revenue growth | Greater than 20 percentage points |

All growth requires contiguous exact fiscal periods and positive prior denominator. ROA and ROE use mean of current/prior assets/equity, respectively. If the first selected year lacks a prior selected period, growth/average-balance ratios remain NULL. No division by nonpositive denominators. A loss makes cash conversion NOT_TESTED. FCF is a proxy, not issuer-defined free cash flow.

## Workpaper execution

1. Open `outputs/snapshot/audit_results.csv` or the dashboard; select an issuer and FLAG or NOT_TESTED.
2. Retrieve evidence IDs from the workpaper; query `raw_facts` for original value, period, accession and source URL. Inspect the actual annual report and applicable footnote.
3. Reconcile cross-period definition and duration, confirm currency, assess the drivers, and independently review materiality and risk. Consider scope differences and management estimates.
4. Save review notes in a separate reviewed copy, with reviewer/date, conclusion, supporting documents and any follow-up testing; keep generated workpapers immutable. The blank reviewer fields are intentional.
5. A flag is not an error: e.g., accelerated capex can reflect infrastructure expansion, while a large change in margin can reflect revenue mix or expenses. Obtain corroboration. A NOT_TESTED means a required input was missing, an unsuitable denominator or comparison period, or a known basis change.

## Interview demonstration

Show Meta FY2023 comparative DQ issue. Compare the two original source accessions and values, explain why a changed comparative is not automatically a restatement, and why adjacent growth is withheld. Show the difference between BAL-01 on a firm with independent liabilities and Amazon where a reported liability total is unavailable in this snapshot. Explain how the source registry, immutable raw observations, exact period gates, controlled mapping, evidence-linked procedures, and cache checksums support reproducibility and review.
