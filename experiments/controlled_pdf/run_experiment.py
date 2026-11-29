#!/usr/bin/env python3
"""Born-digital synthetic PDFs and a realistic box attacker.

Choices in PREREG.md are fixed. The script stops at the first failed gate.
"""
import csv, hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

import numpy as np

SEED = 20270228
ROOT = Path(__file__).resolve().parents[1]
MAIN = Path("{repo}")
OUT = ROOT / "results_real_pdf"
FONT_DIR = Path(os.environ.get(
    "E1_FONT_DIR",
    MAIN / "research/original_names/fonts" if (MAIN / "research/original_names/fonts").is_dir()
    else ROOT / "fonts"))
CENSUS = Path(os.environ.get(
    "E1_CENSUS",
    MAIN / "research/bland_compare/inputs/Names_2010Census.csv"
    if (MAIN / "research/bland_compare/inputs/Names_2010Census.csv").is_file()
    else ROOT / "census/Names_2010Census.csv"))
GUARD1 = Path(os.environ.get("GUARD1_ROOT", MAIN / "Guard-1" if (MAIN / "Guard-1").is_dir() else ROOT / "vendor/Guard-1"))

os.environ["E1_CENSUS"] = str(CENSUS)
os.environ["E1_FONT_DIR"] = str(FONT_DIR)
os.environ["E1_OUTPUT"] = str(OUT / "e1_cache")
sys.path.insert(0, str(ROOT / "research/main_sweep"))

PT_PER_PX = 72 / 96
GRID_PT = 16 * PT_PER_PX
C_PT = 128 * PT_PER_PX
TOL_PT = PT_PER_PX
FIELD_PT = 180.0
K_NAMES = 10
PAGE = (612.0, 792.0)
HELD_OUT = ("LiberationMono", "NotoSans")
LIBRARY = ("DejaVuSans", "DejaVuSerif", "LiberationSans", "LiberationSerif")
FONTS = LIBRARY + HELD_OUT
SIZES = (9, 10, 12)
WRITERS = ("libreoffice", "reportlab", "pymupdf")
TEMPLATES = ("form", "letter", "table")
POLICIES = ("none", "exact", "grid", "start", "field", "knames")
BOXED = ("exact", "grid", "start", "field", "knames")
FAMILY = {
    "DejaVuSans": "DejaVu Sans",
    "DejaVuSerif": "DejaVu Serif",
    "LiberationSans": "Liberation Sans",
    "LiberationSerif": "Liberation Serif",
    "LiberationMono": "Liberation Mono",
    "NotoSans": "Noto Sans",
}
FILLER = (
    "The clerk filed the form on Monday.",
    "A copy was sent to the listed address.",
    "The hearing date is still open.",
    "No other party signed this page.",
    "The line above is the only name field.",
)
FILLER_WORDS = {word.casefold() for line in FILLER for word in re.findall(r"[A-Za-z]+", line)}
FILLER_WORDS.update({"surname", "applicant", "complete"})


def fail(gate, detail):
    OUT.mkdir(parents=True, exist_ok=True)
    text = f"Gate {gate} failed.\n\n{detail}\n"
    (OUT / "GATE_FAILURE.md").write_text(text)
    raise SystemExit(text)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_e1():
    import lib
    lib.check_render_inputs()
    return e1lib


def dictionary(e1):
    data = e1.dict_surnames()
    prior = np.asarray(data["p"], dtype=np.float64)
    logp = np.log2(prior)
    return data["strings"], prior, logp


def eligible_indices(names):
    return [i for i, name in enumerate(names) if name.casefold() not in FILLER_WORDS]


