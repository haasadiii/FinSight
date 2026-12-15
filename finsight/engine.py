"""FinSight pipeline: SEC XBRL facts in, evidence-linked audit analytics out.

Steps of one run:
    1. Load SEC Companyfacts/Submissions JSON and hash every source file.
    2. Build exact fiscal periods and select one reported fact per metric,
       quarantining ambiguous or changed comparatives instead of guessing.
    3. Run analytical audit procedures, extra ratios and an anomaly screen.
    4. Reconcile selected values with the independent manual 10-K baseline.
    5. Write CSVs, a SQLite evidence database, an offline dashboard and a
       manifest, cross-checking key figures with independent SQL.

Usage:
    python -m finsight --source sources/sec --out outputs/my_run
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sqlite3
import time
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from . import __version__, analytics, facts
from .ratios import advanced_ratios
from .reconciliation import compare_with_manual_baseline, manual_baseline_periods
from .scenarios import Assumptions, scenarios
from .sec_client import API, sha256, utc_now
from .sources import SafeLocalClient, acquire_local, refresh_sources
from .storage import write_csv, write_db

ROOT = facts.ROOT
CUTOFF = "2026-12-14"
DEFAULT = ROOT / "outputs/latest"
TAXONOMY = facts.read_json("taxonomy_v3.json")

CFS_SCOPE_NOTE = (
    " Restricted cash change includes FX; broad FX tag may include disposal groups."
    " Same accession required."
)

# Tables copied into the compact dashboard model, in display order.
MODEL_TABLES = (
    "companies",
    "periods",
    "filings",
    "standardized_facts",
    "analytics",
    "audit_results",
    "coverage",
    "dq_issues",
    "advanced_ratios",
    "anomaly_indicators",
    "v2_v3_comparison",
    "scenario_example",
)
MODEL_META = (
    "version",
    "as_of",
    "policy",
    "counts",
    "selected_count",
    "test_counts",
    "mode",
    "source_hashes",
)

EVIDENCE_SCHEMA = """
CREATE UNIQUE INDEX ux_advanced_ratios ON advanced_ratios(ticker,period_end,metric);
CREATE UNIQUE INDEX ux_anomaly_indicators ON anomaly_indicators(ticker,period_end,metric);
CREATE TABLE audit_evidence(ticker TEXT,period_end TEXT,procedure TEXT,fact_id TEXT,PRIMARY KEY(ticker,period_end,procedure,fact_id),FOREIGN KEY(ticker,period_end,procedure) REFERENCES audit_results(ticker,period_end,procedure),FOREIGN KEY(fact_id) REFERENCES raw_facts(fact_id));
CREATE TABLE ratio_evidence(ticker TEXT,period_end TEXT,metric TEXT,fact_id TEXT,PRIMARY KEY(ticker,period_end,metric,fact_id),FOREIGN KEY(ticker,period_end,metric) REFERENCES advanced_ratios(ticker,period_end,metric),FOREIGN KEY(fact_id) REFERENCES raw_facts(fact_id));
CREATE TABLE anomaly_evidence(ticker TEXT,period_end TEXT,metric TEXT,fact_id TEXT,PRIMARY KEY(ticker,period_end,metric,fact_id),FOREIGN KEY(ticker,period_end,metric) REFERENCES anomaly_indicators(ticker,period_end,metric),FOREIGN KEY(fact_id) REFERENCES raw_facts(fact_id));
CREATE TABLE source_manifest(source_url TEXT PRIMARY KEY, sha256 TEXT NOT NULL, metadata_json TEXT NOT NULL);
CREATE VIEW v_coverage_by_period AS SELECT ticker,period_end,COUNT(value) populated,COUNT(*) expected FROM standardized_facts GROUP BY ticker,period_end;
CREATE VIEW v_sql_reconciliation AS SELECT ticker,period_end,MAX(CASE WHEN metric='assets' THEN value END)-MAX(CASE WHEN metric='liabilities' THEN value END)-MAX(CASE WHEN metric='equity' THEN value END) balance_residual,MAX(CASE WHEN metric='operating_income' THEN value END)*1.0/NULLIF(MAX(CASE WHEN metric='revenue' THEN value END),0) operating_margin FROM standardized_facts GROUP BY ticker,period_end;"""  # noqa: E501

# Independent SQL formulas used to re-check two Python ratios.
SQL_RATIO_CHECKS = {
    "ocf_margin": "MAX(CASE WHEN metric='operating_cash_flow' THEN value END)*1.0"
    "/NULLIF(MAX(CASE WHEN metric='revenue' THEN value END),0)",
    "working_capital": "MAX(CASE WHEN metric='current_assets' THEN value END)"
    "-MAX(CASE WHEN metric='current_liabilities' THEN value END)",
}


class ValidationError(RuntimeError):
    """An independent cross-check of the outputs did not agree."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValidationError(message)


