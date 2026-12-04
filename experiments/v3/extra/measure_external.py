"""Unredact matched-tolerance counts and synthetic PDF widths.

Name strings stay in memory. The files written here are counts, widths, and
integer ranks.
"""
import hashlib
import html
import json
import os
import sys
import types
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "fixes"))
import run_fixes
import v3lib as L
from e5_benchmark.padme import padme_array
from e5_benchmark.width_class import published_width

COMMIT = "196cc322d980666782e23a6e26aba9712ca4c6d1"
TOOL = Path(os.environ.get("UNREDACT_DIR", "/opt/unredact"))
sys.path.insert(0, str(TOOL))
N_DOCS = 240
PDF_SEED = 20261209


def _solver():
    source = (TOOL / "unredact/pipeline/dictionary.py").read_text()
    module = types.ModuleType("unredact_dictionary")
    module.__dict__["__file__"] = str(TOOL / "unredact/pipeline/dictionary.py")
    exec(compile("from __future__ import annotations\n" + source, "dictionary.py", "exec"), module.__dict__)
    return module.solve_dictionary


def _tool_entries(cap):
    raw = (TOOL / "unredact/data/last_names.txt").read_text().splitlines()
    return [cap(line.strip()) for line in raw if line.strip()]


def _rank_table(tool_width, alpha_rank):
    order = np.argsort(tool_width, kind="mergesort")
    sorted_w = np.asarray(tool_width, dtype=np.float64)[order]
    sorted_alpha = np.asarray(alpha_rank, dtype=np.int64)[order]
    change = np.flatnonzero(np.r_[True, sorted_w[1:] != sorted_w[:-1]])
    stops = np.r_[change[1:], sorted_w.size]
    group_width = sorted_w[change]
    group_alpha = []
    for start, stop in zip(change, stops):
        group_alpha.append(np.sort(sorted_alpha[start:stop]))
    return sorted_w, group_width, group_alpha


def _window_rank(sorted_w, group_width, group_alpha, target, tolerance, truth_width, truth_alpha):
    lo = int(np.searchsorted(sorted_w, target - tolerance, side="left"))
    hi = int(np.searchsorted(sorted_w, target + tolerance, side="right"))
    count = hi - lo
    error = abs(float(truth_width) - float(target))
    if error > float(tolerance) + 1e-8:
        return count, 0
    left = int(np.searchsorted(sorted_w, target - error, side="right"))
    right = int(np.searchsorted(sorted_w, target + error, side="left"))
    left = max(left, lo)
    right = min(right, hi)
    strict = max(0, right - left)
    ties = 0
    seen = set()
    for boundary in (target - error, target + error):
        place = int(np.searchsorted(group_width, boundary))
        if place == group_width.size or abs(float(group_width[place]) - boundary) > 1e-6:
            if place:
                place -= 1
        if place in seen or place >= group_width.size:
            continue
        if abs(float(group_width[place]) - boundary) <= 1e-6:
            seen.add(place)
            ties += int(np.searchsorted(group_alpha[place], truth_alpha, side="left"))
    return count, 1 + strict + ties


def _self_check_rank():
    width = np.array([10.0, 10.0, 12.0, 13.0], dtype=np.float64)
    alpha = np.array([2, 0, 1, 3], dtype=np.int64)
    sorted_w, group_width, group_alpha = _rank_table(width, alpha)
    count, rank = _window_rank(sorted_w, group_width, group_alpha, 10.0, 2.0, 10.0, 2)
    if count != 3 or rank != 2:
        raise RuntimeError(f"rank self-check failed {count} {rank}")


