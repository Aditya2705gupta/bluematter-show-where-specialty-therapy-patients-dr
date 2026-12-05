"""Funnel and cohort analysis in pandas (SYNTHETIC data). Writes the numbers every other file quotes:
report/results.json, report/funnel.png, app/data.json (the prototype's data) and tableau/patient_funnel.csv.
Run after generate_dataset.py."""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from generate_dataset import STAGES  # noqa: E402

ROOT = Path(__file__).parent
PA_LIFT_POINTS = 10  # scenario: prior-auth approval improves by 10 percentage points
REVENUE_PER_START = 50_000  # ASSUMPTION, USD first-year net revenue per patient who starts therapy; not a real figure


def read(data: Path = ROOT / "data") -> tuple[pd.DataFrame, pd.DataFrame]:
    p = pd.read_csv(data / "patients.csv", parse_dates=["enrolled_date", "closed_date"])
    e = pd.read_csv(data / "stage_events.csv", parse_dates=["event_date"])
    return p, e


def funnel(p: pd.DataFrame, e: pd.DataFrame) -> pd.DataFrame:
    """One row per stage: patients reaching it, conversion, patients lost there and median days.
    'lost_here' = patients whose last stage was this one and whose case closed without a fill."""
    reached = [(p["last_stage"] >= n).sum() for n in range(1, 6)]
    e = e.sort_values(["patient_id", "stage_order"])
    e["days_in_stage"] = (e.groupby("patient_id")["event_date"].shift(-1) - e["event_date"]).dt.days
    last = e.drop_duplicates("patient_id", keep="last").merge(p[["patient_id", "outcome", "closed_date"]])
    lost = last[last["outcome"] == "lost"]
    lost = lost.assign(days_stalled=(lost["closed_date"] - lost["event_date"]).dt.days)
    rows = []
    for n, stage in enumerate(STAGES, 1):
        rows.append({
            "stage_order": n, "stage": stage, "patients": int(reached[n - 1]),
            "pct_of_enrolled": round(100 * reached[n - 1] / reached[0], 1) if reached[0] else 0.0,
            "pct_from_previous": round(100 * reached[n - 1] / reached[n - 2], 1) if n > 1 and reached[n - 2] else None,
            "lost_here": int((lost["stage_order"] == n).sum()),
            "median_days_to_next": e.loc[e["stage_order"] == n, "days_in_stage"].median(),
            "median_days_stalled": lost.loc[lost["stage_order"] == n, "days_stalled"].median(),
        })
    return pd.DataFrame(rows)


def worst_stage(f: pd.DataFrame) -> dict | None:
    """The stage that loses the most enrolled patients, or None when nobody is lost."""
    if f["lost_here"].sum() == 0:
        return None
    w = f.loc[f["lost_here"].idxmax()]
    return {"stage_order": int(w.stage_order), "stage": w.stage, "next_stage": STAGES[int(w.stage_order)],
            "lost": int(w.lost_here), "pct_of_enrolled_lost": round(100 * w.lost_here / f.patients.iloc[0], 1),
            "median_days_stalled": float(w.median_days_stalled)}


def recovered(f: pd.DataFrame, stage_order: int, lift_points: float) -> float:
    """Extra first fills if conversion out of `stage_order` rises by `lift_points`, keeping later conversion as is."""
    at = f.patients.iloc[stage_order - 1]
    downstream = f.patients.iloc[4] / f.patients.iloc[stage_order] if f.patients.iloc[stage_order] else 0
    return at * lift_points / 100 * downstream


