#!/bin/bash
# Spot-only launcher. Usage: launch_job.sh ablations|attackers|unredact|benchmark|fixes
# Does not touch guard-v3-e2 and does not create an on-demand VM.
set -eu
JOB=${1:?job name}
case "$JOB" in
  ablations|attackers|unredact|benchmark|fixes) ;;
  *) echo "unknown job $JOB" >&2; exit 2 ;;
esac
PATH="/opt/homebrew/bin:$PATH"
export PATH
ROOT="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
REPO="$(CDPATH= cd -- "$ROOT/../../.." && pwd)"
. "$ROOT/env.sh"
VM="guard-v3-$JOB"
RATE_AUD_PER_HOUR=0.26
HOURS_CAP=3
BUDGET=35
if [ "$JOB" = "fixes" ]; then
  BUDGET=10
fi
python3 - "$REPO/experiments/v3/spend.csv" "$RATE_AUD_PER_HOUR" "$HOURS_CAP" "$BUDGET" << 'PY'
import csv, math, sys
path, rate, hours, budget = sys.argv[1:]
spent = 0.0
with open(path, newline="") as handle:
    for row in csv.DictReader(handle):
        spent += float(row["aud_list"])
projected = math.ceil(float(rate) * float(hours) * 100) / 100
print(f"spent_aud {spent:.2f} projected_aud {projected:.2f} budget_aud {float(budget):.2f}")
if spent + projected > float(budget):
    raise SystemExit(f"projected total would exceed AUD {budget}")
PY
if gcloud compute instances list --project="$PROJECT" --filter="name=($VM OR guard-v3-e2 OR guard-v3-names)" --format="value(name,status)"; then
  :
fi
if gcloud compute instances list --project="$PROJECT" --filter="name=$VM" --format="value(name)" | grep -q .; then
  echo "refusing: $VM already exists" >&2
  exit 2
fi
# One extra 4-vCPU machine while the language-model machine is up.
others=$(gcloud compute instances list --project="$PROJECT" --filter="name!=guard-v3-e2 AND status=RUNNING" --format="value(name)")
if [ -n "$others" ]; then
  echo "refusing: another VM is still running: $others" >&2
  exit 2
fi
gcloud storage rm --recursive "gs://$BUCKET/runs/v3/$JOB/**" >/dev/null 2>&1 || true
STAGE=$(mktemp -d)
PACK=$(mktemp -t "${JOB}_pack.XXXXXX.tgz")
created_zone=""
spend_written=""
STARTUP=""
cleanup() {
  rm -rf "$STAGE" "$PACK"
  if [ -n "$STARTUP" ]; then rm -f "$STARTUP"; fi
}
write_spend() {
  if [ -n "$created_zone" ] && [ -z "$spend_written" ]; then
    END=$(date +%s)
    python3 - "$REPO/experiments/v3/spend.csv" "$START" "$END" "$created_zone" "$RATE_AUD_PER_HOUR" "$VM" "$1" << 'PY' || echo "spend row failed" >&2
import csv, math, sys
path, start, end, zone, rate, vm, note = sys.argv[1:]
hours = (int(end) - int(start)) / 3600
aud = math.ceil(hours * float(rate) * 100) / 100
if aud < 0.01:
    aud = 0.01
row = {"vm": vm, "machine_type": "c2d-highcpu-4", "provisioning": "SPOT", "zone": zone,
       "start_unix": start, "end_unix": end, "hours": f"{hours:.4f}", "aud_list": f"{aud:.2f}",
       "note": note}
with open(path, "a", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(row))
    writer.writerow(row)
print(row)
PY
    spend_written=1
  fi
}
delete_vm() {
  if [ -n "$created_zone" ]; then
    gcloud compute instances delete "$VM" --project="$PROJECT" --zone="$created_zone" --quiet >/dev/null 2>&1 || true
  fi
}
trap 'write_spend "list price 0.26 AUD/h rounded up; wall clock from launcher start through exit"; delete_vm; cleanup' EXIT
mkdir -p "$STAGE/scripts" "$STAGE/$JOB" \
  "$STAGE/repo/experiments/class_policies" \
  "$STAGE/repo/experiments/v2/e5_benchmark" \
  "$STAGE/repo/experiments/v2/common" \
  "$STAGE/repo/research/main_sweep/data" \
  "$STAGE/repo/results/class_policies"