def measure_unredact():
    _self_check_rank()
    head = (TOOL / ".git/HEAD").read_text().strip() if (TOOL / ".git/HEAD").is_file() else ""
    commit = os.popen(f"git -C {TOOL} rev-parse HEAD").read().strip()
    if commit != COMMIT:
        raise SystemExit(f"unredact commit {commit}")
    print(f"unredact_commit {commit} head_file {head}", flush=True)
    solve = _solver()
    engine = L._mod("e1lib_ur", L.REPO / "research/main_sweep/lib.py")
    ours = engine.dict_surnames()["strings"]
    if ours[0][:1].isupper() and not ours[0].isupper():
        cap = str.title
    elif ours[0].isupper():
        cap = str.upper
    else:
        cap = str
    theirs = _tool_entries(cap)
    listed = {name: position for position, name in enumerate(theirs)}
    truth_pos = np.array([listed.get(name, -1) for name in ours], dtype=np.int32)
    alpha = np.argsort(np.array(theirs, dtype=object), kind="mergesort")
    alpha_rank = np.empty(len(theirs), dtype=np.int64)
    alpha_rank[alpha] = np.arange(len(theirs))
    cells = run_fixes.groups_from_spans()["census_2010"]
    if cells[0]["span"].shape[0] != len(ours):
        raise SystemExit("census span length does not match the surname file")
    defences = ("exact", "C8", "C64", "padme")
    tolerances = (0.5, 2.0)
    candidates = np.zeros((len(cells), len(defences), len(tolerances), len(ours)), dtype=np.int32)
    rank = np.full(candidates.shape, -1, dtype=np.int32)
    in_list = np.zeros((len(cells), len(ours)), dtype=np.uint8)
    for index, cell in enumerate(cells):
        face = engine.font(cell["font"], cell["size"])
        tool_width = np.array([face.getlength(name) for name in theirs], dtype=np.float64)
        ours_width = np.array([face.getlength(name) for name in ours], dtype=np.float64)
        calibration = np.random.default_rng(1).choice(len(ours), 300, replace=False)
        offset = float(np.median(cell["span"][calibration] - ours_width[calibration]))
        sample = np.random.default_rng(0).choice(len(ours), 5, replace=False)
        equal = True
        for position in sample:
            target = float(cell["span"][position]) - offset
            from_tool = {item.text for item in solve(face, theirs, target, 2.0)}
            from_width = {theirs[j] for j in np.nonzero(np.abs(tool_width - target) <= 2.0)[0]}
            equal = equal and from_tool == from_width
        if not equal:
            raise SystemExit(f"equality check failed on cell {index}")
        published = {
            "exact": np.asarray(cell["span"], dtype=np.float64),
            "C8": published_width(cell["span"], 8).astype(np.float64),
            "C64": published_width(cell["span"], 64).astype(np.float64),
            "padme": np.asarray(padme_array(cell["span"]), dtype=np.float64),
        }
        sorted_w, group_width, group_alpha = _rank_table(tool_width, alpha_rank)
        present = truth_pos >= 0
        in_list[index] = present.astype(np.uint8)
        truth_width = np.zeros(len(ours), dtype=np.float64)
        truth_alpha = np.zeros(len(ours), dtype=np.int64)
        truth_width[present] = tool_width[truth_pos[present]]
        truth_alpha[present] = alpha_rank[truth_pos[present]]
        for d_index, defence in enumerate(defences):
            target = np.asarray(published[defence] - offset, dtype=np.float64)
            for t_index, tolerance in enumerate(tolerances):
                lo = np.searchsorted(sorted_w, target - tolerance, side="left")
                hi = np.searchsorted(sorted_w, target + tolerance, side="right")
                count = (hi - lo).astype(np.int32)
                error = np.abs(truth_width - target)
                inside = present & (error <= tolerance + 1e-8)
                left = np.searchsorted(sorted_w, target - error, side="right")
                right = np.searchsorted(sorted_w, target + error, side="left")
                left = np.maximum(left, lo)
                right = np.minimum(right, hi)
                strict = np.maximum(0, right - left)
                places = np.full(len(ours), -1, dtype=np.int32)
                places[inside] = (1 + strict[inside]).astype(np.int32)
                missing = np.flatnonzero(present & ~inside)
                places[missing] = 0
                # Ties share the boundary width. Their alphabetical rank breaks the tool's sort.
                for name_index in np.flatnonzero(inside):
                    boundary_error = float(error[name_index])
                    aim = float(target[name_index])
                    ties = 0
                    seen = set()
                    for boundary in (aim - boundary_error, aim + boundary_error):
                        place = int(np.searchsorted(group_width, boundary))
                        if place == group_width.size or abs(float(group_width[place]) - boundary) > 1e-6:
                            if place:
                                place -= 1
                        if place in seen or place >= group_width.size:
                            continue
                        if abs(float(group_width[place]) - boundary) <= 1e-6:
                            seen.add(place)
                            ties += int(np.searchsorted(group_alpha[place], int(truth_alpha[name_index]), side="left"))
                    places[name_index] = int(1 + strict[name_index] + ties)
                candidates[index, d_index, t_index] = count
                rank[index, d_index, t_index] = places
        print(f"unredact cell {index} {cell['font']} {cell['size']} listed {int(present.sum())}", flush=True)
    np.savez_compressed(
        HERE / "unredact_counts.npz",
        candidates=candidates,
        rank=rank,
        in_list=in_list,
        prior=np.asarray(cells[0]["prior"], dtype=np.float64),
        universe=np.int32(len(theirs)),
        defences=np.array(defences),
        tolerances=np.array(tolerances, dtype=np.float64),
    )
    print(f"unredact_universe {len(theirs)}", flush=True)


