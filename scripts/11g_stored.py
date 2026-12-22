"""Stored layers for one area: every source in data/stored_layers.csv read and kept along the reaches (see stored.py).

Run: AREA=<area> ../.venv/bin/python 11g_stored.py [key ...]     (keys limit the run to those layers)
Needs each region's streams_scored.gpkg (05_score.py). Writes MAP_OUT/context/stored/<key>.gpkg, MAP_OUT/stored_reach.csv.gz
and MAP_OUT/stored_manifest.csv; changes nothing else.
"""
import os, sys, concurrent.futures as cf, datetime as dt, numpy as np, pandas as pd, geopandas as gpd
from urllib.parse import urlsplit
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
    seen, cols = {"fid"}, []      # (GeoPackage keeps its own fid, the row key: a layer's own "fid" field, which may repeat
    for c in g.columns:           # across an ArcGIS view's tables, is renamed fid_2: Individual_Contaminants_2023_ARM, 2026-12-18)
        k, n = str(c).lower(), str(c)
        while k in seen:
            n += "_2"; k = n.lower()
        seen.add(k); cols.append(n)
    if cols != [str(c) for c in g.columns]:
        g = g.copy(); g.columns = cols
    g.to_file(path, driver="GPKG")


def one(r):
    """One registry row: its features or values read (the network part) and counted along the reaches. Returns
    (the reach table's columns for it, its manifest row, its log line); writes its own files only."""
    cols = {}
    t0 = dt.datetime.now()
    if r.get("how") == "tiles":
        try:
            v, note = stored.sample_tiles(r["url"], mid_ll, r["key"])
        except Exception as e:
            v, note = np.full(len(mid_ll), np.nan), f"not read ({type(e).__name__}: {str(e)[:100]})"
        cols[f"{r['key']}_v"] = v
        got = int(np.isfinite(v).sum())
        codes = stored.tile_table(r["url"]) if got else None
        if codes:
            pd.DataFrame(codes).to_csv(f"{MAP_OUT}/context/stored/{r['key']}_codes.csv", index=False)
        m = (dict(id=r["id"], key=r["key"], area=AREA, features=got, reaches_touched=got, layers="tiled imagery value at reach midpoint",
                        read=str(dt.date.today()), note=note))
        msg = (f"{r['key']}: tiles, value on {got}/{len(v)} reaches | {note}")
        return cols, m, msg
    if r.get("how") == "colours":
        try:
            v, labels, note = stored.sample_colours(r["url"], r["layer"], mid_ll, r["key"])
            pd.DataFrame(dict(value=range(len(labels)), label=labels)).to_csv(f"{MAP_OUT}/context/stored/{r['key']}_codes.csv", index=False)
        except Exception as e:
            v, note = np.full(len(mid_ll), np.nan), f"not read ({type(e).__name__}: {str(e)[:100]})"
        cols[f"{r['key']}_v"] = v
        got = int(np.isfinite(v).sum())
        m = (dict(id=r["id"], key=r["key"], area=AREA, features=got, reaches_touched=got, layers="map colour class at reach midpoint",
                        read=str(dt.date.today()), note=note))
        msg = (f"{r['key']}: colours, class on {got}/{len(v)} reaches | {note}")
        return cols, m, msg
    if stored.is_image(r["url"]):
        v, bad = stored.sample_image(r["url"], mid_ll[:stored.SAMPLE_BATCH], r["key"])
        if bad and not np.isfinite(v).any():       # no getSamples (mosaic dataset): export the box and read it here
            try:
                v, bad = stored.export_sample(r["url"], mid_ll, r["key"]), 0
            except Exception as e:
                v, bad = np.full(len(mid_ll), np.nan), f"{type(e).__name__} {str(e)[:80]}"
        elif not bad:
            v, bad = stored.sample_image(r["url"], mid_ll, r["key"])
        cols[f"{r['key']}_v"] = v
        got = int(np.isfinite(v).sum())
        m = (dict(id=r["id"], key=r["key"], area=AREA, features=got, reaches_touched=got, layers="ImageServer value at reach midpoint",
                        read=str(dt.date.today()), note=f"{bad}" if bad else ("" if got else "no value inside the study area")))
        msg = (f"{r['key']}: image, value on {got}/{len(v)} reaches" + (f" | {bad} failed batches" if bad else ""))
        return cols, m, msg
    if r.get("how") == "file":
        g, why = stored.read_file(r, (W, S, E, N))
        n_feat = 0 if g is None else len(g)
        touched = 0
        if n_feat:
            save(g, f"{MAP_OUT}/context/stored/{r['key']}.gpkg")
            if (g.geom_type == "Point").all():
                a = stored.nearest(reaches, g)
                cols[f"{r['key']}_what"], cols[f"{r['key']}_km"] = a["what"].values, a.km.values
                touched = int(a.km.notna().sum())
            else:
                a = stored.along(reaches, g)
                cols[f"{r['key']}_n"], cols[f"{r['key']}_what"] = a.n.values, a["what"].values
                touched = int((a.n > 0).sum())
        m = (dict(id=r["id"], key=r["key"], area=AREA, features=n_feat, reaches_touched=touched, layers="file",
                        read=str(dt.date.today()), note=why))
        msg = (f"{r['key']}: file, {n_feat} features, {touched} reaches" + (f" | {why}" if why else ""))
        return cols, m, msg
    g, why = stored.read(r, (W, S, E, N))
    n_feat = 0 if g is None else len(g)
    touched = 0
    if g is not None and n_feat:
        save(g, f"{MAP_OUT}/context/stored/{r['key']}.gpkg")
        a = stored.along(reaches, g)
        cols[f"{r['key']}_n"] = a.n.values
        cols[f"{r['key']}_what"] = a["what"].values
        touched = int((a.n > 0).sum())
    elif g is not None:
        cols[f"{r['key']}_n"] = 0
        cols[f"{r['key']}_what"] = ""
    m = (dict(id=r["id"], key=r["key"], area=AREA, features=n_feat, reaches_touched=touched,
                    layers=",".join(sorted(set(g["_layer"]))) if g is not None and n_feat else "", read=str(dt.date.today()),
                    note=why))
    msg = (f"{r['key']}: {n_feat} features, {touched} reaches within {stored.TOUCH_M} m" + (f" | {why}" if why else ""))
    return cols, m, msg


