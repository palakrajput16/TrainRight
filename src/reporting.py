"""Automated weekly management report.

Reads cleaned data, runs validation, and writes a formatted Excel report with
KPI summary, cohort view, exception list and the validation log.

Run:  python src/reporting.py [--week N]      (N = weeks since training ended, default = latest)
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from validation import validate

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "reports"
ACC_T, SLA_T = 90.0, 95.0


def build_report(week: int | None = None, out: Path | None = None) -> Path:
    wk = pd.read_csv(PROC / "weekly_employee_metrics.csv", parse_dates=["audit_date"])
    emp = pd.read_csv(PROC / "employees.csv")
    tables = {n: pd.read_csv(PROC / f"{n}.csv", parse_dates=[c for c in pd.read_csv(PROC / f"{n}.csv", nrows=0).columns
                                                              if "date" in c]) for n in
              ["employees", "training_modules", "training_records", "assessment_scores",
               "quality_audits", "operational_metrics", "training_interventions"]}
    vres = validate(tables)
    week = int(week or wk["week"].max())
    cur, prev = wk[wk["week"] == week], wk[wk["week"] == week - 1]

    def kp(df):
        return {"Employees audited": df["employee_id"].nunique(), "Audited tasks": int(df["audited_tasks"].sum()),
                "Audit accuracy %": 100 * df["correct_decisions"].sum() / df["audited_tasks"].sum(),
                "SLA compliance %": 100 * df["within"].sum() / df["tasks"].sum()}
    k1, k0 = kp(cur), kp(prev) if len(prev) else {}
    summary = pd.DataFrame([{"KPI": k, f"Week {week}": v, f"Week {week-1}": k0.get(k), "Change": (v - k0[k]) if k in k0 else None}
                            for k, v in k1.items()])
    by_cohort = cur.groupby("cohort").apply(lambda g: pd.Series({
        "Employees": g["employee_id"].nunique(),
        "Accuracy %": 100 * g["correct_decisions"].sum() / g["audited_tasks"].sum(),
        "SLA %": 100 * g["within"].sum() / g["tasks"].sum(),
        "Below accuracy target": int(((g["accuracy"] < ACC_T)).sum())}), include_groups=False).reset_index()
    exc = cur[(cur["accuracy"] < 85) | (cur["sla"] < 93)][["employee_id", "cohort", "team", "shift", "audited_tasks", "accuracy", "sla"]]
    exc = exc.assign(reason=lambda d: ((d["accuracy"] < 85).map({True: "Accuracy < 85%", False: ""}) + " "
                                        + (d["sla"] < 93).map({True: "SLA < 93%", False: ""})).str.strip())
    exc = exc.sort_values("accuracy").round(1)
    out = out or OUT / "sample_weekly_report.xlsx"
    with pd.ExcelWriter(out, engine="openpyxl") as xw:
        summary.round(2).to_excel(xw, sheet_name="KPI_Summary", index=False)
        by_cohort.round(2).to_excel(xw, sheet_name="Cohort_View", index=False)
        exc.to_excel(xw, sheet_name="Exceptions", index=False)
        vres.to_excel(xw, sheet_name="Validation_Log", index=False)
    wb = load_workbook(out)
    hdr = PatternFill("solid", fgColor="1B2A41")
    for ws in wb:
        for c in ws[1]:
            c.font, c.fill = Font(bold=True, color="FFFFFF", name="Times New Roman"), hdr
            c.alignment = Alignment(horizontal="center")
        for i, col in enumerate(ws.columns, 1):
            ws.column_dimensions[get_column_letter(i)].width = max(12, min(48, max(len(str(c.value or "")) for c in col) + 3))
        ws.freeze_panes = "A2"
    red = PatternFill("solid", fgColor="F8D0C8")
    wb["Exceptions"].conditional_formatting.add("F2:F500", CellIsRule(operator="lessThan", formula=["85"], fill=red))
    wb["Validation_Log"].conditional_formatting.add("C2:C100", CellIsRule(operator="equal", formula=["FALSE"], fill=red))
    from copy import copy
    for ws in wb:
        for row in ws.iter_rows():
            for c in row:
                if c.font.name != "Times New Roman":
                    f2 = copy(c.font); f2.name = "Times New Roman"; c.font = f2
    wb.save(out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--week", type=int)
    print(build_report(ap.parse_args().week))
