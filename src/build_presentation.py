"""Build the TrainRight case-study deck from reports/results.json and figures."""
import json
from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
R = json.loads((ROOT / "reports/results.json").read_text())
FIG = ROOT / "reports/figures"
A, Bm, C, D, E, K = R["A"], R["B"], R["C"], R["D"], R["E"], R["KPI"]
NAVY, TEAL, AMBER, RED, LIGHT, GREY = (RGBColor.from_string(x) for x in ("1B2A41", "0F8B8D", "EC9A29", "C8553D", "EEF3F7", "5C6B7A"))
mods = {m["module_id"]: m for m in Bm["module_table"]}
m04, m10 = mods["M04"], mods["M10"]
err = {x["label"]: x["share"] for x in Bm["error_share"]}
cp = {c["cohort"]: c for c in D["cohort_table"]}
low = min(cp.values(), key=lambda c: c["pct_proficient"])["cohort"]
cox = next(x for x in D["cox"] if x["term"] == "post_avg")
sig_cohort = D["logrank_p"] < 0.05
sig_ref = E["adj_effect_p"] < 0.05
sig_type = E["kruskal_type_p"] < 0.05
worse = A["n_employees_worse_overall"]

prs = Presentation(); prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
blank = prs.slide_layouts[6]


def tb(s, x, y, w, h, text, size=14, bold=False, color=NAVY, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    t = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); tf = t.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = 0; tf.vertical_anchor = anchor
    lines = text if isinstance(text, list) else [text]
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        r = p.add_run(); r.text = ln; r.font.size = Pt(size); r.font.bold = bold; r.font.color.rgb = color; r.font.name = "Times New Roman"
        p.alignment = align; p.space_after = Pt(6)
    return t


def slide(title, notes=None, dark=False):
    s = prs.slides.add_slide(blank)
    if dark:
        s.background.fill.solid(); s.background.fill.fore_color.rgb = NAVY
    tb(s, 0.6, 0.4, 12.1, 1.0, title, 28, True, RGBColor(255, 255, 255) if dark else NAVY)
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def pic(s, name, x, y, w):
    h = w * Image.open(FIG / name).size[1] / Image.open(FIG / name).size[0]
    s.shapes.add_picture(str(FIG / name), Inches(x), Inches(y), Inches(w), Inches(h))


def bl(s, items, size=15):
    half = (len(items) + 1) // 2
    tb(s, 0.7, 6.0, 5.9, 1.3, items[:half], 13)
    tb(s, 6.9, 6.0, 5.9, 1.3, items[half:], 13)


def card(s, x, y, w, h, big, small, color=TEAL):
    sh = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)); sh.fill.solid(); sh.fill.fore_color.rgb = LIGHT; sh.line.fill.background()
    sh.adjustments[0] = 0.08
    tb(s, x, y + 0.2, w, 0.9, big, 34, True, color, PP_ALIGN.CENTER)
    tb(s, x + 0.1, y + 1.15, w - 0.2, 0.6, small, 12, False, GREY, PP_ALIGN.CENTER)


# 1 title
s = slide("TrainRight", "Simulated project. Say so in the first ten seconds.", dark=True)
tb(s, 0.6, 1.6, 11.5, 1.2, "Does training prepare new moderators for the job?", 36, False, RGBColor(255, 255, 255))
tb(s, 0.6, 3.1, 11.5, 1.2, ["Training effectiveness, workforce readiness and quality analytics", "Simulated onboarding of 200 content moderators. Synthetic data, not real operations data."], 18, False, RGBColor(190, 205, 220))

# 2 approach
s = slide("One pipeline from messy raw data to management decisions", "Walk left to right. Stress quarantine instead of deletion.")
steps = [("Generate", "7 relational tables, 200 employees, 4 cohorts, faults injected"), ("Clean and validate", "Quarantine, never silently delete. 26 checks"), ("SQL and statistics", "Five questions, effect sizes, censoring handled"),
         ("Excel MIS and dashboard", "Daily, weekly, monthly views, 15,000 formulas, Streamlit app"), ("Recommendations", "Owner, metric and limits for each")]
for i, (h, t) in enumerate(steps):
    x = 0.6 + i * 2.5
    sh = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(2.2), Inches(2.25), Inches(2.9)); sh.fill.solid(); sh.fill.fore_color.rgb = LIGHT; sh.line.fill.background()
    tb(s, x + 0.15, 2.4, 1.95, 0.8, h, 17, True, TEAL); tb(s, x + 0.15, 3.3, 1.95, 1.7, t, 13, False, NAVY)
tb(s, 0.6, 5.7, 12, 0.8, "Business question: how well does training prepare new moderators for real work, and how can the programme be improved with data?", 15, False, GREY)

# 3 KPIs
s = slide(f"About half of new hires are proficient by week 12", "Headline numbers. Proficiency definition is an assumption.")
for i, (b, t) in enumerate([(f"{K['employees']}", "Employees enrolled"), (f"{K['module_completion_rate']:.0f}%", "Module completion"), (f"{K['audit_accuracy_pooled']:.1f}%", "Audit accuracy"),
                            (f"{K['sla_pooled']:.1f}%", "SLA compliance"), (f"{K['median_days_to_proficiency_km']:.0f} days", "Median to proficiency (Kaplan-Meier)")]):
    card(s, 0.6 + i * 2.5, 1.9, 2.3, 1.9, b, t)
tb(s, 0.6, 4.4, 12, 1.5, [f"Proficient = accuracy of at least 90%, SLA of at least 95%, sustained for 3 consecutive calendar weeks, each with at least 30 audited tasks.", f"{D['pct_proficient']:.0f}% of employees got there. The rest are treated as not yet proficient, never as a measured time."], 16)

