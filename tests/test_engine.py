"""Engine tests: synthetic control cases, then a full run on SEC data."""

import base64
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from collections import Counter
from finsight.engine import ROOT, DEFAULT, RunConfig, run
from finsight.ratios import advanced_ratios as extras
from finsight.scenarios import Assumptions, scenarios
from finsight.sec_client import sha256
from finsight.sources import SafeLocalClient, stage_upload
from support import HAS_FULL_SOURCES, SOURCE, normalized_text

RESULT_TABLES = (
    "companies",
    "periods",
    "filings",
    "standardized_facts",
    "analytics",
    "audit_results",
    "dq_issues",
    "coverage",
    "advanced_ratios",
    "anomaly_indicators",
    "v2_v3_comparison",
    "scenario_example",
)


def encode(x):
    return {
        "data": base64.b64encode(x if isinstance(x, bytes) else json.dumps(x).encode()).decode()
    }


class Controls(unittest.TestCase):
    def test_config(self):
        for args in (
            {"as_of": "bad"},
            {"years": 0},
            {"years": True},
            {"policy": "guess"},
            {"tickers": ("INVALID",)},
            {"tickers": ("AAPL", "AAPL")},
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                RunConfig(**args)

    def test_synthetic_scenario(self):
        x = scenarios(100, Assumptions(0.1, 0.2, 0.3, 0.1, 0.2, 20, 0.05))[1]
        self.assertAlmostEqual(x["revenue"], 110)
        self.assertAlmostEqual(x["operating_income"], 22)
        self.assertAlmostEqual(x["cash_proxy"], 20)
        self.assertEqual(x["interest_expense"], 1)
        self.assertEqual(x["classification"], "HYPOTHETICAL")

    def test_invalid_scenario(self):
        for a in (
            {"growth": float("nan")},
            {"interest_rate": 1.1},
            {"debt": -1},
            {"capex_share": 2},
        ):
            with self.assertRaises(ValueError):
                Assumptions(**a)
        with self.assertRaises(ValueError):
            scenarios(None)

    def test_upload_malformed_and_duplicate(self):
        with tempfile.TemporaryDirectory() as d:
            for items in (
                [encode(b"{"), encode({})],
                [encode({"cik": 1, "facts": {"us-gaap": {}}}), encode({})],
                [encode({"cik": 320193, "facts": {"us-gaap": {}}})] * 2,
                [
                    encode({"cik": 320193, "facts": {"us-gaap": {}}}),
                    encode({"cik": 789019, "filings": {"recent": {}}}),
                ],
            ):
                with self.assertRaises((ValueError, KeyError)):
                    stage_upload(items, Path(d) / "sources")

    def test_path_traversal_archive(self):
        with tempfile.TemporaryDirectory() as d:
            s = Path(d) / "submissions"
            s.mkdir()
            (s / "CIK0000320193.json").write_text(
                json.dumps(
                    {
                        "cik": 320193,
                        "filings": {"recent": {}, "files": [{"name": "../../escape.json"}]},
                    }
                )
            )
            with self.assertRaisesRegex(ValueError, "Unsafe archive name"):
                SafeLocalClient(d).submissions("0000320193", "2026-12-14", 5)

    def test_ratio_missing_and_conflict(self):
        ps = [dict(ticker="AAPL", period_start="2023-01-01", period_end="2023-12-31")]
        s = [
            dict(ticker="AAPL", period_end="2023-12-31", metric=m, value=v, fact_id=m)
            for m, v in [
                ("revenue", 100),
                ("operating_cash_flow", 30),
                ("current_assets", 15),
                ("current_liabilities", 0),
            ]
        ]
        rs, an = extras(
            ps,
            s,
            [
                dict(
                    ticker="AAPL",
                    period_end="2023-12-31",
                    metric="operating_cash_flow",
                    code="changed_comparative",
                )
            ],
        )
        ix = {r["metric"]: r for r in rs}
        self.assertIsNone(ix["ocf_margin"]["value"])
        self.assertIsNone(ix["liquid_assets_proxy"]["value"])
        self.assertEqual(ix["working_capital"]["value"], 15)
        self.assertEqual(an[0]["status"], "NOT_TESTED")

    def test_zero_denominator(self):
        ps = [dict(ticker="AAPL", period_start="2023-01-01", period_end="2023-12-31")]
        s = [
            dict(ticker="AAPL", period_end="2023-12-31", metric=m, value=v, fact_id=m)
            for m, v in [("revenue", 0), ("operating_cash_flow", 30)]
        ]
        rs, _ = extras(ps, s, [])
        self.assertIsNone(next(r["value"] for r in rs if r["metric"] == "ocf_margin"))


class GenuineV4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "run"
        cls.meta = run(SOURCE, cls.out)
        cls.model = json.loads((cls.out / "demo.json").read_text())

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_v3_byte_reproduction(self):
        # raw_facts and transformation_log only match with the full bundle (the fixture holds fewer raw rows).
        hashes = json.loads((ROOT / "docs/history/v3_baseline_hashes.json").read_text())
        raw_tables = ("raw_facts.csv", "transformation_log.csv") if HAS_FULL_SOURCES else ()
        for name in (
            "periods.csv",
            "standardized_facts.csv",
            "audit_results.csv",
            "analytics.csv",
            "dq_issues.csv",
            "coverage.csv",
            "v2_v3_comparison.csv",
        ) + raw_tables:
            self.assertEqual(sha256((self.out / name).read_bytes()), hashes[name], name)
        self.assertEqual(self.meta["selected_count"], 768)
        self.assertEqual(self.meta["test_counts"], {"PASS": 244, "FLAG": 43, "NOT_TESTED": 88})

    def test_ratios_independent(self):
        m = next(
            x
            for x in self.model["advanced_ratios"]
            if x["ticker"] == "MSFT"
            and x["period_end"] == "2026-06-30"
            and x["metric"] == "ocf_margin"
        )
        self.assertAlmostEqual(m["value"], 182935 / 331839)
        self.assertEqual(len(m["evidence_ids"].split(";")), 2)

    def test_cutoff_and_original_policy(self):
        target = Path(self.tmp.name) / "earlier"
        meta = run(SOURCE, target, RunConfig("2025-12-31", 1, "original", ("AAPL",)))
        m = json.loads((target / "demo.json").read_text())
        self.assertEqual(m["periods"][0]["period_end"], "2025-09-27")
        self.assertTrue(all(x["filed"] <= "2025-12-31" for x in m["evidence"]))
        self.assertTrue(all(x["filed"] <= "2025-12-31" for x in m["filings"]))
        self.assertTrue(
            all(
                i in {r["fact_id"] for r in m["evidence"]}
                for q in m["dq_issues"]
                for i in q["evidence_ids"].split(";")
                if i
            )
        )
        self.assertTrue(
            all(
                x["accession"] == m["periods"][0]["original_accession"]
                for x in m["evidence"]
                if x["fact_id"] in {s["fact_id"] for s in m["standardized_facts"]}
            )
        )
        self.assertEqual(meta["counts"]["audit_results"], 15)

    def test_actual_upload_pair(self):
        with tempfile.TemporaryDirectory() as d:
            paths = [SOURCE / k / "CIK0000320193.json" for k in ("submissions", "companyfacts")]
            src = Path(d) / "stage"
            ticks = stage_upload([encode(x.read_bytes()) for x in paths], src)
            self.assertEqual(ticks, ("AAPL",))
            self.assertEqual(
                sha256((src / "companyfacts/CIK0000320193.json").read_bytes()),
                sha256(paths[1].read_bytes()),
            )
            m = run(src, Path(d) / "out", RunConfig(years=1, tickers=ticks))
            self.assertEqual(m["counts"]["periods"], 1)

    def test_sql_and_dashboard(self):
        with sqlite3.connect(self.out / "finsight.sqlite") as c:
            self.assertEqual(c.execute("pragma integrity_check").fetchone()[0], "ok")
            self.assertEqual(c.execute("pragma foreign_key_check").fetchall(), [])
            self.assertEqual(
                c.execute(
                    "SELECT SUM(populated),SUM(expected) FROM v_coverage_by_period"
                ).fetchone(),
                (768, 975),
            )
            self.assertEqual(c.execute("SELECT count(*) FROM v_audit_flags").fetchone()[0], 43)
            self.assertEqual(
                c.execute(
                    "SELECT count(*) FROM v_sql_reconciliation WHERE balance_residual=0"
                ).fetchone()[0],
                sum(
                    q["procedure"] == "BAL-01" and q["observed"] == 0
                    for q in self.model["audit_results"]
                ),
            )
        html = (self.out / "dashboard.html").read_text()
        self.assertIn("Standalone offline demonstration", html)
        self.assertIn('"selected_count":768', html)

    def test_evidence_and_anomaly(self):
        ids = {x["fact_id"] for x in self.model["evidence"]}
        self.assertTrue(
            all(
                i in ids
                for k in ("advanced_ratios", "anomaly_indicators", "audit_results")
                for r in self.model[k]
                for i in r["evidence_ids"].split(";")
                if i
            )
        )
        self.assertEqual(len(self.model["advanced_ratios"]), 250)
        self.assertEqual(
            Counter(x["status"] for x in self.model["anomaly_indicators"]),
            {"NOT_TESTED": 15, "WITHIN_SCREEN": 9, "REVIEW": 1},
        )

    def test_reproduces_published_release(self):
        for name in RESULT_TABLES:
            self.assertEqual(
                normalized_text(self.out / f"{name}.csv"),
                normalized_text(DEFAULT / f"{name}.csv"),
                name,
            )
