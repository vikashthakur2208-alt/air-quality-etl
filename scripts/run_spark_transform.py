"""Run the PySpark transform over a (larger) demo dataset.

Generates a synthetic dataset of N rows (default 1,000,000) in memory —
honestly labelled demo data, not real readings — applies the same
cleaning rules as the pandas pipeline via transform/spark_clean.py,
and prints in/out counts. Requires pyspark + a JDK:

    pip install -r requirements-spark.txt
    python scripts/run_spark_transform.py --rows 1000000
"""
import argparse
import logging

from pyspark.sql import functions as F

from transform.spark_clean import clean_measurements_spark, get_spark

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("spark-transform")


def generate_demo(spark, rows: int):
    """Synthetic demo rows: 3 locations x hourly timestamps, values cycling
    through a plausible PM2.5 range, plus a sprinkle of dirty rows."""
    locations = F.array(F.lit("Delhi - ITO"), F.lit("Mumbai - Bandra"), F.lit("Bengaluru - Silk Board"))
    df = spark.range(rows).withColumnRenamed("id", "seq")
    df = df.withColumn("location_name", F.element_at(locations, (F.col("seq") % 3) + 1))
    df = df.withColumn("measured_at_utc",
                       F.timestamp_seconds(F.lit(1764547200) + (F.col("seq") // 3) * 3600))
    df = df.withColumn("value", ((F.col("seq") * 37) % 180 + 20).cast("double"))
    df = df.withColumn("unit", F.lit("µg/m³"))
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=1_000_000)
    args = ap.parse_args()
    spark = get_spark()
    try:
        raw = generate_demo(spark, args.rows)
        clean = clean_measurements_spark(raw)
        rows_in = raw.count()
        rows_out = clean.count()
        logger.info("PySpark demo: rows in %d | rows out %d | dropped %d", rows_in, rows_out, rows_in - rows_out)
        clean.groupBy("location_name").agg(F.round(F.avg("value"), 2).alias("avg_value")).show()
    finally:
        spark.stop()
