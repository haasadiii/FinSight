"""Legacy V3 local SEC Companyfacts runner. Kept for reproducibility.

Run with: python -m finsight.legacy.v3_runner --source sources/sec --out outputs/v3_rebuilt
"""

import argparse
import json
from collections import Counter
from pathlib import Path

from .. import analytics as a
from .. import facts as p
from ..reconciliation import (
    MANUAL_BASELINE,
)
from ..reconciliation import (
    compare_with_manual_baseline as compare,
)
from ..sec_client import API, sha256, utc_now
from ..sources import VerifiedLocalClient, acquire_local
from ..storage import write_csv, write_db
from .html_report import dashboard, summary


def run(source, out, as_of="2026-12-14", policy="latest"):
    out = Path(out)
    assert not out.exists(), f"Output already exists: {out}"
    saved = p.MAPPING.copy()
    p.MAPPING.clear()
    p.MAPPING.update(p.read_json("taxonomy_v3.json"))
    try:
        c = VerifiedLocalClient(source)
        pp, ff, rr = acquire_local(c, as_of, 5, list(p.COMPANIES))
        baseline_periods = {
            (x["ticker"], x["period_start"], x["period_end"])
            for x in p.read_csv(MANUAL_BASELINE / "periods.csv")
        }
        actual_periods = {(x["ticker"], x["period_start"], x["period_end"]) for x in pp}
        if actual_periods != baseline_periods:
            raise ValueError(
                "V3 comparison requires the exact V2 fiscal periods; use 2026-12-14 cutoff."
            )
        for f in ff:
            cik = p.COMPANIES[f["ticker"]]["cik"]
            e = next(x for x in c.entries[cik] if x["accessionNumber"] == f["accession"])
            f["source_type"] = e["metadata_basis"]
            f["metadata_url"] = e.get("metadata_url", f"{API}/submissions/CIK{cik}.json")
        # Keep raw observations with source bytes hash and exact JSON pointer; no date of download invented.
        for r in rr:
            r["source_sha256"] = c.manifest[r["source_url"]]["sha256"]
        selected, log, issues = p.select_facts(pp, rr, as_of, policy, strict_aliases=True)
        analytics, tests = a.analyze(pp, selected, issues)
        a.add_extended_procedures(analytics, tests, selected, rr, issues)
        # Audit checks use conservative reported metrics; separate scope extensions are not substituted.
        for q in tests:
            if q["procedure"] == "CFS-01":
                q["rationale"] += (
                    " Restricted cash change includes FX; broad FX tag may include disposal groups. Same accession required."
                )
        comp = compare(selected, rr, log)
        tables = dict(
            companies=[dict(ticker=t, **x) for t, x in p.COMPANIES.items()],
            periods=pp,
            filings=ff,
            raw_facts=rr,
            standardized_facts=selected,
            transformation_log=log,
            dq_issues=issues,
            analytics=analytics,
            audit_results=tests,
            coverage=a.coverage(selected),
            v2_v3_comparison=comp,
        )
        meta = dict(
            version="3.0.0",
            as_of=as_of,
            mode="local",
            policy=policy,
            years=5,
            run_utc=utc_now(),
            tickers=list(p.COMPANIES),
            counts={k: len(v) for k, v in tables.items()},
            selected_count=sum(x["value"] is not None for x in selected),
            legacy_selected=sum(x["value"] is not None and x["metric"] in saved for x in selected),
            legacy_expected=25 * len(saved),
            test_counts=dict(Counter(x["status"] for x in tests)),
            comparison_counts=dict(Counter(x["status"] for x in comp)),
            sec_cache_manifest=c.manifest,
            baseline_sha256={
                k: sha256((MANUAL_BASELINE / k).read_bytes())
                for k in (
                    "standardized_facts.csv",
                    "raw_facts.csv",
                    "periods.csv",
                    "run_manifest.json",
                )
            },
            input_sha256={
                x.name: sha256(x.read_bytes()) for x in sorted(p.DATA.iterdir()) if x.is_file()
            },
        )
        out.mkdir(parents=True)
        for k, rows in tables.items():
            write_csv(out / (k + ".csv"), rows)
        write_db(out / "finsight.sqlite", tables, meta)
        dashboard(out / "dashboard.html", tables, meta)
        # Offline discrepancy explorer, appended without external scripts.
        import html

        dash = out / "dashboard.html"
        page = dash.read_text()
        cmp = [x for x in comp if x["status"] in ("DIFFERENT", "V2_ONLY", "NEW_XBRL")]
        heads = [
            "ticker",
            "period_end",
            "metric",
            "v2_value",
            "v3_value",
            "status",
            "investigation",
        ]
        block = (
            "<section><h2>V2 to V3 evidence reconciliation</h2><p>Separate original evidence retained. See comparison CSV for candidate IDs.</p><div class=scroll><table><thead><tr>"
            + "".join("<th>" + html.escape(k) + "</th>" for k in heads)
            + "</tr></thead><tbody>"
            + "".join(
                "<tr>" + "".join("<td>" + html.escape(str(x[k])) + "</td>" for k in heads) + "</tr>"
                for x in cmp
            )
            + "</tbody></table></div></section>"
        )
        dash.write_text(
            page.replace("<h1>FinSight</h1>", "<h1>FinSight 3.0</h1>").replace(
                "<footer>", block + "<footer>"
            )
        )
        summary(out / "audit_summary.md", tables, meta)
        meta["output_sha256"] = {
            x.name: sha256(x.read_bytes()) for x in out.iterdir() if x.is_file()
        }
        (out / "run_manifest.json").write_text(json.dumps(meta, indent=2, sort_keys=True))
        print(
            json.dumps(
                {
                    k: meta[k]
                    for k in ("counts", "selected_count", "test_counts", "comparison_counts")
                },
                indent=2,
            )
        )
        return meta
    finally:
        p.MAPPING.clear()
        p.MAPPING.update(saved)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["local"], default="local")
    ap.add_argument("--source", default="sources/sec")
    ap.add_argument("--out", default="outputs/v3_rebuilt")
    ap.add_argument("--as-of", default="2026-12-14")
    ap.add_argument("--policy", choices=["latest", "original"], default="latest")
    args = ap.parse_args()
    run(args.source, args.out, args.as_of, args.policy)


if __name__ == "__main__":
    main()