@dataclass(frozen=True)
class RunConfig:
    """Evidence cutoff, number of fiscal years, selection policy and companies."""

    as_of: str = CUTOFF
    years: int = 5
    policy: str = "latest"
    tickers: tuple[str, ...] = tuple(facts.COMPANIES)

    def __post_init__(self) -> None:
        if date.fromisoformat(self.as_of).isoformat() != self.as_of:
            raise ValueError("Use YYYY-MM-DD cutoff")
        valid_years = type(self.years) is int and 1 <= self.years <= 5
        if self.policy not in ("latest", "original") or not valid_years:
            raise ValueError("Invalid policy or years (1–5)")
        unique = len(set(self.tickers)) == len(self.tickers)
        supported = all(t in facts.COMPANIES for t in self.tickers)
        if not self.tickers or not unique or not supported:
            raise ValueError("Unsupported or duplicate ticker")


# --------------------------------------------------------------------------- run steps


def _load_sources(source: Path, config: RunConfig):
    """Read local SEC files and attach source type and file hash to the records."""
    client = SafeLocalClient(source)
    periods, filings, raw_facts = acquire_local(client, config.as_of, config.years, config.tickers)
    for filing in filings:
        cik = facts.COMPANIES[filing["ticker"]]["cik"]
        entry = next(x for x in client.entries[cik] if x["accessionNumber"] == filing["accession"])
        filing["source_type"] = entry["metadata_basis"]
        filing["metadata_url"] = entry.get("metadata_url", f"{API}/submissions/CIK{cik}.json")
    for fact in raw_facts:
        fact["source_sha256"] = client.manifest[fact["source_url"]]["sha256"]
    return client, periods, filings, raw_facts


def _select(periods, raw_facts, config: RunConfig):
    """Select facts filed on or before the cutoff; later facts stay in raw evidence only."""
    eligible = [r for r in raw_facts if r["filed"] and r["filed"] <= config.as_of]
    selected, log, issues = facts.select_facts(
        periods, eligible, config.as_of, config.policy, strict_aliases=True
    )
    log.extend(
        dict(
            ticker=r["ticker"],
            fiscal_year=None,
            period_end=r["period_end"],
            metric=r["metric"],
            fact_id=r["fact_id"],
            action="exclude",
            reason="filed_after_cutoff_or_unknown",
        )
        for r in raw_facts
        if not r["filed"] or r["filed"] > config.as_of
    )
    return selected, log, issues


def _run_procedures(periods, selected, raw_facts, issues):
    rows, tests = analytics.analyze(periods, selected, issues)
    analytics.add_extended_procedures(rows, tests, selected, raw_facts, issues)
    for test in tests:
        if test["procedure"] == "CFS-01":
            test["rationale"] += CFS_SCOPE_NOTE
    return rows, tests


def _scenario_example(rows, selected) -> list[dict]:
    """Default scenario anchored on the latest Microsoft revenue (or latest available)."""
    candidates = [r for r in rows if r["revenue"] is not None and r["revenue"] > 0]
    if not candidates:
        return []
    by_date = sorted(candidates, key=lambda x: x["period_end"], reverse=True)
    latest = max(candidates, key=lambda x: x["period_end"])
    anchor = next((r for r in by_date if r["ticker"] == "MSFT"), latest)
    revenue_fact = next(
        s["fact_id"]
        for s in selected
        if s["ticker"] == anchor["ticker"]
        and s["period_end"] == anchor["period_end"]
        and s["metric"] == "revenue"
    )
    assumptions = Assumptions()
    return [
        dict(
            ticker=anchor["ticker"],
            period_end=anchor["period_end"],
            anchor_fact_id=revenue_fact,
            ocf_margin_assumption=assumptions.ocf_margin,
            capex_share_assumption=assumptions.capex_share,
            incremental_wc_share_assumption=assumptions.incremental_wc_share,
            **row,
        )
        for row in scenarios(anchor["revenue"], assumptions)
    ]


