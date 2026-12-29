"""Stored layers for one area: every source in data/stored_layers.csv read and kept along the reaches (see stored.py).

Run: AREA=<area> ../.venv/bin/python 11g_stored.py [--merge] [--saved] [key ...]
     AREA=<area> ../.venv/bin/python 11g_stored.py --names [key ...]
  --names   nothing is read from any server: the names (<key>_what) are taken again from the layer files kept beside the
            map, where the file is the one the table was made from (as many features, the same counts on every reach)
  key ...   only those layers
  --saved   only the layers read from a file saved on this machine (stored.is_saved): a map whose stored layers the
            laptop read has them as "not read (no copy at ...)", since those files are on the Mac's drive only
  --merge   put what this run reads into the map's finished stored layers and keep the rest as it is (without it the
            table and the manifest hold this run's layers alone). A layer that can't be read now keeps what it had.
Needs each region's streams_scored.gpkg (05_score.py). Writes MAP_OUT/context/stored/<key>.gpkg, MAP_OUT/stored_reach.csv.gz
and MAP_OUT/stored_manifest.csv; changes nothing else.
"""
import os, re, sys, gc, time, pickle, hashlib, threading, concurrent.futures as cf, datetime as dt, numpy as np, pandas as pd, geopandas as gpd
from urllib.parse import urlsplit
from config import AREA, REGIONS, CRS, MAP_OUT, AREA_STATES
import netfetch, stored, rasterfiles, erddap

args = sys.argv[1:]
MERGE, SAVED, NAMES = "--merge" in args, "--saved" in args, "--names" in args
keys = {a for a in args if not a.startswith("--")}
if {a for a in args if a.startswith("--")} - {"--merge", "--saved", "--names"} or (NAMES and (MERGE or SAVED)):
    sys.exit(__doc__)
every = stored.for_states(stored.registry(), AREA_STATES)
rows = [r for r in every if (not keys or r["key"] in keys) and (not SAVED or stored.is_saved(r))]
TABLE, MANIFEST = f"{MAP_OUT}/stored_reach.csv.gz", f"{MAP_OUT}/stored_manifest.csv"
if (MERGE or NAMES) and not (os.path.exists(TABLE) and os.path.exists(MANIFEST)):
    sys.exit(f"STOP: {AREA} has no finished stored layers to merge into ({TABLE})")
os.makedirs(f"{MAP_OUT}/context/stored", exist_ok=True)
reaches = pd.concat([gpd.read_file(f"{MAP_OUT}/{r}/streams_scored.gpkg")[["sid", "geometry"]].to_crs(CRS).assign(region=r)
                     for r in REGIONS], ignore_index=True)
reaches = gpd.GeoDataFrame(reaches, crs=CRS)
from shapely.geometry import box
W, S, E, N = gpd.GeoSeries([box(*reaches.total_bounds)], crs=CRS).buffer(3000).to_crs(4326).total_bounds
table, man = pd.DataFrame({"sid": reaches.sid}), []   # (columns are added one at a time)
mid = reaches.geometry.interpolate(0.5, normalized=True)
mid_ll = [(p.x, p.y) for p in gpd.GeoSeries(mid.values, crs=CRS).to_crs(4326)]
_save_lock = threading.Lock()


def save(g, path):
    """Write a layer as GeoPackage, one at a time and whole or not at all: beside its place first, then put there, so a
    run that dies keeps the file it had (2026-12-24: central_vt's step died without a word while several rows wrote their
    files over the last run's in the same second). GeoPackage names fields without regard to case, so a layer that carries both
    UniqueFireIdentifier and UNIQUEFIREIDENTIFIER (an ArcGIS view over two tables) cannot be written as it is: the later one is renamed."""
    seen, cols = {"fid"}, []      # (GeoPackage keeps its own fid, the row key: a layer's own "fid" field, which may repeat
    for c in g.columns:           # across an ArcGIS view's tables, is renamed fid_2: Individual_Contaminants_2023_ARM, 2026-12-18)
        k, n = str(c).lower(), str(c)
        while k in seen:
            n += "_2"; k = n.lower()
        seen.add(k); cols.append(n)
    if cols != [str(c) for c in g.columns]:
        g = g.copy(); g.columns = cols
    part = f"{path[:-5]}.part.gpkg"
    with _save_lock:
        for f in (part, part + "-journal", part + "-wal", part + "-shm"):
            if os.path.exists(f):
                os.remove(f)
        g.to_file(part, driver="GPKG", layer=os.path.basename(path)[:-5])     # (else the layer is named for the part file)
        os.replace(part, path)


