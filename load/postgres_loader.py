"""Load cleaned measurements into PostgreSQL (see docker-compose.yml).

Uses SQLAlchemy + psycopg2. The upsert targets the
(location_name, measured_at_utc) primary key, so reruns are idempotent —
the same behaviour as the SQLite loader. Supports the same incremental
watermark (pipeline_meta table) as load/sqlite_loader.py.

Run (with Postgres up via `docker compose up -d`):
    DATABASE_URL=postgresql+psycopg2://airquality:airquality@localhost:5432/air_quality \
        python run_pipeline.py --postgres
"""
import logging
import os
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = BASE_DIR / "sql" / "postgres_schema.sql"
WATERMARK_KEY = "last_loaded_at_utc"
DEFAULT_URL = "postgresql+psycopg2://airquality:airquality@localhost:5432/air_quality"


def _format_timestamps(df: pd.DataFrame) -> pd.DataFrame:
    staged = df.copy()
    ts = pd.to_datetime(staged["measured_at_utc"], utc=True, errors="coerce")
    staged["measured_at_utc"] = ts.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    staged["measured_date"] = pd.to_datetime(staged["measured_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    return staged.dropna(subset=["measured_at_utc", "measured_date"])


def load_measurements_postgres(df: pd.DataFrame, database_url: str | None = None,
                               incremental: bool = False) -> int:
    """Stage rows in Postgres, then upsert into fact_measurements. Returns rows written."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    url = database_url or os.getenv("DATABASE_URL", DEFAULT_URL)
    engine = create_engine(url)
    staged = _format_timestamps(df)

    with engine.begin() as conn:
        for stmt in SCHEMA_PATH.read_text().split(";"):
            if stmt.strip():
                conn.execute(text(stmt))
        if incremental:
            row = conn.execute(
                text("SELECT meta_value FROM pipeline_meta WHERE meta_key = :k"),
                {"k": WATERMARK_KEY},
            ).fetchone()
            watermark = row[0] if row else None
            if watermark:
                staged = staged[staged["measured_at_utc"] > watermark]
        if staged.empty:
            logger.info("Postgres incremental load: 0 new rows")
            return 0
        records = staged[["location_name", "measured_at_utc", "measured_date", "value", "unit"]].to_dict("records")
        # Upsert via Core insert on the fact table
        from sqlalchemy import MetaData, Table, Column, String, Float
        meta = MetaData()
        fact = Table("fact_measurements", meta,
                     Column("location_name", String, primary_key=True),
                     Column("measured_at_utc", String, primary_key=True),
                     Column("measured_date", String),
                     Column("value", Float),
                     Column("unit", String))
        ins = pg_insert(fact).values(records)
        ins = ins.on_conflict_do_update(
            index_elements=["location_name", "measured_at_utc"],
            set_={"value": ins.excluded.value, "unit": ins.excluded.unit},
        )
        result = conn.execute(ins)
        newest = str(staged["measured_at_utc"].max())
        conn.execute(text(
            "INSERT INTO pipeline_meta (meta_key, meta_value) VALUES (:k, :v) "
            "ON CONFLICT (meta_key) DO UPDATE SET meta_value = EXCLUDED.meta_value"
        ), {"k": WATERMARK_KEY, "v": newest})
        return result.rowcount or len(records)
