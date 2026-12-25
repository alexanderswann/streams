#!/usr/bin/env python3
"""Lidar currency, a standing check (2026-12-10; the agency-data inventory's row 1: newer lidar the pipeline couldn't
see). Per map, from the judged build (BROOT) and its lidar catalogues, read offline:

  1. the catalogue is whole: the NOAA collection list accounts for every dataset the bucket listed, in the
     whole-list format, and lists as many as the other maps' (it is one list for all of NOAA; w_nc held 76 of 498
     after failed requests were dropped); every tile project of the catalogue is a survey (a 1 m project whose name
     matched no work unit was never read: lexington_va's 229 tiles);
  2. no reach is traced from a survey 5 or more years older than the newest survey over it (streams_traced.gpkg's sv,
     05e; lidarstore.years_behind), past OLD_MI miles a map (the midpoint test and 05e's corridor test can differ at a
     survey's edge).

  lidar_currency.csv   map, NOAA collections listed / accounted for, tile projects without a survey, miles traced 5+
                       years behind, worst survey pairs
Exit 1 when a map fails (run_all.sh: FAILED lidar_currency, and the publish gate holds). A map built before the
survey column (05e before 2026-12-10) is NOT RUN for part 2, loudly, not a pass.
    AUDIT_BUILD_ROOT=<root> AUDIT_TABLES=<out> python audit/scripts/lidar_currency.py [area ...]
"""
import sys, os, json, collections
import numpy as np, pandas as pd, geopandas as gpd, shapely
from shapely.geometry import box
sys.path.insert(0, os.path.dirname(__file__))
from common import *

OLD_YEARS, OLD_MI = 5, 10.0
CORR_M, FULL_SHARE = 42.0, 0.98      # 05e's corridor (P["W"] + 2 m) and the share of it a newer survey must cover
os.environ["NET_FAIL"] = "1"                      # catalogues as kept: this check never downloads
sys.path.insert(0, f"{BROOT}/scripts")
import lidarstore                                 # noqa: E402  (the judged build's own)
lidarstore.noaa_list_whole = lambda cache: True   # the catalogues as kept, no refresh tried (part 1 reports the list)

areas = sys.argv[1:] or NAMES
rows, fails, old_rows = [], [], []
listed = {}
for a in areas:
    cache = f"{BROOT}/data/raw/{a}/_shared/cache"
    try:
        j = json.load(open(f"{cache}/noaa_collections.json"))
    except (OSError, ValueError):
        j = None
    listed[a] = j