def assignment(names):
    rng = np.random.default_rng(SEED)
    order = rng.permutation(eligible_indices(names))[:300]
    pages = []
    for slot, index in enumerate(order.tolist()):
        pages.append({
            "page_id": slot,
            "target_index": int(index),
            "surname": names[index],
            "split": "dev" if slot < 60 else "test",
            "writer": WRITERS[slot % 3],
            "template": TEMPLATES[(slot // 3) % 3],
            "font": FONTS[slot % 6],
            "size_pt": SIZES[(slot // 9) % 3],
            "held_out": FONTS[slot % 6] in HELD_OUT,
        })
    return pages


def stage0_pages(pages):
    chosen, counts = [], {font: 0 for font in FONTS}
    for page in pages:
        if page["split"] != "dev" or counts[page["font"]] >= 2:
            continue
        chosen.append(page)
        counts[page["font"]] += 1
        if len(chosen) == 12:
            break
    if len(chosen) != 12:
        fail("stage0-sample", f"Could not take two development pages of each font. Counts {counts}.")
    return chosen


def lines_for(template, surname):
    if template == "form":
        head = f"Surname: {surname}"
    elif template == "letter":
        head = f"The applicant is {surname} and the form is complete."
    elif template == "table":
        head = surname
    else:
        raise ValueError(template)
    return [head, *FILLER]


def font_file(e1, name):
    return Path(e1.checked_font_path(name))


def write_reportlab(path, e1, spec):
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas
    key = spec["font"]
    if key not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(key, str(font_file(e1, spec["font"]))))
    pdf = canvas.Canvas(str(path), pagesize=PAGE)
    y = PAGE[1] - 72
    for line in lines_for(spec["template"], spec["surname"]):
        pdf.setFont(key, spec["size_pt"])
        pdf.drawString(72, y, line)
        y -= spec["size_pt"] + 8
    pdf.save()


def write_pymupdf(path, e1, spec):
    import pymupdf
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE[0], height=PAGE[1])
    page.insert_font(fontname="Body", fontfile=str(font_file(e1, spec["font"])))
    y = 72
    for line in lines_for(spec["template"], spec["surname"]):
        page.insert_text((72, y), line, fontname="Body", fontsize=spec["size_pt"])
        y += spec["size_pt"] + 8
    doc.save(path)
    doc.close()


def write_libreoffice(path, e1, spec):
    family = FAMILY[spec["font"]]
    size = spec["size_pt"]
    body = []
    for line in lines_for(spec["template"], spec["surname"]):
        escaped = (line.replace("&", "&amp;").replace("<", "&lt;"))
        body.append(
            f'<text:p text:style-name="Body">{escaped}</text:p>'
        )
    fodt = f'''<?xml version="1.0" encoding="UTF-8"?>
<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
 xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
 office:mimetype="application/vnd.oasis.opendocument.text" office:version="1.3">
<office:font-face-decls>
<style:font-face style:name="{family}" svg:font-family="{family}"/>
</office:font-face-decls>
<office:styles>
<style:style style:name="Body" style:family="paragraph">
<style:text-properties style:font-name="{family}" fo:font-size="{size}pt"/>
</style:style>
</office:styles>
<office:body><office:text>
{''.join(body)}
</office:text></office:body></office:document>
'''
    work = Path("/tmp/guard-realpdf-lo")
    work.mkdir(parents=True, exist_ok=True)
    src = work / f"{path.stem}.fodt"
    src.write_text(fodt)
    profile = work / f"profile-{path.stem}"
    cmd = [
        "soffice", "--headless", "--norestore",
        f"-env:UserInstallation=file://{profile}",
        "--convert-to", "pdf", "--outdir", str(path.parent), str(src),
    ]
    run = subprocess.run(cmd, capture_output=True, text=True)
    made = path.parent / f"{path.stem}.pdf"
    if run.returncode != 0 or not made.is_file():
        fail("libreoffice", f"soffice failed for {src.name}.\n{run.stdout}\n{run.stderr}")
    if made != path:
        made.replace(path)


def write_source(path, e1, spec):
    path.parent.mkdir(parents=True, exist_ok=True)
    if spec["writer"] == "reportlab":
        write_reportlab(path, e1, spec)
    elif spec["writer"] == "pymupdf":
        write_pymupdf(path, e1, spec)
    elif spec["writer"] == "libreoffice":
        write_libreoffice(path, e1, spec)
    else:
        fail("writer", f"Unknown writer {spec['writer']}")


def normalise_font(value):
    value = re.sub(r"^[A-Z]{6}\+", "", value or "")
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def recognise(span_font):
    key = normalise_font(span_font)
    for name, family in FAMILY.items():
        if key == normalise_font(name) or key == normalise_font(family):
            return name
    return None


def pymupdf_font(path):
    import pymupdf
    return pymupdf.Font(fontfile=str(path))


def advance(face, text, size):
    return float(face.text_length(text, fontsize=size))


def width_table(e1, font_name, size):
    face = pymupdf_font(font_file(e1, font_name))
    names, prior, logp = dictionary(e1)
    widths = np.array([advance(face, name, size) for name in names], dtype=np.float64)
    return face, widths


def published_widths(widths, policy):
    if policy == "exact":
        return widths.copy()
    if policy == "grid":
        return np.ceil((widths - 1e-9) / GRID_PT) * GRID_PT
    if policy == "start":
        return np.ceil((widths - 1e-9) / C_PT) * C_PT
    if policy == "field":
        return np.maximum(widths, FIELD_PT)
    if policy == "knames":
        order = np.argsort(widths, kind="mergesort")
        grouped = widths[order]
        edges = np.arange(0, len(widths), K_NAMES)
        maxima = np.maximum.reduceat(grouped, edges)
        out = np.empty(len(widths), dtype=np.float64)
        out[order] = maxima[np.arange(len(widths)) // K_NAMES]
        return out
    raise ValueError(policy)


def mask_for(widths, policy, box_width):
    if policy == "none":
        return np.ones(len(widths), dtype=bool)
    return np.abs(published_widths(widths, policy) - box_width) <= TOL_PT


def choose_unknown(widths, box_width):
    scored = []
    for policy in BOXED:
        mask = mask_for(widths, policy, box_width)
        if not mask.any():
            continue
        predicted = float(np.median(published_widths(widths, policy)[mask]))
        scored.append((abs(predicted - box_width), int(mask.sum()), BOXED.index(policy), policy, mask))
    if not scored:
        return "none", np.ones(len(widths), dtype=bool)
    scored.sort()
    return scored[0][3], scored[0][4]


def score_mask(e1, prior, logp, lengths, mask, truth):
    if not mask.any():
        return {"hit1": 0.0, "hit10": 0.0, "leak_bits": float("nan"), "truth_in": 0.0, "n_cand": 0}
    data = {"p": prior, "m": np.ones_like(prior), "length": lengths}
    metrics = e1.metrics(data, mask, int(truth), int(lengths[truth]), logp)
    entropy = float(-(prior * np.log2(prior)).sum())
    return {
        "hit1": metrics["hit1"],
        "hit10": metrics["hit10"],
        "leak_bits": entropy - metrics["resid_bits"],
        "truth_in": metrics["truth_in"],
        "n_cand": int(mask.sum()),
    }


def find_span(page, surname):
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                if surname in span["text"].split(" "):
                    return span
    return None


def token_rect(span, surname, face, size):
    import pymupdf
    text = span["text"]
    bbox = pymupdf.Rect(span["bbox"])
    if text == surname:
        return bbox
    parts = text.split(" ")
    widths = [advance(face, part, size) for part in parts]
    space = advance(face, " ", size)
    total = sum(widths) + space * max(0, len(parts) - 1)
    scale = (bbox.width / total) if total else 1.0
    x = bbox.x0
    for index, part in enumerate(parts):
        width = widths[index] * scale
        rect = pymupdf.Rect(x, bbox.y0, x + width, bbox.y1)
        if part == surname:
            return rect
        x += width + (space * scale if index + 1 < len(parts) else 0)
    return None


def snap_out(rect):
    import pymupdf
    x0 = np.floor(rect.x0 / GRID_PT) * GRID_PT
    y0 = np.floor(rect.y0 / GRID_PT) * GRID_PT
    x1 = np.ceil(rect.x1 / GRID_PT) * GRID_PT
    y1 = np.ceil(rect.y1 / GRID_PT) * GRID_PT
    if x1 <= x0:
        x1 = x0 + GRID_PT
    if y1 <= y0:
        y1 = y0 + GRID_PT
    return pymupdf.Rect(x0, y0, x1, y1)


def policy_rect(ink, policy, published):
    import pymupdf
    if policy == "none":
        return None
    if policy == "grid":
        width = float(published)
        while width + 1e-6 < ink.width:
            width += GRID_PT
        height = float(np.ceil((ink.height - 1e-9) / GRID_PT) * GRID_PT)
        while height + 1e-6 < ink.height:
            height += GRID_PT
        return pymupdf.Rect(ink.x0, ink.y0, ink.x0 + width, ink.y0 + height)
    if policy == "field":
        return pymupdf.Rect(ink.x0, ink.y0, ink.x0 + max(FIELD_PT, ink.width), ink.y1)
    width = max(float(published), ink.width)
    return pymupdf.Rect(ink.x0, ink.y0, ink.x0 + width, ink.y1)


def largest_black(page):
    best, area = None, 0.0
    for drawing in page.get_drawings():
        fill = drawing.get("fill")
        if not fill or sum(fill[:3]) > 0.05:
            continue
        rect = drawing.get("rect")
        if rect is None or rect.width * rect.height <= area:
            continue
        best, area = rect, rect.width * rect.height
    return best


def redact(source, dest, ink, box, policy):
    import pymupdf
    doc = pymupdf.open(source)
    page = doc[0]
    fill = (1, 1, 1) if policy == "none" else (0, 0, 0)
    page.add_redact_annot(ink, fill=fill)
    page.apply_redactions()
    if box is not None:
        page.draw_rect(box, color=(0, 0, 0), fill=(0, 0, 0), width=0)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def png_width(path, box):
    """Longest solid-black run on the box's rows. Gray edge pixels are not counted."""
    import pymupdf
    doc = pymupdf.open(path)
    pix = doc[0].get_pixmap(dpi=96, colorspace=pymupdf.csGRAY, alpha=False)
    doc.close()
    image = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    scale = 96 / 72
    y0 = max(0, int(np.floor(box.y0 * scale)) - 1)
    y1 = min(image.shape[0], int(np.ceil(box.y1 * scale)) + 1)
    lengths = []
    x_start = int(np.floor(box.x0 * scale))
    x_stop = int(np.ceil(box.x1 * scale))
    for row in image[y0:y1] < 32:
        run = start = 0
        longest = 0
        for index, bit in enumerate(row):
            if bit:
                if run == 0:
                    start = index
                run += 1
                if run > longest and start <= x_stop and index >= x_start:
                    longest = run
            else:
                run = 0
        if longest:
            lengths.append(longest)
    if not lengths:
        return 0
    return int(np.median(lengths))


def closest_library(e1, observed_words, size):
    best_name, best_error = None, None
    for name in LIBRARY:
        face = pymupdf_font(font_file(e1, name))
        error = 0.0
        for word, width in observed_words:
            error += (advance(face, word, size) - width) ** 2
        if best_error is None or error < best_error:
            best_name, best_error = name, error
    return best_name


def face_from_page(page):
    import pymupdf
    for item in page.get_fonts(full=True):
        extracted = page.parent.extract_font(item[0])
        if extracted and extracted[3]:
            return pymupdf.Font(fontbuffer=extracted[3])
    return None


def observed_filler(page, surname, face=None):
    """Word widths are the widths on the page. Ranking does not use a held-out font file."""
    words, fonts, sizes = [], [], []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                fonts.append(span.get("font", ""))
                size = float(span.get("size", 0))
                sizes.append(size)
                parts = [part for part in span["text"].split(" ") if part]
                if not parts:
                    continue
                width = float(span["bbox"][2] - span["bbox"][0])
                if face is not None and len(parts) > 1 and size:
                    raw = [advance(face, part, size) for part in parts]
                    space = advance(face, " ", size)
                    total = sum(raw) + space * (len(parts) - 1)
                    scale = width / total if total else 1.0
                    shares = [value * scale for value in raw]
                else:
                    shares = [width] if len(parts) == 1 else [width / len(parts)] * len(parts)
                for part, share in zip(parts, shares):
                    if part != surname and re.fullmatch(r"[A-Za-z]+", part):
                        words.append((part, share))
    return words, fonts, sizes


def run_pages(e1, pages, prior, logp, names):
    import pymupdf
    lengths = np.array([len(name) for name in names])
    cache = {}
    rows, manifest = [], []
    pdf_dir = OUT / "pdfs"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    for spec in pages:
        source = pdf_dir / f"p{spec['page_id']:04d}_source.pdf"
        t0 = time.perf_counter()
        write_source(source, e1, spec)
        doc = pymupdf.open(source)
        span = find_span(doc[0], spec["surname"])
        if span is None:
            doc.close()
            fail("span", f"Surname span missing on page {spec['page_id']} writer {spec['writer']}.")
        embedded = recognise(span.get("font", ""))
        measure_name = embedded or spec["font"]
        if measure_name not in cache:
            cache[measure_name] = width_table(e1, measure_name, spec["size_pt"])
        face = pymupdf_font(font_file(e1, measure_name))
        ink = token_rect(span, spec["surname"], face, spec["size_pt"])
        doc.close()
        if ink is None:
            fail("span", f"Could not split the surname on page {spec['page_id']}.")
        true_width = advance(face, spec["surname"], spec["size_pt"])
        for policy in POLICIES:
            if policy == "exact":
                box = ink
            elif policy == "none":
                box = None
            else:
                published = float(published_widths(np.array([true_width]), policy)[0])
                box = policy_rect(ink, policy, published)
            dest = pdf_dir / f"p{spec['page_id']:04d}_{policy}.pdf"
            redact(source, dest, ink, box, policy)
            check = pymupdf.open(dest)
            text = check[0].get_text()
            if spec["surname"] in text:
                check.close()
                fail("text-layer", f"{spec['surname']} still in the text layer of {dest.name}.")
            seen = largest_black(check[0])
            if policy == "none":
                if seen is not None:
                    check.close()
                    fail("no-box", f"A black rectangle remained on {dest.name}.")
            else:
                if seen is None or abs(seen.x0 - box.x0) > 0.5 or abs(seen.y0 - box.y0) > 0.5 or abs(seen.x1 - box.x1) > 0.5 or abs(seen.y1 - box.y1) > 0.5:
                    check.close()
                    fail("coordinates", f"Black box on {dest.name} is not within 0.5 pt of the planned box.")
                pixels = png_width(dest, box)
                scale = 96 / 72
                expect = int(np.ceil(box.x1 * scale)) - int(np.floor(box.x0 * scale))
                # One gray pixel on each edge. A wrong grid step is 16 px, so 2 px does not hide it.
                if abs(pixels - expect) > 2:
                    check.close()
                    fail("png", f"PNG width {pixels} px vs vector {expect} px on {dest.name}.")
            words, fonts, sizes = observed_filler(check[0], spec["surname"], face_from_page(check[0]))
            check.close()
            recovered = next((recognise(font) for font in fonts if recognise(font)), None)
            size_hat = float(np.median(sizes)) if sizes else spec["size_pt"]
            if policy == "none":
                box_width = None
                unknown_policy, unknown_mask = "none", np.ones(len(prior), dtype=bool)
                attack_font = recovered or LIBRARY[0]
            else:
                box_width = float(seen.width)
                if recovered in LIBRARY:
                    attack_font = recovered
                else:
                    attack_font = closest_library(e1, words[:8], size_hat) if words else LIBRARY[0]
                key = (attack_font, round(size_hat, 2))
                if key not in cache:
                    cache[key] = width_table(e1, attack_font, size_hat)
                _, library_widths = cache[key]
                unknown_policy, unknown_mask = choose_unknown(library_widths, box_width)
            if (attack_font, round(size_hat, 2)) not in cache:
                cache[(attack_font, round(size_hat, 2))] = width_table(e1, attack_font, size_hat)
            _, used_widths = cache[(attack_font, round(size_hat, 2))]
            if policy == "none":
                oracle_mask = np.ones(len(prior), dtype=bool)
            else:
                _, oracle_widths = cache.setdefault((spec["font"], spec["size_pt"]), width_table(e1, spec["font"], spec["size_pt"]))
                oracle_mask = mask_for(oracle_widths, policy, float(box.width))
            unknown = score_mask(e1, prior, logp, lengths, unknown_mask, spec["target_index"])
            again = score_mask(e1, prior, logp, lengths, unknown_mask, spec["target_index"])
            if unknown != again:
                fail("determinism", f"Two rankings differed on {dest.name}.")
            oracle = score_mask(e1, prior, logp, lengths, oracle_mask, spec["target_index"])
            exact_area = max(ink.width * ink.height, 1e-9)
            area = 0.0 if box is None else box.width * box.height
            row = {
                "page_id": spec["page_id"], "split": spec["split"], "writer": spec["writer"],
                "template": spec["template"], "font": spec["font"], "held_out": int(spec["held_out"]),
                "size_pt": spec["size_pt"], "policy": policy,
                "recovered_font": recovered or "", "attack_font": attack_font,
                "font_ok": int(recovered == spec["font"]),
                "unknown_policy": unknown_policy,
                "unknown_hit10": unknown["hit10"], "unknown_bits": unknown["leak_bits"],
                "unknown_truth": unknown["truth_in"], "unknown_n": unknown["n_cand"],
                "oracle_hit10": oracle["hit10"], "oracle_bits": oracle["leak_bits"],
                "oracle_truth": oracle["truth_in"],
                "area_ratio": area / exact_area,
            }
            rows.append(row)
            manifest.append({
                "file": dest.name, "writer": spec["writer"], "template": spec["template"],
                "font": spec["font"], "size_pt": spec["size_pt"], "target_index": spec["target_index"],
                "policy": policy, "box": None if box is None else [box.x0, box.y0, box.x1, box.y1],
                "sha256": sha256(dest),
            })
        source.unlink()
        print(f"page {spec['page_id']} {spec['writer']} {spec['font']} {time.perf_counter() - t0:.2f}s", flush=True)
    return rows, manifest, time.perf_counter() - started


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("")
        return
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def boot_ci(values, rng):
    values = np.asarray(values, dtype=np.float64)
    values = values[np.isfinite(values)]
    if len(values) == 0:
        return float("nan"), float("nan"), float("nan")
    draws = values[rng.integers(0, len(values), size=(2000, len(values)))].mean(axis=1)
    return float(np.mean(values)), float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))


def font_ci(fonts, values, rng):
    groups = {}
    for font, value in zip(fonts, values):
        if np.isfinite(value):
            groups.setdefault(font, []).append(float(value))
    if not groups:
        return float("nan"), float("nan"), float("nan")
    names = list(groups)
    draws = np.empty(2000)
    for draw in range(2000):
        pick = rng.choice(names, size=len(names), replace=True)
        sample = [value for name in pick for value in groups[name]]
        draws[draw] = float(np.mean(sample))
    flat = [value for name in names for value in groups[name]]
    return float(np.mean(flat)), float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))


