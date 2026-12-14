# Air Quality ETL Pipeline (Python + SQL)

An end-to-end ETL pipeline that extracts air-quality (PM2.5) measurements, cleans and validates them, loads them into SQLite with idempotent upserts, and analyzes them with SQL views — with automated data-quality tests.

## Architecture

```mermaid
flowchart LR
    A[OpenAQ API or sample JSON] --> B[Extract: raw JSON]
    B --> C[Transform: clean and validate]
    C --> D[Load: SQLite upsert]
    D --> E[SQL views and analysis]
```

## What it does

1. **Extract** — fetches measurements from the OpenAQ API (`extract/openaq_client.py`, exponential-backoff retries) and saves untouched timestamped JSON to `data/raw/`, or falls back to the committed sample dataset.
2. **Transform** — flattens nested JSON, standardizes column names, parses timestamps as UTC, coerces values to numeric, drops invalid/out-of-range rows, and deduplicates (`transform/clean.py`, `transform/validate.py`).
3. **Load** — stages cleaned rows in `stg_measurements`, then upserts into `fact_measurements` on the `(location_name, measured_at_utc)` primary key inside a single transaction (`load/sqlite_loader.py`). Rerunning the pipeline never duplicates rows.
4. **Analyze** — SQL views for daily averages, worst hours, and week-over-week change, plus three analysis queries (`sql/views.sql`, `sql/analysis.sql`).
5. **Test** — pytest unit tests for cleaning and load idempotency, plus SQL data-quality checks (`tests/`).

## Tech stack

- Python 3.10+, pandas, requests, python-dotenv
- SQLite (built-in `sqlite3` module; the `sqlite3` CLI is optional for inspecting the DB)
- pytest

## Project structure

```
air-quality-etl/
├── extract/
│   └── openaq_client.py      # OpenAQ API client with retries + raw saver
├── transform/
│   ├── clean.py              # flatten, rename, validate, dedupe
│   └── validate.py           # dropped-row quality report
├── load/
│   └── sqlite_loader.py      # staging table + idempotent upsert
├── sql/
│   ├── schema.sql            # staging + fact tables, PK, index
│   ├── views.sql             # v_daily_avg, v_worst_hours, v_wow_change
│   └── analysis.sql          # Q1-Q3 analysis queries
├── tests/
│   ├── test_transform.py
│   ├── test_load.py
│   └── check_quality.sql
├── data/
│   ├── sample_measurements.json   # committed sample data (no API key needed)
│   └── raw/                       # API extracts land here (gitignored)
├── run_extract.py            # fetch from OpenAQ -> data/raw/
├── run_pipeline.py           # transform + load (falls back to sample data)
├── requirements.txt
├── .env.example              # copy to .env and add your key
└── .gitignore                # .venv/, logs/, data/raw/, *.db, .env, ...
```

## Setup

```bash
git clone https://github.com/YOUR_USERNAME/air-quality-etl.git
cd air-quality-etl
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Quick start — sample data (no API key)

`data/sample_measurements.json` contains 41 records in OpenAQ-like JSON shape for 3 locations, including 5 intentionally dirty rows (one exact duplicate, one negative value, one missing value, one out-of-range value of 1500, and one invalid timestamp) so the cleaning steps are demonstrable.

```bash
python run_pipeline.py
```

Expected log:

```
INFO No files in data/raw/ — using committed sample data (.../data/sample_measurements.json)
INFO Rows in: 41 | Rows out: 36 | Dropped: 5 (12.2%)
INFO Loaded 36 rows into fact_measurements
```

Run it a second time: the row count stays at **36** (the upsert on the primary key makes loads idempotent).

## Real API path

1. Get a free API key from OpenAQ (https://docs.openaq.org).
2. Copy `.env.example` to `.env` and set `OPENAQ_API_KEY=...` (`.env` is gitignored — never commit a real key).
3. Set your location IDs in `run_extract.py`, then:

```bash
python run_extract.py    # saves timestamped JSON to data/raw/
python run_pipeline.py   # loads the newest file in data/raw/
```

> **Important:** check the current OpenAQ v3 endpoint paths and parameter names in the official docs before running the API path — APIs change, and the real response fields should guide the transform renames in `transform/clean.py`.

## Data-quality rules

- Timestamps must parse as UTC; unparseable rows are dropped.
- Values must be numeric and within the valid PM2.5 range **0–1000 µg/m³**; missing, negative, or out-of-range rows are dropped.
- Duplicate `(location_name, measured_at_utc)` rows are removed (first occurrence kept).
- The loader additionally enforces uniqueness with the fact table's primary key, so reruns update in place instead of duplicating.
- Every run logs a quality report (`Rows in / out / dropped`), and warns if more than 20% of rows are dropped.

## Sample output

Locations ranked by average PM2.5 (Q3, from the sample run):

| location_name | avg_value | pollution_rank |
|---|---|---|
| Delhi - ITO | 145.0 | 1 |
| Mumbai - Bandra | 78.0 | 2 |
| Bengaluru - Silk Board | 62.0 | 3 |

Daily averages (`v_daily_avg`):

| location_name | measured_date | avg_value | readings |
|---|---|---|---|
| Bengaluru - Silk Board | 2026-12-01 | 60.88 | 8 |
| Bengaluru - Silk Board | 2026-12-02 | 64.25 | 4 |
| Delhi - ITO | 2026-12-01 | 143.88 | 8 |
| Delhi - ITO | 2026-12-02 | 147.25 | 4 |
| Mumbai - Bandra | 2026-12-01 | 76.88 | 8 |
| Mumbai - Bandra | 2026-12-02 | 80.25 | 4 |

Data-quality checks (`tests/check_quality.sql`) on the loaded sample data:

| check_name | result |
|---|---|
| row_count | 36 |
| null_values | 0 |
| out_of_range | 0 |

## Tests

```bash
pytest -v
```

```
test_load_is_idempotent PASSED
test_removes_duplicates_invalid_and_missing PASSED
test_timestamps_are_utc PASSED
3 passed
```

## Known limitations

- The OpenAQ endpoint paths/parameters follow the v3 docs at build time and may need checking against the current docs before live use.
- Single parameter (PM2.5) only; the valid range (0–1000) is tuned for PM2.5 in µg/m³.
- The committed sample dataset is generated sample data for demonstration, not live readings.
- SQLite is single-machine; `v_wow_change` compares against 7 daily rows ago per location (LAG 7 over the daily view), not a strict calendar 7-day difference if days are missing.

## What I'd do next

- Schedule daily runs with cron or GitHub Actions, with logging to `logs/`.
- Move the load step to PostgreSQL (via Docker) for multi-writer use.
- Incremental loads: track the last loaded timestamp and fetch only new data.
- A Streamlit dashboard over the SQL views, and CI running `pytest` on every push.

## License

MIT — see `LICENSE`.
