# Public Health Data Engineering Platform

End-to-end local data engineering project for public health analytics. The pipeline simulates a CDC-style disease surveillance and chronic disease indicator feed, then lands data in a bronze/silver/gold data lake, validates quality, transforms with PySpark, and loads a DuckDB star schema for analytics.

The simulator is intentionally deterministic so the project runs without API keys or network access. It mirrors fields commonly found in public datasets from [data.cdc.gov](https://data.cdc.gov) such as geography, report date, age group, sex, condition, case counts, hospitalizations, deaths, and population.

## Architecture

```mermaid
flowchart LR
  A["Batch source<br/>CDC-style historical records"] --> B["Bronze lake<br/>raw Parquet"]
  C["Simulated stream<br/>micro-batch events"] --> B
  B --> D["Great Expectations<br/>bronze checks"]
  D --> E["PySpark ETL<br/>clean, type, dedupe, validate"]
  E --> F["Silver lake<br/>clean events"]
  F --> G["PySpark ELT<br/>daily health metrics"]
  G --> H["Gold lake<br/>analytics Parquet"]
  H --> I["Great Expectations<br/>silver/gold checks"]
  I --> J["DuckDB warehouse<br/>star schema"]
  J --> K["SQL analytics"]
  J --> L["Streamlit dashboard"]
  M["Airflow DAG<br/>retries + failure callback"] --> A
  M --> C
  M --> D
  M --> E
  M --> I
  M --> J
```

## Project Layout

```text
.
├── dags/                         # Airflow DAG
├── dashboard/                    # Streamlit analytics command center
├── docs/                         # Generated project documentation
├── scripts/                      # Utility scripts such as DOCX generation
├── sql/                          # Five analytics questions
├── src/health_pipeline/          # Ingestion, Spark transforms, DQ, warehouse load
├── tests/                        # Unit tests for transformation logic
├── data/lake/                    # Generated bronze/silver/gold Parquet data
├── warehouse/                    # Generated DuckDB file
├── .env.example                  # Local configuration
├── Makefile
├── pyproject.toml
└── requirements.txt
```

## Quick Start

```bash
python -m venv .venv
source .venv/bin/activate
make install
cp .env.example .env
make pipeline
make test
```

Open the dashboard after the pipeline has produced the DuckDB warehouse:

```bash
make dashboard
```

## Pipeline Stages

1. **Data ingestion**
   - `ingest_batch` creates historical public-health-style records.
   - `ingest_stream` simulates streaming events as a micro-batch.
   - Both write raw Parquet into `data/lake/bronze`.

2. **Data storage**
   - Bronze: raw ingested records.
   - Silver: cleaned, typed, deduplicated events.
   - Gold: daily analytical health metrics partitioned by condition.

3. **Transformation**
   - PySpark cleans nulls, duplicates, invalid populations, invalid sex values, and impossible event counts.
   - Business metrics include case rate, hospitalization rate, mortality rate, and case fatality rate.

4. **Orchestration**
   - `dags/health_analytics_pipeline.py` defines an Airflow DAG with retries and a failure callback.
   - The DAG order is ingestion, bronze quality, Spark transform, silver/gold quality, DuckDB load.

5. **Warehouse**
   - DuckDB stores a local star schema:
     - `fact_health_daily`
     - `dim_date`
     - `dim_location`
     - `dim_demographic`
     - `dim_condition`

6. **Data quality**
   - Great Expectations checks validate bronze, silver, and gold stages.
   - The pipeline raises an error if a quality gate fails.

7. **Analytics**
   - SQL files answer:
     - disease trends over time
     - demographic case-rate breakdowns
     - hospital load over time
     - top counties by case rate
     - condition severity by hospitalization and fatality ratios
   - The Streamlit dashboard provides filtered visual exploration on top of the DuckDB star schema.

## Dashboard

Run the dashboard with:

```bash
make dashboard
```

The dashboard reads directly from `warehouse/health_analytics.duckdb` and includes:

- Sidebar filters for report date range, state, condition, age group, and sex.
- KPI cards for cases, hospitalizations, deaths, case rate per 100k, and fact row count.
- Month-over-month condition mix and disease trend visuals.
- State and county case-rate rankings.
- Demographic breakdowns by age group and sex.
- Severity analysis using hospitalization and case fatality ratios.
- Data health views for warehouse table counts and anomaly smoke checks.
- CSV download of up to 5,000 filtered analytical rows.

The dashboard is intentionally warehouse-driven: no Streamlit-specific data files are required. Rerun `make pipeline` to refresh the lake and warehouse, then refresh the dashboard.

## Airflow

Install Airflow in a dedicated Python environment if you want to run the DAG scheduler locally. Airflow usually lags the newest Python releases, so use an Airflow-supported Python version such as 3.10 or 3.11. Point `AIRFLOW__CORE__DAGS_FOLDER` at this project's `dags` directory and ensure `PYTHONPATH` includes `src`.

```bash
export PYTHONPATH="$PWD/src"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
airflow dags list
airflow dags test health_analytics_lakehouse_pipeline 2026-05-31
```

## Design Decisions

- **Local-first execution:** the dataset is simulated from a public health schema so the project is reproducible without credentials, rate limits, or network access.
- **Parquet lake layers:** all persisted lake data is columnar and separated into bronze, silver, and gold paths.
- **Spark for transformations:** cleaning and metric generation are written as DataFrame functions so they are testable and schedulable.
- **DuckDB for warehouse:** DuckDB keeps the project lightweight while still supporting analytical SQL and dimensional modeling.
- **Quality gates:** validation is explicit at each major stage, and failures stop the pipeline.
- **Modular code:** ingestion, transformation, quality, warehouse loading, orchestration, SQL, and dashboard code are separated.
- **Interactive analytics:** Streamlit is used as a thin presentation layer over warehouse SQL, keeping business metrics centralized in the pipeline and warehouse tables.

## Generated Deliverables

After a successful pipeline run, the key generated artifacts are:

- `data/lake/bronze/batch_health_events`
- `data/lake/bronze/stream_health_events`
- `data/lake/silver/health_events_clean`
- `data/lake/gold/daily_health_metrics`
- `warehouse/health_analytics.duckdb`
- `docs/Public_Health_Data_Engineering_Project.docx`

## Example Warehouse Query

```bash
duckdb warehouse/health_analytics.duckdb < sql/05_condition_severity.sql
```

## Public Dataset Extension

To replace the simulator with a live CDC source, add a downloader in `src/health_pipeline/ingestion.py` that writes the raw response to the same bronze schema. Good candidates from `data.cdc.gov` include chronic disease indicators, respiratory disease surveillance, hospital capacity, or county-level health outcome datasets.
