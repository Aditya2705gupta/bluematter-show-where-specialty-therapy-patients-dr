# Plan: show where specialty-therapy patients drop out before their first fill

## Who uses it
A Blue Matter Insights patient-analytics consultant working for a biopharma brand's patient services and
market access leads. Hub services and specialty pharmacy feeds are named Twine sources
(https://www.twineanalytics.com/); patient analytics is a named commercial domain
(https://ottoroles.com/job/bluematterconsulting/consultant-analytics-jazzhr%3Abluematterconsulting%3A3jUkd2b0QG).

## The one question
"Starts are below forecast. At which stage between hub enrolment and first fill do we lose the most
patients, how long do they sit there first, and for which payer types?"

## Data model (synthetic, one fictional oral oncology therapy, fixed seed)
- `patients.csv`: one row per enrolled patient. `patient_id, enrolled_date, payer_type
  (Commercial / Medicare / Medicaid), referral_channel (e-referral / fax), prescriber_setting
  (community / academic), age_band, copay_assist, last_stage, outcome (filled / lost), exit_reason, closed_date`.
- `stage_events.csv`: one row per stage a patient reached. `patient_id, stage_order (1–5), stage, event_date`.
  Stages: 1 Enrolled at hub → 2 Benefits verified → 3 Prior auth submitted → 4 Prior auth approved → 5 First fill shipped.
- Cohort: patients enrolled Jan–Aug 2026, followed to 30 Nov 2026 (90+ days each). Not filled by then = lost.

## Analysis
- SQL (Neon): funnel with LAG conversion, median dwell days per stage (LEAD), worst stage by RANK,
  funnel by payer, exit reasons per stage, monthly enrolment cohorts with running fills, channel time-to-fill.
- Python (`analysis.py`): pandas funnel and cohort cuts by payer and channel, chart for README/report,
  JSON for the prototype, Tableau extract, recovery sizing.
- Model (`model/train.py`): logistic regression flag for patients likely to stall, using only what is known
  at enrolment. Baseline = flag every Medicaid patient. Metric = share of eventual drop-outs caught when the
  hub team works the same number of flagged cases.

## Prototype screen
One screen: filters (payer, referral channel, prescriber setting) recompute a 5-stage funnel with conversion,
patients lost and median days at each stage; the worst stage is highlighted; a slider for "improve the
worst stage by X points" shows patients recovered.

## Test scenarios (differ from the main data)
1. Hand-built 10-patient cohort with known losses → exact funnel counts and worst stage.
2. Every patient fills → zero lost, no worst stage.
3. Fax-referral-only cut of the main data → funnel recomputed on a subset; SQL and pandas agree on the full data.

## Headline number
% of enrolled patients lost at the single worst stage, and the median days they sat there before the case closed.
