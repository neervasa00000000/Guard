"""Census raster, supersampled widths, and kerning-off spans.

Name strings stay in memory. The file written here is integer widths.
"""
import io
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "fixes"))
import run_fixes
import v3lib as L
from e5_benchmark.padme import padme_array
from e5_benchmark.width_class import published_width


def _span_of(boxes):
    classes = L._mod("classes_render", L.REPO / "experiments/class_policies/classes.py")
    right, left_edge = classes.spans_from_bbox(boxes)
    _order, span = classes.order_narrow_to_wide(right, left_edge, 0)
    return span.astype(np.int64)


def _face(engine, name, size, kerning):
    layout = ImageFont.Layout.RAQM if kerning else ImageFont.Layout.BASIC
    face = ImageFont.truetype(str(engine.checked_font_path(name)), size, layout_engine=layout)
    _licence, _note, variant = engine.FONTS[name]
    if variant:
        face.set_variation_by_name(variant)
    return face


def _boxes(face, strings):
    return np.array([face.getbbox(word, anchor="ls") for word in strings], dtype=np.int32)


def _mask_width(face, text):
    mask = face.getmask(text, mode="L", anchor="ls")
    box = mask.getbbox()
    if box is None:
        return 0
    return int(box[2] - box[0])


def _scan_width(face, text):
    mask = face.getmask(text, mode="L", anchor="ls")
    box = mask.getbbox()
    if box is None:
        return 0
    gray = np.asarray(mask)
    if gray.ndim == 1:
        width, height = mask.size
        gray = gray.reshape((height, width))
    crop = gray[box[1]:box[3], box[0]:box[2]]
    padded = np.full((crop.shape[0] + 8, crop.shape[1] + 8), 255, dtype=np.uint8)
    padded[4:4 + crop.shape[0], 4:4 + crop.shape[1]] = crop
    image = Image.fromarray(padded, mode="L")
    image = image.filter(ImageFilter.GaussianBlur(radius=1))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=40)
    buffer.seek(0)
    loaded = np.asarray(Image.open(buffer).convert("L"))
    xs = np.nonzero(loaded < 250)[1]
    if xs.size == 0:
        return 0
    return int(xs.max() - xs.min() + 1)


def _rect_width(width, scan):
    image = Image.new("L", (int(width) + 16, 32), 255)
    draw = ImageDraw.Draw(image)
    draw.rectangle([8, 4, 8 + int(width) - 1, 27], fill=0)
    if scan:
        image = image.filter(ImageFilter.GaussianBlur(radius=1))
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=40)
        buffer.seek(0)
        image = Image.open(buffer).convert("L")
    xs = np.nonzero(np.asarray(image) < (250 if scan else 255))[1]
    if xs.size == 0:
        return 0
    return int(xs.max() - xs.min() + 1)


_WORKER = {}


def _init_worker(font_name, size, scan, strings):
    engine = L._mod("e1lib_worker", L.REPO / "research/main_sweep/lib.py")
    _WORKER["face"] = _face(engine, font_name, size, True)
    _WORKER["scan"] = scan
    _WORKER["strings"] = strings


def _one_width(index):
    text = _WORKER["strings"][index]
    face = _WORKER["face"]
    if _WORKER["scan"]:
        return _scan_width(face, text)
    return _mask_width(face, text)


def _name_widths(font_name, size, strings, scan, workers):
    with Pool(workers, initializer=_init_worker, initargs=(font_name, size, scan, strings)) as pool:
        return np.array(pool.map(_one_width, range(len(strings)), chunksize=250), dtype=np.int64)


def _defence_widths(published, scale, scan, cache):
    raster = np.rint(np.asarray(published, dtype=np.float64) * scale).astype(np.int64)
    measured = np.empty(raster.shape[0], dtype=np.int64)
    for width in np.unique(raster):
        key = (int(width), bool(scan))
        if key not in cache:
            cache[key] = _rect_width(int(width), scan) if int(width) > 0 else 0
        measured[raster == width] = cache[key]
    return measured