def summarise(rows, split):
    rng = np.random.default_rng(SEED)
    out = []
    subset = [row for row in rows if row["split"] == split]
    for policy in POLICIES:
        items = [row for row in subset if row["policy"] == policy]
        for arm, hit_key, bit_key in (("unknown", "unknown_hit10", "unknown_bits"), ("oracle", "oracle_hit10", "oracle_bits")):
            estimate, lo, hi = font_ci([row["font"] for row in items], [row[bit_key] for row in items], rng)
            hit, hit_lo, hit_hi = font_ci([row["font"] for row in items], [row[hit_key] for row in items], rng)
            page, page_lo, page_hi = boot_ci([row[bit_key] for row in items], rng)
            areas = np.array([row["area_ratio"] for row in items], dtype=np.float64)
            out.append({
                "split": split, "policy": policy, "arm": arm, "n": len(items),
                "bits": estimate, "font_bits_lo": lo, "font_bits_hi": hi,
                "page_bits": page, "page_bits_lo": page_lo, "page_bits_hi": page_hi,
                "top10": hit, "font_top10_lo": hit_lo, "font_top10_hi": hit_hi,
                "median_area": float(np.median(areas)) if len(areas) else float("nan"),
                "p90_area": float(np.percentile(areas, 90)) if len(areas) else float("nan"),
            })
    return out


