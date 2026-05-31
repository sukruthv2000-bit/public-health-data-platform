from __future__ import annotations

from health_pipeline.ingestion import ingest_all
from health_pipeline.quality import run_quality_checks, validate_bronze
from health_pipeline.transform import transform
from health_pipeline.warehouse import load_warehouse


def run_pipeline() -> dict[str, object]:
    ingested = ingest_all()
    bronze_quality = validate_bronze()
    transformed = transform()
    remaining_quality = run_quality_checks()
    warehouse = load_warehouse()
    return {
        "ingested": ingested,
        "bronze_quality": bronze_quality,
        "transformed": transformed,
        "quality": remaining_quality,
        "warehouse": warehouse,
    }


if __name__ == "__main__":
    print(run_pipeline())
