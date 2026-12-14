-- Row count
SELECT 'row_count' AS check_name, COUNT(*) AS result FROM fact_measurements;

-- Null values in required columns (should be 0)
SELECT 'null_values' AS check_name, COUNT(*) AS result
FROM fact_measurements WHERE value IS NULL OR measured_at_utc IS NULL;

-- Out-of-range values (should be 0)
SELECT 'out_of_range' AS check_name, COUNT(*) AS result
FROM fact_measurements WHERE value < 0 OR value > 1000;
