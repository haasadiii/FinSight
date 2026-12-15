"""Load SEC Companyfacts and Submissions JSON from disk, uploads or the SEC API.

Source files are never modified. Every file is hashed, and the hash is carried
into the evidence of every fact extracted from it.
"""

from __future__ import annotations

import base64
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

from . import facts
from .sec_client import API, SecClient, sha256, utc_now

MAX_UPLOAD_FILE_BYTES = 12 * 1024 * 1024
MAX_UPLOAD_TOTAL_BYTES = 40 * 1024 * 1024
SUBMISSION_FIELDS = ("accessionNumber", "form", "filingDate", "reportDate", "primaryDocument")


class LocalClient(SecClient):
    """Read unmodified SEC JSON from a local folder and check it against sha256.json.

    A matching hash proves the file has not changed since it was recorded; it does
    not independently prove that the file came from the SEC.
    """

    def __init__(self, source):
        self.source = Path(source)
        self.manifest = {}
        hashes = self.source / "sha256.json"
        self.expected = json.loads(hashes.read_text()) if hashes.exists() else {}

    def json(self, url):
        name = url.rsplit("/", 1)[-1]
        folder = "companyfacts" if "/companyfacts/" in url else "submissions"
        path = self.source / folder / name
        if not path.is_file():
            raise ValueError(f"Missing local source: {path}; download {url}")
        data = path.read_bytes()
        digest = sha256(data)
        relative = str(path.relative_to(self.source))
        if self.expected and self.expected.get(relative) != digest:
            raise ValueError(f"Local hash mismatch/missing: {path}")
        payload = json.loads(data)
        meta = dict(
            url=url,
            sha256=digest,
            bytes=len(data),
            extracted_at="",
            imported_at=utc_now(),
            file=relative,
            transport="user_supplied_json",
            expected_hash_verified=bool(self.expected),
        )
        self.manifest[url] = meta
        return payload, meta


class VerifiedLocalClient(LocalClient):
    """Local client that also uses individually verified EDGAR index records.

    Older annual filings are sometimes missing from the recent Submissions JSON.
    They are taken from archive pages when supplied, otherwise from the manually
    verified records in data/verified_filing_indexes_v3.csv.
    """

    def submissions(self, cik, as_of, years):
        payload, _ = self.json(f"{API}/submissions/CIK{cik}.json")
        if int(payload["cik"]) != int(cik):
            raise ValueError("Submissions CIK mismatch")

        def records(block):
            if len({len(block[k]) for k in SUBMISSION_FIELDS}) != 1:
                raise ValueError("Misaligned submission arrays")
            rows = zip(*(block[k] for k in SUBMISSION_FIELDS), strict=True)
            return [
                dict(
                    zip(SUBMISSION_FIELDS, row, strict=True),
                    metadata_basis="uploaded_submissions_json",
                )
                for row in rows
            ]

        entries = records(payload["filings"]["recent"])
        seen = {r["accessionNumber"] for r in entries}
        for archive in payload["filings"].get("files", []):
            name = archive["name"]
            if (self.source / "submissions" / name).is_file():
                page, _ = self.json(f"{API}/submissions/{name}")
                entries.extend(r for r in records(page) if r["accessionNumber"] not in seen)
                seen = {r["accessionNumber"] for r in entries}
        for record in facts.read_csv(facts.DATA / "verified_filing_indexes_v3.csv"):
            if int(record["cik"]) == int(cik) and record["accessionNumber"] not in seen:
                entries.append(record)
                seen.add(record["accessionNumber"])
        self.entries = getattr(self, "entries", {})
        self.entries[cik] = entries
        return entries


class SafeLocalClient(VerifiedLocalClient):
    """Verified local client with strict validation of names, accessions and dates."""

    def submissions(self, cik, as_of, years):
        payload, _ = self.json(f"{API}/submissions/CIK{cik}.json")
        for archive in payload["filings"].get("files", []):
            if not re.fullmatch(r"CIK" + cik + r"-submissions-\d+\.json", archive["name"]):
                raise ValueError("Unsafe archive name")
        entries = super().submissions(cik, as_of, years)
        seen = {}
        for record in entries:
            if record["form"] not in ("10-K", "10-K/A"):
                continue
            accession = record["accessionNumber"]
            fields = tuple(
                record[k] for k in ("form", "filingDate", "reportDate", "primaryDocument")
            )
            if accession in seen and seen[accession] != fields:
                raise ValueError("Conflicting annual filing metadata for accession " + accession)
            seen[accession] = fields
            if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession):
                raise ValueError("Invalid annual accession")
            if record["reportDate"]:
                date.fromisoformat(record["reportDate"])
            date.fromisoformat(record["filingDate"])
        return entries


