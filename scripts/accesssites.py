"""The places the maps send people to (official access sites and boat ramps, trailheads, parking), made ready for their cards at the map step.
02e_access.py's points say where they are; accesswords.py what their agencies say of them today; the land layer whose ground it is. Four rules:

  whose     an agency's public access site says so, whatever the parcel under it: the state's ramp on the power company's shore is open to the
            public at the site, and the land around it stays what it is. 470 such sites stood on "private land, ask the owner" (2026-12-30)
  closed    a closed site says that first, in the agency's words, with whose they are and the day they were read, and offers no directions; of
            two sources the one that says closed is believed, and an agency's page of closures before its own list. No word where nobody has
            said one: "none", "open", "no closure" are not printed
  once      one place is one mark: two lists' copies of a site, a launch and its parking lot, under the best kind and the best name
  kind      a pier is no ramp: the source's own field first, then the name. A point no agency calls a site (a wish list, a lot for staff) goes;
            one its list's makers put on a stocked stretch says that there is no built access

A closed site is a rule in placerules.py's form ({t, s, u, d, k}, `z` the day it ends), its place in LBL["place_rules"]."""
import difflib, datetime, json, os, re
import numpy as np, pandas as pd, geopandas as gpd, shapely
import accesswords
from placerules import NO_WAY, when

JOIN_M, NAME_M, PAGE_M, ONE_M, SITE_M, SAME_M = 60, 400, 30000, 150, 300, 40      # words to their point; by its name; one mark within ONE_M (two lists' access points within SITE_M), any kinds within SAME_M
PARK_M = 1000                     # a park's boundary trailhead lies on its edge, on either side of the line
FAR_M = 900                       # two agencies' marks of one ramp: the Forest Service's points lie up to half a mile from the state's ("Astoria", "Sheep Gulch")
BOAT, STILL = ("boat ramp", "hand launch"), re.compile(r"(?i)\b(?:lake|pond|reservoir)\b")
START_M = 90                      # a start point this near a closed site starts at it
KINDS = ("access", "trailhead", "parking")
WHO = {"USFS": "the Forest Service", "NPS": "the National Park Service", "TVA": "the Tennessee Valley Authority", "PFBC": "the Pennsylvania Fish and Boat Commission", "DNREC": "Delaware DNREC", "DNREC Parks": "Delaware State Parks",
       "CDFW": "California Fish and Wildlife", "CDFW piers": "California Fish and Wildlife", "WGFD": "Wyoming Game and Fish", "IDFG": "Idaho Fish and Game", "Georgia DNR": "the Georgia DNR", "SCDNR": "the South Carolina DNR",
       "NCWRC": "the NC Wildlife Resources Commission", "TWRA": "the Tennessee Wildlife Resources Agency", "Virginia DWR": "the Virginia DWR", "Virginia DCR": "the Virginia DCR", "Virginia State Parks": "Virginia State Parks",
       "CT DEEP": "Connecticut DEEP", "Massachusetts OFBA": "the Massachusetts Office of Fishing and Boating Access", "RIDEM": "Rhode Island DEM", "RIDEM (SCORP)": "Rhode Island DEM", "Vermont F&W": "Vermont Fish and Wildlife",
       "Vermont ANR": "Vermont State Parks and Forests", "Vermont River Conservancy": "the Vermont River Conservancy", "Vermont towns": "the University of Vermont's list of town sites", "Oregon State Marine Board": "the Oregon Marine Board", "Oregon Parks": "Oregon State Parks", "Oregon Metro": "Metro (Portland)",
       "ODFW": "Oregon Fish and Wildlife", "ODOT Sno-Parks": "the Oregon DOT", "WDFW": "Washington Fish and Wildlife", "WA Ecology": "Washington Ecology", "WA State Parks": "Washington State Parks", "WA DNR": "the Washington DNR",
       "WVDNR": "the West Virginia DNR", "WV GIS Technical Center": "West Virginia's list of public access", "BLM fishing sites": "the Bureau of Land Management", "USACE": "the Army Corps of Engineers", "Maryland DNR": "the Maryland DNR",
       "PGC": "the Pennsylvania Game Commission", "DCNR Explore PA Trails": "Pennsylvania DCNR", "CA State Parks": "California State Parks", "TN State Parks": "Tennessee State Parks", "RIDB (USDA Forest Service)": "the Forest Service",
       "RIDB (Bureau of Land Management)": "the Bureau of Land Management", "FLTFI (FHWA)": "the federal list of parking areas", "A.T. parking (NPS)": "the National Park Service", "Oregon Department of Forestry": "the Oregon Department of Forestry"}
OWN = {"USFS", "NPS", "WGFD", "IDFG", "CT DEEP", "Vermont F&W", "Vermont ANR", "RIDEM", "USACE", "BLM fishing sites", "Virginia State Parks", "WA State Parks", "CA State Parks", "TN State Parks", "PGC", "DNREC Parks", "TVA", "WDFW", "WA DNR", "Oregon Parks",
       "Oregon Department of Forestry", "RIDB (USDA Forest Service)", "RIDB (Bureau of Land Management)", "Massachusetts OFBA"}          # their lists hold their own sites only
# put together from others' lists, or a survey: on a list, no word that a site is open
LIST = {"Virginia DCR": "On the Virginia DCR's list of places at the water (2021).", "WV GIS Technical Center": "On West Virginia's list of public access.", "WA Ecology": "On Washington Ecology's list of public access.",
        "RIDEM (SCORP)": "On Rhode Island DEM's list of recreation areas.", "ODFW": "On Oregon Fish and Wildlife's list of places to fish.", "FLTFI (FHWA)": "On the federal list of parking areas on public land.",
        "Vermont towns": "On the University of Vermont's list of town places open to the public (2025)."}
STAFF = re.compile(r"(?i)\b(?:staff|employees?|faculty|fac/staff|physicians?|students?|residents?|residental|residential|tenants?|dtcc)\b")
_NOISE = re.compile(r"\b(?:the|a|at|of|and|boat|boating|boater|ramps?|launch(?:ing|es)?|access|area|areas|site|sites|parking|park and ride|lot|trail ?heads?|th|day use|dua|hand|paddle|paddlers?|canoe|kayak|public|fishing|angler|pier|carry in|car top|"
                    r"cartop|slide|landing|water|recreation|rec|river|creek|lake|pond|reservoir|state park|state forest|wma|put in|take ?out|location|point)\b")
