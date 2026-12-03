#!/bin/sh
# One Spot CPU VM for item 1. Does not touch guard-v3-e2.
set -eu
PATH="/opt/homebrew/bin:$PATH"
export PATH
ROOT="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
REPO="$(CDPATH= cd -- "$ROOT/../../.." && pwd)"
. "$ROOT/env.sh"
VM=guard-v3-p1
RATE_AUD_PER_HOUR=0.26
HOURS_CAP=3
python3 - "$REPO/experiments/v3/spend.csv" "$RATE_AUD_PER_HOUR" "$HOURS_CAP" << 'PY'
import csv, math, sys
path, rate, hours = sys.argv[1:]
spent = 0.0
try:
    with open(path, newline="") as handle:
        for row in csv.DictReader(handle):
            spent += float(row["aud_list"])
except FileNotFoundError:
    pass
projected = math.ceil(float(rate) * float(hours) * 100) / 100
print(f"spent_aud {spent:.2f} projected_aud {projected:.2f}")
if spent + projected > 35:
    raise SystemExit("projected total would exceed AUD 35")
PY
if gcloud compute instances list --project="$PROJECT" --filter="name=$VM" --format="value(name)" | grep -q .; then
  echo "refusing: $VM already exists" >&2
  exit 2
fi
gcloud storage rm --recursive "gs://$BUCKET/runs/v3/p1/**" >/dev/null 2>&1 || true
STAGE=$(mktemp -d)
PACK=$(mktemp -t p1_pack.XXXXXX.tgz)
STARTUP=""
cleanup() {
  rm -rf "$STAGE" "$PACK"
  if [ -n "$STARTUP" ]; then rm -f "$STARTUP"; fi
}
trap cleanup EXIT
mkdir -p "$STAGE/scripts" "$STAGE/p1_ci" \
  "$STAGE/repo/experiments/class_policies" \
  "$STAGE/repo/experiments/v2/e5_benchmark" \
  "$STAGE/repo/experiments/v2/common" \
  "$STAGE/repo/research/main_sweep/data" \
  "$STAGE/repo/results/class_policies"
cp "$REPO/experiments/v3/_import/scripts/"*.py "$STAGE/scripts/"
cp "$REPO/experiments/v3/p1_ci/run_ci.py" "$STAGE/p1_ci/"
cp "$REPO/experiments/class_policies/classes.py" "$REPO/experiments/class_policies/class_policies.py" "$STAGE/repo/experiments/class_policies/"
cp "$REPO/experiments/v2/e5_benchmark/padme.py" "$REPO/experiments/v2/e5_benchmark/width_class.py" "$REPO/experiments/v2/e5_benchmark/baselines.py" "$STAGE/repo/experiments/v2/e5_benchmark/"
cp "$REPO/experiments/v2/common/metrics.py" "$REPO/experiments/v2/common/seeds.py" "$STAGE/repo/experiments/v2/common/"
cp "$REPO/research/main_sweep/lib.py" "$REPO/research/main_sweep/policies.py" "$STAGE/repo/research/main_sweep/"
cp "$REPO/research/main_sweep/data/fonts.json" "$STAGE/repo/research/main_sweep/data/"
cp "$REPO/results/class_policies/geom.npz" "$STAGE/repo/results/class_policies/geom.npz"
cp "$REPO/results/class_policies/geom.npz" "$STAGE/repo/results/class_policies/geom_shipped.npz"
# macOS tar adds Apple metadata; --no-xattrs keeps the Ubuntu tar quiet
tar --no-xattrs -C "$STAGE" -czf "$PACK" . 2>/dev/null || tar -C "$STAGE" -czf "$PACK" .
gcloud storage cp "$PACK" "gs://$BUCKET/inputs/v3/p1_pack.tgz"
START=$(date +%s)
STARTUP=$(write_startup "$ROOT/startup_p1.sh")
created_zone=""
delete_vm() {
  if [ -n "$created_zone" ]; then
    gcloud compute instances delete "$VM" --project="$PROJECT" --zone="$created_zone" --quiet >/dev/null 2>&1 || true
  fi
}
trap 'delete_vm; cleanup' EXIT
for zone in europe-west1-b europe-west1-c europe-west1-d; do
  echo "TRY spot $zone"
  if gcloud compute instances create "$VM" \
      --project="$PROJECT" --zone="$zone" --machine-type=c2d-highcpu-4 \
      --provisioning-model=SPOT --instance-termination-action=DELETE \
      --max-run-duration=3h --maintenance-policy=TERMINATE --no-address \
      --boot-disk-size=20GB --boot-disk-type=pd-balanced \
      --image-family=ubuntu-2404-lts-amd64 --image-project=ubuntu-os-cloud \
      --service-account="$SA" --scopes=https://www.googleapis.com/auth/devstorage.read_write \
      --metadata-from-file=startup-script="$STARTUP"; then
    created_zone=$zone
    break
  fi
