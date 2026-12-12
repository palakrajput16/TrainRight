"""TrainRight interactive dashboard (Streamlit).

Run from the repo root:  streamlit run app/streamlit_app.py
Needs the pipeline outputs first:  python src/run_pipeline.py
All data is synthetic.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st
from statsmodels.duration.survfunc import SurvfuncRight

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
PROC, REP = ROOT / "data" / "processed", ROOT / "reports"
NAVY, TEAL, AMBER, RED, GREY = "#1B2A41", "#0F8B8D", "#EC9A29", "#C8553D", "#8D99AE"
ERR_LABEL = {"err_context": "Context misjudgment", "err_policy": "Policy misapplication", "err_escalation": "Wrong escalation",
             "err_tool": "Tool/workflow error", "err_standards": "Standards lapse"}

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "Nimbus Roman", "FreeSerif", "DejaVu Serif"],
                     "axes.spines.top": False, "axes.spines.right": False, "axes.titleweight": "bold"})
st.set_page_config(page_title="TrainRight", page_icon=":bar_chart:", layout="wide")
st.markdown("""<style>
html, body, .stApp, .stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6,
.stApp button, .stApp input, .stApp textarea, .stApp table, .stApp th, .stApp td, .stApp caption,
[data-testid="stMetricValue"], [data-testid="stMetricLabel"], [data-testid="stCaptionContainer"],
[data-testid="stMarkdownContainer"], [data-baseweb="tab"], [data-baseweb="select"], [data-baseweb="tag"]
{font-family: "Times New Roman", Times, "Liberation Serif", serif !important;}
.stApp {font-size: 1.05rem;}
.block-container {padding-top: 1.6rem;}
div[data-testid="stMetric"] {background:#EEF3F7; padding:12px 14px; border-radius:10px;}
div[data-testid="stMetricValue"] {color:#0F8B8D;}
</style>""", unsafe_allow_html=True)


@st.cache_data
def load():
    need = ["employees", "assessment_scores", "training_records", "quality_audits", "operational_metrics",
            "training_interventions", "employee_features", "weekly_employee_metrics"]
    missing = [n for n in need if not (PROC / f"{n}.csv").exists()]
    if missing or not (REP / "results.json").exists():
        return None
    d = {n: pd.read_csv(PROC / f"{n}.csv") for n in need}
    d["results"] = json.loads((REP / "results.json").read_text())
    d["dq"] = pd.read_csv(PROC / "data_quality_log.csv")
    return d


D = load()
st.title("TrainRight")
st.caption("Training effectiveness and quality analytics. Simulated onboarding of 200 content moderators. All data is synthetic.")
if D is None:
    st.error("Pipeline outputs not found. From the repo root run:  python src/run_pipeline.py   then reload this page.")
    st.stop()

R = D["results"]
emp = D["employee_features"]

# ------------------------------------------------------------------ filters
with st.sidebar:
    st.header("Filters")
    cohorts = st.multiselect("Cohort", sorted(emp["cohort"].unique()), default=sorted(emp["cohort"].unique()))
    teams = st.multiselect("Team", sorted(emp["team"].unique()), default=sorted(emp["team"].unique()))
    shifts = st.multiselect("Shift", sorted(emp["shift"].unique()), default=sorted(emp["shift"].unique()))
    st.divider()
    st.caption("Filters apply to the Overview, Training, Quality and Proficiency tabs. Statistical results on the Refreshers tab are computed on the full population.")

mask = emp["cohort"].isin(cohorts) & emp["team"].isin(teams) & emp["shift"].isin(shifts)
ids = set(emp.loc[mask, "employee_id"])
e = emp[mask]
wk = D["weekly_employee_metrics"][lambda x: x["employee_id"].isin(ids)]
asm = D["assessment_scores"][lambda x: x["employee_id"].isin(ids)]
qa = D["quality_audits"][lambda x: x["employee_id"].isin(ids)]
ops = D["operational_metrics"][lambda x: x["employee_id"].isin(ids)]
tr = D["training_records"][lambda x: x["employee_id"].isin(ids)]

if len(e) == 0:
    st.warning("No employees match the current filters.")
    st.stop()


def line_fig(df, ylabel, target=None):
    fig, ax = plt.subplots(figsize=(8, 3.4))
    for col in df.columns:
        ax.plot(df.index, df[col], marker="o", ms=3, lw=1.6, label=col)
    if target:
        ax.axhline(target, color=NAVY, ls="--", lw=1)
    ax.set_xlabel("Week since training ended"); ax.set_ylabel(ylabel); ax.legend(frameon=False, ncol=4, fontsize=8)
    return fig


def pct(a, b):
    return 100 * a / b if b else float("nan")


t_over, t_train, t_qual, t_prof, t_ref, t_dq, t_meth = st.tabs(
    ["Overview", "Training", "Quality", "Proficiency", "Refreshers", "Data quality", "Method and limits"])

# ------------------------------------------------------------------ overview
with t_over:
    c = st.columns(6)
    c[0].metric("Employees", f"{len(e)}")
    c[1].metric("Module completion", f"{pct((tr['status'] == 'Completed').sum(), len(tr)):.1f}%")
    c[2].metric("Avg post-test", f"{asm['post_score'].mean():.1f}")
    c[3].metric("Audit accuracy", f"{pct(qa['correct_decisions'].sum(), qa['audited_tasks'].sum()):.1f}%")
    c[4].metric("SLA compliance", f"{pct(ops['tasks_within_sla'].sum(), ops['tasks_handled'].sum()):.1f}%")
    c[5].metric("Proficient by week 12", f"{100 * e['proficient'].mean():.1f}%")
    left, right = st.columns(2)
    with left:
        st.subheader("Audit accuracy by week")
        curve = wk.groupby(["week", "cohort"]).apply(lambda g: 100 * g["correct_decisions"].sum() / g["audited_tasks"].sum(), include_groups=False).unstack()
        st.pyplot(line_fig(curve, "Accuracy (%)", target=90), clear_figure=True)
        st.caption("Weeks since the 8-week training programme ended. Target is 90%.")
    with right:
        st.subheader("Mean post-test score by module")
        names = pd.read_csv(PROC / "training_modules.csv").set_index("module_id")["module_name"]
        mm = asm.groupby("module_id")["post_score"].mean().rename(index=names).sort_values()
        fig, ax = plt.subplots(figsize=(6, 3.6))
        ax.barh(mm.index, mm.values, color=[RED if v < 75 else TEAL for v in mm.values])
        ax.axvline(70, color=NAVY, ls="--", lw=1)
        ax.spines[["top", "right"]].set_visible(False); ax.tick_params(labelsize=8); ax.set_xlabel("Score (dashed = pass mark 70)")
        st.pyplot(fig, clear_figure=True)
    st.image(str(REP / "figures" / "dashboard.png"), caption="Static executive dashboard (full population)") if (REP / "figures" / "dashboard.png").exists() else None

# ------------------------------------------------------------------ training
with t_train:
    st.subheader("Is training improving assessed knowledge?")
    pair = asm.dropna(subset=["pre_score", "post_score"])
    g = pair.groupby("employee_id")[["pre_score", "post_score"]].mean()
    a, b, c3 = st.columns(3)
    a.metric("Mean pre-test", f"{g['pre_score'].mean():.1f}")
    b.metric("Mean post-test", f"{g['post_score'].mean():.1f}")
    c3.metric("Mean gain", f"+{(g['post_score'] - g['pre_score']).mean():.1f}")
    fig, ax = plt.subplots(figsize=(8, 3))
    ax.hist(g["pre_score"], bins=18, alpha=0.75, color=GREY, label="Pre-test"); ax.hist(g["post_score"], bins=18, alpha=0.75, color=TEAL, label="Post-test")
    ax.legend(frameon=False); ax.spines[["top", "right"]].set_visible(False); ax.set_xlabel("Employee mean score"); ax.set_ylabel("Employees")
    st.pyplot(fig, clear_figure=True)
    st.subheader("Module scorecard")
    names = pd.read_csv(PROC / "training_modules.csv").set_index("module_id")["module_name"]
    sc = asm.groupby("module_id").agg(pre=("pre_score", "mean"), post=("post_score", "mean"),
                                      fail_rate=("post_score", lambda s: 100 * (s.dropna() < 70).mean())).round(1)
    sc.insert(0, "module", names.reindex(sc.index)); sc["gain"] = (sc["post"] - sc["pre"]).round(1)
    time = tr.groupby("module_id")["time_spent_min"].mean().round(0)
    sc["avg_minutes"] = time
    st.dataframe(sc.sort_values("post").style.background_gradient(subset=["post"], cmap="RdYlGn", vmin=55, vmax=95))
    st.subheader("Cohort by module heatmap (mean post-test)")
    hm = asm.merge(D["employees"][["employee_id", "cohort"]], on="employee_id").pivot_table(index="module_id", columns="cohort", values="post_score", aggfunc="mean").round(1)
    hm.index = [f"{i} {names[i]}" for i in hm.index]
    st.dataframe(hm.style.background_gradient(cmap="RdYlGn", vmin=55, vmax=95))

# ------------------------------------------------------------------ quality
with t_qual:
    st.subheader("Does training translate into real-world quality?")
    fe = e.dropna(subset=["post_avg", "acc_pooled"])
    r = np.corrcoef(fe["post_avg"], fe["acc_pooled"])[0, 1] if len(fe) > 2 else float("nan")
    l, rgt = st.columns(2)
    with l:
        fig, ax = plt.subplots(figsize=(6, 4))
        pal = {"C1": TEAL, "C2": NAVY, "C3": RED, "C4": AMBER}
        for c_, gg in fe.groupby("cohort"):
            ax.scatter(gg["post_avg"], gg["acc_pooled"], s=16, alpha=0.8, color=pal.get(c_, GREY), label=c_)
        if len(fe) > 2:
            m, bb = np.polyfit(fe["post_avg"], fe["acc_pooled"], 1); xs = np.linspace(fe["post_avg"].min(), fe["post_avg"].max(), 20); ax.plot(xs, m * xs + bb, color=NAVY, lw=1)
        ax.set_title(f"Post-test vs audit accuracy (r = {r:.2f})", fontsize=10, fontweight="bold")
        ax.set_xlabel("Mean post-test score"); ax.set_ylabel("Audit accuracy (%)"); ax.legend(frameon=False, ncol=4, fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
        st.pyplot(fig, clear_figure=True)
        st.caption("An association in simulated data, not a validated prediction.")
    with rgt:
        st.markdown("**Share of audited errors by category**")
        tot = qa[list(ERR_LABEL)].sum().rename(index=ERR_LABEL)
        sh = (100 * tot / tot.sum()).sort_values()
        fig, ax = plt.subplots(figsize=(6, 4))
        ax.barh(sh.index, sh.values, color=AMBER)
        for i, v in enumerate(sh.values):
            ax.text(v + 0.4, i, f"{v:.1f}%", va="center", fontsize=9)
        ax.set_xlabel("% of all errors"); ax.set_xlim(0, sh.max() * 1.2)
        st.pyplot(fig, clear_figure=True)
    st.markdown("**Weekly SLA compliance**")
    slac = wk.dropna(subset=["sla"]).groupby(["week", "cohort"]).apply(lambda g: 100 * g["within"].sum() / g["tasks"].sum(), include_groups=False).unstack()
    st.pyplot(line_fig(slac, "SLA compliance (%)", target=95), clear_figure=True)
    st.markdown("**Employees below 85% accuracy in their latest audited week**")
    last = wk.sort_values("week").groupby("employee_id").tail(1)
    low = last[last["accuracy"] < 85][["employee_id", "cohort", "team", "shift", "week", "audited_tasks", "accuracy"]].round(1).sort_values("accuracy")
    st.dataframe(low, hide_index=True)

# ------------------------------------------------------------------ proficiency
with t_prof:
    st.subheader("How long until employees become proficient?")
    st.markdown("Proficient means accuracy of at least 90% and SLA of at least 95% in **three consecutive calendar weeks**, each with at least 30 audited tasks. "
                "Employees who have not reached it are treated as censored, never given a time.")
    fig, ax = plt.subplots(figsize=(8, 3.8))
    rows = []
    for c_, gg in e.groupby("cohort"):
        s = SurvfuncRight(gg["observed_days"].to_numpy(), gg["proficient"].astype(int).to_numpy())
        ax.step(s.surv_times, 1 - s.surv_prob, where="post", lw=1.8, label=c_)
        med = s.quantile(0.5)
        rows.append({"cohort": c_, "employees": len(gg), "proficient": int(gg["proficient"].sum()), "proficient_%": round(100 * gg["proficient"].mean(), 1),
                     "median_days (Kaplan-Meier)": ("not reached" if not np.isfinite(med) else str(int(med)))})
    ax.set_xlabel("Days since joining"); ax.set_ylabel("Share proficient"); ax.legend(frameon=False, ncol=4); ax.spines[["top", "right"]].set_visible(False)
    st.pyplot(fig, clear_figure=True)
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption(f"Population log-rank test across cohorts: p = {R['D']['logrank_p']:.3f}. Higher post-test scores are associated with faster proficiency (hazard ratio per point "
               f"{next(x for x in R['D']['cox'] if x['term'] == 'post_avg')['hazard_ratio']:.2f}).")

# ------------------------------------------------------------------ refreshers
with t_ref:
    E = R["E"]
    st.subheader("Does refresher training work?")
    a, b, c4, d4 = st.columns(4)
    a.metric("Treated employees", E["n_treated"]); b.metric("Raw accuracy change", f"+{E['treated_change']:.1f} pts")
    c4.metric("Similar untreated change", f"+{E['comparison_change']:.1f} pts")
    d4.metric("Adjusted effect", f"{E['adj_effect_pts']:.1f} pts", help=f"95% CI {E['adj_effect_ci'][0]:.1f} to {E['adj_effect_ci'][1]:.1f}, p = {E['adj_effect_p']:.2f}")
    st.markdown(f"Treated employees improved a lot, but employees who were just as low and did not get a refresher improved almost as much (regression to the mean). "
                f"After adjusting, the effect is **{E['adj_effect_pts']:.1f} points** (95% CI {E['adj_effect_ci'][0]:.1f} to {E['adj_effect_ci'][1]:.1f}). "
                f"The data cannot distinguish that from zero, so a randomised pilot is the right next step.")
    st.image(str(REP / "figures" / "E_interventions.png")) if (REP / "figures" / "E_interventions.png").exists() else None
    st.markdown("**Change by intervention type (treated, first intervention)**")
    st.dataframe(pd.DataFrame(E["by_type"]), hide_index=True)
    st.caption(f"Types differ? Kruskal-Wallis p = {E['kruskal_type_p']:.2f}. These figures are population-level and do not change with the sidebar filters.")

# ------------------------------------------------------------------ data quality
with t_dq:
    st.subheader("What was wrong with the raw data, and what was done")
    st.dataframe(D["dq"], hide_index=True)
    try:
        from cleaning import clean_all
        from validation import validate
        cleaned, _, _ = clean_all()
        v = validate(cleaned)
        st.success(f"{int(v['passed'].sum())} of {len(v)} validation checks pass on the cleaned data.")
        with st.expander("All validation checks"):
            st.dataframe(v, hide_index=True)
    except Exception as ex:  # pragma: no cover
        st.info(f"Validation not run: {ex}")
    q = sorted(PROC.glob("quarantine_*.csv"))
    if q:
        st.markdown("**Quarantined rows (kept, never silently deleted)**")
        st.dataframe(pd.DataFrame({"table": [p.stem.replace("quarantine_", "") for p in q], "rows": [len(pd.read_csv(p)) for p in q]}), hide_index=True)

# ------------------------------------------------------------------ method
with t_meth:
    st.subheader("Definitions")
    kd = ROOT / "docs" / "kpi_definitions.md"
    st.markdown(kd.read_text() if kd.exists() else "See docs/kpi_definitions.md")
    st.subheader("Limits")
    st.markdown("""
- The data is simulated and the generator builds in the relationships, so effects look cleaner than real data would show.
- Thresholds (90% accuracy, 95% SLA, 30 audited tasks, 3 weeks) are assumptions.
- Audit accuracy is not adjusted for task difficulty or sampling.
- The refresher comparison group is small and not randomised.
""")
