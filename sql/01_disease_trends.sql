-- Daily cases, hospitalizations, and deaths by condition.
SELECT
  f.date_key,
  c.condition,
  SUM(f.case_count) AS cases,
  SUM(f.hospitalizations) AS hospitalizations,
  SUM(f.deaths) AS deaths
FROM fact_health_daily f
JOIN dim_condition c USING (condition_key)
GROUP BY 1, 2
ORDER BY 1, 2;
