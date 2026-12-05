"""SYNTHETIC patient-journey data for one fictional oral oncology therapy. Fixed seed, so it reproduces exactly.

Shaped to public facts in RESEARCH.md:
- Hub services and specialty pharmacy are named Twine data sources: https://www.twineanalytics.com/
- Oncology and rare disease are Blue Matter's focus markets:
  https://www.prnewswire.co.uk/news-releases/blue-matter-further-expands-analytics-team-opens-new-office-in-gurugram-india-302058410.html
All rates and day counts below are illustrative assumptions, not real or company figures.
"""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
DATA = Path(__file__).parent / "data"
STAGES = ["Enrolled at hub", "Benefits verified", "Prior auth submitted", "Prior auth approved", "First fill shipped"]
CUTOFF = date(2026, 11, 30)

# Chance of moving from stage n to n+1, by payer (illustrative).
PASS = {
    "Commercial": [0.95, 0.94, 0.80, 0.86],
    "Medicare": [0.94, 0.93, 0.74, 0.80],
    "Medicaid": [0.88, 0.90, 0.60, 0.93],
}
MEAN_DAYS = [4, 5, 9, 4]  # mean days spent in stage n before moving on
EXIT = [  # why a case closes at each stage (weights)
    {"Patient unreachable": 6, "Missing insurance details": 4},
    {"Missing clinical documents": 6, "Prescriber did not respond": 4},
    {"Prior auth denied": 7, "Appeal not filed": 3},
    {"Out-of-pocket cost too high": 6, "Patient declined therapy": 3, "Switched therapy": 1},
]


def _patient(rng: random.Random, pid: int) -> tuple[list, list]:
    payer = rng.choices(["Commercial", "Medicare", "Medicaid"], [50, 35, 15])[0]
    channel = rng.choices(["e-referral", "fax"], [60, 40])[0]
    setting = rng.choices(["community", "academic"], [65, 35])[0]
    age = "65+" if payer == "Medicare" else rng.choice(["18-44", "45-64"])
    copay = payer == "Commercial" and rng.random() < 0.55
    enrolled = date(2026, 1, 1) + timedelta(days=rng.randrange(243))  # Jan–Aug 2026

    events, day, outcome, reason = [(pid, 1, STAGES[0], enrolled)], enrolled, "filled", ""
    for n in range(4):
        p = PASS[payer][n]
        if n == 0 and channel == "fax":
            p -= 0.05  # fax referrals arrive with missing fields
        if n == 1 and setting == "community":
            p -= 0.04  # smaller practices send clinical documents later
        if n == 3 and payer == "Commercial":
            p += 0.08 if copay else -0.08  # copay assistance covers out-of-pocket cost
        mean = MEAN_DAYS[n] + (3 if n == 0 and channel == "fax" else 0) + (5 if n == 2 and payer == "Medicaid" else 0)
        if rng.random() >= p:
            outcome = "lost"
            reason = rng.choices(list(EXIT[n]), list(EXIT[n].values()))[0]
            closed = day + timedelta(days=int(rng.gammavariate(4, (mean + 14) / 4)) + 1)
            break
        day = day + timedelta(days=int(rng.gammavariate(3, mean / 3)) + 1)
        events.append((pid, n + 2, STAGES[n + 1], day))
    else:
        closed = day
    patient = [pid, enrolled, payer, channel, setting, age, int(copay), len(events), outcome, reason, min(closed, CUTOFF)]
    return patient, events


def generate(rows: int = 2400, seed: int = SEED, out: Path = DATA) -> Path:
    rng = random.Random(seed)
    out.mkdir(exist_ok=True)
    patients, events = zip(*(_patient(rng, i) for i in range(1, rows + 1)))
    with (out / "patients.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["patient_id", "enrolled_date", "payer_type", "referral_channel", "prescriber_setting",
                    "age_band", "copay_assist", "last_stage", "outcome", "exit_reason", "closed_date"])
        w.writerows(patients)
    with (out / "stage_events.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["patient_id", "stage_order", "stage", "event_date"])
        w.writerows(e for p in events for e in p)
    return out / "patients.csv"


if __name__ == "__main__":
    print(f"wrote {generate()}")
