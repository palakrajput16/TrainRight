-- TrainRight analysis queries (PostgreSQL). Each query answers a business question.

-- Q1. Training completion by cohort (share of module assignments completed)
SELECT e.cohort,
       COUNT(*) AS module_records,
       ROUND(100.0 * COUNT(*) FILTER (WHERE tr.status = 'Completed') / COUNT(*), 1) AS completion_pct
FROM training_records tr
JOIN employees e USING (employee_id)
GROUP BY e.cohort ORDER BY e.cohort;

-- Q2. Pre/post improvement by cohort (complete pairs only)
SELECT e.cohort,
       COUNT(DISTINCT a.employee_id) AS employees,
       ROUND(AVG(a.pre_score), 1)  AS avg_pre,
       ROUND(AVG(a.post_score), 1) AS avg_post,
       ROUND(AVG(a.post_score - a.pre_score), 1) AS avg_gain
FROM assessment_scores a
JOIN employees e USING (employee_id)
WHERE a.pre_score IS NOT NULL AND a.post_score IS NOT NULL
GROUP BY e.cohort ORDER BY e.cohort;

-- Q3. Weakest modules: mean post score, fail rate (pass mark 70) and time on module
SELECT m.module_id, m.module_name,
       ROUND(AVG(a.post_score), 1) AS avg_post,
       ROUND(100.0 * AVG((a.post_score < 70)::int), 1) AS fail_rate_pct,
       ROUND(AVG(tr.time_spent_min), 0) AS avg_minutes
FROM training_modules m
JOIN assessment_scores a USING (module_id)
LEFT JOIN training_records tr ON tr.employee_id = a.employee_id AND tr.module_id = a.module_id
WHERE a.post_score IS NOT NULL
GROUP BY m.module_id, m.module_name
ORDER BY avg_post;

-- Q4. Share of audited errors by category
WITH t AS (
  SELECT SUM(err_context) c, SUM(err_policy) p, SUM(err_escalation) e, SUM(err_tool) t, SUM(err_standards) s
  FROM quality_audits)
SELECT category, errors, ROUND(100.0 * errors / SUM(errors) OVER (), 1) AS share_pct
FROM (SELECT 'Context misjudgment' category, c errors FROM t UNION ALL
      SELECT 'Policy misapplication', p FROM t UNION ALL
      SELECT 'Wrong escalation', e FROM t UNION ALL
      SELECT 'Tool/workflow error', t FROM t UNION ALL
      SELECT 'Standards lapse', s FROM t) x
ORDER BY errors DESC;

-- Q5. Weekly audit accuracy curve (all employees, task-weighted)
SELECT week,
       SUM(audited_tasks) AS audited,
       ROUND(100.0 * SUM(correct_decisions) / SUM(audited_tasks), 2) AS accuracy_pct
FROM quality_audits GROUP BY week ORDER BY week;

-- Q6. Employee-level training score vs audit accuracy (feeds correlation in Python)
WITH s AS (SELECT employee_id, AVG(post_score) AS post_avg FROM assessment_scores GROUP BY employee_id),
     q AS (SELECT employee_id, 100.0 * SUM(correct_decisions) / SUM(audited_tasks) AS acc FROM quality_audits GROUP BY employee_id)
SELECT s.employee_id, ROUND(s.post_avg, 1) AS post_avg, ROUND(q.acc, 1) AS audit_accuracy,
       CORR(s.post_avg, q.acc) OVER () AS pearson_r
FROM s JOIN q USING (employee_id) ORDER BY s.employee_id;

-- Q7. Strong on paper, weak in practice: top-quartile post score AND bottom-quartile accuracy
WITH s AS (SELECT employee_id, AVG(post_score) post_avg FROM assessment_scores GROUP BY employee_id),
     q AS (SELECT employee_id, 100.0 * SUM(correct_decisions) / SUM(audited_tasks) acc FROM quality_audits GROUP BY employee_id),
     j AS (SELECT s.employee_id, post_avg, acc FROM s JOIN q USING (employee_id)),
     c AS (SELECT percentile_cont(0.75) WITHIN GROUP (ORDER BY post_avg) p75,
                  percentile_cont(0.25) WITHIN GROUP (ORDER BY acc) q25 FROM j)
SELECT j.*, e.cohort, e.team FROM j, c JOIN employees e ON TRUE
WHERE e.employee_id = j.employee_id AND j.post_avg >= c.p75 AND j.acc <= c.q25
ORDER BY j.acc;

