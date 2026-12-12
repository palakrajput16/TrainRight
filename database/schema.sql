-- TrainRight schema (PostgreSQL 14+). Simulated data only.
DROP TABLE IF EXISTS training_interventions, operational_metrics, quality_audits,
  assessment_scores, training_records, training_modules, employees CASCADE;

CREATE TABLE employees (
  employee_id        VARCHAR(8) PRIMARY KEY,
  cohort             VARCHAR(4) NOT NULL,
  joining_date       DATE NOT NULL,
  team               VARCHAR(40) NOT NULL,
  shift              VARCHAR(10) NOT NULL,
  employment_status  VARCHAR(10) NOT NULL DEFAULT 'Active'
);

CREATE TABLE training_modules (
  module_id    VARCHAR(4) PRIMARY KEY,
  module_name  VARCHAR(60) NOT NULL,
  category     VARCHAR(30) NOT NULL,
  difficulty   SMALLINT NOT NULL CHECK (difficulty BETWEEN 1 AND 5)
);

CREATE TABLE training_records (
  employee_id      VARCHAR(8) REFERENCES employees(employee_id),
  module_id        VARCHAR(4) REFERENCES training_modules(module_id),
  completion_date  DATE,
  time_spent_min   NUMERIC(7,1) CHECK (time_spent_min IS NULL OR time_spent_min >= 0),
  status           VARCHAR(12) NOT NULL CHECK (status IN ('Completed','In Progress','Not Started')),
  PRIMARY KEY (employee_id, module_id)
);

CREATE TABLE assessment_scores (
  assessment_id    VARCHAR(8) PRIMARY KEY,
  employee_id      VARCHAR(8) NOT NULL REFERENCES employees(employee_id),
  module_id        VARCHAR(4) NOT NULL REFERENCES training_modules(module_id),
  pre_score        NUMERIC(5,1) CHECK (pre_score  IS NULL OR pre_score  BETWEEN 0 AND 100),
  post_score       NUMERIC(5,1) CHECK (post_score IS NULL OR post_score BETWEEN 0 AND 100),
  assessment_date  DATE
);

CREATE TABLE quality_audits (
  audit_id           VARCHAR(8) PRIMARY KEY,
  employee_id        VARCHAR(8) NOT NULL REFERENCES employees(employee_id),
  week               SMALLINT NOT NULL CHECK (week BETWEEN 1 AND 12),
  audit_date         DATE,
  audited_tasks      INTEGER NOT NULL CHECK (audited_tasks > 0),
  correct_decisions  INTEGER NOT NULL,
  err_context        INTEGER NOT NULL DEFAULT 0,
  err_policy         INTEGER NOT NULL DEFAULT 0,
  err_escalation     INTEGER NOT NULL DEFAULT 0,
  err_tool           INTEGER NOT NULL DEFAULT 0,
  err_standards      INTEGER NOT NULL DEFAULT 0,
  accuracy           NUMERIC(6,3),
  UNIQUE (employee_id, week),
  CHECK (correct_decisions BETWEEN 0 AND audited_tasks)
);

CREATE TABLE operational_metrics (
  metric_id              VARCHAR(8) PRIMARY KEY,
  employee_id            VARCHAR(8) NOT NULL REFERENCES employees(employee_id),
  date                   DATE NOT NULL,
  tasks_handled          INTEGER NOT NULL CHECK (tasks_handled >= 0),
  avg_handling_time_sec  NUMERIC(7,1) CHECK (avg_handling_time_sec IS NULL OR avg_handling_time_sec > 0),
  tasks_within_sla       INTEGER NOT NULL,
  UNIQUE (employee_id, date),
  CHECK (tasks_within_sla BETWEEN 0 AND tasks_handled)
);

CREATE TABLE training_interventions (
  intervention_id      VARCHAR(8) PRIMARY KEY,
  employee_id          VARCHAR(8) NOT NULL REFERENCES employees(employee_id),
  intervention_type    VARCHAR(30) NOT NULL,
  intervention_date    DATE NOT NULL,
  reason               VARCHAR(60),
  trigger_week         SMALLINT,
  trigger_accuracy     NUMERIC(5,1),
  follow_up_date       DATE,
  follow_up_completed  VARCHAR(3)
);

CREATE INDEX idx_qa_emp_week ON quality_audits (employee_id, week);
CREATE INDEX idx_ops_emp_date ON operational_metrics (employee_id, date);
CREATE INDEX idx_as_emp ON assessment_scores (employee_id);
