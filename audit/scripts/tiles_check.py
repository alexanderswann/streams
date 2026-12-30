"""The vector tiles of a build against its data (tiles.py): for each area
  - map.pmtiles reads back through GDAL's own PMTiles reader, every layer;
  - every reach is in the zoom-13 tiles (ids 0..n-1), and its tile properties (numbers scaled back, xi/yi as x/y) with
    its detail.pmtiles record give exactly the data's properties, key by key (nulls and empty strings included);
  - every drop, lake, known fall and trout record whose popup html went to detail.pmtiles finds it there;
  - the heaviest tile per zoom (gzip KB), and the files' sizes.
Exit 1 on any failure. Usage: audit/scripts/tiles_check.py <output folder> [area ...]"""
import gzip, json, os, sys, warnings
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import pyogrio
import tilelib, tiles

warnings.filterwarnings("ignore")
OUT = sys.argv[1]
import sitefile
AREAS = sys.argv[2:] or [a for a in sitefile.areas(OUT, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
                         if os.path.exists(f"{OUT}/{a}/map.pmtiles")]      # config.py's areas with tiles (2026-11-30)
DERIVED = {"cd", "lc", "hm", "hs", "xi", "yi"}        # hs: the stocked score's "When" values (tiles.py, stocked.when_values)
bad = 0
for area in AREAS:
    d = f"{OUT}/{area}"
    D = tiles.load_js(f"{d}/map3d_data.js"); D.update(tiles.load_js(f"{d}/map3d_layers.js") or {})
    S, L = D["streams"]["features"], (D.get("streams_lake") or {}).get("features", [])
    n0, feats = len(S), S + L
    problems = []
    layers = [x[0] for x in pyogrio.list_layers(f"{d}/map.pmtiles")]
    df = pyogrio.read_dataframe(f"{d}/map.pmtiles", layer="streams", ZOOM_LEVEL="13", read_geometry=False)
    df = df.drop_duplicates("mvt_id").set_index("mvt_id")
    if set(df.index) != set(range(len(feats))):
        problems.append(f"reaches in the z13 tiles: {len(df)} of {len(feats)}")
    det, _ = tilelib.read_pmtiles(f"{d}/detail.pmtiles")
    det = {(x, y): json.loads(gzip.decompress(b)) for (z, x, y), b in det.items()}
    nd = 0
    for i, f in enumerate(feats):
        p = dict(f["properties"])
        if i >= n0:
            p["lk"] = 1
        # whose land the banks are (tiles.land_letter, the public access filter): made with the tiles and not in the data; tiles from before it have none
        if "ld" in df.columns and tiles.land_letter(p):
            p["ld"] = tiles.land_letter(p)
        if i not in df.index:
            continue
        row = df.loc[i]
        t = {k: (v.item() if hasattr(v, "item") else v) for k, v in row.items()
             if k not in DERIVED and v is not None and not (isinstance(v, float) and np.isnan(v))}
        for k, m in tiles.SCALE.items():
            if k in t:
                t[k] = t[k] / m
        t["x"], t["y"] = int(row["xi"]) / 1e5, int(row["yi"]) / 1e5
        _, tx, ty = tilelib.lonlat_tile(p["x"], p["y"], tiles.DETAIL_Z)
        rec = (det.get((tx, ty)) or {}).get("s", {}).get(str(i))
        if rec is None:
            problems.append(f"reach {i}: no detail record"); continue
        rec = {k: v for k, v in rec.items() if k != "rt"}
        got = {**t, **rec}
        diff = [k for k in set(p) | set(got) if p.get(k, "<none>") != got.get(k, "<none>")
                and not (k in t and p.get(k) is not None and isinstance(p.get(k), (int, float)) and abs(got[k] - p[k]) < 1e-9)]
        if diff:
            nd += 1
            if nd <= 5:
                problems.append(f"reach {i}: " + ", ".join(f"{k} {p.get(k, '<none>')!r} != {got.get(k, '<none>')!r}" for k in sorted(diff)[:4]))
    if nd > 5:
        problems.append(f"... {nd} reaches differ in all")
    for name, (_, _, _, moved) in tiles.TILED.items():
        if not moved or not D.get(name):
            continue
        have = {(x, y, int(j)) for (x, y), c in det.items() for j in c.get(name, {})}
        miss = 0
        for j, f in enumerate(D[name]["features"]):
            if f.get("geometry") and any(k in f["properties"] for k in moved):
                pt = tiles.shape(f["geometry"]).representative_point()
                _, tx, ty = tilelib.lonlat_tile(pt.x, pt.y, tiles.DETAIL_Z)
                miss += (tx, ty, j) not in have
        if miss:
            problems.append(f"{name}: {miss} popups missing from detail")
        # each feature in the tiles finds its own popup by its id and dk (what map_tiles.js full() asks for)
        if name in layers:
            t13 = pyogrio.read_dataframe(f"{d}/map.pmtiles", layer=name, ZOOM_LEVEL="13", read_geometry=False)
            wrong = 0
            for fid, dk in t13.drop_duplicates("mvt_id")[["mvt_id", "dk"]].itertuples(index=False):
                if dk is None or (isinstance(dk, float) and np.isnan(dk)):
                    continue
                x, y = map(int, dk.split("/"))
                src = D[name]["features"][int(fid)]["properties"]
                got = (det.get((x, y)) or {}).get(name, {}).get(str(int(fid)))
                wrong += got is None or any(got.get(k) != src.get(k) for k in moved)
            if wrong:
                problems.append(f"{name}: {wrong} features whose id doesn't find their own popup")
    T, meta = tilelib.read_pmtiles(f"{d}/map.pmtiles")
    heavy = {}
    for (z, x, y), b in T.items():
        heavy[z] = max(heavy.get(z, 0), len(b))
    # as built (plain) or as the site keeps them (map3d_core.js, index.js and names.js as .gz since 2026-11-25: their
    # packed size, as downloaded); a file the map doesn't have is left out
    size = {f: round(os.path.getsize(p) / 1e6, 2) for f in ("map.pmtiles", "detail.pmtiles", "map3d_core.js", "index.js", "names.js")
            for p in [sitefile.where(f"{d}/{f}")] if p}
    print(f"{area}: {'FAIL' if problems else 'ok'}; {len(feats):,} reaches, {len(layers)} layers; MB {size}; "
          f"heaviest tile KB by zoom {{{', '.join(f'{z}: {v // 1000}' for z, v in sorted(heavy.items()))}}}")
    for q in problems:
        print("   ", q)
    bad += bool(problems)
sys.exit(1 if bad else 0)
