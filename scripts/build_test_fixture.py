"""Rebuild the reduced SEC test fixture from the published evidence model.

The full SEC Companyfacts and Submissions files are too large to keep in the
repository, so the end-to-end tests run on a reduced copy instead. Every real
observation keeps its original position (JSON pointer) inside its concept/unit
list, which means fact IDs and selected values match the published release.
Positions that were not part of the published evidence are filled with clearly
marked placeholder observations dated 1900-01-01; the pipeline excludes them
because they fall outside every selected fiscal period.

Usage:
    python scripts/build_test_fixture.py [evidence_model] [destination]
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = ROOT / "outputs/latest/demo.json"
DEFAULT_DESTINATION = ROOT / "tests/fixtures/sec_reduced"

PLACEHOLDER = {
    "accn": "",
    "end": "1900-01-01",
    "filed": "1900-01-01",
    "form": "PLACEHOLDER",
    "val": 0,
}
SUBMISSION_FIELDS = ("accessionNumber", "form", "filingDate", "reportDate", "primaryDocument")


def build_companyfacts(evidence: list[dict], companies: dict[str, dict]) -> dict[str, dict]:
    """Place each published observation back at its original list position."""
    slots: dict[str, dict] = defaultdict(lambda: defaultdict(dict))
    labels: dict[tuple[str, str], str] = {}
    for fact in evidence:
        concept, unit, position = fact["concept"], fact["unit"], int(fact["source_ordinal"])
        observation = json.loads(fact["raw_json"])
        existing = slots[fact["ticker"]][(concept, unit)].get(position)
        if existing is not None and existing != observation:
            raise ValueError(f"Conflicting observations at {fact['source_location']}")
        slots[fact["ticker"]][(concept, unit)][position] = observation
        labels[fact["ticker"], concept] = fact["reported_label"]

    payloads = {}
    for ticker, lists in slots.items():
        us_gaap: dict[str, dict] = {}
        for (concept, unit), positions in sorted(lists.items()):
            observations = [positions.get(i, PLACEHOLDER) for i in range(max(positions) + 1)]
            node = us_gaap.setdefault(concept, {"label": labels[ticker, concept], "units": {}})
            node["units"][unit] = observations
        payloads[ticker] = {
            "cik": int(companies[ticker]["cik"]),
            "entityName": companies[ticker]["name"],
            "fixture_note": "Reduced test fixture; see tests/fixtures/README.md",
            "facts": {"us-gaap": us_gaap},
        }
    return payloads


def build_submissions(filings: list[dict], companies: dict[str, dict]) -> dict[str, dict]:
    """Recreate the annual filings that came from the original Submissions JSON."""
    rows: dict[str, list[dict]] = defaultdict(list)
    for filing in filings:
        if filing["source_type"] != "uploaded_submissions_json":
            continue  # these come from data/verified_filing_indexes_v3.csv at run time
        rows[filing["ticker"]].append(
            {
                "accessionNumber": filing["accession"],
                "form": filing["form"],
                "filingDate": filing["filed"],
                "reportDate": filing["report_date"],
                "primaryDocument": filing["filing_url"].rsplit("/", 1)[-1],
            }
        )
    payloads = {}
    for ticker, entries in rows.items():
        entries.sort(key=lambda row: row["filingDate"], reverse=True)
        recent = {field: [row[field] for row in entries] for field in SUBMISSION_FIELDS}
        payloads[ticker] = {
            "cik": companies[ticker]["cik"].lstrip("0"),
            "name": companies[ticker]["name"],
            "fixture_note": "Reduced test fixture; annual filings only",
            "filings": {"recent": recent, "files": []},
        }
    return payloads


def write_fixture(model_path: Path, destination: Path) -> dict[str, str]:
    model = json.loads(model_path.read_text(encoding="utf-8"))
    companies = {row["ticker"]: row for row in model["companies"]}
    groups = {
        "companyfacts": build_companyfacts(model["evidence"], companies),
        "submissions": build_submissions(model["filings"], companies),
    }
    hashes = {}
    for folder, payloads in groups.items():
        (destination / folder).mkdir(parents=True, exist_ok=True)
        for ticker, payload in sorted(payloads.items()):
            name = f"{folder}/CIK{companies[ticker]['cik']}.json"
            data = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
            (destination / name).write_bytes(data)
            hashes[name] = hashlib.sha256(data).hexdigest()
    (destination / "sha256.json").write_text(json.dumps(hashes, indent=2, sort_keys=True) + "\n")
    return hashes


if __name__ == "__main__":
    model_arg = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_MODEL
    destination_arg = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_DESTINATION
    written = write_fixture(model_arg, destination_arg)
    print(f"Wrote {len(written)} fixture files to {destination_arg}")