def holm_test(rows):
    rng = np.random.default_rng(SEED)
    test = [row for row in rows if row["split"] == "test"]
    by_page = {}
    for row in test:
        by_page.setdefault(row["page_id"], {})[row["policy"]] = row["unknown_bits"]
    raw, records = [], []
    for policy in BOXED:
        diff = []
        for item in by_page.values():
            if policy in item and "none" in item and np.isfinite(item[policy]) and np.isfinite(item["none"]):
                diff.append(item[policy] - item["none"])
        diff = np.asarray(diff, dtype=np.float64)
        observed = float(diff.mean()) if len(diff) else float("nan")
        draws = np.empty(2000)
        for draw in range(2000):
            signs = rng.choice(np.array([-1.0, 1.0]), size=len(diff))
            draws[draw] = float(np.mean(signs * diff))
        extreme = int(np.count_nonzero(np.abs(draws) >= abs(observed) - 1e-12))
        p = float((extreme + 1) / (len(draws) + 1))
        raw.append(p)
        records.append({"policy": policy, "n_pages": int(len(diff)), "mean_diff_bits": observed, "p": p})
    order = np.argsort(raw)
    adjusted = [None] * len(raw)
    running = 0.0
    for rank, index in enumerate(order):
        value = min(1.0, raw[index] * (len(raw) - rank))
        running = max(running, value)
        adjusted[index] = running
    for record, value in zip(records, adjusted):
        record["p_holm"] = value
        record["alpha"] = 0.05
    return records


