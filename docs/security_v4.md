# Security review | V4

Threat model: a single trusted user running a local demo on a personal workstation, processing public SEC JSON. Do not expose port 8501 to a network, proxy it publicly, or process client data. No authentication or multi-tenant isolation exists.

| Threat | Control | Evidence / residual risk |
|---|---|---|
| Path traversal in source names | CIK/structure classification; canonical filenames; archive regex; UUID-only run IDs | Unit test malicious `../../escape.json`, invalid run ID; local CLI source path is intentionally user-controlled |
| Source tampering | byte-for-byte hash manifest; original inputs separate from runs | ten original hashes reproduced; freshly uploaded hashes prove captured-byte integrity only |
| Unbounded upload | 2–10 main files, 12 MiB each, 40 MiB decoded total, 56 MiB JSON body, 30s socket timeout | Python tests malformed, duplicate, unsupported CIK; local denial of service still possible |
| SQL injection | fixed schemas, parameterized review/lineage queries; no arbitrary SQL endpoint | review test stores malicious-looking literal safely; SQL query examples use named bind parameters |
| CSRF / DNS rebinding | loopback bind, strict Host and Origin, process token for POST, no CORS, frame-deny | HTTP tests invalid token and cross-origin; local processes can still read same-user data |
| XSS / HTML injection | escape text and URLs; JSON script data encodes angle brackets/ampersand; SEC links allowlisted; CSP | offline DOM tested; inline JS/CSS needed for portable standalone HTML; no formal penetration test |
| Malicious attachment | optional 1 MiB, sanitized basename, stored as blob, hashed, downloaded as octet-stream | integration test round-trip hash; no antivirus or content classification |
| Spreadsheet injection | CSV serializer quotes cells and neutralizes formula-looking text; workbook numeric calculations use controlled formula strings; public source text imported as values | residual risk if arbitrary files contain spreadsheet formulas in labels; only use genuine public SEC JSON |
| Secrets | SEC_USER_AGENT via environment; .env/cache/local_state ignored; release excludes private state | no API keys required; pattern scan report limited to source/config; not a full secrets audit |
| Evidence tampering after review | review events append through API; separate review database; attachments hashed on retrieval | no cryptographic signing, WORM storage or independent reviewer identity; filesystem owner can modify SQLite |

Controls apply to this local portfolio tool only. Never claim enterprise production security, SEC endorsement or audit certification.
