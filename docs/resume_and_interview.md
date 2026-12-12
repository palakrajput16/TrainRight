# Resume bullets and interview story (accuracy rules apply)

State clearly that the project uses simulated data. Do not imply it reflects any employer's operations. Do not claim you "improved" anything real. Numbers below come from `reports/results.json` for the generated dataset (seed 42).

## Resume bullets
- Designed and simulated a 7-table relational dataset (200 moderators, 4 cohorts, about 11,500 daily operations records) with injected data-quality faults; built a reproducible Python cleaning and validation pipeline (26 automated checks, quarantine instead of deletion, pytest suite).
- Evaluated training effectiveness with SQL (PostgreSQL syntax) and statistics: paired t-test and Wilcoxon, effect sizes, OLS and logistic regression, Kaplan-Meier and Cox models for time to proficiency with right-censoring handled explicitly.
- Found in the simulated data that two judgement modules drive most failures (Contextual Understanding mean post-test 65, 74% below pass mark) and that refresher coaching's raw gain of 10 points shrank to 0.6 after adjusting for a comparison group (95% CI -0.8 to 2.0), separating real effect from regression to the mean.
- Built a formula-driven Excel MIS (about 15,000 formulas; SUMIFS, COUNTIFS, INDEX/MATCH, data validation, conditional formatting) with daily, weekly and monthly views, plus an interactive Streamlit dashboard and an automated Python weekly report.
- Wrote a management report, one-page executive summary and recommendations tracker that state limitations, including simulated data and selection bias.

## Interview story (60 seconds)
"I wanted to test whether training actually translates into on-the-job quality, not just assessment scores. I simulated a 200-person moderator onboarding with seven relational tables, deliberately injected data problems, and built a cleaning pipeline that quarantines instead of deleting. Then I answered five questions with SQL and statistics: does training raise scores, which modules are weak, do scores predict audit accuracy, how long until people are proficient, and do refreshers work. I handled right-censoring for time to proficiency with Kaplan-Meier, and I was careful about the refresher analysis because the people who got coaching were the ones struggling, so I used a comparison group. Findings went into an Excel MIS with daily, weekly and monthly views, an interactive Streamlit dashboard, and a one-page summary for management."

## Questions to be ready for
- Why synthetic data? (No access to real data. The point is method. Effects are built in, so say what that implies.)
- Why Kaplan-Meier? (Employees who have not reached proficiency would otherwise be dropped or mis-timed.)
- Why is the refresher effect smaller after adjustment? (Regression to the mean and selection.)
- What would you check first with real data? (Audit sampling bias, task mix by team, whether assessment content matches work.)
