"""Legacy V1 command line (manual 10-K snapshot). Kept for reproducibility.

Run with: python -m finsight.legacy.v1_cli --mode snapshot --out outputs/v1_rebuilt
"""

import argparse
import json
import os
import sys
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path

from ..analytics import analyze, coverage
from ..facts import COMPANIES, DATA, acquire_live, load_snapshot, select_facts
from ..sec_client import SecClient, sha256, utc_now
from ..storage import write_csv, write_db
from .html_report import dashboard, summary

LEGACY_VERSION = "1.0.0"


def run(args):
    date.fromisoformat(args.as_of)
    out = Path(args.out).resolve()
    if out.exists():
        raise ValueError(f"Output already exists: {out}; choose a fresh directory.")
    tickers = args.tickers or list(COMPANIES)
    if len(set(tickers)) != len(tickers):
        raise ValueError("Duplicate ticker")
    cache_manifest = {}
    if args.mode == "snapshot":
        if args.as_of != "2026-12-14" or args.years != 5:
            raise ValueError(
                "Snapshot fixed at 2026-12-14, five years. Use live/cache for other periods."
            )
        p, f, r = load_snapshot()
        p = [x for x in p if x["ticker"] in tickers]
        f = [x for x in f if x["ticker"] in tickers]
        r = [x for x in r if x["ticker"] in tickers]
    else:
        client = SecClient(
            Path(args.cache), os.environ.get("SEC_USER_AGENT", ""), offline=args.mode == "cache"
        )
        p, f, r = acquire_live(client, args.as_of, args.years, tickers)
        cache_manifest = client.manifest
    selected, log, issues = select_facts(p, r, args.as_of, args.policy)
    a, tests = analyze(p, selected, issues)
    tables = dict(
        companies=[dict(ticker=t, **COMPANIES[t]) for t in tickers],
        periods=p,
        filings=f,
        raw_facts=r,
        standardized_facts=selected,
        transformation_log=log,
        dq_issues=issues,
        analytics=a,
        audit_results=tests,
        coverage=coverage(selected),
    )
    meta = dict(
        version=LEGACY_VERSION,
        as_of=args.as_of,
        mode=args.mode,
        policy=args.policy,
        years=args.years,
        run_utc=utc_now(),
        tickers=tickers,
        counts={k: len(v) for k, v in tables.items()},
        selected_count=sum(x["value"] is not None for x in selected),
        test_counts=dict(Counter(x["status"] for x in tests)),
        input_sha256={
            x.name: sha256(x.read_bytes()) for x in sorted(DATA.iterdir()) if x.is_file()
        },
        sec_cache_manifest=cache_manifest,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".finsight-") as tmp:
        work = Path(tmp) / "run"
        work.mkdir()
        for k, rows in tables.items():
            write_csv(work / (k + ".csv"), rows)
        write_db(work / "finsight.sqlite", tables, meta)
        dashboard(work / "dashboard.html", tables, meta)
        summary(work / "audit_summary.md", tables, meta)
        meta["output_sha256"] = {
            x.name: sha256(x.read_bytes()) for x in sorted(work.iterdir()) if x.is_file()
        }
        (work / "run_manifest.json").write_text(
            json.dumps(meta, indent=2, sort_keys=True), encoding="utf-8"
        )
        work.rename(out)
    print(
        json.dumps(
            {k: meta[k] for k in ("mode", "counts", "selected_count", "test_counts")}, indent=2
        )
    )
    print(f"Outputs: {out}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode", choices=["snapshot", "live", "cache"], default="snapshot")
    p.add_argument("--as-of", default="2026-12-14")
    p.add_argument("--years", type=int, choices=range(1, 11), default=5)
    p.add_argument("--tickers", nargs="+", choices=list(COMPANIES))
    p.add_argument("--policy", choices=["latest", "original"], default="latest")
    p.add_argument("--out", default="outputs/rebuilt")
    p.add_argument("--cache", default="cache/sec")
    args = p.parse_args()
    try:
        run(args)
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"FinSight stopped: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
