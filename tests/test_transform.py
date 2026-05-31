from __future__ import annotations

from datetime import date, datetime

from health_pipeline.spark import get_spark
from health_pipeline.transform import build_daily_health_metrics, clean_health_events


def test_clean_health_events_removes_duplicates_and_invalid_rows():
    spark = get_spark("test-clean-health-events")
    rows = [
        {
            "event_id": "1",
            "event_timestamp": datetime(2026, 1, 1, 1),
            "report_date": date(2026, 1, 1),
            "state": "ca",
            "county": "los angeles",
            "age_group": "65+",
            "sex": "Female",
            "condition": "COVID-19",
            "case_count": None,
            "hospitalizations": 5,
            "deaths": 2,
            "population": 100000,
            "source": "test",
            "ingestion_mode": "batch",
            "ingested_at": datetime(2026, 1, 1, 2),
        },
        {
            "event_id": "1",
            "event_timestamp": datetime(2026, 1, 1, 1),
            "report_date": date(2026, 1, 1),
            "state": "ca",
            "county": "los angeles",
            "age_group": "65+",
            "sex": "Female",
            "condition": "COVID-19",
            "case_count": 10,
            "hospitalizations": 3,
            "deaths": 1,
            "population": 100000,
            "source": "test",
            "ingestion_mode": "batch",
            "ingested_at": datetime(2026, 1, 1, 2),
        },
        {
            "event_id": "2",
            "event_timestamp": datetime(2026, 1, 1, 1),
            "report_date": date(2026, 1, 1),
            "state": "ny",
            "county": "kings",
            "age_group": "18-44",
            "sex": "Bad value",
            "condition": "Asthma",
            "case_count": 8,
            "hospitalizations": 1,
            "deaths": 0,
            "population": -1,
            "source": "test",
            "ingestion_mode": "stream",
            "ingested_at": datetime(2026, 1, 1, 2),
        },
    ]

    cleaned = clean_health_events(spark.createDataFrame(rows))

    assert cleaned.count() == 1
    row = cleaned.collect()[0].asDict()
    assert row["state"] == "CA"
    assert row["county"] == "Los Angeles"
    assert row["case_count"] == 0
    assert row["hospitalizations"] == 0
    assert row["deaths"] == 0


def test_build_daily_health_metrics_calculates_rates():
    spark = get_spark("test-daily-health-metrics")
    rows = [
        {
            "event_id": "1",
            "report_date": date(2026, 1, 1),
            "state": "CA",
            "county": "Los Angeles",
            "age_group": "65+",
            "sex": "Female",
            "condition": "COVID-19",
            "case_count": 100,
            "hospitalizations": 20,
            "deaths": 5,
            "population": 200000,
        },
        {
            "event_id": "2",
            "report_date": date(2026, 1, 1),
            "state": "CA",
            "county": "Los Angeles",
            "age_group": "65+",
            "sex": "Female",
            "condition": "COVID-19",
            "case_count": 50,
            "hospitalizations": 10,
            "deaths": 1,
            "population": 200000,
        },
    ]

    metrics = build_daily_health_metrics(spark.createDataFrame(rows)).collect()[0].asDict()

    assert metrics["case_count"] == 150
    assert metrics["hospitalizations"] == 30
    assert metrics["deaths"] == 6
    assert metrics["case_rate_per_100k"] == 75.0
    assert metrics["case_fatality_rate"] == 0.04