def run_a2():
    script = GUARD1 / "research/main_sweep/scripts/anchor_offsets.py"
    if not script.is_file():
        fail("A2", f"anchor_offsets.py is missing at {script}.")
    dest = OUT / "a2"
    dest.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["E1_CENSUS"] = str(CENSUS)
    env["E1_FONT_DIR"] = str(FONT_DIR)
    env["E1_OUTPUT"] = str(dest / "e1_cache")
    run = subprocess.run([sys.executable, str(script), str(GUARD1)], cwd=dest, env=env, capture_output=True, text=True)
    (dest / "a2.log").write_text(run.stdout + "\n" + run.stderr)
    if run.returncode != 0 or "archive checks passed" not in run.stdout:
        fail("A2", f"anchor_offsets.py exit {run.returncode}. See results_real_pdf/a2/a2.log.")
    return run.stdout.strip().splitlines()[-1]


def stage0_gates(rows):
    library = [row for row in rows if row["policy"] == "exact" and not row["held_out"]]
    if not library:
        fail("font-recovery", "No in-library exact pages in stage 0.")
    rate = sum(row["font_ok"] for row in library) / len(library)
    report = {"in_library_pages": len(library), "font_recovery": rate}
    (OUT / "stage0_gate.json").write_text(json.dumps(report, indent=2))
    if rate < 0.90:
        fail("font-recovery", f"In-library font recovery {rate:.3f} on {len(library)} pages. Fix the matcher on development pages only.")
    return report


