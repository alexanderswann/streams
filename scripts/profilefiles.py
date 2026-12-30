"""The creek profiles' files, as profiles.html reads them (12_profiles.py writes them; 2026-12-01, the page's rework).

  profiles_index.js     window.PROFILE_INDEX: every profile's name, facts, a small profile (for the list's sparklines),
                        a coarse line (for "Near me"), and which creek it runs into: the list the page shows at once
  profiles_<range>.js   window.PROFILE_PARTS[<range>]: that range's profiles in full (as profiles_data.js had them),
                        loaded when one of its creeks is opened

Until then one file, profiles_data.js, held them all, and the page waited for it: Lexington's 5,527 profiles were
10.8 MB packed. Its index is about 0.6 MB, a range's file about 0.5. The site packs them all (weblib.GZ_PAT) and
"Get ready" saves them (each area's offline.json lists its folder). The whole data is the ranges' files together:
read_all(out) gives the list profiles_data.js gave.

Index entries (short keys, the index is read on a phone): id, name, r (the range's place in regions), a (drainage at
the mouth, km2), L (length, km), t and b (top and bottom, m), s (best fish score), g (km of good water: fish score
GOOD_FS or more), tr (km of wild trout water), nf (mapped falls and waterfall-like steps), sp and ss (elevation,
0 at the lowest to 99 at the highest, and fish score at about 41 points spread along it), ll (lat, lon to 3 places
every 50 points, 2 km, and the mouth) and in
([the creek it runs into, as its place in profiles; the km along that one where it joins], or no key) and sh (land
closed to entry, closedwaters.py: [the km of it in there, the map card's sentence], or no key).
"""
import glob, json, os, re
import numpy as np
from scipy.spatial import cKDTree

GOOD_FS = 55     # "good water": the map's "best remote trout water" (score 55+), the phone card's green "Now"
INTO_M = 300     # m: a creek's mouth this near a bigger creek's profile runs into it
LL_EVERY = 50    # profile points (40 m) between the coarse line's points: 2 km
NAME = re.compile(r"^profiles_([a-z0-9_]+)\.js$")


def into(profiles):
    """Which creek each runs into: its mouth within INTO_M of another profile's points (every second one), where that
    one's drainage is at least 0.9 x the creek's, and not at that one's last two points unless it is 3 x the creek's
    size or more (two creeks ending side by side at a river no source profiles). [place, km along it] or None."""
    out = [None] * len(profiles)
    if not profiles:
        return out
    k_lat = 111320.0
    k_lon = k_lat * np.cos(np.radians(np.mean([p["lat"][-1] for p in profiles])))
    xy, own, at = [], [], []
    for k, p in enumerate(profiles):
        ii = np.arange(0, len(p["lat"]), 2)
        xy.append(np.c_[np.asarray(p["lon"])[ii] * k_lon, np.asarray(p["lat"])[ii] * k_lat])
        own.append(np.full(len(ii), k)); at.append(ii)
    xy, own, at = np.concatenate(xy), np.concatenate(own), np.concatenate(at)
    tree = cKDTree(xy)
    for k, p in enumerate(profiles):
        end = np.array([p["lon"][-1] * k_lon, p["lat"][-1] * k_lat])
        best = None
        for j in tree.query_ball_point(end, INTO_M):
            q, i = int(own[j]), int(at[j])
            Q = profiles[q]
            if q == k or Q["area"][i] < 0.9 * p["area_km2"] or (i >= len(Q["lat"]) - 2 and Q["area_km2"] < 3 * p["area_km2"]):
                continue
            d = float(np.hypot(*(xy[j] - end)))
            if best is None or d < best[0]:
                best = (d, q, Q["km"][i])
        if best:
            out[k] = [best[1], round(best[2], 2)]
    return out


TERRAIN = ("z", "grad", "area", "area_km2", "top_m", "bottom_m")    # what a profile reads from its range's rasters


def keep_terrain(profiles, folder):
    """Each profile's heights, gradients and drainage as the profile files in folder have them, where that file has the
    profile with the same points; (how many were kept, how many were not). For a map's last steps run again on a
    computer whose data/derived is not the one the map was built from: this Mac's rasters of Dec 16 gave 167 of
    central_pa's 2,323 profiles other heights than the live build's (up to 13 m), though its creeks, its code and its
    tables were the same (2026-12-25)."""
    old = {p["id"]: p for p in read_all(folder)}
    kept = 0
    for p in profiles:
        q = old.get(p["id"])
        if q and all(q[k] == p[k] for k in ("km", "lat", "lon")):
            p.update({k: q[k] for k in TERRAIN})
            kept += 1
    return kept, len(profiles) - kept


