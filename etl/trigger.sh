#!/bin/bash
set -e
for _ in $(seq 1 60); do
  if airflow dags list; then
    break
  fi
  sleep 5
done
airflow dags unpause build_mart
airflow dags trigger build_mart
