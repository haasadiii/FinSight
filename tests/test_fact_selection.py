"""Core fact selection, period logic and the legacy V1 snapshot run."""

import unittest
import tempfile
import json
import sqlite3
from pathlib import Path
from contextlib import closing
from finsight.facts import (
    load_snapshot,
    select_facts,
    period_class,
    make_periods,
    raw_record,
    extract_companyfacts,
    number,
)
from finsight.analytics import analyze
from finsight.sec_client import SecClient, sha256
from finsight.legacy.v1_cli import run
from argparse import Namespace

ASOF = "2026-12-14"


class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p, cls.f, cls.r = load_snapshot()
        cls.s, cls.log, cls.issues = select_facts(cls.p, cls.r, ASOF)
        cls.a, cls.tests = analyze(cls.p, cls.s, cls.issues)

    def test_scope_and_core(self):
        self.assertEqual(len(self.p), 25)
        self.assertEqual(len(self.f), 15)
        for m in [
            "revenue",
            "cost_of_revenue",
            "operating_income",
            "net_income",
            "assets",
            "equity",
            "operating_cash_flow",
            "capex",
            "current_assets",
            "current_liabilities",
            "investing_cash_flow",
            "financing_cash_flow",
        ]:
            self.assertEqual(
                sum(r["value"] is not None and r["metric"] == m for r in self.s), 25, m
            )

    def test_lineage(self):
        index = {r["fact_id"]: r for r in self.r}
        self.assertEqual(len(index), len(self.r))
        self.assertTrue(all(r["metadata_verified"] for r in self.r))
        for x in self.s:
            if x["fact_id"]:
                self.assertEqual(x["value"], index[x["fact_id"]]["normalized_value"])

    def test_known_values_and_53_week_year(self):
        ix = {(r["ticker"], r["fiscal_year"], r["metric"]): r["value"] for r in self.s}
        self.assertEqual(ix["AAPL", 2026, "revenue"], "478834000000")
        self.assertEqual(ix["AMZN", 2022, "net_income"], "-2722000000")
        self.assertEqual(ix["META", 2025, "operating_cash_flow"], "115800000000")
        self.assertEqual(
            next(p["days"] for p in self.p if p["ticker"] == "AAPL" and p["fiscal_year"] == 2023),
            371,
        )

    def test_comparative_and_no_invented_liabilities(self):
        self.assertTrue(
            any(
                x["code"] == "changed_comparative"
                and x["ticker"] == "META"
                and x["metric"] == "capex"
                for x in self.issues
            )
        )
        self.assertEqual(
            sum(
                x["status"] == "NOT_TESTED" and x["procedure"] == "BAL-01" and x["ticker"] == "AMZN"
                for x in self.tests
            ),
            5,
        )
        self.assertIsNone(
            next(
                r["capex_yoy"] for r in self.a if r["ticker"] == "META" and r["fiscal_year"] == 2024
            )
        )

    def test_database_and_repeatability(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ["a", "b"]:
                run(
                    Namespace(
                        mode="snapshot",
                        as_of=ASOF,
                        years=5,
                        tickers=None,
                        policy="latest",
                        out=str(Path(d) / name),
                        cache="unused",
                    )
                )
            a, b = Path(d) / "a", Path(d) / "b"
            for file in a.glob("*.csv"):
                self.assertEqual(file.read_bytes(), (b / file.name).read_bytes(), file.name)
            with closing(sqlite3.connect(a / "finsight.sqlite")) as c:
                self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(c.execute("PRAGMA foreign_key_check").fetchall(), [])
                self.assertEqual(
                    c.execute("SELECT COUNT(*) FROM v_statement_lineage").fetchone()[0], 700
                )
            manifest = json.loads((a / "run_manifest.json").read_text())
            self.assertTrue(
                all(sha256((a / k).read_bytes()) == v for k, v in manifest["output_sha256"].items())
            )


class SelectionTests(unittest.TestCase):
    # Deliberately synthetic inputs confined to unit tests, never demo financial data.
    def setUp(self):
        self.p = dict(
            ticker="MSFT",
            fiscal_year=2025,
            period_start="2024-07-01",
            period_end="2025-06-30",
            days=365,
            original_accession="a",
        )

    def fact(self, **changes):
        args = dict(
            ticker="MSFT",
            metric="revenue",
            taxonomy="us-gaap",
            concept="Revenues",
            reported_label="Revenue",
            period_start="2024-07-01",
            period_end="2025-06-30",
            reported_value=100,
            reported_unit="USD",
            unit="USD",
            scale=1,
            sign_multiplier=1,
            accession="a",
            filed="2025-07-30",
            form="10-K",
            source_report_date="2025-06-30",
            source_url="test",
            filing_url="test",
            source_location="test",
            extracted_at="test",
            source_type="synthetic_test_only",
            raw_json="{}",
            source_ordinal=0,
            metadata_verified=True,
        )
        args.update(changes)
        return raw_record(**args)

    def selected(self, facts, policy="latest"):
        s, l, i = select_facts([self.p], facts, ASOF, policy)
        return next(x for x in s if x["metric"] == "revenue"), l, i

    def test_period_classification(self):
        self.assertEqual(period_class("2025-04-01", "2025-06-30"), "quarter_duration_candidate")
        self.assertEqual(period_class("2025-01-01", "2025-06-30"), "multi_quarter_or_ytd_candidate")
        self.assertEqual(period_class("", "2025-06-30"), "instant")

    def test_reject_bad_observations(self):
        s, l, i = self.selected(
            [
                self.fact(),
                self.fact(period_start="2025-04-01", reported_value=999),
                self.fact(unit="EUR"),
                self.fact(filed="2027-01-01"),
                self.fact(form="10-Q"),
                self.fact(metadata_verified=False),
                self.fact(period_start="2024-07-02"),
            ]
        )
        self.assertEqual(s["value"], "100")
        self.assertEqual(sum(x["action"] == "reject" for x in l), 6)

    def test_duplicate_and_conflict(self):
        s, l, i = self.selected([self.fact(), self.fact(source_ordinal=1)])
        self.assertEqual(s["value"], "100")
        self.assertTrue(any(x["code"] == "duplicate_fact" for x in i))
        s, l, i = self.selected([self.fact(), self.fact(reported_value=101)])
        self.assertIsNone(s["value"])
        self.assertTrue(any(x["code"] == "ambiguous_latest_fact" for x in i))

    def test_revision_and_original_policy(self):
        a, b = (
            self.fact(),
            self.fact(
                accession="b",
                filed="2026-07-30",
                source_report_date="2026-06-30",
                reported_value=110,
            ),
        )
        self.assertEqual(self.selected([a, b])[0]["value"], "110")
        self.assertEqual(self.selected([a, b], "original")[0]["value"], "100")

    def test_numbers_and_transition(self):
        self.assertIsNone(number("NaN"))
        self.assertEqual(number("-123", 1000000, -1), "123000000")
        fs = [
            dict(
                form="10-K", reportDate="2023-09-30", filingDate="2023-11-03", accessionNumber="b"
            ),
            dict(
                form="10-K", reportDate="2022-09-24", filingDate="2022-10-28", accessionNumber="a"
            ),
        ]
        self.assertEqual(make_periods("AAPL", fs, ASOF, 1)[0]["days"], 371)

    def test_companyfacts_parser(self):
        obs = {
            "start": "2024-07-01",
            "end": "2025-06-30",
            "val": 100,
            "accn": "0000000001-25-000001",
            "filed": "2025-07-30",
            "form": "10-K",
        }
        payload = {"cik": 789019, "facts": {"us-gaap": {"Revenues": {"units": {"USD": [obs]}}}}}
        md = {
            obs["accn"]: {
                "reportDate": "2025-06-30",
                "filingDate": "2025-07-30",
                "form": "10-K",
                "primaryDocument": "test.htm",
            }
        }
        rows = extract_companyfacts(
            "MSFT", payload, md, {"url": "https://data.sec.gov/test", "extracted_at": "test"}
        )
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["metadata_verified"])
        self.assertEqual(rows[0]["normalized_value"], "100")

    def test_cache_integrity(self):
        with tempfile.TemporaryDirectory() as d:
            c = SecClient(Path(d), offline=True)
            u = "https://data.sec.gov/test.json"
            key = sha256(u.encode())
            b = b'{"synthetic_test_only":true}'
            Path(d, key + ".json").write_bytes(b)
            Path(d, key + ".metadata.json").write_text(json.dumps({"url": u, "sha256": sha256(b)}))
            self.assertEqual(c.json(u)[0], {"synthetic_test_only": True})
            Path(d, key + ".json").write_bytes(b"bad")
            self.assertRaises(RuntimeError, c.json, u)


if __name__ == "__main__":
    unittest.main()