def _write_evidence_database(path: Path, tables: dict, meta: dict, client) -> None:
    """Write SQLite with evidence bridge tables, then re-check figures with independent SQL."""
    write_db(path, tables, meta)
    with closing(sqlite3.connect(path)) as con, con:
        con.execute("PRAGMA foreign_keys=ON")
        con.executescript(EVIDENCE_SCHEMA)
        bridges = [
            ("audit_evidence", tables["audit_results"], "procedure"),
            ("ratio_evidence", tables["advanced_ratios"], "metric"),
            ("anomaly_evidence", tables["anomaly_indicators"], "metric"),
        ]
        for table, rows, key in bridges:
            con.executemany(
                f"INSERT INTO {table} VALUES (?,?,?,?)",
                [
                    (r["ticker"], r["period_end"], r[key], fact_id)
                    for r in rows
                    for fact_id in dict.fromkeys(r["evidence_ids"].split(";"))
                    if fact_id
                ],
            )
        con.executemany(
            "INSERT INTO source_manifest VALUES (?,?,?)",
            [
                (url, item["sha256"], json.dumps(item, sort_keys=True))
                for url, item in client.manifest.items()
            ],
        )
        _cross_check(con, tables)


def _cross_check(con, tables) -> None:
    unhashed = con.execute(
        "SELECT COUNT(*) FROM raw_facts r LEFT JOIN source_manifest s "
        "ON r.source_url=s.source_url AND r.source_sha256=s.sha256 WHERE s.source_url IS NULL"
    ).fetchone()[0]
    _require(unhashed == 0, "Raw facts without a hashed source file")

    for ticker, period_end, residual, margin in con.execute("SELECT * FROM v_sql_reconciliation"):
        row = next(
            r
            for r in tables["analytics"]
            if r["ticker"] == ticker and r["period_end"] == period_end
        )
        balance_test = next(
            q
            for q in tables["audit_results"]
            if q["ticker"] == ticker
            and q["period_end"] == period_end
            and q["procedure"] == "BAL-01"
        )
        python_margin = row["operating_margin"]
        margins_agree = margin == python_margin or (
            margin is not None
            and python_margin is not None
            and math.isclose(margin, python_margin, rel_tol=1e-12)
        )
        _require(
            residual == balance_test["observed"] and margins_agree,
            f"SQL and Python disagree for {ticker} {period_end}",
        )

    for ratio in tables["advanced_ratios"]:
        if ratio["value"] is None or ratio["metric"] not in SQL_RATIO_CHECKS:
            continue
        # Recalculated from the normalized facts in SQL; the Python value is not reused.
        sql_value = con.execute(
            "SELECT " + SQL_RATIO_CHECKS[ratio["metric"]] + " FROM standardized_facts "
            "WHERE ticker=? AND period_end=?",
            (ratio["ticker"], ratio["period_end"]),
        ).fetchone()[0]
        _require(
            sql_value is not None
            and math.isclose(sql_value, ratio["value"], rel_tol=1e-12, abs_tol=1e-8),
            f"SQL check failed for {ratio['metric']} {ratio['ticker']} {ratio['period_end']}",
        )
    _require(con.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "SQLite integrity")
    _require(not con.execute("PRAGMA foreign_key_check").fetchall(), "SQLite foreign keys")


def compact(tables: dict, meta: dict) -> dict:
    """Dashboard model: results plus only the evidence they reference (filed by the cutoff)."""
    raw = {
        x["fact_id"]: x for x in tables["raw_facts"] if x["filed"] and x["filed"] <= meta["as_of"]
    }
    needed = {x["fact_id"] for x in tables["standardized_facts"] if x["fact_id"]}
    for name in ("audit_results", "dq_issues", "advanced_ratios", "anomaly_indicators"):
        needed |= {i for r in tables[name] for i in r.get("evidence_ids", "").split(";") if i}
    # Keep eligible alternatives and duplicates for the selected periods, not rejected facts.
    decisions = [
        r
        for r in tables["transformation_log"]
        if r["fact_id"] in raw and r["action"] in ("select", "not_selected", "duplicate")
    ]
    needed.update(r["fact_id"] for r in decisions)
    evidence = [raw[i] for i in sorted(needed) if i in raw]
    return {
        **{name: tables[name] for name in MODEL_TABLES},
        "evidence": evidence,
        "decisions": decisions,
        "meta": {key: meta[key] for key in MODEL_META},
    }


