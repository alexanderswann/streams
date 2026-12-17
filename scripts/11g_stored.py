"""Stored layers for one area: every source in data/stored_layers.csv read and kept along the reaches (see stored.py).

Run: AREA=<area> ../.venv/bin/python 11g_stored.py [key ...]     (keys limit the run to those layers)
Needs each region's streams_scored.gpkg (05_score.py). Writes MAP_OUT/context/stored/<key>.gpkg, MAP_OUT/stored_reach.csv.gz
and MAP_OUT/stored_manifest.csv; changes nothing else.
"""
import os, sys, datetime as dt, numpy as np, pandas as pd, geopandas as gpd
from config import AREA, REGIONS, CRS, MAP_OUT, AREA_STATES
import netfetch, stored

keys = set(sys.argv[1:])
rows = stored.for_states(stored.registry(), AREA_STATES)
rows = [r for r in rows if not keys or r["key"] in keys]
os.makedirs(f"{MAP_OUT}/context/stored", exist_ok=True)
reaches = pd.concat([gpd.read_file(f"{MAP_OUT}/{r}/streams_scored.gpkg")[["sid", "geometry"]].to_crs(CRS).assign(region=r)
                     for r in REGIONS], ignore_index=True)
reaches = gpd.GeoDataFrame(reaches, crs=CRS)
from shapely.geometry import box
W, S, E, N = gpd.GeoSeries([box(*reaches.total_bounds)], crs=CRS).buffer(3000).to_crs(4326).total_bounds
table, man = pd.DataFrame({"sid": reaches.sid}), []   # (columns are added one at a time)
mid = reaches.geometry.interpolate(0.5, normalized=True)
mid_ll = [(p.x, p.y) for p in gpd.GeoSeries(mid.values, crs=CRS).to_crs(4326)]
def save(g, path):
    """Write a layer as GeoPackage. GeoPackage names fields without regard to case, so a layer that carries both
    UniqueFireIdentifier and UNIQUEFIREIDENTIFIER (an ArcGIS view over two tables) cannot be written as it is: the later one is renamed."""
    seen, cols = set(), []
    for c in g.columns:
        k, n = str(c).lower(), str(c)
        while k in seen:
            n += "_2"; k = n.lower()
        seen.add(k); cols.append(n)
    if cols != [str(c) for c in g.columns]:
        g = g.copy(); g.columns = cols
    g.to_file(path, driver="GPKG")


for r in rows:
    t0 = dt.datetime.now()
    if r.get("how") == "tiles":
        try:
            v, note = stored.sample_tiles(r["url"], mid_ll, r["key"])
        except Exception as e:
            v, note = np.full(len(mid_ll), np.nan), f"not read ({type(e).__name__}: {str(e)[:100]})"
        table[f"{r['key']}_v"] = v
        got = int(np.isfinite(v).sum())
        codes = stored.tile_table(r["url"]) if got else None
        if codes:
            pd.DataFrame(codes).to_csv(f"{MAP_OUT}/context/stored/{r['key']}_codes.csv", index=False)
        man.append(dict(id=r["id"], key=r["key"], area=AREA, features=got, reaches_touched=got, layers="tiled imagery value at reach midpoint",
                        read=str(dt.date.today()), note=note))
        print(f"{r['key']}: tiles, value on {got}/{len(v)} reaches | {note}", flush=True)
        continue
    if r.get("how") == "colours":
        try:
            v, labels, note = stored.sample_colours(r["url"], r["layer"], mid_ll, r["key"])
            pd.DataFrame(dict(value=range(len(labels)), label=labels)).to_csv(f"{MAP_OUT}/context/stored/{r['key']}_codes.csv", index=False)
        except Exception as e:
            v, note = np.full(len(mid_ll), np.nan), f"not read ({type(e).__name__}: {str(e)[:100]})"
        table[f"{r['key']}_v"] = v
        got = int(np.isfinite(v).sum())
        man.append(dict(id=r["id"], key=r["key"], area=AREA, features=got, reaches_touched=got, layers="map colour class at reach midpoint",
                        read=str(dt.date.today()), note=note))
        print(f"{r['key']}: colours, class on {got}/{len(v)} reaches | {note}", flush=True)
        continue
    if stored.is_image(r["url"]):
        v, bad = stored.sample_image(r["url"], mid_ll[:stored.SAMPLE_BATCH], r["key"])
        if bad and not np.isfinite(v).any():       # no getSamples (mosaic dataset): export the box and read it here
            try:
                v, bad = stored.export_sample(r["url"], mid_ll, r["key"]), 0
            except Exception as e:
                v, bad = np.full(len(mid_ll), np.nan), f"{type(e).__name__} {str(e)[:80]}"
        elif not bad:
            v, bad = stored.sample_image(r["url"], mid_ll, r["key"])
        table[f"{r['key']}_v"] = v
        got = int(np.isfinite(v).sum())
        man.append(dict(id=r["id"], key=r["key"], area=AREA, features=got, reaches_touched=got, layers="ImageServer value at reach midpoint",
                        read=str(dt.date.today()), note=f"{bad}" if bad else ("" if got else "no value inside the study area")))
        print(f"{r['key']}: image, value on {got}/{len(v)} reaches" + (f" | {bad} failed batches" if bad else ""), flush=True)
        continue
    if r.get("how") == "file":
        g, why = stored.read_file(r, (W, S, E, N))
        n_feat = 0 if g is None else len(g)
        touched = 0
        if n_feat:
            save(g, f"{MAP_OUT}/context/stored/{r['key']}.gpkg")
            if (g.geom_type == "Point").all():
                a = stored.nearest(reaches, g)
                table[f"{r['key']}_what"], table[f"{r['key']}_km"] = a["what"].values, a.km.values
                touched = int(a.km.notna().sum())
            else:
                a = stored.along(reaches, g)
                table[f"{r['key']}_n"], table[f"{r['key']}_what"] = a.n.values, a["what"].values
                touched = int((a.n > 0).sum())
        man.append(dict(id=r["id"], key=r["key"], area=AREA, features=n_feat, reaches_touched=touched, layers="file",
                        read=str(dt.date.today()), note=why))
        print(f"{r['key']}: file, {n_feat} features, {touched} reaches" + (f" | {why}" if why else ""), flush=True)
        continue
    g, why = stored.read(r, (W, S, E, N))
    n_feat = 0 if g is None else len(g)
    touched = 0
    if g is not None and n_feat:
        save(g, f"{MAP_OUT}/context/stored/{r['key']}.gpkg")
        a = stored.along(reaches, g)
        table[f"{r['key']}_n"] = a.n.values
        table[f"{r['key']}_what"] = a["what"].values
        touched = int((a.n > 0).sum())
    elif g is not None:
        table[f"{r['key']}_n"] = 0
        table[f"{r['key']}_what"] = ""
    man.append(dict(id=r["id"], key=r["key"], area=AREA, features=n_feat, reaches_touched=touched,
                    layers=",".join(sorted(set(g["_layer"]))) if g is not None and n_feat else "", read=str(dt.date.today()),
                    note=why))
    print(f"{r['key']}: {n_feat} features, {touched} reaches within {stored.TOUCH_M} m" + (f" | {why}" if why else ""), flush=True)
table.to_csv(f"{MAP_OUT}/stored_reach.csv.gz", index=False)
pd.DataFrame(man).to_csv(f"{MAP_OUT}/stored_manifest.csv", index=False)
print(f"{AREA}: {len(rows)} layers, {int((pd.DataFrame(man).features > 0).sum()) if man else 0} with features inside the area")
