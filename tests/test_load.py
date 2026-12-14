import sqlite3

import pandas as pd
import pytest

from load import sqlite_loader


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    db = tmp_path / "test.db"
    monkeypatch.setattr(sqlite_loader, "DB_PATH", db)
    return db


def make_df():
    return pd.DataFrame({
        "location_name": ["A", "A"],
        "measured_at_utc": pd.to_datetime(["2025-01-01T00:00:00Z", "2025-01-01T01:00:00Z"]),
        "measured_date": [pd.Timestamp("2025-01-01").date()] * 2,
        "value": [10.0, 11.0],
        "unit": ["µg/m³", "µg/m³"],
    })


def test_load_is_idempotent(temp_db):
    sqlite_loader.load_measurements(make_df())
    sqlite_loader.load_measurements(make_df())
    count = sqlite3.connect(temp_db).execute(
        "SELECT COUNT(*) FROM fact_measurements").fetchone()[0]
    assert count == 2
