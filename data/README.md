# Data

All data is synthetic. Nothing here is real employee or client data.

- `raw/` seven CSVs with deliberately injected problems. Never edited by the pipeline.
- `processed/` cleaned tables, `data_quality_log.csv`, `quarantine_*.csv` (rows removed from analysis with a reason), `employee_features.csv`, `weekly_employee_metrics.csv`.

Regenerate everything: `python src/run_pipeline.py` (fixed seed 42). Ground truth of injected issues: `docs/injected_issues.json`.
