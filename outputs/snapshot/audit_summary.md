# FinSight — analytical audit execution summary

Evidence cutoff: 2026-12-14 | Mode: snapshot | Selection policy: latest

## Scope and results

- 5 issuers; 25 annual periods; 546 retained raw observations.
- 501 selected facts of 700 mapped cells.
- Analytical procedures: 149 pass, 24 flag, 52 not tested.
- DQ issue counts: {'missing_fact': 199, 'changed_comparative': 1}.

## Flagged analytical procedures

| Issuer | FY | Test | Observed | Threshold |
|---|---:|---|---:|---:|
| AAPL | 2022 | ANA-06 | 0.87936 | 1 |
| AAPL | 2023 | ANA-06 | 0.98801 | 1 |
| AAPL | 2024 | ANA-06 | 0.86731 | 1 |
| AAPL | 2025 | ANA-06 | 0.89329 | 1 |
| AMZN | 2022 | ANA-04 | -0.11203 | 0.1 |
| AMZN | 2022 | ANA-06 | 0.94464 | 1 |
| AMZN | 2023 | ANA-04 | -0.11008 | 0.1 |
| AMZN | 2024 | ANA-03 | 0.57407 | 0.5 |
| AMZN | 2025 | ANA-03 | 0.5882 | 0.5 |
| GOOGL | 2024 | ANA-03 | 0.62894 | 0.5 |
| GOOGL | 2025 | ANA-03 | 0.74069 | 0.5 |
| META | 2022 | ANA-02 | -0.14824 | 0.05 |
| META | 2022 | ANA-03 | 0.6817 | 0.5 |
| META | 2022 | ANA-04 | -0.1551 | 0.1 |
| META | 2023 | ANA-02 | 0.098341 | 0.05 |
| META | 2023 | ANA-04 | -0.15416 | 0.1 |
| META | 2024 | ANA-01 | 0.21941 | 0.2 |
| META | 2024 | ANA-02 | 0.075205 | 0.05 |
| META | 2024 | ANA-04 | -0.11457 | 0.1 |
| META | 2025 | ANA-01 | 0.22167 | 0.2 |
| META | 2025 | ANA-03 | 0.8706 | 0.5 |
| META | 2025 | ANA-04 | -0.17238 | 0.1 |
| MSFT | 2024 | ANA-03 | 0.58242 | 0.5 |
| MSFT | 2026 | ANA-03 | 0.79622 | 0.5 |

## Review instructions

Use audit_results.csv for full evidence IDs and reviewer fields; use v_statement_lineage and raw_facts to trace the source. Inspect changed comparatives and accounting disclosures before reaching a conclusion. Missing evidence is not a pass. These procedures are illustrative risk-screening tests, not statutory audit evidence or an audit opinion.

Snapshot mode is manual transcription from original 10-K tables; it is not raw SEC API output. A live run must be independently validated.
