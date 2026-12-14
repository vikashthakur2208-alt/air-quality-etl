import sqlite3

import pandas as pd
import pytest

from load import sqlite_loader


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    db = tmp_path / "test.db"
    monkeypatch.setattr(sqlite_loader, "DB_PATH", db)
    return db


def make_df(hours):
    return pd.DataFrame({
        "location_name": ["A"] * len(hours),
        "measured_at_utc": pd.to_datetime([f"2025-01-01T{h:02d}:00:00Z" for h in hours]),
        "measured_date": [pd.Timestamp("2025-01-01").date()] * len(hours),
        "value": [10.0] * len(hours),
        "unit": ["µg/m³"] * len(hours),
    })


def count_rows(db):
    return sqlite3.connect(db).execute("SELECT COUNT(*) FROM fact_measurements").fetchone()[0]


def test_incremental_second_run_adds_zero(temp_db):
    sqlite_loader.load_measurements(make_df([0, 1, 2]), incremental=True)
    assert count_rows(temp_db) == 3
    # Same input again: watermark filters everything out.
    written = sqlite_loader.load_measurements(make_df([0, 1, 2]), incremental=True)
    assert written == 0
    assert count_rows(temp_db) == 3
    # One newer row arrives: only it is written.
    written = sqlite_loader.load_measurements(make_df([0, 1, 2, 3]), incremental=True)
    assert written == 1
    assert count_rows(temp_db) == 4


def test_full_reload_still_idempotent(temp_db):
    sqlite_loader.load_measurements(make_df([0, 1]))
    sqlite_loader.load_measurements(make_df([0, 1]))
    assert count_rows(temp_db) == 2
