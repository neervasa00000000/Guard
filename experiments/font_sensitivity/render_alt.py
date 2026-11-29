"""Render the alternate Liberation fonts. Writes only the path given as argv[1]."""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["VECLIB_MAXIMUM_THREADS"] = "1"

import numpy as np
from PIL import ImageFont, features


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


NAMES: list[str] = []


def render(job):
    font_name, size, path = job
    face = ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)
    boxes = np.array([face.getbbox(word, anchor="ls") for word in NAMES], dtype=np.int32)
    ascent, descent = face.getmetrics()
    return font_name, size, boxes, int(ascent), int(descent)


def main() -> None:
    out = Path(sys.argv[1])
    names_path = Path(sys.argv[2])
    sans = Path(sys.argv[3])
    mono = Path(sys.argv[4])
    if out.exists():
        raise SystemExit(f"refusing to overwrite {out}")
    import PIL

    if PIL.__version__ != "12.3.0" or not features.check("raqm"):
        raise SystemExit(
            f"RAQM gate failed: Pillow {PIL.__version__}, raqm={features.check('raqm')}"
        )
    versions = {
        "python": sys.version.split()[0],
        "pillow": PIL.__version__,
        "raqm": features.version("raqm"),
        "harfbuzz": features.version("harfbuzz"),
        "fribidi": features.version("fribidi"),
        "freetype2": features.version("freetype2"),
    }
    global NAMES
    NAMES = names_path.read_text().splitlines()
    names = NAMES
    if len(names) != 50000:
        raise SystemExit(f"expected 50000 names, got {len(names)}")
    # One-word gate before the full render. Same engine, same anchor.
    probe = ImageFont.truetype(str(sans), 16, layout_engine=ImageFont.Layout.RAQM)
    box = probe.getbbox(names[0], anchor="ls")
    if len(box) != 4:
        raise SystemExit(f"RAQM gate failed: getbbox returned {box}")
    jobs = []
    for font_name, path in (("LiberationSans", sans), ("LiberationMono", mono)):
        for size in (12, 16, 24):
            jobs.append((font_name, size, path))
    from multiprocessing import Pool

    with Pool(processes=min(len(jobs), os.cpu_count() or 1)) as pool:
        rendered = pool.map(render, jobs)
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez(
        out,
        font=np.array([item[0] for item in rendered]),
        size=np.array([item[1] for item in rendered]),
        bbox=np.stack([item[2] for item in rendered]),
        ascent=np.array([item[3] for item in rendered]),
        descent=np.array([item[4] for item in rendered]),
    )
    baseline_paths = {
        "DejaVuSans": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "DejaVuSerif": "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "LiberationSans": "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "LiberationSerif": "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
        "NotoSans": "/usr/share/fonts/truetype/sand-box/google/Noto Sans/NotoSans-VariableFont_wdth,wght.ttf",
        "LiberationMono": "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    }
    hashes = []
    for name, path in baseline_paths.items():
        file = Path(path)
        hashes.append({
            "role": "baseline",
            "font": name,
            "path": path,
            "sha256": sha256_file(file) if file.is_file() else "MISSING",
        })
    hashes.append({"role": "alternate", "font": "LiberationSans", "path": str(sans), "sha256": sha256_file(sans)})
    hashes.append({"role": "alternate", "font": "LiberationMono", "path": str(mono), "sha256": sha256_file(mono)})
    meta = {"versions": versions, "probe_bbox": list(box), "probe_name": names[0], "n_workers": os.cpu_count(), "hashes": hashes}
    Path(str(out) + ".json").write_text(json.dumps(meta, indent=2) + "\n")
    print("rendered", out)
    print(json.dumps(versions))


if __name__ == "__main__":
    main()