def _text_width(page):
    found = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                box = span["bbox"]
                found.append((box[2] - box[0], span.get("font", ""), fitz_rect(box)))
    if not found:
        return None
    width, font, rect = max(found, key=lambda item: item[0])
    return width, font, rect


def fitz_rect(box):
    import fitz
    return fitz.Rect(box)


def _redact(page, rect):
    page.add_redact_annot(rect, fill=(0, 0, 0))
    page.apply_redactions()
    return int(page.get_text().strip() == "")


def _pillow_widths(strings):
    engine = L._mod("e1lib_pdf", L.REPO / "research/main_sweep/lib.py")
    face = engine.font("DejaVuSans", 12)
    boxes = np.array([face.getbbox(word, anchor="ls") for word in strings], dtype=np.int32)
    tight = (boxes[:, 2] + 1) - (boxes[:, 0] - 1)
    right = boxes[:, 2].astype(np.int64) + 1
    left = int(boxes[:, 0].min()) - 1
    span = right - left
    return tight.astype(np.int64), span.astype(np.int64), published_width(span, 8).astype(np.int64)


def _pymupdf_one(text, fontfile, asked_exact, asked_c8):
    import fitz
    font = fitz.Font(fontfile=str(fontfile))
    out = {}
    for key, asked in (("exact", asked_exact), ("c8", asked_c8)):
        doc = fitz.open()
        page = doc.new_page(width=800, height=160)
        writer = fitz.TextWriter(page.rect)
        writer.append((36, 80), text, font=font, fontsize=12)
        writer.write_text(page)
        measured = _text_width(page)
        if measured is None:
            raise RuntimeError("PyMuPDF produced no text span")
        width, font_name, rect = measured
        if key == "c8":
            rect = fitz.Rect(rect.x0, rect.y0, rect.x0 + max(float(asked), float(width)), rect.y1)
        gone = _redact(page, rect)
        out[key] = (float(width), float(rect.width), font_name, gone)
        doc.close()
    return out


