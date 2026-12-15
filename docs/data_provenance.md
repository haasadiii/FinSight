# Data provenance report | V4

All 10 original SEC input file hashes matched V3 and the user uploads. Original V3 archive SHA-256: 247f901d500275d2d1d439cfd7e5a593dbabf952cb660e41ad9f0a2e6b67fea9.

| Source URL | SHA-256 |
|---|---|
| https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json | `f085735b4d08fb116ade18d24247ffabe11df8eb52eae6556b165831f15ef1ad` |
| https://data.sec.gov/api/xbrl/companyfacts/CIK0000789019.json | `8c1903c041f5c27e86ed15f37debb1f41882b7904bba129ef9edc76478b1e8ea` |
| https://data.sec.gov/api/xbrl/companyfacts/CIK0001018724.json | `acddb7c0a6973a1fd08372de3b292298a34eae7f42a7eedc4bdebd3ac659c8fd` |
| https://data.sec.gov/api/xbrl/companyfacts/CIK0001326801.json | `f8e539cea9d363752df2f9bb33078c19ae897ff7f34d49fe4d9a732d032b94f7` |
| https://data.sec.gov/api/xbrl/companyfacts/CIK0001652044.json | `e4b7685f57b8d6fc9be74c23dc891dfd81de5716d0551338914385fa11bf43a6` |
| https://data.sec.gov/submissions/CIK0000320193.json | `303b9b9a5b32474c109f1760e5035185f7aee83f526b597d6ef276b89eed535a` |
| https://data.sec.gov/submissions/CIK0000789019.json | `d703510240333bf6f8f1e268dc95041631096750453829139c3a2a15067fd453` |
| https://data.sec.gov/submissions/CIK0001018724.json | `718793cf61a484505c028d5d5fa3e0ae623a76f8e30f3b1a095fe36d00119d7b` |
| https://data.sec.gov/submissions/CIK0001326801.json | `37b918b433412c6107b254463772984f867bf04fdbf522541fa2029f8da1578e` |
| https://data.sec.gov/submissions/CIK0001652044.json | `a94971a8d7ac78460f39a1cbd217408fbf7b07bd1ce2950796677f23ae592414` |

Original bytes are in the complete release; thin release excludes raw JSON. SEC URL is source reference, not a new HTTP verification. Extraction date of uploaded bytes is unknown; import time is recorded.

25 exact fiscal periods, 36 eligible annual filing records, 27,003 retained mapped observations, 768 selected facts, 207 missing/quarantined cells, 27,210 transformation decisions and 214 data-quality entries (207 missing, seven changed comparative). The earlier 92-value source verification register is preserved (`docs/v3_source_verification.csv`); no new external verification sample is claimed. Seven official EDGAR filing-index supplements remain separate in `data/verified_filing_indexes_v3.csv`.

All selected observation pointers, units, accession metadata and cutoff were verified by genuine integration tests. Every raw fact joins to a source URL/hash in SQL. For details query `v_statement_lineage`, `audit_evidence`, `ratio_evidence`, `anomaly_evidence`. The original-only sensitivity in V3 is preserved and V4 supports original policy. V4 comparison did not silently replace V2 evidence.