def put(df, path):
    """Write a finished table whole or not at all: a run that dies must not lose what was there."""
    tmp = path.replace(".csv", ".tmp.csv")
    df.to_csv(tmp, index=False)
    os.replace(tmp, path)


def old_table():
    words = [c for c in pd.read_csv(TABLE, nrows=0).columns if c.endswith("_what")]
    old = pd.read_csv(TABLE, low_memory=False, dtype=dict.fromkeys(words, str))      # (a name "2025" stays "2025", not 2025.0)
    old = old.assign(**{c: stored.whole(old[c]) for c in words})                    # (a merge before 2026-12-25 wrote that)
    if old.sid.astype(str).tolist() != reaches.sid.astype(str).tolist():
        sys.exit(f"STOP: {AREA}'s stored layers are of other reaches ({len(old):,}) than the map's now ({len(reaches):,}): "
                 "run the whole step, not --merge or --names")
    return old


def names_again():
    """--names: the table with each layer's names taken again from its kept file."""
    old, man = old_table(), pd.read_csv(MANIFEST).set_index("key")
    new, other = {}, []
    for r in rows:
        k, path = r["key"], f"{MAP_OUT}/context/stored/{r['key']}.gpkg"
        if f"{k}_n" not in old.columns or k not in man.index or not os.path.exists(path) or not man.features[k]:
            continue
        g = gpd.read_file(path)
        a = stored.along(reaches, g) if len(g) == man.features[k] else None
        if a is None or (a.n.values != pd.to_numeric(old[f"{k}_n"]).fillna(0).values).any():
            other.append(k)                      # (a file of another run than the table's: left alone)
            continue
        was = old[f"{k}_what"].astype(object).fillna("").astype(str) if f"{k}_what" in old.columns else pd.Series("", index=old.index)
        if (was.values != a["what"].astype(str).values).any():
            new[f"{k}_what"] = a["what"].values
            print(f"{k}: names on {int((was != '').sum())} -> {int((a['what'] != '').sum())} reaches", flush=True)
        _trim()
    if new:
        put(old.assign(**new), TABLE)
    print(f"{AREA}: names taken again on {len(new)} layers; {len(other)} files are of another run: {' '.join(other[:12])}")


_near, _near_lock = [], threading.Lock()


def near():
    """The reaches' surroundings for a layer too big to read whole (stored.near_shapes), made once, when first needed."""
    with _near_lock:
        if not _near:
            _near.append(stored.near_shapes(reaches))
    return _near[0]


RASTER_DAYS = 365


