#!/usr/bin/env python3
"""Steps in the late-summer flow the cards show from one stretch of a creek to the next: two drawn reaches, one running into
the other, off the lakes, with the same drainage (within 3 %, over 2 sq mi) and low flows over 2 times apart. Water
doesn't come or go there by itself, so each step has to have something real in it (2026-12-30: 60 on three maps, Pacific
Creek near Moran 52, 161 and 52 cfs within three miles, because handflow.py's correction left out a stretch in between).

  in a river     one of the two lies in a river whose drainage isn't the one printed there (its model line drains over 3
                 times as much): the creek ends there. Told, for the drainage is wrong, not the flow
  dam            a dam, a reservoir or a diversion parts them (below_dam, below_div)
  measured       both go by measurements, at two places: a spring, a sinking stream, a ditch nobody mapped
  at a gauge     a USGS gauge stands on one of the two and the other doesn't go by it: a gauge named for the dam or diversion it
                 stands below holds from there down, and so does one that found its creek dry (handflow.side())
  known          one of the places audit/flow_steps_known.json names with the reason: that creek, within KNOWN_M, and no more than half as
                 steep again as written there. It doesn't count, and no other step can stand in for it
  unexplained    none of these

A map with more than LIMIT unexplained ones fails. With the repair nine of the ten maps outside California have none and one has 1
(the East Branch Perkiomen); without it Jackson had 34, Lexington 11, central Pennsylvania 8 and the Oregon Cascades 4
(this check on the same maps' tables). So 2 leaves room for one odd creek and none for a rule that breaks creeks again.
The four California maps have more (audit/flow_steps_known.json holds how many, "most", and the places settled by name: they fail
over that many others): their figures below dams and
beside gauges come from cardflow.py, and some of the steps are real there (Rising River's springs) with no list of ours that
says so. Whoever settles them takes the number down.
    flow_steps.py [area ...]        tables: TABLES_DIR, else output/  ->  audit/tables/flow_steps.csv
"""
import glob, json, os, re, sys
import numpy as np, pandas as pd, geopandas as gpd, shapely

LIMIT = 2
APART, SAME, LEAST_KM2, LEAST_CFS = 2.0, np.log(1.03), 5.2, 0.5     # (the larger of the two flows is LEAST_CFS or more)
JOIN_M = 2.0
KNOWN_M, STEEPER = 400.0, 1.5
KNOWN = f"{os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}/flow_steps_known.json"
RIVER = 0.3                 # handflow.RIVER
MEASURED = ("gauge", "hand", "short", "state", "stat")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def neighbours(t, geoms):
    """(i, j): the rows of the table t whose drawn line (metric, run down) runs from i into j with the same drainage, no lake."""
    g = shapely.line_merge(np.asarray(geoms, object))
    a, b, ka = shapely.get_point(g, 0), shapely.get_point(g, -1), pd.to_numeric(t.area_full_km2).to_numpy(float)
    ok = np.flatnonzero(~shapely.is_missing(a) & ~shapely.is_missing(b))
    i, j = shapely.STRtree(a[ok]).query(b[ok], predicate="dwithin", distance=JOIN_M)
    i, j = ok[i], ok[j]
    lake = t.in_lake.fillna(False).astype(bool).to_numpy() if "in_lake" in t else np.zeros(len(t), bool)
    lake = lake | (t.water_class.eq("reservoir").to_numpy(bool) if "water_class" in t else False)        # (its card gives no low flow)
    with np.errstate(all="ignore"):
        k = (i != j) & (ka[i] > LEAST_KM2) & (np.abs(np.log(ka[j] / ka[i])) < SAME) & ~lake[i] & ~lake[j]
    return i[k], j[k]


def steps(t, geoms, line_km2=None):
    """The steps of a reach table: sid, sid_below, name, lat, lon, km2, cfs, cfs_below, kind; and how many neighbours there are.
    line_km2: per row the drainage of its model line (NaN: none, or a borrowed one)."""
    i, j = neighbours(t, geoms)
    low = pd.to_numeric(t.low_cfs, errors="coerce").to_numpy(float)
    with np.errstate(all="ignore"):
        x = np.maximum(low[i], low[j]) / np.maximum(np.minimum(low[i], low[j]), 1e-9)
    k = np.isfinite(x) & (np.maximum(low[i], low[j]) >= LEAST_CFS) & (x > APART)
    n, i, j = len(i), i[k], j[k]
    text = lambda c: t[c].where(t[c].notna(), "").astype(str).to_numpy(object) if c in t else np.full(len(t), "", object)
    ka = pd.to_numeric(t.area_full_km2).to_numpy(float)
    river = ka < RIVER * np.asarray(line_km2, float) if line_km2 is not None else np.zeros(len(t), bool)
    dam = text("below_dam") + "|" + text("below_div")
    by, note = np.isin(text("low_from"), MEASURED) | (text("flow_from") == "gauge"), text("low_note")
    where = np.array([re.sub(r"[\d.]+ mi (?:up|down) this creek ?|\bhere ?", "", x) for x in note], object)       # (the place, without how far off it is)
    here = np.array([x.startswith("the USGS gauge here") for x in note], bool) & by
    kind = np.where(river[i] | river[j], "in a river", np.where(dam[i] != dam[j], "dam", np.where(
        by[i] & by[j] & (where[i] != where[j]), "measured", np.where((here[i] | here[j]) & (where[i] != where[j]), "at a gauge", "unexplained"))))
    col = lambda c: t[c].to_numpy() if c in t else np.full(len(t), None, object)
    return pd.DataFrame(dict(sid=col("sid")[i], sid_below=col("sid")[j], name=col("name")[i], lat=col("lat")[j], lon=col("lon")[j],
                             km2=ka[i].round(1), cfs=low[i], cfs_below=low[j], kind=kind)), n