def build_html(model: dict, destination, server: bool = False) -> None:
    """Embed the model as escaped JSON in the offline dashboard template."""
    template = (ROOT / "finsight/web/index.html").read_text()
    payload = (
        json.dumps(model, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    page = template.replace("__DATA__", payload).replace(
        "__SERVER__", "true" if server else "false"
    )
    Path(destination).write_text(page, encoding="utf-8")


def _verified_acquisition_metadata(source: Path) -> dict:
    """Keep acquisition metadata only for files whose hash still matches."""
    acquired = json.loads((source / "acquisition_manifest.json").read_text())
    pattern = r"(companyfacts|submissions)/CIK\d{10}(?:-submissions-\d+)?\.json"
    return {
        key: value
        for key, value in acquired.items()
        if isinstance(value, dict)
        and re.fullmatch(pattern, key)
        and (source / key).is_file()
        and value.get("sha256") == sha256((source / key).read_bytes())
    }


# --------------------------------------------------------------------------- public API


def run(source, out, config: RunConfig = RunConfig()) -> dict:
    """Run the full pipeline into a new output folder and return the run manifest."""
    started = time.perf_counter()
    out, source = Path(out), Path(source)
    if out.exists():
        raise ValueError("Output exists; choose a fresh directory")

    # The taxonomy registry is shared module state; swap it in for this run only.
    previous_taxonomy = facts.MAPPING.copy()
    facts.MAPPING.clear()
    facts.MAPPING.update(TAXONOMY)
    try:
        client, periods, filings, raw_facts = _load_sources(source, config)
        selected, log, issues = _select(periods, raw_facts, config)
        rows, tests = _run_procedures(periods, selected, raw_facts, issues)
        ratios, anomalies = advanced_ratios(periods, selected, issues)
        baseline_periods = manual_baseline_periods()
        comparison = compare_with_manual_baseline(
            [x for x in selected if (x["ticker"], x["period_end"]) in baseline_periods],
            raw_facts,
            log,
        )
        tables = dict(
            companies=[dict(ticker=t, **facts.COMPANIES[t]) for t in config.tickers],
            periods=periods,
            filings=filings,
            raw_facts=raw_facts,
            standardized_facts=selected,
            transformation_log=log,
            dq_issues=issues,
            analytics=rows,
            audit_results=tests,
            coverage=analytics.coverage(selected),
            v2_v3_comparison=comparison,
            advanced_ratios=ratios,
            anomaly_indicators=anomalies,
            scenario_example=_scenario_example(rows, selected),
        )
        meta = dict(
            version=__version__,
            as_of=config.as_of,
            policy=config.policy,
            mode="local",
            run_utc=utc_now(),
            counts={name: len(table) for name, table in tables.items()},
            selected_count=sum(x["value"] is not None for x in selected),
            test_counts=dict(Counter(x["status"] for x in tests)),
            source_hashes={url: item["sha256"] for url, item in client.manifest.items()},
            sec_cache_manifest=client.manifest,
        )

        out.mkdir(parents=True)
        for name, table in tables.items():
            write_csv(out / f"{name}.csv", table)
        _write_evidence_database(out / "finsight.sqlite", tables, meta, client)
        model = compact(tables, meta)
        (out / "demo.json").write_text(
            json.dumps(model, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        )
        build_html(model, out / "dashboard.html")

        if (source / "acquisition_manifest.json").is_file():
            meta["provided_acquisition_metadata"] = _verified_acquisition_metadata(source)
        meta["elapsed_seconds"] = time.perf_counter() - started
        meta["output_sha256"] = {
            x.name: sha256(x.read_bytes()) for x in out.iterdir() if x.is_file()
        }
        (out / "run_manifest.json").write_text(json.dumps(meta, indent=2))
        return meta
    finally:
        facts.MAPPING.clear()
        facts.MAPPING.update(previous_taxonomy)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m finsight", description="Run the FinSight SEC XBRL audit analytics pipeline."
    )
    parser.add_argument("--source", default="sources/sec", help="folder with SEC JSON files")
    parser.add_argument("--out", default="outputs/rebuilt", help="new output folder")
    parser.add_argument("--as-of", default=CUTOFF, help="evidence cutoff date (YYYY-MM-DD)")
    parser.add_argument("--years", type=int, default=5, help="fiscal years per company (1-5)")
    parser.add_argument("--policy", choices=["latest", "original"], default="latest")
    parser.add_argument("--tickers", nargs="+", choices=list(facts.COMPANIES))
    parser.add_argument("--refresh", action="store_true", help="download fresh SEC data first")
    parser.add_argument("--cache", default="cache/sec_v4", help="SEC download cache folder")
    args = parser.parse_args(argv)
    config = RunConfig(args.as_of, args.years, args.policy, tuple(args.tickers or facts.COMPANIES))
    if args.refresh:
        refresh_sources(args.source, args.cache, config, os.environ.get("SEC_USER_AGENT", ""))
    print(json.dumps(run(args.source, args.out, config), indent=2))
    return 0
