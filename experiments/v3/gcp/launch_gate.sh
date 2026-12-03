#!/bin/sh
# Launch one CPU VM for the 2010 gate, then delete it. Does not touch guard-v3-e2.
set -eu
PATH="/opt/homebrew/bin:$PATH"
export PATH
ROOT="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
REPO="$(CDPATH= cd -- "$ROOT/../../.." && pwd)"
PROJECT=guard-v2-k4m8q
PROJECT_NUMBER=99468976866
SA="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"
VM=guard-v3-gate
BUCKET=$PROJECT
REGION=europe-west1
START=$(date +%s)
# Published list price, C2D EMEA (europe-west1): core 0.032551 USD/h, RAM 0.004359 USD/GiB-h.
# c2d-highcpu-4 is 4 cores + 8 GiB = 0.165076 USD/h. At 1 USD = 1.55 AUD that is 0.255868 AUD/h,
# rounded up to 0.26 AUD/h.
RATE_AUD_PER_HOUR=0.26
HOURS_CAP=3
PROJ=$(python3 -c "import math; print(f'{math.ceil($RATE_AUD_PER_HOUR * $HOURS_CAP * 100) / 100:.2f}')")
echo "projected_aud $PROJ cap 35"
python3 -c "import sys; sys.exit(0 if float('$PROJ') <= 35 else 1)"

STAGE=$(mktemp -d)
cleanup_stage() { rm -rf "$STAGE"; }
trap cleanup_stage EXIT
mkdir -p \
  "$STAGE/scripts" \
  "$STAGE/repo/experiments/class_policies" \
  "$STAGE/repo/experiments/v2/e5_benchmark" \
  "$STAGE/repo/experiments/v2/common" \
  "$STAGE/repo/research/main_sweep/data" \
  "$STAGE/repo/results/class_policies"
cp "$REPO/experiments/v3/_import/scripts/"*.py "$STAGE/scripts/"
cp "$REPO/experiments/v3/_import/run_all.sh" "$STAGE/"
cp "$REPO/experiments/class_policies/classes.py" "$REPO/experiments/class_policies/class_policies.py" "$STAGE/repo/experiments/class_policies/"
cp "$REPO/experiments/v2/e5_benchmark/padme.py" "$REPO/experiments/v2/e5_benchmark/width_class.py" "$REPO/experiments/v2/e5_benchmark/baselines.py" "$STAGE/repo/experiments/v2/e5_benchmark/"
cp "$REPO/experiments/v2/common/metrics.py" "$REPO/experiments/v2/common/seeds.py" "$STAGE/repo/experiments/v2/common/"
cp "$REPO/research/main_sweep/lib.py" "$REPO/research/main_sweep/policies.py" "$STAGE/repo/research/main_sweep/"
cp "$REPO/research/main_sweep/data/fonts.json" "$STAGE/repo/research/main_sweep/data/"
cp "$REPO/results/class_policies/geom.npz" "$STAGE/repo/results/class_policies/geom.npz"
cp "$REPO/results/class_policies/geom.npz" "$STAGE/repo/results/class_policies/geom_shipped.npz"
PACK=$(mktemp -t gate_pack.XXXXXX.tgz)
tar -C "$STAGE" -czf "$PACK" .
gcloud storage cp "$PACK" "gs://$BUCKET/inputs/v3/gate_pack.tgz"
rm -f "$PACK"
gcloud storage cp "$ROOT/startup_gate.sh" "gs://$BUCKET/inputs/v3/startup_gate.sh"

if gcloud compute instances list --project="$PROJECT" --filter="name=$VM" --format="value(name)" | grep -q .; then
  echo "refusing: $VM already exists" >&2
  exit 2
fi
gcloud storage rm --recursive "gs://$BUCKET/runs/v3/gate/**" >/dev/null 2>&1 || true

created_zone=""
delete_vm() {
  if [ -n "$created_zone" ]; then
    gcloud compute instances delete "$VM" --project="$PROJECT" --zone="$created_zone" --quiet >/dev/null 2>&1 || true
  fi
}
trap 'delete_vm; cleanup_stage' EXIT

