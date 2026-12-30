"""May you go to a lake, and where: what its card says about it (maplakes.py calls it at the map step; no earlier step reruns).

The land label comes from PAD-US (05d_lakes.py's step 7). PAD-US lists public land, not water, so many a lake with state boat ramps on it
(Lake James, Lake Burton, Smith Mountain Lake) has none; "private or unlisted (not in PAD-US)" told a visitor nothing. Three things help:
  shore     the official fishing access points and boat ramps the map draws anyway (02e_access.py's kind "access") that stand on its shore
  closed    the areas an official source closes to the public (closedwaters.py, data/closed_waters.geojson), each with its words, its
            source and address. Rules and seasons are another matter: only "no entry"
  supply    the national dam list's purpose "Water Supply" without recreation, where neither the land nor the shore says you may go: many such
            reservoirs are closed, so the card says to check first (not on a park's, a preserve's, a forest's or a state's land). It
            never says one is closed
What no source lists reads "not listed as public land, so probably private: ask first"."""
import difflib, re
import numpy as np
import closedwaters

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


def _on(lk, acc, pick):
    """The access points `pick` keeps, as shore() gives each to its lake: [[(row of acc)]] by lake."""
    a = acc[acc.kind.eq("access").to_numpy() & pick].reset_index(drop=True)
    a["_src"] = [_s(s).split(",")[0].split(" (")[0] for s in a["source"]]
    a["source"] = [str(i) for i in range(len(a))]          # (its number, back out of shore()'s answer)
    return [[a.iloc[int(s)] for _, _, s in x] for x in shore(lk, a)]


def shut_sites(lk, acc):
    """What is closed on each lake's shore today, [(site, sentence, whose word and the day)] or None (accesssites.clean's words, `w`)."""
    if acc is None or "w" not in acc or not len(acc) or not len(lk):
        return [None] * len(lk)
    got = _on(lk, acc, np.array([w.get("k") == "in" for w in acc.w], bool))
    out = []
    for x in got:
        by = {}
        for r in x:                     # one sentence of three sites is said once
            by.setdefault((r.w["t"], r.w.get("s", "").split(",")[0] + (f", read {r.w['d']}" if r.w.get("d") else "")), []).append(_name(r["name"]) or r.atype)
        out.append([(", ".join(dict.fromkeys(n)), t, s) for (t, s), n in by.items()] or None)
    return out


def other_names(lk, acc):
    """A lake whose name isn't the one its official access goes by (the Board on Geographic Names' "Hall Pond" is the Fish and Boat Commission's
    Rose Valley Lake, whose ramps and fishing rules its card gives): the agency's name into agency_name, for the card's "Also called". Only where
    the lake has none yet, every named site on its shore says that one other name, of a lake or pond, and no lake next door has it."""
    if acc is None or not len(acc) or not len(lk) or "agency_name" not in lk:
        return 0
    got, n, lk["name_who"] = _on(lk, acc, np.ones(len(acc), bool)), 0, None
    all_ = [set(re.findall(r"[a-z]+", _s(x).lower())) for x in lk["name"]]
    for j, x in enumerate(got):
        own = lk["name"].iat[j]
        if not x or not isinstance(own, str) or isinstance(lk.agency_name.iat[j], str):
            continue
        said = {re.sub(r"(?i)\s*(?:-|\(|,).*$|\s+(?:boat|access|fishing|launch|ramp)\b.*$", "", _name(_s(r.water) if STILL.search(_s(r.water)) else _s(r["name"]))).strip() for r in x}
        said = {s for s in said if s}
        s = next(iter(said)) if len(said) == 1 else None
        s = s and re.sub(r"(?i)\s+state park$", "", s)
        like = lambda a, b: difflib.SequenceMatcher(None, re.sub(r"\W", "", a.lower()), re.sub(r"\W", "", b.lower())).ratio() > 0.8          # ("Bear Wallow Pond" is Bearwallow Pond)
        if s is None or like(s, own) or not re.search(r"(?i)\b(?:lake|pond|reservoir)\b", s) or not _words(s) or _words(s) & _words(own):
            continue
        near = lk.sindex.query(lk.geometry.iat[j], predicate="dwithin", distance=NEXT_M)
        if any(k != j and _words(s) <= all_[k] for k in near):
            continue
        src = _s(x[0]["_src"])
        lk.loc[lk.index[j], ["agency_name", "name_who"]] = [s, src]
        print(f"  a lake by its agency's name too: {own} is {s} ({src})")
        n += 1
    return n


def closed(lk, places):
    """The closed area (closedwaters.areas) each lake lies in, or None: the whole lake does."""
    return closedwaters.inside(lk.geometry.values, places)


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
        return label or "not listed as public land", shut["t"].split(":")[0].lower()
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
