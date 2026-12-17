"""Форма гипотезы и история оценок."""
import json
import os

import pandas as pd
import pika
import streamlit as st
from sqlalchemy import create_engine, text

QUEUE = "hypothesis"

st.set_page_config(page_title="Оценка причины", layout="wide")
st.title("На сколько часов этап удлиняет инцидент")


@st.cache_resource
def db():
    return create_engine(os.environ["POSTGRES_DSN"])


def models() -> pd.DataFrame:
    with db().connect() as conn:
        return pd.read_sql(text("SELECT activity, share, effect_hours, ci_low, ci_high, placebo_effect_hours, supported FROM models ORDER BY share DESC"), conn)


def estimates() -> pd.DataFrame:
    with db().connect() as conn:
        return pd.read_sql(text("SELECT created_at, activity, effect_hours, ci_low, ci_high, supported, latency_ms, error FROM estimates ORDER BY id DESC LIMIT 50"), conn)


def publish(activity: str) -> None:
    params = pika.URLParameters(os.environ["RABBIT_URL"])
    connection = pika.BlockingConnection(params)
    channel = connection.channel()
    channel.queue_declare(queue=QUEUE, durable=True)
    channel.basic_publish(exchange="", routing_key=QUEUE, body=json.dumps({"activity": activity}))
    connection.close()


cards = models()
if cards.empty:
    st.info("Обученных этапов пока нет. Один раз выполните python -m causal.train и дождитесь Airflow.")
else:
    activity = st.selectbox("Этап", cards["activity"])
    row = cards[cards["activity"] == activity].iloc[0]
    st.write(
        f"При обучении: {row['effect_hours']} ч, интервал {row['ci_low']}..{row['ci_high']}, "
        f"случайный фактор {row['placebo_effect_hours']} ч, подтверждено: {bool(row['supported'])}."
    )
    if st.button("Проверить гипотезу", type="primary"):
        publish(activity)
        st.success("Гипотеза отправлена. Обновите страницу через несколько секунд, результат появится в истории.")

st.subheader("История оценок")
history = estimates()
if history.empty:
    st.caption("Запросов ещё не было")
else:
    st.dataframe(history, width="stretch")
