#!/usr/bin/env bash
# Local scheduled runner (cron-friendly). Runs one pipeline pass and
# appends to logs/pipeline.log (run_pipeline.py also logs to that file).
#
# Example crontab (daily 06:00):
#   0 6 * * * cd /path/to/air-quality-etl && bash scripts/run_scheduled.sh
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p logs
PYTHON_BIN="${PYTHON_BIN:-python}"
"$PYTHON_BIN" run_pipeline.py --incremental 2>&1 | tee -a logs/pipeline.log