def _libreoffice_many(texts, fontfile, work):
    import fitz
    html_dir = work / "html"
    pdf_dir = work / "pdf"
    html_dir.mkdir(parents=True)
    pdf_dir.mkdir(parents=True)
    font_copy = html_dir / "DejaVuSans.ttf"
    font_copy.write_bytes(fontfile.read_bytes())
    pages = []
    for index, text in enumerate(texts):
        body = html.escape(text)
        page = (
            "<?xml version=\"1.0\" encoding=\"UTF-8\"?>"
            "<office:document xmlns:office=\"urn:oasis:names:tc:opendocument:xmlns:office:1.0\" "
            "xmlns:style=\"urn:oasis:names:tc:opendocument:xmlns:style:1.0\" "
            "xmlns:text=\"urn:oasis:names:tc:opendocument:xmlns:text:1.0\" "
            "xmlns:fo=\"urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0\" "
            "xmlns:svg=\"urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0\" "
            "office:version=\"1.3\" office:mimetype=\"application/vnd.oasis.opendocument.text\">"
            "<office:font-face-decls>"
            "<style:font-face style:name=\"DejaVu Sans\" svg:font-family=\"DejaVu Sans\"/>"
            "</office:font-face-decls>"
            "<office:styles>"
            "<style:style style:name=\"Standard\" style:family=\"paragraph\" style:class=\"text\">"
            "<style:text-properties style:font-name=\"DejaVu Sans\" fo:font-family=\"'DejaVu Sans'\" fo:font-size=\"12pt\"/>"
            "</style:style>"
            "</office:styles>"
            "<office:body><office:text>"
            f"<text:p text:style-name=\"Standard\">{body}</text:p>"
            "</office:text></office:body></office:document>"
        )
        path = html_dir / f"{index:04d}.fodt"
        path.write_text(page)
        pages.append(path)
    import os
    import subprocess
    for batch_index, start in enumerate(range(0, len(pages), 40)):
        batch = pages[start:start + 40]
        home = work / f"lo-home-{batch_index}"
        home.mkdir()
        env = os.environ.copy()
        env["HOME"] = str(home)
        command = [
            "soffice", "--headless", "--norestore", "--convert-to", "pdf",
            "--outdir", str(pdf_dir),
        ] + [str(path) for path in batch]
        done = subprocess.run(command, check=False, capture_output=True, text=True, env=env)
        if done.returncode != 0 or any(not (pdf_dir / f"{index:04d}.pdf").is_file() for index in range(start, start + len(batch))):
            raise RuntimeError("LibreOffice export failed")
    rows = []
    for index in range(len(texts)):
        path = pdf_dir / f"{index:04d}.pdf"
        doc = fitz.open(path)
        page = doc[0]
        measured = _text_width(page)
        if measured is None:
            raise RuntimeError("LibreOffice PDF has no text span")
        rows.append(measured)
        doc.close()
    return rows


