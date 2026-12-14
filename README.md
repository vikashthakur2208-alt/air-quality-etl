# Air Quality ETL Pipeline (Python + SQL)

![CI](https://github.com/vikashthakur2208-alt/air-quality-etl/actions/workflows/ci.yml/badge.svg)

An end-to-end ETL pipeline that extracts air-quality (PM2.5) measurements, cleans and validates them, loads them into SQLite (or PostgreSQL) with idempotent upserts, and analyzes them with SQL views — with automated data-quality tests, CI, scheduled runs, and incremental loads.

> **Sample data notice:** all sample output in this README comes from the committed **generated demo dataset** (`data/sample_measurements.json`, 41 records for 3 locations, 5 of them intentionally dirty so the cleaning steps are demonstrable). These are not real readings.

## Architecture

```mermaid
flowchart LR
    A[OpenAQ API or sample JSON] --> B[Extract: raw JSON]
    B --> C[Transform: clean and validate]
    C --> D[Load: SQLite or Postgres upsert]
    D --> E[SQL views and analysis]
```

## What it does

1. **Extract** — fetches measurements from the OpenAQ API (`extract/openaq_client.py`, exponential-backoff retries) and saves untouched timestamped JSON to `data/raw/`, or falls back to the committed sample dataset.
2. **Transform** — flattens nested JSON, standardizes column names, parses timestamps as UTC, coerces values to numeric, drops invalid/out-of-range rows, and deduplicates (`transform/clean.py`). The cleaned frame is then validated against a **pandera** schema (`transform/validate.py`).
3. **Load** — stages cleaned rows in `stg_measurements`, then upserts into `fact_measurements` on the `(location_name, measured_at_utc)` primary key inside a single transaction (`load/sqlite_loader.py`, or `load/postgres_loader.py` for PostgreSQL). Rerunning the pipeline never duplicates rows.
4. **Incremental loads** — a `pipeline_meta` watermark table stores the last loaded `measured_at_utc`; `--incremental` loads only newer rows.
5. **Analyze** — SQL views for daily averages, worst hours, and week-over-week change, plus three analysis queries (`sql/views.sql`, `sql/analysis.sql`).
6. **Test** — pytest unit tests for cleaning, pandera validation, load idempotency, and incremental loads, plus SQL data-quality checks (`tests/`).

## Tech stack

- Python 3.10+, pandas, requests, python-dotenv, pandera, SQLAlchemy + psycopg2 (Postgres path)
- SQLite (built-in `sqlite3` module; the `sqlite3` CLI is optional for inspecting the DB)
- PostgreSQL 16 via Docker Compose (optional)
- PySpark (optional, `requirements-spark.txt` — needs a JDK)
- pytest, GitHub Actions (CI + scheduled pipeline)

## Project structure

```
air-quality-etl/
├── .github/workflows/
│   ├── ci.yml                # pytest on every push / pull request
│   └── schedule.yml          # daily scheduled pipeline run (cron)
├── extract/
│   ├── __init__.py
│   └── openaq_client.py      # OpenAQ API client with retries + raw saver
├── transform/
│   ├── __init__.py
│   ├── clean.py              # flatten, rename, validate, dedupe (pandas)
│   ├── spark_clean.py        # same cleaning rules in PySpark
│   └── validate.py           # quality report + pandera schema
├── load/
│   ├── __init__.py
│   ├── sqlite_loader.py      # staging table + idempotent upsert + watermark
│   └── postgres_loader.py    # same upsert/watermark behaviour on PostgreSQL
├── sql/
│   ├── schema.sql            # SQLite: staging + fact tables, PK, watermark
│   ├── postgres_schema.sql   # PostgreSQL equivalent
│   ├── views.sql             # v_daily_avg, v_worst_hours, v_wow_change
│   └── analysis.sql          # Q1-Q3 analysis queries
├── tests/
│   ├── __init__.py
│   ├── test_transform.py     # cleaning rules
│   ├── test_validate.py      # pandera schema accept/reject
│   ├── test_load.py          # SQLite load idempotency
│   ├── test_incremental.py   # watermark: 2nd incremental run adds 0 rows
│   └── check_quality.sql     # row count / nulls / out-of-range checks
├── scripts/
│   ├── run_scheduled.sh      # local cron-friendly runner
│   └── run_spark_transform.py# PySpark transform over a large demo dataset
├── data/
│   ├── sample_measurements.json   # committed generated demo data (no API key needed)
│   └── raw/                       # API extracts land here (gitignored)
├── docker-compose.yml        # PostgreSQL 16 for the --postgres path
├── logs/
│   ├── .gitkeep
│   └── pipeline.log          # (created on run, gitignored)
├── run_extract.py            # fetch from OpenAQ -> data/raw/
├── run_pipeline.py           # transform + load (falls back to sample data)
├── requirements.txt
├── requirements-spark.txt    # optional PySpark dependencies
├── .env.example              # copy to .env and add your key
└── .gitignore                # .venv/, logs/*.log, data/raw/, *.db, .env, ...
```

## Setup

```bash
git clone https://github.com/vikashthakur2208-alt/air-quality-etl.git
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

Actual log from the demo-data run:

```
INFO No files in data/raw/ — using committed sample data (.../data/sample_measurements.json)
INFO Rows in: 41 | Rows out: 36 | Dropped: 5 (12.2%)
INFO Loaded 36 rows into fact_measurements
```

Run it a second time: the row count stays at **36** (the upsert on the primary key makes loads idempotent).

### Incremental mode

```bash
python run_pipeline.py --incremental
```

The loader stores the newest loaded timestamp (`2026-12-02T18:00:00Z` for the demo data) in the `pipeline_meta` watermark table and only loads rows newer than it. Running incremental mode again on the same input logs:

```
INFO Loaded 0 rows into fact_measurements
```

### Logging

Every run writes to both the console and `logs/pipeline.log` (also uploaded as a workflow artifact by the scheduled GitHub Actions run). `scripts/run_scheduled.sh` wraps an incremental run for local cron use, e.g. `0 6 * * *` daily.

## PostgreSQL with Docker (optional)

```bash
docker compose up -d
DATABASE_URL=postgresql+psycopg2://airquality:airquality@localhost:5432/air_quality \
    python run_pipeline.py --postgres
```

`docker-compose.yml` runs Postgres 16 with a named volume and a `pg_isready` healthcheck. `load/postgres_loader.py` applies `sql/postgres_schema.sql`, stages rows, and upserts on the same `(location_name, measured_at_utc)` primary key, with the same watermark logic for `--incremental`.

> Status note: the compose file and loader were validated here (YAML parses; modules compile), but a live Postgres load was **not** run on the machine used to build this update because Docker was not available there.

## PySpark transform (optional)

`transform/spark_clean.py` mirrors the pandas cleaning rules (`transform/clean.py`) for Spark DataFrames, and `scripts/run_spark_transform.py` runs them over a generated demo dataset (default 1,000,000 rows, `--rows` to change):

```bash
pip install -r requirements-spark.txt   # also needs a JDK (Java 11/17) on PATH
python scripts/run_spark_transform.py --rows 1000000
```

> Status note: the PySpark code compiles but was **not executed** (verified 14 Dec 2026: Python 3.11 was present locally but no JDK/Java was available). It is kept out of the default `requirements.txt` and CI so the core pipeline stays light.

## Real API path

1. Get a free API key from OpenAQ (https://docs.openaq.org).
2. Copy `.env.example` to `.env` and set `OPENAQ_API_KEY=...` (`.env` is gitignored — never commit a real key).
3. Set your location IDs in `run_extract.py`, then:

```bash
python run_extract.py    # saves timestamped JSON to data/raw/
python run_pipeline.py   # loads the newest file in data/raw/
```

> **Important:** check the current OpenAQ v3 endpoint paths and parameter names in the official docs before running the API path — APIs change, and the real response fields should guide the transform renames in `transform/clean.py`.

## Scheduling and CI

- **CI** (`.github/workflows/ci.yml`): runs `pytest -v` on every push and pull request, then runs the pipeline twice (full + incremental) and asserts the fact table still holds 36 rows.
- **Scheduled pipeline** (`.github/workflows/schedule.yml`): daily cron (`0 6 * * *` UTC) plus manual dispatch; runs the pipeline in incremental mode, runs the SQL quality checks, and uploads `logs/pipeline.log` as an artifact. Honest scope: without an `OPENAQ_API_KEY` secret configured, the scheduled run processes the committed demo dataset. Verified 14 Dec 2026: local `pytest -v` 8 passed; pipeline Rows in 41 / out 36 / dropped 5, Loaded 36 on two full runs (fact table still 36), Loaded 0 on two `--incremental` runs, `COUNT(*)` = 36; GitHub CI passed and a manual Scheduled pipeline dispatch passed with the `pipeline-log` artifact present.

## Data-quality rules

- Timestamps must parse as UTC; unparseable rows are dropped.
- Values must be numeric and within the valid PM2.5 range **0–1000 µg/m³**; missing, negative, or out-of-range rows are dropped.
- Duplicate `(location_name, measured_at_utc)` rows are removed (first occurrence kept).
- After cleaning, a **pandera** schema (`transform/validate.py`) enforces column types (including a UTC timezone-aware timestamp), non-null values, and the 0–1000 range; invalid frames fail loudly instead of loading.
- The loader additionally enforces uniqueness with the fact table's primary key, so reruns update in place instead of duplicating.
- Every run logs a quality report (`Rows in / out / dropped`), and warns if more than 20% of rows are dropped.

## Sample output (generated demo data)

Locations ranked by average PM2.5 (Q3, recomputed from the loaded demo DB; Mumbai - Bandra is 936 ÷ 12 = **78.0**):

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

Data-quality checks (`tests/check_quality.sql`) on the loaded demo data:

| check_name | result |
|---|---|
| row_count | 36 |
| null_values | 0 |
| out_of_range | 0 |

## Tests

```bash
pytest -v
```

Actual result:

```
test_incremental_second_run_adds_zero PASSED
test_full_reload_still_idempotent PASSED
test_load_is_idempotent PASSED
test_removes_duplicates_invalid_and_missing PASSED
test_timestamps_are_utc PASSED
test_pandera_schema_accepts_clean_data PASSED
test_pandera_schema_rejects_out_of_range PASSED
test_pandera_schema_rejects_null PASSED
8 passed
```

## Known limitations

- The OpenAQ endpoint paths/parameters follow the v3 docs at build time and may need checking against the current docs before live use; the real API path is untested with a live key (verified 14 Dec 2026: no `.env`/API key on the verification machine), and the scheduled workflow runs on demo data unless an API key secret is configured.
- Single parameter (PM2.5) only; the valid range (0–1000) is tuned for PM2.5 in µg/m³.
- The committed sample dataset is generated demo data for demonstration, not live readings.
- SQLite is single-machine; the Postgres path is code written, not yet run (verified 14 Dec 2026: Docker/podman absent on the verification machine, so the `--postgres` load was not executed).
- The PySpark transform mirrors the pandas rules but is code written, not yet run (verified 14 Dec 2026: Python 3.11 was present locally but Java/JDK was absent, so the Spark run was not executed).
- `v_wow_change` compares against 7 daily rows ago per location (LAG 7 over the daily view), not a strict calendar 7-day difference if days are missing.

## License

MIT — see `LICENSE`.
