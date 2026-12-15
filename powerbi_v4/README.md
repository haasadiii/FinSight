# FinSight V4 | Power BI implementation (not a PBIX)

Generated from the genuine V4 run. CSVs, keys and evidence bridges verified with Python. **Power BI Desktop and M/DAX runtime not available; neither native execution nor a functioning PBIX is claimed.**

## Import
1. Open a blank Power BI Desktop file. Create a text parameter `DataFolder`, pointing to the absolute path of `powerbi_v4/datasets` without a trailing slash.
2. For each `.m` file create a blank query named exactly as its stem, paste the M into Advanced Editor, then apply. Type dates and numbers as specified; leave source IDs and currency labels as text. Disable automatic date/time and default aggregation on reported amounts. Use decimal percentages as percent-formatted measures; EPS uses USD/share. Raw amounts are USD (not millions).
3. Create single-direction relationships from the unique side, using the following schema. Never connect every evidence table in both directions. No implicit date/year joins.

| Unique side | Many side |
|---|---|
| Companies[ticker] | Periods[ticker] |
| Periods[period_key] | Facts, Analytics, Audit, Reconciliation, AdvancedRatios, AnomalyIndicators (each period_key) |
| Audit[audit_key] | AuditEvidence[audit_key] |
| AdvancedRatios[ratio_key] | AdvancedRatiosEvidence[ratio_key] |
| AnomalyIndicators[anomaly_key] | AnomalyIndicatorsEvidence[anomaly_key] |
| Evidence[fact_id] | AuditEvidence, AdvancedRatiosEvidence, AnomalyIndicatorsEvidence (each fact_id) |

Analytics and AnomalyIndicators have one row per period in this release; retain a single-direction filter from Periods. SourceManifest and ScenarioExample are disconnected, deliberate. For the evidence page use the bridge fact_id and explicit evidence-ID selection; avoid an additional active relationship from Facts to Evidence. Raw historical population remains in SQLite. Do not mix hypothetical scenario output with actual facts or combine metrics with different accounting scope.

4. Add each measure from `measures.dax` separately; ratios and financial amounts use single company-period guards. Use period end on trend axes; fiscal-year labels alone do not align different year ends. Use issuer, period end, metric and result-status slicers.
5. Recommended report pages: Executive (coverage and status), Statements (fact ID, exact end and USD units), Ratios, Peer comparison (explicit fiscal ends), Audit (threshold/status/rationale), Evidence (source pointer/accession/hash), Anomaly screen, Hypothetical scenario. Use conditional color for FLAG/NOT_TESTED without treating a pass as assurance.

## Acceptance values from actual V4 outputs
- 5 issuers, 25 periods, 768/975 selected values, 375 analytical results: 244 PASS / 43 FLAG / 88 NOT_TESTED.
- 250 advanced ratio rows: 186 calculated, 64 not tested. 25 historical OCF screens: 9 within screen, 1 REVIEW, 15 not tested.
- Microsoft FY2026 revenue USD 331,839,000,000; cash-flow residual zero; OCF margin = 182935/331839.
- 561 exact overlapping V2 matches; 2 unequal shared values; 20 V2-only scope differences.
- All scenario rows explicitly HYPOTHETICAL; base revenue USD 331,839,000,000 under 0% growth assumption.

Run `python scripts/build_powerbi_v4.py outputs/v4` on the complete release to regenerate. The scenario and evidence bridges use stable period and evidence IDs. M/DAX/visual totals still require manual Power BI Desktop acceptance before publication.
