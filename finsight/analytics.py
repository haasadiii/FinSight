"""Deterministic analytical procedures, never a fraud or audit opinion."""

from collections import defaultdict
from datetime import date, timedelta
from statistics import median

from .facts import MAPPING, THRESHOLDS


def analyze(periods, selected, issues, thresholds=THRESHOLDS):
    cells = {(x["ticker"], x["period_end"], x["metric"]): x for x in selected}
    changed = {
        (x["ticker"], x["period_end"], x["metric"])
        for x in issues
        if x["code"] == "changed_comparative"
    }
    rows = []
    tests = []
    prior = {}

    def div(a, b):
        return a / b if a is not None and b is not None and b > 0 else None

    def sub(a, b):
        return a - b if a is not None and b is not None else None

    def avg(a, b):
        return (a + b) / 2 if a is not None and b is not None else None

    def growth(a, b):
        x = div(a, b)
        return x - 1 if x is not None else None

    for p in sorted(periods, key=lambda x: (x["ticker"], x["period_end"])):
        t, e = p["ticker"], p["period_end"]
        old = prior.get(t)
        if old and date.fromisoformat(old["period_end"]) + timedelta(days=1) != date.fromisoformat(
            p["period_start"]
        ):
            old = None
        r = {k: p[k] for k in ("ticker", "fiscal_year", "period_start", "period_end", "days")}
        for m in MAPPING:
            v = cells[t, e, m]["value"]
            r[m] = float(v) if v is not None else None

        def o(m):
            return old.get(m) if old else None

        r["gross_profit_proxy"] = sub(r["revenue"], r["cost_of_revenue"])
        for name, num, den in [
            ("gross_margin", "gross_profit_proxy", "revenue"),
            ("operating_margin", "operating_income", "revenue"),
            ("net_margin", "net_income", "revenue"),
            ("cash_conversion", "operating_cash_flow", "net_income"),
            ("current_ratio", "current_assets", "current_liabilities"),
            ("liabilities_assets", "liabilities", "assets"),
            ("capex_revenue", "capex", "revenue"),
        ]:
            r[name] = div(r[num], r[den])
        r["fcf_proxy"] = sub(r["operating_cash_flow"], r["capex"])
        r["roa"] = div(r["net_income"], avg(r["assets"], o("assets")))
        r["roe"] = div(r["net_income"], avg(r["equity"], o("equity")))
        r["accruals_assets"] = div(
            sub(r["net_income"], r["operating_cash_flow"]), avg(r["assets"], o("assets"))
        )
        r["revenue_yoy"] = growth(r["revenue"], o("revenue"))
        r["receivables_yoy"] = growth(r["receivables"], o("receivables"))
        # Do not present a growth comparison over a known reporting-basis change.
        capex_review = (t, e, "capex") in changed or bool(
            old and (t, old["period_end"], "capex") in changed
        )
        r["capex_yoy"] = None if capex_review else growth(r["capex"], o("capex"))
        r["capex_comparability_note"] = (
            "Changed comparative; adjacent trend suppressed pending review"
            if capex_review
            else "Reported purchase line; definition may differ between issuers"
        )
        r["operating_margin_change"] = sub(r["operating_margin"], o("operating_margin"))

        def test(code, assertion, observed, threshold, flag, desc, metrics, compare=False):
            ids = []
            for end in [e] + ([old["period_end"]] if compare and old else []):
                ids.extend(
                    cells[t, end, m]["fact_id"] for m in metrics if cells[t, end, m]["fact_id"]
                )
            tests.append(
                dict(
                    ticker=t,
                    fiscal_year=p["fiscal_year"],
                    period_end=e,
                    procedure=code,
                    assertion=assertion,
                    status="NOT_TESTED" if observed is None else "FLAG" if flag else "PASS",
                    observed=observed,
                    threshold=threshold,
                    rationale=desc,
                    evidence_ids=";".join(dict.fromkeys(ids)),
                    review_status="OPEN" if observed is None or flag else "NOT_REQUIRED",
                    reviewer="",
                    review_notes="",
                )
            )

        h = thresholds
        balance = sub(sub(r["assets"], r["liabilities"]), r["equity"])
        test(
            "BAL-01",
            "Accuracy / completeness",
            balance,
            h["balance_tolerance_usd"],
            balance is not None and abs(balance) > h["balance_tolerance_usd"],
            "Independent reported assets less liabilities and equity; no derived liabilities.",
            ["assets", "liabilities", "equity"],
        )
        gp = sub(r["gross_profit_proxy"], r["gross_profit"])
        test(
            "INC-01",
            "Accuracy",
            gp,
            h["gross_profit_tolerance_usd"],
            gp is not None and abs(gp) > h["gross_profit_tolerance_usd"],
            "Revenue less cost compared with independently reported gross profit.",
            ["revenue", "cost_of_revenue", "gross_profit"],
        )
        for code, field, key, desc, metrics in [
            (
                "ANA-01",
                "revenue_yoy",
                "revenue_yoy_abs",
                "Absolute year-over-year revenue movement.",
                ["revenue"],
            ),
            (
                "ANA-02",
                "operating_margin_change",
                "margin_change_abs",
                "Absolute operating margin change (fraction, not percentage points).",
                ["revenue", "operating_income"],
            ),
            (
                "ANA-03",
                "capex_yoy",
                "capex_yoy_abs",
                "Absolute reported purchase-line growth; suppressed on identified basis change.",
                ["capex"],
            ),
            (
                "ANA-04",
                "accruals_assets",
                "accruals_assets_abs",
                "Absolute total accruals proxy divided by average assets.",
                ["net_income", "operating_cash_flow", "assets"],
            ),
        ]:
            v = r[field]
            limit = h[key]
            test(
                code,
                "Analytical risk indicator",
                v,
                limit,
                v is not None and abs(v) > limit,
                desc,
                metrics,
                True,
            )
        for code, field, key, desc, metrics in [
            (
                "ANA-05",
                "cash_conversion",
                "cash_conversion_min",
                "Operating cash flow / positive net income.",
                ["operating_cash_flow", "net_income"],
            ),
            (
                "ANA-06",
                "current_ratio",
                "current_ratio_min",
                "Current assets / positive current liabilities.",
                ["current_assets", "current_liabilities"],
            ),
        ]:
            v = r[field]
            limit = h[key]
            test(
                code,
                "Analytical risk indicator",
                v,
                limit,
                v is not None and v < limit,
                desc,
                metrics,
            )
        gap = sub(r["receivables_yoy"], r["revenue_yoy"])
        limit = h["receivable_growth_gap"]
        test(
            "ANA-07",
            "Revenue / receivables risk",
            gap,
            limit,
            gap is not None and gap > limit,
            "Receivables growth in excess of revenue growth.",
            ["receivables", "revenue"],
            True,
        )
        rows.append(r)
        prior[t] = r
    return rows, tests


