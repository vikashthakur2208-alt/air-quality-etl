import pandas as pd
import pytest

from transform.clean import clean_measurements
from transform.validate import validate_schema


def cleaned_sample():
    raw = pd.DataFrame([
        {"date.utc": "2025-01-01T00:00:00Z", "value": 12.0, "location": "Test", "unit": "µg/m³"},
        {"date.utc": "2025-01-01T01:00:00Z", "value": 20.0, "location": "Test", "unit": "µg/m³"},
    ])
    return clean_measurements(raw)


def test_pandera_schema_accepts_clean_data():
    result = validate_schema(cleaned_sample())
    assert len(result) == 2


def test_pandera_schema_rejects_out_of_range():
    df = cleaned_sample()
    df.loc[df.index[0], "value"] = 1500.0
    with pytest.raises(Exception):
        validate_schema(df)


def test_pandera_schema_rejects_null():
    df = cleaned_sample()
    df.loc[df.index[0], "value"] = None
    with pytest.raises(Exception):
        validate_schema(df)
