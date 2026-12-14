import logging
from pathlib import Path

from extract.openaq_client import fetch_measurements, save_raw

LOG_FILE = Path(__file__).resolve().parent / "logs" / "pipeline.log"
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(), logging.FileHandler(LOG_FILE, encoding="utf-8")],
)
logger = logging.getLogger("extract")

LOCATION_IDS = [8118]  # replace with location IDs you pick from OpenAQ
PARAMETER = "pm25"

if __name__ == "__main__":
    for loc in LOCATION_IDS:
        records = fetch_measurements(loc, PARAMETER)
        path = save_raw(records, f"measurements_{loc}_{PARAMETER}")
        logger.info("Location %s: saved %d records to %s", loc, len(records), path)