top = max((j.get("listed", 0) for j in listed.values() if isinstance(j, dict)), default=0)
for a in areas:
    r = dict(map=a)
    j = listed[a]
    cache = f"{BROOT}/data/raw/{a}/_shared/cache"
    if not os.path.exists(f"{cache}/lidar_more.json"):
        r["status"] = "no lidar catalogue (05e never ran)"
        rows.append(r)
        continue
    why = []
    if not isinstance(j, dict):
        why.append("NOAA collection list in the old format (may be partial): refresh it (05e with the catalogue's "
                   "whole-list check)")
        r["noaa_listed"] = len(j) if isinstance(j, list) else 0
    else:
        acc = len(j.get("cols", [])) + len(j.get("no_stac", []))
        r["noaa_listed"], r["noaa_accounted"] = j.get("listed"), acc
        if acc != j.get("listed") or j.get("listed", 0) < 0.98 * top:
            why.append(f"NOAA collection list short: {acc} accounted for of {j.get('listed')} listed (other maps {top})")
    # the catalogue as 05e builds it (offline)
    bx = boxes(a)
    crs = epsg(a)
    bb = gpd.GeoSeries([box(*v["bbox"]) for v in bx.values()], crs=crs)
    try:
        cat, _ = lidarstore.catalog(tuple(bb.buffer(3000).to_crs(4326).total_bounds), cache)
    except Exception as ex:                       # noqa: BLE001
        why.append(f"catalogue not readable ({type(ex).__name__}: {str(ex)[:60]})")
        cat = None
    if cat is not None:
        orphan = sorted(set(cat.tiles["project"].dropna()) - set(cat.units["tiles_as"]))
        r["projects_without_survey"] = len(orphan)
        if orphan:
            why.append(f"{len(orphan)} tile projects are no survey (never read): {', '.join(orphan[:4])}")
    tp = f"{BROOT}/output/{a}/streams_traced.gpkg"
    if cat is not None and os.path.exists(tp):
        tr = gpd.read_file(tp)
        if "sv" not in tr.columns:
            r["age"] = "NOT RUN: built before 05e kept each reach's survey (2026-12-10)"
            print(f"{a}: survey age NOT RUN (no sv column: rebuild from 05e)")
        else:
            tr = tr[tr.geom_type == "LineString"].reset_index(drop=True)
            sv_ = tr.sv.fillna("").astype(str).values
            # the survey actually read (05e's sv_read, 2026-12-21): a newest survey with no ground there leaves the older
            # survey's ground. A reach read from an older survey than the pick is reported (fell_back), not failed: the
            # newer survey holds no ground there. A point cloud's sv_read has no year: its sv says it ("PC:..@year")
            if "sv_read" in tr.columns:
                rd_ = tr.sv_read.fillna("").astype(str).values
                rd_ = np.where((rd_ == "") | np.char.startswith(rd_.astype(str), "PC:"), sv_, rd_)
            else:
                rd_ = sv_
            fell = (rd_ != sv_) & (sv_ != "")
            yb = lidarstore.years_behind(cat, int(crs), tr.geometry.values, rd_)
            old = yb >= OLD_YEARS
            # 05e reads the newest survey whose ground covers the reach's whole corridor: a newer survey that covers
            # only part of it (its edge) rightly leaves the reach to the older one. Behind counts only reaches whose
            # corridor (05e's, +-CORR_M) lies inside a newer survey's tiles (lexington_va 2026-12-18: 13 of its 16
            # reaches behind were survey edges at 20-72 %, 3 inside a 2025 survey: 2 mi)
            edge = np.zeros(len(tr), bool)
            if old.any():
                tl = cat.tiles.to_crs(crs)
                uy_ = lidarstore.unit_years(cat)
                py = {}
                for wu_, ta_ in zip(cat.units["workunit"], cat.units["tiles_as"]):
                    if uy_.get(str(wu_)) == uy_.get(str(wu_)) and uy_.get(str(wu_)) is not None:
                        py[ta_] = max(py.get(ta_, 0), uy_[str(wu_)])
                tt = shapely.STRtree(tl.geometry.values)
                for i in np.flatnonzero(old):
                    v_ = str(tr.sv.iat[i] or "")
                    ry = int(v_.rsplit("@", 1)[1]) if "@" in v_ else uy_.get(v_)
                    if ry is None or ry != ry:
                        continue
                    c_ = tr.geometry.iat[i].buffer(CORR_M)
                    nw = [tl.geometry.iat[k] for k in tt.query(c_, predicate="intersects")
                          if py.get(tl["project"].iat[k], 0) >= ry + OLD_YEARS]
                    share = shapely.union_all(nw).intersection(c_).area / c_.area if nw else 0.0
                    edge[i] = share < FULL_SHARE
            r[f"mi_{OLD_YEARS}y_behind_at_edges"] = round(float(tr.geometry[old & edge].length.sum() / MI), 1)
            r[f"mi_{OLD_YEARS}y_behind_fell_back"] = round(float(tr.geometry[old & ~edge & fell].length.sum() / MI), 1)
            old_all, old = old, old & ~edge & ~fell     # (fell back: reported above, not failed)
            mi = float(tr.geometry[old].length.sum() / MI)
            r["mi_traced"] = round(float(tr.geometry[tr.sv.fillna("") != ""].length.sum() / MI))
            r[f"mi_{OLD_YEARS}y_behind"] = round(mi, 1)
            r["worst"] = "; ".join(f"{k} {v}" for k, v in collections.Counter(tr.sv[old]).most_common(3))
            if old_all.any():   # the reaches behind, so a failure names its places (midpoints in lon/lat)
                o = tr[old_all].copy()
                o["years_behind"], o["mi"], o["at_edge"] = yb[old_all], o.geometry.length / MI, edge[old_all]
                o["fell_back"], o["sv_read"] = fell[old_all], rd_[old_all]
                m_ = gpd.GeoSeries(o.geometry.interpolate(0.5, normalized=True), crs=tr.crs).to_crs(4326)
                o["lon"], o["lat"] = m_.x.round(5), m_.y.round(5)
                old_rows.append(o.drop(columns="geometry").assign(map=a))
            if mi > OLD_MI:
                why.append(f"{mi:,.0f} mi traced from a survey {OLD_YEARS}+ years older than the newest over them "
                           f"({r['worst']})")
    r["status"] = "FAIL: " + " | ".join(why) if why else "ok"
    if why:
        fails.append(a)
    rows.append(r)
    print(f"{a}: {r['status']}", flush=True)
os.makedirs(TABLES, exist_ok=True)
pd.DataFrame(rows).to_csv(f"{TABLES}/lidar_currency.csv", index=False)
(pd.concat(old_rows, ignore_index=True) if old_rows else pd.DataFrame()).to_csv(f"{TABLES}/lidar_currency_behind.csv", index=False)
print(f"lidar currency: {len(areas) - len(fails)} of {len(areas)} maps ok" + (f"; FAIL: {', '.join(fails)}" if fails else ""))
sys.exit(1 if fails else 0)
