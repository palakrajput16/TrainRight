"""Validate TrainRight's SQL on a real PostgreSQL server.

What it does
  1. Finds psql (PATH, or C:\\Program Files\\PostgreSQL\\<ver>\\bin on Windows).
  2. Drops and recreates a database (default: trainright).
  3. Runs database/schema.sql and database/load_data.sql from the repo root.
  4. Checks table row counts against data/processed/*.csv.
  5. Runs every query in database/analysis_queries.sql and checks key results
     against reports/results.json (the Python analysis).
  6. Writes reports/postgres_validation.md (PASS/FAIL per check, server version).

Usage (from repo root):
  python scripts/validate_postgres.py                       # prompts for the postgres password
  python scripts/validate_postgres.py --user postgres --host localhost --port 5432 --db trainright
Password: set PGPASSWORD beforehand to skip the prompt.
"""
from __future__ import annotations

import argparse
import csv
import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys
from getpass import getpass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABLES = ["employees", "training_modules", "training_records", "assessment_scores",
          "quality_audits", "operational_metrics", "training_interventions"]


def find_psql() -> str:
    p = shutil.which("psql")
    if p:
        return p
    for pat in (r"C:\Program Files\PostgreSQL\*\bin\psql.exe", r"C:\Program Files (x86)\PostgreSQL\*\bin\psql.exe",
                "/usr/lib/postgresql/*/bin/psql"):
        hits = sorted(glob.glob(pat), reverse=True)
        if hits:
            return hits[0]
    sys.exit("psql not found. Install PostgreSQL (postgresql.org) or add its bin folder to PATH.")


class Psql:
    def __init__(self, exe, host, port, user):
        self.base = [exe, "-h", host, "-p", str(port), "-U", user, "-v", "ON_ERROR_STOP=1", "-X", "-q"]

    def run(self, db, *args, cwd=ROOT, check=True):
        r = subprocess.run(self.base + ["-d", db, *args], cwd=cwd, capture_output=True, text=True)
        if check and r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout).strip())
        return r

    def rows(self, db, sql):
        r = self.run(db, "--csv", "-c", sql)
        return list(csv.reader(io.StringIO(r.stdout)))


