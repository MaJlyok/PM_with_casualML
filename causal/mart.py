"""Одна строка на инцидент из журнала шагов Detail Incident Activity."""
from pathlib import Path

import pandas as pd

COLUMNS = {
    "incident": "Incident ID",
    "time": "DateStamp",
    "number": "IncidentActivity_Number",
    "activity": "IncidentActivity_Type",
    "group": "Assignment Group",
}


def load_events(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, sep=";", dtype=str, usecols=list(COLUMNS.values()))
    df["timestamp"] = pd.to_datetime(df[COLUMNS["time"]], format="%d-%m-%Y %H:%M:%S", errors="coerce")
    df = df.dropna(subset=[COLUMNS["incident"], "timestamp", COLUMNS["activity"]])
    return df.sort_values(
        [COLUMNS["incident"], "timestamp", COLUMNS["number"]],
        kind="mergesort",
    )


def build_mart(events: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Возвращает витрину и таблицу флагов этапов (инцидент x этап, 0/1)."""
    incident = COLUMNS["incident"]
    grouped = events.groupby(incident, sort=False)
    duration = (grouped["timestamp"].max() - grouped["timestamp"].min()).dt.total_seconds() / 3600
    mart = pd.DataFrame(
        {
            "duration_hours": duration,
            "month": grouped["timestamp"].min().dt.month.astype(int),
            "n_steps": grouped.size().astype(int),
            "assignment_group": grouped[COLUMNS["group"]].last().fillna("UNKNOWN"),
        }
    )
    mart.index.name = "incident_id"
    flags = (
        events.groupby([incident, COLUMNS["activity"]], sort=False)
        .size()
        .unstack(fill_value=0)
        .gt(0)
        .astype(int)
        .reindex(mart.index, fill_value=0)
    )
    return mart.reset_index(), flags


def select_factors(flags: pd.DataFrame, low: float = 0.10, high: float = 0.70, limit: int = 5) -> pd.Series:
    """До пяти этапов, которые есть у 10–70 % инцидентов. Сначала самые частые."""
    share = flags.mean(axis=0)
    chosen = share[(share >= low) & (share <= high)].sort_values(ascending=False).head(limit)
    if chosen.empty:
        raise SystemExit(
            "Нет этапа с долей инцидентов от 10 % до 70 %. Доли:\n"
            + share.sort_values(ascending=False).round(3).to_string()
        )
    return chosen
