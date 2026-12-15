"""Hypothetical one-year scenario model anchored on reported revenue.

Scenario outputs are educational what-if calculations. They are not forecasts,
actual results or investment advice.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# (label, growth shift, operating-margin shift) applied around the base case.
SCENARIO_SHIFTS = (
    ("Downside", -0.05, -0.02),
    ("Base", 0, 0),
    ("Upside", 0.05, 0.02),
)


@dataclass(frozen=True)
class Assumptions:
    """User-adjustable scenario inputs, all expressed as fractions except debt (USD)."""

    growth: float = 0
    margin: float = 0.20
    ocf_margin: float = 0.20
    capex_share: float = 0.08
    incremental_wc_share: float = 0.05
    debt: float = 0
    interest_rate: float = 0

    def __post_init__(self) -> None:
        values = (
            self.growth,
            self.margin,
            self.ocf_margin,
            self.capex_share,
            self.incremental_wc_share,
            self.debt,
            self.interest_rate,
        )
        if not all(type(v) in (float, int) and math.isfinite(v) for v in values):
            raise ValueError("Finite numeric assumptions required")
        within_range = (
            -0.9 <= self.growth <= 2
            and -1 <= self.margin <= 1
            and -1 <= self.ocf_margin <= 1
            and 0 <= self.capex_share <= 1
            and -1 <= self.incremental_wc_share <= 1
            and 0 <= self.debt <= 1e15
            and 0 <= self.interest_rate <= 1
        )
        if not within_range:
            raise ValueError("Assumption out of range")


def scenarios(revenue: float | None, assumptions: Assumptions = Assumptions()) -> list[dict]:
    """Return downside, base and upside cases for a positive reported revenue anchor."""
    if revenue is None or not math.isfinite(revenue) or revenue <= 0:
        raise ValueError("Positive historical revenue required")

    result = []
    for label, growth_shift, margin_shift in SCENARIO_SHIFTS:
        growth = max(-0.99, assumptions.growth + growth_shift)
        margin = assumptions.margin + margin_shift
        projected_revenue = revenue * (1 + growth)
        operating_income = projected_revenue * margin
        operating_cash_flow = projected_revenue * assumptions.ocf_margin
        capex = projected_revenue * assumptions.capex_share
        incremental_wc = (projected_revenue - revenue) * assumptions.incremental_wc_share
        interest = assumptions.debt * assumptions.interest_rate
        result.append(
            dict(
                scenario=label,
                anchor_revenue=revenue,
                growth=growth,
                operating_margin=margin,
                revenue=projected_revenue,
                operating_income=operating_income,
                ocf_before_incremental_wc=operating_cash_flow,
                capex=capex,
                incremental_wc=incremental_wc,
                cash_proxy=operating_cash_flow - capex - incremental_wc,
                assumed_debt=assumptions.debt,
                interest_rate=assumptions.interest_rate,
                interest_expense=interest,
                operating_less_interest=operating_income - interest,
                classification="HYPOTHETICAL",
            )
        )
    return result
