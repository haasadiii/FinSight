"""Create auditable CSVs and a relational SQLite evidence store."""

import csv
import json
import sqlite3
from contextlib import closing
from pathlib import Path


def write_csv(path, rows, empty_fields=("empty",)):
    fields = list(dict.fromkeys(k for r in rows for k in r)) or list(empty_fields)
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def write_db(path, tables, metadata):
    keys = {
        "companies": ("ticker",),
        "periods": ("ticker", "period_end"),
        "filings": ("ticker", "accession"),
        "raw_facts": ("fact_id",),
        "standardized_facts": ("ticker", "period_end", "metric"),
        "analytics": ("ticker", "period_end"),
        "audit_results": ("ticker", "period_end", "procedure"),
        "coverage": ("metric",),
    }
    foreign = {
        "periods": ["FOREIGN KEY(ticker) REFERENCES companies(ticker)"],
        "filings": ["FOREIGN KEY(ticker) REFERENCES companies(ticker)"],
        "raw_facts": ["FOREIGN KEY(ticker) REFERENCES companies(ticker)"],
        "standardized_facts": [
            "FOREIGN KEY(ticker,period_end) REFERENCES periods(ticker,period_end)",
            "FOREIGN KEY(fact_id) REFERENCES raw_facts(fact_id)",
        ],
        "analytics": ["FOREIGN KEY(ticker,period_end) REFERENCES periods(ticker,period_end)"],
        "audit_results": ["FOREIGN KEY(ticker,period_end) REFERENCES periods(ticker,period_end)"],
    }
    empty = {
        "transformation_log": [
            "ticker",
            "fiscal_year",
            "period_end",
            "metric",
            "fact_id",
            "action",
            "reason",
        ],
        "dq_issues": [
            "ticker",
            "fiscal_year",
            "period_end",
            "metric",
            "code",
            "severity",
            "detail",
            "evidence_ids",
        ],
    }

    def q(s):
        return '"' + s.replace('"', '""') + '"'

    with closing(sqlite3.connect(path)) as con, con:
        con.execute("PRAGMA foreign_keys=ON")
        for name, rows in tables.items():
            fields = list(dict.fromkeys(k for r in rows for k in r)) or empty.get(name, ["empty"])

            def typ(k):
                if k in (
                    "fiscal_year",
                    "source_fy",
                    "days",
                    "scale",
                    "sign_multiplier",
                    "source_ordinal",
                    "metadata_verified",
                    "expected",
                    "available",
                ):
                    return "INTEGER"
                if k in ("normalized_value", "value", "observed", "threshold", "coverage_pct") or (
                    name == "analytics"
                    and k
                    not in ("ticker", "period_start", "period_end", "capex_comparability_note")
                ):
                    return "NUMERIC"
                return "TEXT"

            constraints = [
                f"{q(k)} {typ(k)}" + (" NOT NULL" if k in keys.get(name, ()) else "")
                for k in fields
            ]
            if name in keys:
                constraints.append("PRIMARY KEY(" + ",".join(map(q, keys[name])) + ")")
            constraints += foreign.get(name, [])
            con.execute(f"CREATE TABLE {q(name)} ({', '.join(constraints)})")

            def val(r, k):
                v = r.get(k)
                return None if name == "standardized_facts" and k == "fact_id" and not v else v

            con.executemany(
                f"INSERT INTO {q(name)} ({','.join(map(q, fields))}) VALUES ({','.join('?' for _ in fields)})",
                ([val(r, k) for k in fields] for r in rows),
            )
        con.execute("CREATE TABLE run_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        con.executemany(
            "INSERT INTO run_metadata VALUES (?,?)",
            [(k, json.dumps(v, sort_keys=True)) for k, v in metadata.items()],
        )
        con.executescript("""CREATE INDEX idx_raw_lookup ON raw_facts(ticker,metric,period_end);
CREATE INDEX idx_dq ON dq_issues(code,ticker,period_end);
CREATE VIEW v_statement_lineage AS SELECT s.*,r.taxonomy,r.concept,r.reported_value,r.reported_unit,r.scale,r.sign_multiplier,r.accession,r.filed,r.filing_url,r.source_url,r.source_location,r.extracted_at,r.source_type FROM standardized_facts s LEFT JOIN raw_facts r USING(fact_id);
CREATE VIEW v_audit_flags AS SELECT * FROM audit_results WHERE status='FLAG';""")
        assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not con.execute("PRAGMA foreign_key_check").fetchall()