def figure(rows):
    from reportlab.pdfgen import canvas
    test = [row for row in rows if row["split"] == "test" and row["policy"] != "none"]
    path = OUT / "bits_vs_area.pdf"
    pdf = canvas.Canvas(str(path), pagesize=PAGE)
    pdf.setFont("Times-Roman", 12)
    pdf.drawString(48, 760, "Test pages, policy-unknown arm")
    left, bottom, width, height = 72, 120, 460, 560
    pdf.rect(left, bottom, width, height)
    if test:
        bits = np.array([row["unknown_bits"] for row in test], dtype=np.float64)
        area = np.array([row["area_ratio"] for row in test], dtype=np.float64)
        finite = np.isfinite(bits) & np.isfinite(area)
        bits, area = bits[finite], area[finite]
        if len(bits):
            xmax = max(float(area.max()), 1.0)
            ymax = max(float(bits.max()), 1.0)
            for x, y in zip(area, bits):
                pdf.circle(left + width * (x / xmax), bottom + height * (y / ymax), 1.2, stroke=1, fill=0)
            pdf.setFont("Times-Roman", 9)
            pdf.drawString(left, 96, f"area ratio, max {xmax:.3f}")
            pdf.drawString(left, 82, f"bits, max {ymax:.3f}")
    pdf.save()


