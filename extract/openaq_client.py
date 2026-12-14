import os
import json
import time
import logging
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

BASE_URL = "https://api.openaq.org/v3"
RAW_DIR = Path("data/raw")


def fetch_measurements(location_id: int, parameter: str, limit: int = 1000,
                       retries: int = 3) -> list[dict]:
    """Fetch measurements for one location, with retries on failure.

    Note: confirm the current OpenAQ v3 endpoint paths and parameter names
    in the official docs (https://docs.openaq.org) before relying on this.
    """
    headers = {"X-API-Key": os.getenv("OPENAQ_API_KEY", "")}
    url = f"{BASE_URL}/locations/{location_id}/measurements"
    params = {"parameter": parameter, "limit": limit}

    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, headers=headers, params=params, timeout=30)
            resp.raise_for_status()
            payload = resp.json()
            if isinstance(payload, dict):
                return payload.get("results", [])
            return payload
        except requests.RequestException as exc:
            logger.warning("Attempt %d failed: %s", attempt, exc)
            if attempt == retries:
                raise
            time.sleep(2 ** attempt)
    return []


def save_raw(records: list[dict], name: str) -> Path:
    """Save untouched API output to a timestamped JSON file."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = RAW_DIR / f"{name}_{stamp}.json"
    path.write_text(json.dumps(records, indent=2))
    logger.info("Saved %d records to %s", len(records), path)
    return path
