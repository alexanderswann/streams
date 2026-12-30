"""Does what the maps call closed to entry (scripts/closedwaters.py) agree with what we hold? A wrong outline shows by itself: a public
place inside it. For every closed area in which a map marks a creek, lake or drop, deeper in than its edge (40 ft; Bull Run's traced outline
1,000 ft):

  access     an agency's own access point, ramp or trailhead inside (parking_trailheads, fishing_access; OpenStreetMap's are no office's word)
  stocking   a state's own stocked line or stocking site inside, on a creek marked closed: a state doesn't stock where nobody may go
  said       a creek marked closed whose table still says it is stocked, though the list only names the creek (06_map.py leaves that out)
  road       a through road (OpenStreetMap's tertiary and up) open to cars, for LEAST_MI or more
  trail      a trail an agency or a trail club keeps, not closed, for LEAST_MI or more

A state highway may cross a base, and a long trail a watershed: such a place, looked at and explained, stands in data/closed_known.csv
(map, kind, name, why). Anything else fails the check, and with it the publish gate (run_all.sh): correct the outline, or explain it there.

    .venv/bin/python audit/scripts/closed_land.py [area ...]      (TABLES_DIR, AUDIT_BUILD_ROOT: common.py)
Writes closed_land.csv (every finding, with its why) and prints it. Reads the built tables and the kept downloads; asks no server."""
import os, sys
import geopandas as gpd, numpy as np, pandas as pd, shapely
from common import BROOT, NAMES, ROOT, SCR, TABLES, epsg
sys.path.insert(0, SCR)
import closedwaters as C

LEAST_MI, MI = 0.25, 1609.344
KNOWN = f"{ROOT}/data/closed_known.csv"
BESIDE_M = 30                          # (100 ft: a creek beside the road or trail)
COLS = ["map", "kind", "name", "mi", "creek_mi", "place", "why"]


def layer(path, crs):
    return gpd.read_file(path).to_crs(crs) if os.path.exists(path) else None


def findings(reaches, areas, water=None, access=(), roads=(), trails=None, others=()):
    """[(kind, name, miles or None, miles of closed creek beside it or None, the closed area's sentence)] of one map. reaches: sid, name,
    geometry, and where the build has them shut and trout_stocked; access, roads: lists of layers (a road that two of them draw counts by
    the first); others: the points of the lakes and drops; every layer in the areas' CRS."""
    out, shut = [], C.inside(reaches.geometry.values, areas)
    at = np.array([x is not None for x in shut], bool)
    d = reaches[at]
    own, said = C.stocked_by_state(d.geometry.values, d["name"].values, water, areas)
    out += [("stocking", x, None, None, "") for x in said]
    if "shut" in d and "trout_stocked" in d:        # (a build that marks closed land)
        still = d[d.shut.notna() & d.trout_stocked.notna() & ~own]
        for n, g in still.groupby(still["name"].fillna("(no name)")):
            out.append(("said", n, None, g.length.sum() / MI, g.shut.iat[0]))
    others = np.asarray(others, dtype=object)
    for row, outline, edge in areas:
        core = outline.buffer(-edge)
        mine = shapely.covers(core, d.geometry.values) if len(d) else np.zeros(0, bool)
        if core.is_empty or not (mine.any() or len(others) and shapely.intersects(core, others).any()):
            continue
        for a in access:
            if a is None or "source" not in a:
                continue
            i = a[a.source.notna() & a.source.ne("OSM") & a.intersects(core)]
            out += [("access", f"{n if isinstance(n, str) and n else '(no name)'} ({s})", None, None, row["t"]) for n, s in zip(i["name"] if "name" in i else [None] * len(i), i.source)]
        for kind, layers in (("road", roads), ("trail", [trails])):
            named = {}
            for v in layers:
                before = set(named)
                if v is None or not len(v):
                    continue
                v = v[v.intersects(core)]
                if kind == "road":
                    v = v[v.highway.fillna("").str.fullmatch(C.PUBLIC_ROAD) & ~(v["cls"].eq("bike") if "cls" in v else False) & ~(v["access"].isin(["private", "no"]) if "access" in v else False)]
                else:
                    v = v[(v["official"].notna() if "official" in v else False) & ~(v["closed"].fillna(False).astype(bool) if "closed" in v else False)]
                for n, g in v.groupby(v["name"].fillna(v["ref"] if "ref" in v else "").fillna("").replace("", "(no name)")):
                    if n not in before:
                        named[n] = shapely.union_all(shapely.intersection(g.geometry.values, core))
            for n, g in named.items():
                if g.length / MI >= LEAST_MI:
                    out.append((kind, n, g.length / MI, d.length[mine & shapely.dwithin(d.geometry.values, g, BESIDE_M)].sum() / MI if len(d) else 0.0, row["t"]))
    seen, uniq = set(), []                      # (a watershed that stands twice, by its owner's rule and PAD-US's code: said once)
    for f in out:
        if f[:2] not in seen:
            seen.add(f[:2])
            uniq.append(f)
    return uniq


