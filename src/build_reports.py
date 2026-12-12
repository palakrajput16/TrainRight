"""Build findings.pdf, executive_summary.pdf and recommendations_tracker.xlsx from reports/results.json."""
from __future__ import annotations

import json
import math
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
REP = ROOT / "reports"
FIG = REP / "figures"
R = json.loads((REP / "results.json").read_text())
NAVY, TEAL, AMBER, RED = colors.HexColor("#1B2A41"), colors.HexColor("#0F8B8D"), colors.HexColor("#EC9A29"), colors.HexColor("#C8553D")

def _fonts():
    """Use real Times New Roman if installed (Windows), else the PDF-standard Times fonts."""
    win = Path(r"C:\Windows\Fonts")
    files = {"TNR": "times.ttf", "TNR-Bold": "timesbd.ttf", "TNR-Italic": "timesi.ttf", "TNR-BoldItalic": "timesbi.ttf"}
    try:
        if all((win / f).exists() for f in files.values()):
            for name, f in files.items():
                pdfmetrics.registerFont(TTFont(name, str(win / f)))
            pdfmetrics.registerFontFamily("TNR", normal="TNR", bold="TNR-Bold", italic="TNR-Italic", boldItalic="TNR-BoldItalic")
            return "TNR", "TNR-Bold"
    except Exception:
        pass
    return "Times-Roman", "Times-Bold"


FONT, FONT_B = _fonts()
ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontName=FONT_B, fontSize=18, textColor=NAVY, spaceAfter=6)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontName=FONT_B, fontSize=13, textColor=NAVY, spaceBefore=10, spaceAfter=4)
H3 = ParagraphStyle("H3", parent=ss["Heading3"], fontName=FONT_B, fontSize=11.5, textColor=NAVY, spaceBefore=6, spaceAfter=3)
B = ParagraphStyle("B", parent=ss["BodyText"], fontName=FONT, fontSize=10.5, leading=14, alignment=TA_LEFT, spaceAfter=5)
SM = ParagraphStyle("SM", parent=B, fontSize=8, leading=10.5, textColor=colors.HexColor("#5C6B7A"))
CELL = ParagraphStyle("CELL", parent=B, fontSize=8.5, leading=11, spaceAfter=0)
CELLB = ParagraphStyle("CELLB", parent=CELL, fontName=FONT_B, textColor=colors.white)

def p(x):
    return "p < 0.001" if x < 0.001 else f"p = {x:.3f}"


A, Bm, C, D, E, K = R["A"], R["B"], R["C"], R["D"], R["E"], R["KPI"]
mods = {m["module_id"]: m for m in Bm["module_table"]}
m04, m10, m05 = mods["M04"], mods["M10"], mods["M05"]
err = {x["label"]: x["share"] for x in Bm["error_share"]}
cohort_prof = {c["cohort"]: c for c in D["cohort_table"]}
cohort_gain = {c["cohort"]: c for c in A["cohort_table"]}
cox_post = next(x for x in D["cox"] if x["term"] == "post_avg")
ramp_weeks = (D["km_median_days"] - 56) / 7
low_cohort = min(cohort_prof.values(), key=lambda c: c["pct_proficient"])["cohort"]
low_gain_cohort = min(cohort_gain.values(), key=lambda c: c["gain"])["cohort"]
sig_cohort = D["logrank_p"] < 0.05
sig_ref = E["adj_effect_p"] < 0.05
sig_type = E["kruskal_type_p"] < 0.05
seg = {x["segment"]: x["employees"] for x in C["segments"]}
n_sw = seg.get("Strong score, weak quality", 0)
worse_txt = "No employee scored lower overall" if A["n_employees_worse_overall"] == 0 else f"{A['n_employees_worse_overall']} employees scored lower overall"
other_sig = [x["term"] for x in D["cox"] if x["term"] != "post_avg" and x["p"] < 0.05]
cohort_note = (f"The log-rank test across cohorts gives {p(D['logrank_p'])}, a marginal difference, so treat it as a lead to investigate rather than a proven cause." if sig_cohort
               else f"The log-rank test across cohorts is not significant ({p(D['logrank_p'])}), so this is a flag to investigate, not a proven problem.")
