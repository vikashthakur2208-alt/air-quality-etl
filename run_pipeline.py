import logging
import json
from pathlib import Path

from transform.clean import to_dataframe, clean_measurements
from transform.validate import log_quality_report
from load.sqlite_loader import load_measurements

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("pipeline")

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
SAMPLE_FILE = BASE_DIR / "data" / "sample_measurements.json"


def run(raw_file: Path) -> None:
    records = json.loads(raw_file.read_text())
    raw_df = to_dataframe(records)
    clean_df = clean_measurements(raw_df)
    log_quality_report(len(raw_df), len(clean_df))
    written = load_measurements(clean_df)
    logger.info("Loaded %d rows into fact_measurements", written)


if __name__ == "__main__":
    raw_files = sorted(RAW_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime) if RAW_DIR.exists() else []
    if raw_files:
        run(raw_files[-1])
    else:
        logger.info("No files in data/raw/ — using committed sample data (%s)", SAMPLE_FILE)
        run(SAMPLE_FILE)