def explained(rows, known):
    """The findings as a table, each with its why from closed_known.csv ("" where none explains it)."""
    k = {(x.map, x.kind, x.name): x.why for x in known.itertuples(index=False)}
    mi = lambda v: None if v is None else round(v, 2)
    return pd.DataFrame([dict(map=m, kind=kind, name=n, mi=mi(long_), creek_mi=mi(cr), place=t, why=k.get((m, kind, n), "")) for m, kind, n, long_, cr, t in rows], columns=COLS)


def one(area):
    t = next((f"{d}/{area}" for d in (os.environ.get("TABLES_DIR"), f"{BROOT}/output") if d and os.path.exists(f"{d}/{area}/stream_reaches_ranked.csv")), None)
    if t is None:
        print(f"{area}: no built tables, not checked")
        return []
    crs, raw = epsg(area), f"{BROOT}/data/raw/{area}/_shared"
    r = pd.read_csv(f"{t}/stream_reaches_ranked.csv", low_memory=False, usecols=lambda c: c in ("sid", "name", "shut", "trout_stocked")).drop_duplicates("sid")
    s = gpd.read_file(f"{t}/streams_drawn.gpkg", columns=["sid"]).to_crs(crs).merge(r, on="sid")
    box = shapely.box(*s.total_bounds)
    areas = [a for a in C.areas(crs, f"{raw}/netcache") if a[1].intersects(box)]
    if not areas:
        print(f"{area}: no land closed to entry")
        return []
    lay = lambda n: layer(f"{raw}/{n}.gpkg", crs)
    pts = [gpd.GeoSeries(gpd.points_from_xy(x.lon, x.lat), crs=4326).to_crs(crs).values for x in
           (pd.read_csv(f"{t}/{f}.csv", low_memory=False, usecols=["lat", "lon"]).dropna() for f in ("lakes", "waterfall_candidates") if os.path.exists(f"{t}/{f}.csv")) if len(x)]
    got = findings(s, areas, layer(f"{t}/context/stocked_waters.gpkg", crs), [lay("parking_trailheads"), lay("fishing_access")], [lay("access_roads"), lay("osm_major_roads")], lay("trails"), np.concatenate(pts) if pts else ())
    n = sum(x is not None for x in C.inside(s.geometry.values, areas))
    print(f"{area}: {len(areas)} closed areas, {n:,} reaches in them, {len(got)} public places or stockings inside" + ("" if "shut" in r else " (built before closed land was marked: whether its cards say a stocking there isn't checked)"))
    return [(area, *x) for x in got]


if __name__ == "__main__":
    known = pd.read_csv(KNOWN, dtype=str).fillna("")
    names = sys.argv[1:] or list(NAMES)
    d = explained([x for a in names for x in one(a)], known)
    d.to_csv(f"{TABLES}/closed_land.csv", index=False)
    print(d.to_string(index=False, max_colwidth=90) if len(d) else "nothing public inside any of them")
    gone = [x for x in known[known["map"].isin(names)].itertuples(index=False) if not ((d["map"] == x.map) & (d.kind == x.kind) & (d.name == x.name)).any()]
    for x in gone:
        print(f"NOTE no longer found, take it off data/closed_known.csv: {x.map}, {x.kind}, {x.name}")
    new = d[d.why.eq("")]
    if len(new):
        print(f"\nFAILED: {len(new)} not explained. Each says that an outline of closed land, or the place inside it, is wrong: look, then correct it or add it to data/closed_known.csv"
              + (" ('said': 06_map.py left a list's stocking on a closed creek)" if new.kind.eq("said").any() else ""))
        sys.exit(1)
    print("\nevery one is explained (data/closed_known.csv)")
