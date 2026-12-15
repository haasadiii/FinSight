"""Integration tests on SEC JSON: the full bundle when present, otherwise the reduced fixture."""

import unittest
import tempfile
import contextlib
import io
import json
import sqlite3
from pathlib import Path
from decimal import Decimal
from collections import Counter
from finsight.legacy.v3_runner import run
from finsight.facts import read_csv, read_json, days, COMPANIES
from finsight.sec_client import sha256
from support import RELEASE, SOURCE, normalized_text


class GenuineIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "actual"
        with contextlib.redirect_stdout(io.StringIO()):
            cls.meta = run(SOURCE, cls.out)
        cls.raw = {x["fact_id"]: x for x in read_csv(cls.out / "raw_facts.csv")}
        cls.cells = {
            (x["ticker"], x["period_end"], x["metric"]): x
            for x in read_csv(cls.out / "standardized_facts.csv")
        }
        cls.periods = {(x["ticker"], x["period_end"]): x for x in read_csv(cls.out / "periods.csv")}
        cls.filings = {(x["ticker"], x["accession"]): x for x in read_csv(cls.out / "filings.csv")}
        cls.audit = {
            (x["ticker"], x["period_end"], x["procedure"]): x
            for x in read_csv(cls.out / "audit_results.csv")
        }
        cls.comp = read_csv(cls.out / "v2_v3_comparison.csv")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_source_hashes(self):
        hashes = json.loads((SOURCE / "sha256.json").read_text())
        self.assertEqual(len(hashes), 10)
        for n, h in hashes.items():
            self.assertEqual(sha256((SOURCE / n).read_bytes()), h)

    def test_periods(self):
        self.assertEqual(len(self.periods), 25)
        self.assertEqual(int(self.periods["AAPL", "2023-09-30"]["days"]), 371)
        for (t, e), r in self.periods.items():
            self.assertEqual(days(r["period_start"], e), int(r["days"]))
            self.assertIn((t, r["original_accession"]), self.filings)
            self.assertEqual(self.filings[t, r["original_accession"]]["report_date"], e)

    def test_every_selected_pointer(self):
        data = {
            t: json.loads((SOURCE / "companyfacts" / f"CIK{v['cik']}.json").read_text())
            for t, v in COMPANIES.items()
        }
        mapping = read_json("taxonomy_v3.json")
        for (t, e, m), s in self.cells.items():
            if not s["value"]:
                self.assertFalse(s["fact_id"])
                continue
            r = self.raw[s["fact_id"]]
            p = self.periods[t, e]
            spec = mapping[m]
            obs = data[t]["facts"]["us-gaap"][r["concept"]]["units"][r["unit"]][
                int(r["source_ordinal"])
            ]
            f = self.filings[t, r["accession"]]
            self.assertEqual(obs, json.loads(r["raw_json"]))
            self.assertEqual(Decimal(str(obs["val"])), Decimal(s["value"]))
            self.assertEqual(obs["end"], e)
            self.assertEqual(
                obs.get("start", ""), p["period_start"] if spec["kind"] == "duration" else ""
            )
            self.assertIn(r["concept"], spec["concepts"])
            self.assertEqual(r["unit"], spec["unit"])
            self.assertEqual(obs["accn"], f["accession"])
            self.assertEqual(obs["filed"], f["filed"])
            self.assertEqual(obs["form"], f["form"])
            self.assertLessEqual(obs["filed"], "2026-12-14")
            self.assertEqual(r["metadata_verified"], "True")
            self.assertEqual(
                r["source_sha256"], self.meta["sec_cache_manifest"][r["source_url"]]["sha256"]
            )

    def test_revenue_independent_anchors(self):
        # Prior independently verified 10-K anchors in USD millions.
        for t, e, v in [
            ("MSFT", "2026-06-30", 331839),
            ("AAPL", "2026-09-26", 478834),
            ("GOOGL", "2025-12-31", 402836),
            ("AMZN", "2025-12-31", 716924),
            ("META", "2025-12-31", 200966),
        ]:
            self.assertEqual(Decimal(self.cells[t, e, "revenue"]["value"]), v * 1000000)

    def test_cash_arithmetic_independent(self):
        t, e = "MSFT", "2026-06-30"
        m = [
            "operating_cash_flow",
            "investing_cash_flow",
            "financing_cash_flow",
            "fx_restricted",
            "change_restricted",
        ]
        v = [Decimal(self.cells[t, e, k]["value"]) for k in m]
        self.assertEqual(v, [Decimal(n) * 1000000 for n in [182935, -139500, -52546, -196, -9307]])
        self.assertEqual(sum(v[:4]) - v[4], 0)
        self.assertEqual(self.audit[t, e, "CFS-01"]["status"], "PASS")

    def test_no_scope_coercion(self):
        self.assertEqual(self.cells["AMZN", "2025-12-31", "capex"]["value"], "")
        self.assertEqual(
            Decimal(self.cells["AMZN", "2025-12-31", "productive_asset_purchases"]["value"]),
            131819000000,
        )
        self.assertEqual(
            Decimal(self.cells["GOOGL", "2023-12-31", "long_term_debt_noncurrent"]["value"]),
            11870000000,
        )
        self.assertEqual(Decimal(self.cells["META", "2022-12-31", "capex"]["value"]), 31186000000)

    def test_comparison(self):
        self.assertEqual(
            Counter(x["status"] for x in self.comp),
            {
                "MATCH": 561,
                "NEW_XBRL": 96,
                "V2_ONLY": 20,
                "DIFFERENT": 2,
                "BOTH_MISSING": 121,
                "NEW_METRIC": 175,
            },
        )
        self.assertTrue(
            all(x["distinct_scope_candidate_ids"] for x in self.comp if x["status"] == "V2_ONLY")
        )
        self.assertEqual(sum(bool(x["value"]) for x in self.cells.values()), 768)

    def test_audit_lineage_and_integrity(self):
        self.assertEqual(len(self.audit), 375)
        for q in self.audit.values():
            for i in q["evidence_ids"].split(";"):
                if i:
                    self.assertIn(i, self.raw)
            if q["status"] == "NOT_TESTED":
                self.assertEqual(q["observed"], "")
        with contextlib.closing(sqlite3.connect(self.out / "finsight.sqlite")) as c:
            self.assertEqual(c.execute("pragma integrity_check").fetchone()[0], "ok")
            self.assertEqual(c.execute("pragma foreign_key_check").fetchall(), [])

    def test_manifest_and_rebuild(self):
        for n, h in self.meta["output_sha256"].items():
            self.assertEqual(sha256((self.out / n).read_bytes()), h)
        # The legacy V3 runner and the current engine must agree on every published result table.
        for n in [
            "standardized_facts.csv",
            "v2_v3_comparison.csv",
            "audit_results.csv",
            "analytics.csv",
        ]:
            self.assertEqual(normalized_text(self.out / n), normalized_text(RELEASE / n), n)

    def test_tax_ratio_independent(self):
        q = self.audit["AMZN", "2025-12-31", "TAX-01"]
        self.assertAlmostEqual(float(q["observed"]), 19087 / 97311, places=12)
