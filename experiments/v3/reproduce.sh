#!/bin/bash
# Recompute the v3 tables.
#   bash experiments/v3/reproduce.sh          prints the commands
#   GUARD_V3_RUN=1 bash experiments/v3/reproduce.sh gcp
# launches one Spot c2d-highcpu-4 at a time. Each VM deletes itself.
# Leave guard-v3-e2 alone. The list-price cap in the launchers is AUD 35.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
export PATH="/opt/homebrew/bin:${PATH}"

if [[ "${1:-}" != "gcp" || "${GUARD_V3_RUN:-}" != "1" ]]; then
  cat << 'EOF'
GCP, one machine at a time, from the repo root:

  bash experiments/v3/gcp/launch_names.sh
  bash experiments/v3/gcp/launch_job.sh ablations
  bash experiments/v3/gcp/launch_job.sh attackers
  bash experiments/v3/gcp/launch_job.sh unredact
  bash experiments/v3/gcp/launch_job.sh benchmark

Set GUARD_V3_RUN=1 and pass gcp to run that sequence.
A local cached score needs NumPy and results/class_policies/geom.npz.
A local render needs the six study fonts, Pillow 13.0.0, and RAQM 0.11.0.
EOF
  exit 0
fi

bash experiments/v3/gcp/launch_names.sh
bash experiments/v3/gcp/launch_job.sh ablations
bash experiments/v3/gcp/launch_job.sh attackers
bash experiments/v3/gcp/launch_job.sh unredact
bash experiments/v3/gcp/launch_job.sh benchmark
