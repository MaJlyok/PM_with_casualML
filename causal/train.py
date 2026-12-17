"""Одно обучение LinearDML. Повторно по расписанию не запускается.

Команда из каталога casual_ml:
    python -m causal.train
"""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from dowhy import CausalModel
from econml.dml import LinearDML
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.preprocessing import LabelEncoder

from causal.mart import build_mart, load_events, select_factors

ROOT = Path(__file__).resolve().parent.parent
EVENTS = ROOT / "data" / "Detail_Incident_Activity.csv"
OUT = ROOT / "artifacts"


def _scalar(value) -> float:
    return float(np.asarray(value, dtype=float).reshape(-1)[0])


def _features(mart: pd.DataFrame, encoder: LabelEncoder) -> np.ndarray:
    group = encoder.transform(mart["assignment_group"].fillna("UNKNOWN"))
    return np.column_stack(
        [
            mart["n_steps"].to_numpy(int),
            mart["month"].to_numpy(int),
            group.astype(int),
        ]
    )


def _estimator() -> LinearDML:
    trees = dict(max_iter=40, max_depth=6, learning_rate=0.1, random_state=0, categorical_features=[2])
    return LinearDML(
        model_y=HistGradientBoostingRegressor(**trees),
        model_t=HistGradientBoostingClassifier(**trees),
        discrete_treatment=True,
        cv=2,
        random_state=0,
    )


def _fit_effect(y: np.ndarray, treatment: np.ndarray, x: np.ndarray) -> tuple[LinearDML, float, float, float]:
    estimator = _estimator()
    estimator.fit(y, treatment, X=x)
    low, high = estimator.ate_interval(x, alpha=0.05)
    return estimator, _scalar(estimator.ate(x)), _scalar(low), _scalar(high)


def _slug(activity: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "_" for ch in activity)
    return "_".join(part for part in cleaned.split("_") if part)


def _estimand(frame: pd.DataFrame) -> str:
    model = CausalModel(
        data=frame,
        treatment="treatment",
        outcome="duration_hours",
        common_causes=["n_steps", "month", "group_code"],
    )
    return str(model.identify_effect(proceed_when_unidentifiable=True))


def train(events_path: Path = EVENTS, out_dir: Path = OUT) -> None:
    print(f"Читаю {events_path}")
    events = load_events(events_path)
    mart, flags = build_mart(events)
    factors = select_factors(flags)
    encoder = LabelEncoder().fit(mart["assignment_group"].fillna("UNKNOWN"))
    x = _features(mart, encoder)
    y = mart["duration_hours"].to_numpy(float)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "models").mkdir(exist_ok=True)
    mart.to_csv(out_dir / "mart.csv", index=False)
    print(f"Витрина: {len(mart)} инцидентов -> {out_dir / 'mart.csv'}")

    summary = {"n_incidents": int(len(mart)), "n_events": int(len(events)), "factors": []}
    frame = mart[["duration_hours", "n_steps", "month"]].copy()
    frame["group_code"] = encoder.transform(mart["assignment_group"].fillna("UNKNOWN"))

    for activity, share in factors.items():
        treatment = flags[activity].to_numpy(int)
        print(f"Обучаю {activity}: доля инцидентов {share:.1%}")
        estimator, effect, low, high = _fit_effect(y, treatment, x)
        placebo = np.random.default_rng(0).permutation(treatment)
        _, placebo_effect, _, _ = _fit_effect(y, placebo, x)
        supported = bool(abs(effect) > 2 * abs(placebo_effect) and (low > 0 or high < 0))
        model_path = out_dir / "models" / f"{_slug(activity)}.joblib"
        joblib.dump({"activity": activity, "encoder_classes": encoder.classes_.tolist(), "estimator": estimator}, model_path)
        frame["treatment"] = treatment
        record = {
            "activity": activity,
            "share": round(float(share), 4),
            "effect_hours": round(effect, 2),
            "ci_low": round(low, 2),
            "ci_high": round(high, 2),
            "placebo_effect_hours": round(placebo_effect, 2),
            "supported": supported,
            "model": str(model_path.relative_to(out_dir)),
            "dowhy_estimand": _estimand(frame),
        }
        summary["factors"].append(record)
        (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  эффект {effect:.2f} ч, интервал {low:.2f}..{high:.2f}, случайный фактор {placebo_effect:.2f}, подтверждено {supported}")

    print(f"Готово: {out_dir / 'summary.json'}")


if __name__ == "__main__":
    train()