cp "$REPO/experiments/v3/_import/scripts/"*.py "$STAGE/scripts/"
cp "$REPO/experiments/v3/$JOB/"*.py "$STAGE/$JOB/"
cp "$REPO/experiments/class_policies/classes.py" "$REPO/experiments/class_policies/class_policies.py" "$STAGE/repo/experiments/class_policies/"
cp "$REPO/experiments/v2/e5_benchmark/padme.py" "$REPO/experiments/v2/e5_benchmark/width_class.py" "$REPO/experiments/v2/e5_benchmark/baselines.py" "$STAGE/repo/experiments/v2/e5_benchmark/"
cp "$REPO/experiments/v2/common/metrics.py" "$REPO/experiments/v2/common/seeds.py" "$STAGE/repo/experiments/v2/common/"
cp "$REPO/research/main_sweep/lib.py" "$REPO/research/main_sweep/policies.py" "$STAGE/repo/research/main_sweep/"
cp "$REPO/research/main_sweep/data/fonts.json" "$STAGE/repo/research/main_sweep/data/"
cp "$REPO/results/class_policies/geom.npz" "$STAGE/repo/results/class_policies/geom.npz"
cp "$REPO/results/class_policies/geom.npz" "$STAGE/repo/results/class_policies/geom_shipped.npz"
if [ "$JOB" = "fixes" ]; then
  mkdir -p "$STAGE/name_lists"
  cp "$REPO/experiments/v3/name_lists/run_lists.py" "$STAGE/name_lists/run_lists.py"
  cp "$REPO/experiments/v3/verify_numbers.py" "$STAGE/verify_numbers.py"
fi
tar --no-xattrs -C "$STAGE" -czf "$PACK" . 2>/dev/null || COPYFILE_DISABLE=1 tar -C "$STAGE" -czf "$PACK" .
gcloud storage cp "$PACK" "gs://$BUCKET/inputs/v3/${JOB}_pack.tgz"
START=$(date +%s)
STARTUP=$(write_startup "$ROOT/startup_$JOB.sh")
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
  echo "Spot refused in europe-west1-b/c/d. No on-demand VM was created." >&2
  exit 1
fi
echo "created $VM $created_zone"
mkdir -p "$REPO/experiments/v3/$JOB"
last_change=$(date +%s)
last_hb=""
i=0
while [ "$i" -lt 360 ]; do
  tmp=$(mktemp)
  if gcloud storage cat "gs://$BUCKET/runs/v3/$JOB/results.csv" > "$tmp" 2>/dev/null; then
    mv "$tmp" "$REPO/experiments/v3/$JOB/results.csv"
    gcloud storage cp "gs://$BUCKET/runs/v3/$JOB/*.csv" "$REPO/experiments/v3/$JOB/" >/dev/null
    gcloud storage cp "gs://$BUCKET/runs/v3/$JOB/*.npz" "$REPO/experiments/v3/$JOB/" >/dev/null 2>&1 || true
    gcloud storage cp "gs://$BUCKET/runs/v3/$JOB/*.json" "$REPO/experiments/v3/$JOB/" >/dev/null 2>&1 || true
    if [ -f "$REPO/experiments/v3/$JOB/NUMBERS_LOCK.csv" ]; then
      cp "$REPO/experiments/v3/$JOB/NUMBERS_LOCK.csv" "$REPO/experiments/v3/NUMBERS_LOCK.csv"
    fi
    gcloud storage cp "gs://$BUCKET/runs/v3/$JOB/gv3-$JOB.log" "$REPO/experiments/v3/$JOB/run.log" >/dev/null 2>&1 || true
    write_spend "$JOB; list price 0.26 AUD/h rounded up; wall clock from launcher start through result pull"
    echo "${JOB}_pulled"
    exit 0
  fi
  rm -f "$tmp"
  tmp=$(mktemp)
  if gcloud storage cat "gs://$BUCKET/runs/v3/$JOB/fail" > "$tmp" 2>/dev/null; then
    mv "$tmp" "$REPO/experiments/v3/$JOB/fail"
    gcloud storage cp "gs://$BUCKET/runs/v3/$JOB/fail.log" "$REPO/experiments/v3/$JOB/fail.log" >/dev/null 2>&1 || true
    echo "$JOB failed" >&2
    exit 1
  fi
  rm -f "$tmp"
  hb=$(gcloud storage cat "gs://$BUCKET/runs/v3/$JOB/heartbeat" 2>/dev/null || true)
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
echo "$JOB timed out" >&2
exit 1
