"""Synthetic inputs are explicitly test-only; expected outcomes calculated separately."""

import csv
import json
import sqlite3
import tempfile
import unittest
import contextlib
import io
from pathlib import Path
from argparse import Namespace
from finsight.legacy.v2_runner import run
from finsight.sources import LocalClient
from finsight.sec_client import sha256
from finsight.facts import select_facts
import test_fact_selection


class V2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "run"
        with contextlib.redirect_stdout(io.StringIO()):
            cls.meta = run(
                Namespace(
                    mode="snapshot",
                    out=str(cls.out),
                    source="",
                    cache="",
                    as_of="2026-12-14",
                    years=5,
                    tickers=None,
                    policy="latest",
                )
            )
        with (cls.out / "analytics.csv").open() as f:
            cls.analytics = {(r["ticker"], int(r["fiscal_year"])): r for r in csv.DictReader(f)}
        with (cls.out / "audit_results.csv").open() as f:
            cls.audit = {
                (r["ticker"], int(r["fiscal_year"]), r["procedure"]): r for r in csv.DictReader(f)
            }

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_coverage_no_imputation(self):
        self.assertEqual(self.meta["legacy_selected"], 556)
        self.assertEqual(self.meta["selected_count"], 583)
        self.assertEqual(self.meta["counts"]["audit_results"], 375)

    def test_cash_arithmetic(self):
        # Microsoft 2026 182935 -139500 -52546 -196 = -9307 (USD millions).
        r = self.audit["MSFT", 2026, "CFS-01"]
        self.assertEqual(r["status"], "PASS")
        self.assertEqual(float(r["observed"]), 0)
        self.assertEqual(len(r["evidence_ids"].split(";")), 5)

    def test_cash_no_assumed_fx(self):
        self.assertEqual(self.audit["AAPL", 2026, "CFS-01"]["status"], "NOT_TESTED")

    def test_tax_independent(self):
        self.assertAlmostEqual(
            float(self.analytics["AMZN", 2025]["effective_tax_rate"]), 19087 / 97311, places=12
        )

    def test_peer_exact_end(self):
        r = self.analytics["AMZN", 2025]
        self.assertEqual(int(r["peer_count"]), 2)
        self.assertAlmostEqual(
            float(r["peer_operating_margin_median"]),
            (
                float(self.analytics["GOOGL", 2025]["operating_margin"])
                + float(self.analytics["META", 2025]["operating_margin"])
            )
            / 2,
        )
        self.assertEqual(self.audit["AAPL", 2026, "PEER-01"]["status"], "NOT_TESTED")

    def test_verification(self):
        with open("data/source_verification.csv") as f:
            r = list(csv.DictReader(f))
        self.assertEqual(len(r), 92)
        self.assertTrue(all(float(x["normalized_expected"]) == float(x["v1_value"]) for x in r))

    def test_hash_and_lineage(self):
        self.assertTrue(
            all(
                sha256((self.out / k).read_bytes()) == v
                for k, v in self.meta["output_sha256"].items()
            )
        )
        with contextlib.closing(sqlite3.connect(self.out / "finsight.sqlite")) as c:
            self.assertEqual(c.execute("pragma foreign_key_check").fetchall(), [])
            ids = {x[0] for x in c.execute("select fact_id from raw_facts")}
            self.assertTrue(
                all(
                    i in ids for r in self.audit.values() for i in r["evidence_ids"].split(";") if i
                )
            )

    def test_local_integration(self):
        # Minimal deliberately synthetic SEC-shaped fixture only in a temporary test directory.
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "companyfacts").mkdir()
            (d / "submissions").mkdir()
            n = "CIK0000789019.json"
            acc = "0000000001-25-000001"
            a2 = "0000000001-24-000001"
            sub = {
                "cik": 789019,
                "filings": {
                    "recent": {
                        "accessionNumber": [acc, a2],
                        "form": ["10-K", "10-K"],
                        "filingDate": ["2025-07-30", "2024-07-30"],
                        "reportDate": ["2025-06-30", "2024-06-30"],
                        "primaryDocument": ["a.htm", "b.htm"],
                    },
                    "files": [],
                },
            }
            payload = {
                "cik": 789019,
                "facts": {
                    "us-gaap": {
                        "RevenueFromContractWithCustomerExcludingAssessedTax": {
                            "units": {
                                "USD": [
                                    {
                                        "start": "2024-07-01",
                                        "end": "2025-06-30",
                                        "val": 100,
                                        "accn": acc,
                                        "filed": "2025-07-30",
                                        "form": "10-K",
                                    },
                                    {
                                        "start": "2025-04-01",
                                        "end": "2025-06-30",
                                        "val": 99,
                                        "accn": acc,
                                        "filed": "2025-07-30",
                                        "form": "10-K",
                                    },
                                ]
                            }
                        }
                    }
                },
            }
            for folder, x in [("submissions", sub), ("companyfacts", payload)]:
                (d / folder / n).write_text(json.dumps(x))
            hashes = {str(x.relative_to(d)): sha256(x.read_bytes()) for x in d.glob("*/*.json")}
            (d / "sha256.json").write_text(json.dumps(hashes))
            with contextlib.redirect_stdout(io.StringIO()):
                m = run(
                    Namespace(
                        mode="local",
                        out=str(d / "out"),
                        source=str(d),
                        cache="",
                        as_of="2025-12-31",
                        years=1,
                        tickers=["MSFT"],
                        policy="latest",
                    )
                )
            self.assertEqual(m["selected_count"], 1)
            with open(d / "out" / "standardized_facts.csv") as f:
                r = list(csv.DictReader(f))
            self.assertEqual(next(x["value"] for x in r if x["metric"] == "revenue"), "100")
            (d / "companyfacts" / n).write_text("{}")
            self.assertRaises(
                ValueError, LocalClient(d).json, "https://data.sec.gov/api/xbrl/companyfacts/" + n
            )

    def test_missing_local_file(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertRaises(
                ValueError,
                LocalClient(d).json,
                "https://data.sec.gov/api/xbrl/companyfacts/CIK0000789019.json",
            )

    def test_alias_change(self):
        s = test_fact_selection.SelectionTests()
        s.setUp()
        f = s.fact()
        g = s.fact(
            accession="b",
            concept="SalesRevenueNet",
            reported_value=120,
            filed="2026-07-30",
            source_report_date="2026-06-30",
        )
        _, _, issues = select_facts([s.p], [f, g], "2026-12-14", strict_aliases=True)
        self.assertTrue(any(x["code"] == "changed_alias_comparative" for x in issues))
