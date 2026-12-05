-- Every query starts with "-- name: <query_name>". helpers.py runs them by name.
-- Postgres (Neon). helpers.py sets the search_path to this project's schema, so use bare table names.
-- Tables: patients (one row per enrolled patient), stage_events (one row per stage a patient reached).

-- name: funnel_overall
-- How many patients reach each stage, conversion from the stage before, and share of enrolled still in.
WITH reached AS (
  SELECT stage_order, stage, COUNT(*) AS patients
  FROM stage_events
  GROUP BY stage_order, stage
)
SELECT stage_order, stage, patients,
       ROUND(100.0 * patients / LAG(patients) OVER (ORDER BY stage_order), 1) AS pct_from_previous,
       ROUND(100.0 * patients / FIRST_VALUE(patients) OVER (ORDER BY stage_order), 1) AS pct_of_enrolled,
       COALESCE(patients - LEAD(patients) OVER (ORDER BY stage_order), 0) AS lost_here
FROM reached
ORDER BY stage_order;

-- name: stage_dwell_days
-- Median and 90th-percentile days patients wait in each stage before moving to the next one.
WITH moves AS (
  SELECT stage_order, stage,
         LEAD(event_date) OVER (PARTITION BY patient_id ORDER BY stage_order) - event_date AS days_in_stage
  FROM stage_events
)
SELECT stage_order, stage, COUNT(*) AS moved_on,
       PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY days_in_stage) AS median_days,
       PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY days_in_stage) AS p90_days
FROM moves
WHERE days_in_stage IS NOT NULL
GROUP BY stage_order, stage
ORDER BY stage_order;

-- name: worst_stage
-- The stage that loses the most enrolled patients, and how long lost patients sat there before the case closed.
WITH last_event AS (
  SELECT DISTINCT ON (e.patient_id) e.patient_id, e.stage_order, e.stage, e.event_date
  FROM stage_events e
  ORDER BY e.patient_id, e.stage_order DESC
),
lost AS (
  SELECT l.stage_order, l.stage, p.closed_date - l.event_date AS days_stalled
  FROM last_event l JOIN patients p USING (patient_id)
  WHERE p.outcome = 'lost'
),
by_stage AS (
  SELECT stage_order, stage, COUNT(*) AS lost_patients,
         PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY days_stalled) AS median_days_stalled
  FROM lost
  GROUP BY stage_order, stage
)
SELECT stage_order, stage, lost_patients,
       ROUND(100.0 * lost_patients / (SELECT COUNT(*) FROM patients), 1) AS pct_of_enrolled_lost,
       median_days_stalled,
       RANK() OVER (ORDER BY lost_patients DESC) AS loss_rank
FROM by_stage
ORDER BY loss_rank;

-- name: funnel_by_payer
-- The same funnel split by payer type, with conversion from the stage before.
WITH reached AS (
  SELECT p.payer_type, e.stage_order, e.stage, COUNT(*) AS patients
  FROM stage_events e JOIN patients p USING (patient_id)
  GROUP BY p.payer_type, e.stage_order, e.stage
)
SELECT payer_type, stage_order, stage, patients,
       ROUND(100.0 * patients / LAG(patients) OVER (PARTITION BY payer_type ORDER BY stage_order), 1) AS pct_from_previous,
       ROUND(100.0 * patients / FIRST_VALUE(patients) OVER (PARTITION BY payer_type ORDER BY stage_order), 1) AS pct_of_enrolled
FROM reached
ORDER BY payer_type, stage_order;

-- name: exit_reasons
-- Why cases closed, at the stage where each patient stopped, ranked within the stage.
SELECT last_stage AS stage_order, exit_reason, COUNT(*) AS patients,
       RANK() OVER (PARTITION BY last_stage ORDER BY COUNT(*) DESC) AS rank_in_stage
FROM patients
WHERE outcome = 'lost'
GROUP BY last_stage, exit_reason
ORDER BY last_stage, rank_in_stage;

-- name: monthly_cohorts
-- Enrolment-month cohorts: fill rate, median days to first fill, and running total of first fills.
WITH cohort AS (
  SELECT DATE_TRUNC('month', p.enrolled_date)::date AS cohort_month,
         COUNT(*) AS enrolled,
         COUNT(*) FILTER (WHERE p.outcome = 'filled') AS filled,
         PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY p.closed_date - p.enrolled_date)
           FILTER (WHERE p.outcome = 'filled') AS median_days_to_fill
  FROM patients p
  GROUP BY 1
)
SELECT cohort_month, enrolled, filled,
       ROUND(100.0 * filled / enrolled, 1) AS fill_rate_pct,
       median_days_to_fill,
       SUM(filled) OVER (ORDER BY cohort_month) AS running_fills
FROM cohort
ORDER BY cohort_month;

-- name: time_to_fill_by_channel
-- Referral channel and prescriber setting: fill rate and median days from enrolment to first fill.
SELECT referral_channel, prescriber_setting, COUNT(*) AS enrolled,
       ROUND(100.0 * AVG((outcome = 'filled')::int), 1) AS fill_rate_pct,
       PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY closed_date - enrolled_date)
         FILTER (WHERE outcome = 'filled') AS median_days_to_fill
FROM patients
GROUP BY referral_channel, prescriber_setting
ORDER BY fill_rate_pct;

-- name: payer_pa_approval
-- Prior auth approval rate by payer type, ranked worst first: the payer to fix the worst stage for.
WITH pa AS (
  SELECT p.payer_type,
         COUNT(*) FILTER (WHERE e.stage_order = 3) AS submitted,
         COUNT(*) FILTER (WHERE e.stage_order = 4) AS approved
  FROM stage_events e JOIN patients p USING (patient_id)
  GROUP BY p.payer_type
)
SELECT payer_type, submitted, approved,
       ROUND(100.0 * approved / submitted, 1) AS approval_pct,
       submitted - approved AS lost_at_pa,
       RANK() OVER (ORDER BY 1.0 * approved / submitted) AS worst_rank
FROM pa
ORDER BY worst_rank;
