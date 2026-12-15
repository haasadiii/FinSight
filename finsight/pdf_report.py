"""Optional PDF reports from a selected run; ReportLab dependency is isolated."""

from xml.sax.saxutils import escape


def issuer_report(model, ticker, period_end, path):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(name="FSBody", fontSize=9, leading=12, textColor=colors.HexColor("#172e42"))
    )
    styles.add(
        ParagraphStyle(
            name="FSHead",
            fontSize=20,
            leading=24,
            textColor=colors.HexColor("#172e42"),
            spaceAfter=12,
        )
    )
    styles.add(
        ParagraphStyle(
            name="FSTable", fontSize=7.8, leading=10, textColor=colors.HexColor("#172e42")
        )
    )

    def P(s):
        return Paragraph(escape(str(s)), styles["FSBody"])

    def H(s):
        return Paragraph(escape(str(s)), styles["Heading2"])

    def T(s):
        return Paragraph(escape(str(s)), styles["FSTable"])

    period = next(
        x for x in model["periods"] if x["ticker"] == ticker and x["period_end"] == period_end
    )
    company = next(x for x in model["companies"] if x["ticker"] == ticker)
    facts = [
        x
        for x in model["standardized_facts"]
        if x["ticker"] == ticker and x["period_end"] == period_end
    ]
    audit = [
        x for x in model["audit_results"] if x["ticker"] == ticker and x["period_end"] == period_end
    ]
    raw = {x["fact_id"]: x for x in model["evidence"]}
    ratios = [
        x
        for x in model["advanced_ratios"]
        if x["ticker"] == ticker and x["period_end"] == period_end
    ]

    def table(headers, rows, widths):
        data = [[T(x) for x in headers]] + [[T(x) for x in r] for r in rows]
        t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dceae9")),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#f2f6f8")],
                    ),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        return t

    def value(x, u):
        return (
            "Unavailable"
            if x in (None, "")
            else f"{float(x) / 1e9:,.3f} bn"
            if u == "USD"
            else f"{float(x):,.4f}"
        )

    story = [
        Paragraph("FinSight 4 | Issuer report", styles["FSHead"]),
        P(company["name"] + " | " + ticker + " | FY" + str(period["fiscal_year"])),
        Spacer(1, 6),
        P(
            f"Fiscal period {period['period_start']} – {period_end}; cutoff {model['meta']['as_of']}; {model['meta']['policy']} policy."
        ),
        P(
            "Independent AI-assisted portfolio project by Hamid Asadi, University of Luxembourg. Reported values sourced from SEC Companyfacts; no assurance or investment advice."
        ),
        Spacer(1, 10),
    ]
    for stmt in dict.fromkeys(x["statement"] for x in facts):
        story += [
            H(stmt.replace("_", " ").title() + " statement"),
            table(
                ["Metric", "Reported value", "Unit", "Supplying accession"],
                [
                    [
                        x["metric"].replace("_", " "),
                        value(x["value"], x["unit"]),
                        x["unit"],
                        raw.get(x["fact_id"], {}).get("accession", "—"),
                    ]
                    for x in facts
                    if x["statement"] == stmt
                ],
                [60, 36, 23, 55],
            ),
            Spacer(1, 8),
        ]
    story += [
        PageBreak(),
        H("Analytical audit results"),
        P(
            "PASS is not audit assurance; FLAG is a review indicator; NOT_TESTED reflects missing or incompatible evidence."
        ),
        table(
            ["Procedure", "Status", "Observed / threshold (raw)", "Rationale"],
            [
                [
                    q["procedure"],
                    q["status"],
                    f"{q['observed']} / {q['threshold']}"
                    if q["observed"] is not None
                    else "Not tested",
                    q["rationale"],
                ]
                for q in audit
            ],
            [21, 26, 38, 89],
        ),
        H("Additional ratios"),
        table(
            ["Metric", "Value", "Formula / scope"],
            [[x["metric"], value(x["value"], x["unit"]), x["formula"]] for x in ratios],
            [45, 31, 98],
        ),
        P(
            "See application evidence drill-down and working papers for exact source pointers, hashes, selection decisions and underlying SEC observations."
        ),
    ]
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=16 * mm,
        title="FinSight 4 issuer report",
    )
    doc.build(story)
