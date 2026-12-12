import json, sys
from pathlib import Path
import numpy as np, pandas as pd, pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cleaning import clean_all, norm_module_id, parse_dates
from validation import validate
import analysis


@pytest.fixture(scope="module")
def cleaned():
    c, dq, q = clean_all()
    return c, dq, q


def test_module_id_normalisation():
    s = norm_module_id(pd.Series(["M4", "m04", " M05", "M10", "M011"]))
    assert s.tolist() == ["M04", "M04", "M05", "M10", "M11"]


def test_mixed_date_parsing():
    out, n_non_iso, n_bad = parse_dates(pd.Series(["2026-01-12", "12/01/2026", "12-Jan-2026", None]))
    assert out.iloc[:3].nunique() == 1 and n_non_iso == 2 and n_bad == 0


def test_all_validation_checks_pass(cleaned):
    assert validate(cleaned[0])["passed"].all()


def test_pipeline_catches_every_injected_issue(cleaned):
    log = json.loads((ROOT / "docs" / "injected_issues.json").read_text())
    c, dq, _ = cleaned
    get = lambda t, key: int(dq[(dq["table"] == t) & dq["issue"].str.contains(key, regex=False)]["rows_affected"].sum())
    assert get("employees", "Duplicate employee_id") == log["employees"]["duplicate_rows"]
    assert get("training_records", "Invalid module identifier") == log["training_records"]["invalid_module_id"]
    assert get("training_records", "Implausible") == log["training_records"]["implausible_time_spent"]
    assert get("assessment_scores", "Impossible") == log["assessment_scores"]["scores_above_100"] + log["assessment_scores"]["negative_scores"]
    assert get("quality_audits", "greater than audited") == log["quality_audits"]["correct_gt_audited"]
    assert get("quality_audits", "Duplicate") == log["quality_audits"]["duplicate_rows"]
    assert get("operational_metrics", "Duplicate") == log["operational_metrics"]["duplicate_rows"]
    assert get("operational_metrics", "Non-positive") == log["operational_metrics"]["negative_handling_time"]
    assert len(c["employees"]) == 200


def test_no_silent_deletion(cleaned):
    _, _, q = cleaned
    assert len(q["employees"]) == 7 and len(q["operational_metrics"]) >= 15


def test_kpi_formulas():
    q = pd.DataFrame({"audited_tasks": [40, 60], "correct_decisions": [30, 57]})
    assert round(100 * q.correct_decisions.sum() / q.audited_tasks.sum(), 1) == 87.0
    assert abs(analysis.cohens_d_paired(np.array([1.0, 2.0, 3.0])) - 2.0) < 1e-9


def test_proficiency_streak_rule():
    d = analysis.load(); f = analysis.build_features(d)["employee"]
    reached = f[f["proficient"]]
    assert (reached["days_to_prof"] >= 56).all() and f["employee_id"].is_unique
    assert (f.loc[~f["proficient"], "days_to_prof"].isna()).all()   # never imputed


def test_streak_requires_consecutive_calendar_weeks():
    f = analysis.find_proficiency_week
    assert f({1: True, 2: True, 3: True}) == 1
    assert np.isnan(f({1: True, 2: False, 3: True, 4: True}))      # ineligible week 2 breaks the run
    assert np.isnan(f({1: True, 3: True, 4: True}))                # missing week 2 breaks the run
    assert f({1: True, 2: False, 3: True, 4: True, 5: True}) == 3
    assert np.isnan(f({1: True, 2: True}))
