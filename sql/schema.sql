PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS stg_measurements (
    location_name    TEXT,
    measured_at_utc  TEXT,
    value            REAL,
    unit             TEXT,
    loaded_at        TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS fact_measurements (
    location_name    TEXT NOT NULL,
    measured_at_utc  TEXT NOT NULL,
    measured_date    TEXT NOT NULL,
    value            REAL NOT NULL,
    unit             TEXT,
    PRIMARY KEY (location_name, measured_at_utc)
);

CREATE INDEX IF NOT EXISTS idx_fact_date ON fact_measurements(measured_date);

-- Watermark for incremental loads: last measured_at_utc loaded
CREATE TABLE IF NOT EXISTS pipeline_meta (
    meta_key   TEXT PRIMARY KEY,
    meta_value TEXT
);