# 4 A
s = slide(f"Training lifts scores by {A['gain_mean']:.0f} points, but cohort {min(A['cohort_table'], key=lambda c: c['gain'])['cohort']} gains least", "Effect size is unrealistically large. Simulation.")
pic(s, "A_pre_post.png", 0.6, 1.45, 12.1)
bl(s, [f"Mean score {A['pre_mean']:.1f} to {A['post_mean']:.1f}", f"95% CI for gain {A['gain_ci95'][0]:.1f} to {A['gain_ci95'][1]:.1f}", ("No employee scored lower overall" if worse == 0 else f"{worse} employees scored lower overall"), f"{A['pct_module_pairs_worse']:.1f}% of module pairs went down",
                            f"Cohort gains differ (ANOVA p < 0.001)", "Significance is not the story. Size and spread are."], 15)

# 5 B
s = slide(f"Two judgement modules are the weak spot", "Context misjudgment is the biggest error category and links to M04.")
pic(s, "B_modules.png", 0.6, 1.45, 12.1)
bl(s, [f"Contextual Understanding: {m04['post']:.0f} average, {m04['fail_rate']:.0f}% below pass mark", f"Edge Cases: {m10['post']:.0f} average, {m10['fail_rate']:.0f}% below",
                          f"Context errors are {err['Context misjudgment']:.0f}% of all audited errors", "Low scorers on a module make more of its matching error"], 15)

# 6 C
s = slide(f"Scores are linked to job quality, but not tightly enough to rely on alone", "Association, not causation.")
pic(s, "C_quality.png", 0.6, 1.45, 12.1)
bl(s, [f"Post-test vs audit accuracy: r = {C['pearson_post_vs_acc'][0]:.2f}", f"{C['ols_post_coef']:.2f} accuracy points per post-test point, with controls", "Pre-test adds nothing once post-test is known",
                          f"M04 is the most informative module (rho {C['module_informativeness'][0]['spearman_rho']:.2f})", f"Accuracy grows about {C['weekly_slope_pts_per_week']:.1f} points per week of experience"], 15)

# 7 D
s = slide(f"Median time to proficiency is {D['km_median_days']:.0f} days from joining", "Cohort difference is at best marginal. Say so.")
pic(s, "D_proficiency.png", 0.6, 1.45, 12.1)
bl(s, [f"{D['n_proficient']} of {D['n']} reached it", f"Cohort {low} lowest at {cp[low]['pct_proficient']:.0f}%", f"Log-rank across cohorts: p = {D['logrank_p']:.3f}, " + ("marginally significant" if sig_cohort else "not significant"),
                          f"Higher post-test is associated with faster proficiency (HR {cox['hazard_ratio']:.2f} per point)", "Kaplan-Meier used so unfinished employees are not ignored"], 15)

# 8 E
s = slide("Refreshers help modestly; most of the raw gain is regression to the mean" if sig_ref else "Refresher gains cannot be separated from regression to the mean", "Key honesty slide.")
pic(s, "E_interventions.png", 0.6, 1.45, 12.1)
bl(s, [f"Treated: +{E['treated_change']:.1f} points (n = {E['n_treated']})", f"Similar untreated: +{E['comparison_change']:.1f} points (n = {E['n_comparison']})", f"Adjusted effect: {E['adj_effect_pts']:.1f} points (CI {E['adj_effect_ci'][0]:.1f} to {E['adj_effect_ci'][1]:.1f})",
                          ("Intervention types differ significantly" if sig_type else "Intervention types do not differ significantly"), "Struggling people were picked, so selection bias is real"], 15)

# 9 recs
s = slide("What management should do", "Each has an owner and a metric in the tracker.")
recs = [("Rebuild M04 and M10 with scenario practice", "Training manager"), ("Add a practical audit-style assessment", "Quality manager"), (f"Review cohort {low} onboarding, do not conclude yet", "Operations manager"),
        (("Expand refreshers through a randomised pilot" if sig_ref else "Hold refresher expansion until a randomised pilot"), "Training manager"), (f"Plan about {(D['km_median_days']-56)/7:.0f} weeks of supported ramp-up", "Operations manager")]
for i, (t, o) in enumerate(recs):
    y = 1.7 + i * 1.0
    n = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.7), Inches(y), Inches(0.6), Inches(0.6)); n.fill.solid(); n.fill.fore_color.rgb = TEAL; n.line.fill.background()
    n.text_frame.text = str(i + 1); n.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER; n.text_frame.paragraphs[0].runs[0].font.size = Pt(16); n.text_frame.paragraphs[0].runs[0].font.bold = True; n.text_frame.paragraphs[0].runs[0].font.name = "Times New Roman"; n.text_frame.paragraphs[0].runs[0].font.color.rgb = RGBColor(255, 255, 255)
    tb(s, 1.6, y + 0.02, 8.5, 0.6, t, 19, True, NAVY, anchor=MSO_ANCHOR.MIDDLE); tb(s, 10.2, y + 0.02, 2.8, 0.6, o, 14, False, GREY, anchor=MSO_ANCHOR.MIDDLE)

# 10 limits
s = slide("What this does and does not show", "Close on limitations. Interviewers reward this.", dark=True)
tb(s, 0.7, 1.7, 11.8, 5, ["Synthetic data with built-in relationships. Effects look cleaner than real life.", "Proficiency thresholds are assumptions. Sensitivity analysis is the next step.", "Audit accuracy is not adjusted for task difficulty or sampling.",
                         "Refresher comparison group is small and not randomised.", "Next: run the same pipeline on real data, and pilot refreshers with randomisation."], 20, False, RGBColor(255, 255, 255))
out = ROOT / "presentation/TrainRight_Case_Study.pptx"; prs.save(out); print(out)
