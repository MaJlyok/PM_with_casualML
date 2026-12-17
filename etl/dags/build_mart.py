"""Раз в сутки загружает витрину инцидентов и карточки уже обученных моделей. Модель не учит."""
import json
import os
from datetime import datetime
from pathlib import Path

import pandas as pd
from airflow import DAG
from airflow.operators.python import PythonOperator
from sqlalchemy import create_engine

from causal.mart import build_mart, load_events

ROOT = Path("/opt/casual_ml")


def load() -> None:
    events = load_events(ROOT / "data" / "Detail_Incident_Activity.csv")
    mart, _ = build_mart(events)
    db = create_engine(os.environ["POSTGRES_DSN"])
    mart.to_sql("incidents", db, if_exists="replace", index=False)
    summary_path = ROOT / "artifacts" / "summary.json"
    if not summary_path.exists():
        print("summary.json нет: карточки моделей появятся после python -m causal.train")
        return
    factors = pd.DataFrame(json.loads(summary_path.read_text(encoding="utf-8"))["factors"])
    keep = ["activity", "share", "effect_hours", "ci_low", "ci_high", "placebo_effect_hours", "supported", "model"]
    factors[keep].to_sql("models", db, if_exists="replace", index=False)
    print(f"Инцидентов: {len(mart)}, моделей: {len(factors)}")


with DAG(
    dag_id="build_mart",
    start_date=datetime(2024, 1, 1),
    schedule="@daily",
    catchup=False,
) as dag:
    PythonOperator(task_id="load_incidents", python_callable=load)