ref_clause = ("which is statistically distinguishable from zero but small" if sig_ref else "which cannot be statistically distinguished from zero")


def tbl(rows, widths, head=True, zebra=True, fs=8.5):
    data = [[Paragraph(str(c), CELLB if (head and i == 0) else CELL) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if head else 0)
    st = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D0D7DE")),
          ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if head:
        st.append(("BACKGROUND", (0, 0), (-1, 0), NAVY))
    if zebra:
        for i in range(1, len(rows)):
            if i % 2 == 0:
                st.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#F3F6F9")))
    t.setStyle(TableStyle(st))
    return t


def img(name, w=17):
    from PIL import Image as PI
    im = PI.open(FIG / name)
    return Image(str(FIG / name), width=w * cm, height=w * cm * im.size[1] / im.size[0])


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont(FONT, 8)
    canvas.setFillColor(colors.HexColor("#5C6B7A"))
    canvas.drawString(2 * cm, 1.1 * cm, "TrainRight | Simulated data. Not real operations data. Findings describe the generated dataset (seed 42).")
    canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, f"Page {doc.page}")
    canvas.restoreState()


RECS = [
    ("R1", "Rebuild Contextual Understanding (M04) and Edge Cases (M10) with scenario-based practice and assessment",
     f"M04 mean post-test {m04['post']:.1f} with {m04['fail_rate']:.0f}% below the pass mark. M10 is {m10['post']:.1f} with {m10['fail_rate']:.0f}% below. "
     f"Context misjudgment is {err['Context misjudgment']:.1f}% of audited errors, and M04 score tracks that error rate (rho {Bm['module_error_link'][0]['spearman_rho']:.2f}).",
     "Training manager", "M04 mean post-test above 78 and context-error share below 25% for the next cohort"),
    ("R2", "Add a practical, audit-style assessment, weighted toward M04, M10 and M05",
     f"Post-test score correlates with later audit accuracy (r = {C['pearson_post_vs_acc'][0]:.2f}) but explains only part of it. M04 is the most informative module (rho {C['module_informativeness'][0]['spearman_rho']:.2f}). "
     f"{n_sw} of {K['employees']} employees score above the median on tests but below the median on audit accuracy.",
     "Quality manager", "Correlation of practical assessment with week 1 to 4 accuracy above 0.7"),
    ("R3", f"Review the onboarding of cohort {low_cohort} before drawing conclusions",
     f"Cohort {low_cohort} has the lowest proficient share ({cohort_prof[low_cohort]['pct_proficient']:.0f}%) and a score gain of {cohort_gain[low_cohort]['gain']:.1f} points vs {A['gain_mean']:.1f} overall. " + cohort_note,
     "Operations manager", "Gap between slowest and fastest cohort proficient share under 10 points"),
    ("R4", ("Expand refresher training, and run a small randomised pilot to measure it properly" if sig_ref else "Hold off on expanding refreshers until a randomised pilot measures their effect"),
     f"Treated employees improved {E['treated_change']:.1f} points, but similar untreated employees also improved {E['comparison_change']:.1f}. "
     f"The adjusted effect is {E['adj_effect_pts']:.1f} points (95% CI {E['adj_effect_ci'][0]:.1f} to {E['adj_effect_ci'][1]:.1f}, {p(E['adj_effect_p'])}). Types " + ("differ significantly" if sig_type else "do not differ significantly") + f" ({p(E['kruskal_type_p'])}).",
     "Training manager", "Randomised pilot with at least 60 employees per arm; effect estimate with CI"),
    ("R5", f"Plan about {ramp_weeks:.0f} weeks of supported ramp-up after training ends",
     f"Only {D['pct_proficient']:.0f}% reach proficiency within 12 weeks. Kaplan-Meier median is {D['km_median_days']:.0f} days from joining, which is {ramp_weeks:.0f} weeks after the 8-week programme.",
     "Operations manager", "Share proficient by week 12 above 70%"),
    ("R6", "Close audit coverage gaps and keep the audit sample above 30 tasks per employee-week",
     "Some employee-weeks have no audit record. They cannot count toward proficiency and weaken every quality conclusion.",
     "Quality manager", "Audit coverage above 98% of employee-weeks"),
]


