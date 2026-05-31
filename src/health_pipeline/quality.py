from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from great_expectations.dataset import PandasDataset

from health_pipeline.config import Settings, get_settings


@dataclass(frozen=True)
class QualityResult:
    stage: str
    success: bool
    checked_rows: int
    failed_expectations: list[str]


class HealthDataset(PandasDataset):
    pass


def _load_parquet(path: Path) -> pd.DataFrame:
    return pd.read_parquet(path)


def _result(stage: str, dataset: HealthDataset, validation: dict) -> QualityResult:
    failures = [
        item["expectation_config"]["expectation_type"]
        for item in validation["results"]
        if not item["success"]
    ]
    return QualityResult(stage, validation["success"], len(dataset), failures)


def validate_bronze(settings: Settings | None = None) -> QualityResult:
    settings = settings or get_settings()
    df = pd.concat(
        [
            _load_parquet(settings.bronze_path / "batch_health_events"),
            _load_parquet(settings.bronze_path / "stream_health_events"),
        ],
        ignore_index=True,
    )
    dataset = HealthDataset(df)
    dataset.expect_column_values_to_not_be_null("event_id")
    dataset.expect_column_values_to_not_be_null("report_date")
    dataset.expect_column_values_to_be_in_set("ingestion_mode", ["batch", "stream"])
    validation = dataset.validate(result_format="SUMMARY")
    return _result("bronze", dataset, validation)


def validate_silver(settings: Settings | None = None) -> QualityResult:
    settings = settings or get_settings()
    dataset = HealthDataset(_load_parquet(settings.silver_path / "health_events_clean"))
    dataset.expect_column_values_to_be_unique("event_id")
    dataset.expect_column_values_to_not_be_null("report_date")
    dataset.expect_column_values_to_be_between("case_count", min_value=0)
    dataset.expect_column_values_to_be_between("population", min_value=1)
    dataset.expect_column_values_to_be_in_set("sex", ["Female", "Male", "Unknown", "Not reported"])
    validation = dataset.validate(result_format="SUMMARY")
    return _result("silver", dataset, validation)


def validate_gold(settings: Settings | None = None) -> QualityResult:
    settings = settings or get_settings()
    dataset = HealthDataset(_load_parquet(settings.gold_path / "daily_health_metrics"))
    dataset.expect_column_values_to_not_be_null("report_date")
    dataset.expect_column_values_to_be_between("case_rate_per_100k", min_value=0)
    dataset.expect_column_values_to_be_between("case_fatality_rate", min_value=0, max_value=1)
    dataset.expect_compound_columns_to_be_unique(
        ["report_date", "state", "county", "age_group", "sex", "condition"]
    )
    validation = dataset.validate(result_format="SUMMARY")
    return _result("gold", dataset, validation)


def run_quality_checks() -> list[QualityResult]:
    results = [validate_bronze(), validate_silver(), validate_gold()]
    failed = [result for result in results if not result.success]
    if failed:
        detail = {result.stage: result.failed_expectations for result in failed}
        raise ValueError(f"Data quality checks failed: {detail}")
    return results


if __name__ == "__main__":
    for check in run_quality_checks():
        print(check)
