# TrainRight: Methodology

## Data generation
`src/data_generation.py` simulates latent ability per employee, module-specific score distributions (Contextual Understanding is hard by design), a learning curve for audit accuracy with cohort and team effects, daily operations with ramp-up, absences and six exits, and refresher interventions triggered when weekly accuracy drops below 82% in weeks 3 to 9. Seven raw tables are exported after injecting controlled problems (duplicates, mixed date formats, bad module IDs, impossible scores, missing audits, incomplete training records). Injected counts are saved to `docs/injected_issues.json`, and a test checks the cleaning pipeline finds each issue class.

Because the generator encodes the relationships, results show that the analysis method recovers them. They are not evidence about a real programme.

## Cleaning and validation
Explicit date formats (ISO, DD/MM/YYYY, DD-Mon-YYYY). Module IDs normalised, unmappable IDs quarantined rather than guessed. Impossible scores set to missing with originals preserved in quarantine files. Duplicates keep the first record. Gaps in audits are left as gaps. 26 automated checks (keys, foreign keys, ranges, timeline coherence) run after every clean.

## Statistical approach
| Question | Method | Assumption checks and extras |
|---|---|---|
| A. Pre/post improvement | Paired t-test and Wilcoxon signed-rank on employee mean scores | Shapiro-Wilk on differences, paired Cohen's d, 95% CI, cohort ANOVA and Kruskal-Wallis |
| B. Weak modules | Descriptives, fail rates, Spearman correlations, cross-tabs with Fisher exact test | Time-on-module correlation reported both pooled and within module to avoid difficulty confounding |
| C. Training vs quality | Pearson and Spearman, OLS with cohort, team and shift controls (HC3 robust SE), logistic regression for proficiency, mixed model for weekly trend | Segmentation by median split. No causal claim |
| D. Time to proficiency (streak = 3 consecutive calendar weeks) | Kaplan-Meier, log-rank test across cohorts, Cox proportional hazards | Right-censoring handled explicitly |
| E. Refresher training | Pre/post within treated, comparison group with the same trigger rule, Welch test on change, adjusted OLS, Kruskal-Wallis across types | Selection bias and regression to the mean discussed in the report |

## Interpretation rules
Statistical significance is never reported alone. Effect sizes and practical size are given. With n in the thousands, tiny effects become significant, so operational judgement matters.

## Reproducibility
`python src/run_pipeline.py` regenerates data, cleans, validates, analyses and writes the weekly report. `python -m pytest tests` runs the checks. Seeds are fixed.