# Rows are read several at a time (2026-12-17: one at a time a California map's 875 rows took over a day, mostly waiting on
# servers that don't answer): STORED_WORKERS at once, at most PER_HOST from any one host. A row is handed to a worker only
# when its host has room (2026-12-22: workers that took a row and then waited for its host's turn all ended up waiting on
# one host, gis.dcnr.pa.gov with 26 rows, and rows of idle hosts never started). The reach table and the manifest come out
# in the registry's order whatever order the rows finish in.
WORKERS = max(1, int(os.environ.get("STORED_WORKERS", "8")))
PER_HOST = 2


def _host_of(r):
    return urlsplit(str(r["url"]).strip()).netloc or str(r["url"])[:40]


def _run(r):
    try:
        return one(r)
    except Exception as e:           # one layer that can't be read or written is noted, never the end of the step (2026-12-18:
        why = f"not read ({type(e).__name__}: {str(e)[:160]})"   # three California maps lost 4 h each to one layer)
        return {}, dict(id=r["id"], key=r["key"], area=AREA, features=0, reaches_touched=0, layers="",
                        read=str(dt.date.today()), note=why), f"{r['key']}: {why}"


def run_all(rows, run, workers=WORKERS, per_host=PER_HOST, host_of=_host_of, done=lambda i, res: None):
    """run(row) for every row, `workers` at once and at most `per_host` of one host at once; a row is started only when
    its host has room, so a slow host never holds a worker that another host's row could use. Results in rows' order."""
    queues = {}
    for i, r in enumerate(rows):
        queues.setdefault(host_of(r), []).append(i)
    busy = {h: 0 for h in queues}
    results, futs = [None] * len(rows), {}
    with cf.ThreadPoolExecutor(workers) as ex:
        while queues or futs:
            for h in list(queues):                  # one row per host per pass, across the hosts in turn
                if len(futs) >= workers:
                    break
                if busy[h] < per_host:
                    i = queues[h].pop(0)
                    if not queues[h]:
                        del queues[h]
                    busy[h] += 1
                    futs[ex.submit(run, rows[i])] = (i, h)
            if not futs:
                continue
            fin, _ = cf.wait(futs, return_when=cf.FIRST_COMPLETED)
            for f in fin:
                i, h = futs.pop(f)
                busy[h] -= 1
                results[i] = f.result()
                done(i, results[i])
    return results


_ = reaches.sindex                     # (built once here, not by several rows at the same moment)
results = run_all(rows, _run, done=lambda i, res: print(res[2], flush=True))
allcols = {}
for cols, m, _msg in results:
    allcols.update(cols)
    man.append(m)
table = pd.concat([table, pd.DataFrame(allcols, index=table.index)], axis=1)
table.to_csv(f"{MAP_OUT}/stored_reach.csv.gz", index=False)
pd.DataFrame(man).to_csv(f"{MAP_OUT}/stored_manifest.csv", index=False)
print(f"{AREA}: {len(rows)} layers, {int((pd.DataFrame(man).features > 0).sum()) if man else 0} with features inside the area")
