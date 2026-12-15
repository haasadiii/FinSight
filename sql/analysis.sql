-- Run against outputs/v4/finsight.sqlite. Bind :ticker and :period_end in client.
SELECT * FROM v_statement_lineage WHERE ticker=:ticker AND period_end=:period_end ORDER BY statement,metric;
SELECT a.procedure,a.status,a.observed,a.threshold,r.concept,r.normalized_value,r.accession,r.source_location,r.source_sha256
FROM audit_results a JOIN audit_evidence e USING(ticker,period_end,procedure) JOIN raw_facts r USING(fact_id)
WHERE a.ticker=:ticker AND a.period_end=:period_end ORDER BY a.procedure,r.metric;
SELECT * FROM v_coverage_by_period ORDER BY ticker,period_end;
SELECT s.ticker,s.period_end,s.balance_residual,s.operating_margin,a.operating_margin AS python_margin
FROM v_sql_reconciliation s JOIN analytics a USING(ticker,period_end);
SELECT a.metric,a.value,a.status,a.formula,r.concept,r.accession,r.source_location
FROM advanced_ratios a JOIN ratio_evidence e USING(ticker,period_end,metric) JOIN raw_facts r USING(fact_id)
WHERE a.ticker=:ticker AND a.period_end=:period_end ORDER BY a.metric;
SELECT * FROM anomaly_indicators WHERE status='REVIEW';
SELECT COUNT(*) FROM raw_facts r LEFT JOIN source_manifest s ON r.source_url=s.source_url AND r.source_sha256=s.sha256 WHERE s.source_url IS NULL;
PRAGMA integrity_check;
PRAGMA foreign_key_check;
