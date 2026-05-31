from __future__ import annotations

from pathlib import Path

from pyspark.sql import DataFrame, functions as F

from health_pipeline.config import Settings, ensure_directories, get_settings
from health_pipeline.schemas import RAW_HEALTH_SCHEMA
from health_pipeline.spark import get_spark


VALID_SEXES = ["Female", "Male", "Unknown", "Not reported"]


def clean_health_events(raw_df: DataFrame) -> DataFrame:
    typed = raw_df.select(
        F.col("event_id").cast("string"),
        F.to_timestamp("event_timestamp").alias("event_timestamp"),
        F.to_date("report_date").alias("report_date"),
        F.upper(F.trim("state")).alias("state"),
        F.initcap(F.trim("county")).alias("county"),
        F.trim("age_group").alias("age_group"),
        F.when(F.col("sex").isin(VALID_SEXES), F.col("sex")).otherwise("Unknown").alias("sex"),
        F.trim("condition").alias("condition"),
        F.col("case_count").cast("int"),
        F.col("hospitalizations").cast("int"),
        F.col("deaths").cast("int"),
        F.col("population").cast("int"),
        F.col("source").cast("string"),
        F.col("ingestion_mode").cast("string"),
        F.to_timestamp("ingested_at").alias("ingested_at"),
    )

    cleaned = (
        typed.dropDuplicates(["event_id"])
        .filter(F.col("event_id").isNotNull())
        .filter(F.col("report_date").isNotNull())
        .filter(F.col("state").rlike("^[A-Z]{2}$"))
        .filter(F.col("population") > 0)
        .fillna({"case_count": 0, "hospitalizations": 0, "deaths": 0, "sex": "Unknown"})
        .withColumn("case_count", F.greatest(F.col("case_count"), F.lit(0)))
        .withColumn("hospitalizations", F.greatest(F.least(F.col("hospitalizations"), F.col("case_count")), F.lit(0)))
        .withColumn("deaths", F.greatest(F.least(F.col("deaths"), F.col("hospitalizations")), F.lit(0)))
    )
    return cleaned


def build_daily_health_metrics(silver_df: DataFrame) -> DataFrame:
    grouped = silver_df.groupBy(
        "report_date", "state", "county", "age_group", "sex", "condition"
    ).agg(
        F.sum("case_count").cast("int").alias("case_count"),
        F.sum("hospitalizations").cast("int").alias("hospitalizations"),
        F.sum("deaths").cast("int").alias("deaths"),
        F.max("population").cast("int").alias("population"),
    )
    return (
        grouped.withColumn("case_rate_per_100k", F.round(F.col("case_count") / F.col("population") * 100000, 4))
        .withColumn(
            "hospitalization_rate_per_100k",
            F.round(F.col("hospitalizations") / F.col("population") * 100000, 4),
        )
        .withColumn("mortality_rate_per_100k", F.round(F.col("deaths") / F.col("population") * 100000, 4))
        .withColumn(
            "case_fatality_rate",
            F.when(F.col("case_count") == 0, F.lit(0.0)).otherwise(F.round(F.col("deaths") / F.col("case_count"), 6)),
        )
    )


def transform(settings: Settings | None = None) -> dict[str, str]:
    settings = settings or get_settings()
    ensure_directories(settings)
    spark = get_spark("health-transform")
    raw_paths = [
        str(settings.bronze_path / "batch_health_events"),
        str(settings.bronze_path / "stream_health_events"),
    ]
    raw_df = spark.read.schema(RAW_HEALTH_SCHEMA).parquet(*raw_paths)
    silver_df = clean_health_events(raw_df)
    gold_df = build_daily_health_metrics(silver_df)

    silver_target = settings.silver_path / "health_events_clean"
    gold_target = settings.gold_path / "daily_health_metrics"
    silver_df.write.mode("overwrite").parquet(str(silver_target))
    gold_df.write.mode("overwrite").partitionBy("condition").parquet(str(gold_target))
    return {"silver": str(silver_target), "gold": str(gold_target)}


if __name__ == "__main__":
    print(transform())
