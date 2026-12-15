"""Loopback-only FinSight application (standard library). Not a multi-user server."""

from __future__ import annotations

import argparse
import base64
import json
import logging
import os
import re
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import uuid
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .engine import DEFAULT, ROOT, RunConfig, build_html, run
from .ratios import num
from .scenarios import Assumptions, scenarios
from .sec_client import sha256, utc_now
from .sources import refresh_sources, stage_upload

LOG = logging.getLogger("finsight.app")


class Application:
    def __init__(self, state, baseline=DEFAULT, source=ROOT / "sources/sec"):
        self.state = Path(state).resolve()
        self.state.mkdir(parents=True, exist_ok=True)
        self.baseline = Path(baseline).resolve()
        self.source = Path(source).resolve()
        self.token = secrets.token_urlsafe(32)
        self.db = self.state / "reviews.sqlite"
        self.runs = self.state / "runs"
        self.runs.mkdir(exist_ok=True)
        with closing(sqlite3.connect(self.db)) as c, c:
            c.execute(
                "CREATE TABLE IF NOT EXISTS reviews(id TEXT PRIMARY KEY, run TEXT NOT NULL, ticker TEXT NOT NULL, period_end TEXT NOT NULL, procedure TEXT NOT NULL, utc TEXT NOT NULL, reviewer TEXT NOT NULL, status TEXT NOT NULL, notes TEXT NOT NULL, resolution TEXT NOT NULL, attachment_name TEXT, attachment BLOB, attachment_sha256 TEXT)"
            )

    def directory(self, runid):
        if runid == "baseline":
            return self.baseline
        if not isinstance(runid, str) or not re.fullmatch(r"[0-9a-f]{32}", runid):
            raise ValueError("Invalid run ID")
        path = self.runs / runid / "out"
        if not (path / "demo.json").is_file():
            raise ValueError("Unknown run")
        return path

    def model(self, runid):
        return json.loads((self.directory(runid) / "demo.json").read_text())

    def available_runs(self):
        rows = [{"run": "baseline", "label": "Published release baseline"}]
        for path in sorted(self.runs.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
            if re.fullmatch(r"[0-9a-f]{32}", path.name) and (path / "out/demo.json").is_file():
                m = self.model(path.name)
                rows.append(
                    {
                        "run": path.name,
                        "label": m["meta"]["as_of"]
                        + " | "
                        + m["meta"]["policy"]
                        + " | "
                        + ",".join(c["ticker"] for c in m["companies"])
                        + " | "
                        + path.name[:8],
                    }
                )
        return rows

    def reviews(self):
        with closing(sqlite3.connect(self.db)) as c:
            c.row_factory = sqlite3.Row
            rows = []
            for r in c.execute(
                "SELECT id,run,ticker,period_end,procedure,utc,reviewer,status,notes,resolution,attachment_name,attachment_sha256 FROM reviews ORDER BY rowid"
            ):
                x = dict(r)
                x["key"] = "|".join(x[k] for k in ("run", "ticker", "period_end", "procedure"))
                x["attachment"] = (
                    {"name": x["attachment_name"], "sha256": x["attachment_sha256"]}
                    if x["attachment_name"]
                    else None
                )
                rows.append(x)
            return rows

    def start(self, data):
        mode = data["mode"]
        rid = uuid.uuid4().hex
        work = self.runs / rid
        work.mkdir()
        cfg = RunConfig(data["as_of"], data["years"], data["policy"], tuple(data["tickers"]))
        source = self.source
        if mode == "upload":
            source = work / "sec"
            tickers = stage_upload(data["files"], source)
            cfg = RunConfig(cfg.as_of, cfg.years, cfg.policy, tickers)
        elif mode == "refresh":
            source = work / "sec"
            refresh_sources(source, work / "cache", cfg, os.environ.get("SEC_USER_AGENT", ""))
        elif mode != "original":
            raise ValueError("Unknown acquisition mode")
        # Single-threaded HTTPServer serializes mutation of legacy taxonomy registry.
        meta = run(source, work / "out", cfg)
        LOG.info(
            "run=%s selected=%d mode=%s elapsed=%.3f",
            rid,
            meta["selected_count"],
            mode,
            meta["elapsed_seconds"],
        )
        return {
            "run": rid,
            "model": self.model(rid),
            "reviews": self.reviews(),
            "runs": self.available_runs(),
        }

    def review(self, data):
        rid = data["run"]
        m = self.model(rid)
        t, e, proc = (data[k] for k in ("ticker", "period_end", "procedure"))
        if not any(
            (q["ticker"], q["period_end"], q["procedure"]) == (t, e, proc)
            for q in m["audit_results"]
        ):
            raise ValueError("Unknown audit outcome")
        status = data["status"]
        reviewer = data["reviewer"].strip()
        notes = data["notes"]
        resolution = data["resolution"]
        if (
            status not in ("OPEN", "IN_REVIEW", "RESOLVED")
            or not reviewer
            or len(reviewer) > 100
            or len(notes) > 4000
            or len(resolution) > 4000
            or (status == "RESOLVED" and not resolution.strip())
        ):
            raise ValueError("Invalid reviewer fields; resolution requires rationale")
        attachment = data.get("attachment")
        name = None
        blob = None
        digest = None
        if attachment:
            name = attachment["name"]
            blob = base64.b64decode(attachment["data"], validate=True)
            if (
                not isinstance(name, str)
                or not name
                or len(name) > 200
                or any(c in name for c in ("/", "\\", "\r", "\n", "\x00"))
                or len(blob) > 1048576
            ):
                raise ValueError("Unsafe attachment name or size")
            digest = sha256(blob)
        with closing(sqlite3.connect(self.db)) as c, c:
            c.execute(
                "INSERT INTO reviews VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    uuid.uuid4().hex,
                    rid,
                    t,
                    e,
                    proc,
                    utc_now(),
                    reviewer,
                    status,
                    notes,
                    resolution,
                    name,
                    blob,
                    digest,
                ),
            )
        return {"reviews": self.reviews()}

    def scenario(self, data):
        m = self.model(data["run"])
        r = next(
            (
                x
                for x in m["analytics"]
                if x["ticker"] == data["ticker"] and x["period_end"] == data["period_end"]
            ),
            None,
        )
        if not r:
            raise ValueError("Unknown financial period")
        return {"rows": scenarios(num(r["revenue"]), Assumptions(**data["assumptions"]))}

    def financial_report(self, data):
        from .pdf_report import issuer_report

        m = self.model(data["run"])
        t = data["ticker"]
        e = data["period_end"]
        if not any((x["ticker"], x["period_end"]) == (t, e) for x in m["periods"]):
            raise ValueError("Unknown financial period")
        folder = self.state / "reports"
        folder.mkdir(exist_ok=True)
        name = uuid.uuid4().hex
        issuer_report(m, t, e, folder / (name + ".pdf"))
        return {"url": "/api/report-file?id=" + name}

    def workbook(self, rid):
        self.model(rid)  # validates the run ID before any file access
        out = self.state / "workbooks"
        out.mkdir(exist_ok=True)
        target = out / (rid + ".xlsx")
        # Workbook generation is optional; the full baseline workbook is prebuilt.
        if rid == "baseline" and (ROOT / "deliverables/FinSight_V4_Working_Papers.xlsx").is_file():
            return {"url": "/api/workbook-file?run=baseline"}
        cp = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/build_workpapers.py"),
                str(self.directory(rid)),
                str(target),
                str(out / (rid + ".validation.json")),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if cp.returncode:
            LOG.error("workbook build failed: %s", cp.stderr[-1000:])
            raise ValueError(
                "Workbook generation for new runs needs the optional artifact_tool engine; use the CSV export instead. See local log."
            )
        return {"url": "/api/workbook-file?run=" + rid}


