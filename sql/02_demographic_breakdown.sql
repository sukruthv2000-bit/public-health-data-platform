-- Case rate by age group and sex.
SELECT
  d.age_group,
  d.sex,
  SUM(f.case_count) AS cases,
  ROUND(SUM(f.case_count) * 100000.0 / NULLIF(SUM(f.population), 0), 2) AS case_rate_per_100k
FROM fact_health_daily f
JOIN dim_demographic d USING (demographic_key)
GROUP BY 1, 2
ORDER BY case_rate_per_100k DESC;
