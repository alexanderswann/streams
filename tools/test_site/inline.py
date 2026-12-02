"""Put a changed page file into a map's built pages, where 06_map inlined it verbatim (deploy.sh's page-only fast path).
    python inline.py <scripts dir> <old file> <new file> <page> [<page> ...]
06_map inlines scripts/map_*.js, layer_order.js and the map CSS files into the pages as they are, read whole
(_page_file in 06_map.py). So a built page holds the old file's text, once per place it went in: it is swapped for the
new file's text. Exit 1, touching no page, when it can't be done that way (deploy.sh then runs 06_map):
- the old or the new file is missing (a file added or dropped: 06_map's own code decides where it goes);
- the old text is short (under 200 characters: it could match something else) or is in no page;
- weblib.localize would change the new text (it rewrites the 3D page's head after inlining: the page would not hold
  the file as it is).
The 2D page is the 3D page with window.MAP_FLAT set (06_map.py, since 2026-11-30), so both hold the same text."""
import os, sys

scr, old_p, new_p, pages = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
name = os.path.basename(new_p)


def stop(why):
    print(f"{name}: {why}: 06_map instead")
    sys.exit(1)


if not (os.path.isfile(old_p) and os.path.isfile(new_p)):
    stop("added or dropped")
old, new = open(old_p, encoding="utf-8").read(), open(new_p, encoding="utf-8").read()
if len(old) < 200:
    stop("too short to find safely")
sys.path.insert(0, scr)
import weblib
try:
    if weblib.localize(new, "../") != new:
        stop("weblib.localize would change it")
except SystemExit as e:
    if e.code not in (None, 0, 1):
        stop("weblib.localize refuses it")
    raise
texts = {p: open(p, encoding="utf-8").read() for p in pages if os.path.isfile(p)}
found = {p: t.count(old) for p, t in texts.items()}
if not sum(found.values()):
    stop("its old text is in no built page")
for p, n in found.items():
    if n:
        open(p, "w", encoding="utf-8").write(texts[p].replace(old, new))
print(f"{name}: swapped into " + ", ".join(f"{os.path.basename(p)}" + (f" ({n}x)" if n > 1 else "")
                                           for p, n in found.items() if n))