def _km_where(p, ok):
    km, m = np.asarray(p["km"], float), np.asarray(ok, bool)
    return float(np.sum(np.diff(km)[m[1:]])) if len(km) > 1 else 0.0


def closed(p):
    """[km on land closed to entry, the sentence the most of them carry], or None (p["shut"]: a sentence or None per point)."""
    by = {t: _km_where(p, [v == t for v in p["shut"]]) for t in dict.fromkeys(p.get("shut") or []) if t}
    return [round(_km_where(p, [bool(v) for v in p["shut"]]), 2), max(by, key=by.get)] if by else None


def entry(p):
    n = len(p["km"])
    si = np.unique(np.linspace(0, n - 1, min(n, 41)).round().astype(int))
    li = sorted(set(range(0, n, LL_EVERY)) | {n - 1})
    lo, span = min(p["z"]), max(max(p["z"]) - min(p["z"]), 0.1)
    return dict(id=p["id"], name=p["name"], a=p["area_km2"], L=p["length_km"], t=p["top_m"], b=p["bottom_m"],
                s=round(p["best_score"]), g=round(_km_where(p, [(v or 0) >= GOOD_FS for v in p["score"]]), 2),
                tr=round(_km_where(p, p["trout"]), 2),
                nf=len(p["falls"]) + sum(d["status"] == "unmapped waterfall-like step" for d in p["drops"]),
                sp=[round(99 * (p["z"][i] - lo) / span) for i in si], ss=[p["score"][i] for i in si],
                ll=[v for i in li for v in (round(p["lat"][i], 3), round(p["lon"][i], 3))])


def _dump(o, f):
    json.dump(o, f, separators=(",", ":"), allow_nan=False, default=lambda o: None)


def write(profiles, ranges, labels, out, generated=None):
    """profiles (in the page's order, each with "rk": its range's key), ranges (the keys with profiles, in order) and
    labels ({key: label}) -> out/profiles_index.js and out/profiles_<key>.js, after removing every profiles_*.js there
    (profiles_data.js, ranges no longer drawn). Returns (the index's size in MB, the number of range files)."""
    import pandas as pd
    assert not {"index", "data"} & set(ranges), "a range key would collide with profiles_index.js or profiles_data.js"
    generated = generated or pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")
    ins = into(profiles)
    index = []
    for k, p in enumerate(profiles):
        e = entry(p)
        e["r"] = ranges.index(p["rk"])
        if ins[k]:
            e["in"] = ins[k]
        if closed(p):
            e["sh"] = closed(p)
        index.append(e)
    for f in glob.glob(os.path.join(out, "profiles_*.js")):
        if NAME.match(os.path.basename(f)):
            os.remove(f)
    for key in ranges:
        with open(os.path.join(out, f"profiles_{key}.js"), "w") as f:
            f.write(f"(window.PROFILE_PARTS = window.PROFILE_PARTS || {{}})[{json.dumps(key)}] = ")
            _dump([{kk: [int(bool(x)) for x in v] if kk == "shut" else v for kk, v in p.items() if kk != "rk" and (kk != "shut" or any(v))}
                   for p in profiles if p["rk"] == key], f)
            f.write(";\n")
    with open(os.path.join(out, "profiles_index.js"), "w") as f:
        f.write("window.PROFILE_INDEX = ")
        _dump(dict(generated=generated, good=GOOD_FS,
                   regions=[dict(k=k, label=labels[k], file=f"profiles_{k}.js") for k in ranges], profiles=index), f)
        f.write(";\n")
    print(f"profiles running into another profiled creek: {sum(v is not None for v in ins):,} of {len(profiles):,}")
    return os.path.getsize(os.path.join(out, "profiles_index.js")) / 1e6, len(ranges)


_HEAD = re.compile(r'^(?:window\.\w+|\(window\.PROFILE_PARTS = window\.PROFILE_PARTS \|\| \{\}\)\["[^"]*"\]) = ')


def _read_js(path):
    s = open(path).read()
    return json.loads(s[_HEAD.match(s).end():s.rstrip().rindex(";")])


def read_all(out):
    """Every profile of a map's folder, in the page's order, as profiles_data.js had them (for checks and tools); a
    folder from before 2026-12-01 still has profiles_data.js."""
    if not os.path.exists(os.path.join(out, "profiles_index.js")):
        return _read_js(os.path.join(out, "profiles_data.js"))["profiles"]
    idx = _read_js(os.path.join(out, "profiles_index.js"))
    by_id = {p["id"]: p for r in idx["regions"] for p in _read_js(os.path.join(out, r["file"]))}
    return [by_id[e["id"]] for e in idx["profiles"]]