_KIND = re.compile(r"\b(?:pier|ramp)\b", re.I)


def core(name):
    """What is left of a name to compare: "East Table Boating Site" and "East Table" are one; "Lot 1" and "Lot 2" are two. The words of the
    kind of place count again where nothing else is left ("River Landing")."""
    n = " ".join(re.sub(r"[^a-z0-9 ]", "", re.sub(r"[-/&,.()]", " ", str(name or "").lower())).split())
    n = re.sub(r"(?<=[a-z]{2} )[a-z] (?=[a-z]{2})", "", n)          # a middle initial: "Charles D. Owen Park"
    c = " ".join(_NOISE.sub(" ", n).split())
    return c or " ".join(n.split())


_WHICH = {"lower": "lower", "boundary": "lower", "upper": "upper", "north": "north", "south": "south", "east": "east", "west": "west"}


def same_spot(said, name):
    """A park's alert and a point of one name: the words left of both (core()) are the same. "Lower Whiteoak Canyon Trailhead" is the list's
    "Whiteoak Canyon Boundary Parking" and not "Whiteoak Canyon", the lot at the top; a name without such a word takes the point with one."""
    w = [set(core(v).split()) - {"trail", "trailhead", "road", "rd", "lot", "campground", "picnic", "overlook"} for v in (said, name)]
    a, b = ({_WHICH[x] for x in v if x in _WHICH} for v in w)
    p, q = (v - set(_WHICH) for v in w)
    return bool(p) and p == q and (not a or a == b)


def src0(s):
    """The first of a point's sources ("USFS, RIDB (USDA Forest Service)")."""
    return str(s or "").split(", ")[0]


def by(src, what="its list of sites"):
    """Whose word it is, for the line under a rule: "Forest Service, its list of sites"."""
    n = re.sub(r"^the ", "", WHO.get(src0(src), src0(src)))
    return f"{n}, {what}" if src0(src) in WHO else n


def tidy(name):
    """(the name without what it says besides, the words that gives): "CLOSED: Muncy UNSAFE WATER CONDITIONS", "... - Closed in Winter"."""
    n, w = name if isinstance(name, str) else None, {}
    if not n:
        return n, w
    m = re.match(r"(?i)\s*closed\s*[:\-]\s*(.+)$", n)
    if m:
        cap = re.search(r"\s+((?:[A-Z]{3,}\s*){2,})$", m[1])          # the reason, in capitals after the name
        n = m[1][:cap.start()] if cap else m[1]
        w = dict(k="in", t="Closed" + (f": {cap[1].strip().lower()}." if cap else "."))
    m = re.search(r"(?i)\s*[-(]\s*closed (?:in|for|during) (?:the )?(winter|season)\)?\s*$", n)
    if m:
        n, w["season"] = n[:m.start()], f"Closed in {'winter' if m[1].lower() == 'winter' else 'season'}"
    m = re.search(r"(?i)\s*[-(]\s*may not be usable\)?\s*$", n)
    if m:
        n = n[:m.start()]
        w.setdefault("k", "care"); w.setdefault("t", "May not be usable, its list says.")
    if re.search(r"(?i)\bpermit required\b", n):
        w["permit"] = "A permit is needed"
    return n.strip(" -:"), w


HAND = re.compile(r"(?i)\bhand[- ]?(?:launch|carry)|\b(?:paddle|canoe|kayak)\s(?:launch?|access|slide)\b|\bcar(?:ry[- ]?in|[- ]?top)\b")


def kind_of(name, atype, w, note=None):
    """The kind of an access point: what its source's own field says (w["type"]), else what its name says where the two differ."""
    n, t = str(name or ""), w.get("type") or atype
    pier, ramp, hand = re.search(r"(?i)\b(?:fishing )?pier\b", n), re.search(r"(?i)\bboat ramp\b|\bramp\b", n), HAND.search(n)
    if w.get("made") == "stocked":
        return "stocked stretch"
    if pier and not ramp:
        return "fishing pier"
    if ramp and t in ("walk-in access", "fishing access", None):
        return "boat ramp"
    if hand and t in ("boat ramp", "walk-in access", None) and not ramp:
        return "hand launch"
    if re.search(r"(?i)\blaunch\b", n) and t in ("walk-in access", None):
        return "boat launch"
    return t


def _status(st, src, k):
    """02e's status word in our words, for a point accesswords has nothing of: only what says something."""
    s = str(st or "").strip().lower()
    if "sno-park" in src.lower():
        return dict(permit="A Sno-Park permit is needed November to April")
    if s in ("closed", "closed indefinitely", "permanently closed"):
        return dict(k="in", t=accesswords.FS_CLOSED if src.startswith("USFS") else "Closed." if s == "closed" else s.capitalize() + ".")
    if s.startswith("closed for "):          # (accesstable.py's decoded states: "closed for the season" is a winter's word, "closed for now" a closure)
        return dict(k="care" if "season" in s else "in", t=s.capitalize() + ".")
    if s.startswith("temporarily closed"):
        return dict(k="in", t="Closed for now.")
    if s == "not cleared":
        return dict(k="care", t="Not cleared yet: trees may lie across it.")
    if s in ("seasonal", "winter") and all(x in LIST or x == "OSM" for x in src.split(", ")):          # (a table of before 2026-12-30: 02e took
        return {}                                             # the word from a neighbour's point and not whose it was; "open" needs a source)
    if s == "seasonal":
        return dict(season="Open part of the year only")
    if s == "winter":
        return dict(season="Open in winter only")
    return {}


def _fee(v):
    """02e's fee (OpenStreetMap's tag) in words: (fee, permit)."""
    s = str(v or "").strip()
    if not s or s.lower() in ("none", "nan", "unknown", "interval", "handicapped"):
        return None, None
    if s.lower() in ("yes", "no"):
        return s.lower(), None
    if s.lower() == "donation":
        return "donation", None
    if re.search(r"(?i)\b(?:pass|permit|decal)\b", s):
        return None, "A permit is needed" if s.lower() == "permit" else f"{s} needed"
    return s, None


