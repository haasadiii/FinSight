# Genuine SEC acquisition / local JSON workflow
Runtime attempt: `curl -L --max-time 12 https://data.sec.gov/api/xbrl/companyfacts/CIK0000789019.json` returned exit code 6, `Could not resolve host: data.sec.gov`. Web retrieval of that API endpoint also failed. Original 10-K HTML was accessible via web retrieval. No API bytes or integration with actual SEC data were completed here.

Use a network-enabled browser, save the unmodified JSON response from each URL (not HTML). The ten URLs below are also in `data/sec_download_urls.csv`. Create `sources/sec/companyfacts` and `sources/sec/submissions`, save each CIK file under the exact name shown. Companyfacts alone does not establish authoritative fiscal-year boundaries or original 10-K filing metadata. Submissions is required; if an older submission shard is requested by the program, download its exact URL shown in the error to the submissions folder. No need to edit JSON. Upload the ten JSON files (or ZIP preserving folders) to ChatGPT for execution, or run locally:
```
python -m finsight.v2 --mode local --source sources/sec --as-of 2026-12-14 --years 5 --out outputs/local_real
```
CIK, accessions, filed dates, forms, exact dates and units are validated. Local JSON is user-supplied; hashes establish bytes, not independent source authenticity. Optional `sources/sec/sha256.json` maps relative POSIX file paths (e.g. `companyfacts/CIK0000789019.json`) to trusted SHA-256 values; if provided, each file must match. The original acquisition timestamp is unknown for local files; actual import time is in the manifest. The local mode links to original filing HTML but does not download it. For full archival mode use live with `SEC_USER_AGENT="Hamid Asadi real-email@example.org"` (replace with your real contact), then cache mode with the same cache directory. Respect SEC fair access, no more than 10 requests/second; existing client limits sequential requests to ~1.8/s.

- MSFT / companyfacts: https://data.sec.gov/api/xbrl/companyfacts/CIK0000789019.json
- MSFT / submissions: https://data.sec.gov/submissions/CIK0000789019.json
- AAPL / companyfacts: https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json
- AAPL / submissions: https://data.sec.gov/submissions/CIK0000320193.json
- GOOGL / companyfacts: https://data.sec.gov/api/xbrl/companyfacts/CIK0001652044.json
- GOOGL / submissions: https://data.sec.gov/submissions/CIK0001652044.json
- AMZN / companyfacts: https://data.sec.gov/api/xbrl/companyfacts/CIK0001018724.json
- AMZN / submissions: https://data.sec.gov/submissions/CIK0001018724.json
- META / companyfacts: https://data.sec.gov/api/xbrl/companyfacts/CIK0001326801.json
- META / submissions: https://data.sec.gov/submissions/CIK0001326801.json