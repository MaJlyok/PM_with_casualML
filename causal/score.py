"""Инференс сохранённой LinearDML: эффект этапа в часах на текущей витрине."""
import numpy as np
import pandas as pd


def features(mart: pd.DataFrame, classes: list[str]) -> np.ndarray:
    index = {label: i for i, label in enumerate(classes)}
    fallback = index.get("UNKNOWN", 0)
    group = mart["assignment_group"].fillna("UNKNOWN").map(lambda name: index.get(name, fallback))
    return np.column_stack(
        [
            mart["n_steps"].to_numpy(int),
            mart["month"].to_numpy(int),
            group.to_numpy(int),
        ]
    )


def effect_hours(bundle: dict, mart: pd.DataFrame) -> tuple[float, float, float]:
    if mart.empty:
        raise RuntimeError("Витрина пуста. Дождитесь, пока Airflow загрузит инциденты.")
    x = features(mart, bundle["encoder_classes"])
    estimator = bundle["estimator"]
    low, high = estimator.ate_interval(x, alpha=0.05)
    return _scalar(estimator.ate(x)), _scalar(low), _scalar(high)


def _scalar(value) -> float:
    return float(np.asarray(value, dtype=float).reshape(-1)[0])