def merge(a, b):
    """Two sources' words of one place: the stricter rule, else the first's word for each part."""
    out = {**b, **a}
    ks = [w for w in (a, b) if w.get("k")]
    if ks:
        k = min(ks, key=lambda w: ("in", "ask", "care").index(w["k"]))
        for p in ("k", "t", "s", "u", "d", "z"):
            out.pop(p, None)
        out.update({p: k[p] for p in ("k", "t", "s", "u", "d", "z") if k.get(p)})
    if "yes" in (a.get("fee"), b.get("fee")) and out.get("fee") == "no":
        out["fee"] = "yes"
    f = [w["fee"] for w in (a, b) if str(w.get("fee") or "").startswith("$")]
    if f:
        out["fee"] = f[0]
    return out


def join(pk, said, crs, rules=None):
    """The words for each point of pk (in crs, metres): [dict]. said: accesswords.save()'s file, or None; rules: accesswords.table()."""
    n, out = len(pk), [dict() for _ in range(len(pk))]
    if not n:
        return out
    pts, cores, srcs = pk.geometry.values, [core(x) for x in pk["name"]], [str(s) for s in pk.source]
    tree, day = shapely.STRtree(pts), when(said["read"]) if said else None
    to = lambda xs: gpd.GeoSeries(gpd.points_from_xy([x["lon"] for x in xs], [x["lat"] for x in xs]), crs=4326).to_crs(crs).values if xs else []
    sites = (said or {}).get("sites") or []
    for x, p in zip(sites, to(sites)):
        c, w = core(x["name"]), dict(x["w"])
        if w.get("k"):
            w.update(s=by(x["src"]), d=when(x["d"]) if x.get("d") else day)
        for i in tree.query(p, predicate="dwithin", distance=NAME_M):
            d, same, mine = shapely.distance(pts[i], p), bool(c) and c == cores[i], x["src"] in srcs[i]
            if "drop" in w or "made" in w:                    # only its own source's point at the very place
                if mine and d <= 15:
                    out[i] = {**out[i], **w}
                continue
            if mine and (d <= JOIN_M and (same or d <= 15 or not c or not cores[i]) or same):
                out[i] = merge(out[i], w)
            elif w.get("k") and same and d <= SITE_M and srcs[i] != "OSM":          # another list's copy of the closed place
                out[i] = merge(out[i], {k: v for k, v in w.items() if k in ("k", "t", "s", "u", "d", "z", "season")})
    like = []                                                 # a closed place's name that is nearly one of the map's: a person should look
    bare = lambda v: core(re.sub(r"\(.*?\)", " ", str(v or "")))
    parks = {}
    for x in (said or {}).get("closed") or []:                # a park's alert names a place in the park: every list's points of that name there
        if x.get("park"):
            if x["park"] not in parks:
                import closuresources
                h = closuresources.homes("park").get(x["park"])
                parks[x["park"]] = tree.query(gpd.GeoSeries([h[1]], crs=4326).to_crs(crs).iloc[0].buffer(PARK_M), predicate="intersects") if h else []
            for i in parks[x["park"]]:
                if same_spot(x["name"], pk["name"].iloc[i]):
                    out[i] = merge({**x["w"], "s": "National Park Service, the park's alerts", "d": when(x["w"].get("d"))}, out[i])
    for x in [c for c in (said or {}).get("closed") or [] if not c.get("park")]:          # an agency's page names its area, without a point: its own points of that name ("Red Hill (Hwy 197)")
        c, hit = bare(x["name"]), False
        for i in range(n):
            own = bare(pk["name"].iloc[i]) if c and x["src"] in srcs[i] else ""
            if own and own != c and difflib.SequenceMatcher(None, own, c).ratio() > 0.8:
                like.append(f"{x['name']} ({x.get('county')}) and {pk['name'].iloc[i]}")
            if own and own == c:
                hit = True
                out[i] = merge({**x["w"], "s": by(x["src"], "its page of closed areas"), "d": when(x["w"].get("d"))}, {k: v for k, v in out[i].items() if k not in ("k", "t", "s", "u", "d", "z")})
        if hit:
            like = [s for s in like if not s.startswith(f"{x['name']} (")]
    if like:
        print(f"NOTE closed by its agency's page under a name nearly one of the map's, not joined: {'; '.join(sorted(set(like))[:12])}")
    rules = [x for x in rules or [] if x["lat"] is not None]
    for x, p in zip(rules, to(rules)):
        c, w = core(x["name"]), {**x["w"], "d": when(x["w"].get("d"))}
        for i in tree.query(p, predicate="dwithin", distance=x["near"]):
            if cores[i] == c or shapely.distance(pts[i], p) <= 30 and srcs[i] != "OSM":
                out[i] = merge(w, {k: v for k, v in out[i].items() if k not in ("k", "t", "s", "u", "d", "z")}) if w.get("k") != "open" else {k: v for k, v in out[i].items() if k not in ("k", "t", "s", "u", "d", "z")}
    return out


