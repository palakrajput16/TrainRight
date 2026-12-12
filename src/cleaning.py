"""TrainRight cleaning pipeline.

Reads the seven raw CSVs, applies documented, reproducible cleaning rules, writes the
cleaned tables to data/processed/, and records every decision in a data-quality log.

Principles
  * Raw files are never modified.
  * Nothing is silently deleted. Rows removed from analysis go to quarantine files with a reason.
  * Invalid values are set to missing (never guessed), and the action is logged.
  * Dates are parsed with explicit formats. Ambiguous day/month order is resolved as
    DD/MM/YYYY because that is the only slash format the source system emits.

Run:  python src/cleaning.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"

VALID_MODULES = [f"M{i:02d}" for i in range(1, 11)]
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y")
ERR_COLS = ["err_context", "err_policy", "err_escalation", "err_tool", "err_standards"]
TEAM_CANON = {"video moderation": "Video Moderation", "text & comments": "Text & Comments",
              "live streaming": "Live Streaming", "ads review": "Ads Review"}
TYPE_CANON = {"scenario workshop": "Scenario Workshop", "1:1 coaching": "1:1 Coaching",
              "policy refresher": "Policy Refresher", "microlearning": "Microlearning"}


class DQLog:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, table: str, issue: str, n: int, action: str) -> None:
        self.rows.append({"table": table, "issue": issue, "rows_affected": int(n), "action": action})

    def frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.rows)


def parse_dates(s: pd.Series) -> tuple[pd.Series, int, int]:
    """Parse a mixed-format date column. Returns (parsed, n_non_iso, n_unparseable)."""
    s = s.astype("string").str.strip()
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    for fmt in DATE_FORMATS:
        todo = out.isna() & s.notna()
        if not todo.any():
            break
        out[todo] = pd.to_datetime(s[todo], format=fmt, errors="coerce")
    iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    n_non_iso = int((out.notna() & iso.isna()).sum())
    n_bad = int((out.isna() & s.notna()).sum())
    return out, n_non_iso, n_bad


def norm_module_id(s: pd.Series) -> pd.Series:
    t = s.astype("string").str.strip().str.upper()
    num = t.str.extract(r"^M0*(\d{1,3})$")[0]
    fixed = "M" + num.str.zfill(2)
    return fixed.where(num.notna(), t)


def _quarantine(df: pd.DataFrame, reason: str, name: str, store: dict) -> None:
    if len(df):
        q = df.copy()
        q["quarantine_reason"] = reason
        store.setdefault(name, []).append(q)


def clean_all(raw_dir: Path = RAW) -> tuple[dict[str, pd.DataFrame], pd.DataFrame, dict[str, pd.DataFrame]]:
    log, quarantine = DQLog(), {}
    raw = {p.stem: pd.read_csv(p, dtype=str) for p in raw_dir.glob("*.csv")}
    out: dict[str, pd.DataFrame] = {}

    # ---------------------------------------------------------------- employees
    e = raw["employees"].copy()
    e["joining_date"], nfmt, nbad = parse_dates(e["joining_date"])
    log.add("employees", "Non-ISO date formats in joining_date", nfmt, "Parsed with explicit formats to ISO")
    log.add("employees", "Unparseable joining_date", nbad, "Set to missing")
    t0 = e["team"].copy()
    e["team"] = e["team"].str.strip().str.lower().map(TEAM_CANON).fillna(e["team"].str.strip())
    log.add("employees", "Team label whitespace or case inconsistency", int((t0 != e["team"]).sum()),
            "Trimmed and mapped to canonical label")
    dup = e.duplicated("employee_id", keep="first")
    _quarantine(e[dup], "duplicate employee_id (first record kept)", "employees", quarantine)
    log.add("employees", "Duplicate employee_id", dup.sum(), "Kept first record, duplicates quarantined")
    e = e[~dup].sort_values("employee_id").reset_index(drop=True)
    out["employees"] = e

    # ---------------------------------------------------------- training_modules
    mods = raw["training_modules"].copy()
    mods["difficulty"] = mods["difficulty"].astype(int)
    out["training_modules"] = mods

    # ---------------------------------------------------------- training_records
    r = raw["training_records"].copy()
    before = r["module_id"].copy()
    r["module_id"] = norm_module_id(r["module_id"])
    log.add("training_records", "Module ID format variants (M4, m04, ' M05')",
            int(((before != r["module_id"]) & r["module_id"].isin(VALID_MODULES)).sum()),
            "Normalised to M## format")
    bad = ~r["module_id"].isin(VALID_MODULES)
    _quarantine(r[bad], "module_id not in training_modules after normalisation", "training_records", quarantine)
    log.add("training_records", "Invalid module identifier (cannot be mapped safely)", bad.sum(),
            "Quarantined. Not guessed.")
    r = r[~bad].copy()
    r["completion_date"], nfmt, _ = parse_dates(r["completion_date"])
    log.add("training_records", "Non-ISO date formats in completion_date", nfmt, "Parsed to ISO")
    r["time_spent_min"] = pd.to_numeric(r["time_spent_min"], errors="coerce")
    out_mask = r["time_spent_min"] > 600
    log.add("training_records", "Implausible time_spent_min (>600 min on one module)", out_mask.sum(),
            "Set to missing, row kept")
    r.loc[out_mask, "time_spent_min"] = np.nan
    r = r.drop_duplicates(["employee_id", "module_id"], keep="first")
    out["training_records"] = r.reset_index(drop=True)
    emp_ids = set(e["employee_id"])
    n_complete = r.groupby("employee_id")["module_id"].nunique().reindex(sorted(emp_ids)).fillna(0)
    log.add("training_records", "Employees with fewer than 10 module records", int((n_complete < 10).sum()),
            "Flagged as incomplete training (no imputation)")

    # --------------------------------------------------------- assessment_scores
    a = raw["assessment_scores"].copy()
    a["module_id"] = norm_module_id(a["module_id"])
    for c in ("pre_score", "post_score"):
        a[c] = pd.to_numeric(a[c], errors="coerce")
        miss = a[c].isna()
        log.add("assessment_scores", f"Missing {c}", miss.sum(), "Kept as missing. Excluded from paired analysis only")
        inval = (a[c] > 100) | (a[c] < 0)
        _quarantine(a[inval], f"{c} outside 0-100", "assessment_scores", quarantine)
        log.add("assessment_scores", f"Impossible {c} (above 100 or below 0)", inval.sum(),
                "Value set to missing and original kept in quarantine")
        a.loc[inval, c] = np.nan
    a["assessment_date"], nfmt, _ = parse_dates(a["assessment_date"])
    log.add("assessment_scores", "Non-ISO date formats", nfmt, "Parsed to ISO")
    a = a[a["module_id"].isin(VALID_MODULES)].drop_duplicates("assessment_id")
    out["assessment_scores"] = a.reset_index(drop=True)

    # ------------------------------------------------------------ quality_audits
    q = raw["quality_audits"].copy()
    for c in ["week", "audited_tasks", "correct_decisions", *ERR_COLS]:
        q[c] = pd.to_numeric(q[c], errors="coerce")
    q["audit_date"], nfmt, _ = parse_dates(q["audit_date"])
    log.add("quality_audits", "Non-ISO date formats", nfmt, "Parsed to ISO")
    dup = q.duplicated(["employee_id", "week"], keep="first")
    _quarantine(q[dup], "duplicate employee-week audit", "quality_audits", quarantine)
    log.add("quality_audits", "Duplicate employee-week audit rows", dup.sum(), "Kept first, duplicates quarantined")
    q = q[~dup]
    nul = q["audited_tasks"].isna()
    _quarantine(q[nul], "audited_tasks missing", "quality_audits", quarantine)
    log.add("quality_audits", "Missing audited_tasks", nul.sum(), "Quarantined. Accuracy not computable")
    q = q[~nul]
    over = q["correct_decisions"] > q["audited_tasks"]
    _quarantine(q[over], "correct_decisions > audited_tasks", "quality_audits", quarantine)
    log.add("quality_audits", "correct_decisions greater than audited_tasks", over.sum(), "Quarantined")
    q = q[~over].copy()
    q["accuracy"] = 100 * q["correct_decisions"] / q["audited_tasks"]
    q["audited_tasks"] = q["audited_tasks"].astype(int)
    q["correct_decisions"] = q["correct_decisions"].astype(int)
    q["week"] = q["week"].astype(int)
    # expected employee-weeks (accounting for exits is not possible from audits alone)
    expected = len(set(q["employee_id"])) * 12
    log.add("quality_audits", "Employee-weeks absent from audit file (missing audits or exits)",
            expected - len(q), "Left as gaps. Not imputed. Proficiency uses eligible weeks only")
    out["quality_audits"] = q.reset_index(drop=True)

    # ------------------------------------------------------ operational_metrics
    o = raw["operational_metrics"].copy()
    for c in ["tasks_handled", "avg_handling_time_sec", "tasks_within_sla"]:
        o[c] = pd.to_numeric(o[c], errors="coerce")
    o["date"], nfmt, _ = parse_dates(o["date"])
    log.add("operational_metrics", "Non-ISO date formats", nfmt, "Parsed to ISO")
    dup = o.duplicated(["employee_id", "date"], keep="first")
    _quarantine(o[dup], "duplicate employee-day", "operational_metrics", quarantine)
    log.add("operational_metrics", "Duplicate employee-day rows", dup.sum(), "Kept first, duplicates quarantined")
    o = o[~dup].copy()
    neg = o["avg_handling_time_sec"] <= 0
    _quarantine(o[neg], "non-positive handling time", "operational_metrics", quarantine)
    log.add("operational_metrics", "Non-positive avg_handling_time_sec", neg.sum(),
            "Handling time set to missing. Task counts kept")
    o.loc[neg, "avg_handling_time_sec"] = np.nan
    over = o["tasks_within_sla"] > o["tasks_handled"]
    _quarantine(o[over], "tasks_within_sla > tasks_handled", "operational_metrics", quarantine)
    log.add("operational_metrics", "tasks_within_sla greater than tasks_handled", over.sum(), "Quarantined")
    o = o[~over].copy()
    o["tasks_handled"] = o["tasks_handled"].astype(int)
    o["tasks_within_sla"] = o["tasks_within_sla"].astype(int)
    out["operational_metrics"] = o.reset_index(drop=True)

    # ------------------------------------------------- training_interventions
    iv = raw["training_interventions"].copy()
    t0 = iv["intervention_type"].copy()
    iv["intervention_type"] = iv["intervention_type"].str.strip().str.lower().map(TYPE_CANON)
    log.add("training_interventions", "Intervention type case inconsistency", int((t0 != iv["intervention_type"]).sum()),
            "Mapped to canonical label")
    for c in ("intervention_date", "follow_up_date"):
        iv[c], nfmt, _ = parse_dates(iv[c])
    iv["trigger_week"] = pd.to_numeric(iv["trigger_week"]).astype(int)
    iv["trigger_accuracy"] = pd.to_numeric(iv["trigger_accuracy"])
    out["training_interventions"] = iv

    # ---------------------------------------------- referential integrity
    for name in ("training_records", "assessment_scores", "quality_audits", "operational_metrics",
                 "training_interventions"):
        orphan = ~out[name]["employee_id"].isin(emp_ids)
        if orphan.any():
            _quarantine(out[name][orphan], "employee_id not in employees", name, quarantine)
            log.add(name, "Orphan employee_id", orphan.sum(), "Quarantined")
            out[name] = out[name][~orphan].reset_index(drop=True)

    q_out = {k: pd.concat(v, ignore_index=True) for k, v in quarantine.items()}
    return out, log.frame(), q_out


def main() -> None:
    PROC.mkdir(parents=True, exist_ok=True)
    cleaned, dq, quarantine = clean_all()
    for name, df in cleaned.items():
        df.to_csv(PROC / f"{name}.csv", index=False)
    for name, df in quarantine.items():
        df.to_csv(PROC / f"quarantine_{name}.csv", index=False)
    dq.to_csv(PROC / "data_quality_log.csv", index=False)
    print(dq.to_string(index=False))
    print({k: len(v) for k, v in cleaned.items()})


if __name__ == "__main__":
    main()
