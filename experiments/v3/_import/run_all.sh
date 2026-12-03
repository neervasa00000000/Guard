#!/bin/bash
# One command: rebuild geometry, gate, then P1a, P1b, P2a, P2b. Needs Python 3.12+, numpy, Pillow with RAQM,
# the six pinned fonts (E1_FONT_DIR or system paths) and the 2010 Census file at repo/data/census/.
# UNREDACT_DIR must point at a checkout of github.com/Alex-Gilbert/unredact (commit 196cc32 tested).
set -euo pipefail
cd "$(dirname "$0")"; NP=${NP:-$(nproc)}
mkdir -p out results logs
cp -n repo/results/class_policies/geom.npz repo/results/class_policies/geom_shipped.npz 2>/dev/null || true
python3 scripts/rebuild_geometry.py            2>&1 | tee logs/rebuild.log
python3 -c "import json,sys; d=json.load(open('out/geometry_check.json')); sys.exit(0 if all(d['identical'].values()) else 'geometry differs from shipped cache')"
python3 scripts/gate_2010.py                   2>&1 | tee logs/gate.log
python3 scripts/p1_metrics.py "$NP"            2>&1 | tee logs/p1a.log
python3 scripts/p2a_attackers.py "$NP"         2>&1 | tee logs/p2a.log
python3 scripts/p2b_unredact.py "$NP"          2>&1 | tee logs/p2b.log
python3 scripts/p1b_grid_reconcile.py "$NP"    2>&1 | tee logs/p1b.log