def named(d, places):
    """Per step of d (steps()) the reason written for it (None: none), and the places with no step left. places: dicts of name,
    lat, lon (where the lower stretch begins), cfs [above, below], why. Each stands for one step."""
    why, left = np.full(len(d), None, object), []
    steep = lambda a, b: abs(np.log(max(a, 0.05) / max(b, 0.05)))
    for p in places:
        off = np.hypot((d.lat - p["lat"]) * 111200, (d.lon - p["lon"]) * 111200 * np.cos(np.radians(p["lat"]))).to_numpy(float)
        ok = (d["kind"].eq("unexplained") & d["name"].eq(p["name"])).to_numpy(bool) & (off <= KNOWN_M) & np.equal(why, None)
        ok &= np.array([steep(a, b) <= steep(*p["cfs"]) + np.log(STEEPER) for a, b in zip(d.cfs, d.cfs_below)], bool)
        if ok.any():
            why[np.flatnonzero(ok)[np.argmin(off[ok])]] = p["why"]
        else:
            left.append(p)
    return why, left


def read(area, base, root):
    """A map's reach table with its lines, and the drainage of each reach's own model line."""
    t = pd.read_csv(f"{base}/{area}/stream_reaches_ranked.csv", low_memory=False).drop_duplicates("sid").reset_index(drop=True)
    g = gpd.read_file(f"{base}/{area}/streams_drawn.gpkg", columns=["sid"]).drop_duplicates("sid").set_index("sid")
    g = g.to_crs(g.estimate_utm_crs()).geometry.reindex(t.sid).values
    f = [pd.read_csv(p, usecols=lambda c: c in ("sid", "comid", "flow_src")) for p in glob.glob(f"{base}/{area}/*/flow_streams.csv")]
    v2 = f"{root}/data/raw/{area}/_shared/flow/nhdplus_v2.gpkg"
    if not f or not os.path.exists(v2):
        return t, g, None
    f = pd.concat(f).drop_duplicates("sid").set_index("sid")
    v = gpd.read_file(v2, columns=["comid", "totdasqkm"], ignore_geometry=True).drop_duplicates("comid").set_index("comid").totdasqkm
    return t, g, f.comid.where(f.flow_src.eq("model")).map(v).reindex(t.sid).to_numpy(float)


def main(areas):
    from common import BROOT, NAMES, TABLES
    base, bad, out = os.environ.get("TABLES_DIR") or f"{ROOT}/output", [], []
    known = json.load(open(KNOWN)) if os.path.exists(KNOWN) else {}
    for a in areas or list(NAMES):
        if not os.path.exists(f"{base}/{a}/stream_reaches_ranked.csv"):
            print(f"{a}: no reach table in {base}")
            continue
        t, g, line = read(a, base, BROOT)
        if "low_cfs" not in t:
            print(f"{a}: NOT JUDGED, its table has no low flows")
            continue
        d, n = steps(t, g, line)
        its = known.get(a, {})
        why, left = named(d, its.get("places", []))
        d["kind"], d["why"] = d.kind.where(pd.isna(pd.Series(why, index=d.index, dtype=object)), "known"), why
        k, most = d.kind.value_counts(), max(LIMIT, its.get("most", 0))
        out.append(d.assign(area=a))
        print(f"flow_steps {a}: {k.get('unexplained', 0)} unexplained steps over {APART:.0f} times between {n:,} neighbours of one drainage (at most {most}); "
              f"{k.get('dam', 0)} at a dam or diversion, {k.get('measured', 0)} between two measured places, {k.get('at a gauge', 0)} beside a gauge, {k.get('in a river', 0)} where a creek ends in a river")
        for r in d[d.kind.eq("unexplained")].sort_values("km2", ascending=False).head(10).itertuples():
            print(f"    {r.name if isinstance(r.name, str) else 'unnamed'} ({r.km2 / 2.58999:.1f} sq mi, {r.lat:.4f}, {r.lon:.4f}): {r.cfs:g} cfs, then {r.cfs_below:g}")
        for r in d[d.kind.eq("known")].itertuples():
            print(f"    known: {r.name} ({r.lat:.4f}, {r.lon:.4f}): {r.cfs:g} cfs, then {r.cfs_below:g}: {r.why}")
        for p in left:
            print(f"    NOTE: no step left at {p['name']} ({p['lat']}, {p['lon']}): take it out of {os.path.basename(KNOWN)}")
        if k.get("unexplained", 0) > most:
            bad.append(a)
    if out:
        pd.concat(out, ignore_index=True).to_csv(f"{TABLES}/flow_steps.csv", index=False)
    if bad:
        print(f"FAIL: the cards' late-summer flow steps with nothing real between on {', '.join(bad)} (handflow.py)")
    return bool(bad)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.exit(main([a for a in sys.argv[1:] if not a.startswith("-")]))
