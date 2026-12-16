"""National Water Model v3.0 retrospective: modelled summer flow of every reach, year by year (2026-12-16).

NOAA's public bucket (AWS Open Data, no key): hourly modelled streamflow with no data assimilation, so a model's
estimate everywhere, at gauges too. Two domains:
  CONUS     keyed to NHDPlus V2 COMIDs, the reaches of 02b_download_flow.py's nhdplus_v2.gpkg, 1979-02 to 2023-01.
  Alaska    the model's own reach ids (not NHDPlus), with a point (latitude, longitude), stream order and gauge id
            per reach, 1981 to 2019. Taken for the reaches whose point lies in the map's boxes; joining them to the
            map's flow lines is left to the reader of the table.
The zarr store is read chunk by chunk (672 hours x 30,000 reaches, zstd) and decoded in memory: no raw file is written.
Kept, one small file per year and group of 30,000 reaches, in NWM_CACHE (default data/raw/_national/nwm):
July-October of each year only (the pipeline's dry season, DRY_MONTHS).

Tables (flows in cfs), one row per reach and year:
  <flow>/nwm_summer.csv       comid, year, jul_cfs, aug_cfs, sep_cfs, oct_cfs, low7_cfs, zero_days
  <flow>/nwm_summer_ak.csv    nwm_id, year, (the same), lat, lon, order, gage_id
  jul..oct_cfs  the month's mean flow; low7_cfs  the lowest 7-day mean within July-October; zero_days  the days of
  July-October whose mean is under 0.01 m3/s (0.35 cfs): the store keeps flows in steps of 0.01 m3/s, so this is "no
  flow the model can express", not a dry bed.
No score reads these tables.

records() is 02b_download_flow.py's hook: it writes the tables from the cache, and downloads what the cache lacks only
with NWM_FETCH=1 (gigabytes: about 400 MB per year and 10 groups of reaches). Without it, it says what is missing and
leaves any earlier table alone. To fill the cache outside a build, for the CONUS maps:

    .venv/bin/python scripts/nwm.py <data/raw folder> [--areas la,ne_ct] [--years 2011-2022] [--out DIR]
"""
import os, sys, json, time, glob, argparse, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
import netfetch

BASE = "https://noaa-nwm-retrospective-3-0-pds.s3.amazonaws.com"
DOMAINS = {"conus": dict(url=f"{BASE}/CONUS/zarr/chrtout.zarr", start=dt.datetime(1979, 2, 1, 1), last_year=2022),
           "alaska": dict(url=f"{BASE}/Alaska/zarr/chrtout.zarr", start=dt.datetime(1981, 1, 1, 1), last_year=2019)}
FIRST_YEAR = 2011               # as 02b_download_flow.py's FIRST_YEAR
MONTHS = (7, 10)                # as its DRY_MONTHS
CFS = 35.3146667                # per m3/s
ZERO_CMS = 0.01
COLS = ["jul_cfs", "aug_cfs", "sep_cfs", "oct_cfs", "low7_cfs", "zero_days"]
WORKERS = int(os.environ.get("NWM_WORKERS", 6))


def default_cache():
    if os.environ.get("NWM_CACHE"):
        return os.environ["NWM_CACHE"]
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return f"{root}/data/raw/_national/nwm"


def _get(url):
    return netfetch.fetch("GET", url, tries=4, timeout=120).content


