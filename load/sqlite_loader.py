import sqlite3
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "air_quality.db"
SCHEMA_PATH = BASE_DIR / "sql" / "schema.sql"
VIEWS_PATH = BASE_DIR / "sql" / "views.sql"
WATERMARK_KEY = "last_loaded_at_utc"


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


def get_watermark(conn: sqlite3.Connection) -> str | None:
    """Return the last loaded measured_at_utc, or None on a fresh database."""
    row = conn.execute(
        "SELECT meta_value FROM pipeline_meta WHERE meta_key = ?", (WATERMARK_KEY,)
    ).fetchone()
    return row[0] if row else None


def _set_watermark(conn: sqlite3.Connection, value: str) -> None:
    conn.execute(
        "INSERT INTO pipeline_meta (meta_key, meta_value) VALUES (?, ?) "
        "ON CONFLICT(meta_key) DO UPDATE SET meta_value = excluded.meta_value",
        (WATERMARK_KEY, value),
    )


def filter_incremental(df: pd.DataFrame, watermark: str | None) -> pd.DataFrame:
    """Keep only rows strictly newer than the watermark (ISO strings sort lexically)."""
    if not watermark:
        return df
    staged = _format_timestamps(df.copy())
    return df.loc[staged["measured_at_utc"] > watermark]


def load_measurements(df: pd.DataFrame, incremental: bool = False) -> int:
    """Stage the rows, then upsert into the fact table. Returns rows written.

    With incremental=True, only rows newer than the stored watermark are
    loaded, and the watermark advances to the newest loaded timestamp.
    A second incremental run over the same input therefore writes 0 rows.
    """
    conn = get_connection()
    try:
        staged = _format_timestamps(df.copy())
        if incremental:
            watermark = get_watermark(conn)
            if watermark:
                staged = staged[staged["measured_at_utc"] > watermark]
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
            written = cur.rowcount
            if not staged.empty:
                _set_watermark(conn, str(staged["measured_at_utc"].max()))
            return written
    finally:
        conn.close()
