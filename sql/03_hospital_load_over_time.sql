-- Monthly hospitalization load by state.
SELECT
  dt.year_month,
  l.state,
  SUM(f.hospitalizations) AS hospitalizations,
  ROUND(SUM(f.hospitalizations) * 100000.0 / NULLIF(SUM(f.population), 0), 2) AS hospitalization_rate_per_100k
FROM fact_health_daily f
JOIN dim_date dt ON f.date_key = dt.date_key
JOIN dim_location l USING (location_key)
GROUP BY 1, 2
ORDER BY 1, hospitalizations DESC;