# ---- whose ground: the pieces of land_data.js and the parcels of parcels_data.js (11c_land.py, 11d_parcels.py) ----
def _read(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        s = f.read()
    return json.JSONDecoder().raw_decode(s, s.index("{"))[0]


def _dec(st):
    out, v, i = [], [0, 0], 0
    while i < len(st):
        for a in (0, 1):
            sh = r = 0
            while True:
                b = ord(st[i]) - 63
                i, r, sh = i + 1, r | (b & 31) << sh, sh + 5
                if b < 32:
                    break
            v[a] += ~(r >> 1) if r & 1 else r >> 1
        out.append((v[1] / 1e5, v[0] / 1e5))
    return out


def _poly(polys):
    ps = []
    for rings in polys:
        rr = [q for q in (_dec(x) for x in rings) if len(q) >= 3]
        if rr:
            ps.append(shapely.Polygon(rr[0], rr[1:]))
    return shapely.make_valid(shapely.MultiPolygon(ps)) if ps else shapely.Polygon()


def ground(folder, lon, lat):
    """What the land layer says at each point: "private" (a private owner's parcel, or a holding recorded as private), "unlisted" (the layer's
    private land that only no public list has: often the agency's own strip, as at Colter Bay in Grand Teton National Park or West Thompson Dam),
    "tribal", "military", "closed", "public", or None (no land layer, or nothing there)."""
    out = [None] * len(lon)
    land = _read(f"{folder}/land_data.js")
    if land is None or not len(lon):
        return out
    pts = shapely.points(lon, lat)
    a, b = shapely.STRtree([_poly(p["r"]) for p in land["f"]]).query(pts, predicate="intersects")
    for i, j in zip(a, b):
        p = land["f"][j]
        out[i] = "military" if p.get("x") else "closed" if p.get("a") == "XA" else ("public", "public", "tribal", "private" if p.get("n") is not None or p.get("o") is not None else "unlisted")[p["c"]]
    land = _read(f"{folder}/parcels_data.js")
    if land is not None:
        a, b = shapely.STRtree([_poly(f[0]) for f in land["f"]]).query(pts, predicate="intersects")
        for i, j in zip(a, b):
            f = land["f"][j]
            out[i] = {1: "public", 2: "military", 3: "tribal"}[f[6]] if len(f) > 6 else "private"            # publicowner.kind()
    return out


WHAT = {"access": "Public access", "trailhead": "Public trailhead", "parking": "Public parking"}
AROUND = {"private": "The land around it is private: ask the owner before you cross it.", "unlisted": "The land around it is on no public list: take it as private unless signs say otherwise.", "tribal": "It lies on tribal land: the tribe's rules apply.",
          "military": "The land around it is a base's: closed unless the base says otherwise, so keep to the site.",
          "closed": "The land around it is listed as closed to the public: keep to the site."}


THE = re.compile(r"(?i)^(?:city|town|village|borough|county of|port|army|forest|national|bureau|tennessee|virginia dep|north carolina dep|west virginia (?:div|con)|nc |port of)|\b(?:department|division|commission|authority|corps|district)\b")


def the(n):
    n = re.sub(r"^The (?=[A-Z])", "the ", n)
    return n if n.startswith("the ") or not THE.search(n) else "the " + n


def whose(src, kind, w, land):
    """The card's line on whose site it is and the land around it, or None (OpenStreetMap's points, and where nothing is known)."""
    s, name = src0(src), WHO.get(src0(src))
    if w.get("made"):
        return ("No built access here: a point Virginia's inventory of 2021 put on a stretch " + ("the state stocks with trout" if w["made"] == "stocked" else "listed for fishing") + "."
                + (" The land here is private: fish only where signs open the bank, or ask the owner." if land == "private" else
                   " The land here is on no public list: fish only where signs open the bank." if land == "unlisted" else ""))
    if name is None:
        return None
    around, own, body = AROUND.get(land, ""), w.get("own") or ("agency" if s in OWN else None), w.get("body")
    if w.get("k") in NO_WAY:
        head = f"A site of {name}." if own == "agency" else f"A site of {the(body)}." if own == "public" and body else ""
        return f"{head} {around}".strip() or None
    what = WHAT[kind]
    if own == "agency" and s not in LIST:
        head = f"{what} of {name}: open to the public at the site."
    elif own == "private":
        head = f"{what} on {the(body) + chr(39) + ('' if body.endswith('s') else 's') + ' land' if body else 'private land'}, on {name}{chr(39)}{'' if name.endswith('s') else 's'} list: keep to the site" + (", and expect a charge." if not body and w.get("fee") != "no" else ".")
    elif own == "public" and body and body.lower() not in name.lower():
        head = f"{what} of {the(body)}, on {name}{chr(39)}{'' if name.endswith('s') else 's'} list: open to the public at the site."
    elif s in LIST:
        head = LIST[s]
    else:
        head = f"{what} listed by {name}: open to the public at the site."
    return f"{head} {around}".strip()


def _one(pk, w, cores):
    """Which points are one place: [the number each goes to] (its own where it stays)."""
    pts, n, to = pk.geometry.values, len(pk), list(range(len(pk)))
    kinds, srcs, ty = pk.kind.tolist(), [src0(s) for s in pk.source], [x.get("_t") for x in w]

    def rank(i):          # which of two stays: an access point with a kind of its own, then the trailhead, a bare "walk-in access", parking; an agency's before a list's; the closed one
        k = KINDS.index(kinds[i]) if not (kinds[i] == "access" and (ty[i] in (None, "walk-in access", "stocked stretch") and srcs[i] in LIST)) else 1.5
        # (02e_access.py calls a Forest Service boating site a hand launch where its name says no ramp: the state's list, which says which, goes before it)
        return (k, srcs[i] == "OSM", srcs[i] in LIST, not w[i].get("k"), kinds[i] == "access" and ty[i] in (None, "walk-in access"), srcs[i] == "USFS" and ty[i] == "hand launch", i)
    a, b = shapely.STRtree(pts).query(pts, predicate="dwithin", distance=FAR_M)
    for i, j in sorted((i, j) for i, j in zip(a, b) if i < j):
        if not cores[i] or cores[i] != cores[j] or cores[i].isdigit():
            continue
        d, both = shapely.distance(pts[i], pts[j]), kinds[i] == kinds[j]
        if ty[i] != ty[j] and "fishing pier" in (ty[i], ty[j]) and d > SAME_M and kinds[i] == kinds[j]:
            continue                                          # a park's pier and its ramp are two places
        if "stocked stretch" in (ty[i], ty[j]) and not both:
            continue
        near = SITE_M if both and kinds[i] == "access" and srcs[i] != srcs[j] else ONE_M if "parking" in (kinds[i], kinds[j]) or both else SAME_M
        if both and kinds[i] == "access" and not set(str(pk.source.iloc[i]).split(", ")) & set(str(pk.source.iloc[j]).split(", ")) and "fishing pier" not in (ty[i], ty[j]) \
                and "stocked stretch" not in (ty[i], ty[j]) and (ty[i] in BOAT and ty[j] in BOAT or not STILL.search(f"{pk['name'].iloc[i]} {pk['name'].iloc[j]}")):
            near = FAR_M          # (a lake's ramp and its bank are two places)
        if d > near:
            continue
        ri, rj = i, j
        while to[ri] != ri:
            ri = to[ri]
        while to[rj] != rj:
            rj = to[rj]
        if ri != rj:
            lo, hi = sorted((ri, rj), key=rank)
            to[hi] = lo
    for i in range(n):
        while to[i] != to[to[i]]:
            to[i] = to[to[i]]
    return to


def beside(pk, w, said, crs):
    """A mark with no warning of its own within ONE_M of a site its agency calls closed, under another name: it may be open, so it says what is
    closed beside it, and keeps its directions. Returns how many."""
    shut = [(x["name"], (x["lon"], x["lat"]), {**x["w"], "s": by(x["src"]), "d": when(x.get("d") or said["read"])}) for x in (said or {}).get("sites") or []
            if x["w"].get("k") in NO_WAY and "drop" not in x["w"] and isinstance(x["name"], str)]
    shut += [(n, (p.x, p.y), x) for n, p, x in zip(pk["name"], pk.geometry, w) if x.get("k") in NO_WAY and isinstance(n, str)]
    if not shut:
        return 0
    pts, n = pk.geometry.to_crs(crs).values, 0
    at = gpd.GeoSeries(gpd.points_from_xy([a[0] for _, a, _ in shut], [a[1] for _, a, _ in shut]), crs=4326).to_crs(crs).values
    for i, j in zip(*shapely.STRtree(at).query_nearest(pts, max_distance=ONE_M, all_matches=False)):
        name, _, x = shut[j]
        if not w[i].get("k"):
            name = name.title() if name.isupper() else name
            w[i].update(k="care", t=f"{name}, {max(10, round(shapely.distance(pts[i], at[j]) / 0.3048, -1)):.0f} ft from here, is closed.", s=x.get("s"), u=x.get("u"), d=x.get("d"))
            n += 1
    print(f"places: {n} beside a closed one of another name say so")
    return n


def clean(pk, said, crs, folder=None, rules=None):
    """The points ready for the map, their crs 4326: each with name, kind, atype, `w` (its words: accesswords), `own_line`, `park` ([lat, lon] of
    its lot where that stands apart). Prints what it did."""
    pk = pk.copy().reset_index(drop=True)
    for c in ("status", "atype", "water", "fee"):
        if c not in pk:
            pk[c] = None
    g = gpd.GeoDataFrame(pk[["name", "source", "kind"]].copy(), geometry=pk.geometry.to_crs(crs).values, crs=crs)
    w = join(g, said, crs, rules)
    for i, r in enumerate(pk.itertuples()):
        n, more = tidy(r.name)
        pk.at[i, "name"] = n
        st = _status(r.status, str(r.source), r.kind)
        if st.get("k"):
            st = {**st, "s": by(r.source), "u": r.url if isinstance(r.url, str) else None}
        fee, permit = _fee(r.fee)
        more = {**({} if w[i].get("k") else st), **{k: v for k, v in (("fee", fee), ("permit", permit)) if v}, **more}
        if more.get("k") and not more.get("s"):
            more.update(s=by(r.source), u=r.url if isinstance(r.url, str) else None)
        w[i] = merge(w[i], more)
        if w[i].get("k") and not w[i].get("u") and isinstance(r.url, str):
            w[i]["u"] = r.url
        w[i]["_t"] = kind_of(n, r.atype, w[i]) if r.kind == "access" else None
    staff = [bool(STAFF.search(f"{n} {f}") if not re.search(r"(?i)visitor", str(n)) else False) and k == "parking" or bool(re.search(r"(?i)\bemployee\b", str(n))) for n, f, k in zip(pk["name"], pk.fee, pk.kind)]
    gone = np.array([("drop" in x) or s for x, s in zip(w, staff)], bool)
    print(f"places: {sum('drop' in x for x in w)} that a list only plans or that aren't built left out, {sum(staff)} lots for staff, students or residents")
    keep = np.flatnonzero(~gone)
    pk, w = pk.iloc[keep].reset_index(drop=True), [w[i] for i in keep]
    g = g.iloc[keep].reset_index(drop=True)
    to = _one(g, w, [core(n) for n in pk["name"]])
    pk["park"] = pd.Series([None] * len(pk), dtype=object)
    for i, j in enumerate(to):
        if i == j:
            continue
        w[j] = {**merge(w[j], {k: v for k, v in w[i].items() if k not in ("own", "body", "made")}), "_t": w[j]["_t"]}
        if pk.kind[i] == "parking" or bool(pk.parking[i]):
            pk.at[j, "parking"] = True
            p, q = pk.geometry[i], g.geometry[i].distance(g.geometry[j])
            if pk.kind[i] == "parking" and pk.kind[j] != "parking" and q > 60:
                pk.at[j, "park"] = [round(p.y, 5), round(p.x, 5)]
        for c in ("water", "url", "note", "capacity"):
            if not isinstance(pk.at[j, c], str) and isinstance(pk.at[i, c], str):
                pk.at[j, c] = pk.at[i, c]
        ss = [s for s in str(pk.at[i, "source"]).split(", ") if s not in str(pk.at[j, "source"]).split(", ")]
        if ss:
            pk.at[j, "source"] = ", ".join([str(pk.at[j, "source"]), *ss])
    stay = np.array([i == j for i, j in enumerate(to)], bool)
    print(f"places: {int((~stay).sum())} marks were another mark's place ({pd.Series([f'{pk.kind[i]} on {pk.kind[j]}' for i, j in enumerate(to) if i != j], dtype=object).value_counts().to_dict()})")
    pk, w = pk[stay].reset_index(drop=True), [x for x, s in zip(w, stay) if s]
    # a Forest Service boating site that no other list names a kind for: 02e_access.py's hand launch is a guess, so its card says boat launch
    pk["atype"] = [t if t != "hand launch" or src0(s) != "USFS" or HAND.search(str(n)) else "boat ramp" if re.search(r"(?i)ramp\b", str(n)) else "boat launch"
                   for t, s, n in zip([x.pop("_t") for x in w], pk.source, pk["name"])]
    land = ground(folder, pk.geometry.x.values, pk.geometry.y.values) if folder else [None] * len(pk)
    for x in w:                                               # a closed place's season says nothing; hours that only repeat it neither
        if x.get("k") in NO_WAY:
            for c in ("season", "hours", "fee"):
                x.pop(c, None)
        if x.get("season") and x.get("hours") and (x["season"][-20:].lower() in x["hours"].lower() or x["hours"][-20:].lower() in x["season"].lower()):
            del x["hours"]
    beside(pk, w, said, crs)
    pk["land"], pk["w"] = pd.Series(land, dtype=object), pd.Series(w, dtype=object)
    pk["own_line"] = pd.Series([whose(s, k, x, l) for s, k, x, l in zip(pk.source, pk.kind, w, land)], dtype=object)
    k = pd.Series([x.get("k") for x in w], dtype=object)
    print(f"places: {len(pk)} marks, {int((k == 'in').sum())} closed, {int((k == 'ask').sum())} not for everyone, {int((k == 'care').sum())} with a warning, {sum('season' in x for x in w)} with a season, "
          f"{sum(x.get('fee') not in (None, 'no') for x in w)} with a fee, {sum('permit' in x for x in w)} with a permit; {sum(o is not None and l in ('private', 'unlisted') and x.get('k') != 'in' for o, l, x in zip(pk.own_line, land, w))} official ones on private land say whose they are")
    return pk


def closed(pk, said, crs, rules=None):
    """Which of 02e_access.py's points nobody may use today, for the route starts (08_hike.py): [bool]. Not the ones closed for a season alone:
    the times are a summer's, and a winter's closure cuts no road there either (07_road_closures.py)."""
    if not len(pk):
        return np.zeros(0, bool)
    g = gpd.GeoDataFrame(pk[["name", "source", "kind"]].reset_index(drop=True), geometry=pk.geometry.to_crs(crs).values, crs=crs)
    w = join(g, said, crs, rules)
    st = pk["status"] if "status" in pk else [None] * len(pk)
    w = [x if x.get("k") else _status(s, str(r), k) for x, s, r, k in zip(w, st, pk.source, pk.kind)]
    return np.array([x.get("k") in NO_WAY and not re.search(r"(?i)\bseason|water levels?\b", x.get("t") or "") and not over_by_july(x.get("z")) for x in w], bool)


def over_by_july(z, today=None):
    """A closure whose last day comes before the next mid-July (07_road_closures.py's rule for roads: the times are a summer's)."""
    d = today or datetime.date.today()
    return bool(z) and str(z)[:10] < datetime.date(d.year + (d > datetime.date(d.year, 7, 15)), 7, 15).isoformat()


def rule(w):
    """A place's rule as LBL's table holds it, or None."""
    if not w.get("k"):
        return None
    return {"t": w["t"], "s": w.get("s") or "", "u": w.get("u"), "d": w.get("d"), "k": w["k"], **({"z": w["z"]} if w.get("z") else {})}


def features(pk, lbl):
    """The parking layer (GeoJSON) and its rules in lbl["place_rules"]. k n u no cap p src t w as before; ru the rule's place in that table (st
    "closed" where nobody may go in: the grey mark), ow whose site it is, se the season, hr the hours, fee, pm a permit, pl its parking lot."""
    said, out = lbl.setdefault("place_rules", []), []
    for r in pk.itertuples():
        w, ru = r.w, rule(r.w)
        if ru is not None and ru not in said:
            said.append(ru)
        note = r.note if isinstance(r.note, str) and not (ru and ru["k"] == "in" and r.note.upper() == r.note) else None          # (the source's code for why it is closed)
        q = {"k": r.kind, "n": r.name if isinstance(r.name, str) else None, "u": r.url if isinstance(r.url, str) else None, "no": note, "fee": w.get("fee"), "cap": re.sub(r"\.0$", "", str(r.capacity)) if r.capacity is not None and r.capacity == r.capacity else None,
             "p": int(bool(r.parking)) if r.parking == r.parking and r.parking is not None else 0, "src": r.source, "st": "closed" if ru and ru["k"] in NO_WAY else None, "t": r.atype, "w": r.water if isinstance(r.water, str) else None,
             "ru": None if ru is None else said.index(ru), "ow": r.own_line, "se": w.get("season"), "hr": w.get("hours"), "pm": w.get("permit"), "pl": r.park}
        out.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(r.geometry.x, 6), round(r.geometry.y, 6)]}, "properties": {k: v for k, v in q.items() if v is not None and v == v or k == "k"}})          # (v == v: no NaN, which a column with gaps gives)
    return {"type": "FeatureCollection", "features": out}