def findings_pdf():
    doc = SimpleDocTemplate(str(REP / "findings.pdf"), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=1.8 * cm,
                            title="TrainRight Findings", author="TrainRight project")
    s = []
    s += [Paragraph("TrainRight: Findings Report", H1),
          Paragraph("Training effectiveness, workforce readiness and quality analytics for a simulated onboarding of 200 content moderators", B),
          Paragraph("<b>Read this first.</b> All data is synthetic and was generated with built-in relationships, so effect sizes are cleaner and larger than real programmes would show. "
                    "The report demonstrates the method and the reasoning. It makes no claim about any real organisation.", SM), Spacer(1, 6)]
    s += [Paragraph("1. Executive summary", H2),
          Paragraph(f"Training clearly raises assessed knowledge (mean {A['pre_mean']:.1f} to {A['post_mean']:.1f}), and higher post-test scores are associated with higher real audit accuracy "
                    f"(r = {C['pearson_post_vs_acc'][0]:.2f}). The weak spots are two judgement modules: Contextual Understanding and Edge Cases. Contextual Understanding scores lowest and context errors are the largest error category "
                    f"({err['Context misjudgment']:.0f}% of audited errors). About half of employees ({D['pct_proficient']:.0f}%) reach proficiency within the 12-week window, with a Kaplan-Meier median of {D['km_median_days']:.0f} days from joining. "
                    f"Refresher coaching is followed by large accuracy gains, but most of that gain also appears in similar untreated employees, so the adjusted effect is about {E['adj_effect_pts']:.1f} points (95% CI {E['adj_effect_ci'][0]:.1f} to {E['adj_effect_ci'][1]:.1f}), {ref_clause}.", B)]
    s += [Paragraph("2. Key performance indicators", H2)]
    s += [tbl([["KPI", "Value", "Definition"],
               ["Employees enrolled", f"{K['employees']}", "Distinct employees after de-duplication"],
               ["Module completion", f"{K['module_completion_rate']:.1f}%", "Completed / all module records"],
               ["Employees with all 10 modules completed", f"{K['employees_all_modules_completed_pct']:.1f}%", "Strict: missing records count as not done"],
               ["Audit accuracy (pooled)", f"{K['audit_accuracy_pooled']:.1f}%", f"{K['audited_tasks']:,} audited tasks"],
               ["SLA compliance (pooled)", f"{K['sla_pooled']:.1f}%", "Tasks within SLA / tasks handled"],
               ["Proficient within 12 weeks", f"{K['pct_proficient']:.0f}%", "Accuracy >= 90, SLA >= 95, 3 consecutive calendar weeks, each audit-eligible"],
               ["Median time to proficiency (Kaplan-Meier)", f"{K['median_days_to_proficiency_km']:.0f} days", "From joining date, censored where not reached"]],
              [6.2 * cm, 2.6 * cm, 8.2 * cm])]
    s += [Paragraph("3. Main analytical findings", H2)]
    s += [Paragraph("A. Is training improving performance?", H3),
          Paragraph(f"Mean employee score rose from {A['pre_mean']:.1f} to {A['post_mean']:.1f}, a gain of {A['gain_mean']:.1f} points (95% CI {A['gain_ci95'][0]:.1f} to {A['gain_ci95'][1]:.1f}, {A['pct_improvement']:.0f}% above baseline). "
                    f"{worse_txt} after training. At module level {A['n_module_pairs_worse']} of {A['n_module_pairs']:,} complete pre/post pairs ({A['pct_module_pairs_worse']:.1f}%) went down. "
                    f"Cohort gains differ: " + ", ".join(f"{k} {v['gain']:.1f}" for k, v in cohort_gain.items()) + f" (ANOVA {p(A['cohort_anova_p'])}). "
                    f"Cohort {low_gain_cohort} gains least, which matters operationally even though every cohort improves.", B),
          img("A_pre_post.png", 16.5)]
    s += [Paragraph("B. Which modules are ineffective?", H3),
          Paragraph(f"Contextual Understanding is the weakest module (mean post-test {m04['post']:.1f}, {m04['fail_rate']:.0f}% below the 70 pass mark), followed by Edge Cases and Ambiguity ({m10['post']:.1f}, {m10['fail_rate']:.0f}%) "
                    f"and Escalation Procedures ({m05['post']:.1f}, {m05['fail_rate']:.0f}%). Error categories line up with their training modules: for every category, employees with lower scores in the linked module make more of that error "
                    f"(Spearman rho {min(x['spearman_rho'] for x in Bm['module_error_link']):.2f} to {max(x['spearman_rho'] for x in Bm['module_error_link']):.2f}, all {p(max(x['p'] for x in Bm['module_error_link']))}). "
                    f"More study time does not mean better scores: pooled rho {Bm['time_vs_score_spearman_pooled'][0]:.2f}, but within a module rho is {Bm['time_vs_score_spearman_within_module'][0]:.2f}, so the pooled figure mostly reflects hard modules taking longer.", B),
          img("B_modules.png", 16.5), img("B_error_share.png", 10)]
    s += [Paragraph("C. Does training translate into real-world quality?", H3),
          Paragraph(f"Mean post-test score and pooled audit accuracy correlate at r = {C['pearson_post_vs_acc'][0]:.2f} (Spearman {C['spearman_post_vs_acc'][0]:.2f}). "
                    f"After controlling for pre-test score, cohort, team and shift, each extra post-test point is associated with {C['ols_post_coef']:.2f} accuracy points (95% CI {C['ols_post_ci'][0]:.2f} to {C['ols_post_ci'][1]:.2f}; R-squared {C['ols_r2']:.2f}). "
                    f"The pre-test score adds nothing once post-test is known ({p(C['ols_pre_p'])}). Module M04 is the most informative single module (rho {C['module_informativeness'][0]['spearman_rho']:.2f}). "
                    f"{n_sw} of {K['employees']} employees score above the median on tests but below the median on audit accuracy. Accuracy rises about {C['weekly_slope_pts_per_week']:.1f} points per week of experience "
                    f"(mixed model), from {C['acc_week1']:.1f}% in week 1 to {C['acc_week12']:.1f}% in week 12. These are associations. Task mix and audit sampling are not controlled in this simulation.", B),
          img("C_quality.png", 16.5)]
    s += [Paragraph("D. How long to become proficient?", H3),
          Paragraph(f"{D['n_proficient']} of {D['n']} employees ({D['pct_proficient']:.0f}%) reached proficiency. {D['n_never']} did not, including {D['n_left_never_proficient']} who left during monitoring. "
                    f"They are treated as censored at their last observed week rather than given a time. The Kaplan-Meier median is {D['km_median_days']:.0f} days. "
                    + " ".join(f"{c['cohort']}: {c['pct_proficient']:.0f}% proficient." for c in D["cohort_table"]) +
                    (f" The log-rank test across cohorts gives {p(D['logrank_p'])}" + (", a marginal difference." if sig_cohort else ", so cohorts are not clearly different.")) + f" In a Cox model, higher post-test scores are associated with faster proficiency (hazard ratio {cox_post['hazard_ratio']:.2f} per point, {p(cox_post['p'])}); " + ("other significant terms: " + ", ".join(other_sig) + "." if other_sig else "cohort, team and shift are not significant."), B),
          img("D_proficiency.png", 16.5)]
    s += [Paragraph("E. Does refresher training work?", H3),
          Paragraph(f"{E['n_treated']} employees received a first intervention after a weekly accuracy below 82%. Their accuracy moved from {E['treated_pre']:.1f}% to {E['treated_post']:.1f}% (+{E['treated_change']:.1f} points, paired d = {E['treated_d']:.1f}). "
                    f"A comparison group of {E['n_comparison']} employees with the same trigger and no intervention moved from {E['comparison_pre']:.1f}% to {E['comparison_post']:.1f}% (+{E['comparison_change']:.1f}), which shows how much is regression to the mean. "
                    f"The adjusted effect is {E['adj_effect_pts']:.1f} points (95% CI {E['adj_effect_ci'][0]:.1f} to {E['adj_effect_ci'][1]:.1f}, {p(E['adj_effect_p'])}). "
                    f"Intervention types " + ("differ significantly" if sig_type else "do not differ significantly") + f" ({p(E['kruskal_type_p'])}). {E['n_employees_multiple']} employees needed more than one intervention. "
                    "Selection matters: people were picked because they were struggling, and treatment probability rose with severity.", B),
          img("E_interventions.png", 16.5)]
    s += [PageBreak(), Paragraph("4. Statistical evidence", H2)]
    s += [tbl([["Question", "Test", "Result", "Effect size / practical meaning"],
               ["A. Pre vs post", "Paired t-test; Wilcoxon (Shapiro p = %.2f on differences)" % A["shapiro_p_diff"], f"{p(A['ttest_p'])}; Wilcoxon {p(A['wilcoxon_p'])}", f"Gain {A['gain_mean']:.1f} pts, paired d = {A['cohens_d_paired']:.1f}. Implausibly large for real data, a product of the simulation"],
               ["A. Cohorts", "ANOVA; Kruskal-Wallis", f"{p(A['cohort_anova_p'])}; {p(A['cohort_kruskal_p'])}", f"Gap of about {max(c['gain'] for c in cohort_gain.values()) - min(c['gain'] for c in cohort_gain.values()):.1f} points between best and worst cohort"],
               ["C. Score vs accuracy", "Pearson; OLS with HC3 SE", f"r = {C['pearson_post_vs_acc'][0]:.2f}; {p(C['ols_post_p'])}", f"{C['ols_post_coef']:.2f} accuracy pts per post-test pt; R-squared {C['ols_r2']:.2f}"],
               ["D. Cohort difference in time to proficiency", "Log-rank", f"chi2 = {D['logrank_chi2']:.1f}; {p(D['logrank_p'])}", "Significant but marginal" if sig_cohort else "Not significant"],
               ["D. Post-test and proficiency", "Cox PH", f"HR {cox_post['hazard_ratio']:.2f}; {p(cox_post['p'])}", "Higher scores reach proficiency sooner"],
               ["E. Refresher, treated", "Paired t-test; Wilcoxon", f"{p(E['treated_ttest_p'])}; {p(E['treated_wilcoxon_p'])}", f"+{E['treated_change']:.1f} pts, d = {E['treated_d']:.1f}"],
               ["E. Treated vs comparison", "Welch t on change; adjusted OLS", f"{p(E['diff_in_change_welch_p'])}; adjusted {p(E['adj_effect_p'])}", f"Adjusted effect {E['adj_effect_pts']:.1f} pts (CI {E['adj_effect_ci'][0]:.1f} to {E['adj_effect_ci'][1]:.1f})"]],
              [3.4 * cm, 4.2 * cm, 3.8 * cm, 5.6 * cm])]
    s += [Paragraph("Statistical significance is not operational meaning. With thousands of observations almost any difference is significant, so every result above is paired with its size. "
                    "Assumption checks, tables and code are in the notebooks and <i>src/analysis.py</i>.", SM)]
    s += [Paragraph("5. Identified training gaps (ranked)", H2)]
    ranked = sorted(Bm["module_table"], key=lambda m: m["post"])[:4]
    s += [tbl([["Rank", "Module", "Mean post-test", "Below pass mark", "Linked error share"]] +
              [[i + 1, m["module_name"], f"{m['post']:.1f}", f"{m['fail_rate']:.0f}%", (f"{m['error_share_pct']:.1f}%" if isinstance(m.get("error_share_pct"), (int, float)) and not math.isnan(m["error_share_pct"]) else "Not mapped")] for i, m in enumerate(ranked)],
              [1.5 * cm, 6.3 * cm, 3 * cm, 3 * cm, 3.2 * cm]),
          Paragraph("Linked error share is the share of all audited errors in the category trained by that module. Edge Cases and Ambiguity has no dedicated error category, so it shows Not mapped.", SM)]
    s += [Paragraph("6. Recommendations", H2)]
    s += [tbl([["#", "Recommendation", "Evidence", "Owner"]] + [[r[0], r[1], r[2], r[3]] for r in RECS], [1 * cm, 5 * cm, 8.2 * cm, 2.8 * cm])]
    s += [Paragraph("7. Limitations and next steps", H2)]
    for t in ["The data is simulated. Relationships were built in, so correlations and effect sizes are stronger than real data would show. Treat the numbers as a demonstration of method.",
              "Thresholds (90% accuracy, 95% SLA, 30 audited tasks, 3 weeks) are assumptions. Next step: sensitivity analysis across plausible thresholds.",
              "Audit accuracy is not adjusted for task difficulty or sampling. Real data would need those controls before reading team or cohort differences.",
              f"The refresher comparison group is small (n = {E['n_comparison']}) and selection into treatment is not random. Adjusted estimates reduce but do not remove bias. A randomised pilot is the clean answer.",
              "Proficiency is observed for 12 weeks only. Longer follow-up would change the censoring picture.",
              "Next steps: sensitivity analysis, per-team quality models, a survival model with time-varying refresher exposure, and the same pipeline pointed at real data."]:
        s.append(Paragraph("- " + t, B))
    doc.build(s, onFirstPage=footer, onLaterPages=footer)


