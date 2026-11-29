#!/bin/sh
# One-command archive rebuild. Same order as the Makefile, without calling make.
set -eu
cd "$(dirname "$0")/.."
PY="${PYTHON:-${PY:-python3}}"
"$PY" scripts/verify_inputs.py
"$PY" scripts/rebuild_pooled_summary.py --check
"$PY" scripts/regenerate_tables.py
"$PY" scripts/check_figures.py
"$PY" scripts/check_numbers.py
"$PY" scripts/check_no_old_versions.py
