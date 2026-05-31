-- Counties with the highest total case rates.
SELECT
  l.state,
  l.county,
  SUM(f.case_count) AS cases,
  ROUND(SUM(f.case_count) * 100000.0 / NULLIF(SUM(f.population), 0), 2) AS case_rate_per_100k
FROM fact_health_daily f
JOIN dim_location l USING (location_key)
GROUP BY 1, 2
ORDER BY case_rate_per_100k DESC
LIMIT 20;