def coverage(selected):
    groups = defaultdict(list)
    for r in selected:
        groups[r["metric"]].append(r)
    return [
        dict(
            metric=m,
            statement=MAPPING[m]["statement"],
            available=sum(x["value"] is not None for x in rs),
            expected=len(rs),
            coverage_pct=round(100 * sum(x["value"] is not None for x in rs) / len(rs), 2),
        )
        for m, rs in groups.items()
    ]


def add_extended_procedures(rows, tests, selected, raw, issues):
    """Add evidence-gated procedures (CFS, LEV, TAX, INV, PEER) and suppress trends over comparative changes."""
    ix = {(x["ticker"], x["period_end"], x["metric"]): x for x in selected}
    ri = {x["fact_id"]: x for x in raw}
    changed = {
        (x["ticker"], x["period_end"], x["metric"])
        for x in issues
        if x["code"]
        in ("changed_comparative", "ambiguous_latest_fact", "changed_alias_comparative")
    }

    def ids(r, ms):
        return [
            ix[r["ticker"], r["period_end"], m]["fact_id"]
            for m in ms
            if ix[r["ticker"], r["period_end"], m]["fact_id"]
        ]

    def clean(r, ms):
        return all((r["ticker"], r["period_end"], m) not in changed for m in ms)

    def div(x, y):
        return x / y if x is not None and y is not None and y > 0 else None

    def emit(r, code, v, limit, flag, desc, evidence):
        tests.append(
            dict(
                ticker=r["ticker"],
                fiscal_year=r["fiscal_year"],
                period_end=r["period_end"],
                procedure=code,
                assertion="Analytical risk indicator",
                status="NOT_TESTED" if v is None else "FLAG" if flag else "PASS",
                observed=v,
                threshold=limit,
                rationale=desc,
                evidence_ids=";".join(dict.fromkeys(evidence)),
                review_status="OPEN" if v is None or flag else "NOT_REQUIRED",
                reviewer="",
                review_notes="",
            )
        )

    prior = {}
    for r in sorted(rows, key=lambda x: (x["ticker"], x["period_end"])):
        t = r["ticker"]
        old = prior.get(t)
        if old and date.fromisoformat(old["period_end"]) + timedelta(days=1) != date.fromisoformat(
            r["period_start"]
        ):
            old = None
        # cash flow changes must use the SAME cash scope, and same supplying filing for all five inputs.
        cf = ["operating_cash_flow", "investing_cash_flow", "financing_cash_flow"]
        v = None
        used = []
        for scope in ("cash", "restricted"):
            ms = cf + ["fx_" + scope, "change_" + scope]
            evidence = ids(r, ms)
            if (
                len(evidence) == 5
                and clean(r, ms)
                and len({ri[i]["accession"] for i in evidence}) == 1
            ):
                if v is not None:
                    v = None
                    used = []
                    break
                v = sum(r[m] for m in ms[:-1]) - r[ms[-1]]
                used = evidence
        r["cash_flow_residual"] = v
        emit(
            r,
            "CFS-01",
            v,
            2e6,
            v is not None and abs(v) > 2e6,
            "CFO + CFI + CFF + FX less independently reported cash change; same scope and accession; missing FX not assumed zero.",
            used,
        )
        for code, field, num, den, limit, desc in [
            (
                "LEV-01",
                "liabilities_equity",
                "liabilities",
                "equity",
                2.0,
                "Total liabilities / positive equity (not interest-bearing debt).",
            ),
            (
                "LEV-02",
                "noncurrent_debt_assets",
                "long_term_debt_noncurrent",
                "assets",
                0.4,
                "Reported noncurrent debt / assets; not total debt.",
            ),
            (
                "TAX-01",
                "effective_tax_rate",
                "income_tax",
                "pretax_income",
                0.35,
                "Tax expense / positive pretax income; flag negative or above 35%; not a tax compliance conclusion.",
            ),
        ]:
            value = div(r[num], r[den]) if clean(r, [num, den]) else None
            r[field] = value
            emit(
                r,
                code,
                value,
                limit,
                value is not None and (value > limit or (code == "TAX-01" and value < 0)),
                desc,
                ids(r, [num, den]),
            )
        ms = ["inventory", "revenue"]
        v = None
        if old and clean(r, ms) and clean(old, ms):
            inv = div(r["inventory"], old["inventory"])
            rev = div(r["revenue"], old["revenue"])
            v = inv - rev if inv is not None and rev is not None else None
        r["inventory_growth_gap"] = v
        emit(
            r,
            "INV-01",
            v,
            0.2,
            v is not None and abs(v) > 0.2,
            "Inventory growth minus revenue growth; absolute gap; no zero imputation.",
            ids(r, ms) + (ids(old, ms) if old else []),
        )
        prior[t] = r
    # Cross-company exploratory screen: same exact year-end, at least two other issuers; no fiscal-year-label joins.
    for r in rows:
        ms = ["revenue", "operating_income"]
        peers = [
            x
            for x in rows
            if x["ticker"] != r["ticker"]
            and x["period_end"] == r["period_end"]
            and abs(x["days"] - r["days"]) <= 7
            and x["operating_margin"] is not None
            and clean(x, ms)
        ]
        med = median(x["operating_margin"] for x in peers) if len(peers) >= 2 else None
        v = (
            r["operating_margin"] - med
            if med is not None and r["operating_margin"] is not None and clean(r, ms)
            else None
        )
        r["peer_operating_margin_median"] = med
        r["peer_count"] = len(peers)
        r["peer_margin_gap"] = v
        emit(
            r,
            "PEER-01",
            v,
            0.15,
            v is not None and abs(v) > 0.15,
            "Exploratory cohort of other issuers with exact year-end and duration within 7 days; median, minimum two peers. Business models differ.",
            ids(r, ms) + [i for x in peers for i in ids(x, ms)],
        )
    # Suppress inherited trend tests across all known comparative changes, not just capex.
    prev = {}
    affected = {
        "ANA-01": ["revenue"],
        "ANA-02": ["revenue", "operating_income"],
        "ANA-03": ["capex"],
        "ANA-04": ["net_income", "operating_cash_flow", "assets"],
        "ANA-07": ["revenue", "receivables"],
    }
    fields = {
        "ANA-01": ["revenue_yoy"],
        "ANA-02": ["operating_margin_change"],
        "ANA-03": ["capex_yoy"],
        "ANA-04": ["accruals_assets"],
        "ANA-07": ["receivables_yoy"],
    }
    ti = {(x["ticker"], x["period_end"], x["procedure"]): x for x in tests}
    for r in sorted(rows, key=lambda x: (x["ticker"], x["period_end"])):
        old = prev.get(r["ticker"])
        for code, ms in affected.items():
            if not clean(r, ms) or (old and not clean(old, ms)):
                q = ti[r["ticker"], r["period_end"], code]
                q.update(
                    status="NOT_TESTED",
                    observed=None,
                    review_status="OPEN",
                    rationale=q["rationale"] + " Comparative change; suppressed pending review.",
                )
                for f in fields[code]:
                    r[f] = None
        prev[r["ticker"]] = r
