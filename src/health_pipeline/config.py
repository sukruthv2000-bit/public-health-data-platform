from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class Settings:
    project_root: Path
    data_lake_path: Path
    warehouse_path: Path
    stream_event_count: int
    alert_email: str

    @property
    def bronze_path(self) -> Path:
        return self.data_lake_path / "bronze"

    @property
    def silver_path(self) -> Path:
        return self.data_lake_path / "silver"

    @property
    def gold_path(self) -> Path:
        return self.data_lake_path / "gold"


def get_settings() -> Settings:
    default_root = Path(__file__).resolve().parents[2]
    project_root = Path(os.getenv("PROJECT_ROOT", default_root)).resolve()
    data_lake_path = Path(
        os.getenv("DATA_LAKE_PATH", project_root / "data" / "lake")
    ).resolve()
    warehouse_path = Path(
        os.getenv("WAREHOUSE_PATH", project_root / "warehouse" / "health_analytics.duckdb")
    ).resolve()
    return Settings(
        project_root=project_root,
        data_lake_path=data_lake_path,
        warehouse_path=warehouse_path,
        stream_event_count=int(os.getenv("STREAM_EVENT_COUNT", "250")),
        alert_email=os.getenv("ALERT_EMAIL", "data-team@example.com"),
    )


def ensure_directories(settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    for path in [
        settings.bronze_path,
        settings.silver_path,
        settings.gold_path,
        settings.warehouse_path.parent,
    ]:
        path.mkdir(parents=True, exist_ok=True)