done
if [ -z "$created_zone" ]; then
  echo "Spot refused. On-demand still fits the cap."
  for zone in europe-west1-b europe-west1-c europe-west1-d; do
    if gcloud compute instances create "$VM" \
        --project="$PROJECT" --zone="$zone" --machine-type=c2d-highcpu-4 \
        --provisioning-model=STANDARD --instance-termination-action=DELETE \
        --max-run-duration=3h --maintenance-policy=TERMINATE --no-address \
        --boot-disk-size=20GB --boot-disk-type=pd-balanced \
        --image-family=ubuntu-2404-lts-amd64 --image-project=ubuntu-os-cloud \
        --service-account="$SA" --scopes=https://www.googleapis.com/auth/devstorage.read_write \
        --metadata-from-file=startup-script="$STARTUP"; then
      created_zone=$zone
      break
    fi
  done
fi
if [ -z "$created_zone" ]; then
  echo "No CPU VM could be created." >&2
  exit 1
fi
echo "created $VM $created_zone"
mkdir -p "$REPO/experiments/v3/p1_ci"
last_change=$(date +%s)
last_hb=""
i=0
while [ "$i" -lt 360 ]; do
  if gcloud storage cat "gs://$BUCKET/runs/v3/p1/results.csv" > "$REPO/experiments/v3/p1_ci/results.csv" 2>/dev/null; then
    gcloud storage cp "gs://$BUCKET/runs/v3/p1/per_cell.csv" "$REPO/experiments/v3/p1_ci/per_cell.csv" >/dev/null
    END=$(date +%s)
    python3 - "$REPO/experiments/v3/spend.csv" "$START" "$END" "$created_zone" "$RATE_AUD_PER_HOUR" << 'PY'
import csv, math, sys
path, start, end, zone, rate = sys.argv[1:]
hours = (int(end) - int(start)) / 3600
aud = math.ceil(hours * float(rate) * 100) / 100
row = {"vm":"guard-v3-p1","machine_type":"c2d-highcpu-4","provisioning":"SPOT","zone":zone,
       "start_unix":start,"end_unix":end,"hours":f"{hours:.4f}","aud_list":f"{aud:.2f}",
       "note":"list price 0.26 AUD/h rounded up from 0.255868, 1 USD = 1.55 AUD"}
with open(path, "a", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(row))
    writer.writerow(row)
print(row)
PY
    echo "p1_pulled"
    exit 0
  fi
  if gcloud storage cat "gs://$BUCKET/runs/v3/p1/fail" > "$REPO/experiments/v3/p1_ci/fail" 2>/dev/null; then
    gcloud storage cp "gs://$BUCKET/runs/v3/p1/fail.log" "$REPO/experiments/v3/p1_ci/fail.log" >/dev/null 2>&1 || true
    echo "p1 failed" >&2
    exit 1
  fi
  hb=$(gcloud storage cat "gs://$BUCKET/runs/v3/p1/heartbeat" 2>/dev/null || true)
  now=$(date +%s)
  if [ -n "$hb" ] && [ "$hb" != "$last_hb" ]; then
    last_hb=$hb
    last_change=$now
  fi
  if [ $((now - last_change)) -gt 1200 ] && [ "$i" -gt 3 ]; then
    echo "no progress for 20 minutes" >&2
    exit 1
  fi
  sleep 30
  i=$((i + 1))
done
echo "p1 timed out" >&2
exit 1