def main():
    groups = run_fixes.groups_from_spans()
    census = groups["census_2010"]
    run_fixes.gate_or_die(census, census[0]["prior"])
    engine = L._mod("e1lib_render", L.REPO / "research/main_sweep/lib.py")
    strings = engine.dict_surnames()["strings"]
    if len(strings) != census[0]["span"].shape[0]:
        raise SystemExit("surname count does not match the census spans")
    n = len(strings)
    cells = len(census)
    out = {
        "super2_exact": np.zeros((cells, n), dtype=np.int64),
        "super2_C8": np.zeros((cells, n), dtype=np.int64),
        "super2_C64": np.zeros((cells, n), dtype=np.int64),
        "super2_padme": np.zeros((cells, n), dtype=np.int64),
        "super4_exact": np.zeros((cells, n), dtype=np.int64),
        "super4_C8": np.zeros((cells, n), dtype=np.int64),
        "super4_C64": np.zeros((cells, n), dtype=np.int64),
        "super4_padme": np.zeros((cells, n), dtype=np.int64),
        "raster150_exact": np.zeros((cells, n), dtype=np.int64),
        "raster150_C8": np.zeros((cells, n), dtype=np.int64),
        "raster150_C64": np.zeros((cells, n), dtype=np.int64),
        "raster150_padme": np.zeros((cells, n), dtype=np.int64),
        "raster300_exact": np.zeros((cells, n), dtype=np.int64),
        "raster300_C8": np.zeros((cells, n), dtype=np.int64),
        "raster300_C64": np.zeros((cells, n), dtype=np.int64),
        "raster300_padme": np.zeros((cells, n), dtype=np.int64),
        "scan150_exact": np.zeros((cells, n), dtype=np.int64),
        "scan150_C8": np.zeros((cells, n), dtype=np.int64),
        "scan150_C64": np.zeros((cells, n), dtype=np.int64),
        "scan150_padme": np.zeros((cells, n), dtype=np.int64),
        "kern_on_span": np.zeros((cells, n), dtype=np.int64),
        "kern_off_span": np.zeros((cells, n), dtype=np.int64),
        "kern_on_C8": np.zeros((cells, n), dtype=np.int64),
        "kern_off_C8": np.zeros((cells, n), dtype=np.int64),
        "raster150_abs": np.zeros((cells, n), dtype=np.float32),
        "raster300_abs": np.zeros((cells, n), dtype=np.float32),
        "scan150_abs": np.zeros((cells, n), dtype=np.float32),
    }
    rect_cache = {}
    for index, cell in enumerate(census):
        on = _face(engine, cell["font"], cell["size"], True)
        off = _face(engine, cell["font"], cell["size"], False)
        on_span = _span_of(_boxes(on, strings))
        off_span = _span_of(_boxes(off, strings))
        if not np.array_equal(on_span, cell["span"]):
            raise SystemExit(f"RAQM span mismatch {cell['font']} {cell['size']}")
        out["kern_on_span"][index] = on_span
        out["kern_off_span"][index] = off_span
        out["kern_on_C8"][index] = published_width(on_span, 8)
        out["kern_off_C8"][index] = published_width(off_span, 8)
        for scale, prefix in ((2, "super2"), (4, "super4")):
            fine = _span_of(_boxes(_face(engine, cell["font"], cell["size"] * scale, True), strings))
            out[f"{prefix}_exact"][index] = fine
            out[f"{prefix}_C8"][index] = published_width(fine, 8 * scale)
            out[f"{prefix}_C64"][index] = published_width(fine, 64 * scale)
            out[f"{prefix}_padme"][index] = np.asarray(padme_array(fine), dtype=np.int64)
        c8 = published_width(cell["span"], 8)
        c64 = published_width(cell["span"], 64)
        pad = np.asarray(padme_array(cell["span"]), dtype=np.int64)
        for dpi, prefix, scan in ((150, "raster150", False), (300, "raster300", False), (150, "scan150", True)):
            scale = dpi / 72.0
            exact = _name_widths(cell["font"], cell["size"] * scale, strings, scan, 4)
            out[f"{prefix}_exact"][index] = exact
            out[f"{prefix}_C8"][index] = _defence_widths(c8, scale, scan, rect_cache)
            out[f"{prefix}_C64"][index] = _defence_widths(c64, scale, scan, rect_cache)
            out[f"{prefix}_padme"][index] = _defence_widths(pad, scale, scan, rect_cache)
            out[f"{prefix}_abs"][index] = np.abs(exact - np.rint(cell["span"] * scale))
        print(f"render cell {index} {cell['font']} {cell['size']}", flush=True)
    np.savez_compressed(HERE / "render_bits.npz", **out)
    print("render_wrote", flush=True)


if __name__ == "__main__":
    main()