class Store:
    """One domain's zarr store: its array layouts, and chunks decoded in memory."""

    def __init__(self, domain, cache):
        self.domain, self.cache = domain, f"{cache}/{domain}"
        self.url, self.start = DOMAINS[domain]["url"], DOMAINS[domain]["start"]
        os.makedirs(self.cache, exist_ok=True)
        self._meta = None

    @property
    def meta(self):
        if self._meta is None:
            p = f"{self.cache}/zmetadata.json"
            if not os.path.exists(p):
                _write(p, _get(f"{self.url}/.zmetadata"))
            self._meta = json.load(open(p))["metadata"]
            units = self._meta["time/.zattrs"]["units"]
            if units != f"hours since {self.start:%Y-%m-%dT%H:%M:%S}":
                raise RuntimeError(f"NWM {self.domain}: time runs as '{units}', not from {self.start}")
        return self._meta

    def chunk(self, name, key):
        """Array `name`'s chunk `key` as stored (integers unscaled), in the chunk's shape."""
        import zstandard
        z = self.meta[f"{name}/.zarray"]
        if z["compressor"]["id"] != "zstd" or z["filters"] or z["order"] != "C":
            raise RuntimeError(f"NWM {self.domain} {name}: stored in a form this reader doesn't know")
        n = int(np.prod(z["chunks"])) * np.dtype(z["dtype"]).itemsize
        raw = zstandard.ZstdDecompressor().decompress(_get(f"{self.url}/{name}/{key}"), max_output_size=n)
        if len(raw) != n:
            raise RuntimeError(f"NWM {self.domain} {name}/{key}: {len(raw)} bytes, expected {n}")
        return np.frombuffer(raw, z["dtype"]).reshape(z["chunks"])

    def column(self, name):
        """A whole per-reach array (feature_id, latitude, ...), kept in the cache."""
        p = f"{self.cache}/{name}.npy"
        if os.path.exists(p):
            return np.load(p)
        z = self.meta[f"{name}/.zarray"]
        a = np.concatenate([self.chunk(name, str(i))
                            for i in range(-(-z["shape"][0] // z["chunks"][0]))])[:z["shape"][0]]
        tmp = p + ".tmp.npy"
        np.save(tmp, a)
        os.replace(tmp, p)
        return a

    def locate(self, ids):
        """(ids found, their positions in the store), both in the store's order."""
        fid = self.column("feature_id")
        ids = np.unique(np.asarray(ids, "int64"))
        order = np.argsort(fid, kind="stable")
        i = np.searchsorted(fid, ids, sorter=order).clip(0, len(fid) - 1)
        pos = order[i]
        hit = fid[pos] == ids
        pos = np.sort(pos[hit])
        return fid[pos], pos

    # ---- one year of one group of reaches ----
    def part(self, year, group):
        return f"{self.cache}/summer_{year}_{group:03d}.npz"

    def cached(self, year, group, ids):
        p = self.part(year, group)
        if not os.path.exists(p):
            return None
        with np.load(p) as z:
            have = z["ids"]
            if not np.isin(ids, have).all():
                return None
            keep = np.isin(have, ids)
            return have[keep], z["values"][keep]

    def summarise(self, year, group, ids, pos):
        """July-October of `year` for the reaches `ids` at positions `pos`, all in group `group`; cached with any
        reaches the file already held."""
        z = self.meta["streamflow/.zarray"]
        nt, nf = z["chunks"]
        p = self.part(year, group)
        if os.path.exists(p):                   # another map's reaches in the same group: keep them
            with np.load(p) as old:
                more, mpos = self.locate(np.concatenate([old["ids"], ids]))
            ids, pos = more, mpos
        h0 = int((dt.datetime(year, MONTHS[0], 1) - self.start).total_seconds() // 3600)
        h1 = int((dt.datetime(year, MONTHS[1] + 1, 1) - self.start).total_seconds() // 3600)
        if h0 < 0 or h1 > z["shape"][0]:
            raise RuntimeError(f"NWM {self.domain}: {year}'s July-October isn't in the record")
        col = pos - group * nf
        flows = np.empty((h1 - h0, len(col)), "float64")
        for c in range(h0 // nt, (h1 - 1) // nt + 1):
            block = self.chunk("streamflow", f"{c}.{group}")
            a, b = max(h0, c * nt), min(h1, (c + 1) * nt)
            flows[a - h0:b - h0] = block[a - c * nt:b - c * nt][:, col]
        values = summer_stats(flows, self.meta["streamflow/.zattrs"], year)
        tmp = p + ".tmp.npz"
        np.savez_compressed(tmp, ids=ids, values=values)
        os.replace(tmp, p)


def summer_stats(flows, attrs, year):
    """Hourly stored values (hours from 00:00 UTC on 1 July x reaches) -> reaches x COLS. NaN where a value is
    missing."""
    flows = np.where(flows == attrs["missing_value"], np.nan, flows) * attrs["scale_factor"] + attrs["add_offset"]
    days = flows.reshape(-1, 24, flows.shape[1]).mean(axis=1)                  # m3/s, days x reaches
    first = dt.date(year, MONTHS[0], 1)
    month = np.array([(first + dt.timedelta(d)).month for d in range(len(days))])
    out = [days[month == m].mean(axis=0) * CFS for m in range(MONTHS[0], MONTHS[1] + 1)]
    run = np.cumsum(np.vstack([np.zeros(days.shape[1]), days]), axis=0)
    out.append((run[7:] - run[:-7]).min(axis=0) / 7 * CFS)
    out.append((days < ZERO_CMS - 1e-6).sum(axis=0).astype(float))
    out = np.column_stack(out)
    out[np.isnan(days).any(axis=0)] = np.nan
    return np.maximum(out, 0).astype("float32")                                # (rounding can leave -0.0000001)


def table(store, ids, years, download=True):
    """One row per reach and year for the model ids `ids` (those the model has), or None when `download` is off and
    the cache lacks some of it; the count of missing pieces is printed."""
    ids, pos = store.locate(ids)
    nf = store.meta["streamflow/.zarray"]["chunks"][1]
    groups = {int(g): (ids[pos // nf == g], pos[pos // nf == g]) for g in np.unique(pos // nf)}
    todo = [(y, g) for y in years for g in groups if store.cached(y, g, groups[g][0]) is None]
    if todo and not download:
        print(f"NOTE: National Water Model ({store.domain}): {len(todo)} of {len(years) * len(groups)} yearly pieces "
              f"are not in {store.cache}; NWM_FETCH=1 downloads them (about {len(todo) * 40 / 1000:.1f} GB). "
              "No new NWM table.")
        return None
    if todo:
        store.meta                                            # (read once, before the threads)
        t0 = time.time()
        with ThreadPoolExecutor(WORKERS) as pool:
            jobs = [pool.submit(store.summarise, y, g, *groups[g]) for y, g in todo]
            for n, job in enumerate(jobs, 1):
                job.result()
                if n % 50 == 0 or n == len(jobs):
                    print(f"National Water Model: {n} of {len(jobs)} yearly pieces, {time.time() - t0:.0f} s",
                          flush=True)
    frames = []
    for y in years:
        for g, (gids, _) in groups.items():
            have, values = store.cached(y, g, gids)
            f = pd.DataFrame(values, columns=COLS)
            f.insert(0, "year", y)
            f.insert(0, "comid", have)
            frames.append(f)
    if not frames:
        return pd.DataFrame(columns=["comid", "year"] + COLS)
    t = pd.concat(frames, ignore_index=True).dropna(subset=COLS)
    t["zero_days"] = t.zero_days.astype(int)
    return t.sort_values(["comid", "year"], ignore_index=True)


def _write(path, data):
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


def _csv(t, path):
    t.to_csv(path + ".tmp", index=False, float_format="%.6g")
    os.replace(path + ".tmp", path)


def years_of(domain, first=FIRST_YEAR, last=None):
    top = DOMAINS[domain]["last_year"]
    return list(range(first, min(last or top, top) + 1))


def conus(comids, flow_dir, years=None, download=True, cache=None):
    t = table(Store("conus", cache or default_cache()), comids, years or years_of("conus"), download)
    if t is None:
        return None
    _csv(t, f"{flow_dir}/nwm_summer.csv")
    print(f"National Water Model summer flows: {t.comid.nunique()} of {len(set(comids))} NHDPlus lines, "
          f"{t.year.min()}-{t.year.max()} -> nwm_summer.csv")
    return t


def alaska(boxes, flow_dir, years=None, download=True, cache=None):
    """`boxes`: (west, south, east, north) in degrees of the map's ranges."""
    s = Store("alaska", cache or default_cache())
    have = os.path.exists(f"{s.cache}/latitude.npy")
    if not have and not download:
        print("NOTE: National Water Model (alaska): no copy of the reach list; NWM_FETCH=1 downloads it. No table.")
        return None
    fid, lat, lon = s.column("feature_id"), s.column("latitude"), s.column("longitude")
    inside = np.zeros(len(fid), bool)
    for w, south, e, n in boxes:
        inside |= (lon >= w) & (lon <= e) & (lat >= south) & (lat <= n)
    t = table(s, fid[inside], years or years_of("alaska"), download)
    if t is None:
        return None
    gage = s.column("gage_id")
    info = pd.DataFrame({"comid": fid[inside], "lat": lat[inside], "lon": lon[inside],
                         "order": s.column("order")[inside],
                         "gage_id": [g.decode().strip() for g in gage[inside]]})
    t = t.merge(info, on="comid").rename(columns={"comid": "nwm_id"})
    _csv(t, f"{flow_dir}/nwm_summer_ak.csv")
    print(f"National Water Model summer flows (Alaska): {t.nwm_id.nunique()} model reaches in the map's boxes, "
          f"{t.year.min()}-{t.year.max()} -> nwm_summer_ak.csv")
    return t


def records(v2, boxes, states, flow_dir):
    """02b_download_flow.py's hook (see the top). `v2`: the area's NHDPlus V2 lines; `boxes`: its ranges in degrees.
    A failure is noted and leaves the build going: no step needs these tables."""
    download = os.environ.get("NWM_FETCH") == "1"
    try:
        if "AK" in states:
            alaska(boxes, flow_dir, download=download)
        if set(states) - {"AK", "HI"} and len(v2):
            conus(v2.comid.astype("int64").unique(), flow_dir, download=download)
    except Exception as e:                                    # (an optional table: never stops the step)
        print(f"NOTE: National Water Model tables not made ({type(e).__name__}: {str(e)[:200]}); "
              "an earlier copy, if any, stays.")


def main():
    import pyogrio
    ap = argparse.ArgumentParser(description="fill the cache and write the CONUS tables of some or all maps")
    ap.add_argument("raw", help="a data/raw folder holding <area>/_shared/flow/nhdplus_v2.gpkg (only read)")
    ap.add_argument("--areas", help="comma-separated; default: every map in config.AREAS with a table there")
    ap.add_argument("--years", default=f"{FIRST_YEAR}-{DOMAINS['conus']['last_year']}")
    ap.add_argument("--out", help="write each map's table to <out>/<area>/ (default: the cache only)")
    a = ap.parse_args()
    if a.areas:
        areas = a.areas.split(",")
    else:
        from config import AREAS
        areas = [k for k in AREAS if os.path.exists(f"{a.raw}/{k}/_shared/flow/nhdplus_v2.gpkg")]
    first, last = (int(x) for x in a.years.split("-"))
    years = years_of("conus", first, last)
    ids = {k: pyogrio.read_dataframe(f"{a.raw}/{k}/_shared/flow/nhdplus_v2.gpkg", columns=["comid"],
                                     read_geometry=False).comid.astype("int64").unique() for k in areas}
    every = np.unique(np.concatenate(list(ids.values())))
    print(f"{len(areas)} maps, {len(every)} NHDPlus lines, {years[0]}-{years[-1]}")
    s = Store("conus", default_cache())
    table(s, every, years)                                     # one pass: each piece is downloaded once
    for k in areas if a.out else []:
        os.makedirs(f"{a.out}/{k}", exist_ok=True)
        print(k, end=": ")
        conus(ids[k], f"{a.out}/{k}", years)


if __name__ == "__main__":
    main()
