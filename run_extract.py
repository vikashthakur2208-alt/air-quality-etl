import logging

from extract.openaq_client import fetch_measurements, save_raw

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

LOCATION_IDS = [8118]  # replace with location IDs you pick from OpenAQ
PARAMETER = "pm25"

if __name__ == "__main__":
    for loc in LOCATION_IDS:
        records = fetch_measurements(loc, PARAMETER)
        save_raw(records, f"measurements_{loc}_{PARAMETER}")
        print(f"Location {loc}: saved {len(records)} records to data/raw/")
