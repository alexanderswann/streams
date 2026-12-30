"""The tile step by itself, on a finished map: gives its data what 06_map.py writes since that map was built, from the files that lie beside it, and
makes the tiles again (map.pmtiles, detail.pmtiles, index.js, names.js, map3d_core.js, land.pmtiles, relief.pmtiles). No network, no terrain. For the test
maps, where a new field would else ask for the whole map step; a run of 06_map.py does all of this itself.

    AREA=<map> python scripts/06t_tiles.py [<the map's output folder>] [--check]      (--check: works everything out and writes nothing)

What it adds:
  wi              the walk in over land not on record as open (creekfacts.walks)
  pm              the permit or pass the land on its banks asks for (creekfacts.permits, data/access_rules.csv), and the land cards' rules as that table
                  has them today (tiles.land); the places' cards (trailheads, parking) get theirs from 06_map.py alone
  ns bs tk        the kinds of trout again, with each creek's true latitude (troutkinds.on_map; maps of before 2026-12-30's evening were read as if
                  at 38 degrees north)
  kb kn kr kc     a score for one kind of trout alone, which is also the number on that kind's row in tk (troutkinds.kind_score)
All are worked out by the functions 06_map.py calls. The kinds need the reach table, which knows a reach by its id, and the drawn data has none: each
drawn stretch takes the row of a line within NEAR_M of its middle with the same drainage, slope, height and fish score. More than MOST without such a
row, and nothing is written. A file it needs that isn't there is named before anything is worked out. Its line goes into the map folder's
build_stamp.json once it writes (11h_public, on a map that has it, must run after this one: its lines carry the same scores); --check, and a run that stops before that, leave the stamp alone."""
import json, os, re, sys, time
import geopandas as gpd, numpy as np, pandas as pd, shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_stamp, creekfacts, tiles, troutkinds
from config import AREA, AREA_STATES, CRS, MAP_OUT

NEAR_M, MOST = 40, 0.005


def stretches(D):
    return [f["properties"] for f in D["streams"]["features"] + ((D.get("streams_lake") or {}).get("features") or [])]


def need(D, out):
    """Stops with the names of the files this map's step reads that aren't there. (06_map.py goes on without some of them; here the map has what they
    gave it, and would lose it without a word.)"""
    P, there = stretches(D), lambda p: os.path.exists(p) or os.path.exists(p + ".gz")
    want = [f"{out}/{r['u']}" for r in D.get("relief") or []]
    if any(tiles.land_letter(p) not in (None, "c") for p in P):              # (c, closed, a stretch can be without the land layer)
        want.append(f"{out}/land_data.js")
    gone = []
    if any(p.get("tk") for p in P):
        want += [f"{out}/stream_reaches_ranked.csv", f"{out}/streams_drawn.gpkg", os.path.normpath(troutkinds.SIZES), os.path.normpath(troutkinds.SAMPLES)]
        if any(re.search(r"[;,]l[wntk]:", p.get("tk") or "") for p in P):              # (a state's list of wild trout water, on some stretch's row)
            want.append(f"{out}/context/wild_trout_waters.gpkg")
        gone = troutkinds.missing(f"{out}/context")
    stop(gone + [p for p in want if not there(p)])


def stop(gone):
    if gone:
        raise SystemExit("06t_tiles stops, nothing written. Not there: " + ", ".join(gone))


def table(out):
    """The reaches as 06_map.py hands them to troutkinds.on_map: the drawn lines with their rows of the reach table."""
    r = pd.read_csv(f"{out}/stream_reaches_ranked.csv", low_memory=False)
    return gpd.read_file(f"{out}/streams_drawn.gpkg", columns=["sid"]).drop_duplicates("sid").merge(r, on="sid").reset_index(drop=True)


def match(P, s):
    """For each drawn stretch (its properties P) its row in table()'s s, or -1."""
    lines = s.to_crs(CRS).geometry.values
    mid = np.array(gpd.points_from_xy([p["x"] for p in P], [p["y"] for p in P], crs=4326).to_crs(CRS))
    i, j = shapely.STRtree(lines).query(mid, predicate="dwithin", distance=NEAR_M)
    num = lambda v: pd.to_numeric(pd.Series(v, dtype=object), errors="coerce").to_numpy(float)
    ok = np.ones(len(i), bool)
    for c, t, by, part in (("a", s.area_full_km2.fillna(s.area_km2), 0.006, 0.006), ("gr", s.gradient_pct, 0.06, 0.01), ("el", s.elev_m, 1.01, 0), ("fs", s.fish_score, 1.01, 0)):
        x, y = num([p.get(c) for p in P])[i], num(t)[j]
        ok &= (np.abs(x - y) <= np.maximum(by, part * np.abs(y))) | (np.isnan(x) & np.isnan(y))
    q = pd.DataFrame(dict(i=i[ok], j=j[ok], m=shapely.distance(mid[i[ok]], lines[j[ok]]))).sort_values(["i", "m"]).drop_duplicates("i")
    at = np.full(len(P), -1)
    at[q.i.to_numpy()] = q.j.to_numpy()
    return at