def measure_pdf():
    import fitz
    lists = run_fixes._lists_module()
    given, given_prior, _meta = lists.load_ssa()
    strings, prior, _synthetic = lists.load_synthetic(given, given_prior)
    del given, given_prior
    tight, span, c8 = _pillow_widths(strings)
    rng = np.random.Generator(np.random.PCG64(PDF_SEED))
    chosen = np.sort(rng.choice(len(strings), size=N_DOCS, replace=False))
    fontfile = L._mod("e1lib_font", L.REPO / "research/main_sweep/lib.py").checked_font_path("DejaVuSans")
    work = HERE / "_pdf_work"
    if work.exists():
        import shutil
        shutil.rmtree(work)
    work.mkdir()
    libre = _libreoffice_many([strings[int(i)] for i in chosen], Path(fontfile), work)
    producers = []
    indices = []
    text_width = []
    redact_exact = []
    redact_c8 = []
    gone_exact = []
    gone_c8 = []
    asked_exact = []
    asked_c8 = []
    font_ok = []
    font_names = []
    for row_index, name_index in enumerate(chosen):
        text = strings[int(name_index)]
        pymu = _pymupdf_one(text, fontfile, float(tight[name_index]), float(c8[name_index]))
        for producer, payload in (
            ("pymupdf", pymu),
            ("libreoffice", None),
        ):
            if producer == "pymupdf":
                exact_text, exact_box, exact_font, exact_gone = payload["exact"]
                _c8_text, c8_box, c8_font, c8_gone = payload["c8"]
                text_w = exact_text
                font_name = exact_font
            else:
                text_w, font_name, rect = libre[row_index]
                import fitz
                exact_box = float(rect.width)
                c8_box = float(c8[name_index])
                page_doc = fitz.open()
                page = page_doc.new_page(width=800, height=160)
                # The exported page is redacted separately so the text measurement stays intact.
                src = fitz.open(work / "pdf" / f"{row_index:04d}.pdf")
                copied = fitz.open()
                copied.insert_pdf(src)
                src.close()
                page = copied[0]
                exact_gone = _redact(page, rect)
                copied.close()
                src = fitz.open(work / "pdf" / f"{row_index:04d}.pdf")
                copied = fitz.open()
                copied.insert_pdf(src)
                src.close()
                page = copied[0]
                c8_rect = fitz.Rect(rect.x0, rect.y0, rect.x0 + max(float(c8[name_index]), float(text_w)), rect.y1)
                c8_gone = _redact(page, c8_rect)
                c8_box = float(c8_rect.width)
                copied.close()
                page_doc.close()
            producers.append(producer)
            indices.append(int(name_index))
            text_width.append(float(text_w))
            redact_exact.append(float(exact_box))
            redact_c8.append(float(c8_box))
            gone_exact.append(int(exact_gone))
            gone_c8.append(int(c8_gone))
            asked_exact.append(float(tight[name_index]))
            asked_c8.append(float(c8[name_index]))
            font_ok.append(int("DejaVu" in str(font_name)))
            font_names.append(str(font_name))
        if row_index % 40 == 0:
            print(f"pdf docs {row_index}", flush=True)
    import shutil
    shutil.rmtree(work)
    if min(font_ok) != 1:
        print("pdf font names " + " | ".join(sorted(set(font_names))), flush=True)
        raise SystemExit(f"a PDF did not use DejaVu: {sum(font_ok)} of {len(font_ok)}")
    if min(gone_exact + gone_c8) != 1:
        raise SystemExit("redaction left extractable text")
    np.savez_compressed(
        HERE / "pdf_widths.npz",
        producer=np.array(producers),
        producers=np.array(["pymupdf", "libreoffice"]),
        index=np.array(indices, dtype=np.int32),
        text_width=np.array(text_width, dtype=np.float64),
        redact_exact=np.array(redact_exact, dtype=np.float64),
        redact_c8=np.array(redact_c8, dtype=np.float64),
        text_gone_exact=np.array(gone_exact, dtype=np.int32),
        text_gone_c8=np.array(gone_c8, dtype=np.int32),
        asked_exact=np.array(asked_exact, dtype=np.float64),
        asked_c8=np.array(asked_c8, dtype=np.float64),
        predicted_exact=tight.astype(np.int64),
        predicted_span=span.astype(np.int64),
        predicted_c8=c8.astype(np.int64),
        prior=np.asarray(prior, dtype=np.float64),
    )
    print(f"pdf_wrote {len(indices)}", flush=True)


def measure_versions():
    import PIL
    from PIL import features
    import fitz
    engine = L._mod("e1lib_ver", L.REPO / "research/main_sweep/lib.py")
    fonts = {}
    for name in engine.FONTS:
        path = Path(engine.checked_font_path(name))
        fonts[name] = {
            "file": path.name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    payload = {
        "pillow": PIL.__version__,
        "numpy": np.__version__,
        "raqm": features.version("raqm"),
        "harfbuzz": features.version("harfbuzz"),
        "fribidi": features.version("fribidi"),
        "freetype": features.version("freetype2"),
        "pymupdf": fitz.version[0],
        "mupdf": fitz.version[1],
        "fonts": fonts,
    }
    (HERE / "renderer_versions.json").write_text(json.dumps(payload, indent=2) + "\n")
    print("versions", payload["pillow"], payload["raqm"], payload["freetype"], payload["harfbuzz"], flush=True)


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    groups = run_fixes.groups_from_spans()
    run_fixes.gate_or_die(groups["census_2010"], groups["census_2010"][0]["prior"])
    if which in ("all", "versions"):
        measure_versions()
    if which in ("all", "unredact"):
        measure_unredact()
    if which in ("all", "pdf"):
        measure_pdf()


if __name__ == "__main__":
    main()
