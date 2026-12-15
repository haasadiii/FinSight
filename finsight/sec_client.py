"""SEC acquisition. Sequential, cached, auditable, no API key required."""

from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

API = "https://data.sec.gov"
ARCHIVES = "https://www.sec.gov/Archives/edgar/data"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class SecClient:
    def __init__(self, cache: Path, user_agent: str = "", offline: bool = False):
        if not offline and not re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", user_agent):
            raise ValueError("Set SEC_USER_AGENT to your name/organization and real contact email.")
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.user_agent, self.offline = user_agent, offline
        self.last_request = 0.0
        self.manifest = {}

    def get(self, url: str, suffix: str) -> tuple[bytes, dict]:
        if not (url.startswith(API + "/") or url.startswith(ARCHIVES + "/")):
            raise ValueError(f"Unexpected SEC URL: {url}")
        key = sha256(url.encode())
        path = self.cache / (key + suffix)
        meta_path = self.cache / (key + ".metadata.json")
        if path.exists() or meta_path.exists():
            if not (path.exists() and meta_path.exists()):
                raise RuntimeError(f"Incomplete cache entry {url}; use a fresh cache.")
            data = path.read_bytes()
            meta = json.loads(meta_path.read_text())
            if meta["url"] != url or meta["sha256"] != sha256(data):
                raise RuntimeError(f"Cache integrity failure: {url}")
        else:
            if self.offline:
                raise RuntimeError(f"Cache miss: {url}. Run live acquisition first.")
            for attempt in range(5):
                time.sleep(max(0, 0.55 - (time.monotonic() - self.last_request)))
                self.last_request = time.monotonic()
                try:
                    req = Request(
                        url,
                        headers={
                            "User-Agent": self.user_agent,
                            "Accept-Encoding": "identity",
                            "Accept": "application/json"
                            if suffix == ".json"
                            else "text/html,application/xhtml+xml",
                        },
                    )
                    with urlopen(req, timeout=60) as response:
                        data = response.read()
                        status = response.status
                    if status != 200:
                        raise RuntimeError(f"Unexpected HTTP {status} {url}")
                    if suffix == ".json":
                        json.loads(data)
                    elif b"<html" not in data[:20000].lower():
                        raise RuntimeError(f"Unexpected HTML response: {url}")
                    if suffix == ".html" and (
                        b"undeclared automated tool" in data[:20000].lower()
                        or b"request rate threshold exceeded" in data[:20000].lower()
                    ):
                        raise RuntimeError("SEC access denied. Respect fair access; retry later.")
                    meta = {
                        "url": url,
                        "sha256": sha256(data),
                        "bytes": len(data),
                        "extracted_at": utc_now(),
                        "file": path.name,
                        "http_status": status,
                    }
                    temp = path.with_suffix(path.suffix + ".tmp")
                    temp.write_bytes(data)
                    temp.replace(path)
                    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
                    break
                except HTTPError as exc:
                    if exc.code in (403, 401):
                        raise RuntimeError(
                            f"SEC access refused ({exc.code}); verify fair access and user agent. No fallback data."
                        ) from exc
                    if exc.code not in (429, 500, 502, 503, 504) or attempt == 4:
                        raise
                    retry = exc.headers.get("Retry-After", "0")
                    try:
                        delay = float(retry)
                    except ValueError:
                        try:
                            delay = (
                                parsedate_to_datetime(retry) - datetime.now(timezone.utc)
                            ).total_seconds()
                        except (ValueError, TypeError):
                            delay = 0
                    time.sleep(max(delay, 2 ** (attempt + 1)))
                except (URLError, TimeoutError, ConnectionError) as exc:
                    if attempt == 4:
                        raise RuntimeError(f"SEC network unavailable: {url}") from exc
                    time.sleep(2 ** (attempt + 1))
        self.manifest[url] = meta
        return data, meta

    def json(self, url):
        data, meta = self.get(url, ".json")
        return json.loads(data), meta

    def submissions(self, cik, as_of, years):
        payload, _ = self.json(f"{API}/submissions/CIK{cik}.json")
        if int(payload["cik"]) != int(cik):
            raise ValueError("Submissions CIK mismatch")

        def records(block):
            fields = ("accessionNumber", "form", "filingDate", "reportDate", "primaryDocument")
            if any(k not in block for k in fields):
                raise ValueError("Malformed SEC submissions arrays")
            if len({len(block[k]) for k in fields}) != 1:
                raise ValueError("Misaligned SEC submissions arrays")
            return [
                dict(zip(fields, r, strict=True))
                for r in zip(*(block[k] for k in fields), strict=True)
            ]

        entries = records(payload["filings"]["recent"])

        def annual_count():
            return len(
                {
                    r["reportDate"]
                    for r in entries
                    if r["form"] == "10-K"
                    and r["reportDate"]
                    and r["filingDate"] <= as_of
                    and r["reportDate"] <= as_of
                }
            )

        for archive in sorted(
            payload["filings"].get("files", []), key=lambda x: x["filingTo"], reverse=True
        ):
            if annual_count() >= years + 1:
                break
            if archive.get("filingFrom", "") > as_of:
                continue
            name = archive["name"]
            if not re.fullmatch(r"CIK\d{10}-submissions-\d+\.json", name):
                raise ValueError("Unexpected submission archive filename")
            page, _ = self.json(f"{API}/submissions/{name}")
            entries.extend(records(page))
        return entries

    @staticmethod
    def filing_url(cik, accession, document=""):
        if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession):
            raise ValueError("Malformed accession")
        base = f"{ARCHIVES}/{int(cik)}/{accession.replace('-', '')}/"
        if document and not re.fullmatch(r"[\w.-]+", document):
            raise ValueError("Malformed primary document name")
        return base + (document or accession + "-index.htm")
