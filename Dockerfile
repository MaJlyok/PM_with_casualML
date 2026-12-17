FROM python:3.10-slim AS app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/casual_ml
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY causal causal
COPY worker worker
COPY ui ui
ENV PYTHONPATH=/opt/casual_ml

FROM apache/airflow:2.10.4-python3.10 AS airflow

USER airflow
RUN pip install --no-cache-dir "pandas>=2.0" "psycopg2-binary>=2.9"
COPY --chown=airflow:root causal /opt/casual_ml/causal
COPY --chown=airflow:root etl/dags /opt/airflow/dags
ENV PYTHONPATH=/opt/casual_ml
