"""TrainRight validation checks on the cleaned tables.

Each check returns a row: check name, table, passed (bool), detail.
`validate(tables)` returns a DataFrame; `assert_valid` raises if any check fails.
Used by the pipeline, the weekly reporting script and the test suite.
"""
from __future__ import annotations

import pandas as pd

VALID_MODULES = [f"M{i:02d}" for i in range(1, 11)]


def _row(check: str, table: str, ok: bool, detail: str = "") -> dict:
    return {"check": check, "table": table, "passed": bool(ok), "detail": detail}


def validate(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    r: list[dict] = []
    emp, mods = t["employees"], t["training_modules"]
    emp_ids = set(emp["employee_id"])

    # primary keys
    r.append(_row("PK unique", "employees", emp["employee_id"].is_unique))
    r.append(_row("PK unique", "training_modules", mods["module_id"].is_unique))
    r.append(_row("PK unique", "training_records",
                  not t["training_records"].duplicated(["employee_id", "module_id"]).any()))
    r.append(_row("PK unique", "assessment_scores", t["assessment_scores"]["assessment_id"].is_unique))
    r.append(_row("PK unique", "quality_audits",
                  not t["quality_audits"].duplicated(["employee_id", "week"]).any()))
    r.append(_row("PK unique", "operational_metrics",
                  not t["operational_metrics"].duplicated(["employee_id", "date"]).any()))
    r.append(_row("PK unique", "training_interventions", t["training_interventions"]["intervention_id"].is_unique))

    # foreign keys
    for name in ("training_records", "assessment_scores", "quality_audits",
                 "operational_metrics", "training_interventions"):
        orphans = (~t[name]["employee_id"].isin(emp_ids)).sum()
        r.append(_row("FK employee_id exists", name, orphans == 0, f"{orphans} orphans"))
    for name in ("training_records", "assessment_scores"):
        orphans = (~t[name]["module_id"].isin(mods["module_id"])).sum()
        r.append(_row("FK module_id exists", name, orphans == 0, f"{orphans} orphans"))

    # domain checks
    a = t["assessment_scores"]
    for c in ("pre_score", "post_score"):
        bad = ((a[c] < 0) | (a[c] > 100)).sum()
        r.append(_row(f"{c} within 0-100", "assessment_scores", bad == 0, f"{bad} violations"))
    q = t["quality_audits"]
    r.append(_row("correct_decisions <= audited_tasks", "quality_audits",
                  (q["correct_decisions"] <= q["audited_tasks"]).all()))
    r.append(_row("accuracy within 0-100", "quality_audits", q["accuracy"].between(0, 100).all()))
    r.append(_row("error columns sum to incorrect decisions", "quality_audits",
                  (q[["err_context", "err_policy", "err_escalation", "err_tool", "err_standards"]].sum(axis=1)
                   == q["audited_tasks"] - q["correct_decisions"]).all()))
    o = t["operational_metrics"]
    r.append(_row("tasks_within_sla <= tasks_handled", "operational_metrics",
                  (o["tasks_within_sla"] <= o["tasks_handled"]).all()))
    r.append(_row("handling time positive when present", "operational_metrics",
                  (o["avg_handling_time_sec"].dropna() > 0).all()))
    r.append(_row("dates parsed (no NaT)", "operational_metrics", o["date"].notna().all()))
    r.append(_row("dates parsed (no NaT)", "quality_audits", q["audit_date"].notna().all()))

    # timeline coherence: operations begin after the 8-week training period
    merged = o.merge(emp[["employee_id", "joining_date"]], on="employee_id")
    early = ((merged["date"] - merged["joining_date"]).dt.days < 56).sum()
    r.append(_row("operations start after training period", "operational_metrics", early == 0,
                  f"{early} early rows"))
    iv = t["training_interventions"]
    r.append(_row("follow_up_date after intervention_date", "training_interventions",
                  (iv["follow_up_date"] > iv["intervention_date"]).all()))
    r.append(_row("cohort count is 4", "employees", emp["cohort"].nunique() == 4,
                  f"{emp['cohort'].nunique()} cohorts"))
    return pd.DataFrame(r)


def assert_valid(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    res = validate(t)
    failed = res[~res["passed"]]
    if len(failed):
        raise AssertionError("Validation failed:\n" + failed.to_string(index=False))
    return res