def shut_list(pk, lbl):
    """The closed places as the page looks them up: [[lat, lon, name, the rule's place in lbl["place_rules"], the kind of place]]."""
    said, out = lbl.setdefault("place_rules", []), []
    for r in pk.itertuples():
        ru = rule(r.w)
        if ru is None or ru["k"] not in NO_WAY:
            continue
        if ru not in said:
            said.append(ru)
        out.append([round(r.geometry.y, 5), round(r.geometry.x, 5), r.name if isinstance(r.name, str) else f"the {r.kind} there", said.index(ru), r.kind[0]])
    return out


def shut_starts(lbl, ll, crs, land):
    """The starts [(lat, lon)] that lie in closed land, as rows of shut_list(): the page gives no directions to them."""
    said, out = lbl.setdefault("place_rules", []), []
    ll = sorted(set(ll))
    for (la, lo), x in zip(ll, land(gpd.GeoSeries(gpd.points_from_xy([b for _, b in ll], [a for a, _ in ll]), crs=4326).to_crs(crs).values) if ll else []):
        if x:
            ru = {k: v for k, v in dict(t=x["t"] + ("" if x["t"].endswith(".") else "."), s=x["s"], u=x.get("u"), k="in").items() if v}
            if ru not in said:
                said.append(ru)
            out.append([round(la, 5), round(lo, 5), "This road", said.index(ru), "t"])
    return out


