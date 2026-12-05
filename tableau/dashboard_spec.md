# Tableau dashboard spec: patient funnel, hub enrolment to first fill

Aditya publishes this on Tableau Public. Data is synthetic. Until it is published, the README shows
`report/funnel.png`.

## Data source
- `tableau/patient_funnel.csv` (written by `analysis.py`): one row per patient per stage reached.
  Columns: `patient_id, stage_order, stage, event_date, payer_type, referral_channel, prescriber_setting,
  outcome, exit_reason, last_stage`. No joins needed.

## Calculated fields
- `Patients` = `COUNTD([patient_id])`
- `% of enrolled` = `[Patients] / WINDOW_MAX([Patients])` (table calculation along `stage`)
- `% from previous stage` = `[Patients] / LOOKUP([Patients], -1)`
- `Lost here` = `COUNTD(IF [stage_order] = [last_stage] AND [outcome] = "lost" THEN [patient_id] END)`

## Sheets
1. **Funnel**: horizontal bars. Rows `stage` (sorted by `stage_order`), Columns `Patients`. Colour: one grey, and the
   stage with the largest `Lost here` in amber (calculated field `RANK([Lost here]) = 1` on Colour). Labels `% of enrolled`.
2. **Lost by stage and reason**: stacked bar. Rows `stage` (filter `stage_order` 1–4, `outcome` = lost and
   `stage_order` = `last_stage`), Columns `Patients`, Colour `exit_reason`.
3. **PA approval by payer**: bar. Rows `payer_type`, Columns `% from previous stage` filtered to stage 4. Sorted ascending.
4. **KPI tile**: text. `Lost here` at the worst stage ÷ enrolled, shown as a percentage.

## Layout
- Top row: KPI tile (the one number: % of enrolled lost at the worst stage).
- Filter row: `payer_type`, `referral_channel`, `prescriber_setting` (single-value dropdowns, apply to all sheets).
- Middle: Funnel (full width). Bottom: Lost by reason (left), PA approval by payer (right).

## Click steps
1. Open Tableau Public → Connect → Text file → `tableau/patient_funnel.csv`.
2. Create the calculated fields above (Analysis → Create calculated field). Set table calculations to compute using `stage`.
3. Sheet 1: drag `stage` to Rows, right-click → Sort → by field `stage_order` ascending. Drag `Patients` to
   Columns and `% of enrolled` to Label.
4. Sheet 2: `stage` to Rows, `Patients` to Columns, `exit_reason` to Colour; add filters `outcome` = lost and a boolean
   `[stage_order] = [last_stage]` = True.
5. Sheet 3: `payer_type` to Rows, `% from previous stage` to Columns; filter `stage_order` = 4; sort ascending.
6. Sheet 4: `Lost here` to Text; filter to the stage with the highest value (Top 1 by `Lost here`).
7. New dashboard (1200 × 800): place KPI on top, add the three filters as dropdowns and set "Apply to worksheets → All using this data source", place sheets as in Layout.
8. File → Save to Tableau Public. Paste the link below.

## Published link
Not published yet.
