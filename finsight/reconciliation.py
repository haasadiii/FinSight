"""Reconcile XBRL-selected values with the independent manual 10-K baseline.

The manual baseline (data/manual_baseline) holds values transcribed from the
original 10-K statements. Each XBRL cell is compared with it, and differences
are explained rather than silently overwritten. Output columns keep the
historical names v2_* (manual baseline) and v3_* (XBRL selection).
"""

from __future__ import annotations

from decimal import Decimal

from . import facts

MANUAL_BASELINE = facts.DATA / "manual_baseline"

STATUS_REASONS = {
    "NEW_METRIC": "Additional distinct-scope taxonomy metric; no V2 comparison",
    "MATCH": "Exact normalized value agreement",
    "NEW_XBRL": "Previously missing; eligible reported fact",
    "BOTH_MISSING": "Neither source selected a value",
    "V2_ONLY": "No unambiguous mapped XBRL selection",
    "DIFFERENT": "Different normalized values; review accounting scope or transcription",
}

# Metrics whose value may legitimately appear under a broader, differently scoped concept.
RELATED_SCOPE = {
    "capex": ["productive_asset_purchases"],
    "ppe_net": ["ppe_including_finance_leases"],
    "long_term_debt_noncurrent": ["debt_and_finance_leases_noncurrent"],
    "fx_cash": ["fx_restricted"],
    "change_cash": ["change_restricted"],
}


def manual_baseline_periods() -> set[tuple[str, str]]:
    return {(x["ticker"], x["period_end"]) for x in facts.read_csv(MANUAL_BASELINE / "periods.csv")}


def _status(key, baseline, manual_value, xbrl_value) -> str:
    if key not in baseline:
        return "NEW_METRIC"
    if manual_value is not None and manual_value == xbrl_value:
        return "MATCH"
    if manual_value is None and xbrl_value is not None:
        return "NEW_XBRL"
    if manual_value is not None and xbrl_value is None:
        return "V2_ONLY"
    if manual_value is None:
        return "BOTH_MISSING"
    return "DIFFERENT"


def compare_with_manual_baseline(selected, raw, log) -> list[dict]:
    """Compare each selected XBRL cell with the manual baseline and explain differences."""
    baseline = {
        (r["ticker"], r["period_end"], r["metric"]): r
        for r in facts.read_csv(MANUAL_BASELINE / "standardized_facts.csv")
    }
    baseline_raw = {r["fact_id"]: r for r in facts.read_csv(MANUAL_BASELINE / "raw_facts.csv")}
    raw_index = {r["fact_id"]: r for r in raw}
    considered = {
        r["fact_id"] for r in log if r["action"] in ("select", "not_selected", "duplicate")
    }
    candidates_by_cell: dict[tuple, list] = {}
    for r in raw:
        if r["fact_id"] in considered:
            candidates_by_cell.setdefault((r["ticker"], r["period_end"], r["metric"]), []).append(r)

    results = []
    for cell in selected:
        key = cell["ticker"], cell["period_end"], cell["metric"]
        manual = baseline.get(key, {})
        manual_value = Decimal(manual["value"]) if manual.get("value") else None
        xbrl_value = Decimal(cell["value"]) if cell["value"] is not None else None
        xbrl_fact = raw_index.get(cell["fact_id"], {})
        manual_fact = baseline_raw.get(manual.get("fact_id"), {})
        candidates = candidates_by_cell.get(key, [])
        matches = [
            r
            for r in candidates
            if manual_value is not None and Decimal(r["normalized_value"]) == manual_value
        ]
        same_filing = [r for r in matches if r["accession"] == manual_fact.get("accession")]

        status = _status(key, baseline, manual_value, xbrl_value)
        reason = STATUS_REASONS[status]
        if status in ("DIFFERENT", "V2_ONLY"):
            if same_filing:
                reason = (
                    "V2 value supported by eligible fact in supplying filing; "
                    "selection/scope difference"
                )
            elif matches:
                reason = (
                    "V2 value supported by another eligible filing; comparative/scope difference"
                )
            elif candidates:
                reason += "; eligible alternatives exist but none equal V2"
            else:
                reason += "; no eligible mapped fact"

        # Equal values under an explicitly different scope are reported, never remapped.
        related = [
            r
            for metric in RELATED_SCOPE.get(key[2], [])
            for r in candidates_by_cell.get((key[0], key[1], metric), [])
            if manual_value is not None and Decimal(r["normalized_value"]) == manual_value
        ]
        if status in ("DIFFERENT", "V2_ONLY") and related:
            concepts = ", ".join(sorted({r["concept"] for r in related}))
            reason += (
                f"; equal value under distinct-scope concept {concepts} (not silently remapped)"
            )

        results.append(
            dict(
                ticker=key[0],
                period_end=key[1],
                metric=key[2],
                unit=cell["unit"],
                v2_value=str(manual_value) if manual_value is not None else "",
                v3_value=str(xbrl_value) if xbrl_value is not None else "",
                delta=(
                    str(xbrl_value - manual_value)
                    if manual_value is not None and xbrl_value is not None
                    else ""
                ),
                status=status,
                investigation=reason,
                v2_fact_id=manual.get("fact_id", ""),
                v2_accession=manual_fact.get("accession", ""),
                v2_label=manual_fact.get("reported_label", ""),
                v2_url=manual_fact.get("filing_url", ""),
                v3_fact_id=cell["fact_id"],
                v3_accession=xbrl_fact.get("accession", ""),
                v3_concept=xbrl_fact.get("concept", ""),
                v3_url=xbrl_fact.get("filing_url", ""),
                matching_candidate_ids=";".join(r["fact_id"] for r in matches),
                eligible_candidate_count=len(candidates),
                distinct_scope_candidate_ids=";".join(r["fact_id"] for r in related),
            )
        )
    return results