def closed_near(pk, lon, lat, crs, within=START_M):
    """For each point (a start of the way in): the closed place it stands at, as "Penland is closed", or None."""
    shut = pk[[x.get("k") in NO_WAY for x in pk.w]]
    out = [None] * len(lon)
    if not len(shut) or not len(lon):
        return out
    s = shut.geometry.to_crs(crs).values
    lon, lat = np.asarray(lon, float), np.asarray(lat, float)
    ok = np.flatnonzero(np.isfinite(lon) & np.isfinite(lat))
    p = gpd.GeoSeries(gpd.points_from_xy(lon[ok], lat[ok]), crs=4326).to_crs(crs).values
    (i, j), d = shapely.STRtree(s).query_nearest(p, max_distance=within, return_distance=True, all_matches=False)
    for a, b in zip(i, j):
        r = shut.iloc[b]
        out[ok[a]] = f"{r['name'] if isinstance(r['name'], str) else 'the ' + r.kind + ' there'} is closed"
    return out


# ---- closures of an area: a forest's or park's orders (07_road_closures.py's closure_orders.gpkg), the fire closures (02d_trails.py) ----
_LIMIT = re.compile(r"(?i)\bfood\b|\bhay\b|\bpallets?\b|\bcamping\b|\bstay limit\b|\boccupancy\b|\bbear trapping\b|\bgrazing\b|\bcampfires?\b|\bfire restriction|\bshooting\b|\bfireworks\b")      # rules on what one may do there, not on going there


