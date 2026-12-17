"""Читает гипотезу из RabbitMQ, считает эффект сохранённой моделью и пишет результат в Postgres."""
import json
import os
import time
from pathlib import Path

import joblib
import pandas as pd
import pika
from sqlalchemy import create_engine, text

from causal.score import effect_hours

QUEUE = "hypothesis"
ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS = Path(os.getenv("ARTIFACTS_DIR", ROOT / "artifacts"))


def engine():
    return create_engine(os.environ["POSTGRES_DSN"])


def save(db, activity: str, effect=None, low=None, high=None, supported=None, latency_ms=None, error=None) -> None:
    with db.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO estimates (activity, effect_hours, ci_low, ci_high, supported, latency_ms, error)
                VALUES (:activity, :effect, :low, :high, :supported, :latency_ms, :error)
                """
            ),
            {
                "activity": activity,
                "effect": effect,
                "low": low,
                "high": high,
                "supported": supported,
                "latency_ms": latency_ms,
                "error": error,
            },
        )


def evaluate(db, activity: str) -> None:
    started = time.perf_counter()
    try:
        with db.connect() as conn:
            card = conn.execute(text("SELECT model, supported FROM models WHERE activity = :activity"), {"activity": activity}).mappings().first()
            mart = pd.read_sql(text("SELECT duration_hours, month, n_steps, assignment_group FROM incidents"), conn)
        if card is None:
            raise RuntimeError(f"Нет обученной модели для этапа {activity}. Сначала выполните python -m causal.train")
        bundle = joblib.load(ARTIFACTS / card["model"])
        effect, low, high = effect_hours(bundle, mart)
        save(
            db,
            activity,
            round(effect, 2),
            round(low, 2),
            round(high, 2),
            bool(card["supported"]),
            int((time.perf_counter() - started) * 1000),
        )
    except Exception as exc:
        save(db, activity, latency_ms=int((time.perf_counter() - started) * 1000), error=f"{type(exc).__name__}: {exc}")


def main() -> None:
    db = engine()
    params = pika.URLParameters(os.environ["RABBIT_URL"])
    params.heartbeat = 600
    connection = pika.BlockingConnection(params)
    channel = connection.channel()
    channel.queue_declare(queue=QUEUE, durable=True)

    def callback(ch, method, properties, body):
        payload = json.loads(body)
        evaluate(db, payload.get("activity", ""))
        ch.basic_ack(delivery_tag=method.delivery_tag)

    channel.basic_qos(prefetch_count=1)
    channel.basic_consume(queue=QUEUE, on_message_callback=callback)
    channel.start_consuming()


if __name__ == "__main__":
    main()
