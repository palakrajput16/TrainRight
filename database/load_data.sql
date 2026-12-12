-- Load cleaned data. Run from the repository root with psql so relative paths resolve:
--   psql -d trainright -f database/schema.sql
--   psql -d trainright -f database/load_data.sql
-- Column order in each CSV matches the column list below.
\copy employees (employee_id,cohort,joining_date,team,shift,employment_status) FROM 'data/processed/employees.csv' CSV HEADER
\copy training_modules FROM 'data/processed/training_modules.csv' CSV HEADER
\copy training_records FROM 'data/processed/training_records.csv' CSV HEADER
\copy assessment_scores FROM 'data/processed/assessment_scores.csv' CSV HEADER
\copy quality_audits (audit_id,employee_id,week,audit_date,audited_tasks,correct_decisions,err_context,err_policy,err_escalation,err_tool,err_standards,accuracy) FROM 'data/processed/quality_audits.csv' CSV HEADER
\copy operational_metrics (metric_id,employee_id,date,tasks_handled,avg_handling_time_sec,tasks_within_sla) FROM 'data/processed/operational_metrics.csv' CSV HEADER
\copy training_interventions FROM 'data/processed/training_interventions.csv' CSV HEADER
