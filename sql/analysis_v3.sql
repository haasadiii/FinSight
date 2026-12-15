-- Run read-only on outputs/v3/finsight.sqlite.
SELECT status, COUNT(*) AS cells FROM v2_v3_comparison GROUP BY status;
SELECT ticker,period_end,metric,v2_value,v3_value,delta,investigation,v2_url,v3_url FROM v2_v3_comparison WHERE status IN ('DIFFERENT','V2_ONLY');
SELECT ticker,period_end,metric,concept,value,accession,filing_url,source_location FROM v_statement_lineage WHERE value IS NOT NULL ORDER BY ticker,period_end,metric;
SELECT a.ticker,a.period_end,a.procedure,a.status,a.observed,a.rationale FROM audit_results a WHERE a.status <> 'PASS';
SELECT code,COUNT(*) FROM dq_issues GROUP BY code;
SELECT ticker,metric,period_end,concept,normalized_value,accession,filed,source_sha256 FROM raw_facts WHERE ticker='META' AND metric='capex' AND period_start='2022-01-01' AND period_end='2022-12-31' AND form='10-K' ORDER BY filed;
SELECT metric,available,expected,coverage_pct FROM coverage ORDER BY coverage_pct;
SELECT source_type,COUNT(*) FROM filings GROUP BY source_type;
