"""Read-only: summer-flow class moves on the drawn streams, one version against another, matched by place (a point every
100 m on the old line, the nearest new line within 30 m), like audit/scripts/score_moves.py. Reports miles wetter and
drier per map and lists drier runs of 0.1 mi or more (name, classes, fish score old -> new, a coordinate).
    tools/overview/flow_moves.py [area ...]      env OLDDIR (default: the live site's copy), NOWDIR (output/)
Either folder may hold map3d_data.js plain or as the site keeps it (.gz). Without areas: config.py's AREAS (areas.py;
until 2026-12-01 a hand-typed list that still named the archived Adirondack maps); an area with no map in one of the two
folders is left out, with a line on stderr."""
import collections, json, os, sys
import numpy as np, shapely, geopandas as gpd

T = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))      # the project this file is in
sys.path.insert(0, os.path.join(T, "audit", "scripts"))
import sitefile

OLDDIR = os.environ.get("OLDDIR", f"{T}/publish/streams-site/docs")
NOWDIR = os.environ.get("NOWDIR", f"{T}/output")
MI = 1609.344
# wettest first; classes not listed (reservoir, NHD-only labels) are left out of wetter/drier
RANK = {"summer: year-round": 4, "summer: usually flows": 3, "summer: seasonal": 2, "summer: mostly dry": 1}


def load(path, crs=None):
    t = sitefile.read_text(path)
    F = json.loads(t[t.index("=") + 1: t.rindex(";")])["streams"]["features"]
    g = gpd.GeoSeries([shapely.LineString([c[:2] for c in f["geometry"]["coordinates"]]) for f in F], crs=4326)
    crs = crs or g.estimate_utm_crs()
    return F, g.to_crs(crs).values, crs, g.values


tot = collections.Counter(); drier_rows = []
for a in sys.argv[1:] or sitefile.areas(NOWDIR, T):
    if not (sitefile.exists(f"{OLDDIR}/{a}/map3d_data.js") and sitefile.exists(f"{NOWDIR}/{a}/map3d_data.js")):
        print(f"flow_moves: {a} left out: no map3d_data.js in {OLDDIR if not sitefile.exists(f'{OLDDIR}/{a}/map3d_data.js') else NOWDIR}",
              file=sys.stderr)
        continue
    Fo, Go, crs, Go_ll = load(f"{OLDDIR}/{a}/map3d_data.js"); Fn, Gn, _, _ = load(f"{NOWDIR}/{a}/map3d_data.js", crs)
    if not len(Go) or not len(Gn):
        continue
    L = shapely.length(Go); n = np.maximum(1, np.round(L / 100).astype(int)); idx = np.repeat(np.arange(len(Go)), n)
    first = np.cumsum(n) - n; frac = (np.arange(len(idx)) - first[idx] + 0.5) / n[idx]
    P = shapely.line_interpolate_point(Go[idx], frac * L[idx]); w = L[idx] / n[idx] / MI
    tree = shapely.STRtree(Gn); j = tree.nearest(P); ok = shapely.distance(P, Gn[j]) <= 30
    ro = np.array([RANK.get(f["properties"].get("fl"), 0) for f in Fo])[idx]
    rn = np.array([RANK.get(f["properties"].get("fl"), 0) for f in Fn])[j]
    both = ok & (ro > 0) & (rn > 0)
    wet = w[both & (rn > ro)].sum(); dry = w[both & (rn < ro)].sum()
    tot["wet"] += wet; tot["dry"] += dry
    print(f"{a:15s} matched {w[ok].sum():8.0f} mi | wetter {wet:6.2f} mi | drier {dry:6.2f} mi")
    # drier runs per old reach
    per = collections.defaultdict(float)
    for k in np.nonzero(both & (rn < ro))[0]:
        per[(idx[k], j[k])] += w[k]
    for (io, jn), miles in per.items():
        if miles >= 0.1:
            po, pn = Fo[io]["properties"], Fn[jn]["properties"]
            c = Go_ll[io].interpolate(0.5, normalized=True)
            drier_rows.append((a, miles, po.get("n") or "unnamed", po.get("fl"), pn.get("fl"), po.get("fs"), pn.get("fs"), f"{c.y:.5f},{c.x:.5f}"))
print(f"ALL wetter {tot['wet']:.2f} mi | drier {tot['dry']:.2f} mi")
for r in sorted(drier_rows, key=lambda r: -r[1])[:40]:
    print(f"  DRIER {r[0]:14s} {r[1]:5.2f} mi  {r[2][:34]:34s} {r[3]} -> {r[4]}  fish {r[5]} -> {r[6]}  {r[7]}")
