from __future__ import annotations

import duckdb

from health_pipeline.config import Settings, ensure_directories, get_settings


def load_warehouse(settings: Settings | None = None) -> str:
    settings = settings or get_settings()
    ensure_directories(settings)
    gold_path = settings.gold_path / "daily_health_metrics"
    con = duckdb.connect(str(settings.warehouse_path))
    con.execute(
        f"""
        CREATE OR REPLACE TABLE stg_daily_health_metrics AS
        SELECT * FROM read_parquet('{gold_path}/**/*.parquet', union_by_name = true);
        """
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE dim_date AS
        SELECT DISTINCT
          report_date AS date_key,
          EXTRACT(year FROM report_date)::INTEGER AS year,
          EXTRACT(month FROM report_date)::INTEGER AS month,
          EXTRACT(quarter FROM report_date)::INTEGER AS quarter,
          STRFTIME(report_date, '%Y-%m') AS year_month
        FROM stg_daily_health_metrics;
        """
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE dim_location AS
        SELECT
          ROW_NUMBER() OVER (ORDER BY state, county) AS location_key,
          state,
          county
        FROM (SELECT DISTINCT state, county FROM stg_daily_health_metrics);
        """
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE dim_demographic AS
        SELECT
          ROW_NUMBER() OVER (ORDER BY age_group, sex) AS demographic_key,
          age_group,
          sex
        FROM (SELECT DISTINCT age_group, sex FROM stg_daily_health_metrics);
        """
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE dim_condition AS
        SELECT
          ROW_NUMBER() OVER (ORDER BY condition) AS condition_key,
          condition
        FROM (SELECT DISTINCT condition FROM stg_daily_health_metrics);
        """
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE fact_health_daily AS
        SELECT
          d.date_key,
          l.location_key,
          demo.demographic_key,
          c.condition_key,
          m.case_count,
          m.hospitalizations,
          m.deaths,
          m.population,
          m.case_rate_per_100k,
          m.hospitalization_rate_per_100k,
          m.mortality_rate_per_100k,
          m.case_fatality_rate
        FROM stg_daily_health_metrics m
        JOIN dim_date d ON m.report_date = d.date_key
        JOIN dim_location l ON m.state = l.state AND m.county = l.county
        JOIN dim_demographic demo ON m.age_group = demo.age_group AND m.sex = demo.sex
        JOIN dim_condition c ON m.condition = c.condition;
        """
    )
    con.execute("CREATE INDEX IF NOT EXISTS idx_fact_date ON fact_health_daily(date_key);")
    con.execute("CREATE INDEX IF NOT EXISTS idx_fact_condition ON fact_health_daily(condition_key);")
    con.close()
    return str(settings.warehouse_path)


if __name__ == "__main__":
    print(load_warehouse())
