#!/bin/bash
# 2010 gate only. No other benchmark item runs in this VM.
set -u
export DEBIAN_FRONTEND=noninteractive
BUCKET="${GCP_PROJECT:?Set GCP_PROJECT to your Google Cloud project id}"
ROOT=/opt/guard
V3=$ROOT/v3
PY=$ROOT/py
FONT=$ROOT/fonts
mkdir -p "$V3" "$PY" "$FONT" "$ROOT/fribidi" /var/log
echo "boot $(date -u +%Y-%m-%dT%H:%M:%SZ)" > /var/log/gv3-gate.log
gcloud storage cp "gs://$BUCKET/runs/v3/gate/heartbeat" /tmp/hb 2>/dev/null || true
( while true; do
    date -u +%Y-%m-%dT%H:%M:%SZ > /tmp/gv3-heartbeat
    gcloud storage cp /tmp/gv3-heartbeat "gs://$BUCKET/runs/v3/gate/heartbeat" >/dev/null 2>&1 || true
    sleep 60
  done ) &
HB=$!

fail() {
  echo "FAIL $*" | tee -a /var/log/gv3-gate.log
  gcloud storage cp /var/log/gv3-gate.log "gs://$BUCKET/runs/v3/gate/fail.log" >/dev/null 2>&1 || true
  echo "$*" | gcloud storage cp - "gs://$BUCKET/runs/v3/gate/fail" >/dev/null 2>&1 || true
  kill "$HB" 2>/dev/null || true
  shutdown -h now
  exit 1
}

apt-get update >> /var/log/gv3-gate.log 2>&1 || fail "apt-get update"
apt-get install -y python3 python3-venv curl unzip ca-certificates >> /var/log/gv3-gate.log 2>&1 || fail "apt install"
cd /tmp
apt-get download libfribidi0 >> /var/log/gv3-gate.log 2>&1 || fail "fribidi download"
dpkg -x libfribidi0_*.deb "$ROOT/fribidi" || fail "fribidi unpack"
export LD_LIBRARY_PATH=$(echo "$ROOT/fribidi"/usr/lib/*)
python3 - << 'PY' > /tmp/wheels.txt || fail "pypi wheel lookup"
import json, urllib.request
want = (("numpy", "2.5.5"), ("pillow", "13.0.0"))
for pkg, ver in want:
    data = json.load(urllib.request.urlopen(f"https://pypi.org/pypi/{pkg}/{ver}/json", timeout=60))
    urls = [u["url"] for u in data["urls"]
            if "cp312" in u["filename"] and "manylinux" in u["filename"]
            and "x86_64" in u["filename"] and "i686" not in u["filename"]]
    urls.sort(key=lambda s: (0 if "manylinux_2_28" in s else 1, len(s)))
    if not urls:
        raise SystemExit(f"no cp312 wheel for {pkg} {ver}")
    print(urls[0])
PY
while read -r url; do
  curl -fsSL "$url" -o /tmp/wheel.whl || fail "wheel curl $url"
  unzip -q -o /tmp/wheel.whl -d "$PY" || fail "wheel unzip"
done < /tmp/wheels.txt
export PYTHONPATH=$PY
export E1_FONT_DIR=$FONT
python3 -c "import numpy,PIL; from PIL import features; print(numpy.__version__, PIL.__version__, features.check('raqm'), features.version('raqm'))" >> /var/log/gv3-gate.log 2>&1 || fail "import numpy/pillow"

gcloud storage cp "gs://$BUCKET/inputs/v3/gate_pack.tgz" /tmp/gate_pack.tgz >> /var/log/gv3-gate.log 2>&1 || fail "code download"
tar -xzf /tmp/gate_pack.tgz -C "$V3" || fail "untar"
mkdir -p "$V3/repo/data/census"
gcloud storage cp "gs://$BUCKET/inputs/bits/Names_2010Census.csv" "$V3/repo/data/census/Names_2010Census.csv" >> /var/log/gv3-gate.log 2>&1 || fail "census"
gcloud storage cp "gs://$BUCKET/inputs/fonts/*" "$FONT/" >> /var/log/gv3-gate.log 2>&1 || fail "fonts"
cd "$V3"
mkdir -p out results logs
cp -n repo/results/class_policies/geom.npz repo/results/class_policies/geom_shipped.npz
python3 scripts/rebuild_geometry.py >> /var/log/gv3-gate.log 2>&1 || fail "rebuild"
python3 -c "import json,sys; d=json.load(open('out/geometry_check.json')); sys.exit(0 if all(d['identical'].values()) else 1)" || fail "geometry differs"
python3 scripts/gate_2010.py >> /var/log/gv3-gate.log 2>&1 || fail "gate"
gcloud storage cp out/geometry_check.json out/gate_2010.json /var/log/gv3-gate.log "gs://$BUCKET/runs/v3/gate/" >> /var/log/gv3-gate.log 2>&1 || fail "upload"
kill "$HB" 2>/dev/null || true
date -u +%Y-%m-%dT%H:%M:%SZ | gcloud storage cp - "gs://$BUCKET/runs/v3/gate/done" >/dev/null 2>&1 || true
shutdown -h now
