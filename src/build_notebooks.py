"""Create and execute the four analysis notebooks."""
from pathlib import Path
import nbformat as nbf
from nbconvert.preprocessors import ExecutePreprocessor

NB = Path(__file__).resolve().parents[1] / "notebooks"
SETUP = """import sys, json
from pathlib import Path
import pandas as pd, numpy as np, matplotlib.pyplot as plt
from IPython.display import Image, display
ROOT = Path.cwd().parent
sys.path.insert(0, str(ROOT / 'src'))
plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Times New Roman', 'Liberation Serif', 'DejaVu Serif']})
pd.set_option('display.width', 140); pd.set_option('display.max_columns', 30)
R = json.loads((ROOT / 'reports/results.json').read_text())
FIG = ROOT / 'reports/figures'; TAB = ROOT / 'reports/tables'; PROC = ROOT / 'data/processed'; RAW = ROOT / 'data/raw'"""

def nb(name, cells):
    n = nbf.v4.new_notebook()
    n.cells = [nbf.v4.new_code_cell(SETUP) if c[0] == "setup" else (nbf.v4.new_markdown_cell(c[1]) if c[0] == "md" else nbf.v4.new_code_cell(c[1])) for c in cells]
    ExecutePreprocessor(timeout=300, kernel_name="python3").preprocess(n, {"metadata": {"path": str(NB)}})
    nbf.write(n, NB / name)

