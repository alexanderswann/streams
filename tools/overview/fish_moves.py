"""Read-only: every drawn piece whose fish score falls 10+ or whose summer-flow class reads drier, one version against
another, matched by place as flow_moves.py does (a point every 50 m on the old line, the nearest new line within 30 m),
summed per (old reach, new reach) pair. A cross-check of the session drier lists: it needs no reach ids, so pieces whose
lines moved or were re-cut are still matched where the new line lies within 30 m.
    tools/overview/fish_moves.py [area ...] > out.csv      env OLDDIR (default: the live site's copy), NOWDIR (output/)
Either folder may hold map3d_data.js plain or as the site keeps it (.gz). Without areas: config.py's AREAS (areas.py);
an area with no map in one of the two folders is left out, with a line on stderr."""
import collections, json, os, sys
import numpy as np, shapely, geopandas as gpd

T = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))      # the project this file is in
sys.path.insert(0, os.path.join(T, "audit", "scripts"))
import sitefile

OLDDIR = os.environ.get("OLDDIR", f"{T}/publish/streams-site/docs")
NOWDIR = os.environ.get("NOWDIR", f"{T}/output")
MI = 1609.344
RANK = {"summer: year-round": 4, "summer: usually flows": 3, "summer: seasonal": 2, "summer: mostly dry": 1}


def load(path, crs=None):
    t = sitefile.read_text(path)
    F = json.loads(t[t.index("=") + 1: t.rindex(";")])["streams"]["features"]
    g = gpd.GeoSeries([shapely.LineString([c[:2] for c in f["geometry"]["coordinates"]]) for f in F], crs=4326)
    crs = crs or g.estimate_utm_crs()
    return F, g.to_crs(crs).values, crs, g.values


print("map,name,lat,lon,miles,flow_live,flow_build,fish_live,fish_build,kind,trout_live,trout_build")
for a in sys.argv[1:] or sitefile.areas(NOWDIR, T):
    if not (sitefile.exists(f"{OLDDIR}/{a}/map3d_data.js") and sitefile.exists(f"{NOWDIR}/{a}/map3d_data.js")):
        print(f"fish_moves: {a} left out: no map3d_data.js in {OLDDIR if not sitefile.exists(f'{OLDDIR}/{a}/map3d_data.js') else NOWDIR}",
              file=sys.stderr)
        continue
    Fo, Go, crs, Go_ll = load(f"{OLDDIR}/{a}/map3d_data.js")
    Fn, Gn, _, _ = load(f"{NOWDIR}/{a}/map3d_data.js", crs)
    if not len(Go) or not len(Gn):
        continue
    L = shapely.length(Go); n = np.maximum(1, np.round(L / 50).astype(int)); idx = np.repeat(np.arange(len(Go)), n)
    first = np.cumsum(n) - n; frac = (np.arange(len(idx)) - first[idx] + 0.5) / n[idx]
    P = shapely.line_interpolate_point(Go[idx], frac * L[idx]); w = L[idx] / n[idx] / MI
    # every new line within 30 m of each old point; the same-named one first (a side channel or tributary named
    # otherwise can lie nearer than the river's own line), else the nearest
    tree = shapely.STRtree(Gn)
    pi, nj = tree.query(P, predicate="dwithin", distance=30)
    dist = shapely.distance(P[pi], Gn[nj])
    on = np.array([(f["properties"].get("n") or "") for f in Fo], dtype=object)[idx][pi]
    nn = np.array([(f["properties"].get("n") or "") for f in Fn], dtype=object)[nj]
    same = (on != "") & (on == nn)
    order = np.lexsort((dist, ~same, pi))          # per point: same name first, then nearest
    pi, nj = pi[order], nj[order]
    firsts = np.unique(pi, return_index=True)[1]
    j = np.full(len(P), -1); j[pi[firsts]] = nj[firsts]
    ok = j >= 0
    per = collections.defaultdict(float)
    for k in np.nonzero(ok)[0]:
        per[(idx[k], j[k])] += w[k]
    for (io, jn), miles in per.items():
        po, pn = Fo[io]["properties"], Fn[jn]["properties"]
        fo, fn = po.get("fs"), pn.get("fs")
        ro, rn = RANK.get(po.get("fl"), 0), RANK.get(pn.get("fl"), 0)
        down = fo is not None and fn is not None and fn <= fo - 10
        drier = ro > 0 and rn > 0 and rn < ro
        if (down or drier) and miles >= 0.01:
            c = Go_ll[io].interpolate(0.5, normalized=True)
            kind = "drier" if drier else "fish down 10+"
            nm = (po.get("n") or "").replace(",", " ")
            print(f"{a},{nm},{c.y:.5f},{c.x:.5f},{miles:.2f},{po.get('fl')},{pn.get('fl')},{fo},{fn},{kind},"
                  f"\"{(po.get('tr') or '')[:80]}\",\"{(pn.get('tr') or '')[:80]}\"")