def acquire_local(client, as_of, years, tickers):
    """Build fiscal periods, annual filing records and raw facts for each ticker."""
    periods, filings, raw_facts = [], [], []
    for ticker in tickers:
        cik = facts.COMPANIES[ticker]["cik"]
        entries = client.submissions(cik, as_of, years)
        periods.extend(facts.make_periods(ticker, entries, as_of, years))
        metadata = {r["accessionNumber"]: r for r in entries}
        for filing in sorted(metadata.values(), key=lambda x: x["accessionNumber"]):
            if filing["form"] not in ("10-K", "10-K/A") or filing["filingDate"] > as_of:
                continue
            accession = filing["accessionNumber"]
            filings.append(
                dict(
                    ticker=ticker,
                    source_fy=int(filing["reportDate"][:4]) if filing["reportDate"] else None,
                    report_date=filing["reportDate"],
                    filed=filing["filingDate"],
                    accession=accession,
                    form=filing["form"],
                    filing_url=client.filing_url(cik, accession, filing["primaryDocument"]),
                    index_url=client.filing_url(cik, accession),
                    extracted_date="",
                    source_type="local_submissions_metadata_only",
                    sha256="",
                    cached_file="",
                )
            )
        payload, meta = client.json(f"{API}/api/xbrl/companyfacts/CIK{cik}.json")
        raw_facts.extend(facts.extract_companyfacts(ticker, payload, metadata, meta))
    return periods, filings, raw_facts


def stage_upload(files, destination):
    """Validate uploaded SEC JSON and store exact bytes as a new local source folder.

    Files are classified by their JSON structure and CIK; uploaded file names are
    ignored. Every issuer needs both a Companyfacts and a Submissions file.
    """
    destination = Path(destination)
    tickers_by_cik = {int(c["cik"]): t for t, c in facts.COMPANIES.items()}
    staged = {}
    total = 0
    if not isinstance(files, list) or not 2 <= len(files) <= 10:
        raise ValueError("Upload 2–10 main JSON files (complete issuer pairs).")
    for item in files:
        data = base64.b64decode(item["data"], validate=True)
        total += len(data)
        if len(data) > MAX_UPLOAD_FILE_BYTES or total > MAX_UPLOAD_TOTAL_BYTES:
            raise ValueError("Upload size limit exceeded")
        payload = json.loads(data)
        if not isinstance(payload, dict):
            raise ValueError("Expected JSON object")
        cik = int(payload["cik"])
        ticker = tickers_by_cik.get(cik)
        if ticker is None:
            raise ValueError("Unsupported CIK")
        if isinstance(payload.get("facts"), dict) and isinstance(
            payload["facts"].get("us-gaap"), dict
        ):
            kind = "companyfacts"
        elif isinstance(payload.get("filings"), dict) and isinstance(
            payload["filings"].get("recent"), dict
        ):
            kind = "submissions"
        else:
            raise ValueError("Unrecognized SEC JSON schema")
        key = f"{kind}/CIK{cik:010d}.json"
        if key in staged:
            raise ValueError("Duplicate issuer/file type")
        staged[key] = (ticker, kind, data)

    kinds_by_ticker = defaultdict(set)
    for ticker, kind, _ in staged.values():
        kinds_by_ticker[ticker].add(kind)
    if any(kinds != {"companyfacts", "submissions"} for kinds in kinds_by_ticker.values()):
        raise ValueError("Every issuer needs both JSON types")

    destination.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for key, (_, _, data) in staged.items():
        path = destination / key
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
        hashes[key] = sha256(data)
    (destination / "sha256.json").write_text(json.dumps(hashes, indent=2))
    return tuple(t for t in facts.COMPANIES if t in kinds_by_ticker)


def refresh_sources(destination, cache, config, user_agent):
    """Download fresh SEC JSON sequentially through the rate-limited, cached client.

    There is no fallback: if the SEC cannot be reached, the refresh fails.
    """
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    client = SecClient(Path(cache), user_agent)
    hashes, provenance = {}, {}

    def capture(url, folder):
        data, meta = client.get(url, ".json")
        name = url.rsplit("/", 1)[-1]
        path = destination / folder / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
        key = f"{folder}/{name}"
        hashes[key] = sha256(data)
        provenance[key] = meta
        return json.loads(data)

    for ticker in config.tickers:
        cik = facts.COMPANIES[ticker]["cik"]
        submissions = capture(f"{API}/submissions/CIK{cik}.json", "submissions")
        if int(submissions["cik"]) != int(cik):
            raise ValueError("Submissions CIK mismatch")
        capture(f"{API}/api/xbrl/companyfacts/CIK{cik}.json", "companyfacts")
        # The SEC client fetches older submission pages until enough annual periods exist.
        client.submissions(cik, config.as_of, config.years)
        for url in list(client.manifest):
            if re.fullmatch(rf"{API}/submissions/CIK{cik}-submissions-\d+\.json", url):
                capture(url, "submissions")
    (destination / "sha256.json").write_text(json.dumps(hashes, indent=2))
    (destination / "acquisition_manifest.json").write_text(json.dumps(provenance, indent=2))
