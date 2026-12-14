import pandas as pd
from transform.clean import clean_measurements


def sample_df():
    return pd.DataFrame([
        {"date.utc": "2025-01-01T00:00:00Z", "value": 12.0,
         "location": "Test", "unit": "µg/m³"},
        {"date.utc": "2025-01-01T00:00:00Z", "value": 12.0,   # duplicate
         "location": "Test", "unit": "µg/m³"},
        {"date.utc": "2025-01-01T01:00:00Z", "value": -5.0,   # invalid
         "location": "Test", "unit": "µg/m³"},
        {"date.utc": "2025-01-01T02:00:00Z", "value": None,   # missing
         "location": "Test", "unit": "µg/m³"},
        {"date.utc": "2025-01-01T03:00:00Z", "value": 20.0,
         "location": "Test", "unit": "µg/m³"},
    ])


def test_removes_duplicates_invalid_and_missing():
    result = clean_measurements(sample_df())
    assert len(result) == 2


def test_timestamps_are_utc():
    result = clean_measurements(sample_df())
    assert str(result["measured_at_utc"].dt.tz) == "UTC"