def _md(d):
    return f"{d:%b} {d.day}"


def orders(crs, closure_areas=None, frame=None, day=None, today=None):
    """[(rule, outline in crs)] of the orders that keep people or cars out of an area, for the cards of what lies in it and for the layer of
    restricted land. A closure for a time has `z`, the day it ends; one that comes back each winter also `y`, its first and last day
    (["12-15", "03-30"]): the page says it is closed now only while it is (map_places.js). The rest of a forest's orders (food storage, hay,
    pallets, camping: 6 MB of the 7 Jackson's page loaded at its start, which no page ever drew) are no closure and stay out of the page."""
    import placerules
    out = placerules.outlines(crs, closure_areas, None, None, areas="") if closure_areas else []
    today = today or datetime.date.today()
    if frame is None or not len(frame):
        return out
    v = lambda r, c: (lambda x: x.strip() if isinstance(x, str) else "")(getattr(r, c, ""))
    at = lambda x: datetime.date.fromisoformat(x[:10]) if re.match(r"\d{4}-\d\d-\d\d", x) else None
    for i, r in enumerate(frame.to_crs(crs).itertuples()):
        what, a, b = f"{v(r, 'name')} {v(r, 'reason')}", at(v(r, "start")), at(v(r, "end"))
        if (b or datetime.date.max) < today:
            continue
        got = placerules.outlines(crs, None, frame.iloc[[i]], day, areas="")
        if got:
            out += [({**q, **({"z": b.isoformat()} if b else {})}, g) for q, g in got]
            continue
        if _LIMIT.search(what) or not re.search(r"(?i)\bwinter\b|\bfeedground\b", what) or not (a and b):
            continue
        part = [x.strip() for x in v(r, "reason").split("\u00b7")]
        who, no = (part[0] if part and re.search(r"(?i)forest|park|office", part[0]) else v(r, "source")), next((x for x in part if re.fullmatch(r"[\d-]{5,}[a-z]?(?:-\d+)*", x)), "")
        span, name = f"from {_md(a)} to {_md(b)}", "Elk feedground" if re.search(r"(?i)feedground", what) else "Winter range"
        if re.search(r"(?i)motor vehicle|motorized", f"{v(r, 'kind')} {what}"):
            k, t = "care", f"{name}: no motor vehicles {span}."
        elif re.search(r"(?i)\b(?:going into|being upon|entering|entry)\b[^.]*\bproh", what):
            k, t = "in", f"{name}: closed to everyone {span}, except on the routes the forest names."
        else:
            k, t = "care", f"{name}: travel is restricted {span}. Read the order before you go."
        out.append(({"t": t, "s": f"{who}{', order ' + no if no else ''}", "u": v(r, "link") or None, "d": when(day), "k": k, "y": [a.strftime("%m-%d"), b.strftime("%m-%d")], "z": b.isoformat()}, shapely.make_valid(r.geometry)))
    return out


def within(geoms, areas, share=0.5):
    """Which of the areas each shape (metres) lies in, as "0,3" or None: a point, the middle of a lake, half of a creek's reach or more."""
    geoms = np.asarray(geoms, dtype=object)
    out = [[] for _ in geoms]
    if not len(geoms):
        return []
    line = np.isin(shapely.get_type_id(geoms), [1, 5])
    p = np.where(line, geoms, shapely.point_on_surface(geoms))
    tree, L_ = shapely.STRtree(p), shapely.length(geoms)
    for n, (_, a) in enumerate(areas):
        shapely.prepare(a)
        i = tree.query(a, predicate="intersects")
        if len(i):
            ok = ~line[i]
            q = i[~ok]
            if len(q):
                ok[~ok] = shapely.length(shapely.intersection(geoms[q], a)) >= share * L_[q]
            for j in i[ok]:
                out[j].append(n)
    return [",".join(map(str, x)) or None for x in out]


def on_land(folder, rows, crs):
    """[(row, outline in crs)] of the rows of accesswords.table() tied to a piece of land by its name, from the land layer (land_data.js)."""
    rows, land = [x for x in rows if x.get("land") and x.get("kind") != "land"], _read(f"{folder}/land_data.js") if rows else None
    if not land:
        return []
    named = [(accesswords.holding(land, p), p) for p in land["f"] if not p.get("x")]
    out = []
    for x in rows:
        g = [_poly(p["r"]) for n, p in named if any(n) and accesswords.of_land(*n, [x])]
        if g:
            out.append((x, shapely.make_valid(gpd.GeoSeries([shapely.union_all(g)], crs=4326).to_crs(crs).iloc[0])))
    return out


def land_permits(pk, lands, crs, states=None):
    """The permits that land asks of everyone (kind permit), on the cards of the places in it, where the agency's own record of the place names none;
    returns how many. states(points in crs): the state of each, asked for a row that holds in one state (troutkinds.state_at)."""
    pts, got = pk.geometry.to_crs(crs).values, {}
    for x, g in lands:
        i = np.flatnonzero(shapely.intersects(g, pts)) if x["kind"] == "permit" else ()
        if len(i) and x.get("state"):
            i = i[np.asarray((states or _states)(gpd.GeoSeries(pts[i], crs=crs))) == x["state"]]
        for k in i:
            got.setdefault(k, []).append(x["w"]["permit"])
    n = 0
    for k, w_ in got.items():
        w = pk.w.iloc[k]
        if w.get("k") not in NO_WAY and not w.get("permit"):
            pk.at[pk.index[k], "w"] = {**w, "permit": " ".join(t if t.endswith(".") or len(w_) == 1 else t + "." for t in w_)}
            n += 1
    return n


