-- Q1: Which days exceeded 35 µg/m³ (WHO 24h guideline was 15 in 2021; use your chosen threshold)
SELECT location_name, measured_date, avg_value
FROM v_daily_avg
WHERE avg_value > 35
ORDER BY avg_value DESC;

-- Q2: Average value by hour of day (when is pollution highest?)
SELECT CAST(strftime('%H', measured_at_utc) AS INTEGER) AS hour_utc,
       ROUND(AVG(value), 2) AS avg_value
FROM fact_measurements
GROUP BY hour_utc
ORDER BY avg_value DESC;

-- Q3: Locations ranked by average pollution
SELECT location_name,
       ROUND(AVG(value), 2) AS avg_value,
       RANK() OVER (ORDER BY AVG(value) DESC) AS pollution_rank
FROM fact_measurements
GROUP BY location_name;