def rasters(r):
    """A how=raster row (rasterfiles.py): its grids' values at the reaches' midpoints, kept like a layer. One grid: its
    value is <key>_v. Several: <key>_v is the year's grid where one is named "annual", else their mean, and each one's
    values stand in context/stored/<key>_values.csv.gz. A class raster's names: <key>_codes.csv. Published grids don't
    change: what was read for the same reaches stands for RASTER_DAYS."""
    cols, note, names, codes = {}, "", [], []
    name = f"stored-raster-{netfetch.key(r['url'], r['layer'], r['where'], r['fields'], _points_key())}"

    def fetch():
        d = rasterfiles.sample(r, mid_ll, (W, S, E, N), stored.UA)
        return netfetch.Partial(d, d["note"]) if "rasters not read" in d["note"] else d
    try:
        d = netfetch.fresh_copy(name, RASTER_DAYS) or stored._kept(name, fetch, r["key"])
        names, note, codes = d["names"], d["note"], d.get("codes") or []
        v = np.array([[np.nan if x is None else x for x in c] for c in d["values"]], dtype=float).T
    except Exception as e:                       # noqa: BLE001 (noted, never the end of the step)
        v, note = np.full((len(mid_ll), 1), np.nan), f"not read ({type(e).__name__}: {str(e)[:120]})"
    n = np.isfinite(v).sum(axis=1)
    year = [k for k, x in enumerate(names) if "annual" in x.lower()]
    cols[f"{r['key']}_v"] = v[:, year[0]] if len(year) == 1 else np.where(n > 0, np.nansum(v, axis=1) / np.maximum(n, 1), np.nan)
    got = int((n > 0).sum())
    if codes and got:
        put(pd.DataFrame(codes), f"{MAP_OUT}/context/stored/{r['key']}_codes.csv")
    if len(names) > 1 and got:
        put(pd.concat([table[["sid"]], pd.DataFrame(v, columns=names, index=table.index)], axis=1),
            f"{MAP_OUT}/context/stored/{r['key']}_values.csv.gz")
    m = dict(id=r["id"], key=r["key"], area=AREA, features=got, reaches_touched=got, layers=f"{len(names)} grids' values at reach midpoint",
             read=str(dt.date.today()), note=note or ("" if got else "no value inside the study area"))
    return cols, m, f"{r['key']}: {len(names)} grids, value on {got}/{len(v)} reaches" + (f" | {note}" if note else "")


def _points_key():
    return hashlib.sha1(";".join(f"{x:.6f},{y:.6f}" for x, y in mid_ll).encode()).hexdigest()[:16]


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
        else:
            v, bad = stored.sample_image(r["url"], mid_ll, r["key"])
        cols[f"{r['key']}_v"] = v
        got = int(np.isfinite(v).sum())
        m = (dict(id=r["id"], key=r["key"], area=AREA, features=got, reaches_touched=got, layers="ImageServer value at reach midpoint",
                        read=str(dt.date.today()), note=f"{bad}" if bad else ("" if got else "no value inside the study area")))
        msg = (f"{r['key']}: image, value on {got}/{len(v)} reaches" + (f" | {bad} failed batches" if bad else ""))
        return cols, m, msg
    if r.get("how") == "raster":
        return rasters(r)
    if r.get("how") in ("file", "table", "ogc", "erddap"):
        g, why = {"file": stored.read_file, "table": stored.read_table, "ogc": stored.read_ogc, "erddap": erddap.read}[r["how"]](r, (W, S, E, N))
        g = stored.without_people(g)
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
        m = (dict(id=r["id"], key=r["key"], area=AREA, features=n_feat, reaches_touched=touched, layers=r["how"],
                        read=str(dt.date.today()), note=why))
        msg = (f"{r['key']}: {r['how']}, {n_feat} features, {touched} reaches" + (f" | {why}" if why else ""))
        return cols, m, msg
    g, why = stored.read(r, (W, S, E, N), near)
    g = stored.without_people(g)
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


def kept_row(folder, sig, key, days=7):
    """A row's result kept by a run that was stopped, when it is of the same reaches (sig) and under `days` old."""
    try:
        p = f"{folder}/{key}.pkl"
        if time.time() - os.path.getmtime(p) > days * 86400:
            return None
        with open(p, "rb") as f:
            got_sig, res = pickle.load(f)
        return res if got_sig == sig and res[1]["key"] == key else None
    except Exception:
        return None


def keep_row(folder, sig, res):
    """Keep one finished row's result (whole or not at all) until the run's table is written."""
    os.makedirs(folder, exist_ok=True)
    p = f"{folder}/{res[1]['key']}.pkl"
    with open(p + ".tmp", "wb") as f:
        pickle.dump((sig, res), f)
    os.replace(p + ".tmp", p)


def _trim():
    """Hand freed memory back to the system after a row (Linux keeps it otherwise: 2026-12-23 or_cascades' run grew
    to 21.7 GB over four big Washington layers and was killed by the laptop's memory rule)."""
    gc.collect()
    try:
        import ctypes
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass


