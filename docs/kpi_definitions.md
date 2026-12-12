# TrainRight: KPI Definitions

All thresholds are project assumptions and can be changed in `src/analysis.py` (top of file) and in the Excel dashboard cells `11_Dashboard!C4:C5`.

| KPI | Formula | Grain | Purpose |
|---|---|---|---|
| Module completion rate | Completed module records / all module records | module, cohort | Is training being finished? |
| Employee full completion | Employees with 10 completed modules / employees | employee | Strict readiness view (missing records count as not done) |
| Pre/post gain | post_score minus pre_score, complete pairs only | employee, module | Knowledge gained |
| Module fail rate | Share of post scores below pass mark (70) | module | Where training fails |
| Audit accuracy | correct_decisions / audited_tasks (task-weighted when pooled) | employee-week | Real-world decision quality |
| Error category share | Errors in category / all errors | category | Where mistakes concentrate |
| SLA compliance | tasks_within_sla / tasks_handled | employee-day, week | Timeliness |
| Average handling time | Mean of daily avg_handling_time_sec (non-positive values excluded) | employee-day | Efficiency |
| Eligible week | audited_tasks >= 30 | employee-week | Avoids judging on tiny samples |
| Meets thresholds | eligible AND accuracy >= 90 AND weekly SLA >= 95 | employee-week | Proficiency building block |
| Proficiency | First week w where weeks w, w+1 and w+2 are all present, audit-eligible and meeting both thresholds. A missing or ineligible week breaks the run | employee | Workforce readiness |
| Days to proficiency | 56 + (proficiency week minus 1) x 7, counted from joining date to the start of the first qualifying week | employee | Ramp-up time |
| Not yet proficient | No qualifying run in the observation window. Treated as right-censored at last observed week, never as a time | employee | Honest handling of incomplete follow-up |
| Median time to proficiency | Kaplan-Meier median over all employees, censored where not reached | cohort, overall | Unbiased central estimate |
| Refresher effect | Mean accuracy in weeks +2 to +4 after the trigger week minus mean of trigger week and the week before | intervention | Pre/post response |
| Adjusted refresher effect | OLS coefficient on `treated` in: change ~ treated + pre level + trigger week, robust SE | employee | Effect versus similar untreated employees |

Calendar note: week 1 of monitoring starts 56 days (8 weeks) after the joining date.
