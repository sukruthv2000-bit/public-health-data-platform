-- Severity indicators by condition.
SELECT
  c.condition,
  SUM(f.case_count) AS cases,
  SUM(f.hospitalizations) AS hospitalizations,
  SUM(f.deaths) AS deaths,
  ROUND(SUM(f.hospitalizations) * 1.0 / NULLIF(SUM(f.case_count), 0), 4) AS hospitalization_ratio,
  ROUND(SUM(f.deaths) * 1.0 / NULLIF(SUM(f.case_count), 0), 4) AS case_fatality_ratio
FROM fact_health_daily f
JOIN dim_condition c USING (condition_key)
GROUP BY 1
ORDER BY case_fatality_ratio DESC, hospitalization_ratio DESC;
