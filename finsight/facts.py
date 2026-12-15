"""Extract exact fiscal periods, preserve raw facts, select conservative evidence."""

from __future__ import annotations

import collections
import csv
import hashlib
import json
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .sec_client import API, SecClient

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def read_json(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


COMPANIES = read_json("companies.json")
MAPPING = read_json("taxonomy.json")
THRESHOLDS = read_json("thresholds.json")


def read_csv(path):
    with Path(path).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def days(start, end):
    return (date.fromisoformat(end) - date.fromisoformat(start)).days + 1


def period_class(start, end):
    if not end:
        return "invalid"
    try:
        date.fromisoformat(end)
        if not start:
            return "instant"
        n = days(start, end)
    except (TypeError, ValueError):
        return "invalid"
    if 350 <= n <= 380:
        return "annual_duration_candidate"
    if 75 <= n <= 110:
        return "quarter_duration_candidate"
    if 150 <= n <= 295:
        return "multi_quarter_or_ytd_candidate"
    return "other_duration" if n > 0 else "invalid"


def make_periods(ticker, filings, as_of, years=5):
    eligible = [
        r
        for r in filings
        if r["form"] == "10-K"
        and r["reportDate"]
        and r["filingDate"] <= as_of
        and r["reportDate"] <= as_of
    ]
    ends = sorted({r["reportDate"] for r in eligible}, reverse=True)[: years + 1]
    if len(ends) != years + 1:
        raise ValueError(
            f"{ticker}: need {years + 1} distinct annual ends to align {years} periods"
        )
    result = []
    for i, end in enumerate(ends[:-1]):
        start = (date.fromisoformat(ends[i + 1]) + timedelta(days=1)).isoformat()
        n = days(start, end)
        if not 350 <= n <= 380:
            raise ValueError(
                f"{ticker}: unusual fiscal transition {start}..{end}; manual review required"
            )
        original = min(
            (r for r in eligible if r["reportDate"] == end),
            key=lambda r: (r["filingDate"], r["accessionNumber"]),
        )
        result.append(
            dict(
                ticker=ticker,
                fiscal_year=int(end[:4]),
                period_start=start,
                period_end=end,
                days=n,
                original_accession=original["accessionNumber"],
                original_filed=original["filingDate"],
            )
        )
    return result


def raw_id(row):
    return hashlib.sha256(
        json.dumps(row, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()


def number(value, scale=1, mult=1):
    try:
        if isinstance(value, bool):
            return None
        v = Decimal(str(value)) * Decimal(str(scale)) * Decimal(str(mult))
        if not v.is_finite():
            return None
        # Preserve exact integer dollars; fractional units (EPS) use decimal text in SQL.
        return format(v, "f")
    except (InvalidOperation, ValueError, TypeError):
        return None


def raw_record(**row):
    row["period_class"] = period_class(row.get("period_start"), row.get("period_end"))
    row["normalized_value"] = number(row["reported_value"], row["scale"], row["sign_multiplier"])
    row["fact_id"] = raw_id(row)
    return row


def load_snapshot():
    periods = read_csv(DATA / "snapshot_periods.csv")
    for p in periods:
        p["fiscal_year"] = int(p["fiscal_year"])
        p["days"] = int(p["days"])
        p["original_accession"] = ""
        p["original_filed"] = ""
    filings = read_csv(DATA / "snapshot_filings.csv")
    # The evidence accession is never passed off as the original-year filing.
    orig = {(f["ticker"], f["report_date"]): f for f in filings}
    for p in periods:
        f = orig.get((p["ticker"], p["period_end"]))
        if f:
            p["original_accession"] = f["accession"]
            p["original_filed"] = f["filed"]
    rows = []
    evidence = {(f["ticker"], f["accession"]): f for f in filings}
    for i, r in enumerate(read_csv(DATA / "snapshot_facts.csv")):
        source = evidence.get((r["ticker"], r["accession"]))
        verified = bool(
            source
            and source["filed"] == r["filed"]
            and source["report_date"] == r["source_report_date"]
            and source["filing_url"] == r["source_url"]
            and source["form"] == r["form"]
        )
        rows.append(
            raw_record(
                ticker=r["ticker"],
                metric=r["metric"],
                taxonomy="manual_10k",
                concept=r["metric"],
                reported_label=r["reported_label"],
                period_start=r["period_start"],
                period_end=r["period_end"],
                reported_value=r["reported_value"],
                reported_unit=r["reported_unit"],
                unit=r["unit"],
                scale=int(r["scale"]),
                sign_multiplier=int(r["sign_multiplier"]),
                accession=r["accession"],
                filed=r["filed"],
                form=r["form"],
                source_report_date=r["source_report_date"],
                source_url=r["source_url"],
                filing_url=r["source_url"],
                source_location=r["source_location"],
                extracted_at=r["extracted_date"],
                source_type=r["source_type"],
                raw_json=json.dumps(r, sort_keys=True),
                source_ordinal=i,
                metadata_verified=verified,
            )
        )
    return periods, filings, rows


def extract_companyfacts(ticker, payload, metadata, meta):
    """Keep every observation of mapped US-GAAP tags, including rejected periods/units."""
    if int(payload["cik"]) != int(COMPANIES[ticker]["cik"]):
        raise ValueError("Companyfacts CIK mismatch")
    taxonomy = payload["facts"].get("us-gaap", {})
    rows = []
    for metric, spec in MAPPING.items():
        for concept in spec["concepts"]:
            node = taxonomy.get(concept, {})
            for unit, observations in node.get("units", {}).items():
                for i, obs in enumerate(observations):
                    accession = obs.get("accn", "")
                    f = metadata.get(accession, {})
                    rows.append(
                        raw_record(
                            ticker=ticker,
                            metric=metric,
                            taxonomy="us-gaap",
                            concept=concept,
                            reported_label=node.get("label", concept),
                            period_start=obs.get("start", ""),
                            period_end=obs.get("end", ""),
                            reported_value=obs.get("val"),
                            reported_unit=unit,
                            unit=unit,
                            scale=1,
                            sign_multiplier=1,
                            accession=accession,
                            filed=obs.get("filed", ""),
                            form=obs.get("form", ""),
                            source_report_date=f.get("reportDate", ""),
                            source_url=meta["url"],
                            filing_url=SecClient.filing_url(
                                COMPANIES[ticker]["cik"], accession, f.get("primaryDocument", "")
                            )
                            if accession and f
                            else "",
                            source_location=f"facts.us-gaap.{concept}.units.{unit}[{i}]",
                            extracted_at=meta["extracted_at"],
                            source_type="user_supplied_companyfacts_json"
                            if meta.get("transport") == "user_supplied_json"
                            else "sec_companyfacts_xbrl",
                            raw_json=json.dumps(obs, sort_keys=True),
                            source_ordinal=i,
                            metadata_verified=bool(
                                f
                                and f.get("filingDate") == obs.get("filed")
                                and f.get("form") == obs.get("form")
                            ),
                        )
                    )
    return rows


def acquire_live(client, as_of, years, tickers):
    periods = []
    filings = []
    facts = []
    for ticker in tickers:
        cik = COMPANIES[ticker]["cik"]
        entries = client.submissions(cik, as_of, years)
        p = make_periods(ticker, entries, as_of, years)
        periods.extend(p)
        metadata = {r["accessionNumber"]: r for r in entries}
        eligible = [
            r
            for r in entries
            if r["form"] in ("10-K", "10-K/A")
            and r["filingDate"] <= as_of
            and r["reportDate"] in {x["period_end"] for x in p}
        ]
        for f in sorted(eligible, key=lambda x: (x["filingDate"], x["accessionNumber"])):
            url = client.filing_url(cik, f["accessionNumber"], f["primaryDocument"])
            _, doc_meta = client.get(url, ".html")
            filings.append(
                dict(
                    ticker=ticker,
                    source_fy=int(f["reportDate"][:4]),
                    report_date=f["reportDate"],
                    filed=f["filingDate"],
                    accession=f["accessionNumber"],
                    form=f["form"],
                    filing_url=url,
                    index_url=client.filing_url(cik, f["accessionNumber"]),
                    extracted_date=doc_meta["extracted_at"],
                    source_type="sec_original_filing",
                    sha256=doc_meta["sha256"],
                    cached_file=doc_meta["file"],
                )
            )
        payload, meta = client.json(f"{API}/api/xbrl/companyfacts/CIK{cik}.json")
        facts.extend(extract_companyfacts(ticker, payload, metadata, meta))
    return periods, filings, facts


def select_facts(periods, raw, as_of, policy="latest", strict_aliases=False):
    """Return selected cells, transformation decisions and DQ exceptions.
    No annual observation can be selected using only its FY label or frame.
    """
    log = []
    issues = []
    selected = []
    groups = collections.defaultdict(list)
    target_ends = {(p["ticker"], p["period_end"]) for p in periods}
    for f in raw:
        groups[(f["ticker"], f["metric"], f["period_end"])].append(f)
        if (f["ticker"], f["period_end"]) not in target_ends:
            log.append(
                dict(
                    ticker=f["ticker"],
                    fiscal_year=None,
                    period_end=f["period_end"],
                    metric=f["metric"],
                    fact_id=f["fact_id"],
                    action="exclude",
                    reason="outside_selected_annual_end_dates",
                )
            )

    def record(p, metric, code, detail, ids=(), severity="review"):
        issues.append(
            dict(
                ticker=p["ticker"],
                fiscal_year=p["fiscal_year"],
                period_end=p["period_end"],
                metric=metric,
                code=code,
                severity=severity,
                detail=detail,
                evidence_ids=";".join(ids),
            )
        )

    def decision(f, p, metric, action, reason):
        log.append(
            dict(
                ticker=p["ticker"],
                fiscal_year=p["fiscal_year"],
                period_end=p["period_end"],
                metric=metric,
                fact_id=f["fact_id"] if f else "",
                action=action,
                reason=reason,
            )
        )

    for p in sorted(periods, key=lambda x: (x["ticker"], x["period_end"])):
        for metric, spec in MAPPING.items():
            eligible = []
            for f in groups.get((p["ticker"], metric, p["period_end"]), []):
                reason = ""
                if f["unit"] != spec["unit"]:
                    reason = "unit_mismatch"
                elif not f["filed"] or f["filed"] > as_of:
                    reason = "filed_after_cutoff_or_unknown"
                elif f["form"] not in ("10-K", "10-K/A"):
                    reason = "not_annual_filing"
                elif not f["metadata_verified"]:
                    reason = "filing_metadata_unverified"
                elif (
                    not f["source_report_date"]
                    or f["source_report_date"] < p["period_end"]
                    or f["filed"] < f["source_report_date"]
                ):
                    reason = "invalid_filing_period"
                elif spec["kind"] == "instant" and f["period_start"]:
                    reason = "instant_required"
                elif spec["kind"] == "duration" and (
                    f["period_start"] != p["period_start"]
                    or f["period_class"] != "annual_duration_candidate"
                ):
                    reason = "exact_annual_duration_required"
                elif f["normalized_value"] is None:
                    reason = "invalid_numeric_value"
                if reason:
                    decision(f, p, metric, "reject", reason)
                    if reason in (
                        "unit_mismatch",
                        "filing_metadata_unverified",
                        "invalid_numeric_value",
                        "invalid_filing_period",
                    ):
                        record(p, metric, reason, reason, [f["fact_id"]])
                else:
                    eligible.append(f)
            # Keep raw facts; collapse identical duplicate observations only for selection.
            dedup = {}
            by_concept = collections.defaultdict(list)
            for f in sorted(eligible, key=lambda x: x["fact_id"]):
                key = (f["accession"], f["concept"], Decimal(f["normalized_value"]))
                if key in dedup:
                    decision(
                        f, p, metric, "duplicate", "same accession, concept, period, unit and value"
                    )
                    record(
                        p,
                        metric,
                        "duplicate_fact",
                        "Identical candidate; raw preserved",
                        [dedup[key]["fact_id"], f["fact_id"]],
                        "info",
                    )
                else:
                    dedup[key] = f
                    by_concept[f["concept"]].append(f)
            candidates = list(dedup.values())
            for fs in by_concept.values():
                if (
                    len({f["accession"] for f in fs}) > 1
                    and len({Decimal(f["normalized_value"]) for f in fs}) > 1
                ):
                    record(
                        p,
                        metric,
                        "changed_comparative",
                        "Same mapped concept/label, exact period and unit, different filed values. Investigate recast, presentation, or correction; not a confirmed restatement.",
                        [f["fact_id"] for f in sorted(fs, key=lambda x: x["filed"])],
                    )
            if (
                strict_aliases
                and len({f["concept"] for f in candidates}) > 1
                and len({f["accession"] for f in candidates}) > 1
                and len({Decimal(f["normalized_value"]) for f in candidates}) > 1
            ):
                record(
                    p,
                    metric,
                    "changed_alias_comparative",
                    "Different mapped concepts and filed values; accounting basis review required, not a confirmed restatement.",
                    [f["fact_id"] for f in candidates],
                )
            chosen = None
            if candidates:
                # Choose the latest (or first original-period) filing; do not silently fall back past ambiguity.
                if policy == "original":
                    candidates = [
                        f for f in candidates if f["accession"] == p.get("original_accession")
                    ]
                if candidates:
                    selected_date = (max if policy == "latest" else min)(
                        f["filed"] for f in candidates
                    )
                    top = [f for f in candidates if f["filed"] == selected_date]
                    distinct = {Decimal(f["normalized_value"]) for f in top}
                    if len(distinct) > 1:
                        record(
                            p,
                            metric,
                            "ambiguous_latest_fact",
                            "Conflicting values in preferred filing date / aliases; cell quarantined",
                            [f["fact_id"] for f in top],
                        )
                    else:

                        def rank(f, concepts=spec["concepts"]):
                            return (
                                concepts.index(f["concept"]) if f["concept"] in concepts else 0,
                                f["accession"],
                                f["fact_id"],
                            )

                        chosen = min(top, key=rank)
            if chosen:
                selected.append(
                    dict(
                        ticker=p["ticker"],
                        fiscal_year=p["fiscal_year"],
                        period_end=p["period_end"],
                        metric=metric,
                        statement=spec["statement"],
                        unit=spec["unit"],
                        value=chosen["normalized_value"],
                        fact_id=chosen["fact_id"],
                        status="reported",
                    )
                )
                decision(
                    chosen,
                    p,
                    metric,
                    "select",
                    f"{policy}; exact fiscal period; {chosen['concept']}; scale={chosen['scale']}; sign={chosen['sign_multiplier']}",
                )
            else:
                selected.append(
                    dict(
                        ticker=p["ticker"],
                        fiscal_year=p["fiscal_year"],
                        period_end=p["period_end"],
                        metric=metric,
                        statement=spec["statement"],
                        unit=spec["unit"],
                        value=None,
                        fact_id="",
                        status="missing_or_quarantined",
                    )
                )
                record(
                    p,
                    metric,
                    "missing_fact",
                    "No unambiguous eligible observation; NULL (not zero).",
                    "",
                    "high" if spec.get("core") else "info",
                )
                decision(None, p, metric, "null", "no unambiguous eligible observation")
            for f in dedup.values():
                if not chosen or chosen["fact_id"] != f["fact_id"]:
                    decision(
                        f,
                        p,
                        metric,
                        "not_selected",
                        "alternate filing, policy exclusion, or quarantined candidate",
                    )
    return selected, log, issues
