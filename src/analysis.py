"""TrainRight statistical analysis (Analyses A-E).

Reads cleaned tables from data/processed, runs the analyses, writes tables to
reports/tables, figures to reports/figures and a machine-readable reports/results.json
that the report, Excel and slide builders read from. Every number quoted in a
deliverable comes from results.json.

Run:  python src/analysis.py
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats
from statsmodels.duration.hazard_regression import PHReg
from statsmodels.duration.survfunc import SurvfuncRight, survdiff

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
REP = ROOT / "reports"
FIG = REP / "figures"
TAB = REP / "tables"

# ---- project assumptions (documented in docs/kpi_definitions.md)
ACC_THRESHOLD = 90.0
SLA_THRESHOLD = 95.0
MIN_AUDITS = 30
STREAK = 3
PASS_MARK = 70.0
ERR_COLS = ["err_context", "err_policy", "err_escalation", "err_tool", "err_standards"]
ERR_LABEL = {"err_context": "Context misjudgment", "err_policy": "Policy misapplication",
             "err_escalation": "Wrong escalation", "err_tool": "Tool/workflow error",
             "err_standards": "Standards lapse"}
ERR_MODULE = {"err_context": "M04", "err_policy": "M03", "err_escalation": "M05",
              "err_tool": "M09", "err_standards": "M06"}
PAL = {"navy": "#1B2A41", "teal": "#0F8B8D", "amber": "#EC9A29", "red": "#C8553D", "grey": "#8D99AE"}

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "Nimbus Roman", "FreeSerif", "DejaVu Serif"], "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "figure.dpi": 140})


def load() -> dict[str, pd.DataFrame]:
    d = {}
    for p in PROC.glob("*.csv"):
        if p.stem.startswith("quarantine") or p.stem == "data_quality_log":
            continue
        d[p.stem] = pd.read_csv(p)
    for t, cols in {"employees": ["joining_date"], "training_records": ["completion_date"],
                    "assessment_scores": ["assessment_date"], "quality_audits": ["audit_date"],
                    "operational_metrics": ["date"],
                    "training_interventions": ["intervention_date", "follow_up_date"]}.items():
        for c in cols:
            d[t][c] = pd.to_datetime(d[t][c])
    return d


def cohens_d_paired(diff: np.ndarray) -> float:
    return float(np.mean(diff) / np.std(diff, ddof=1))


def find_proficiency_week(meets_by_week: dict, streak: int = STREAK) -> float:
    """First week w such that weeks w..w+streak-1 are all present and all True. NaN if none."""
    for w in sorted(meets_by_week):
        if all(bool(meets_by_week.get(w + k, False)) for k in range(streak)):
            return float(w)
    return float("nan")


def build_features(d: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    emp, a, q, o = d["employees"], d["assessment_scores"], d["quality_audits"], d["operational_metrics"]
    # weekly ops
    o = o.merge(emp[["employee_id", "joining_date"]], on="employee_id")
    o["week"] = ((o["date"] - o["joining_date"]).dt.days - 56) // 7 + 1
    wk_ops = o.groupby(["employee_id", "week"]).agg(tasks=("tasks_handled", "sum"),
                                                    within=("tasks_within_sla", "sum"),
                                                    aht=("avg_handling_time_sec", "mean")).reset_index()
    wk_ops["sla"] = 100 * wk_ops["within"] / wk_ops["tasks"]
    wk = q.merge(wk_ops, on=["employee_id", "week"], how="left").merge(
        emp[["employee_id", "cohort", "team", "shift", "joining_date"]], on="employee_id")
    wk["eligible"] = wk["audited_tasks"] >= MIN_AUDITS
    wk["meets"] = wk["eligible"] & (wk["accuracy"] >= ACC_THRESHOLD) & (wk["sla"] >= SLA_THRESHOLD)

    # time to proficiency: first week w that starts a run of STREAK consecutive CALENDAR weeks
    # (w, w+1, w+2), each audit-eligible and meeting both thresholds. A missing or ineligible week breaks the streak.
    rows = []
    for eid, g in wk.groupby("employee_id"):
        week_prof = find_proficiency_week(dict(zip(g["week"], g["meets"])))
        rows.append({"employee_id": eid, "week_prof": week_prof,
                     "last_week_observed": int(g["week"].max())})
    prof = pd.DataFrame(rows).merge(emp, on="employee_id", how="right")
    prof["proficient"] = prof["week_prof"].notna()
    # days from onboarding (joining date) to the START of the first qualifying week
    prof["days_to_prof"] = np.where(prof["proficient"], 56 + (prof["week_prof"] - 1) * 7, np.nan)
    prof["observed_days"] = np.where(prof["proficient"], prof["days_to_prof"],
                                     56 + prof["last_week_observed"].fillna(0) * 7)
    # assessments
    a_emp = a.groupby("employee_id").agg(pre_avg=("pre_score", "mean"), post_avg=("post_score", "mean"),
                                         modules_assessed=("module_id", "nunique")).reset_index()
    post_wide = a.pivot_table(index="employee_id", columns="module_id", values="post_score")
    post_wide.columns = [f"post_{c}" for c in post_wide.columns]
    # quality
    qe = q.groupby("employee_id").agg(tasks=("audited_tasks", "sum"), correct=("correct_decisions", "sum")).reset_index()
    qe["acc_pooled"] = 100 * qe["correct"] / qe["tasks"]
    early = q[q["week"] <= 4].groupby("employee_id").agg(t=("audited_tasks", "sum"), c=("correct_decisions", "sum"))
    late = q[q["week"] >= 9].groupby("employee_id").agg(t=("audited_tasks", "sum"), c=("correct_decisions", "sum"))
    qe = qe.merge((100 * early["c"] / early["t"]).rename("acc_w1_4").reset_index(), on="employee_id", how="left")
    qe = qe.merge((100 * late["c"] / late["t"]).rename("acc_w9_12").reset_index(), on="employee_id", how="left")
    sla_e = wk_ops.groupby("employee_id").apply(lambda g: 100 * g["within"].sum() / g["tasks"].sum(),
                                                include_groups=False).rename("sla_pooled").reset_index()
    emp_f = (prof.merge(a_emp, on="employee_id", how="left").merge(qe, on="employee_id", how="left")
             .merge(sla_e, on="employee_id", how="left").merge(post_wide, on="employee_id", how="left"))
    return {"weekly": wk, "employee": emp_f, "ops": o}


def analysis_a(d, f, res):
    a = d["assessment_scores"].merge(d["employees"][["employee_id", "cohort"]], on="employee_id")
    pair = a.dropna(subset=["pre_score", "post_score"])
    # employee level (mean of module scores, complete pairs only)
    e = pair.groupby(["employee_id", "cohort"]).agg(pre=("pre_score", "mean"), post=("post_score", "mean")).reset_index()
    e["gain"] = e["post"] - e["pre"]
    diff = e["gain"].to_numpy()
    sh = stats.shapiro(diff)
    t = stats.ttest_rel(e["post"], e["pre"])
    w = stats.wilcoxon(e["post"], e["pre"])
    ci = stats.t.interval(0.95, len(diff) - 1, loc=diff.mean(), scale=stats.sem(diff))
    res["A"] = {
        "n_employees": int(len(e)), "n_module_pairs": int(len(pair)),
        "pre_mean": e["pre"].mean(), "post_mean": e["post"].mean(), "gain_mean": diff.mean(),
        "gain_ci95": [ci[0], ci[1]], "pct_improvement": 100 * diff.mean() / e["pre"].mean(),
        "shapiro_p_diff": float(sh.pvalue), "ttest_t": float(t.statistic), "ttest_p": float(t.pvalue),
        "wilcoxon_p": float(w.pvalue), "cohens_d_paired": cohens_d_paired(diff),
        "n_employees_worse_overall": int((diff < 0).sum()),
    }
    pe = pair.assign(gain=pair["post_score"] - pair["pre_score"])
    res["A"]["n_module_pairs_worse"] = int((pe["gain"] < 0).sum())
    res["A"]["pct_module_pairs_worse"] = 100 * float((pe["gain"] < 0).mean())
    coh = e.groupby("cohort").agg(n=("employee_id", "count"), pre=("pre", "mean"), post=("post", "mean"),
                                  gain=("gain", "mean"), gain_sd=("gain", "std")).reset_index()
    coh["pct_improvement"] = 100 * coh["gain"] / coh["pre"]
    groups = [g["gain"].values for _, g in e.groupby("cohort")]
    res["A"]["cohort_anova_p"] = float(stats.f_oneway(*groups).pvalue)
    res["A"]["cohort_kruskal_p"] = float(stats.kruskal(*groups).pvalue)
    res["A"]["cohort_table"] = coh.round(2).to_dict("records")
    coh.round(3).to_csv(TAB / "A_cohort_improvement.csv", index=False)
    e.to_csv(TAB / "A_employee_gain.csv", index=False)

    fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
    ax[0].hist(e["pre"], bins=18, alpha=0.75, color=PAL["grey"], label="Pre-test")
    ax[0].hist(e["post"], bins=18, alpha=0.75, color=PAL["teal"], label="Post-test")
    ax[0].set(title="Assessment scores per employee (mean of modules)", xlabel="Score", ylabel="Employees")
    ax[0].legend(frameon=False)
    ax[1].bar(coh["cohort"], coh["gain"], yerr=coh["gain_sd"] / np.sqrt(coh["n"]) * 1.96,
              color=[PAL["teal"] if g >= coh["gain"].max() - 1e-9 else PAL["navy"] for g in coh["gain"]], capsize=4)
    ax[1].set(title="Mean score gain by cohort (95% CI)", ylabel="Post minus pre (points)")
    plt.tight_layout(); plt.savefig(FIG / "A_pre_post.png"); plt.close()


def analysis_b(d, f, res):
    a = d["assessment_scores"].merge(d["employees"][["employee_id", "cohort"]], on="employee_id")
    tr = d["training_records"]
    mods = d["training_modules"]
    g = a.groupby("module_id").agg(pre=("pre_score", "mean"), post=("post_score", "mean"),
                                   n_post=("post_score", "count"),
                                   fail_rate=("post_score", lambda s: 100 * (s.dropna() < PASS_MARK).mean())).reset_index()
    g["gain"] = g["post"] - g["pre"]
    tm = tr.groupby("module_id").agg(avg_time=("time_spent_min", "mean"),
                                     completion_rate=("status", lambda s: 100 * (s == "Completed").mean())).reset_index()
    g = mods.merge(g, on="module_id").merge(tm, on="module_id").sort_values("post")
    # error share and module link
    q = d["quality_audits"]
    tot_err = q[ERR_COLS].sum()
    err_share = (100 * tot_err / tot_err.sum()).rename("share").reset_index().rename(columns={"index": "err"})
    err_share["module_id"] = err_share["err"].map(ERR_MODULE)
    err_share["label"] = err_share["err"].map(ERR_LABEL)
    g = g.merge(err_share[["module_id", "share"]].rename(columns={"share": "error_share_pct"}), on="module_id", how="left")
    g.round(2).to_csv(TAB / "B_module_summary.csv", index=False)
    # time vs score
    mt = a.merge(tr[["employee_id", "module_id", "time_spent_min"]], on=["employee_id", "module_id"]).dropna(
        subset=["post_score", "time_spent_min"])
    rho_time, p_time = stats.spearmanr(mt["time_spent_min"], mt["post_score"])
    # within-module time vs score (removes module difficulty confound)
    mt["t_z"] = mt.groupby("module_id")["time_spent_min"].transform(lambda s: (s - s.mean()) / s.std())
    mt["s_z"] = mt.groupby("module_id")["post_score"].transform(lambda s: (s - s.mean()) / s.std())
    rho_w, p_w = stats.spearmanr(mt["t_z"], mt["s_z"])
    # module weakness vs employee-level error rate in the mapped category (Spearman)
    ef = f.set_index("employee_id")
    qe = q.groupby("employee_id")[ERR_COLS + ["audited_tasks"]].sum()
    link = []
    for ecol, mid in ERR_MODULE.items():
        s = pd.concat([ef[f"post_{mid}"], 100 * qe[ecol] / qe["audited_tasks"]], axis=1).dropna()
        rho, p = stats.spearmanr(s.iloc[:, 0], s.iloc[:, 1])
        link.append({"error_category": ERR_LABEL[ecol], "module_id": mid, "spearman_rho": rho, "p": p,
                     "n": len(s)})
    link = pd.DataFrame(link)
    link.round(4).to_csv(TAB / "B_module_error_link.csv", index=False)
    # cohort x module heatmap
    heat = a.pivot_table(index="module_id", columns="cohort", values="post_score", aggfunc="mean")
    heat.round(2).to_csv(TAB / "B_cohort_module_heatmap.csv")
    # cross-tab: low-scorer on module vs elevated error rate on mapped category
    ctab = []
    for ecol, mid in ERR_MODULE.items():
        s = pd.concat([ef[f"post_{mid}"].rename("score"), (100 * qe[ecol] / qe["audited_tasks"]).rename("err")], axis=1).dropna()
        s["low"] = s["score"] < PASS_MARK
        s["high_err"] = s["err"] > s["err"].median()
        ct = pd.crosstab(s["low"], s["high_err"])
        if ct.shape == (2, 2):
            ctab.append({"module_id": mid, "n_low_scorers": int(s["low"].sum()),
                         "pct_low_with_high_err": 100 * float(s.loc[s["low"], "high_err"].mean()),
                         "pct_rest_with_high_err": 100 * float(s.loc[~s["low"], "high_err"].mean()),
                         "fisher_p": float(stats.fisher_exact(ct.values)[1])})
    res["B"] = {"module_table": g.round(2).to_dict("records"), "lowest_module": g.iloc[0]["module_name"],
                "time_vs_score_spearman_pooled": [rho_time, p_time], "time_vs_score_spearman_within_module": [rho_w, p_w],
                "error_share": err_share.round(2).to_dict("records"), "module_error_link": link.round(4).to_dict("records"),
                "crosstab": ctab}
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 3.8), gridspec_kw={"width_ratios": [1.2, 1]})
    gg = g.sort_values("post")
    ax[0].barh(gg["module_name"], gg["post"], color=[PAL["red"] if v < 75 else PAL["teal"] for v in gg["post"]])
    ax[0].axvline(PASS_MARK, color=PAL["navy"], ls="--", lw=1)
    ax[0].set(title="Mean post-test score by module", xlabel="Score (dashed = pass mark 70)")
    im = ax[1].imshow(heat.loc[gg["module_id"]].values, cmap="RdYlGn", vmin=55, vmax=95, aspect="auto")
    ax[1].set_xticks(range(heat.shape[1]), heat.columns); ax[1].set_yticks(range(len(gg)), gg["module_id"])
    for i in range(len(gg)):
        for j in range(heat.shape[1]):
            ax[1].text(j, i, f"{heat.loc[gg['module_id'].iloc[i]].iloc[j]:.0f}", ha="center", va="center", fontsize=7)
    ax[1].set_title("Cohort x module heatmap"); ax[1].spines[:].set_visible(False)
    plt.tight_layout(); plt.savefig(FIG / "B_modules.png"); plt.close()
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    es = err_share.sort_values("share")
    ax.barh(es["label"], es["share"], color=PAL["amber"])
    for i, v in enumerate(es["share"]):
        ax.text(v + 0.4, i, f"{v:.1f}%", va="center", fontsize=8)
    ax.set(title="Share of audited errors by category", xlabel="% of all errors")
    plt.tight_layout(); plt.savefig(FIG / "B_error_share.png"); plt.close()


def analysis_c(d, feats, res):
    f = feats["employee"]
    q, wk = d["quality_audits"], feats["weekly"]
    e = f.dropna(subset=["post_avg", "acc_pooled", "pre_avg"]).copy()
    pr, pp = stats.pearsonr(e["post_avg"], e["acc_pooled"])
    sr, sp = stats.spearmanr(e["post_avg"], e["acc_pooled"])
    pr1, pp1 = stats.pearsonr(e["post_avg"], e["acc_w1_4"].fillna(e["acc_w1_4"].mean())) if e["acc_w1_4"].notna().all() else stats.pearsonr(
        e.dropna(subset=["acc_w1_4"])["post_avg"], e.dropna(subset=["acc_w1_4"])["acc_w1_4"])
    sr9 = e.dropna(subset=["acc_w9_12"])
    pr9, pp9 = stats.pearsonr(sr9["post_avg"], sr9["acc_w9_12"])
    prer, prep = stats.spearmanr(e["pre_avg"], e["acc_pooled"])
    ols = smf.ols("acc_pooled ~ post_avg + pre_avg + C(cohort) + C(team) + C(shift)", data=e).fit(cov_type="HC3")
    # which module's post-test is most informative about quality
    mods = [c for c in e.columns if c.startswith("post_M")]
    info = []
    for c in mods:
        s = e.dropna(subset=[c])
        r, p = stats.spearmanr(s[c], s["acc_pooled"])
        info.append({"module_id": c.replace("post_", ""), "spearman_rho": r, "p": p, "n": len(s)})
    info = pd.DataFrame(info).sort_values("spearman_rho", ascending=False)
    info.round(4).to_csv(TAB / "C_module_informativeness.csv", index=False)
    # segmentation: strong scorers who are weak operators
    hi_s, lo_q = e["post_avg"].quantile(0.75), e["acc_pooled"].quantile(0.25)
    hs_lq = e[(e["post_avg"] >= hi_s) & (e["acc_pooled"] <= lo_q)]
    e["segment"] = np.select(
        [(e["post_avg"] >= e["post_avg"].median()) & (e["acc_pooled"] >= e["acc_pooled"].median()),
         (e["post_avg"] >= e["post_avg"].median()) & (e["acc_pooled"] < e["acc_pooled"].median()),
         (e["post_avg"] < e["post_avg"].median()) & (e["acc_pooled"] >= e["acc_pooled"].median())],
        ["Strong both", "Strong score, weak quality", "Weak score, strong quality"], "Weak both")
    seg = e["segment"].value_counts().rename_axis("segment").reset_index(name="employees")
    seg.to_csv(TAB / "C_segments.csv", index=False)
    # experience: mixed model of weekly accuracy on week (random intercept per employee)
    w2 = wk.copy()
    try:
        mm = smf.mixedlm("accuracy ~ week", w2, groups=w2["employee_id"]).fit()
        slope, slope_p = float(mm.params["week"]), float(mm.pvalues["week"])
    except Exception:  # pragma: no cover
        slope, slope_p = float("nan"), float("nan")
    wk_curve = wk.groupby("week").apply(lambda g: 100 * g["correct_decisions"].sum() / g["audited_tasks"].sum(),
                                        include_groups=False).rename("accuracy").reset_index()
    wk_sla = wk.dropna(subset=["sla"]).groupby("week").apply(lambda g: 100 * g["within"].sum() / g["tasks"].sum(),
                                                               include_groups=False).rename("sla").reset_index()
    curve = wk_curve.merge(wk_sla, on="week")
    curve.round(2).to_csv(TAB / "C_weekly_curve.csv", index=False)
    # cohort accuracy
    cacc = wk.groupby(["cohort", "week"]).apply(lambda g: 100 * g["correct_decisions"].sum() / g["audited_tasks"].sum(),
                                                include_groups=False).rename("acc").reset_index()
    # logistic: reaching proficiency
    lg = e.copy(); lg["prof"] = lg["proficient"].astype(int)
    try:
        logit = smf.logit("prof ~ post_avg + pre_avg + C(cohort)", data=lg).fit(disp=0)
        or_post = float(np.exp(logit.params["post_avg"])); or_p = float(logit.pvalues["post_avg"])
    except Exception:  # pragma: no cover
        or_post, or_p = float("nan"), float("nan")
    res["C"] = {
        "n": int(len(e)), "pearson_post_vs_acc": [pr, pp], "spearman_post_vs_acc": [sr, sp],
        "pearson_post_vs_acc_w1_4": [pr1, pp1], "pearson_post_vs_acc_w9_12": [pr9, pp9],
        "spearman_pre_vs_acc": [prer, prep],
        "ols_post_coef": float(ols.params["post_avg"]), "ols_post_p": float(ols.pvalues["post_avg"]),
        "ols_post_ci": [float(x) for x in ols.conf_int().loc["post_avg"]], "ols_r2": float(ols.rsquared),
        "ols_pre_coef": float(ols.params["pre_avg"]), "ols_pre_p": float(ols.pvalues["pre_avg"]),
        "module_informativeness": info.round(4).to_dict("records"),
        "n_strong_score_weak_quality": int(len(hs_lq)), "segments": seg.to_dict("records"),
        "weekly_slope_pts_per_week": slope, "weekly_slope_p": slope_p,
        "acc_week1": float(curve.iloc[0]["accuracy"]), "acc_week12": float(curve.iloc[-1]["accuracy"]),
        "logit_or_per_post_point": or_post, "logit_p": or_p,
    }
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 3.8))
    cols = {"Strong both": PAL["teal"], "Weak both": PAL["red"], "Strong score, weak quality": PAL["amber"],
            "Weak score, strong quality": PAL["grey"]}
    for sname, g in e.groupby("segment"):
        ax[0].scatter(g["post_avg"], g["acc_pooled"], s=16, alpha=0.8, color=cols[sname], label=sname)
    m, b = np.polyfit(e["post_avg"], e["acc_pooled"], 1)
    xs = np.linspace(e["post_avg"].min(), e["post_avg"].max(), 20)
    ax[0].plot(xs, m * xs + b, color=PAL["navy"], lw=1)
    ax[0].set(title=f"Post-test score vs audit accuracy (r = {pr:.2f})", xlabel="Mean post-test score",
              ylabel="Pooled audit accuracy (%)")
    ax[0].legend(frameon=False, fontsize=7)
    for c, g in cacc.groupby("cohort"):
        ax[1].plot(g["week"], g["acc"], marker="o", ms=3, label=c)
    ax[1].axhline(ACC_THRESHOLD, color=PAL["navy"], ls="--", lw=1)
    ax[1].set(title="Audit accuracy by week since training ended", xlabel="Week", ylabel="Accuracy (%)")
    ax[1].legend(frameon=False, ncol=4, fontsize=7)
    plt.tight_layout(); plt.savefig(FIG / "C_quality.png"); plt.close()
    e.to_csv(TAB / "C_employee_features.csv", index=False)


def analysis_d(d, f, res):
    e = f.copy()
    e["event"] = e["proficient"].astype(int)
    e["t"] = e["observed_days"]
    sf = SurvfuncRight(e["t"], e["event"])
    km = pd.DataFrame({"days": sf.surv_times, "surv": sf.surv_prob})
    med = float(sf.quantile(0.5)) if np.isfinite(sf.quantile(0.5)) else np.nan
    # median among those who reached (descriptive only)
    reached = e[e["proficient"]]
    per_cohort = []
    for c, g in e.groupby("cohort"):
        s = SurvfuncRight(g["t"], g["event"])
        mc = s.quantile(0.5)
        per_cohort.append({"cohort": c, "n": len(g), "pct_proficient": 100 * g["event"].mean(),
                           "mean_days_reached": g.loc[g["proficient"], "days_to_prof"].mean(),
                           "median_days_km": float(mc) if np.isfinite(mc) else np.nan,
                           "never_proficient": int((~g["proficient"]).sum())})
    pc = pd.DataFrame(per_cohort)
    pc.round(2).to_csv(TAB / "D_cohort_proficiency.csv", index=False)
    lr_stat, lr_p = survdiff(e["t"], e["event"], e["cohort"])
    # Cox PH: factors for faster proficiency
    cx = e.dropna(subset=["post_avg", "pre_avg"]).copy()
    X = pd.get_dummies(cx[["post_avg", "pre_avg", "cohort", "team", "shift"]], drop_first=True).astype(float)
    ph = PHReg(cx["t"].values, X.values, status=cx["event"].values).fit()
    cox = pd.DataFrame({"term": X.columns, "hazard_ratio": np.exp(ph.params), "p": ph.pvalues,
                        "ci_lo": np.exp(ph.params - 1.96 * ph.bse), "ci_hi": np.exp(ph.params + 1.96 * ph.bse)})
    cox.round(4).to_csv(TAB / "D_cox_model.csv", index=False)
    # reason for non-proficiency: failing accuracy, SLA or both (weeks 9-12 view)
    wk = f_weekly = None
    left = e[e["employment_status"] == "Left"]
    res["D"] = {
        "n": int(len(e)), "n_proficient": int(e["event"].sum()), "pct_proficient": 100 * float(e["event"].mean()),
        "km_median_days": med, "mean_days_among_reached": float(reached["days_to_prof"].mean()),
        "median_days_among_reached_only": float(reached["days_to_prof"].median()),
        "n_never": int((~e["proficient"]).sum()), "n_left_never_proficient": int((~left["proficient"]).sum()),
        "logrank_chi2": float(lr_stat), "logrank_p": float(lr_p),
        "cohort_table": pc.round(2).to_dict("records"), "cox": cox.round(4).to_dict("records"),
    }
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 3.6))
    for c, g in e.groupby("cohort"):
        s = SurvfuncRight(g["t"], g["event"])
        ax[0].step(s.surv_times, 1 - s.surv_prob, where="post", label=c)
    ax[0].set(title="Cumulative share proficient (Kaplan-Meier)", xlabel="Days since onboarding", ylabel="Share proficient")
    ax[0].legend(frameon=False, ncol=4, fontsize=8)
    ax[1].hist(reached["days_to_prof"], bins=range(56, 150, 7), color=PAL["teal"], edgecolor="white")
    ax[1].set(title="Days to proficiency (reached only)", xlabel="Days since onboarding", ylabel="Employees")
    plt.tight_layout(); plt.savefig(FIG / "D_proficiency.png"); plt.close()


def analysis_e(d, f, res):
    wk = f["weekly"].copy()
    iv = d["training_interventions"].copy()
    acc = wk.set_index(["employee_id", "week"])["accuracy"]
    def window(eid, a, b):
        vals = [acc.get((eid, w)) for w in range(a, b + 1) if (eid, w) in acc.index]
        return float(np.mean(vals)) if vals else np.nan
    # treated: pre = the 2 weeks up to and including trigger week; post = weeks +2..+4 after trigger
    rows = []
    for _, r in iv.iterrows():
        w0 = int(r["trigger_week"])
        rows.append({"employee_id": r["employee_id"], "week0": w0, "treated": 1, "type": r["intervention_type"],
                     "pre": window(r["employee_id"], w0 - 1, w0), "post": window(r["employee_id"], w0 + 2, w0 + 4),
                     "intervention_id": r["intervention_id"]})
    t = pd.DataFrame(rows)
    # first intervention per employee for the primary comparison
    t1 = t.sort_values("week0").drop_duplicates("employee_id")
    # comparison group: untreated employees whose accuracy fell below the same trigger line (<82%) in weeks 3-9
    treated_ids = set(iv["employee_id"])
    cand = wk[(wk["week"].between(3, 9)) & (wk["accuracy"] < 82.0) & (~wk["employee_id"].isin(treated_ids))]
    c1 = cand.sort_values("week").drop_duplicates("employee_id")
    ctrl = pd.DataFrame({"employee_id": c1["employee_id"], "week0": c1["week"], "treated": 0, "type": "None"})
    ctrl["pre"] = [window(r.employee_id, r.week0 - 1, r.week0) for r in ctrl.itertuples()]
    ctrl["post"] = [window(r.employee_id, r.week0 + 2, r.week0 + 4) for r in ctrl.itertuples()]
    both = pd.concat([t1, ctrl], ignore_index=True).dropna(subset=["pre", "post"])
    both["change"] = both["post"] - both["pre"]
    tr, ct = both[both["treated"] == 1], both[both["treated"] == 0]
    tt = stats.ttest_rel(tr["post"], tr["pre"])
    wil = stats.wilcoxon(tr["post"], tr["pre"])
    d_paired = cohens_d_paired((tr["post"] - tr["pre"]).values)
    tt_c = stats.ttest_rel(ct["post"], ct["pre"]) if len(ct) > 2 else None
    diff_t = stats.ttest_ind(tr["change"], ct["change"], equal_var=False) if len(ct) > 2 else None
    # adjusted difference-in-differences style model: change ~ treated + pre-level + trigger week
    did = smf.ols("change ~ treated + pre + week0", data=both).fit(cov_type="HC3")
    # by type
    by_type = tr.groupby("type").agg(n=("change", "count"), pre=("pre", "mean"), post=("post", "mean"),
                                      change=("change", "mean"), sd=("change", "std")).reset_index().sort_values("change", ascending=False)
    by_type.round(2).to_csv(TAB / "E_by_type.csv", index=False)
    kw = stats.kruskal(*[g["change"].values for _, g in tr.groupby("type")])
    # recurring errors: share of errors in the intervention's target category pre vs post is not stored per type,
    # so use total error rate per audited task
    q = d["quality_audits"].set_index(["employee_id", "week"])
    def err_rate(eid, a, b):
        sub = [q.loc[(eid, w)] for w in range(a, b + 1) if (eid, w) in q.index]
        if not sub: return np.nan
        err = sum(s[ERR_COLS].sum() for s in sub); n = sum(s["audited_tasks"] for s in sub)
        return 100 * err / n
    tr = tr.copy()
    tr["err_pre"] = [err_rate(r.employee_id, r.week0 - 1, r.week0) for r in tr.itertuples()]
    tr["err_post"] = [err_rate(r.employee_id, r.week0 + 2, r.week0 + 4) for r in tr.itertuples()]
    # time to improvement: first week after intervention reaching +3 pts over pre
    ttimp = []
    for r in tr.itertuples():
        hit = np.nan
        for k in range(1, 7):
            v = acc.get((r.employee_id, r.week0 + k))
            if v is not None and v >= r.pre + 3:
                hit = k; break
        ttimp.append(hit)
    tr["weeks_to_improve"] = ttimp
    n_multi = int((iv.groupby("employee_id").size() >= 2).sum())
    both.round(3).to_csv(TAB / "E_comparison_data.csv", index=False)
    res["E"] = {
        "n_treated": int(len(tr)), "n_comparison": int(len(ct)),
        "treated_pre": float(tr["pre"].mean()), "treated_post": float(tr["post"].mean()),
        "treated_change": float(tr["change"].mean()),
        "treated_ttest_p": float(tt.pvalue), "treated_wilcoxon_p": float(wil.pvalue), "treated_d": d_paired,
        "comparison_pre": float(ct["pre"].mean()), "comparison_post": float(ct["post"].mean()),
        "comparison_change": float(ct["change"].mean()),
        "comparison_ttest_p": float(tt_c.pvalue) if tt_c is not None else None,
        "diff_in_change_welch_p": float(diff_t.pvalue) if diff_t is not None else None,
        "adj_effect_pts": float(did.params["treated"]), "adj_effect_p": float(did.pvalues["treated"]),
        "adj_effect_ci": [float(x) for x in did.conf_int().loc["treated"]],
        "by_type": by_type.round(2).to_dict("records"), "kruskal_type_p": float(kw.pvalue),
        "err_rate_pre": float(tr["err_pre"].mean()), "err_rate_post": float(tr["err_post"].mean()),
        "median_weeks_to_improve": float(np.nanmedian(tr["weeks_to_improve"])),
        "pct_improved_within_6w": 100 * float(tr["weeks_to_improve"].notna().mean()),
        "n_employees_multiple": n_multi, "n_interventions": int(len(iv)),
        "n_employees_intervened": int(iv["employee_id"].nunique()),
    }
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 3.6))
    xs = ["Refresher", "No refresher"]
    ax[0].bar([0 - .18, 1 - .18], [tr["pre"].mean(), ct["pre"].mean()], .36, color=PAL["grey"], label="Before")
    ax[0].bar([0 + .18, 1 + .18], [tr["post"].mean(), ct["post"].mean()], .36, color=PAL["teal"], label="After (weeks +2 to +4)")
    ax[0].set_xticks([0, 1], xs); ax[0].set_ylim(70, 95)
    ax[0].set(title="Audit accuracy around the trigger week (%)"); ax[0].legend(frameon=False, fontsize=8)
    bt = by_type.sort_values("change")
    ax[1].barh(bt["type"], bt["change"], xerr=1.96 * bt["sd"] / np.sqrt(bt["n"]), color=PAL["navy"], capsize=3)
    ax[1].set(title="Accuracy change by intervention type (pts, 95% CI)")
    plt.tight_layout(); plt.savefig(FIG / "E_interventions.png"); plt.close()


def kpis(d, f, res):
    emp, tr, q = d["employees"], d["training_records"], d["quality_audits"]
    wk = f["weekly"]
    comp = 100 * (tr["status"] == "Completed").mean()
    # employee completion: all 10 modules completed
    ce = tr.groupby("employee_id").apply(lambda g: (g["status"] == "Completed").sum() == 10, include_groups=False)
    ce = ce.reindex(emp["employee_id"]).fillna(False)
    res["KPI"] = {
        "employees": int(len(emp)), "module_completion_rate": float(comp),
        "employees_all_modules_completed_pct": 100 * float(ce.mean()),
        "audit_accuracy_pooled": 100 * float(q["correct_decisions"].sum() / q["audited_tasks"].sum()),
        "sla_pooled": 100 * float(d["operational_metrics"]["tasks_within_sla"].sum() / d["operational_metrics"]["tasks_handled"].sum()),
        "median_days_to_proficiency_km": res["D"]["km_median_days"],
        "pct_proficient": res["D"]["pct_proficient"],
        "audited_tasks": int(q["audited_tasks"].sum()),
    }


def main() -> dict:
    for p in (FIG, TAB):
        p.mkdir(parents=True, exist_ok=True)
    d = load()
    feats = build_features(d)
    f = feats["employee"]
    res: dict = {"assumptions": {"acc_threshold": ACC_THRESHOLD, "sla_threshold": SLA_THRESHOLD,
                                 "min_audits": MIN_AUDITS, "streak_weeks": STREAK, "pass_mark": PASS_MARK}}
    analysis_a(d, f, res)
    analysis_b(d, f, res)
    analysis_c(d, feats, res)
    analysis_d(d, f, res)
    analysis_e(d, feats, res)
    kpis(d, feats, res)
    f.to_csv(PROC / "employee_features.csv", index=False)
    feats["weekly"].to_csv(PROC / "weekly_employee_metrics.csv", index=False)
    (REP / "results.json").write_text(json.dumps(res, indent=2, default=lambda o: None if o != o else float(o)))
    return res


if __name__ == "__main__":
    out = main()
    print(json.dumps({k: out[k] for k in ("KPI",)}, indent=2))
