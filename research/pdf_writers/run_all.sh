#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
PY=".venv/bin/python"
"$PY" -m pytest -q research/pdf_writers/tests/test_geometry.py
"$PY" research/pdf_writers/src/run_validation.py --out research/pdf_writers/results
"$PY" research/pdf_writers/src/verify_results.py
"$PY" research/pdf_writers/src/make_figures.py
"$PY" research/pdf_writers/src/write_report.py
