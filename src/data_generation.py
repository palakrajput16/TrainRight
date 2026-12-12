"""TrainRight synthetic data generator.

Generates a coherent, SIMULATED training and operations timeline for 200 newly
onboarded content moderators (4 cohorts, 10 modules, 8 weeks of training,
12 weeks of post-training monitoring) and writes seven raw relational CSV files.

Controlled data-quality problems are injected into the raw files on purpose so that
the cleaning and validation pipeline has something real to find. A ground-truth
manifest of what was injected is written to docs/injected_issues.json and is used
by the test suite to prove the pipeline catches every issue class.

None of this is real data. All parameters are project assumptions.

Run:  python src/data_generation.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DOCS_DIR = ROOT / "docs"

N_PER_COHORT = 50
COHORT_START = {
    "C1": "2026-01-12",
    "C2": "2026-02-09",
    "C3": "2026-03-09",
    "C4": "2026-04-06",
}
TRAINING_WEEKS = 8
MONITOR_WEEKS = 12

TEAMS = ["Video Moderation", "Text & Comments", "Live Streaming", "Ads Review"]
SHIFTS = ["Morning", "Evening", "Night"]

# module_id, name, category, difficulty (1-5), target pre mean, target post mean
MODULES = [
    ("M01", "Platform Fundamentals", "Foundations", 1, 58, 91),
    ("M02", "Content Policy Basics", "Policy", 2, 52, 86),
    ("M03", "Policy Interpretation", "Policy", 3, 48, 82),
    ("M04", "Contextual Understanding", "Judgement", 5, 46, 66),
    ("M05", "Escalation Procedures", "Process", 3, 47, 76),
    ("M06", "Quality Standards", "Process", 2, 55, 88),
    ("M07", "Harmful Content Taxonomy", "Policy", 3, 50, 83),
    ("M08", "Wellbeing and Resilience", "Support", 1, 60, 92),
    ("M09", "Tooling and Workflow Efficiency", "Tools", 2, 53, 87),
    ("M10", "Edge Cases and Ambiguity", "Judgement", 4, 44, 71),
]
MODULE_IDS = [m[0] for m in MODULES]

# error category -> module that trains for it
ERROR_CATS = {
    "err_context": "M04",
    "err_policy": "M03",
    "err_escalation": "M05",
    "err_tool": "M09",
    "err_standards": "M06",
}
ERR_BASE = {"err_context": 0.32, "err_policy": 0.22, "err_escalation": 0.18,
            "err_tool": 0.12, "err_standards": 0.16}

# how strongly each module's post-test z-score drives real-world accuracy (pct points)
QUALITY_WEIGHTS = {"M01": 0.1, "M02": 0.2, "M03": 0.8, "M04": 1.6, "M05": 0.7,
                   "M06": 0.4, "M07": 0.3, "M08": 0.0, "M09": 0.2, "M10": 1.0}

INTERVENTION_TYPES = {  # true simulated effect (pct points, long-run)
    "Scenario Workshop": 4.5,
    "1:1 Coaching": 5.5,
    "Policy Refresher": 3.0,
    "Microlearning": 2.0,
}
ERR_REASON = {"err_context": "Recurring context misjudgment",
              "err_policy": "Recurring policy misapplication",
              "err_escalation": "Incorrect escalation decisions",
              "err_tool": "Tool and workflow errors",
              "err_standards": "Quality standard lapses"}


def _bdays(start: pd.Timestamp, n: int) -> pd.DatetimeIndex:
    return pd.bdate_range(start, periods=n)


def generate(seed: int = SEED) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)

    # ------------------------------------------------------------ employees
    rows = []
    eid = 1
    for cohort, start in COHORT_START.items():
        for _ in range(N_PER_COHORT):
            rows.append({
                "employee_id": f"E{eid:03d}",
                "cohort": cohort,
                "joining_date": pd.Timestamp(start),
                "team": rng.choice(TEAMS, p=[0.35, 0.25, 0.2, 0.2]),
                "shift": rng.choice(SHIFTS, p=[0.4, 0.35, 0.25]),
            })
            eid += 1
    emp = pd.DataFrame(rows)
    n = len(emp)
    emp["ability"] = rng.normal(0, 1, n)
    # ~6% academically strong but operationally weak
    emp["op_penalty"] = np.where((emp["ability"] > 0.3) & (rng.random(n) < 0.16), -5.5, 0.0)
    emp["post_start"] = emp["joining_date"] + pd.Timedelta(days=7 * TRAINING_WEEKS)

    # ------------------------------------------------------ training modules
    modules = pd.DataFrame(MODULES, columns=["module_id", "module_name", "category",
                                             "difficulty", "_pre", "_post"])

    # ------------------------------------------------- records + assessments
    tr_rows, as_rows = [], []
    aid = 1
    cohort_time_mult = {"C1": 1.0, "C2": 1.0, "C3": 0.82, "C4": 1.0}  # C3: rushed onboarding
    cohort_gain_pen = {"C1": 0, "C2": 0, "C3": -3.0, "C4": 0}
    for _, e in emp.iterrows():
        for idx, m in modules.iterrows():
            ab = e["ability"]
            week_idx = int(idx * 0.75)
            comp_date = e["joining_date"] + pd.Timedelta(days=7 * week_idx + int(rng.integers(0, 5)))
            time_spent = rng.normal(95 + 28 * m["difficulty"], 22) * cohort_time_mult[e["cohort"]]
            time_spent *= 1 + 0.12 * max(0.0, -ab) + 0.04 * max(0.0, ab)
            time_spent = max(25, time_spent)
            u = rng.random()
            status = "Completed" if u < 0.972 else ("In Progress" if u < 0.992 else "Not Started")
            pre = rng.normal(m["_pre"] + 5.5 * ab, 9)
            post = (rng.normal(m["_post"] + 5.0 * ab + cohort_gain_pen[e["cohort"]], 6.5)
                    + 0.12 * (pre - m["_pre"]))
            pre, post = float(np.clip(pre, 5, 98)), float(np.clip(post, 20, 100))
            tr_rows.append({
                "employee_id": e["employee_id"], "module_id": m["module_id"],
                "completion_date": comp_date if status == "Completed" else pd.NaT,
                "time_spent_min": round(time_spent, 0) if status != "Not Started" else 0,
                "status": status,
            })
            if status != "Not Started":
                as_rows.append({
                    "assessment_id": f"A{aid:05d}", "employee_id": e["employee_id"],
                    "module_id": m["module_id"], "pre_score": round(pre, 1),
                    "post_score": round(post, 1) if status == "Completed" else np.nan,
                    "assessment_date": comp_date + pd.Timedelta(days=1),
                })
                aid += 1
    tr = pd.DataFrame(tr_rows)
    asm = pd.DataFrame(as_rows)

    # per-employee z-scores of post-test per module (population standardisation)
    piv = asm.pivot(index="employee_id", columns="module_id", values="post_score")
    z = (piv - piv.mean()) / piv.std()
    z = z.fillna(0.0)
    emp = emp.merge(z.add_prefix("z_"), left_on="employee_id", right_index=True, how="left")

    # ------------------------------------------------ weekly quality (+interventions)
    team_pen = {"Video Moderation": 0.0, "Text & Comments": 0.6, "Live Streaming": -1.6, "Ads Review": 0.3}
    cohort_tau = {"C1": 3.6, "C2": 3.4, "C3": 5.6, "C4": 3.3}
    qa_rows, iv_rows, ops_rows = [], [], []
    iid = 1
    attr_ids = set(rng.choice(emp["employee_id"], size=6, replace=False))
    exit_week = {i: int(rng.integers(7, 12)) for i in sorted(attr_ids)}
    emp["employment_status"] = np.where(emp["employee_id"].isin(attr_ids), "Left", "Active")
    emp["exit_week"] = emp["employee_id"].map(exit_week)

    audit_id = 1
    for _, e in emp.iterrows():
        zw = sum(QUALITY_WEIGHTS[m] * e.get(f"z_{m}", 0.0) for m in MODULE_IDS)
        asym = 92.2 + zw + e["op_penalty"] + team_pen[e["team"]] + rng.normal(0, 1.6)
        asym = min(asym, 98.5)
        start = 79.0 + 1.6 * e["ability"] + 0.6 * e.get("z_M04", 0.0) + rng.normal(0, 2.4)
        tau = max(1.5, cohort_tau[e["cohort"]] + rng.normal(0, 0.8))
        boost, active_iv, last_iv_week = 0.0, None, -99
        n_iv = 0
        last_wk = exit_week.get(e["employee_id"], MONITOR_WEEKS)
        # error propensity from module z-scores
        err_p = np.array([ERR_BASE[k] * np.exp(-0.35 * e.get(f"z_{ERROR_CATS[k]}", 0.0)) for k in ERROR_CATS])
        err_p = err_p / err_p.sum()
        for w in range(1, last_wk + 1):
            base = asym - (asym - start) * np.exp(-(w - 1) / tau)
            # decaying uplift from the most recent intervention
            if active_iv is not None:
                weeks_since = w - active_iv["week"]
                base += active_iv["effect"] * (1 - np.exp(-weeks_since / 1.3))
            p = float(np.clip(base / 100, 0.5, 0.995))
            audited = int(rng.integers(35, 56))
            correct = int(rng.binomial(audited, p))
            acc = 100 * correct / audited
            errors = audited - correct
            ec = rng.multinomial(errors, err_p) if errors > 0 else np.zeros(5, dtype=int)
            week_start = e["post_start"] + pd.Timedelta(days=7 * (w - 1))
            qa_rows.append({
                "audit_id": f"Q{audit_id:05d}", "employee_id": e["employee_id"], "week": w,
                "audit_date": week_start + pd.Timedelta(days=4),
                "audited_tasks": audited, "correct_decisions": correct,
                **dict(zip(ERROR_CATS.keys(), ec.tolist())),
            })
            audit_id += 1
            # intervention trigger: observed weekly accuracy below 82% in weeks 3-9
            eligible_week = 3 <= w <= 9 and (w - last_iv_week) >= 3
            if eligible_week and acc < 82.0 and n_iv < 3:
                top = list(ERROR_CATS.keys())[int(np.argmax(ec))]
                p_treat = float(np.clip(0.40 + (82 - acc) / 15, 0.3, 0.95))
                if rng.random() < p_treat:
                    itype = rng.choice(list(INTERVENTION_TYPES), p=[0.3, 0.25, 0.25, 0.2])
                    eff = INTERVENTION_TYPES[itype] * rng.normal(1.0, 0.25)
                    iv_date = week_start + pd.Timedelta(days=5 + int(rng.integers(0, 3)))
                    active_iv = {"week": w, "effect": eff}
                    last_iv_week = w
                    n_iv += 1
                    iv_rows.append({
                        "intervention_id": f"I{iid:04d}", "employee_id": e["employee_id"],
                        "intervention_type": itype, "intervention_date": iv_date,
                        "reason": ERR_REASON[top], "trigger_week": w,
                        "trigger_accuracy": round(acc, 1),
                        "follow_up_date": iv_date + pd.Timedelta(days=14),
                        "follow_up_completed": "Yes" if rng.random() < 0.9 else "No",
                    })
                    iid += 1

        # ----- daily operations
        days = _bdays(e["post_start"], MONITOR_WEEKS * 5)
        sla_asym = float(np.clip(0.972 + 0.003 * e["ability"] + rng.normal(0, 0.010)
                                 + {"Night": -0.004, "Morning": 0.002, "Evening": 0.0}[e["shift"]], 0.93, 0.995))
        sla_start = 0.91 + rng.normal(0, 0.012)
        cap = last_wk * 5
        for d_i, day in enumerate(days[:cap]):
            if rng.random() < 0.03:  # leave / absence
                continue
            wk = d_i // 5
            ramp = 1 - np.exp(-wk / 3.0)
            tasks = int(max(40, rng.normal(88 + 38 * ramp + 3 * e["ability"], 9)))
            aht = float(max(60, rng.normal(255 - 85 * ramp - 6 * e["ability"], 14)))
            p_sla = float(np.clip(sla_start + (sla_asym - sla_start) * ramp, 0.8, 0.999))
            within = int(rng.binomial(tasks, p_sla))
            ops_rows.append({
                "employee_id": e["employee_id"], "date": day, "tasks_handled": tasks,
                "avg_handling_time_sec": round(aht, 1), "tasks_within_sla": within,
            })

    qa = pd.DataFrame(qa_rows)
    iv = pd.DataFrame(iv_rows)
    ops = pd.DataFrame(ops_rows)
    ops.insert(0, "metric_id", [f"O{i+1:06d}" for i in range(len(ops))])

    # ground-truth (hidden) columns are dropped from the employee table
    emp_out = emp[["employee_id", "cohort", "joining_date", "team", "shift", "employment_status"]].copy()
    return {
        "employees": emp_out, "training_modules": modules[["module_id", "module_name", "category", "difficulty"]],
        "training_records": tr, "assessment_scores": asm, "quality_audits": qa,
        "operational_metrics": ops, "training_interventions": iv,
    }


# --------------------------------------------------------------------- raw issues
def _fmt_dates(series: pd.Series, rng: np.random.Generator, frac: float) -> pd.Series:
    """Format dates as ISO strings, switching a fraction to DD/MM/YYYY or DD-Mon-YYYY."""
    s = pd.to_datetime(series)
    out = s.dt.strftime("%Y-%m-%d").astype("object")
    mask = (rng.random(len(s)) < frac) & s.notna()
    pick = rng.integers(0, 2, len(s))
    out[mask & (pick == 0)] = s[mask & (pick == 0)].dt.strftime("%d/%m/%Y")
    out[mask & (pick == 1)] = s[mask & (pick == 1)].dt.strftime("%d-%b-%Y")
    out[s.isna()] = np.nan
    return out, int(mask.sum())


def inject_issues(tables: dict[str, pd.DataFrame], seed: int = SEED + 1):
    rng = np.random.default_rng(seed)
    t = {k: v.copy() for k, v in tables.items()}
    log: dict[str, dict] = {}

    # employees
    e = t["employees"]
    e["joining_date"], nfmt = _fmt_dates(e["joining_date"], rng, 0.25)
    dup_idx = rng.choice(len(e), size=7, replace=False)
    dups = e.iloc[dup_idx].copy()
    dups.iloc[:3, dups.columns.get_loc("team")] = dups.iloc[:3]["team"].str.upper()
    e = pd.concat([e, dups], ignore_index=True).sample(frac=1, random_state=seed).reset_index(drop=True)
    ws_idx = rng.choice(len(e), size=10, replace=False)
    e.loc[ws_idx, "team"] = " " + e.loc[ws_idx, "team"].str.lower() + " "
    t["employees"] = e
    log["employees"] = {"duplicate_rows": 7, "mixed_date_format_rows": nfmt, "team_whitespace_case_rows": 10}

    # training_records
    r = t["training_records"]
    nfix = 0
    for idx in rng.choice(len(r), size=34, replace=False):
        m = r.at[idx, "module_id"]
        r.at[idx, "module_id"] = [f"M{int(m[1:])}", m.lower(), f" {m}"][int(rng.integers(0, 3))]
        nfix += 1
    bad_idx = rng.choice(len(r), size=9, replace=False)
    r.loc[bad_idx, "module_id"] = rng.choice(["M11", "M011", "M99", "MX1"], size=9)
    out_idx = rng.choice(len(r), size=5, replace=False)
    r.loc[out_idx, "time_spent_min"] = [1450, 2200, 980, 9999, 1600]
    r["completion_date"], nfmt = _fmt_dates(r["completion_date"], rng, 0.2)
    # incomplete training records: remove rows for 9 employees
    miss_emps = rng.choice(r["employee_id"].unique(), size=9, replace=False)
    drop = []
    for em in miss_emps:
        ids = r.index[r["employee_id"] == em]
        drop += list(rng.choice(ids, size=int(rng.integers(1, 4)), replace=False))
    r = r.drop(index=drop).reset_index(drop=True)
    t["training_records"] = r
    log["training_records"] = {"fixable_module_id_format": nfix, "invalid_module_id": 9,
                               "implausible_time_spent": 5, "mixed_date_format_rows": nfmt,
                               "rows_removed_incomplete_training": len(drop),
                               "employees_with_incomplete_training": 9}

    # assessment_scores
    a = t["assessment_scores"]
    miss_post = rng.choice(a.index[a["post_score"].notna()], size=int(0.02 * len(a)), replace=False)
    miss_pre = rng.choice(a.index, size=int(0.015 * len(a)), replace=False)
    a.loc[miss_post, "post_score"] = np.nan
    a.loc[miss_pre, "pre_score"] = np.nan
    imp = rng.choice(a.index[a["post_score"].notna()], size=8, replace=False)
    a.loc[imp, "post_score"] = [104, 110, 118, 950, 107, 135, 101.5, 120]
    neg = rng.choice(a.index[a["pre_score"].notna()], size=3, replace=False)
    a.loc[neg, "pre_score"] = [-5, -12, -1]
    a["assessment_date"], nfmt = _fmt_dates(a["assessment_date"], rng, 0.2)
    t["assessment_scores"] = a
    log["assessment_scores"] = {"missing_post_added": len(miss_post), "missing_pre_added": len(miss_pre),
                                "scores_above_100": 8, "negative_scores": 3, "mixed_date_format_rows": nfmt}

    # quality_audits
    q = t["quality_audits"]
    drop_q = rng.choice(q.index, size=int(0.03 * len(q)), replace=False)
    q = q.drop(index=drop_q).reset_index(drop=True)
    bad = rng.choice(q.index, size=6, replace=False)
    q.loc[bad, "correct_decisions"] = q.loc[bad, "audited_tasks"] + rng.integers(2, 9, size=6)
    nul = rng.choice(q.index, size=5, replace=False)
    q.loc[nul, "audited_tasks"] = np.nan
    q["audit_date"], nfmt = _fmt_dates(q["audit_date"], rng, 0.15)
    dq = q.iloc[rng.choice(len(q), size=8, replace=False)]
    q = pd.concat([q, dq], ignore_index=True).sample(frac=1, random_state=seed).reset_index(drop=True)
    t["quality_audits"] = q
    log["quality_audits"] = {"audit_weeks_missing": len(drop_q), "correct_gt_audited": 6,
                             "null_audited_tasks": 5, "duplicate_rows": 8, "mixed_date_format_rows": nfmt}

    # operational_metrics
    o = t["operational_metrics"]
    neg_o = rng.choice(o.index, size=10, replace=False)
    o.loc[neg_o, "avg_handling_time_sec"] = -1 * o.loc[neg_o, "avg_handling_time_sec"]
    gt = rng.choice(o.index, size=8, replace=False)
    o.loc[gt, "tasks_within_sla"] = o.loc[gt, "tasks_handled"] + rng.integers(3, 20, size=8)
    o["date"], nfmt = _fmt_dates(o["date"], rng, 0.15)
    do = o.iloc[rng.choice(len(o), size=15, replace=False)]
    o = pd.concat([o, do], ignore_index=True).sample(frac=1, random_state=seed).reset_index(drop=True)
    t["operational_metrics"] = o
    log["operational_metrics"] = {"negative_handling_time": 10, "sla_tasks_gt_tasks": 8,
                                  "duplicate_rows": 15, "mixed_date_format_rows": nfmt}

    # training_interventions
    iv = t["training_interventions"]
    idx = rng.choice(iv.index, size=12, replace=False)
    iv.loc[idx, "intervention_type"] = iv.loc[idx, "intervention_type"].str.lower()
    iv["intervention_date"], nfmt = _fmt_dates(iv["intervention_date"], rng, 0.2)
    iv["follow_up_date"], _ = _fmt_dates(iv["follow_up_date"], rng, 0.2)
    t["training_interventions"] = iv
    log["training_interventions"] = {"type_case_inconsistency": 12, "mixed_date_format_rows": nfmt}
    return t, log


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    clean_truth = generate()
    raw, log = inject_issues(clean_truth)
    for name, df in raw.items():
        df.to_csv(RAW_DIR / f"{name}.csv", index=False)
    (DOCS_DIR / "injected_issues.json").write_text(json.dumps(log, indent=2))
    print({k: len(v) for k, v in raw.items()})


if __name__ == "__main__":
    main()