nb("01_data_quality.ipynb", [
 ("md", "# 01 Data quality\nSimulated data. Raw files are never modified. Every issue is logged and removed rows are quarantined with a reason."),
 ("setup",),
 ("code", "raw = {p.stem: pd.read_csv(p, dtype=str) for p in RAW.glob('*.csv')}\npd.Series({k: len(v) for k, v in raw.items()}, name='raw rows')"),
 ("md", "## Missing values in the raw files"),
 ("code", "pd.DataFrame({k: v.isna().sum() for k, v in raw.items()}).fillna(0).astype(int).loc[lambda d: d.sum(axis=1) > 0]"),
 ("md", "## Cleaning log (what was found and what was done)"),
 ("code", "pd.read_csv(PROC / 'data_quality_log.csv')"),
 ("md", "## Ground truth check: did the pipeline catch what was injected?\nA test in `tests/` asserts these match."),
 ("code", "print(json.dumps(json.loads((ROOT / 'docs/injected_issues.json').read_text()), indent=1))"),
 ("md", "## Quarantined rows (kept, not deleted)"),
 ("code", "pd.Series({p.stem.replace('quarantine_', ''): len(pd.read_csv(p)) for p in PROC.glob('quarantine_*.csv')}, name='quarantined rows')"),
 ("md", "## Validation after cleaning"),
 ("code", "from cleaning import clean_all\nfrom validation import validate\nc, _, _ = clean_all()\nv = validate(c)\nprint(f'{v.passed.sum()} of {len(v)} checks passed')\nv"),
])
nb("02_exploratory_analysis.ipynb", [
 ("md", "# 02 Exploratory analysis"),
 ("setup",),
 ("code", "emp = pd.read_csv(PROC / 'employee_features.csv')\nemp[['pre_avg','post_avg','acc_pooled','sla_pooled']].describe().round(2)"),
 ("code", "fig, ax = plt.subplots(1, 3, figsize=(13, 3.4))\nfor a, c in zip(ax, ['pre_avg', 'post_avg', 'acc_pooled']):\n    a.hist(emp[c].dropna(), bins=20, color='#0F8B8D'); a.set_title(c)\nplt.tight_layout()"),
 ("md", "## By cohort, team and shift"),
 ("code", "emp.groupby('cohort')[['pre_avg','post_avg','acc_pooled','sla_pooled']].mean().round(2)"),
 ("code", "emp.groupby('team')[['post_avg','acc_pooled','sla_pooled']].mean().round(2)"),
 ("code", "emp.groupby('shift')[['post_avg','acc_pooled','sla_pooled']].mean().round(2)"),
 ("md", "## Module summary"),
 ("code", "pd.read_csv(TAB / 'B_module_summary.csv')"),
 ("code", "display(Image(FIG / 'B_modules.png'))"),
 ("md", "## Weekly curve"),
 ("code", "pd.read_csv(TAB / 'C_weekly_curve.csv')"),
])
nb("03_training_effectiveness.ipynb", [
 ("md", "# 03 Training effectiveness (Analyses A, B, D, E)"),
 ("setup",),
 ("md", "## A. Pre/post"),
 ("code", "A = R['A']; print({k: round(v, 3) for k, v in A.items() if isinstance(v, float)})\ndisplay(Image(FIG / 'A_pre_post.png'))\npd.DataFrame(A['cohort_table'])"),
 ("md", "## B. Modules and error categories"),
 ("code", "display(Image(FIG / 'B_error_share.png'))\npd.read_csv(TAB / 'B_module_error_link.csv')"),
 ("md", "## D. Time to proficiency (Kaplan-Meier, censored)"),
 ("code", "display(Image(FIG / 'D_proficiency.png'))\npd.DataFrame(R['D']['cohort_table'])"),
 ("md", "## E. Refresher training"),
 ("code", "display(Image(FIG / 'E_interventions.png'))\npd.read_csv(TAB / 'E_by_type.csv')"),
 ("md", "Treated employees improved, but similar untreated employees also improved. The adjusted estimate is the one to quote."),
 ("code", "{k: (round(v, 3) if isinstance(v, float) else v) for k, v in R['E'].items() if not isinstance(v, (list, dict))}"),
])
nb("04_statistical_analysis.ipynb", [
 ("md", "# 04 Statistical analysis with assumption checks"),
 ("setup",),
 ("code", "from scipy import stats\nimport statsmodels.api as sm\ne = pd.read_csv(TAB / 'A_employee_gain.csv')\nprint('Shapiro-Wilk on paired differences:', stats.shapiro(e.gain))\nfig = sm.qqplot(e.gain, line='s'); plt.title('Q-Q plot of employee score gains'); plt.show()"),
 ("md", "Differences are close to normal, so the paired t-test is appropriate. The Wilcoxon result is reported alongside as a robustness check."),
 ("code", "print(stats.ttest_rel(e.post, e.pre)); print(stats.wilcoxon(e.post, e.pre))\nprint('Paired Cohen d =', round(e.gain.mean() / e.gain.std(ddof=1), 2), '(simulation-sized effect, not a real-world benchmark)')"),
 ("md", "## C. Training score vs audit accuracy"),
 ("code", "f = pd.read_csv(TAB / 'C_employee_features.csv')\nprint(stats.pearsonr(f.post_avg, f.acc_pooled), stats.spearmanr(f.post_avg, f.acc_pooled))\nimport statsmodels.formula.api as smf\nm = smf.ols('acc_pooled ~ post_avg + pre_avg + C(cohort) + C(team) + C(shift)', f).fit(cov_type='HC3')\nm.summary().tables[1]"),
 ("code", "# residual check\nplt.scatter(m.fittedvalues, m.resid, s=10); plt.axhline(0, color='k', lw=.8); plt.xlabel('fitted'); plt.ylabel('residual'); plt.show()"),
 ("md", "## D. Cox model: what is associated with faster proficiency?"),
 ("code", "pd.read_csv(TAB / 'D_cox_model.csv')"),
 ("md", "## E. Refresher: treated vs comparison"),
 ("code", "d = pd.read_csv(TAB / 'E_comparison_data.csv')\nd.groupby('treated')[['pre', 'post', 'change']].agg(['mean', 'count']).round(2)"),
 ("code", "m2 = smf.ols('change ~ treated + pre + week0', d).fit(cov_type='HC3'); m2.summary().tables[1]"),
 ("md", "The treated coefficient is the adjusted effect. The comparison group is small and not randomised, so it reduces but does not remove selection bias."),
])
print("notebooks done")
