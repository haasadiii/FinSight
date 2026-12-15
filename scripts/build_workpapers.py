"""Build the Excel working papers from a full pipeline run and validate every formula.

Requires the artifact_tool spreadsheet engine, which recalculates the workbook so each
Excel formula can be checked against the Python result. That engine is not publicly
installable; the published workbook in deliverables/ was built with it. Without it,
use the prebuilt workbook or the CSV exports.

Usage: python scripts/build_workpapers.py <full_run_dir> [target.xlsx] [validation.json]
"""

import csv
import json
import math
import re
import sys
from pathlib import Path

from artifact_tool import SpreadsheetFile, Workbook

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "outputs/rebuilt")
TARGET = Path(sys.argv[2] if len(sys.argv) > 2 else "deliverables/FinSight_V4_Working_Papers.xlsx")
VALIDATION = Path(sys.argv[3] if len(sys.argv) > 3 else "outputs/workbook_validation.json")


def read(name):
    with (OUT / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def col(i):
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


wb = Workbook.create()
HEADER = {
    "fill": "#18394C",
    "font": {"bold": True, "color": "#FFFFFF"},
    "row_height": 26,
    "wrap_text": True,
}
fmt = '#,##0.00;[Red](#,##0.00);"-"'


def sheet(name, headers, rows, widths=None):
    sh = wb.worksheets.add(name)
    n = len(headers)
    sh.get_range_by_indexes(0, 0, 1, n).values = [headers]
    sh.get_range_by_indexes(0, 0, 1, n).format = HEADER
    if rows:

        def safe(v):
            return (
                "'" + v
                if isinstance(v, str)
                and re.match(r"^\s*[=+@\-]", v)
                and not re.fullmatch(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", v)
                else v
            )

        sh.get_range_by_indexes(1, 0, len(rows), n).values = [[safe(v) for v in r] for r in rows]
    sh.freeze_panes.freeze_rows(1)
    for i, h in enumerate(headers):
        sh.get_range(f"{col(i)}:{col(i)}").format.column_width = (widths or {}).get(h, 19)
    return sh


facts = read("standardized_facts.csv")
raw = {x["fact_id"]: x for x in read("raw_facts.csv")}
ana = read("analytics.csv")
audit = read("audit_results.csv")
idx = {(x["ticker"], x["period_end"], x["metric"]): x for x in facts}
aidx = {(x["ticker"], x["period_end"], x["procedure"]): x for x in audit}
sheet(
    "Read me",
    ["FinSight 4.0 | audit workpapers", "Instructions / interpretation"],
    [
        ["Prepared by", "Hamid Asadi | University of Luxembourg"],
        [
            "Basis",
            "User-supplied genuine SEC Companyfacts JSON, original filing metadata and verified index supplements.",
        ],
        ["Units", "USD raw (not millions); ratios are decimal; EPS is USD/share."],
        [
            "Evidence",
            "Evidence register carries supplying accession, original source and fact ID; blanks are unavailable.",
        ],
        [
            "Formula checks",
            "Workpaper recomputes 15 procedures plus operating margin; independent Python expected values; blank means not tested.",
        ],
        [
            "Review",
            "Audit register contains all 15 procedures and reviewer fields; flags are screening indicators, not misstatements.",
        ],
        [
            "Cash scope",
            "Cash-flow calculation eligible only when engine has confirmed same scope and accession; no assumed FX.",
        ],
        ["Thresholds", "See audit register; illustrative, not engagement materiality."],
        ["Regenerate", "python scripts/build_workpapers_v4.py outputs/v4"],
    ],
    {"FinSight 4.0 | audit workpapers": 32, "Instructions / interpretation": 100},
)
metrics = [
    "assets",
    "liabilities",
    "equity",
    "revenue",
    "cost_of_revenue",
    "gross_profit",
    "operating_cash_flow",
    "investing_cash_flow",
    "financing_cash_flow",
    "fx_cash",
    "change_cash",
    "fx_restricted",
    "change_restricted",
    "income_tax",
    "pretax_income",
    "long_term_debt_noncurrent",
    "current_assets",
    "current_liabilities",
    "inventory",
    "operating_income",
    "net_income",
    "capex",
    "receivables",
]
# Evidence register includes missing cells, thus every input maps to a specific register row.
erows = []
erow = {}
for x in facts:
    f = raw.get(x["fact_id"], {})
    erow[x["ticker"], x["period_end"], x["metric"]] = len(erows) + 2
    erows.append(
        [
            x["ticker"],
            int(x["fiscal_year"]),
            x["period_end"],
            x["metric"],
            float(x["value"]) if x["value"] else None,
            x["unit"],
            x["status"],
            x["fact_id"],
            f.get("accession", ""),
            f.get("filed", ""),
            f.get("filing_url", ""),
            f.get("source_location", ""),
            f.get("source_sha256", ""),
        ]
    )
e = sheet(
    "Evidence",
    [
        "Ticker",
        "FY",
        "Period end",
        "Metric",
        "Normalized value",
        "Unit",
        "Status",
        "Fact ID",
        "Accession",
        "Filed",
        "Source URL",
        "Source location",
        "Source SHA-256",
    ],
    erows,
    {"Metric": 32, "Fact ID": 40, "Source URL": 65, "Source location": 55, "Normalized value": 22},
)
e.get_range(f"E2:E{len(erows) + 1}").set_number_format(fmt)
# Use direct reference for available inputs only (Excel treats blank refs as zero otherwise).
inputs = sheet(
    "Inputs",
    ["Ticker", "FY", "Period end"] + metrics,
    [[r["ticker"], int(r["fiscal_year"]), r["period_end"]] + [None] * len(metrics) for r in ana],
)
inputs.get_range(f"D2:{col(len(metrics) + 2)}{len(ana) + 1}").set_number_format(fmt)
for i, r in enumerate(ana, 2):
    for j, m in enumerate(metrics, 3):
        x = idx[r["ticker"], r["period_end"], m]
        n = erow[r["ticker"], r["period_end"], m]
        if x["value"]:
            inputs.get_cell(i - 1, j).formulas = [
                [f'=IF(ISNUMBER(Evidence!E{n}),Evidence!E{n},"")']
            ]
inputs.get_range(f"D2:{col(len(metrics) + 2)}{len(ana) + 1}").format.font.color = "#008000"
# one row per procedure; each formula links inputs from exact period, compare to Python result.
work = []
formulas = []
expected = []
for i, r in enumerate(ana, 2):
    t, end = r["ticker"], r["period_end"]
    ref = lambda m: f"Inputs!{col(metrics.index(m) + 3)}{i}"

    def calc(ms, expression, den=None):
        refs = [ref(m) for m in ms]
        gate = f"COUNT({','.join(refs)})={len(refs)}"
        gate = f"AND({gate},{ref(den)}>0)" if den else gate
        return f'=IF({gate},{expression},"")'

    specs = [
        (
            "BAL-01",
            ["assets", "liabilities", "equity"],
            f"{ref('assets')}-{ref('liabilities')}-{ref('equity')}",
            None,
        ),
        (
            "INC-01",
            ["revenue", "cost_of_revenue", "gross_profit"],
            f"{ref('revenue')}-{ref('cost_of_revenue')}-{ref('gross_profit')}",
            None,
        ),
        ("LEV-01", ["liabilities", "equity"], f"{ref('liabilities')}/{ref('equity')}", "equity"),
        (
            "LEV-02",
            ["long_term_debt_noncurrent", "assets"],
            f"{ref('long_term_debt_noncurrent')}/{ref('assets')}",
            "assets",
        ),
        (
            "TAX-01",
            ["income_tax", "pretax_income"],
            f"{ref('income_tax')}/{ref('pretax_income')}",
            "pretax_income",
        ),
        (
            "ANA-06",
            ["current_assets", "current_liabilities"],
            f"{ref('current_assets')}/{ref('current_liabilities')}",
            "current_liabilities",
        ),
        ("ANA-05", [], None, None),
    ]
    # ANA-05 not included in formula check, replace with cash + operating margin (ratio from analytics).
    specs = specs[:-1]
    for code, ms, expr, den in specs:
        a = aidx[t, end, code]
        obs = float(a["observed"]) if a["observed"] else None
        work.append(
            [t, int(r["fiscal_year"]), end, code, a["status"], None, obs, None, a["evidence_ids"]]
        )
        formulas.append(calc(ms, expr, den) if a["status"] != "NOT_TESTED" else '=IF(TRUE,"",0)')
        expected.append(obs)
    a = aidx[t, end, "CFS-01"]
    obs = float(a["observed"]) if a["observed"] else None
    scope = (
        "cash"
        if idx[t, end, "fx_cash"]["fact_id"] in a["evidence_ids"].split(";")
        and idx[t, end, "fx_cash"]["fact_id"]
        else "restricted"
    )
    ms = [
        "operating_cash_flow",
        "investing_cash_flow",
        "financing_cash_flow",
        "fx_" + scope,
        "change_" + scope,
    ]
    expr = "+".join(ref(m) for m in ms[:-1]) + "-" + ref(ms[-1])
    work.append(
        [t, int(r["fiscal_year"]), end, "CFS-01", a["status"], None, obs, None, a["evidence_ids"]]
    )
    formulas.append(calc(ms, expr) if obs is not None else '=IF(TRUE,"",0)')
    expected.append(obs)
    ms = ["operating_income", "revenue"]
    obs = float(r["operating_margin"]) if r["operating_margin"] else None
    work.append(
        [
            t,
            int(r["fiscal_year"]),
            end,
            "Operating margin",
            "RATIO",
            None,
            obs,
            None,
            ";".join(idx[t, end, m]["fact_id"] for m in ms),
        ]
    )
    formulas.append(calc(ms, f"{ref('operating_income')}/{ref('revenue')}", "revenue"))
    expected.append(obs)
    # Remaining eight audit procedures: exact prior period and peer membership gated by engine status.
    prev = next(
        (
            (j, x)
            for j, x in enumerate(ana, 2)
            if x["ticker"] == t
            and x["period_end"] < end
            and (int(r["fiscal_year"]) - int(x["fiscal_year"])) == 1
        ),
        None,
    )

    def prevref(m):
        return f"Inputs!{col(metrics.index(m) + 3)}{prev[0]}" if prev else "0"

    def growth(m):
        return f"({ref(m)}/{prevref(m)}-1)"

    def margin(j):
        return f"(Inputs!{col(metrics.index('operating_income') + 3)}{j}/Inputs!{col(metrics.index('revenue') + 3)}{j})"

    specs2 = [
        ("ANA-01", growth("revenue")),
        ("ANA-02", f"{margin(i)}-({prevref('operating_income')}/{prevref('revenue')})"),
        ("ANA-03", growth("capex")),
        (
            "ANA-04",
            f"({ref('net_income')}-{ref('operating_cash_flow')})/(({ref('assets')}+{prevref('assets')})/2)",
        ),
        ("ANA-05", f"{ref('operating_cash_flow')}/{ref('net_income')}"),
        ("ANA-07", f"{growth('receivables')}-{growth('revenue')}"),
        ("INV-01", f"{growth('inventory')}-{growth('revenue')}"),
    ]
    peer = aidx[t, end, "PEER-01"]
    peerids = set(peer["evidence_ids"].split(";"))
    ps = [
        j
        for j, x in enumerate(ana, 2)
        if x["ticker"] != t
        and x["period_end"] == end
        and idx[x["ticker"], end, "revenue"]["fact_id"] in peerids
        and idx[x["ticker"], end, "operating_income"]["fact_id"] in peerids
    ]
    specs2.append(
        ("PEER-01", f"{margin(i)}-MEDIAN({','.join(margin(j) for j in ps)})" if ps else "0")
    )
    for code, expr in specs2:
        a = aidx[t, end, code]
        obs = float(a["observed"]) if a["observed"] else None
        work.append(
            [t, int(r["fiscal_year"]), end, code, a["status"], None, obs, None, a["evidence_ids"]]
        )
        formulas.append("=" + expr if obs is not None else '=IF(TRUE,"",0)')
        expected.append(obs)
w = sheet(
    "Formula checks",
    [
        "Ticker",
        "FY",
        "Period end",
        "Procedure",
        "Engine status",
        "Excel calculation",
        "Python expected",
        "Validation",
        "Evidence IDs",
    ],
    work,
    {"Procedure": 25, "Excel calculation": 22, "Python expected": 22, "Evidence IDs": 75},
)
n = len(work) + 1
w.get_range(f"F2:F{n}").formulas = [[x] for x in formulas]
w.get_range(f"H2:H{n}").formulas = [
    [
        f'=IF(COUNT(F{i}:G{i})=0,"BOTH BLANK",IF(COUNT(F{i}:G{i})<>2,"CHECK",IF(ABS(F{i}-G{i})<=MAX(0.00000001,ABS(G{i})*0.000000000001),"MATCH","CHECK")))'
    ]
    for i in range(2, n + 1)
]
w.get_range(f"F2:G{n}").set_number_format('#,##0.0000;[Red](#,##0.0000);"-"')
w.get_range(f"H2:H{n}").conditional_formats.add_custom('=H2="CHECK"', {"fill": "#FECACA"})
headers = [
    "Ticker",
    "FY",
    "Period end",
    "Procedure",
    "Status",
    "Observed",
    "Threshold",
    "Assertion",
    "Rationale",
    "Evidence IDs",
    "Review status",
    "Reviewer",
    "Review notes",
]
rows = [
    [
        r["ticker"],
        int(r["fiscal_year"]),
        r["period_end"],
        r["procedure"],
        r["status"],
        float(r["observed"]) if r["observed"] else None,
        float(r["threshold"]) if r["threshold"] else None,
        r["assertion"],
        r["rationale"],
        r["evidence_ids"],
        r["review_status"],
        r["reviewer"],
        r["review_notes"],
    ]
    for r in audit
]
s = sheet(
    "Audit register",
    headers,
    rows,
    {"Rationale": 65, "Evidence IDs": 75, "Review notes": 40, "Assertion": 30},
)
s.get_range(f"E2:E{len(rows) + 1}").conditional_formats.add_custom(
    '=E2="FLAG"', {"fill": "#FCE2D1"}
)
s.get_range(f"K2:K{len(rows) + 1}").data_validation = {
    "rule": {"type": "list", "values": ["OPEN", "NOT_REQUIRED", "IN_REVIEW", "RESOLVED"]}
}
cmp = read("v2_v3_comparison.csv")
heads = [
    "ticker",
    "period_end",
    "metric",
    "unit",
    "v2_value",
    "v3_value",
    "delta",
    "status",
    "investigation",
    "v2_fact_id",
    "v3_fact_id",
    "v2_url",
    "v3_url",
]
sheet(
    "V2 V3 reconciliation",
    heads,
    [
        [
            float(r[k])
            if k in ("v2_value", "v3_value", "delta") and r[k]
            else (None if k in ("v2_value", "v3_value", "delta") else r[k])
            for k in heads
        ]
        for r in cmp
    ],
    {
        "metric": 32,
        "investigation": 75,
        "v2_url": 55,
        "v3_url": 55,
        "v2_fact_id": 40,
        "v3_fact_id": 40,
    },
)
# Check cached formula engine results, independently compared with exported Python observations.
values = w.get_range(f"F2:H{n}").values
result = {"formula_rows": len(work), "match": 0, "both_blank": 0, "check": 0}
for i, (v, exp, status) in enumerate(values):
    if expected[i] is None and (v is None or v == ""):
        result["both_blank"] += 1
    elif (
        isinstance(v, (int, float))
        and expected[i] is not None
        and math.isclose(v, expected[i], rel_tol=1e-12, abs_tol=1e-8)
    ):
        result["match"] += 1
    else:
        result["check"] += 1

# Additional ratio workpaper: links directly to the selected evidence register.
extra = read("advanced_ratios.csv")
erowid = {
    x["fact_id"]: erow[x["ticker"], x["period_end"], x["metric"]] for x in facts if x["fact_id"]
}
rr = []
formulas = []
expected_extra = []
for x in extra:
    ids = x["evidence_ids"].split(";") if x["evidence_ids"] else []
    refs = [f"Evidence!E{erowid[i]}" for i in ids]
    val = float(x["value"]) if x["value"] else None
    if val is None:
        formula = '=IF(TRUE,"",0)'
    else:
        m = x["metric"]
        r = refs
        if m in ("working_capital", "fcf_narrow"):
            expr = f"{r[0]}-{r[1]}"
        elif m == "liquid_assets_proxy":
            expr = f"({r[0]}+{r[1]})/{r[2]}"
        elif m == "asset_turnover":
            expr = f"{r[0]}/AVERAGE({r[1]},{r[2]})"
        elif m == "earnings_growth":
            expr = f"{r[0]}/{r[1]}-1"
        else:
            expr = f"{r[0]}/{r[1]}"
        formula = "=" + expr
    rr.append(
        [
            x["ticker"],
            x["period_end"],
            x["metric"],
            x["unit"],
            x["status"],
            None,
            val,
            None,
            x["formula"],
            x["reason"],
            x["evidence_ids"],
        ]
    )
    formulas.append([formula])
    expected_extra.append(val)
rs = sheet(
    "Advanced ratios",
    [
        "Ticker",
        "Period end",
        "Metric",
        "Unit",
        "Status",
        "Excel calculation",
        "Python expected",
        "Validation",
        "Formula definition",
        "Eligibility",
        "Evidence IDs",
    ],
    rr,
    {
        "Metric": 32,
        "Formula definition": 65,
        "Eligibility": 45,
        "Evidence IDs": 75,
        "Excel calculation": 22,
        "Python expected": 22,
    },
)
end = len(rr) + 1
rs.get_range(f"F2:F{end}").formulas = formulas
rs.get_range(f"H2:H{end}").formulas = [
    [
        f'=IF(COUNT(F{i}:G{i})=0,"BOTH BLANK",IF(COUNT(F{i}:G{i})<>2,"CHECK",IF(ABS(F{i}-G{i})<=MAX(0.00000001,ABS(G{i})*0.000000000001),"MATCH","CHECK")))'
    ]
    for i in range(2, end + 1)
]
rs.get_range(f"F2:G{end}").set_number_format('#,##0.0000;[Red](#,##0.0000);"-"')
rs.get_range(f"H2:H{end}").conditional_formats.add_custom('=H2="CHECK"', {"fill": "#FECACA"})
rv = rs.get_range(f"F2:H{end}").values
result["advanced_ratio_rows"] = len(extra)
result["advanced_match"] = 0
result["advanced_blank"] = 0
result["advanced_check"] = 0
for (v, _, st), exp in zip(rv, expected_extra):
    if exp is None and (v is None or v == ""):
        result["advanced_blank"] += 1
    elif (
        isinstance(v, (int, float))
        and exp is not None
        and math.isclose(v, exp, rel_tol=1e-12, abs_tol=1e-8)
    ):
        result["advanced_match"] += 1
    else:
        result["advanced_check"] += 1
# Statement grid: all mapped metrics linked to exact evidence rows, including missing cells.
statement_rows = [
    [x["ticker"], x["period_end"], x["statement"], x["metric"], x["unit"], None, x["fact_id"]]
    for x in facts
]
st = sheet(
    "Statements",
    ["Ticker", "Period end", "Statement", "Metric", "Unit", "Reported value", "Fact ID"],
    statement_rows,
    {"Metric": 38, "Reported value": 24, "Fact ID": 40},
)
st.get_range(f"F2:F{len(facts) + 1}").formulas = [
    [f'=IF(ISNUMBER(Evidence!E{i}),Evidence!E{i},"")'] for i in range(2, len(facts) + 2)
]
st.get_range(f"F2:F{len(facts) + 1}").set_number_format(fmt)
# Peer table is descriptive; fiscal dates visible. No aggregate sums of unrelated periods.
peerfields = [
    "ticker",
    "period_end",
    "revenue",
    "revenue_yoy",
    "operating_margin",
    "net_margin",
    "fcf_proxy",
    "cash_conversion",
    "capex_revenue",
    "liabilities_equity",
    "current_ratio",
    "peer_operating_margin_median",
    "peer_count",
    "peer_margin_gap",
]
sheet(
    "Peer comparison",
    peerfields,
    [
        [
            r[k] if k in ("ticker", "period_end") else float(r[k]) if r[k] else None
            for k in peerfields
        ]
        for r in ana
    ],
    {"period_end": 16},
)
quality = read("dq_issues.csv")
qheads = list(quality[0]) if quality else ["ticker", "period_end", "code"]
sheet(
    "Accounting review",
    qheads,
    [[q.get(k, "") for k in qheads] for q in quality],
    {"detail": 80, "evidence_ids": 75, "metric": 35, "code": 32},
)
# Hypothetical scenario worksheet: user-editable assumptions, explicit formula chain, anchored to first available latest issuer revenue.
anchor = next(r for r in reversed(ana) if r["revenue"])
anchor = (
    next(
        (
            r
            for r in ana
            if r["ticker"] == "MSFT"
            and r["period_end"] == max(x["period_end"] for x in ana if x["ticker"] == "MSFT")
            and r["revenue"]
        ),
        anchor,
    )
    if any(x["ticker"] == "MSFT" for x in ana)
    else anchor
)
ar = erow[anchor["ticker"], anchor["period_end"], "revenue"]
sc = sheet(
    "Scenario",
    ["FinSight 4 | hypothetical", "Assumption / value", "Notes"],
    [
        [
            "Historical anchor",
            None,
            anchor["ticker"] + " " + anchor["period_end"] + "; reported revenue USD",
        ],
        ["Revenue growth", 0.0, "Base; downside -5pp and upside +5pp"],
        ["Operating margin", 0.2, "Base; downside -2pp and upside +2pp"],
        ["Pre-WC cash margin", 0.2, "Hypothetical cash flow before incremental working capital"],
        ["Capex share", 0.08, "Share of projected revenue"],
        ["Incremental WC share", 0.05, "Share of revenue change"],
        ["Assumed debt", 0, "User assumption; USD, not reported debt"],
        ["Interest rate", 0, "User assumption"],
        ["Growth shift", 0.05, "Absolute growth sensitivity"],
        ["Margin shift", 0.02, "Absolute margin sensitivity"],
    ],
    {"FinSight 4 | hypothetical": 31, "Assumption / value": 27, "Notes": 75},
)
sc.get_range("B2").formulas = [[f"=Evidence!E{ar}"]]
sc.get_range("B3:B7").set_number_format("0.00%")
sc.get_range("B9:B11").set_number_format("0.00%")
sc.get_range("B3:B11").format.font.color = "#1474B8"
sc.get_range("A13:J13").values = [
    [
        "Scenario",
        "Growth",
        "Margin",
        "Revenue",
        "Operating income",
        "Pre-WC cash",
        "Capex",
        "WC change",
        "Cash proxy",
        "Interest",
    ]
]
sc.get_range("A13:J13").format = HEADER
for row, label, sign in [(14, "Downside", -1), (15, "Base", 0), (16, "Upside", 1)]:
    sc.get_range(f"A{row}").values = [[label]]
    sc.get_range(f"B{row}:J{row}").formulas = [
        [
            f"=MAX(-0.99,$B$3+({sign})*$B$10)",
            f"=$B$4+({sign})*$B$11",
            f"=$B$2*(1+B{row})",
            f"=D{row}*C{row}",
            f"=D{row}*$B$5",
            f"=D{row}*$B$6",
            f"=(D{row}-$B$2)*$B$7",
            f"=F{row}-G{row}-H{row}",
            "=$B$8*$B$9",
        ]
    ]
sc.get_range("B14:C16").set_number_format("0.00%")
sc.get_range("D14:J16").set_number_format(fmt)
sc.get_range("D:J").format.column_width = 22
# independent Python arithmetic against spreadsheet cached results
actual = sc.get_range("D14:J16").values
v = float(anchor["revenue"])
result["scenario_cells"] = 21
result["scenario_match"] = 0
for row, shift, mshift in zip(actual, [-0.05, 0, 0.05], [-0.02, 0, 0.02]):
    r = v * (1 + shift)
    op = r * (0.2 + mshift)
    cf = r * 0.2
    cap = r * 0.08
    wc = (r - v) * 0.05
    expected_s = [r, op, cf, cap, wc, cf - cap - wc, 0]
    result["scenario_match"] += sum(
        isinstance(a, (float, int)) and math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-6)
        for a, b in zip(row, expected_s)
    )
result["statement_cells"] = len(facts)
sv = st.get_range(f"F2:F{len(facts) + 1}").values
result["statement_match"] = sum(
    (not f["value"] and v[0] in ("", None))
    or (
        bool(f["value"])
        and isinstance(v[0], (int, float))
        and math.isclose(v[0], float(f["value"]), rel_tol=1e-12, abs_tol=1e-8)
    )
    for f, v in zip(facts, sv)
)
print(result)
VALIDATION.parent.mkdir(parents=True, exist_ok=True)
VALIDATION.write_text(json.dumps(result, indent=2) + "\n")
if (
    result["check"]
    or result["advanced_check"]
    or result["scenario_match"] != 21
    or result["statement_match"] != len(facts)
):
    raise RuntimeError("Workbook formula validation failed")
if TARGET.name == "FinSight_V4_Working_Papers.xlsx":
    try:
        wb.render({"sheet_name": "Scenario", "range": "A13:J16", "scale": 0.9}).save(
            "/tmp/finsight_v4_workpaper_preview.png"
        )
    except Exception as e:
        print("Optional render failed", type(e).__name__)
TARGET.parent.mkdir(parents=True, exist_ok=True)
SpreadsheetFile.export_xlsx(wb).save(str(TARGET))
