"""Smaller storage's proof: every map built from the converted data equals the map built before (2026-12-16).

    python tools/storage/proof_check.py <root A> <root B> [<area> ...] [--out <dir>]

A is a build of the base commit on the data as it was; B a build of the smaller-storage branch after
convert_grids.py and scripts/nhdtrim.py ran on that data (README.md in this folder). Every area both roots built is
compared with tools/worker/compare_builds.py (data/derived/<area> and output/<area>): the same bytes, or the same
content in other bytes (grid cells bit for bit, GeoPackage features, table rows). The storage changes are lossless, so
nothing may differ: no float tolerance is allowed. Exit 0 only when every area passes, with 0 mi of lines gone or new
and no fish-score move, and with every file built on both sides: a file neither build made ("NOT BUILT") proves
nothing about the change, so an area that has one doesn't pass (2026-12-24). Nor does an area whose data B didn't
convert whole, or A did: every HU4 file in data/raw/_national and every elevation tile of the area is looked at
(2026-12-24: nhdtrim.py had stopped at the 16th of 38 files, and central_vt passed with one of its two not trimmed).
One report per area and SUMMARY.md go to
--out (default: ./proof_<A>_vs_<B>).
"""
import contextlib, io, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "worker"))
import compare_builds  # noqa: E402



def converted(root, area):
    """(HU4 files trimmed, HU4 files, elevation tiles stored smaller, float elevation tiles) of a root."""
    import glob, rasterio
    sys.path.insert(0, HERE), sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "scripts"))
    import convert_grids, nhdtrim
    hu4 = glob.glob(f"{root}/data/raw/_national/NHD_H_*_HU4_GPKG.gpkg")
    tiles = []
    for p in glob.glob(f"{root}/data/raw/{area}/*/dem_tiles/*.tif"):
        with rasterio.open(p) as d:
            if d.dtypes[0].startswith("float"):
                tiles.append(p)
    return (sum(not nhdtrim.to_drop(p) for p in hu4), len(hu4), sum(map(convert_grids.done, tiles)), len(tiles))


args = sys.argv[1:]
out = None
if "--out" in args:
    i = args.index("--out")
    out = args[i + 1]
    del args[i:i + 2]
if len(args) < 2:
    print(__doc__)
    sys.exit(2)
ra, rb, areas = args[0], args[1], args[2:]
if not areas:   # the areas both builds made, as their output folders say
    has = lambda r: {d for d in os.listdir(os.path.join(r, "output"))
                     if os.path.exists(os.path.join(r, "output", d, "stream_reaches_ranked.csv"))}
    areas = sorted(has(ra) & has(rb))
    only = sorted(has(ra) ^ has(rb))
    if only:
        print(f"built on one side only (not compared): {', '.join(only)}")
out = out or f"proof_{os.path.basename(os.path.normpath(ra))}_vs_{os.path.basename(os.path.normpath(rb))}"
os.makedirs(out, exist_ok=True)
rows, bad = [], 0
for a in areas:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            rc = compare_builds.compare(ra, rb, a)
        except Exception as e:   # noqa: BLE001 (a comparison that fails is a failed proof)
            print(f"comparison failed: {type(e).__name__}: {e}")
            rc = 2
    t = buf.getvalue()
    ca, cb = converted(ra, a), converted(rb, a)
    conv_ok = ca[0] == ca[2] == 0 and cb[0] == cb[1] == ca[1] > 0 and cb[2] == cb[3] == ca[3] > 0
    t += (f"\nconversion: {'as it should be' if conv_ok else 'NOT AS IT SHOULD BE'}; HU4 files trimmed: A {ca[0]} of {ca[1]}, "
          f"B {cb[0]} of {cb[1]}; elevation tiles converted: A {ca[2]} of {ca[3]}, B {cb[2]} of {cb[3]}\n")
    open(os.path.join(out, f"{a}.txt"), "w").write(t)
    m = re.search(r"files: (\d+) the same bytes, (\d+) the same content.*?, (\d+) different, (\d+) only in A, (\d+) only in B", t)
    far = re.findall(r"from [AB]'s: ([\d.]+) mi", t)      # A's lines from B's, and B's from A's
    fish = re.search(r"fish score moves: any (\d+)", t)
    lines_ok = all(float(x) == 0 for x in far) if far else "no streams_drawn" not in t
    fish_n = int(fish.group(1)) if fish else 0
    left = re.search(r"NOT BUILT: (\d+)", t)
    left = int(left.group(1)) if left else 0
    ok = rc == 0 and lines_ok and fish_n == 0 and left == 0 and conv_ok
    bad += not ok
    f = m.groups() if m else ("?",) * 5
    rows.append(f"| {a} | {'PASS' if ok else 'FAIL'} | {f[0]} | {f[1]} | {f[2]} | {f[3]} / {f[4]} | {left} | {cb[0]} of {cb[1]}, {cb[2]} of {cb[3]} | "
                f"{' / '.join(far) if far else '-'} | {fish_n} |")
    print(rows[-1], flush=True)
head = ("| map | result | same bytes | same content | different | only A / only B | not built | B's files converted: NHD, elevation "
        "| lines off by 3 ft+ (mi, A / B) | fish moves |\n|---|---|---|---|---|---|---|---|---|---|")
summary = (f"# Smaller storage proof: {ra} (A) vs {rb} (B)\n\n{head}\n" + "\n".join(rows) +
           f"\n\n{len(areas) - bad} of {len(areas)} maps pass.\n")
open(os.path.join(out, "SUMMARY.md"), "w").write(summary)
print(f"\n{len(areas) - bad} of {len(areas)} maps pass; reports in {out}")
sys.exit(0 if bad == 0 and areas else 1)
