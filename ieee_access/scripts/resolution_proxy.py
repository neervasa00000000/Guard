"""Resolution reading of the existing size axis. Rendering a font at 24 px is the same text as the 12 px rendering
seen at twice the resolution (Pillow rasterises at the pixel size; hinting is applied at that size, as in a
real 2x raster). So, within one font, 12 -> 24 px shows how the leak changes when the attacker measures in pixels
twice as fine. A class fixed in PAGE units doubles in pixels: C=8 at 12 px corresponds to C=16 at 24 px
(and C=32 -> 64). Census and all lists, proportional fonts and mono reported separately."""
import numpy as np
from r6lib import load, H, LISTS, published_width, write_csv
rows = []
for lid in LISTS:
    cells, p = load(lid); cell = {(c["font"], c["size"]): c["span"] for c in cells}
    for f in sorted({c["font"] for c in cells}):
        S12, S24 = cell[(f, 12)], cell[(f, 24)]
        e12, e24 = H(S12, p), H(S24, p)
        r = dict(list_id=lid, font=f, exact12=e12, exact24=e24, gain=e24 - e12)
        for C in (8, 32):
            a = H(published_width(S12, C), p); b = H(published_width(S24, 2 * C), p); c_fixed_px = H(published_width(S24, C), p)
            r.update({f"C{C}_12": a, f"C{2*C}_24": b, f"C{C}_24px": c_fixed_px,
                      f"red_C{C}_12": 1 - a / e12, f"red_pageunit_24": 1 - b / e24} if C == 8 else
                     {f"C{C}_12": a, f"C{2*C}_24": b, f"red_C{C}_12": 1 - a / e12, f"red_C{2*C}_24": 1 - b / e24})
        rows.append(r)
write_csv("resolution_proxy.csv", rows)
for lid in LISTS:
    R = [r for r in rows if r["list_id"] == lid and r["font"] != "LiberationMono"]
    g = [r["gain"] for r in R]; d8 = [100 * r["red_C8_12"] for r in R]; d16 = [100 * r["red_pageunit_24"] for r in R]
    d32 = [100 * r["red_C32_12"] for r in R]; d64 = [100 * r["red_C64_24"] for r in R]
    print(f"{lid}: exact gain 12->24 px {min(g):.2f}-{max(g):.2f} bits (mean {np.mean(g):.2f}); "
          f"C8@12 removes {min(d8):.1f}-{max(d8):.1f}%, same page class C16@24 removes {min(d16):.1f}-{max(d16):.1f}%; "
          f"C32@12 {min(d32):.1f}-{max(d32):.1f}% vs C64@24 {min(d64):.1f}-{max(d64):.1f}%")
    print("   C8 bits 12px vs C16 bits 24px:", [(r["font"], round(r["C8_12"], 3), round(r["C16_24"], 3)) for r in R])
P = [r for r in rows if r["font"] != "LiberationMono"]
print("max |C8@12 - C16@24| over %d proportional font-list pairs: %.3f bits" % (len(P), max(abs(r["C8_12"] - r["C16_24"]) for r in P)))
print("max |C32@12 - C64@24|: %.3f bits" % max(abs(r["C32_12"] - r["C64_24"]) for r in P))
print("exact gain 12->24 over all proportional pairs: %.2f-%.2f" % (min(r["gain"] for r in P), max(r["gain"] for r in P)))
M = [r for r in rows if r["font"] == "LiberationMono"]
print("mono exact gain:", [round(r["gain"], 3) for r in M])
