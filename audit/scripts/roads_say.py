"""Do the drives and the road cards agree with what our own road layer knows (roadrules.py, drivenet.py)? On every built map:

  drive      a drive (09_drive.py: drive_used.npz) runs LEAST_M or more along a road that access_roads.gpkg draws as closed to cars or as closed to the
             public, or that road_facts.gpkg has as not open to cars in mid-July, with no other road beside it
  start      a way in starts on such a road, no other within 400 ft (output/<map>/<range>/trailheads.gpkg, where a drive reaches it)
  level 2    a road the Forest Service keeps for high-clearance vehicles reads "car OK when dry" or "paved" though no surface, smoothness or record of
             the Forest Service's says so
  highway    a motorway, trunk, primary or secondary road that no tag closes is closed in our layer by a Forest Service record: a bridge over a forest road took
             that road's record, and every drive goes round (Interstate 64, the Blue Ridge Parkway, 2026-12-30); its own number may close it
  season     a road's open dates or its OpenStreetMap condition would reach a card raw ("cars 05/01-11/30", "no @ (Nov-May)")

A map whose road layer was made before road_facts.gpkg (02e_access.py, 2026-12-30) is told and not judged: its cards can't agree yet. Anything found on
another fails the check, and with it the publish gate (run_all.sh).

    .venv/bin/python audit/scripts/roads_say.py [area ...]      (TABLES_DIR, AUDIT_BUILD_ROOT: common.py)
Writes roads_say.csv. Reads the built files; asks no server."""
import glob, os, sys
import geopandas as gpd, numpy as np, pandas as pd, shapely
from common import BROOT, NAMES, SCR, TABLES, epsg
sys.path.insert(0, SCR)
import roadrules as R

LEAST_M = 150.0        # a drive along a closed road for less is a crossing, or a line drawn a little off
BESIDE_M = 6.0         # the drive's own line is the road's own line, or a copy of it
START_M = 125.0        # a start stands on the road its routes leave from (before 2026-12-30 at the middle of those of a 250 m square); a listed site by an open road this near is that road's
FS_WHY = {"closed to the public by the Forest Service", "not open to cars in mid-July"}      # 02e's words for a road that a record of theirs closes
ROADS = R.BIG | {f"{x}_link" for x in R.BIG} | {"unclassified", "residential", "living_street", "road", "service", "track"}


def shut_roads(ar, facts):
    """The roads no car may use in mid-July, by either file; not a cycleway or a path, which was never a road."""
    a = ar[ar.cls.isin(["bike", "closed"]) & (ar.highway.isna() | ar.highway.isin(ROADS))]
    f = facts[facts.car.eq("no") & (facts.highway.isna() | facts.highway.isin(ROADS))]
    return gpd.GeoDataFrame(pd.concat([a[["name", "geometry"]], f[["name", "geometry"]]], ignore_index=True), crs=ar.crs)


def driven_shut(seg, shut, other):
    """[(name, metres)] of the shut roads the drives run along: each driven segment by its middle, unless an open road (other) is as near."""
    if not len(seg) or not len(shut):
        return []
    mid, d = shapely.points((seg[:, 0] + seg[:, 2]) / 2, (seg[:, 1] + seg[:, 3]) / 2), np.hypot(seg[:, 0] - seg[:, 2], seg[:, 1] - seg[:, 3])
    (i, k), far = shapely.STRtree(shut.geometry.values).query_nearest(mid, max_distance=BESIDE_M, return_distance=True, all_matches=False)
    if not len(i):
        return []
    near = np.full(len(i), np.inf)
    if len(other):
        (a, _), dd = shapely.STRtree(other).query_nearest(mid[i], max_distance=BESIDE_M * 2, return_distance=True, all_matches=False)
        near[a] = dd
    ok = near > far + 0.5
    g = pd.DataFrame(dict(k=k[ok], d=d[i[ok]])).groupby("k").d.sum()
    n = shut["name"].where(shut["name"].notna(), "(no name)").iloc[g.index]
    g = pd.Series(g.values, index=n.values).groupby(level=0).sum()
    return [(n, m) for n, m in g.items() if m >= LEAST_M]


def level2(ar):
    """The level 2 roads that read good enough for a car with nothing that says so."""
    lv, good = pd.to_numeric(ar.fs_level, errors="coerce"), ar.cls.isin(["paved", "graded"])
    col = lambda c: ar[c] if c in ar else pd.Series(None, index=ar.index, dtype=object)
    said = col("surface").isin(R.PAVED) | col("smoothness").isin(R.SMOOTH) | col("fs_paved").fillna(False).astype(bool)
    return ar[lv.eq(2) & good & ~said]


def cut_highways(facts, refs):
    """The through roads that only a Forest Service record closes, and not one of their own name or number (refs: OpenStreetMap's, by osm_id). A name the
    layer itself made up from the record ("USFS road 112", on a bridge of Interstate 64) says nothing."""
    big = facts.highway.fillna("").str.removesuffix("_link").isin(R.HIGHWAYS) & facts.car.eq("no") & facts.why.isin(FS_WHY)
    q = facts[big]
    own = lambda n, i: n if isinstance(n, str) and n != f"USFS road {i}" else None
    return q[[R.same_road(own(n, i), refs.get(o), i, None) != 1 for n, i, o in zip(q["name"], q.fs_id, q.osm_id)]] if len(q) else q


