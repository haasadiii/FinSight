"""Additional financial ratios and an exploratory historical anomaly screen.

Every ratio records the fact IDs it was calculated from. A ratio is left blank
(status NOT_TESTED) when an input is missing, a denominator is not positive, or
an input is affected by an unresolved comparative change. These ratios never
change audit outcomes.
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, timedelta
from statistics import median

# Data-quality codes that make a reported value unsafe to use in a ratio.
CHANGED_COMPARATIVE_CODES = {
    "changed_comparative",
    "changed_alias_comparative",
    "ambiguous_latest_fact",
}

# (name, input metrics, formula description, unit)
# fmt: off
RATIO_SPECS = [
    ("gross_margin_reported", ("gross_profit", "revenue"),
     "Reported gross profit / positive revenue", "ratio"),
    ("working_capital", ("current_assets", "current_liabilities"),
     "Current assets - current liabilities", "USD"),
    ("liquid_assets_proxy", ("cash", "receivables", "current_liabilities"),
     "(Cash + net receivables) / positive current liabilities; "
     "excludes securities, not full quick ratio", "ratio"),
    ("noncurrent_debt_equity", ("long_term_debt_noncurrent", "equity"),
     "Noncurrent debt / positive equity; excludes current debt", "ratio"),
    ("ocf_margin", ("operating_cash_flow", "revenue"),
     "Operating cash flow / positive revenue", "ratio"),
    ("capex_intensity_narrow", ("capex", "revenue"),
     "Narrow PP&E purchases / positive revenue", "ratio"),
    ("productive_asset_intensity", ("productive_asset_purchases", "revenue"),
     "Broader productive asset purchases / positive revenue; distinct scope", "ratio"),
    ("fcf_narrow", ("operating_cash_flow", "capex"),
     "Operating cash flow - narrow PP&E purchases; not universal free cash flow", "USD"),
    ("asset_turnover", ("revenue", "assets"),
     "Revenue / average current and previous annual assets", "ratio"),
    ("earnings_growth", ("net_income",),
     "Net income / previous positive net income - 1", "ratio"),
]
# fmt: on

# Ratios that also need one input from the immediately preceding fiscal year.
PRIOR_YEAR_INPUT = {"asset_turnover": "assets", "earnings_growth": "net_income"}

# Modified Z-score screen (Iglewicz & Hoaglin): 0.6745 * (x - median) / MAD.
MODIFIED_Z_CONSTANT = 0.67448975
MODIFIED_Z_THRESHOLD = 3.5
MIN_PRIOR_OBSERVATIONS = 3
LOOKBACK_YEARS = 4
ANOMALY_NOTE = (
    "Exploratory historical modified Z; at least three eligible earlier observations "
    "and nonzero MAD; |z| > 3.5 heuristic, not audit assurance."
)


def num(value) -> float | None:
    """Convert a stored value to a finite float, or None when blank or invalid."""
    if value is None or value == "":
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _divide(numerator: float, denominator: float) -> float | None:
    return numerator / denominator if denominator > 0 else None


def _calculate(name: str, values: list[float]) -> float | None:
    if name in ("working_capital", "fcf_narrow"):
        return values[0] - values[1]
    if name == "liquid_assets_proxy":
        return _divide(values[0] + values[1], values[2])
    if name == "asset_turnover":
        return _divide(values[0], (values[1] + values[2]) / 2)
    if name == "earnings_growth":
        ratio = _divide(values[0], values[1])
        return ratio - 1 if ratio is not None else None
    return _divide(values[0], values[1])


def _follows_directly(previous_end: str, period_start: str) -> bool:
    return (date.fromisoformat(previous_end) + timedelta(days=1)).isoformat() == period_start


def _modified_z_row(ticker, period_end, current, history) -> dict:
    """Screen this year's operating cash flow margin against up to four prior years."""
    window = history[-LOOKBACK_YEARS:]
    prior_values = [value for _, value, _ in window]
    prior_median = median(prior_values) if len(prior_values) >= MIN_PRIOR_OBSERVATIONS else None
    mad = (
        median(abs(value - prior_median) for value in prior_values)
        if prior_median is not None
        else None
    )
    score = None
    if current["value"] is not None and mad is not None and mad > 0:
        score = MODIFIED_Z_CONSTANT * (current["value"] - prior_median) / mad

    if score is None:
        status = "NOT_TESTED"
    elif abs(score) > MODIFIED_Z_THRESHOLD:
        status = "REVIEW"
    else:
        status = "WITHIN_SCREEN"

    id_groups = [current["evidence_ids"]] + [ids for _, _, ids in window]
    evidence_ids = dict.fromkeys(i for group in id_groups for i in group.split(";") if i)
    return dict(
        ticker=ticker,
        period_end=period_end,
        metric="ocf_margin_modified_z",
        value=score,
        prior_count=len(prior_values),
        prior_median=prior_median,
        mad=mad,
        status=status,
        evidence_ids=";".join(evidence_ids),
        note=ANOMALY_NOTE,
    )


def advanced_ratios(periods: list[dict], selected: list[dict], issues: list[dict]):
    """Return (ratio_rows, anomaly_rows) for every company and fiscal period."""
    facts = {(x["ticker"], x["period_end"], x["metric"]): x for x in selected}
    conflicted = {
        (x["ticker"], x["period_end"], x["metric"])
        for x in issues
        if x["code"] in CHANGED_COMPARATIVE_CODES
    }
    previous_end: dict[str, str] = {}
    ocf_history: dict[str, list] = defaultdict(list)
    ratio_rows: list[dict] = []
    anomaly_rows: list[dict] = []

    for period in sorted(periods, key=lambda x: (x["ticker"], x["period_end"])):
        ticker, period_end = period["ticker"], period["period_end"]
        prior_end = previous_end.get(ticker)
        if prior_end and not _follows_directly(prior_end, period["period_start"]):
            prior_end = None  # gap in the annual series: no prior-year comparison

        for name, metrics, formula, unit in RATIO_SPECS:
            needed = [(period_end, metric) for metric in metrics]
            if name in PRIOR_YEAR_INPUT:
                needed.append((prior_end, PRIOR_YEAR_INPUT[name]))
            inputs = [facts.get((ticker, end, metric), {}) for end, metric in needed]
            values = [num(x.get("value")) for x in inputs]
            evidence_ids = ";".join(x["fact_id"] for x in inputs if x.get("fact_id"))

            value = None
            reason = "Missing input or invalid denominator"
            if any((ticker, end, metric) in conflicted for end, metric in needed):
                reason = "Comparative conflict; review required"
            elif all(v is not None for v in values):
                value = _calculate(name, values)
                if value is not None:
                    reason = "Calculated from selected reported inputs"
            ratio_rows.append(
                dict(
                    ticker=ticker,
                    period_end=period_end,
                    metric=name,
                    value=value,
                    unit=unit,
                    formula=formula,
                    status="CALCULATED" if value is not None else "NOT_TESTED",
                    reason=reason,
                    evidence_ids=evidence_ids,
                )
            )

        # Historical screen on operating cash flow margin only: no peers, no future years.
        current = next(r for r in reversed(ratio_rows) if r["metric"] == "ocf_margin")
        history = ocf_history[ticker]
        anomaly_rows.append(_modified_z_row(ticker, period_end, current, history))
        if current["value"] is not None:
            history.append((period_end, current["value"], current["evidence_ids"]))
        previous_end[ticker] = period_end

    return ratio_rows, anomaly_rows