def exec_pdf():
    doc = SimpleDocTemplate(str(REP / "executive_summary.pdf"), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.4 * cm, bottomMargin=1.6 * cm,
                            title="TrainRight Executive Summary")
    s = [Paragraph("TrainRight: One-Page Management Summary", H1),
         Paragraph("Does onboarding training prepare new moderators for the job? Simulated cohort of 200 employees, 4 batches, 8 weeks of training, 12 weeks of monitoring.", B)]
    tiles = [[f"{K['employees']}", f"{K['module_completion_rate']:.0f}%", f"{K['audit_accuracy_pooled']:.1f}%", f"{K['pct_proficient']:.0f}%", f"{K['median_days_to_proficiency_km']:.0f} days"],
             ["Employees", "Module completion", "Audit accuracy", "Proficient by week 12", "Median to proficiency"]]
    t = Table([[Paragraph(f"<font size=17 color='#0F8B8D'><b>{c}</b></font>", ParagraphStyle("t", fontName=FONT, alignment=1, leading=22)) for c in tiles[0]],
               [Paragraph(f"<font size=7.5 color='#5C6B7A'>{c}</font>", ParagraphStyle("u", fontName=FONT, alignment=1)) for c in tiles[1]]], colWidths=[3.45 * cm] * 5)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EEF3F7")), ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#D0D7DE")),
                           ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.white), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    s += [t, Spacer(1, 6), Paragraph("What we found", H2)]
    for tx in [f"<b>Training works on paper.</b> Scores rose from {A['pre_mean']:.0f} to {A['post_mean']:.0f}. {worse_txt}.",
               f"<b>Two modules are weak.</b> Contextual Understanding ({m04['post']:.0f} average, {m04['fail_rate']:.0f}% below pass mark) and Edge Cases ({m10['post']:.0f}). Context errors are {err['Context misjudgment']:.0f}% of all audited errors.",
               f"<b>Scores are associated with quality, imperfectly.</b> Correlation with audit accuracy is {C['pearson_post_vs_acc'][0]:.2f}. {n_sw} of {K['employees']} people test above the median but audit below it.",
               f"<b>Ramp-up is slow.</b> Only {D['pct_proficient']:.0f}% reach proficiency within 12 weeks. Cohort {low_cohort} is lowest at {cohort_prof[low_cohort]['pct_proficient']:.0f}%, " + ("but the cohort gap is only marginally significant." if sig_cohort else "but the cohort gap is not statistically proven.") + "",
               ("<b>Refreshers help, modestly.</b> " if sig_ref else "<b>Refresher benefit is unproven.</b> ") + f"Treated staff gained {E['treated_change']:.0f} points, but similar untreated staff gained {E['comparison_change']:.0f}. Adjusted effect {E['adj_effect_pts']:.1f} points (95% CI {E['adj_effect_ci'][0]:.1f} to {E['adj_effect_ci'][1]:.1f})."]:
        s.append(Paragraph("- " + tx, B))
    s += [Paragraph("What we recommend", H2)]
    for r in RECS[:5]:
        s.append(Paragraph(f"<b>{r[0]}.</b> {r[1]}. <font color='#5C6B7A'>Owner: {r[3]}. Target: {r[4]}.</font>", B))
    s += [Spacer(1, 4), img("C_quality.png", 17), Spacer(1, 4),
          Paragraph("<b>Caution.</b> Data is simulated with built-in relationships, so effects look cleaner than real life. Proficiency thresholds (90% accuracy, 95% SLA, 3 straight weeks) are assumptions. "
                    "Refresher results are affected by selection and regression to the mean. See findings.pdf for evidence and limits.", SM)]
    doc.build(s, onFirstPage=footer, onLaterPages=footer)


