-- Run on outputs/snapshot/finsight.sqlite. Read-only queries.
SELECT ticker, fiscal_year, period_end, ROUND(revenue/1e9,2) AS revenue_usd_bn,
       ROUND(operating_margin*100,2) AS operating_margin_pct, ROUND(current_ratio,2) AS current_ratio
FROM analytics ORDER BY ticker, period_end;

SELECT ticker, fiscal_year, procedure, status, observed, threshold, evidence_ids
FROM v_audit_flags ORDER BY ticker, fiscal_year, procedure;

SELECT ticker, fiscal_year, metric, value, reported_value, reported_unit, accession, filed, filing_url, source_location
FROM v_statement_lineage WHERE ticker='META' AND fiscal_year=2023 AND metric='capex';

SELECT ticker, period_end, reported_value, reported_unit, normalized_value, accession, filed, filing_url
FROM raw_facts WHERE ticker='META' AND metric='capex' AND period_end='2023-12-31' ORDER BY filed;

SELECT metric, available, expected, coverage_pct FROM coverage ORDER BY coverage_pct, metric;

SELECT ticker, fiscal_year, procedure, rationale FROM audit_results WHERE status='NOT_TESTED' ORDER BY ticker, fiscal_year;

SELECT ticker, fiscal_year, metric, code, detail, evidence_ids FROM dq_issues WHERE severity IN ('high','review');

SELECT action, COUNT(*) AS decisions FROM transformation_log GROUP BY action;