def main() -> dict:
    p, e = read()
    f = funnel(p, e)
    w = worst_stage(f)
    extra = recovered(f, w["stage_order"], PA_LIFT_POINTS)

    payer = []
    for name, g in p.groupby("payer_type"):
        fg, wg = funnel(g, e[e.patient_id.isin(g.patient_id)]), None
        wg = worst_stage(fg)
        payer.append({"payer_type": name, "enrolled": len(g), "fill_rate_pct": round(100 * (g.outcome == "filled").mean(), 1),
                      "pa_approval_pct": fg.pct_from_previous.iloc[3], "worst_stage": wg["stage"],
                      "pct_lost_at_worst": wg["pct_of_enrolled_lost"], "median_days_stalled": wg["median_days_stalled"]})
    channel = (p.assign(filled=p.outcome == "filled", days=(p.closed_date - p.enrolled_date).dt.days)
               .groupby(["referral_channel", "prescriber_setting"])
               .apply(lambda g: pd.Series({"enrolled": len(g), "fill_rate_pct": round(100 * g.filled.mean(), 1),
                                           "lost_before_bv_pct": round(100 * (g.last_stage == 1).mean(), 1),
                                           "median_days_to_fill": g.loc[g.filled, "days"].median()}), include_groups=False)
               .reset_index())

    results = {
        "enrolled": len(p), "filled": int((p.outcome == "filled").sum()),
        "fill_rate_pct": round(100 * (p.outcome == "filled").mean(), 1),
        "median_days_to_fill": float((p.closed_date - p.enrolled_date).dt.days[p.outcome == "filled"].median()),
        "worst": w, "funnel": f.astype(object).where(f.notna(), None).to_dict("records"),
        "by_payer": payer, "by_channel": channel.to_dict("records"),
        "pa_lift_points": PA_LIFT_POINTS, "patients_recovered": round(extra),
        "revenue_per_start_assumed": REVENUE_PER_START, "revenue_recovered": round(extra) * REVENUE_PER_START,
    }
    (ROOT / "report" / "results.json").write_text(json.dumps(results, indent=2, default=float))

    # Prototype data: one compact row per patient, so the page can recompute the funnel for any filter.
    e2 = e.sort_values(["patient_id", "stage_order"]).copy()
    e2["d"] = (e2.groupby("patient_id")["event_date"].shift(-1) - e2["event_date"]).dt.days
    dwell = e2.dropna(subset=["d"]).groupby("patient_id")["d"].apply(lambda s: [int(x) for x in s])
    last_date = e2.groupby("patient_id")["event_date"].max()
    rows = [[r.payer_type, r.referral_channel, r.prescriber_setting, int(r.last_stage), dwell.get(r.patient_id, []),
             int((r.closed_date - last_date[r.patient_id]).days) if r.outcome == "lost" else None]
            for r in p.itertuples()]
    (ROOT / "app" / "data.json").write_text(json.dumps({"stages": STAGES, "patients": rows}, separators=(",", ":")))

    # Tableau extract: one row per patient per stage reached, with the dimensions to filter on.
    (e.merge(p[["patient_id", "payer_type", "referral_channel", "prescriber_setting", "outcome", "exit_reason", "last_stage"]])
     .to_csv(ROOT / "tableau" / "patient_funnel.csv", index=False))

    # Static chart for README and report: patients reaching each stage, worst drop highlighted.
    fig, ax = plt.subplots(figsize=(7.5, 3.2), dpi=150)
    colors = ["#9aa4b1"] * 5
    colors[w["stage_order"]] = "#c2410c"
    bars = ax.barh(f.stage[::-1], f.patients[::-1], color=colors[::-1], height=0.6)
    for b, (n, pct) in zip(bars, zip(f.patients[::-1], f.pct_of_enrolled[::-1])):
        ax.text(b.get_width() + 20, b.get_y() + b.get_height() / 2, f"{n:,} ({pct:.0f}%)", va="center", fontsize=8, color="#333")
    ax.set_xlim(0, f.patients.max() * 1.18)
    ax.set_xlabel("Patients (synthetic, enrolled Jan–Aug 2026)", fontsize=8)
    ax.set_title(f"Biggest drop: {w['lost']} patients lost between {w['stage'].lower()} and {w['next_stage'].lower()}", fontsize=10, loc="left")
    ax.tick_params(labelsize=8)
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(ROOT / "report" / "funnel.png")
    return results


if __name__ == "__main__":
    r = main()
    print(json.dumps({k: r[k] for k in ["enrolled", "filled", "fill_rate_pct", "median_days_to_fill", "worst",
                                        "patients_recovered", "revenue_recovered"]}, indent=2))
    for row in r["funnel"]:
        print(row)
    for row in r["by_payer"]:
        print(row)
    for row in r["by_channel"]:
        print(row)
