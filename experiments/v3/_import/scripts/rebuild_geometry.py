"""Rebuild the V1 full-list geometry (18 cells x 50,000 surnames) from the pinned fonts and the Census file.
Writes out/geom_rebuilt.npz and compares it with the shipped V1 cache. Names are never written."""
import os, sys, json, hashlib, importlib.util
from pathlib import Path
from multiprocessing import Pool
import numpy as np
V3 = Path(__file__).resolve().parents[1]
REPO = V3 / "repo"
os.environ["E1_CENSUS"] = str(REPO / "data/census/Names_2010Census.csv")
os.environ.setdefault("E1_OUTPUT", str(V3 / "out/e1tmp"))
def lib():
    spec = importlib.util.spec_from_file_location("e1lib_v3", REPO / "research/main_sweep/lib.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def render(spec):
    name, size = spec
    E = lib(); face = E.font(name, size)
    strings = E.dict_surnames()["strings"]
    bb = np.array([face.getbbox(w, anchor="ls") for w in strings], dtype=np.int32)
    a, d = face.getmetrics()
    return name, size, bb, a, d
if __name__ == "__main__":
    E = lib()
    assert E.sha256(E.CENSUS) == E.FULL_CENSUS_SHA, "census hash"
    import PIL; from PIL import features
    print("Pillow", PIL.__version__, "raqm", features.version("raqm"))
    shipped = np.load(REPO / "results/class_policies/geom_shipped.npz")
    specs = list(zip(shipped["font"].tolist(), [int(s) for s in shipped["size"]]))
    with Pool(min(18, os.cpu_count())) as p: res = p.map(render, specs)
    out = V3 / "out/geom_rebuilt.npz"
    np.savez(out, font=np.array([r[0] for r in res]), size=np.array([r[1] for r in res]),
             bbox=np.stack([r[2] for r in res]), ascent=np.array([r[3] for r in res]), descent=np.array([r[4] for r in res]))
    rb = np.load(out)
    same = {k: bool(np.array_equal(rb[k], shipped[k])) for k in ("font","size","bbox","ascent","descent")}
    diff_rows = int((rb["bbox"] != shipped["bbox"]).any(axis=2).sum())
    print("identical to shipped cache:", same, "differing name-cells:", diff_rows)
    json.dump({"pillow": PIL.__version__, "raqm": features.version("raqm"), "identical": same, "differing_name_cells": diff_rows,
               "sha256_rebuilt": hashlib.sha256(out.read_bytes()).hexdigest()}, open(V3/"out/geometry_check.json","w"), indent=1)
