"""Local web application: HTTP security, reviews, scenarios, exports and ingestion."""

import base64
import json
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
import importlib.util
from finsight.app import Application, serve
from finsight.sec_client import sha256
from support import SOURCE


class AppWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.app = Application(cls.tmp.name, source=SOURCE)
        cls.server = serve(cls.app, 0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.tmp.cleanup()

    def post(self, path, data, token=True, extra=None):
        h = {"Content-Type": "application/json"}
        h.update({"X-FinSight-Token": self.app.token} if token else {})
        h.update(extra or {})
        req = urllib.request.Request(self.url + path, json.dumps(data).encode(), headers=h)
        return json.load(urllib.request.urlopen(req, timeout=60))

    def test_http_and_scenario(self):
        self.assertIn(b"FinSight", urllib.request.urlopen(self.url).read())
        r = self.post(
            "/api/scenario",
            dict(
                run="baseline",
                ticker="MSFT",
                period_end="2026-06-30",
                assumptions=dict(
                    growth=0.1,
                    margin=0.2,
                    ocf_margin=0.3,
                    capex_share=0.1,
                    incremental_wc_share=0.2,
                    debt=0,
                    interest_rate=0,
                ),
            ),
        )
        self.assertAlmostEqual(r["rows"][1]["revenue"], 331839000000 * 1.1)

    def test_security_and_review(self):
        with self.assertRaises(urllib.error.HTTPError) as err:
            self.post("/api/scenario", {}, False)
        self.assertEqual(err.exception.code, 403)
        with self.assertRaises(urllib.error.HTTPError) as err:
            self.post("/api/scenario", {}, True, {"Origin": "https://evil.example"})
        self.assertEqual(err.exception.code, 403)
        with self.assertRaises(ValueError):
            self.app.directory("../../secret")
        row = dict(
            run="baseline",
            ticker="MSFT",
            period_end="2026-06-30",
            procedure="CFS-01",
            reviewer="Test reviewer",
            status="IN_REVIEW",
            notes="Test only: '); DROP TABLE reviews;--",
            resolution="",
            attachment={"name": "test.txt", "data": base64.b64encode(b"test evidence").decode()},
        )
        r = self.post("/api/review", row)
        x = r["reviews"][-1]
        self.assertEqual(x["notes"], row["notes"])
        self.assertEqual(
            urllib.request.urlopen(self.url + "/api/attachment?id=" + x["id"]).read(),
            b"test evidence",
        )
        self.assertEqual(x["attachment"]["sha256"], sha256(b"test evidence"))
        row.update(status="RESOLVED", resolution="")
        with self.assertRaises(urllib.error.HTTPError):
            self.post("/api/review", row)

    def test_http_ingestion(self):
        r = self.post(
            "/api/run",
            dict(
                mode="original",
                as_of="2026-12-14",
                years=1,
                policy="latest",
                tickers=["MSFT"],
                files=[],
            ),
        )
        self.assertEqual(len(r["model"]["periods"]), 1)
        self.assertEqual(r["model"]["meta"]["counts"]["audit_results"], 15)
        self.assertTrue(any(x["run"] == r["run"] for x in r["runs"]))
        saved = json.load(urllib.request.urlopen(self.url + "/api/model?run=" + r["run"]))
        self.assertEqual(
            saved["model"]["meta"]["selected_count"], r["model"]["meta"]["selected_count"]
        )

    def test_baseline_workbook_download(self):
        x = self.post("/api/workbook", {"run": "baseline"})
        response = urllib.request.urlopen(self.url + x["url"])
        self.assertEqual(
            response.headers["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        self.assertEqual(response.read(4), b"PK\x03\x04")

    @unittest.skipUnless(importlib.util.find_spec("reportlab"), "Optional ReportLab unavailable")
    def test_generated_issuer_pdf(self):
        x = self.post(
            "/api/report", {"run": "baseline", "ticker": "MSFT", "period_end": "2026-06-30"}
        )
        response = urllib.request.urlopen(self.url + x["url"])
        self.assertEqual(response.headers["Content-Type"], "application/pdf")
        self.assertEqual(response.read(4), b"%PDF")