def tracker():
    wb = Workbook(); ws = wb.active; ws.title = "Recommendations"
    hdrs = ["ID", "Recommendation", "Evidence", "Owner", "Success metric", "Priority", "Status", "Review date"]
    ws.append(hdrs)
    pri = {"R1": "High", "R2": "High", "R3": "Medium", "R4": "Medium", "R5": "Medium", "R6": "Low"}
    for r in RECS:
        ws.append([r[0], r[1], r[2], r[3], r[4], pri[r[0]], "Proposed", None])
    for c in ws[1]:
        c.font, c.fill = Font(name="Times New Roman", bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1B2A41")
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.font = Font(name="Times New Roman", size=11); c.alignment = Alignment(wrap_text=True, vertical="top")
    for col, w in zip("ABCDEFGH", [6, 46, 70, 18, 38, 10, 12, 13]):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"
    from openpyxl.worksheet.datavalidation import DataValidation
    dv = DataValidation(type="list", formula1='"Proposed,Accepted,In progress,Done,Rejected"'); ws.add_data_validation(dv); dv.add("G2:G50")
    wb.save(REP / "recommendations_tracker.xlsx")


if __name__ == "__main__":
    findings_pdf(); exec_pdf(); tracker()
    # fill resume bullets in docs
    bullets = [
        f"Designed and simulated a 7-table relational dataset (200 moderators, 4 cohorts, about 11,500 daily operations records) with injected data-quality faults; built a reproducible Python cleaning and validation pipeline (26 automated checks, quarantine instead of deletion, pytest suite).",
        f"Evaluated training effectiveness with SQL (PostgreSQL syntax) and statistics: paired t-test and Wilcoxon, effect sizes, OLS and logistic regression, Kaplan-Meier and Cox models for time to proficiency with right-censoring handled explicitly.",
        f"Found in the simulated data that two judgement modules drive most failures (Contextual Understanding mean post-test {m04['post']:.0f}, {m04['fail_rate']:.0f}% below pass mark) and that refresher coaching's raw gain of {E['treated_change']:.0f} points shrank to {E['adj_effect_pts']:.1f} after adjusting for a comparison group (95% CI {E['adj_effect_ci'][0]:.1f} to {E['adj_effect_ci'][1]:.1f}), separating real effect from regression to the mean.",
        "Built a formula-driven Excel MIS (about 15,000 formulas; SUMIFS, COUNTIFS, INDEX/MATCH, data validation, conditional formatting) with daily, weekly and monthly views, plus an interactive Streamlit dashboard and an automated Python weekly report.",
        "Wrote a management report, one-page executive summary and recommendations tracker that state limitations, including simulated data and selection bias.",
    ]
    f = ROOT / "docs" / "resume_and_interview.md"
    import re
    t = f.read_text()
    new = "## Resume bullets\n" + "\n".join("- " + b for b in bullets) + "\n\n## Interview story"
    f.write_text(re.sub(r"## Resume bullets\n.*?\n\n## Interview story", lambda m: new, t, flags=re.S))
    print("done")
