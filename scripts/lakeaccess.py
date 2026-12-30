"""May you go to a lake, and where: what its card says about it (maplakes.py calls it at the map step; no earlier step reruns).

The land label comes from PAD-US (05d_lakes.py's step 7). PAD-US lists public land, not water, so many a lake with state boat ramps on it
(Lake James, Lake Burton, Smith Mountain Lake) has none; "private or unlisted (not in PAD-US)" told a visitor nothing. Three things help:
  shore     the official fishing access points and boat ramps the map draws anyway (02e_access.py's kind "access") that stand on its shore
  closed    data/closed_waters.geojson: areas an official source closes to the public, by outline (lakes well inside it) or by the name of
            the land in the land label; each with its words, its source and address. Rules and seasons are another matter: only "no entry"
  supply    the national dam list's purpose "Water Supply" without recreation, where neither the land nor the shore says you may go: many such
            reservoirs are closed, so the card says to check first (not on a park's, a preserve's, a forest's or a state's land). It
            never says one is closed
What no source lists reads "not listed as public land, so probably private: ask first"."""
import json, os, re
import geopandas as gpd, pandas as pd, shapely

TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "closed_waters.geojson")
SHORE_M, ON_M, DAM_M, NEXT_M = 100, 30, 150, 2000   # a point this near a shore is the lake's; one that names a creek only this near; a dam's lake; the lake next door
ORDER = ("boat ramp", "hand launch", "fishing pier", "walk-in access")
FLOWS = re.compile(r"(?i)\b(river|creek|run|branch|brook|fork|stream)\b")
STILL = re.compile(r"(?i)\b(lakes?|ponds?|reservoir|forebay|impoundment)\b")
COMMON = {"lake", "lakes", "pond", "ponds", "reservoir", "the", "at", "of", "on", "upper", "lower", "north", "south", "east", "west",
          "big", "little", "access", "area", "boat", "ramp", "launch", "park", "state"}
OPEN = re.compile(r"(?i)^(forest service|bureau of|national park|army corps|fish and wildlife|state |tennessee valley)|\b(park|preserve|recreation)\b")
_s = lambda v: v if isinstance(v, str) else ""


def _words(s):
    return set(re.findall(r"[a-z]+", _s(s).lower().replace("'", ""))) - COMMON


def _name(s):
    s = re.sub(r"\s+", " ", _s(s)).strip()
    return s.title() if s.isupper() else s


def shore(lk, acc):
    """The official access points by lake, [(type, name, source)]: each to the one lake it is on, the lake it names before the nearest."""
    out = [[] for _ in range(len(lk))]
    if acc is None or not len(acc) or not len(lk):
        return out
    acc = acc[acc.kind.eq("access")].to_crs(lk.crs).reset_index(drop=True)
    names, by = [_words(n) for n in lk["name"]], {}
    for i, j in zip(*lk.sindex.query(acc.geometry.values, predicate="dwithin", distance=SHORE_M)):
        by.setdefault(i, []).append(j)
    for i, js in sorted(by.items()):
        a = acc.iloc[i]
        said, d = _words(a["name"]) | _words(a["water"]), {j: lk.geometry.iat[j].distance(a.geometry) for j in js}
        j = min(js, key=lambda j: (not names[j] & said, d[j]))
        creek = FLOWS.search(_s(a["water"])) or (not _s(a["water"]) and FLOWS.search(_s(a["name"])) and not STILL.search(_s(a["name"])))
        if not names[j] & said:
            if creek and d[j] > ON_M:
                continue            # a landing on the creek beside it
            w = _s(a["water"]) or _s(a["name"])
            if STILL.search(w) and any(_words(w) & names[k] for k in lk.sindex.query(a.geometry, predicate="dwithin", distance=NEXT_M) if k != j):
                continue            # it names another lake close by
        x = (a["atype"], _name(a["name"]) or a["atype"], _s(a["source"]).split(",")[0].split(" (")[0])
        if x not in out[j]:
            out[j].append(x)
    return out


def closed(lk, table=None):
    """The row of TABLE that closes each lake (dict: place, words, src, url), or None. By outline: the whole lake at least `edge_ft` inside
    (an outline may be traced from a printed map); by name: the land label holds `unit`."""
    out = [None] * len(lk)
    if table is None:
        if not os.path.exists(TABLE):
            return out
        with open(TABLE, encoding="utf-8") as f:
            table = json.load(f)["features"]
    land = [_s(x).lower() for x in lk.land] if "land" in lk else [""] * len(lk)
    for f in table:
        p, g = f["properties"], f.get("geometry")
        if g:
            g = gpd.GeoSeries([shapely.geometry.shape(g)], crs=4326).to_crs(lk.crs).iloc[0].buffer(-p.get("edge_ft", 0) * 0.3048)
            hit = lk.sindex.query(g, predicate="contains")
        else:
            hit = [i for i, x in enumerate(land) if p["unit"].lower() in x]
        for i in hit:
            out[i] = out[i] or {k: p[k] for k in ("place", "words", "src", "url")}
    return out


def supply(lk, dams):
    """True for a lake a dam of the national list holds for water supply and not for recreation."""
    out = [False] * len(lk)
    if dams is None or not len(dams) or not len(lk):
        return out
    d = dams.to_crs(lk.crs)
    pur = d.PURPOSES.fillna("").astype(str).to_numpy()
    fun, sup = set(), set()
    for i, j in zip(*lk.sindex.query(d.geometry.values, predicate="dwithin", distance=DAM_M)):
        if "Recreation" in pur[i]:
            fun.add(j)
        elif "Water Supply" in pur[i]:
            sup.add(j)
    return [i in sup and i not in fun for i in range(len(lk))]


def on_site(r):
    """The card's "On site" line: the states' own access facts at the lake (05d_lakes.py), else the access points on its shore; None."""
    if isinstance(getattr(r, "access", None), str):
        return r.access
    pts = getattr(r, "shore_access", None)
    if not isinstance(pts, list) or not pts:
        return None
    out = []
    for t in sorted({p[0] for p in pts}, key=lambda t: ORDER.index(t) if t in ORDER else 9):
        n = list(dict.fromkeys(p[1] for p in pts if p[0] == t))
        src = list(dict.fromkeys(p[2] for p in pts if p[0] == t and p[2]))
        # (a boating site on a list is no ramp in a wilderness: you carry the boat in)
        what = "Boating access" if t == "boat ramp" and isinstance(getattr(r, "wilderness", None), str) else t.capitalize()
        out.append(f"{what}: {', '.join(n[:3])}" + (f" and {len(n) - 3} more" if len(n) > 3 else "") + (f" ({', '.join(src[:2])})" if src else ""))
    return "; ".join(out)


def land(r, label):
    """The card's "Land" line and its warning: (words, warning or ""). label: the land as the maps may print it (landnames.lake_land), or None."""
    shut, got, pad = getattr(r, "closed", None), on_site(r), getattr(r, "land_access", None)
    dry = getattr(r, "supply", False) is True and not got and not (label and OPEN.search(label))
    if isinstance(shut, dict):
        return label or "not listed as public land", "closed to the public"
    if label is None:
        if got:
            return "the lake isn't listed as public land, but it has official public access (On site)", ""
        return "not listed as public land" + ("" if dry else ", so probably private: ask first"), CHECK if dry else ""
    if pad == "closed" and got:
        return label, "part of it is closed to the public, but the lake has official public access (On site)"
    if pad in ("restricted", "closed"):
        return label, f"public access {pad}"
    return label, CHECK if dry else ""


CHECK = "a water supply reservoir (national dam list): many are closed to the public, so check before you go"
