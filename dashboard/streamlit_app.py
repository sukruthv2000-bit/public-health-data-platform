from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE_PATH = Path(os.getenv("WAREHOUSE_PATH", PROJECT_ROOT / "warehouse" / "health_analytics.duckdb"))


@st.cache_data(ttl=60)
def query(sql: str) -> pd.DataFrame:
    with duckdb.connect(str(WAREHOUSE_PATH), read_only=True) as con:
        return con.execute(sql).df()


def quote_list(values: list[str]) -> str:
    return ", ".join("'" + value.replace("'", "''") + "'" for value in values)


def where_clause(
    start_date: date,
    end_date: date,
    states: list[str],
    conditions: list[str],
    age_groups: list[str],
    sexes: list[str],
) -> str:
    filters = [
        f"f.date_key BETWEEN DATE '{start_date}' AND DATE '{end_date}'",
        f"l.state IN ({quote_list(states)})",
        f"c.condition IN ({quote_list(conditions)})",
        f"d.age_group IN ({quote_list(age_groups)})",
        f"d.sex IN ({quote_list(sexes)})",
    ]
    return " AND ".join(filters)


def format_int(value: object) -> str:
    return f"{int(value or 0):,}"


def format_rate(value: object) -> str:
    return f"{float(value or 0):,.2f}"


def filtered_base_sql(where_sql: str) -> str:
    return f"""
    SELECT
      f.date_key,
      dt.year_month,
      l.state,
      l.county,
      d.age_group,
      d.sex,
      c.condition,
      f.case_count,
      f.hospitalizations,
      f.deaths,
      f.population,
      f.case_rate_per_100k,
      f.hospitalization_rate_per_100k,
      f.mortality_rate_per_100k,
      f.case_fatality_rate
    FROM fact_health_daily f
    JOIN dim_date dt ON f.date_key = dt.date_key
    JOIN dim_location l USING (location_key)
    JOIN dim_demographic d USING (demographic_key)
    JOIN dim_condition c USING (condition_key)
    WHERE {where_sql}
    """


st.set_page_config(page_title="Public Health Analytics", layout="wide")

st.title("Public Health Analytics Command Center")

if not WAREHOUSE_PATH.exists():
    st.warning("Run `python -m health_pipeline.run_pipeline` before opening the dashboard.")
    st.stop()

filters = query(
    """
    SELECT
      MIN(date_key) AS min_date,
      MAX(date_key) AS max_date,
      LIST(DISTINCT state ORDER BY state) AS states,
      LIST(DISTINCT condition ORDER BY condition) AS conditions,
      LIST(DISTINCT age_group ORDER BY age_group) AS age_groups,
      LIST(DISTINCT sex ORDER BY sex) AS sexes
    FROM fact_health_daily f
    JOIN dim_location l USING (location_key)
    JOIN dim_condition c USING (condition_key)
    JOIN dim_demographic d USING (demographic_key);
    """
)

min_date = pd.to_datetime(filters.loc[0, "min_date"]).date()
max_date = pd.to_datetime(filters.loc[0, "max_date"]).date()
all_states = filters.loc[0, "states"]
all_conditions = filters.loc[0, "conditions"]
all_age_groups = filters.loc[0, "age_groups"]
all_sexes = filters.loc[0, "sexes"]

