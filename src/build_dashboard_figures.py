"""Static matplotlib visuals for the README and reports: executive dashboard and pipeline diagram.

Reads reports/results.json, reports/tables/*.csv and data/processed/employee_features.csv.
Writes reports/figures/dashboard.png and reports/figures/pipeline.png.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from statsmodels.duration.survfunc import SurvfuncRight

ROOT = Path(__file__).resolve().parents[1]
FIG, TAB, PROC = ROOT / "reports" / "figures", ROOT / "reports" / "tables", ROOT / "data" / "processed"
NAVY, TEAL, AMBER, RED, GREY, LIGHT = "#1B2A41", "#0F8B8D", "#EC9A29", "#C8553D", "#8D99AE", "#EEF3F7"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "Nimbus Roman", "FreeSerif", "DejaVu Serif"], "axes.spines.top": False, "axes.spines.right": False, "axes.titleweight": "bold",
                     "axes.titlesize": 10, "axes.labelsize": 8.5, "xtick.labelsize": 8, "ytick.labelsize": 8})


def dashboard() -> None:
    R = json.loads((ROOT / "reports" / "results.json").read_text())
    K, A, C, D, E = R["KPI"], R["A"], R["C"], R["D"], R["E"]
    curve = pd.read_csv(TAB / "C_weekly_curve.csv")
    mods = pd.read_csv(TAB / "B_module_summary.csv").sort_values("post")
    feats = pd.read_csv(TAB / "C_employee_features.csv")
    ef = pd.read_csv(PROC / "employee_features.csv")
    wk = pd.read_csv(PROC / "weekly_employee_metrics.csv")
    cacc = wk.groupby(["cohort", "week"]).apply(lambda g: 100 * g["correct_decisions"].sum() / g["audited_tasks"].sum(), include_groups=False).reset_index(name="acc")

    fig = plt.figure(figsize=(16, 10.5), facecolor="white")
    gs = fig.add_gridspec(3, 6, height_ratios=[0.42, 1, 1], hspace=0.5, wspace=1.1, left=0.05, right=0.97, top=0.9, bottom=0.06)
    fig.text(0.05, 0.955, "TrainRight: Executive Dashboard", fontsize=20, fontweight="bold", color=NAVY)
    fig.text(0.05, 0.93, "Simulated onboarding of 200 content moderators | 4 cohorts | 8 weeks training, 12 weeks monitoring", fontsize=10, color=GREY)

    tiles = [(f"{K['employees']}", "Employees"), (f"{K['module_completion_rate']:.1f}%", "Module completion"), (f"{K['audit_accuracy_pooled']:.1f}%", "Audit accuracy"),
             (f"{K['sla_pooled']:.1f}%", "SLA compliance"), (f"{K['pct_proficient']:.1f}%", "Proficient by week 12"), (f"{K['median_days_to_proficiency_km']:.0f} d", "Median to proficiency")]
    for i, (big, small) in enumerate(tiles):
        ax = fig.add_subplot(gs[0, i]); ax.axis("off")
        ax.add_patch(FancyBboxPatch((0.02, 0.05), 0.96, 0.9, boxstyle="round,pad=0.01,rounding_size=0.06", fc=LIGHT, ec="none", transform=ax.transAxes))
        ax.text(0.5, 0.58, big, ha="center", va="center", fontsize=22, fontweight="bold", color=TEAL, transform=ax.transAxes)
        ax.text(0.5, 0.18, small, ha="center", va="center", fontsize=9, color=GREY, transform=ax.transAxes)

    ax = fig.add_subplot(gs[1, 0:2])
    for c, g in cacc.groupby("cohort"):
        ax.plot(g["week"], g["acc"], marker="o", ms=3, lw=1.6, label=c)
    ax.axhline(90, color=NAVY, ls="--", lw=1); ax.text(12, 90.3, "target 90%", ha="right", fontsize=7.5, color=NAVY)
    ax.set(title="Audit accuracy by week since training ended", xlabel="Week", ylabel="Accuracy (%)"); ax.legend(frameon=False, ncol=4, fontsize=7.5)

    ax = fig.add_subplot(gs[1, 2:4])
    import textwrap
    ax.barh([textwrap.fill(n, 20) for n in mods["module_name"]], mods["post"], color=[RED if v < 75 else TEAL for v in mods["post"]])
    ax.axvline(70, color=NAVY, ls="--", lw=1)
    ax.set(title="Mean post-test score by module", xlabel="Score (dashed = pass mark 70)"); ax.tick_params(axis="y", labelsize=6.5)

    ax = fig.add_subplot(gs[1, 4:6])
    es = pd.DataFrame(R["B"]["error_share"]).sort_values("share")
    ax.barh([textwrap.fill(n, 16) for n in es["label"]], es["share"], color=AMBER)
    for i, v in enumerate(es["share"]):
        ax.text(v + 0.4, i, f"{v:.1f}%", va="center", fontsize=8)
    ax.set(title="Share of audited errors by category", xlabel="% of all errors"); ax.set_xlim(0, es["share"].max() * 1.2)

    ax = fig.add_subplot(gs[2, 0:2])
    for c, g in ef.groupby("cohort"):
        obs = g["observed_days"].to_numpy(); ev = g["proficient"].astype(int).to_numpy()
        s = SurvfuncRight(obs, ev)
        ax.step(s.surv_times, 1 - s.surv_prob, where="post", lw=1.8, label=c)
    ax.set(title=f"Cumulative share proficient ({D['pct_proficient']:.0f}% by week 12)", xlabel="Days since joining", ylabel="Share proficient"); ax.legend(frameon=False, ncol=4, fontsize=7.5)

    ax = fig.add_subplot(gs[2, 2:4])
    palette = {"C1": TEAL, "C2": NAVY, "C3": RED, "C4": AMBER}
    for c, g in feats.groupby("cohort"):
        ax.scatter(g["post_avg"], g["acc_pooled"], s=14, alpha=0.75, color=palette.get(c, GREY), label=c)
    m, b = np.polyfit(feats["post_avg"], feats["acc_pooled"], 1); xs = np.linspace(feats["post_avg"].min(), feats["post_avg"].max(), 20)
    ax.plot(xs, m * xs + b, color=NAVY, lw=1)
    ax.set(title=f"Post-test score vs audit accuracy (r = {C['pearson_post_vs_acc'][0]:.2f})", xlabel="Mean post-test score", ylabel="Audit accuracy (%)")
    ax.legend(frameon=False, ncol=4, fontsize=7.5)

    ax = fig.add_subplot(gs[2, 4:6])
    x = np.arange(2); w = 0.36
    ax.bar(x - w / 2, [E["treated_pre"], E["comparison_pre"]], w, color=GREY, label="Before")
    ax.bar(x + w / 2, [E["treated_post"], E["comparison_post"]], w, color=TEAL, label="After")
    for xi, (a, b_) in enumerate([(E["treated_pre"], E["treated_post"]), (E["comparison_pre"], E["comparison_post"])]):
        ax.text(xi - w / 2, a + 0.4, f"{a:.1f}", ha="center", fontsize=8); ax.text(xi + w / 2, b_ + 0.4, f"{b_:.1f}", ha="center", fontsize=8)
    ax.set_xticks(x, [f"Refresher (n={E['n_treated']})", f"No refresher (n={E['n_comparison']})"]); ax.set_ylim(70, 96)
    ax.set(title=f"Refresher effect: raw +{E['treated_change']:.1f}, adjusted {E['adj_effect_pts']:.1f} pts"); ax.legend(frameon=False, fontsize=7.5, loc="upper left")
    fig.text(0.05, 0.015, "Data is synthetic. Effects reflect simulation settings, not any real organisation.", fontsize=8, color=GREY)
    fig.savefig(FIG / "dashboard.png", dpi=130); plt.close(fig)


def pipeline() -> None:
    fig, ax = plt.subplots(figsize=(14, 4.2)); ax.axis("off"); ax.set_xlim(0, 14); ax.set_ylim(0, 4.2)
    steps = [("1  Generate", "src/data_generation.py\n7 raw tables\ninjected faults"), ("2  Clean", "src/cleaning.py\nquarantine, log,\nnever silently delete"),
             ("3  Validate", "src/validation.py\n26 checks\n+ pytest suite"), ("4  Analyse", "src/analysis.py\nstats A to E\nSQL queries"),
             ("5  Report", "Excel MIS, PDFs,\ndeck, weekly report,\nmatplotlib dashboard"), ("6  Explore", "Streamlit app\nfilters by cohort,\nteam and shift")]
    for i, (h, t) in enumerate(steps):
        x = 0.3 + i * 2.3
        ax.add_patch(FancyBboxPatch((x, 0.8), 2.0, 2.4, boxstyle="round,pad=0.03,rounding_size=0.12", fc=LIGHT, ec=NAVY, lw=1.2))
        ax.text(x + 1.0, 2.85, h, ha="center", fontsize=11, fontweight="bold", color=TEAL)
        ax.text(x + 1.0, 1.85, t, ha="center", va="center", fontsize=8.5, color=NAVY)
        if i < len(steps) - 1:
            ax.add_patch(FancyArrowPatch((x + 2.03, 2.0), (x + 2.27, 2.0), arrowstyle="-|>", mutation_scale=14, color=NAVY))
    ax.text(7, 0.3, "raw data is never edited  |  every number in a report is read from reports/results.json  |  fixed seed, fully reproducible", ha="center", fontsize=9, color=GREY)
    fig.savefig(FIG / "pipeline.png", dpi=130, bbox_inches="tight"); plt.close(fig)


if __name__ == "__main__":
    dashboard(); pipeline(); print("figures written")