def fed(P, at, s):
    """The stocked water as on_map wants it, {reach: (season, latest year, stocked score)}, read back from the stretches' own rows in tk."""
    out = {}
    for p, j in zip(P, at):
        f = next(((t + ";" * 9).split(";") for t in (p.get("tk") or "").split("|") if t.startswith("s;")), None)
        if f and j >= 0:
            out[s.sid[j]] = (f[9], float(f[8][1:]) if f[8][:1] == "f" else np.nan, float(f[7]) if f[7] else None)
    return out


def kinds(D, out):
    """ns, bs, tk and kb..kc into D's stretches, and the page's words for the choice into its lbl."""
    P = stretches(D)
    if not any(p.get("tk") for p in P):
        print("kinds of trout: this map has none")
        return
    s = table(out)
    at = match(P, s)
    lost = int((at < 0).sum())
    print(f"kinds of trout: {len(P) - lost:,} of {len(P):,} stretches found their row in the reach table; the other {lost} keep what they had")
    if lost > MOST * len(P):
        raise SystemExit("too many stretches without their row: the reach table isn't this map's. Nothing written")
    new, lbl = troutkinds.on_map(s, f"{out}/context", AREA_STATES, AREA, fed(P, at, s))
    keys = [c for c in ("ns", "bs", "kb", "kn", "kr", "kc", "tk") if c in new]
    V = {c: new[c].tolist() for c in keys}
    was = np.array([[p.get("ns") or 0, p.get("bs") or 0] for p in P], float)
    for p, j in zip(P, at):
        p.update({c: V[c][j] if j >= 0 else p.get(c) for c in keys})
    now = np.array([[p.get("ns") or 0, p.get("bs") or 0] for p in P], float)
    for k, name in enumerate(("native", "bigger")):
        print(f"  {name}: another score by over 5 points on {int((np.abs(now[:, k] - was[:, k]) > 5).sum()):,} stretches; 55 and over on {int((was[:, k] >= 55).sum()):,} before, {int((now[:, k] >= 55).sum()):,} now")
    for c in lbl.get("one", ""):
        v = np.array([p[f"k{c}"] for p in P if p.get(f"k{c}") is not None], float)
        print(f"  {dict(zip(troutkinds.CODE.values(), troutkinds.CODE))[c]} alone: a score on {len(v):,} stretches, 55 and over on {int((v >= 55).sum()):,}")
    D["lbl"]["kinds"] = lbl


def put(path, text):
    with open(path + ".part", "w") as f:
        f.write(text)
    os.replace(path + ".part", path)


def main(out, check=False):
    t0 = time.time()
    build_stamp.to(None)                       # nothing written yet: no line in the stamp
    files = [f"{out}/{n}" for n in ("map3d_data.js", "map3d_layers.js", "routes_data.js")]
    D, E, R = (tiles.load_js(p) for p in files)
    stop([p for p, x in zip(files, (D, E, R)) if x is None])
    main_ = list(D)
    D.update(E)
    need(D, out)
    lay = {k for k in E if k not in main_}
    creekfacts.add(D, out, R)
    kinds(D, out)
    print(f"worked out in {time.time() - t0:.0f} s", flush=True)
    if check:
        return
    build_stamp.to(os.path.abspath(out))
    js = lambda ks: json.dumps({k: D[k] for k in ks}, separators=(",", ":"), default=str)
    put(f"{out}/map3d_data.js", "window.MAP3D=" + js(main_) + ";\n")
    if lay:
        put(f"{out}/map3d_layers.js", "if (window.MAP3D) Object.assign(window.MAP3D, " + js([k for k in E if k in lay]).replace("</", "<\\/").replace("<!--", "<\\u0021--") + ");\n")
    tiles.build(out, out, D, R)
    print(f"tiles written in {time.time() - t0:.0f} s in all")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--check"]
    main(a[0] if a else MAP_OUT, check="--check" in sys.argv)
