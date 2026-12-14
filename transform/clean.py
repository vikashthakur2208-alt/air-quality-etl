import pandas as pd

VALID_RANGE = (0, 1000)  # PM2.5 in µg/m³; adjust per parameter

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


def to_dataframe(records) -> pd.DataFrame:
    """Flatten nested JSON (e.g. OpenAQ records) into a flat DataFrame."""
    if isinstance(records, dict):
        records = records.get("results", records.get("data", []))
    if records is None:
        raise ValueError("records is None")
    return pd.json_normalize(records)


def clean_measurements(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize, validate, and deduplicate measurement rows."""
    out = df.copy()

    # 1. Rename to consistent column names (first matching alias wins)
    rename = {src: dst for src, dst in _RENAMES.items() if src in out.columns}
    out = out.rename(columns=rename)

    for col in ("measured_at_utc", "value", "location_name", "unit"):
        if col not in out.columns:
            out[col] = pd.NA
    out["unit"] = out["unit"].fillna("µg/m³")

    # 2. Parse timestamps as UTC
    out["measured_at_utc"] = pd.to_datetime(out["measured_at_utc"], utc=True, errors="coerce")

    # 3. Enforce numeric values
    out["value"] = pd.to_numeric(out["value"], errors="coerce")

    # 4. Drop unusable rows
    out = out.dropna(subset=["measured_at_utc", "value", "location_name"])
    out["location_name"] = out["location_name"].astype(str).str.strip()

    # 5. Remove physically impossible values
    out = out[out["value"].between(*VALID_RANGE)]

    # 6. Remove duplicates (same location and time)
    out = out.drop_duplicates(subset=["location_name", "measured_at_utc"])

    # 7. Add a date column for daily aggregation
    out["measured_date"] = out["measured_at_utc"].dt.date

    return out[["location_name", "measured_at_utc", "measured_date", "value", "unit"]]