def one(area):
    t = next((f"{d}/{area}" for d in (os.environ.get("TABLES_DIR"), f"{BROOT}/output") if d and os.path.exists(f"{d}/{area}")), None)
    raw = f"{BROOT}/data/raw/{area}/_shared"
    if t is None or not os.path.exists(f"{raw}/access_roads.gpkg"):
        print(f"{area}: not built, not checked")
        return []
    if not os.path.exists(f"{raw}/road_facts.gpkg"):
        print(f"{area}: NOT JUDGED, its road layer was made before the rules of 2026-12-30 (rerun 02e_access.py)")
        return []
    crs, out = epsg(area), []
    ar, facts = (gpd.read_file(f"{raw}/{n}.gpkg").to_crs(crs) for n in ("access_roads", "road_facts"))
    l2 = level2(ar)
    out += [(area, "level 2", n, round(g.length.sum() / 1609.344, 2), "reads car OK, nothing says so") for n, g in l2.groupby(l2["name"].fillna(l2.fs_id))]
    for c, f in (("open_dates", R.words_open), ("access_conditional", R.words_shut)):
        if c in ar:
            out += [(area, "season", v, None, f(v)) for v in ar[c].dropna().unique() if (w := f(v)) and any(x in w for x in ("/", "@", "("))]
    cut = cut_highways(facts, dict(zip(ar.osm_id, ar.ref)) if {"osm_id", "ref"} <= set(ar) else {})
    out += [(area, "highway", n, round(g.length.sum() / 1609.344, 2), f"closed by Forest Service road {g.fs_id.iat[0]}'s record") for n, g in cut.groupby(cut["name"].fillna("(no name)"))]
    shut = shut_roads(ar, facts)
    open_ = pd.concat([ar[~ar.cls.isin(["bike", "closed"])].geometry, facts[facts.car.eq("yes")].geometry, *(
        x[~x.access.isin(R.SHUT_TAGS) & ~x.motor_vehicle.isin(R.SHUT_TAGS) & x.highway.isin(ROADS - {"track"})].geometry
        for x in (gpd.read_file(p).to_crs(crs) for p in glob.glob(f"{BROOT}/data/raw/{area}/*/osm_roads.gpkg")))])
    if len(shut):                        # (an OpenStreetMap road our own layer has as closed is not open for being in the download)
        mid = shapely.line_interpolate_point(open_.values, 0.5, normalized=True)
        same = np.unique(shapely.STRtree(shut.geometry.values).query(mid, predicate="dwithin", distance=0.5)[0])
        open_ = open_.values[~np.isin(np.arange(len(open_)), same)]
    else:
        open_ = open_.values
    if os.path.exists(f"{t}/drive_used.npz"):
        z = np.load(f"{t}/drive_used.npz")
        out += [(area, "drive", n, round(m / 1609.344, 2), "a drive runs along it") for n, m in driven_shut(z["seg"] / 10.0, shut, open_)]
    else:
        print(f"{area}: no drive_used.npz (09_drive.py before 2026-12-30): its drives aren't checked")
    n_th = 0
    for p in sorted(glob.glob(f"{t}/*/trailheads.gpkg")):
        th = gpd.read_file(p).to_crs(crs)
        th = th[th.drive_min.notna()] if "drive_min" in th else th
        n_th += len(th)
        if len(th) and len(shut):
            q = th.geometry.values
            near = lambda g: (lambda r: (r[0][0], r[1], r[0][1]))(shapely.STRtree(g).query_nearest(q, max_distance=START_M, return_distance=True, all_matches=False))
            a, da, k = near(shut.geometry.values)
            o = np.full(len(q), np.inf)
            if len(open_):
                b, db, _ = near(open_)
                o[b] = db
            bad = a[(da < 3) & np.isinf(o[a])]
            who = dict(zip(a, k))
            out += [(area, "start", shut["name"].iat[who[i]] or "(no name)", None, f"{shapely.get_x(q[i]):.0f}, {shapely.get_y(q[i]):.0f}") for i in bad]
    print(f"{area}: {len(ar):,} roads drawn, {shut.length.sum() / 1609.344:,.0f} mi closed to cars, {n_th:,} starts; found {len(out)}")
    return out


if __name__ == "__main__":
    d = pd.DataFrame([x for a in (sys.argv[1:] or list(NAMES)) for x in one(a)], columns=["map", "kind", "name", "mi", "what"])
    d.to_csv(f"{TABLES}/roads_say.csv", index=False)
    if len(d):
        print(d.groupby(["map", "kind"]).agg(n=("name", "size"), mi=("mi", "sum")).to_string())
        print(d.sort_values("mi", ascending=False).head(60).to_string(index=False, max_colwidth=90))
        print(f"\nFAILED: {len(d)} places where a drive or a road's card says other than our own road layer")
        sys.exit(1)
    print("the drives and the road cards agree with the road layer")
