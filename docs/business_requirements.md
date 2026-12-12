# TrainRight: Business Requirements

| ID | Requirement | Stakeholder | Delivered by |
|---|---|---|---|
| BR1 | Show whether training improves assessed knowledge, by employee and cohort | Training | Analysis A, `05_Assessment_Analysis` |
| BR2 | Identify weak modules and where weak modules link to later errors | Training, Quality | Analysis B, `04`, `05`, error mix in `06` |
| BR3 | Test whether training scores are associated with real-world audit accuracy | Quality | Analysis C |
| BR4 | Define and measure time to proficiency, handling employees who have not yet reached it | Operations | Analysis D, `07_Cohort_Analysis` |
| BR5 | Evaluate refresher training with a fair comparison | Training, Quality | Analysis E |
| BR6 | Daily, weekly and monthly reporting that refreshes without manual rebuilding | Operations | `08`, `09`, `10`, `src/reporting.py` |
| BR7 | Interactive dashboard with filters for cohort, team, shift, module, period | All | Streamlit app (`app/streamlit_app.py`) and Excel `11_Dashboard` |
| BR8 | Data quality documented and reproducible | All | `src/cleaning.py`, `data/processed/data_quality_log.csv`, tests |
| BR9 | Concise recommendations with evidence and limitations | Management | `reports/findings.pdf`, `reports/executive_summary.pdf` |

## Decisions the analysis should support
1. Which module to revise first.
2. Whether assessments need more practical scenarios.
3. Whether to investigate the onboarding of a slow cohort.
4. Whether to expand refresher coaching and which format to prioritise.
5. How many weeks of supported ramp-up to plan for new hires.

## Non-functional requirements
Reproducible from a single command (`python src/run_pipeline.py`). No raw data modified. No silent deletions. Every figure in a report traceable to `reports/results.json`.