with st.sidebar:
    st.header("Filters")
    selected_dates = st.date_input(
        "Report date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )
    if isinstance(selected_dates, tuple) and len(selected_dates) == 2:
        start_date, end_date = selected_dates
    else:
        start_date, end_date = min_date, max_date

    states = st.multiselect("States", all_states, default=all_states)
    conditions = st.multiselect("Conditions", all_conditions, default=all_conditions)
    age_groups = st.multiselect("Age groups", all_age_groups, default=all_age_groups)
    sexes = st.multiselect("Sex", all_sexes, default=all_sexes)

    if not states or not conditions or not age_groups or not sexes:
        st.error("Select at least one value in every filter.")
        st.stop()

where_sql = where_clause(start_date, end_date, states, conditions, age_groups, sexes)
base_sql = filtered_base_sql(where_sql)

summary = query(
    f"""
    WITH base AS ({base_sql})
    SELECT
      SUM(case_count) AS cases,
      SUM(hospitalizations) AS hospitalizations,
      SUM(deaths) AS deaths,
      SUM(population) AS population_exposure,
      COUNT(*) AS fact_rows,
      ROUND(SUM(case_count) * 100000.0 / NULLIF(SUM(population), 0), 2) AS case_rate_per_100k,
      ROUND(SUM(hospitalizations) * 100000.0 / NULLIF(SUM(population), 0), 2) AS hospitalization_rate_per_100k,
      ROUND(SUM(deaths) * 100000.0 / NULLIF(SUM(population), 0), 2) AS mortality_rate_per_100k,
      ROUND(SUM(deaths) * 1.0 / NULLIF(SUM(case_count), 0), 4) AS case_fatality_rate
    FROM base;
    """
)

comparison = query(
    f"""
    WITH daily AS (
      SELECT date_key, SUM(case_count) AS cases
      FROM ({base_sql})
      GROUP BY 1
    ),
    ranked AS (
      SELECT
        date_key,
        cases,
        ROW_NUMBER() OVER (ORDER BY date_key DESC) AS recency_rank
      FROM daily
    )
    SELECT
      SUM(CASE WHEN recency_rank <= 30 THEN cases ELSE 0 END) AS latest_30_days,
      SUM(CASE WHEN recency_rank BETWEEN 31 AND 60 THEN cases ELSE 0 END) AS previous_30_days
    FROM ranked;
    """
)

latest_cases = comparison.loc[0, "latest_30_days"] or 0
previous_cases = comparison.loc[0, "previous_30_days"] or 0
case_delta = None if previous_cases == 0 else f"{((latest_cases - previous_cases) / previous_cases) * 100:.1f}%"

metric_cols = st.columns(5)
metric_cols[0].metric("Cases", format_int(summary.loc[0, "cases"]), delta=case_delta)
metric_cols[1].metric("Hospitalizations", format_int(summary.loc[0, "hospitalizations"]))
metric_cols[2].metric("Deaths", format_int(summary.loc[0, "deaths"]))
metric_cols[3].metric("Case Rate / 100k", format_rate(summary.loc[0, "case_rate_per_100k"]))
metric_cols[4].metric("Fact Rows", format_int(summary.loc[0, "fact_rows"]))

overview_tab, trends_tab, geography_tab, demographics_tab, severity_tab, quality_tab = st.tabs(
    ["Overview", "Trends", "Geography", "Demographics", "Severity", "Data Health"]
)

with overview_tab:
    left, right = st.columns([1.4, 1])
    with left:
        monthly = query(
            f"""
            WITH base AS ({base_sql})
            SELECT year_month, condition, SUM(case_count) AS cases
            FROM base
            GROUP BY 1, 2
            ORDER BY 1, 2;
            """
        )
        st.subheader("Monthly Cases by Condition")
        st.area_chart(monthly, x="year_month", y="cases", color="condition")
    with right:
        top_conditions = query(
            f"""
            WITH base AS ({base_sql})
            SELECT condition, SUM(case_count) AS cases
            FROM base
            GROUP BY 1
            ORDER BY cases DESC;
            """
        )
        st.subheader("Condition Mix")
        st.bar_chart(top_conditions, x="condition", y="cases")

with trends_tab:
    daily = query(
        f"""
        WITH base AS ({base_sql})
        SELECT date_key, condition, SUM(case_count) AS cases,
               SUM(hospitalizations) AS hospitalizations,
               SUM(deaths) AS deaths
        FROM base
        GROUP BY 1, 2
        ORDER BY 1, 2;
        """
    )
    trend_metric = st.radio(
        "Trend metric",
        ["cases", "hospitalizations", "deaths"],
        horizontal=True,
        label_visibility="collapsed",
    )
    st.line_chart(daily, x="date_key", y=trend_metric, color="condition")

with geography_tab:
    geo_left, geo_right = st.columns(2)
    with geo_left:
        state_rates = query(
            f"""
            WITH base AS ({base_sql})
            SELECT state,
                   SUM(case_count) AS cases,
                   ROUND(SUM(case_count) * 100000.0 / NULLIF(SUM(population), 0), 2) AS case_rate_per_100k
            FROM base
            GROUP BY 1
            ORDER BY case_rate_per_100k DESC;
            """
        )
        st.subheader("State Case Rates")
        st.bar_chart(state_rates, x="state", y="case_rate_per_100k")
    with geo_right:
        county_rates = query(
            f"""
            WITH base AS ({base_sql})
            SELECT state || '-' || county AS geography,
                   SUM(case_count) AS cases,
                   ROUND(SUM(case_count) * 100000.0 / NULLIF(SUM(population), 0), 2) AS case_rate_per_100k
            FROM base
            GROUP BY 1
            ORDER BY case_rate_per_100k DESC
            LIMIT 20;
            """
        )
        st.subheader("Top Counties by Case Rate")
        st.bar_chart(county_rates, x="geography", y="case_rate_per_100k")

with demographics_tab:
    demo = query(
        f"""
        WITH base AS ({base_sql})
        SELECT age_group, sex,
               SUM(case_count) AS cases,
               ROUND(SUM(case_count) * 100000.0 / NULLIF(SUM(population), 0), 2) AS case_rate_per_100k
        FROM base
        GROUP BY 1, 2
        ORDER BY age_group, sex;
        """
    )
    demo_left, demo_right = st.columns(2)
    with demo_left:
        st.subheader("Cases by Age Group and Sex")
        st.bar_chart(demo, x="age_group", y="cases", color="sex")
    with demo_right:
        st.subheader("Demographic Case Rates")
        st.dataframe(demo, width="stretch", hide_index=True)

with severity_tab:
    severity = query(
        f"""
        WITH base AS ({base_sql})
        SELECT condition,
               SUM(case_count) AS cases,
               SUM(hospitalizations) AS hospitalizations,
               SUM(deaths) AS deaths,
               ROUND(SUM(hospitalizations) * 1.0 / NULLIF(SUM(case_count), 0), 4) AS hospitalization_ratio,
               ROUND(SUM(deaths) * 1.0 / NULLIF(SUM(case_count), 0), 4) AS case_fatality_ratio
        FROM base
        GROUP BY 1
        ORDER BY case_fatality_ratio DESC, hospitalization_ratio DESC;
        """
    )
    sev_left, sev_right = st.columns(2)
    with sev_left:
        st.subheader("Hospitalization Ratio")
        st.bar_chart(severity, x="condition", y="hospitalization_ratio")
    with sev_right:
        st.subheader("Case Fatality Ratio")
        st.bar_chart(severity, x="condition", y="case_fatality_ratio")
    st.dataframe(severity, width="stretch", hide_index=True)

with quality_tab:
    warehouse_health = query(
        """
        SELECT 'fact_health_daily' AS table_name, COUNT(*) AS rows FROM fact_health_daily
        UNION ALL SELECT 'dim_date', COUNT(*) FROM dim_date
        UNION ALL SELECT 'dim_location', COUNT(*) FROM dim_location
        UNION ALL SELECT 'dim_demographic', COUNT(*) FROM dim_demographic
        UNION ALL SELECT 'dim_condition', COUNT(*) FROM dim_condition
        ORDER BY table_name;
        """
    )
    dq = query(
        """
        SELECT
          MIN(date_key) AS first_report_date,
          MAX(date_key) AS latest_report_date,
          COUNT(*) AS fact_rows,
          SUM(CASE WHEN case_count < 0 OR hospitalizations < 0 OR deaths < 0 THEN 1 ELSE 0 END) AS negative_metric_rows,
          SUM(CASE WHEN hospitalizations > case_count THEN 1 ELSE 0 END) AS hospitalization_over_case_rows,
          SUM(CASE WHEN deaths > hospitalizations THEN 1 ELSE 0 END) AS deaths_over_hospitalization_rows
        FROM fact_health_daily;
        """
    )
    st.subheader("Warehouse Table Counts")
    st.dataframe(warehouse_health, width="stretch", hide_index=True)
    st.subheader("Data Quality Smoke Checks")
    st.dataframe(dq, width="stretch", hide_index=True)

export = query(
    f"""
    WITH base AS ({base_sql})
    SELECT * FROM base
    ORDER BY date_key DESC, state, county, condition
    LIMIT 5000;
    """
)
st.download_button(
    "Download Filtered Rows",
    data=export.to_csv(index=False),
    file_name="filtered_health_analytics.csv",
    mime="text/csv",
)
