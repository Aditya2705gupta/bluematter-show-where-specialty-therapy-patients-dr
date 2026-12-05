import os
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from analysis import funnel, read, recovered, worst_stage  # noqa: E402
from generate_dataset import generate  # noqa: E402
from helpers import load, queries, run  # noqa: E402

HAS_DB = bool(os.environ.get("DATABASE_URL")) or (Path(__file__).parent.parent / ".env").exists()


def _cohort(last_stages: list[int], outcome: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Hand-built cohort: patient i reaches stages 1..last_stages[i], one stage every 3 days, closed 10 days later."""
    p, e = [], []
    for i, last in enumerate(last_stages, 1):
        start = pd.Timestamp("2026-03-01")
        for n in range(1, last + 1):
            e.append({"patient_id": i, "stage_order": n, "stage": "", "event_date": start + pd.Timedelta(days=3 * (n - 1))})
        out = outcome or ("filled" if last == 5 else "lost")
        p.append({"patient_id": i, "last_stage": last, "outcome": out,
                  "closed_date": start + pd.Timedelta(days=3 * (last - 1) + (0 if out == "filled" else 10))})
    return pd.DataFrame(p), pd.DataFrame(e)


def test_data_reproduces():
    assert generate().read_text() == generate().read_text()


def test_queries_are_named():
    assert 6 <= len(queries()) <= 10


def test_scenario_hand_built_cohort():
    # 10 patients: 1 lost at stage 1, 1 at stage 2, 4 at stage 3 (prior auth), 1 at stage 4, 3 filled.
    f = funnel(*_cohort([1, 2, 3, 3, 3, 3, 4, 5, 5, 5]))
    assert f.patients.tolist() == [10, 9, 8, 4, 3]
    assert f.lost_here.tolist() == [1, 1, 4, 1, 0]
    w = worst_stage(f)
    assert (w["stage_order"], w["lost"], w["pct_of_enrolled_lost"], w["median_days_stalled"]) == (3, 4, 40.0, 10.0)
    assert f.median_days_to_next.iloc[0] == 3
    # +25 points at prior auth: 8 submitted * 0.25 = 2 more approvals, 3 of 4 approved fill -> 1.5 more fills
    assert recovered(f, 3, 25) == pytest.approx(1.5)


def test_scenario_everyone_fills():
    f = funnel(*_cohort([5] * 6))
    assert f.lost_here.sum() == 0 and f.pct_of_enrolled.iloc[-1] == 100.0
    assert worst_stage(f) is None


def test_scenario_fax_referrals_only():
    generate()
    p, e = read()
    fax = p[p.referral_channel == "fax"]
    f, f_all = funnel(fax, e[e.patient_id.isin(fax.patient_id)]), funnel(p, e)
    assert f.patients.iloc[0] == len(fax)
    assert f.pct_from_previous.iloc[1] < f_all.pct_from_previous.iloc[1]  # fax loses more before benefits check
    assert f.patients.is_monotonic_decreasing and f.lost_here.sum() == len(fax) - f.patients.iloc[-1]


def test_headline_is_prior_auth():
    generate()
    w = worst_stage(funnel(*read()))
    assert w["stage"] == "Prior auth submitted" and w["pct_of_enrolled_lost"] > 15


@pytest.mark.skipif(not HAS_DB, reason="needs DATABASE_URL (Neon)")
def test_every_query_runs_on_neon_and_matches_pandas():
    generate()
    load()
    for name in queries():
        assert len(run(name)), f"{name} returned no rows"
    sql = run("funnel_overall")
    f = funnel(*read())
    assert sql.patients.tolist() == f.patients.tolist()
    assert sql.lost_here.tolist() == f.lost_here.tolist()
    top = run("worst_stage").iloc[0]
    w = worst_stage(f)
    assert (int(top.stage_order), float(top.median_days_stalled)) == (w["stage_order"], w["median_days_stalled"])
