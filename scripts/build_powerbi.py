"""Build clean Power BI import CSVs and typed M query scripts from an executed run."""

import csv
import json
import sys
from pathlib import Path

src = Path(sys.argv[1] if len(sys.argv) > 1 else "outputs/latest")
dest = Path("powerbi")
(dest / "datasets").mkdir(parents=True, exist_ok=True)
(dest / "m").mkdir(exist_ok=True)


def read(n):
    with (src / (n + ".csv")).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(name, rows, types):
    fields = list(rows[0])
    f = dest / "datasets" / f"{name}.csv"
    with f.open("w", newline="", encoding="utf-8") as o:
        w = csv.DictWriter(o, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    schema = ", ".join('{"' + x + '", ' + types.get(x, "type text") + "}" for x in fields)
    (dest / "m" / f"{name}.m").write_text(f"""let
    Source = Csv.Document(File.Contents(DataFolder & "\\{name}.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Nulls = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Nulls, {{{schema}}}, "en-US")
in
    Typed
""")


def withkey(rows):
    return [dict(period_key=r["ticker"] + "|" + r["period_end"], **r) for r in rows]


write("Companies", read("companies"), {})
periods = withkey(read("periods"))
write(
    "Periods",
    periods,
    {
        "fiscal_year": "Int64.Type",
        "period_start": "type date",
        "period_end": "type date",
        "days": "Int64.Type",
        "original_filed": "type date",
    },
)
raw = {r["fact_id"]: r for r in read("raw_facts")}
facts = withkey(read("standardized_facts"))
write(
    "Facts",
    [
        dict(
            r,
            accession=raw.get(r["fact_id"], {}).get("accession", ""),
            filing_url=raw.get(r["fact_id"], {}).get("filing_url", ""),
            source_location=raw.get(r["fact_id"], {}).get("source_location", ""),
        )
        for r in facts
    ],
    {"value": "type number", "period_end": "type date", "fiscal_year": "Int64.Type"},
)
a = withkey(read("analytics"))
write(
    "Analytics",
    a,
    {
        k: (
            "type date"
            if k in ("period_start", "period_end")
            else "Int64.Type"
            if k in ("days", "fiscal_year", "peer_count")
            else "type number"
        )
        for k in a[0]
        if k not in ("period_key", "ticker", "capex_comparability_note")
    },
)
aud = [
    dict(audit_key=r["period_key"] + "|" + r["procedure"], **r)
    for r in withkey(read("audit_results"))
]
write(
    "Audit",
    aud,
    {
        "fiscal_year": "Int64.Type",
        "period_end": "type date",
        "observed": "type number",
        "threshold": "type number",
    },
)
bridge = [
    dict(
        audit_key=r["period_key"] + "|" + r["procedure"],
        period_key=r["period_key"],
        procedure=r["procedure"],
        fact_id=i,
    )
    for r in aud
    for i in r["evidence_ids"].split(";")
    if i
]
write("AuditEvidence", bridge, {})
needed = {r["fact_id"] for r in facts if r["fact_id"]} | {r["fact_id"] for r in bridge}
comp = withkey(read("v2_v3_comparison"))
write(
    "Reconciliation",
    comp,
    {
        "v2_value": "type number",
        "v3_value": "type number",
        "delta": "type number",
        "period_end": "type date",
        "eligible_candidate_count": "Int64.Type",
    },
)
for r in comp:
    for k in ("matching_candidate_ids", "distinct_scope_candidate_ids"):
        needed.update(i for i in r[k].split(";") if i)
write(
    "Evidence",
    [
        {
            k: r[k]
            for k in (
                "fact_id",
                "ticker",
                "metric",
                "concept",
                "reported_value",
                "reported_unit",
                "normalized_value",
                "accession",
                "filed",
                "filing_url",
                "source_url",
                "source_location",
                "source_type",
                "source_sha256",
            )
        }
        for r in raw.values()
        if r["fact_id"] in needed
    ],
    {"normalized_value": "type number", "filed": "type date"},
)
# schema integrity, no orphan keys or duplicate fact IDs
assert len({r["period_key"] for r in periods}) == len(periods)
assert all(r["fact_id"] in raw for r in bridge)
assert all(r["period_key"] in {p["period_key"] for p in periods} for r in facts + aud + a + comp)
# New ratio and anomaly tables, plus explicit evidence bridges and source provenance.
for name, filename, key in [
    ("AdvancedRatios", "advanced_ratios", "ratio_key"),
    ("AnomalyIndicators", "anomaly_indicators", "anomaly_key"),
]:
    rows = [
        dict(**{key: r["period_key"] + "|" + r["metric"]}, **r) for r in withkey(read(filename))
    ]
    write(
        name,
        rows,
        {
            "period_end": "type date",
            "value": "type number",
            "prior_count": "Int64.Type",
            "prior_median": "type number",
            "mad": "type number",
        },
    )
    links = [
        {key: r[key], "fact_id": i}
        for r in rows
        for i in dict.fromkeys(r["evidence_ids"].split(";"))
        if i
    ]
    write(name + "Evidence", links, {})
    assert len({r[key] for r in rows}) == len(rows) and all(r["fact_id"] in needed for r in links)
    assert all(r["period_key"] in {p["period_key"] for p in periods} for r in rows)
meta = json.loads((src / "run_manifest.json").read_text())
write(
    "SourceManifest",
    [
        dict(
            source_url=url,
            sha256=info["sha256"],
            bytes=info["bytes"],
            transport=info.get("transport", ""),
            expected_hash_verified=str(info.get("expected_hash_verified", "")),
        )
        for url, info in meta["sec_cache_manifest"].items()
    ],
    {"bytes": "Int64.Type"},
)
sce = read("scenario_example")
write(
    "ScenarioExample",
    sce,
    {
        k: "type number"
        for k in sce[0]
        if k not in ("ticker", "period_end", "anchor_fact_id", "scenario", "classification")
    }
    | {"period_end": "type date"},
)
# ScenarioExample disconnected: assumptions and model outputs, never summed with actuals.
assert len({r["audit_key"] for r in aud}) == len(aud)
print("Power BI CSV primary keys, period keys and evidence bridge keys verified")