def manifest_json():
    files = []
    for path in sorted(OUT.rglob("*")):
        if path.is_file() and path.name != "manifest.json":
            files.append({"path": str(path.relative_to(OUT)), "sha256": sha256(path)})
    payload = {
        "seed": SEED,
        "files": files,
        "price_per_hour_usd": "UNKNOWN",
        "courtlistener_audit": "not run",
    }
    (OUT / "manifest.json").write_text(json.dumps(payload, indent=2))


def main():
    stage = sys.argv[sys.argv.index("--stage") + 1] if "--stage" in sys.argv else "0"
    OUT.mkdir(parents=True, exist_ok=True)
    stale = OUT / "GATE_FAILURE.md"
    if stale.exists():
        stale.unlink()
    if stage == "gates":
        e1 = load_e1()
        line = run_a2()
        (OUT / "a2_status.txt").write_text(line + "\n")
        print(line)
        return
    e1 = load_e1()
    names, prior, logp = dictionary(e1)
    pages = assignment(names)
    if stage == "0":
        selected = stage0_pages(pages)
    elif stage == "1":
        selected = [page for page in pages if page["split"] == "dev"]
    elif stage == "2":
        selected = pages
    else:
        fail("stage", f"Unknown stage {stage}.")
    rows, manifest, elapsed = run_pages(e1, selected, prior, logp, names)
    hours = elapsed / 3600
    (OUT / "stage_hours.txt").write_text(f"stage {stage}\npages {len(selected)}\thours {hours:.6f}\tseconds_per_page {elapsed / len(selected):.3f}\n")
    write_csv(OUT / f"stage{stage}_rows.csv", rows)
    (OUT / f"stage{stage}_manifest.json").write_text(json.dumps(manifest))
    if stage == "0":
        stage0_gates(rows)
        print(f"stage 0 passed in {hours:.6f} h")
        return
    if stage == "1":
        projected = hours / len(selected) * 300
        (OUT / "projection.txt").write_text(f"pilot_hours {hours:.6f}\nprojected_full_hours {projected:.6f}\n")
        print(f"projected full hours {projected:.6f}")
        if projected > 12:
            fail("hours", f"Projected full run {projected:.3f} hours is above 12. Stage 2 was not started.")
        return
    summary = summarise(rows, "test") + summarise(rows, "dev")
    write_csv(OUT / "summary.csv", summary)
    comparisons = holm_test(rows)
    write_csv(OUT / "comparisons.csv", comparisons)
    figure(rows)
    manifest_json()
    print(f"stage 2 finished in {hours:.6f} h")


if __name__ == "__main__":
    main()
