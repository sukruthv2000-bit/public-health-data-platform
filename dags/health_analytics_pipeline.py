from __future__ import annotations

import logging
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

from health_pipeline.ingestion import ingest_all
from health_pipeline.quality import run_quality_checks, validate_bronze
from health_pipeline.transform import transform
from health_pipeline.warehouse import load_warehouse


def alert_failure(context: dict) -> None:
    task = context.get("task_instance")
    logging.error("Health analytics pipeline failed in task=%s dag=%s", task.task_id, task.dag_id)


default_args = {
    "owner": "data-engineering",
    "depends_on_past": False,
    "email_on_failure": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "on_failure_callback": alert_failure,
}


with DAG(
    dag_id="health_analytics_lakehouse_pipeline",
    description="CDC-style public health analytics pipeline from ingestion to DuckDB warehouse.",
    start_date=datetime(2026, 1, 1),
    schedule="@daily",
    catchup=False,
    default_args=default_args,
    max_active_runs=1,
    tags=["health", "lakehouse", "duckdb", "quality"],
) as dag:
    ingest = PythonOperator(task_id="ingest_batch_and_stream", python_callable=ingest_all)
    bronze_quality = PythonOperator(task_id="validate_bronze", python_callable=validate_bronze)
    transform_lake = PythonOperator(task_id="transform_silver_gold", python_callable=transform)
    quality = PythonOperator(task_id="validate_silver_gold", python_callable=run_quality_checks)
    warehouse = PythonOperator(task_id="load_duckdb_star_schema", python_callable=load_warehouse)

    ingest >> bronze_quality >> transform_lake >> quality >> warehouse
