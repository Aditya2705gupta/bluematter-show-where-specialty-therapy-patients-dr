# Find the stage where specialty-therapy patients are lost before their first fill

An independent project on **BlueMatter**, built with public information by Aditya Gupta, B.Tech, NSUT.
It is not affiliated with or endorsed by BlueMatter.

**Live prototype:** https://bluematter-show-where-specialty-the.vercel.app  ·  **Report:** [report/report.pdf](report/report.pdf)

> Synthetic data, generated to match public facts. Findings are illustrative, not the company's real numbers.

![Funnel from hub enrolment to first fill](report/funnel.png)

## Problem

A specialty or rare-disease patient does not start therapy when the doctor writes the prescription. They
are enrolled at a hub, their benefits are verified, a prior authorisation (PA) is submitted and approved,
and only then does the specialty pharmacy ship the first fill. Patients drop out at every step. When a
brand's starts come in below forecast, the first question is "where are we losing them?", and a total
fill rate cannot answer it.

Blue Matter is set up to answer this question. Its Twine platform unifies 40+ sources including
"specialty pharmacy networks, hub services, claims databases"
([Business Wire](http://www.businesswire.com/news/home/20251111395877/en/Blue-Matter-Enhances-Twine%E2%84%A2-Platform-Capabilities-in-Response-to-Growing-Demand),
[twineanalytics.com](https://www.twineanalytics.com/)). Twine began as an oncology data solution, the firm
focuses on complex markets such as oncology and rare diseases
([PR Newswire](https://www.prnewswire.co.uk/news-releases/blue-matter-further-expands-analytics-team-opens-new-office-in-gurugram-india-302058410.html)),
and patient analytics is one of the commercial domains its analytics consultants must know
([job posting](https://ottoroles.com/job/bluematterconsulting/consultant-analytics-jazzhr%3Abluematterconsulting%3A3jUkd2b0QG)).

## The customer

Two people feel this problem:

- **The client:** a brand's patient-services and market-access leads. They watch enrolments arrive at the hub
  and starts arrive at the specialty pharmacy, and the gap between them is a forecast miss they must explain.
- **The Blue Matter Insights analyst** serving them. The firm's own analyst job description asks that every chart
  carry a "So What?" and that work runs "from raw data to boardroom-ready insights"
  ([job posting](https://bluematterconsulting.applytojob.com/apply/0skyy4yQAc/Analytics-Associate-Analyst)).

The analyst's journey today: (1) the client asks why starts are below forecast; (2) hub and specialty
pharmacy files are joined by patient; (3) a single fill rate comes out; (4) the client asks "which step?" and
the analysis starts again. The pain is step 4: no stage-level view, no sense of how long patients sit before
they are lost, and no number for what fixing one step is worth. Insiders also describe "some projects
require long hours" and an "unpredictable working schedule"
([Vault](https://legacy.vault.com/company-profiles/management-strategy/blue-matter)); a reusable funnel view
removes one recurring rebuild.

## Product thinking

- **Why this first:** patient analytics is a named commercial domain, and a stage-level answer is directly
  actionable: the client fixes one step, not "the funnel".
- **Success metric:** the worst stage named, with its patient count and median days stalled, for any payer or
  channel cut, in one screen.
- **Guardrail metric:** median days from enrolment to first fill (25 days today). A fix that recovers patients by
  adding steps (for example, extra PA paperwork) must not push this up.
- **Smallest version worth shipping:** one therapy, five stages, three filters, one what-if slider. No predictive model.
- **Trade-off:** stage-level aggregates instead of patient-level case management. Less precise for a single patient,
  but buildable in two days and enough to point the client at the right step.
- **What to test next:** whether hub-filed appeals for every PA denial lift PA-stage conversion (see Recommendations).

## Business questions

1. Of patients enrolled at the hub, how many reach first fill, and at which stage are most lost?
2. How long do patients sit at each stage, and how long do lost patients stall before their case closes?
3. Does the worst stage differ by payer type (Commercial, Medicare, Medicaid)?
4. Do referral channel (fax vs e-referral) and prescriber setting change early-stage losses?
5. How many more starts would a realistic improvement at the worst stage bring?
6. Can we flag patients likely to stall on the day they enrol?

## Findings

All figures are from `analysis.py`, `sql/queries.sql` and `model/train.py` on 2,400 synthetic patients enrolled Jan–Aug 2026.

1. **53.7% of enrolled patients reach first fill** (1,288 of 2,400), a median 25 days after enrolment.
2. **Prior authorisation is the worst stage.** 504 patients (21.0% of everyone enrolled) had a PA submitted and
   never got it approved. They stalled a median **21.5 days** before the case closed. The next largest losses are
   213 after PA approval (8.9%), 207 at benefits verification (8.6%) and 188 before it (7.8%).
3. **One in three PA losses is not a denial.** Of the 504, 342 closed as "Prior auth denied" and **162 as "Appeal not
   filed"**: a process gap the hub controls.
4. **Medicaid is where PA hurts most.** PA approval is 59.5% for Medicaid, 72.5% for Medicare and 80.7% for Commercial.
   PA is the worst stage for all three payers, losing 30.7%, 22.9% and 16.5% of each payer's enrolled patients.
5. **Fax referrals lose twice as many patients before benefits verification**: 10.9–11.9% vs 5.2–6.1% for e-referrals.
   Community practices on fax have the lowest fill rate of any segment, 47.5%, against 56.7% for academic e-referrals.
6. **Cohorts are slipping slightly:** fill rate was 55.9% for January enrolments and 51.7% for August.
7. **A day-one risk flag adds little.** At the same workload (calling 30% of new enrolments), a logistic model on payer,
   channel, setting, age and copay assistance catches 36.2% of eventual drop-outs, against 35.3% for payer type alone
   (AUC 0.598 vs 0.567). Copay assistance (odds ratio 0.59) and Medicaid (1.54) are the strongest signals. Losses
   are driven by what happens at each stage, not by who the patient is, so the stage fix comes first.

## Recommendations

1. **File an appeal on every PA denial within 3 business days, by default.** Owner: hub services lead with the brand's
   market-access lead. Impact: raising PA-stage conversion by 10 points (74.9% → 84.9%) gives about **172 more first
   fills** from this cohort. At an *assumed* $50,000 first-year net revenue per patient started (an assumption, not a
   real figure; change it in `analysis.py`) that is about $8.6M. Test: randomise new PA denials, half to auto-appeal and
   half to the current process, for 8 weeks; decide on PA-stage conversion, with median days to first fill as the guardrail.
2. **A payer-specific PA checklist for Medicaid submissions** (required documents, step-therapy evidence). Owner: market
   access. Measure Medicaid PA approval (59.5% today) month over month against Commercial as the comparison.
3. **Move community practices from fax to e-referral.** Owner: field reimbursement team. Expected effect: early-stage loss
   moving from about 11% toward the e-referral level of about 6%. Test in shadow mode: track practices as they switch and
   compare their pre/post loss before benefits verification.
4. **Hold off on a patient-level prediction model.** It barely beats a payer rule today. Revisit when stage-level
   signals (days since PA submission, denial code) are available, since those carry the information.

## SQL queries

All in `sql/queries.sql`, run on Neon Postgres by `helpers.py`.

| Query | Purpose | Rows |
|---|---|---|
| `funnel_overall` | Patients reaching each stage, conversion via `LAG`, % of enrolled via `FIRST_VALUE`, lost via `LEAD` | 5 |
| `stage_dwell_days` | Median and p90 days in each stage before moving on (`LEAD` per patient, `PERCENTILE_CONT`) | 4 |
| `worst_stage` | Lost patients per stage, % of enrolled, median days stalled, `RANK` by loss | 4 |
| `funnel_by_payer` | Funnel per payer type with partitioned `LAG` conversion | 15 |
| `exit_reasons` | Why cases closed at each stage, ranked within the stage | 9 |
| `monthly_cohorts` | Enrolment-month cohorts: fill rate, median days to fill, running total of fills | 8 |
| `time_to_fill_by_channel` | Fill rate and days to fill by referral channel and prescriber setting | 4 |
| `payer_pa_approval` | PA approval rate by payer, ranked worst first | 3 |

## Walkthrough

Open the prototype (dark theme by default; "Guide me" in the header walks you through it). A Today/Fix flowchart at the
top shows the problem and the fix. A switch below it flips between the customer view and the Blue Matter team view.

**Customer view** (the brand's patient-services lead in a simple tool, opens first). Tap the pulsing button in the phone:

1. **Show where patients are lost:** prior auth submitted loses 504 patients, 21.0% of enrolled, stalled a median 21.5 days.
2. **Show why they were lost:** 342 prior auths denied and 162 closed as "Appeal not filed".
3. **Size the fix:** a 10-point better approval rate (74.9% → 84.9%) gives 172 more first fills.
4. **Assign the fix to the hub:** appeal every denial within 3 business days, with days to first fill as the guardrail.
5. Tap **Today's fill report** to compare: the same question comes back as one number, 53.7%.

**Blue Matter team view** (the analyst's funnel). The top row shows 2,400 patients enrolled, 53.7% reaching first fill
and **21.0% lost after prior auth submitted** (amber). Set **Payer type** to Medicaid: the loss rises to 30.7% and the
"Prior auth approved" row shows 59.5% of the stage before. Move the **Raise conversion** slider; it recomputes for
whatever filters are set. "Check the numbers" links each figure to its SQL query and the CSV files.

## Tested with

`tests/test_project.py` (pytest, 7 tests, all passing):

1. **Hand-built 10-patient cohort** with known losses (1, 1, 4, 1 at stages 1–4, 3 filled): funnel counts are exactly
   10/9/8/4/3, the worst stage is PA with 40.0% lost and a 10-day stall, and a 25-point lift recovers exactly 1.5 patients.
2. **Every patient fills:** zero lost, 100% at first fill, and no worst stage is reported (the screen says "no patients lost").
3. **Fax referrals only:** the funnel recomputes on the subset, loses more before benefits verification than the full
   cohort, and lost patients add up to enrolled minus filled.

Also: the data reproduces byte for byte, every SQL query returns rows on Neon, and the SQL funnel and worst stage match
the pandas results exactly.

## How I used AI

Claude (Claude Code) generated the data generator, SQL, pandas analysis, model script, prototype and the first drafts
of this README and the report, working from Muse's research notes. I checked by hand: that the SQL funnel and the pandas
funnel agree (now a test), that the hand-built 10-patient cohort gives the counts worked out on paper, and that every
number here matches `report/results.json` and `model/metrics.json`. One correction: the first model compared against a
"flag every Medicaid patient" rule at that rule's own flag count, where the model simply picked the same patients and
tied it. I changed the baseline to a payer-only regression and compared both at the same 30% hub capacity, which is
the fair question, and the honest answer is that the model adds only about one point of recall.

## Decisions

- **Five stages, one fictional oral oncology therapy**, matching the idea; no rare-disease second therapy.
- **US payer types** (Commercial, Medicare, Medicaid) because hub services, PA and specialty pharmacy are US
  market-access concepts; the research names the sources but not the market.
- **Lost = not filled by 30 Nov 2026** for patients enrolled Jan–Aug 2026, so every patient has 90+ days of follow-up.
- **"Lost at a stage"** = the last stage a patient reached before their case closed without a fill.
- **Revenue is an explicit assumption** ($50,000 first-year net per start). The headline is in patients and days.
- **Prototype instead of a live Tableau workbook:** Tableau needs Aditya's account, so `tableau/` has the extract and click
  steps and the README shows a static chart.
- **No AI feature in the prototype**, as the idea said: kept out rather than forced.

## Limitations

- Synthetic data: stage pass rates, day counts and exit reasons are assumptions; real numbers will differ.
- Stage-level aggregates hide patients who loop (resubmitted PAs, re-verified benefits); real hub data has these.
- No patients still in progress: a real dashboard must separate "lost" from "still open" at the cut-off.
- The what-if assumes later stages convert as they do today; recovered PA patients may convert worse.
- The revenue figure rests on one assumed number and is there only to show the method.

## Reproduce

Needs a Postgres connection string in `.env` as `DATABASE_URL` (a free Neon database works).

```bash
pip install -r requirements.txt
python generate_dataset.py      # writes data/*.csv (fixed seed)
python helpers.py               # loads the CSVs into Postgres and runs every query in sql/queries.sql
python analysis.py              # funnel, cohort cuts, chart, prototype data, Tableau extract
python model/train.py           # stall flag vs payer-only baseline
python -m pytest -q
```
