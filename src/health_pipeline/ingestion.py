from __future__ import annotations

import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd

from health_pipeline.config import Settings, ensure_directories, get_settings


STATES = {
    "CA": ["Los Angeles", "San Diego", "Alameda", "Sacramento"],
    "NY": ["Kings", "Queens", "Erie", "Albany"],
    "TX": ["Harris", "Dallas", "Travis", "Bexar"],
    "FL": ["Miami-Dade", "Orange", "Duval", "Hillsborough"],
    "IL": ["Cook", "DuPage", "Lake", "Sangamon"],
}
AGE_GROUPS = ["0-17", "18-44", "45-64", "65+"]
SEXES = ["Female", "Male", "Unknown"]
CONDITIONS = ["Influenza-like illness", "Asthma", "Diabetes", "Hypertension", "COVID-19"]
SOURCE = "Simulated CDC-style chronic disease and surveillance feed"
INTEGER_COLUMNS = ["case_count", "hospitalizations", "deaths", "population"]


def _base_population(state: str, county: str, age_group: str) -> int:
    seed = sum(ord(char) for char in f"{state}-{county}-{age_group}")
    return 18_000 + (seed * 137) % 320_000


def _make_record(day: date, ingestion_mode: str, rng: random.Random) -> dict:
    state = rng.choice(list(STATES))
    county = rng.choice(STATES[state])
    age_group = rng.choice(AGE_GROUPS)
    sex = rng.choices(SEXES, weights=[49, 49, 2], k=1)[0]
    condition = rng.choice(CONDITIONS)
    population = _base_population(state, county, age_group)
    seasonal_multiplier = 1.5 if condition in {"Influenza-like illness", "COVID-19"} and day.month in {1, 2, 11, 12} else 1.0
    senior_multiplier = 1.4 if age_group == "65+" and condition in {"Diabetes", "Hypertension", "COVID-19"} else 1.0
    baseline = max(1, int(population / 100_000 * rng.uniform(2.5, 18.0) * seasonal_multiplier * senior_multiplier))
    case_count = max(0, int(rng.gauss(baseline, max(1, baseline * 0.18))))
    hospitalizations = min(case_count, max(0, int(case_count * rng.uniform(0.04, 0.24))))
    deaths = min(hospitalizations, max(0, int(hospitalizations * rng.uniform(0.00, 0.10))))
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    return {
        "event_id": str(uuid4()),
        "event_timestamp": now,
        "report_date": day,
        "state": state,
        "county": county,
        "age_group": age_group,
        "sex": sex,
        "condition": condition,
        "case_count": case_count,
        "hospitalizations": hospitalizations,
        "deaths": deaths,
        "population": population,
        "source": SOURCE,
        "ingestion_mode": ingestion_mode,
        "ingested_at": now,
    }


def generate_health_events(days: int = 120, records_per_day: int = 80, seed: int = 42) -> pd.DataFrame:
    rng = random.Random(seed)
    end_date = date.today()
    records: list[dict] = []
    for offset in range(days):
        day = end_date - timedelta(days=days - offset - 1)
        for _ in range(records_per_day):
            records.append(_make_record(day, "batch", rng))

    df = pd.DataFrame(records)
    if len(df) > 20:
        defects = df.sample(20, random_state=seed).index
        df.loc[defects[:5], "case_count"] = None
        df.loc[defects[5:10], "population"] = -100
        df.loc[defects[10:15], "sex"] = "Not reported"
        df = pd.concat([df, df.iloc[defects[15:20]]], ignore_index=True)
    return df


def _write_bronze_parquet(df: pd.DataFrame, target: Path) -> None:
    for column in INTEGER_COLUMNS:
        df[column] = pd.to_numeric(df[column], errors="coerce").astype("Int32")
    df.to_parquet(
        target,
        index=False,
        engine="pyarrow",
        coerce_timestamps="us",
        allow_truncated_timestamps=True,
    )


def ingest_batch(settings: Settings | None = None) -> Path:
    settings = settings or get_settings()
    ensure_directories(settings)
    target = settings.bronze_path / "batch_health_events"
    df = generate_health_events()
    _write_bronze_parquet(df, target)
    return target


def ingest_stream(settings: Settings | None = None, event_count: int | None = None) -> Path:
    settings = settings or get_settings()
    ensure_directories(settings)
    target = settings.bronze_path / "stream_health_events"
    rng = random.Random(2026)
    today = date.today()
    count = event_count or settings.stream_event_count
    records = [_make_record(today, "stream", rng) for _ in range(count)]
    _write_bronze_parquet(pd.DataFrame(records), target)
    return target


def ingest_all() -> dict[str, str]:
    settings = get_settings()
    return {
        "batch": str(ingest_batch(settings)),
        "stream": str(ingest_stream(settings)),
    }


if __name__ == "__main__":
    print(ingest_all())
