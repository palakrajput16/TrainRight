# PostgreSQL validation

Server: PostgreSQL 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1)  |  database: trainright

| Check | Result | Detail |
|---|---|---|
| schema.sql runs | PASS |  |
| load_data.sql runs (7 \copy commands) | PASS |  |
| row count employees | PASS | db 200 vs csv 200 |
| row count training_modules | PASS | db 10 vs csv 10 |
| row count training_records | PASS | db 1975 vs csv 1975 |
| row count assessment_scores | PASS | db 1982 vs csv 1982 |
| row count quality_audits | PASS | db 2299 vs csv 2299 |
| row count operational_metrics | PASS | db 11546 vs csv 11546 |
| row count training_interventions | PASS | db 101 vs csv 101 |
| query 1 executes | PASS | 4 rows |
| query 2 executes | PASS | 4 rows |
| query 3 executes | PASS | 10 rows |
| query 4 executes | PASS | 5 rows |
| query 5 executes | PASS | 12 rows |
| query 6 executes | PASS | 200 rows |
| query 7 executes | PASS | 1 rows |
| query 8 executes | PASS | 0 rows |
| query 9 executes | PASS | 0 rows |
| query 10 executes | PASS | 4 rows |
| query 11 executes | PASS | 4 rows |
| query 12 executes | PASS | 26 rows |
| Q6 Pearson r matches Python | PASS | sql 0.6931 vs python 0.6931 |
| Q10 proficient % per cohort matches Python | PASS | sql {'C1': 52.0, 'C2': 56.0, 'C3': 38.0, 'C4': 60.0} vs python {'C1': 52.0, 'C2': 56.0, 'C3': 38.0, 'C4': 60.0} |
| Q5 weekly accuracy matches Python curve | PASS | sql 78.52/92.64 vs python 78.52/92.64 |
| Q11 first-intervention employee count matches Python | PASS | sql 93 vs python 93 (Python drops employees lacking pre/post weeks, so a small gap is expected) |

**25 of 25 checks passed.**
