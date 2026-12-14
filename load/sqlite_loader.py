import sqlite3
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "air_quality.db"
SCHEMA_PATH = BASE_DIR / "sql" / "schema.sql"
VIEWS_PATH = BASE_DIR / "sql" / "views.sql"


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA_PATH.read_text())
    if VIEWS_PATH.exists():
        conn.executescript(VIEWS_PATH.read_text())
    return conn


def _format_timestamps(staged: pd.DataFrame) -> pd.DataFrame:
    """Store timestamps/dates as stable ISO strings so reruns dedupe correctly."""
    ts = pd.to_datetime(staged["measured_at_utc"], utc=True, errors="coerce")
    staged["measured_at_utc"] = ts.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    staged["measured_date"] = pd.to_datetime(
        staged["measured_date"], errors="coerce"
    ).dt.strftime("%Y-%m-%d")
    return staged.dropna(subset=["measured_at_utc", "measured_date"])


def load_measurements(df: pd.DataFrame) -> int:
    """Stage the rows, then upsert into the fact table. Returns rows written."""
    conn = get_connection()
    try:
        staged = _format_timestamps(df.copy())
        staged.to_sql("stg_measurements", conn, if_exists="replace", index=False)

        with conn:  # single transaction
            cur = conn.execute("""
                INSERT INTO fact_measurements
                    (location_name, measured_at_utc, measured_date, value, unit)
                SELECT location_name, measured_at_utc, measured_date, value, unit
                FROM stg_measurements
                WHERE TRUE
                ON CONFLICT (location_name, measured_at_utc) DO UPDATE SET
                    value = excluded.value,
                    unit  = excluded.unit
            """)
            return cur.rowcount
    finally:
        conn.close()
