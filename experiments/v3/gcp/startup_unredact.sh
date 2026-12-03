#!/bin/bash
set -u
export DEBIAN_FRONTEND=noninteractive
BUCKET="${GCP_PROJECT:?Set GCP_PROJECT to your Google Cloud project id}"
ROOT=/opt/guard
V3=$ROOT/v3
PY=$ROOT/py
FONT=$ROOT/fonts
COMMIT=196cc322d980666782e23a6e26aba9712ca4c6d1
mkdir -p "$V3" "$PY" "$FONT" "$ROOT/fribidi"
( while true; do
    date -u +%Y-%m-%dT%H:%M:%SZ > /tmp/gv3-heartbeat
    gcloud storage cp /tmp/gv3-heartbeat "gs://$BUCKET/runs/v3/unredact/heartbeat" >/dev/null 2>&1 || true
    sleep 60
  done ) &
HB=$!
fail() {
  echo "FAIL $*" | tee -a /var/log/gv3-unredact.log
  gcloud storage cp /var/log/gv3-unredact.log "gs://$BUCKET/runs/v3/unredact/fail.log" >/dev/null 2>&1 || true
  echo "$*" | gcloud storage cp - "gs://$BUCKET/runs/v3/unredact/fail" >/dev/null 2>&1 || true
  kill "$HB" 2>/dev/null || true
  shutdown -h now
  exit 1
}
apt-get update >> /var/log/gv3-unredact.log 2>&1 || fail "apt-get update"
apt-get install -y python3 curl unzip ca-certificates git >> /var/log/gv3-unredact.log 2>&1 || fail "apt install"
cd /tmp
apt-get download libfribidi0 >> /var/log/gv3-unredact.log 2>&1 || fail "fribidi download"
dpkg -x libfribidi0_*.deb "$ROOT/fribidi" || fail "fribidi unpack"
export LD_LIBRARY_PATH=$(echo "$ROOT/fribidi"/usr/lib/*)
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
export E1_FONT_DIR=$FONT
export UNREDACT_DIR=/opt/unredact
rm -rf "$UNREDACT_DIR"
git clone https://github.com/Alex-Gilbert/unredact.git "$UNREDACT_DIR" >> /var/log/gv3-unredact.log 2>&1 || fail "clone unredact"
git -C "$UNREDACT_DIR" checkout "$COMMIT" >> /var/log/gv3-unredact.log 2>&1 || fail "checkout unredact"
test "$(git -C "$UNREDACT_DIR" rev-parse HEAD)" = "$COMMIT" || fail "unredact commit mismatch"
gcloud storage cp "gs://$BUCKET/inputs/v3/unredact_pack.tgz" /tmp/unredact_pack.tgz >> /var/log/gv3-unredact.log 2>&1 || fail "code download"
tar -xzf /tmp/unredact_pack.tgz -C "$V3" || fail "untar"
mkdir -p "$V3/out" "$V3/repo/data/census" "$V3/unredact"
gcloud storage cp "gs://$BUCKET/inputs/bits/Names_2010Census.csv" "$V3/repo/data/census/Names_2010Census.csv" >> /var/log/gv3-unredact.log 2>&1 || fail "census"
gcloud storage cp "gs://$BUCKET/inputs/fonts/*" "$FONT/" >> /var/log/gv3-unredact.log 2>&1 || fail "fonts"
cp "$V3/repo/results/class_policies/geom_shipped.npz" "$V3/out/geom_rebuilt.npz"
cd "$V3"
python3 scripts/gate_2010.py >> /var/log/gv3-unredact.log 2>&1 || fail "gate"
python3 unredact/run_unredact.py 4 >> /var/log/gv3-unredact.log 2>&1 || fail "unredact"
gcloud storage cp unredact/results.csv unredact/per_cell.csv /var/log/gv3-unredact.log "gs://$BUCKET/runs/v3/unredact/" >> /var/log/gv3-unredact.log 2>&1 || fail "upload"
rm -rf "$UNREDACT_DIR"
kill "$HB" 2>/dev/null || true
date -u +%Y-%m-%dT%H:%M:%SZ | gcloud storage cp - "gs://$BUCKET/runs/v3/unredact/done" >/dev/null 2>&1 || true
shutdown -h now