class Handler(BaseHTTPRequestHandler):
    server_version = "FinSightLocal/4"
    sys_version = ""

    @property
    def app(self):
        return self.server.app

    def setup(self):
        self.request.settimeout(30)
        super().setup()

    def log_message(self, fmt, *args):
        LOG.info("%s %s", self.command, self.path.split("?")[0])

    def authorized_host(self):
        return self.headers.get("Host") in (
            f"127.0.0.1:{self.server.server_port}",
            f"localhost:{self.server.server_port}",
        )

    def respond(self, status, data, typ="application/json", download=None):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
        )
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.authorized_host():
            return self.respond(403, {"error": "Loopback Host required"})
        url = urlparse(self.path)
        q = parse_qs(url.query)
        try:
            if url.path == "/":
                with tempfile.TemporaryDirectory() as tmp:
                    f = Path(tmp) / "index.html"
                    build_html(self.app.model("baseline"), f, server=True)
                    return self.respond(200, f.read_bytes(), "text/html; charset=utf-8")
            if url.path == "/api/session":
                return self.respond(
                    200,
                    {
                        "token": self.app.token,
                        "reviews": self.app.reviews(),
                        "runs": self.app.available_runs(),
                    },
                )
            if url.path == "/api/model":
                rid = q.get("run", [""])[0]
                return self.respond(
                    200, {"run": rid, "model": self.app.model(rid), "reviews": self.app.reviews()}
                )
            if url.path == "/api/report-file":
                rid = q.get("id", [""])[0]
                if not re.fullmatch(r"[0-9a-f]{32}", rid):
                    raise ValueError("Invalid report ID")
                f = self.app.state / "reports" / (rid + ".pdf")
                return self.respond(
                    200, f.read_bytes(), "application/pdf", "FinSight_financial_report.pdf"
                )
            if url.path == "/api/workbook-file":
                rid = q.get("run", [""])[0]
                self.app.directory(rid)
                f = (
                    ROOT / "deliverables/FinSight_V4_Working_Papers.xlsx"
                    if rid == "baseline"
                    and (ROOT / "deliverables/FinSight_V4_Working_Papers.xlsx").is_file()
                    else self.app.state / "workbooks" / (rid + ".xlsx")
                )
                return self.respond(
                    200,
                    f.read_bytes(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    "FinSight_workpapers.xlsx",
                )
            if url.path == "/api/attachment":
                rid = q.get("id", [""])[0]
                if not re.fullmatch("[0-9a-f]{32}", rid):
                    raise ValueError("Invalid attachment ID")
                with closing(sqlite3.connect(self.app.db)) as c:
                    r = c.execute(
                        "SELECT attachment,attachment_sha256 FROM reviews WHERE id=?", (rid,)
                    ).fetchone()
                if not r or r[0] is None or sha256(r[0]) != r[1]:
                    raise ValueError("Missing or damaged attachment")
                return self.respond(
                    200, r[0], "application/octet-stream", "evidence-attachment.bin"
                )
            return self.respond(404, {"error": "Not found"})
        except (ValueError, KeyError, FileNotFoundError) as exc:
            return self.respond(400, {"error": str(exc)})

    def do_POST(self):
        if not self.authorized_host() or not secrets.compare_digest(
            self.headers.get("X-FinSight-Token", ""), self.app.token
        ):
            return self.respond(403, {"error": "Invalid local session"})
        origin = self.headers.get("Origin")
        if origin and origin not in (
            f"http://127.0.0.1:{self.server.server_port}",
            f"http://localhost:{self.server.server_port}",
        ):
            return self.respond(403, {"error": "Cross-origin request rejected"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if (
                size <= 0
                or size > 56 * 1024 * 1024
                or self.headers.get("Content-Type") != "application/json"
            ):
                raise ValueError("Invalid request length or type")
            data = json.loads(self.rfile.read(size))
            routes = {
                "/api/run": self.app.start,
                "/api/review": self.app.review,
                "/api/scenario": self.app.scenario,
                "/api/workbook": lambda d: self.app.workbook(d["run"]),
                "/api/report": self.app.financial_report,
            }
            if self.path not in routes:
                return self.respond(404, {"error": "Not found"})
            return self.respond(200, routes[self.path](data))
        except (
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
            RuntimeError,
            FileNotFoundError,
            OverflowError,
            ImportError,
            subprocess.TimeoutExpired,
        ) as exc:
            LOG.warning("request failed: %s", type(exc).__name__)
            return self.respond(400, {"error": str(exc)[:500]})
        except Exception:
            LOG.exception("Unhandled request failure")
            return self.respond(500, {"error": "Processing failed; inspect local logs."})


def serve(app, port=8501):
    server = HTTPServer(("127.0.0.1", port), Handler)
    server.app = app
    return server


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", type=int, default=8501)
    ap.add_argument("--state", default="local_state")
    ap.add_argument("--source", default=str(ROOT / "sources/sec"))
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    server = serve(Application(args.state, source=args.source), args.port)
    print(f"FinSight 4: http://127.0.0.1:{server.server_port} (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
