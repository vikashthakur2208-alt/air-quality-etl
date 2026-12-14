-- Daily average PM2.5 per location
CREATE VIEW IF NOT EXISTS v_daily_avg AS
SELECT location_name,
       measured_date,
       ROUND(AVG(value), 2) AS avg_value,
       COUNT(*)             AS readings
FROM fact_measurements
GROUP BY location_name, measured_date;

-- Top 10 most polluted hours
CREATE VIEW IF NOT EXISTS v_worst_hours AS
SELECT location_name, measured_at_utc, value
FROM fact_measurements
ORDER BY value DESC
LIMIT 10;

-- Week-over-week change in daily average (window function)
CREATE VIEW IF NOT EXISTS v_wow_change AS
SELECT location_name,
       measured_date,
       avg_value,
       LAG(avg_value, 7) OVER (PARTITION BY location_name ORDER BY measured_date) AS avg_7_days_ago,
       ROUND(avg_value - LAG(avg_value, 7) OVER (PARTITION BY location_name ORDER BY measured_date), 2)
           AS wow_change
FROM v_daily_avg;
