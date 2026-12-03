#!/bin/bash
set -u
export DEBIAN_FRONTEND=noninteractive
BUCKET="${GCP_PROJECT:?Set GCP_PROJECT to your Google Cloud project id}"
ROOT=/opt/guard
V3=$ROOT/v3
PY=$ROOT/py
mkdir -p "$V3" "$PY"
( while true; do
    date -u +%Y-%m-%dT%H:%M:%SZ > /tmp/gv3-heartbeat
    gcloud storage cp /tmp/gv3-heartbeat "gs://$BUCKET/runs/v3/attackers/heartbeat" >/dev/null 2>&1 || true
    sleep 60
  done ) &
HB=$!
fail() {
  echo "FAIL $*" | tee -a /var/log/gv3-attackers.log
  gcloud storage cp /var/log/gv3-attackers.log "gs://$BUCKET/runs/v3/attackers/fail.log" >/dev/null 2>&1 || true
  echo "$*" | gcloud storage cp - "gs://$BUCKET/runs/v3/attackers/fail" >/dev/null 2>&1 || true
  kill "$HB" 2>/dev/null || true
  shutdown -h now
  exit 1
}
apt-get update >> /var/log/gv3-attackers.log 2>&1 || fail "apt-get update"
apt-get install -y python3 curl unzip ca-certificates >> /var/log/gv3-attackers.log 2>&1 || fail "apt install"
python3 - << 'PY' > /tmp/wheels.txt || fail "pypi wheel lookup"
import json, urllib.request
for pkg, ver in (("numpy", "2.5.5"), ("pillow", "13.0.0")):
    data = json.load(urllib.request.urlopen(f"https://pypi.org/pypi/{pkg}/{ver}/json", timeout=60))
    urls = [u["url"] for u in data["urls"] if "cp312" in u["filename"] and "manylinux" in u["filename"] and "x86_64" in u["filename"]]
    urls.sort(key=lambda s: (0 if "manylinux_2_28" in s else 1, len(s)))
    if not urls:
        raise SystemExit(pkg)
    print(urls[0])
PY
while read -r url; do
  curl -fsSL "$url" -o /tmp/wheel.whl || fail "wheel curl"
  unzip -q -o /tmp/wheel.whl -d "$PY" || fail "wheel unzip"
done < /tmp/wheels.txt
export PYTHONPATH=$PY
gcloud storage cp "gs://$BUCKET/inputs/v3/attackers_pack.tgz" /tmp/attackers_pack.tgz >> /var/log/gv3-attackers.log 2>&1 || fail "code download"
tar -xzf /tmp/attackers_pack.tgz -C "$V3" || fail "untar"
mkdir -p "$V3/out" "$V3/repo/data/census" "$V3/attackers"
gcloud storage cp "gs://$BUCKET/inputs/bits/Names_2010Census.csv" "$V3/repo/data/census/Names_2010Census.csv" >> /var/log/gv3-attackers.log 2>&1 || fail "census"
cp "$V3/repo/results/class_policies/geom_shipped.npz" "$V3/out/geom_rebuilt.npz"
cd "$V3"
python3 scripts/gate_2010.py >> /var/log/gv3-attackers.log 2>&1 || fail "gate"
python3 attackers/run_attackers.py 4 >> /var/log/gv3-attackers.log 2>&1 || fail "attackers"
gcloud storage cp attackers/results.csv attackers/noisy_summary.csv attackers/truncated_summary.csv attackers/size_unknown_summary.csv attackers/noisy_per_cell.csv attackers/truncated_per_cell.csv attackers/size_unknown_per_font.csv /var/log/gv3-attackers.log "gs://$BUCKET/runs/v3/attackers/" >> /var/log/gv3-attackers.log 2>&1 || fail "upload"
kill "$HB" 2>/dev/null || true
date -u +%Y-%m-%dT%H:%M:%SZ | gcloud storage cp - "gs://$BUCKET/runs/v3/attackers/done" >/dev/null 2>&1 || true
shutdown -h now
