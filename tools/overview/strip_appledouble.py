#!/usr/bin/env python3
"""Remove macOS "._" companion files under a folder on a non-Mac disk (exFAT).

macOS writes a 4 KB "._<name>" file beside every file it puts on an exFAT disk to hold the file's extended
attributes (here only com.apple.provenance). On the external drive each takes a whole 1 MB block: 243 GB of
them on 2026-12-14. A file is removed only if its name starts with "._" AND it begins with the AppleDouble
magic number (00 05 16 07), so a real file that happens to be named "._x" stays.

    python3 -I tools/overview/strip_appledouble.py <folder> [--dry-run]
"""
import os
import sys

MAGIC = b"\x00\x05\x16\x07"


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    if len(args) != 1 or not os.path.isdir(args[0]):
        sys.exit("usage: strip_appledouble.py <folder> [--dry-run]")
    removed = kept = errors = 0
    for dp, dn, fn in os.walk(args[0]):
        for f in fn:
            if not f.startswith("._"):
                continue
            p = os.path.join(dp, f)
            try:
                with open(p, "rb") as fh:
                    if fh.read(4) != MAGIC:
                        kept += 1
                        continue
                if not dry:
                    os.unlink(p)
                removed += 1
            except OSError:
                errors += 1
    word = "would remove" if dry else "removed"
    print(f"{word} {removed} ._ files; kept {kept} named ._ that are not AppleDouble; {errors} errors")


if __name__ == "__main__":
    main()