def _states(pts):
    import troutkinds
    return troutkinds.state_at(pts)


def on_creeks(names, geoms, rows, crs):
    """[(rule, reaches it is said on)]: the rows of accesswords.table() that name a creek, on the reaches of that name around their point."""
    out, geoms = [], np.asarray(geoms, dtype=object)
    for x in rows:
        if not x.get("creek") or x["lat"] is None or not len(geoms):
            continue
        p = gpd.GeoSeries(gpd.points_from_xy([x["lon"]], [x["lat"]]), crs=4326).to_crs(crs).iloc[0]
        i = np.flatnonzero(np.array([isinstance(n, str) and n.lower() == x["creek"].lower() for n in names]) & (shapely.distance(geoms, p) <= x["near"]))
        if len(i):
            out.append((rule({**x["w"], "d": when(x["w"].get("d"))}), i))
    return out


# ---- the way in: where a route starts (06_map.py's reaches and drops: th_lat, th_lon, th_road, th_closed) ----
def shut_land(pts, areas, ways, near_m=30):
    """The closed area (closedwaters.areas) each point lies in, or None: a city's drinking water, military land. Not on a public road or trail
    that runs through it (closedwaters.ways), which stays open."""
    import closedwaters
    pts = np.asarray(pts, dtype=object)
    got = closedwaters.inside(pts, areas) if len(pts) else []
    i = [k for k, x in enumerate(got) if x]
    if i and ways is not None and len(ways):
        w = np.asarray(ways, dtype=object)
        near = set(shapely.STRtree(w).query(pts[i], predicate="dwithin", distance=near_m)[0].tolist())
        for n, k in enumerate(i):
            if n in near:
                got[k] = None
    return got


def in_shut_land(pk, crs, land):
    """The places inside such an area say so and give no directions; an agency's own site on land only PAD-US lists as closed says both. Returns
    how many. land(points in crs) -> its row or None each (shut_land)."""
    n = 0
    for i, x in enumerate(land(pk.geometry.to_crs(crs).values)):
        w = pk.w.iloc[i]
        if not x or w.get("k") in NO_WAY:
            continue
        ours = "place" in x or src0(pk.source.iloc[i]) not in WHO          # (a row of data/closed_waters.geojson: the owner's own rule)
        pk.at[pk.index[i], "w"] = {**{k: v for k, v in w.items() if not (ours and k in ("season", "hours", "fee"))}, "k": "in" if ours else "care", "t": x["t"] + ("" if x["t"].endswith(".") else "."), "s": x["s"], "u": x.get("u"), "d": None}
        pk.at[pk.index[i], "own_line"] = None if ours else pk.own_line.iloc[i]
        n += 1
    return n


def starts(d, places, crs, roads=None, gates=None, land=None):
    """What a start says besides: th_closed gains the closed place it stands at, the closed land it lies in and an agency's seasonal gate on
    its road; th_near a named road near a start on a road without a name. Returns (starts at a closed place, starts at such a gate, starts
    named so, starts in closed land), in rows."""
    if "th_lat" not in d or not len(d):
        return 0, 0, 0, 0
    if "th_closed" not in d:
        d["th_closed"] = None
    at = d[["th_lat", "th_lon"]].round(5).apply(tuple, axis=1)
    one = pd.Series(at[d.th_lat.notna()].unique(), dtype=object)
    lat, lon = np.array([x[0] for x in one], float), np.array([x[1] for x in one], float)
    say = closed_near(places, lon, lat, crs) if places is not None else [None] * len(one)
    pts = gpd.GeoSeries(gpd.points_from_xy(lon, lat), crs=4326).to_crs(crs).values if len(one) else np.array([], dtype=object)
    gate = [None] * len(one)
    if gates is not None and len(gates) and len(one):
        g = gates.to_crs(crs)
        for i, j in zip(*shapely.STRtree(g.geometry.values).query(pts, predicate="dwithin", distance=20)):
            r = g.iloc[j]
            road, said = (r["road"] if isinstance(r["road"], str) and r["road"] else "its road"), re.match(r"(?i)seasonal closure (.*?\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b[^(:]*)", str(r.get("reason") or ""))
            gate[i] = gate[i] or (f"{road} is closed {re.sub(r' ?- ?', ' to ', said[1].strip())} ({r['source']})" if said else f"{road} has a gate that is open only part of the year ({r['source']})")
    near = [None] * len(one)
    if roads is not None and len(roads) and len(one):
        q = roads[roads["name"].notna()].to_crs(crs)
        (i, j) = shapely.STRtree(q.geometry.values).query_nearest(pts, max_distance=1609, all_matches=False)
        for a, b in zip(i, j):
            near[a] = q["name"].iloc[b]
    shut = [x and f"its start is {x['t'][0].lower()}{x['t'][1:]}" for x in land(pts)] if land is not None and len(one) else [None] * len(one)
    m = {k: v for k, *v in zip(one, say, gate, near, shut)}
    got = [m.get(k, (None,) * 4) for k in at]
    for n in (0, 3, 1):
        new = pd.Series([x[n] for x in got], index=d.index, dtype=object)
        old_ = [o if isinstance(o, str) and o else None for o in d.th_closed]
        d["th_closed"] = pd.Series([f"{o} \u00b7 {x}" if o and x else x or o for o, x in zip(old_, new)], index=d.index, dtype=object)
    d["th_near"] = pd.Series([x[2] for x in got], index=d.index, dtype=object).where(~d.th_road.map(lambda x: isinstance(x, str)) & d.th_lat.notna(), None)
    return sum(x[0] is not None for x in got), sum(x[1] is not None for x in got), int(d.th_near.notna().sum()), sum(x[3] is not None for x in got)