for zone in europe-west1-b europe-west1-c europe-west1-d; do
  echo "TRY spot $zone"
  if gcloud compute instances create "$VM" \
      --project="$PROJECT" \
      --zone="$zone" \
      --machine-type=c2d-highcpu-4 \
      --provisioning-model=SPOT \
      --instance-termination-action=DELETE \
      --max-run-duration=3h \
      --maintenance-policy=TERMINATE \
      --no-address \
      --boot-disk-size=20GB \
      --boot-disk-type=pd-balanced \
      --image-family=ubuntu-2404-lts-amd64 \
      --image-project=ubuntu-os-cloud \
      --service-account="$SA" \
      --scopes=https://www.googleapis.com/auth/devstorage.read_write \
      --metadata-from-file=startup-script="$ROOT/startup_gate.sh"; then
    created_zone=$zone
    MODEL=SPOT
    break
  fi
done

if [ -z "$created_zone" ]; then
  echo "Spot refused in europe-west1-b/c/d. On-demand projected AUD $PROJ is under the cap."
  for zone in europe-west1-b europe-west1-c europe-west1-d; do
    echo "TRY on-demand $zone"
    if gcloud compute instances create "$VM" \
        --project="$PROJECT" \
        --zone="$zone" \
        --machine-type=c2d-highcpu-4 \
        --provisioning-model=STANDARD \
        --instance-termination-action=DELETE \
        --max-run-duration=3h \
        --maintenance-policy=TERMINATE \
        --no-address \
        --boot-disk-size=20GB \
        --boot-disk-type=pd-balanced \
        --image-family=ubuntu-2404-lts-amd64 \
        --image-project=ubuntu-os-cloud \
        --service-account="$SA" \
        --scopes=https://www.googleapis.com/auth/devstorage.read_write \
        --metadata-from-file=startup-script="$ROOT/startup_gate.sh"; then
      created_zone=$zone
      MODEL=STANDARD
      break
    fi
  done
fi

if [ -z "$created_zone" ]; then
  echo "No CPU VM could be created." >&2
  exit 1
fi
echo "created $VM $MODEL $created_zone"

last_hb=""
last_change=$(date +%s)
i=0
while [ "$i" -lt 180 ]; do
  if gcloud storage cat "gs://$BUCKET/runs/v3/gate/gate_2010.json" > "$REPO/experiments/v3/gate/gate_2010.json" 2>/dev/null; then
    gcloud storage cp "gs://$BUCKET/runs/v3/gate/geometry_check.json" "$REPO/experiments/v3/gate/geometry_check.json" >/dev/null
    gcloud storage cp "gs://$BUCKET/runs/v3/gate/gv3-gate.log" "$REPO/experiments/v3/gate/gate.log" >/dev/null 2>&1 || true
    END=$(date +%s)
    python3 - "$REPO/experiments/v3/spend.csv" "$START" "$END" "$MODEL" "$created_zone" "$RATE_AUD_PER_HOUR" << 'PY'
import csv, sys
from pathlib import Path
path, start, end, model, zone, rate = sys.argv[1:]
hours = (int(end) - int(start)) / 3600.0
aud = hours * float(rate)
# round up to the cent
import math
aud = math.ceil(aud * 100) / 100.0
row = {
    "vm": "guard-v3-gate",
    "machine_type": "c2d-highcpu-4",
    "provisioning": model,
    "zone": zone,
    "start_unix": start,
    "end_unix": end,
    "hours": f"{hours:.4f}",
    "aud_list": f"{aud:.2f}",
    "note": "list price 0.26 AUD/h rounded up from 0.255868, 1 USD = 1.55 AUD",
}
file = Path(path)
new = not file.exists()
with file.open("a", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(row))
    if new:
        writer.writeheader()
    writer.writerow(row)
print(row)
PY
    echo "gate_pulled"
    exit 0
  fi
  if gcloud storage cat "gs://$BUCKET/runs/v3/gate/fail" > "$REPO/experiments/v3/gate/fail" 2>/dev/null; then
    gcloud storage cp "gs://$BUCKET/runs/v3/gate/fail.log" "$REPO/experiments/v3/gate/fail.log" >/dev/null 2>&1 || true
    echo "gate failed on the VM" >&2
    exit 1
  fi
  hb=$(gcloud storage cat "gs://$BUCKET/runs/v3/gate/heartbeat" 2>/dev/null || true)
  now=$(date +%s)
  if [ -n "$hb" ] && [ "$hb" != "$last_hb" ]; then
    last_hb=$hb
    last_change=$now
  fi
  if [ $((now - last_change)) -gt 1200 ] && [ "$i" -gt 2 ]; then
    echo "no progress for 20 minutes; deleting $VM" >&2
    exit 1
  fi
  sleep 30
  i=$((i + 1))
done
echo "gate timed out" >&2
exit 1
