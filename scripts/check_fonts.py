#!/usr/bin/env python3
"""Hash local font files against research/main_sweep/data/fonts.json.

Does not download fonts. Point E1_FONT_DIR at a directory that holds the
file names recorded in fonts.json (the basename of each receipt path).
Prints MATCH or MISMATCH for each of the six study fonts and exits non-zero
on a missing file or a hash mismatch.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECEIPTS = ROOT / "research" / "main_sweep" / "data" / "fonts.json"


def main():
    folder = os.environ.get("E1_FONT_DIR")
    if not folder:
        print("Set E1_FONT_DIR to the directory that holds the six study font files.")
        return 1
    receipts = json.loads(RECEIPTS.read_text())
    failed = False
    for name, row in receipts.items():
        path = Path(folder) / Path(row["path"]).name
        expect = row["sha256"]
        if not path.is_file():
            print(f"MISMATCH {name} missing {path}")
            failed = True
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest == expect:
            print(f"MATCH {name} {digest}")
        else:
            print(f"MISMATCH {name} got {digest}")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
