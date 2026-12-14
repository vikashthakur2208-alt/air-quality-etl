"""PySpark version of transform/clean.py — same cleaning rules, distributed.

Rules mirrored from the pandas implementation:
  1. rename OpenAQ aliases (date.utc etc.) to measured_at_utc / location_name / unit
  2. parse timestamps as UTC (to_timestamp with UTC session zone)
  3. cast value to double (invalid -> null), drop null timestamp/value/location
  4. keep only values in VALID_RANGE (0-1000)
  5. deduplicate on (location_name, measured_at_utc) keeping the first row
  6. add measured_date (UTC date)

Requires pyspark (requirements-spark.txt) and a JDK on PATH.
See scripts/run_spark_transform.py.
"""
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

VALID_RANGE = (0, 1000)

_RENAMES = {
    "date.utc": "measured_at_utc",
    "date.local": "measured_at_utc",
    "datetime": "measured_at_utc",
    "timestamp": "measured_at_utc",
    "time": "measured_at_utc",
    "measured_at": "measured_at_utc",
    "location": "location_name",
    "name": "location_name",
    "units": "unit",
}


def get_spark(app_name: str = "air-quality-etl") -> SparkSession:
    return (SparkSession.builder.appName(app_name)
            .config("spark.sql.session.timeZone", "UTC")
            .getOrCreate())


def clean_measurements_spark(df):
    """Apply the same cleaning rules as transform/clean.py to a Spark DataFrame."""
    out = df
    for src, dst in _RENAMES.items():
        if src in out.columns and dst not in out.columns:
            out = out.withColumnRenamed(src, dst)
    for col in ("measured_at_utc", "value", "location_name", "unit"):
        if col not in out.columns:
            out = out.withColumn(col, F.lit(None))
    out = out.withColumn("unit", F.coalesce(F.col("unit"), F.lit("µg/m³")))
    out = out.withColumn("measured_at_utc", F.to_timestamp(F.col("measured_at_utc")))
    out = out.withColumn("value", F.col("value").cast("double"))
    out = (out.dropna(subset=["measured_at_utc", "value", "location_name"])
              .withColumn("location_name", F.trim(F.col("location_name").cast("string")))
              .filter(F.col("value").between(*VALID_RANGE))
              .dropDuplicates(["location_name", "measured_at_utc"])
              .withColumn("measured_date", F.to_date(F.col("measured_at_utc"))))
    return out.select("location_name", "measured_at_utc", "measured_date", "value", "unit")
