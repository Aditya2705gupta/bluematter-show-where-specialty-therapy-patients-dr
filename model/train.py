"""Logistic flag for patients likely to stall before first fill (SYNTHETIC data).
Uses only what the hub knows on the day of enrolment. Baseline: the same regression on payer type only.
Both flag the top 30% of patients by score (the hub's assumed outreach capacity), so they are compared at equal effort.
Writes model/metrics.json."""
import json
import sys
from pathlib import Path

import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).parent.parent
CAPACITY = 0.30  # assumption: the hub can call ahead on 30% of new enrolments
FEATURES = ["payer_type", "referral_channel", "prescriber_setting", "age_band", "copay_assist"]


def recall_at(y: pd.Series, flagged: pd.Series) -> float:
    """Share of eventual drop-outs that were flagged."""
    return float((flagged & y).sum() / y.sum())


def main() -> dict:
    p = pd.read_csv(ROOT / "data" / "patients.csv")
    X = pd.get_dummies(p[FEATURES].astype(str), drop_first=True).astype(int)
    y = p["outcome"] == "lost"
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.3, random_state=42, stratify=y)

    payer_cols = [c for c in X if c.startswith("payer_type")]
    base = LogisticRegression(max_iter=1000).fit(Xtr[payer_cols], ytr)
    model = LogisticRegression(max_iter=1000).fit(Xtr, ytr)
    base_score = pd.Series(base.predict_proba(Xte[payer_cols])[:, 1], index=Xte.index)
    score = pd.Series(model.predict_proba(Xte)[:, 1], index=Xte.index)

    k = round(CAPACITY * len(yte))
    base_flag = base_score.rank(ascending=False, method="first") <= k  # ties broken by row order
    model_flag = score.rank(ascending=False, method="first") <= k

    metrics = {
        "test_patients": len(yte), "test_dropouts": int(yte.sum()), "flagged": k,
        "flagged_pct": round(100 * k / len(yte), 1),
        "baseline_recall_pct": round(100 * recall_at(yte, base_flag), 1),
        "model_recall_pct": round(100 * recall_at(yte, model_flag), 1),
        "baseline_precision_pct": round(100 * yte[base_flag].mean(), 1),
        "model_precision_pct": round(100 * yte[model_flag].mean(), 1),
        "overall_dropout_pct": round(100 * yte.mean(), 1),
        "baseline_auc": round(roc_auc_score(yte, base_score), 3),
        "model_auc": round(roc_auc_score(yte, score), 3),
        "odds_ratios": {c: round(float(v), 2) for c, v in
                        sorted(zip(X.columns, pd.Series(model.coef_[0]).apply(lambda b: 2.718281828 ** b)),
                               key=lambda t: -t[1])},
    }
    (ROOT / "model" / "metrics.json").write_text(json.dumps(metrics, indent=2))
    return metrics


if __name__ == "__main__":
    json.dump(main(), sys.stdout, indent=2)