-- Q8. Weekly SLA compliance per employee (operations calendar weeks since training ended)
CREATE OR REPLACE VIEW v_weekly_ops AS
SELECT o.employee_id,
       (FLOOR(((o.date - e.joining_date) - 56) / 7.0)::int + 1) AS week,
       SUM(o.tasks_handled) AS tasks,
       100.0 * SUM(o.tasks_within_sla) / SUM(o.tasks_handled) AS sla_pct,
       AVG(o.avg_handling_time_sec) AS avg_aht_sec
FROM operational_metrics o JOIN employees e USING (employee_id)
GROUP BY o.employee_id, (FLOOR(((o.date - e.joining_date) - 56) / 7.0)::int + 1);

-- Q9. Audit-eligible employee-weeks (>= 30 audits) with a flag for meeting the thresholds (accuracy >= 90, SLA >= 95).
--     Ineligible or missing weeks are absent from this view, which Q10 uses to break streaks.
CREATE OR REPLACE VIEW v_weekly_meets AS
SELECT q.employee_id, q.week, q.accuracy, w.sla_pct,
       (q.audited_tasks >= 30 AND q.accuracy >= 90 AND w.sla_pct >= 95) AS meets
FROM quality_audits q
JOIN v_weekly_ops w ON w.employee_id = q.employee_id AND w.week = q.week
WHERE q.audited_tasks >= 30;

-- Q10. Time to proficiency: first week w where weeks w, w+1, w+2 are ALL present, eligible and meeting thresholds.
--      A missing or ineligible week breaks the run (week numbers must be consecutive).
WITH r AS (
  SELECT employee_id, week,
         COALESCE(meets AND LEAD(meets, 1) OVER w AND LEAD(meets, 2) OVER w
                  AND LEAD(week, 1) OVER w = week + 1 AND LEAD(week, 2) OVER w = week + 2, FALSE) AS run_start
  FROM v_weekly_meets
  WINDOW w AS (PARTITION BY employee_id ORDER BY week)),
p AS (SELECT employee_id, MIN(week) AS week_prof FROM r WHERE run_start GROUP BY employee_id)
SELECT e.cohort,
       COUNT(*) AS employees,
       COUNT(p.week_prof) AS proficient,
       ROUND(100.0 * COUNT(p.week_prof) / COUNT(*), 1) AS pct_proficient,
       ROUND(AVG(56 + (p.week_prof - 1) * 7), 1) AS avg_days_among_reached
FROM employees e LEFT JOIN p USING (employee_id)
GROUP BY e.cohort ORDER BY e.cohort;

-- Q11. Refresher training: accuracy before (trigger week and the week before) vs after (weeks +2 to +4)
WITH first_iv AS (
  SELECT DISTINCT ON (employee_id) employee_id, intervention_type, trigger_week
  FROM training_interventions ORDER BY employee_id, trigger_week),
agg AS (
  SELECT f.employee_id, f.intervention_type,
         AVG(q.accuracy) FILTER (WHERE q.week BETWEEN f.trigger_week - 1 AND f.trigger_week) AS pre_acc,
         AVG(q.accuracy) FILTER (WHERE q.week BETWEEN f.trigger_week + 2 AND f.trigger_week + 4) AS post_acc
  FROM first_iv f JOIN quality_audits q USING (employee_id)
  GROUP BY f.employee_id, f.intervention_type)
SELECT intervention_type, COUNT(*) AS employees,
       ROUND(AVG(pre_acc), 1) AS pre, ROUND(AVG(post_acc), 1) AS post,
       ROUND(AVG(post_acc - pre_acc), 1) AS change
FROM agg WHERE pre_acc IS NOT NULL AND post_acc IS NOT NULL
GROUP BY intervention_type ORDER BY change DESC;

-- Q12. Exception report: active employees below 85% accuracy in their latest audited week
SELECT q.employee_id, e.cohort, e.team, q.week, q.audited_tasks, ROUND(q.accuracy, 1) AS accuracy
FROM quality_audits q
JOIN employees e USING (employee_id)
WHERE e.employment_status = 'Active'
  AND q.week = (SELECT MAX(week) FROM quality_audits q2 WHERE q2.employee_id = q.employee_id)
  AND q.accuracy < 85
ORDER BY q.accuracy;