# A whole run that is stopped picks up where it was (2026-12-23: or_cascades was killed at row 265 of 266 after 9 hours
# and nothing was written, since the table is written at the end): each finished row is kept in PARTIAL until then.
# Rows that failed are kept too (a --merge of their keys rereads them). STORED_RESUME=0 starts from nothing.
PARTIAL = f"{MAP_OUT}/context/stored/.partial"
SIG = hashlib.sha1("\n".join(reaches.sid.astype(str)).encode()).hexdigest()[:16]
RESUME = not (MERGE or SAVED or keys)


def _run(r):
    if RESUME and os.environ.get("STORED_RESUME", "1") != "0":
        res = kept_row(PARTIAL, SIG, r["key"])
        if res is not None:
            return res[0], res[1], res[2] + " (kept from the run that was stopped)"
    res = _run1(r)
    if RESUME:
        keep_row(PARTIAL, SIG, res)
    _trim()
    return res


def _run1(r):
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


if NAMES:
    names_again()
    sys.exit()

_ = reaches.sindex                     # (built once here, not by several rows at the same moment)
results = run_all(rows, _run, done=lambda i, res: print(res[2], flush=True))


def merged(old, old_man, results, order):
    """(table, manifest) of a finished run with these results put in: a layer's columns and manifest row are replaced,
    or added; a layer that could not be read now, or only in part, keeps what it had when that was more. Manifest in the registry's order (`order`: keys)."""
    drop, new, rows_ = [], {}, {m["key"]: m for m in old_man.to_dict("records")}
    for cols, m, _msg in results:
        k = m["key"]
        if str(m["note"]).startswith("not read") and k in rows_ and not str(rows_[k]["note"]).startswith("not read"):
            continue
        fault = re.search(r"Error|HostDown|not listed|(^|: )not read|^\d+$", str(m["note"]))     # (^\d+$: an image's failed batches)
        if fault and k in rows_ and rows_[k]["features"] > m["features"]:
            continue                                # (a server down now, for the layer or a part of it: "service not
                                                    # listed" would have put 0 features over what was read, 2026-12-24)
        if "kept to its first" in str(m["note"]) and k in rows_ and "kept to its first" not in str(rows_[k]["note"]) \
                and not str(rows_[k]["note"]).startswith("not read"):
            continue                                # (a big layer read whole before, only to the cap now: la's
                                                    # statewide parcels fell from 18,748 reaches to 4,104, 2026-12-23)
        drop += [c for c in (f"{k}_v", f"{k}_n", f"{k}_what", f"{k}_km") if c in old.columns]
        new.update(cols)
        rows_[k] = m
    at = {k: i for i, k in enumerate(order)}
    man_ = sorted(rows_.values(), key=lambda m: at.get(m["key"], len(at)))
    return (pd.concat([old.drop(columns=drop), pd.DataFrame(new, index=old.index)], axis=1),
            pd.DataFrame(man_, columns=list(old_man.columns)))


if MERGE:
    table, man = merged(old_table(), pd.read_csv(MANIFEST).fillna({"note": "", "layers": ""}), results, [r["key"] for r in every])
else:
    allcols = {}
    for cols, m, _msg in results:
        allcols.update(cols)
        man.append(m)
    table, man = pd.concat([table, pd.DataFrame(allcols, index=table.index)], axis=1), pd.DataFrame(man)
for df, path in ((table, TABLE), (man, MANIFEST)):       # (whole or not at all: a merge must not lose what was there)
    put(df, path)
if RESUME:
    import shutil
    shutil.rmtree(PARTIAL, ignore_errors=True)
print(f"{AREA}: {len(rows)} layers{' merged in' if MERGE else ''}, {int((man.features > 0).sum()) if len(man) else 0} with features inside the area")
if SAVED:
    lack = [m["key"] for _c, m, _msg in results if "no copy at" in str(m["note"])]
    if lack:
        sys.exit(f"{len(lack)} of the {len(rows)} saved files' layers have no file on this machine: {', '.join(lack[:8])}")
