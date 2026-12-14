import argparse
import json
import logging
from pathlib import Path

from transform.clean import to_dataframe, clean_measurements
from transform.validate import log_quality_report, validate_schema
from load.sqlite_loader import load_measurements

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
SAMPLE_FILE = BASE_DIR / "data" / "sample_measurements.json"
LOG_FILE = BASE_DIR / "logs" / "pipeline.log"


def setup_logging() -> None:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
        ],
    )


logger = logging.getLogger("pipeline")


def run(raw_file: Path, incremental: bool = False, postgres: bool = False) -> None:
    records = json.loads(raw_file.read_text())
    raw_df = to_dataframe(records)
    clean_df = clean_measurements(raw_df)
    log_quality_report(len(raw_df), len(clean_df))
    validate_schema(clean_df)  # pandera: types, UTC tz, 0-1000 range, no nulls
    if postgres:
        from load.postgres_loader import load_measurements_postgres
        written = load_measurements_postgres(clean_df, incremental=incremental)
        logger.info("Loaded %d rows into Postgres fact_measurements", written)
    else:
        written = load_measurements(clean_df, incremental=incremental)
        logger.info("Loaded %d rows into fact_measurements", written)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Air Quality ETL pipeline")
    parser.add_argument("--incremental", action="store_true",
                        help="load only rows newer than the stored watermark")
    parser.add_argument("--postgres", action="store_true",
                        help="load into PostgreSQL (DATABASE_URL) instead of SQLite")
    args = parser.parse_args()
    setup_logging()
    raw_files = sorted(RAW_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime) if RAW_DIR.exists() else []
    if raw_files:
        run(raw_files[-1], incremental=args.incremental, postgres=args.postgres)
    else:
        logger.info("No files in data/raw/ — using committed sample data (%s)", SAMPLE_FILE)
        run(SAMPLE_FILE, incremental=args.incremental, postgres=args.postgres)
