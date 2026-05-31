from __future__ import annotations

from pyspark.sql.types import (
    DateType,
    DoubleType,
    IntegerType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)


RAW_HEALTH_SCHEMA = StructType(
    [
        StructField("event_id", StringType(), False),
        StructField("event_timestamp", TimestampType(), True),
        StructField("report_date", DateType(), True),
        StructField("state", StringType(), True),
        StructField("county", StringType(), True),
        StructField("age_group", StringType(), True),
        StructField("sex", StringType(), True),
        StructField("condition", StringType(), True),
        StructField("case_count", IntegerType(), True),
        StructField("hospitalizations", IntegerType(), True),
        StructField("deaths", IntegerType(), True),
        StructField("population", IntegerType(), True),
        StructField("source", StringType(), True),
        StructField("ingestion_mode", StringType(), True),
        StructField("ingested_at", TimestampType(), True),
    ]
)


GOLD_METRICS_SCHEMA = StructType(
    [
        StructField("report_date", DateType(), False),
        StructField("state", StringType(), False),
        StructField("county", StringType(), False),
        StructField("age_group", StringType(), False),
        StructField("sex", StringType(), False),
        StructField("condition", StringType(), False),
        StructField("case_count", IntegerType(), False),
        StructField("hospitalizations", IntegerType(), False),
        StructField("deaths", IntegerType(), False),
        StructField("population", IntegerType(), False),
        StructField("case_rate_per_100k", DoubleType(), False),
        StructField("hospitalization_rate_per_100k", DoubleType(), False),
        StructField("mortality_rate_per_100k", DoubleType(), False),
        StructField("case_fatality_rate", DoubleType(), False),
    ]
)