def split_statements(sql: str) -> list[tuple[int, str]]:
    out = []
    for part in re.split(r";\s*\n", sql):
        s = part.strip()
        if s and not all(l.strip().startswith("--") or not l.strip() for l in s.splitlines()):
            out.append(s)
    return list(enumerate(out, start=1))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="localhost"); ap.add_argument("--port", type=int, default=5432)
    ap.add_argument("--user", default="postgres"); ap.add_argument("--db", default="trainright")
    a = ap.parse_args()
    if "PGPASSWORD" not in os.environ:
        pw = getpass(f"Password for PostgreSQL user '{a.user}' (input hidden, leave empty if none): ")
        if pw:
            os.environ["PGPASSWORD"] = pw
    exe = find_psql()
    pg = Psql(exe, a.host, a.port, a.user)
    results: list[tuple[str, bool, str]] = []

    def check(name, ok, detail=""):
        results.append((name, bool(ok), detail))
        print(("PASS  " if ok else "FAIL  ") + name + (f"  ({detail})" if detail else ""))

    version = pg.rows("postgres", "SHOW server_version")[1][0]
    print(f"Connected. PostgreSQL {version} via {exe}")
    pg.run("postgres", "-c", f"DROP DATABASE IF EXISTS {a.db}")
    pg.run("postgres", "-c", f"CREATE DATABASE {a.db}")
    try:
        pg.run(a.db, "-f", "database/schema.sql"); check("schema.sql runs", True)
        pg.run(a.db, "-f", "database/load_data.sql"); check("load_data.sql runs (7 \\copy commands)", True)
    except RuntimeError as e:
        check("schema or load failed", False, str(e)[:300]); return write_report(results, version, a, 1)

    # row counts vs CSV
    for t in TABLES:
        n_db = int(pg.rows(a.db, f"SELECT count(*) FROM {t}")[1][0])
        with open(ROOT / "data" / "processed" / f"{t}.csv", newline="", encoding="utf-8") as f:
            n_csv = sum(1 for _ in csv.reader(f)) - 1
        check(f"row count {t}", n_db == n_csv, f"db {n_db} vs csv {n_csv}")

    R = json.loads((ROOT / "reports" / "results.json").read_text())
    stmts = split_statements((ROOT / "database" / "analysis_queries.sql").read_text())
    outputs: dict[int, list[list[str]]] = {}
    for i, s in stmts:
        try:
            r = pg.run(a.db, "--csv", "-c", s)
            outputs[i] = list(csv.reader(io.StringIO(r.stdout)))
            check(f"query {i} executes", True, f"{max(len(outputs[i]) - 1, 0)} rows")
        except RuntimeError as e:
            check(f"query {i} executes", False, str(e).replace("\n", " ")[:300])

    def col(rows, name):
        h = rows[0]; j = h.index(name); return [r[j] for r in rows[1:]]

    # Q6: Pearson correlation vs Python
    if 6 in outputs and len(outputs[6]) > 1:
        r_sql = float(col(outputs[6], "pearson_r")[0]); r_py = R["C"]["pearson_post_vs_acc"][0]
        check("Q6 Pearson r matches Python", abs(r_sql - r_py) < 0.005, f"sql {r_sql:.4f} vs python {r_py:.4f}")
    # Q10: proficiency by cohort vs Python
    if 10 in outputs and len(outputs[10]) > 1:
        sql_map = dict(zip(col(outputs[10], "cohort"), map(float, col(outputs[10], "pct_proficient"))))
        py_map = {c["cohort"]: c["pct_proficient"] for c in R["D"]["cohort_table"]}
        check("Q10 proficient % per cohort matches Python", all(abs(sql_map[k] - py_map[k]) < 0.1 for k in py_map),
              f"sql {sql_map} vs python {py_map}")
    # Q5: week 1 and week 12 accuracy vs Python
    if 5 in outputs and len(outputs[5]) > 1:
        acc = list(map(float, col(outputs[5], "accuracy_pct")))
        check("Q5 weekly accuracy matches Python curve", abs(acc[0] - R["C"]["acc_week1"]) < 0.05 and abs(acc[-1] - R["C"]["acc_week12"]) < 0.05,
              f"sql {acc[0]:.2f}/{acc[-1]:.2f} vs python {R['C']['acc_week1']:.2f}/{R['C']['acc_week12']:.2f}")
    # Q11: treated employees count and average change vs Python (first intervention)
    if 11 in outputs and len(outputs[11]) > 1:
        n = sum(int(x) for x in col(outputs[11], "employees"))
        check("Q11 first-intervention employee count matches Python", n >= 1 and abs(n - R["E"]["n_treated"]) <= 3,
              f"sql {n} vs python {R['E']['n_treated']} (Python drops employees lacking pre/post weeks, so a small gap is expected)")
    return write_report(results, version, a, 0)


def write_report(results, version, a, code):
    lines = ["# PostgreSQL validation", "", f"Server: PostgreSQL {version}  |  database: {a.db}", "",
             "| Check | Result | Detail |", "|---|---|---|"]
    for name, ok, d in results:
        lines.append(f"| {name} | {'PASS' if ok else 'FAIL'} | {d.replace('|', '/')} |")
    failed = [r for r in results if not r[1]]
    lines += ["", f"**{len(results) - len(failed)} of {len(results)} checks passed.**"]
    (ROOT / "reports" / "postgres_validation.md").write_text("\n".join(lines) + "\n")
    print(f"\n{len(results) - len(failed)} of {len(results)} checks passed. Report: reports/postgres_validation.md")
    return 1 if failed or code else 0


if __name__ == "__main__":
    sys.exit(main())
