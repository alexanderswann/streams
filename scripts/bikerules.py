"""Where bikes may go: one label per way of the trail layer (02d_trails.py), from what the land's owner, the agencies' records and OpenStreetMap say, with the
reason, what is said against it, and the months. First rule that fits (decide()):

  closed      land closed to everybody (closedwaters.py: a city's drinking water, military land), but on a trail an agency keeps through it, which is never "open"
  no          a federal wilderness; the Pacific Crest, the Appalachian and Vermont's Long Trail; closed or private; OpenStreetMap's bicycle=no; the Forest
              Service's order; the park's own record or list
  yes         a park's own list or record; a rail trail, bike path or signed bike route, also where a hiking route or its record shares it; the Forest Service's
              or a state's record of bikes; OpenStreetMap's bicycle=yes, except on a national park's or a blue-blazed trail (their owner's rule goes first)
  likely      a fire road nobody has a rule for (bikes are usually allowed there); a forest trail with no order against bikes; a state's forests that are open
              unless posted
  unlikely    a state's record that lists walkers only where the land is otherwise open; state park singletrack; a state's game land off its posted routes
  unknown     nobody says

Words are for the card: why (the reason), odds (which source says the opposite), when (the months: "Bikes May 1 to October 31"), ebike. The rules that a park or
a state publishes on a page are rows of data/bike_rules.csv, each with its page and the day it was read."""
import csv, os, re
import numpy as np, pandas as pd, shapely

RULES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "bike_rules.csv")
FIRE_ROAD = "likely"         # a fire road nobody has a bike rule for: "likely" (a rule of thumb, 2026-12-30) or "yes" (as before). The approach times ride both
JULY = 196                   # July 15, the season the map's times are for (day of a leap year, from 0)
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
DAYS = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
OK = {"yes", "designated", "permissive"}
NOT = {"no", "dismount", "private"}
FS, NPS = "the Forest Service", "the park"
THUMB = "no bike rule found; usually allowed on fire roads"


# ---- the three long trails closed to bikes from end to end ----
# another trail that only leads to one, by its name ("DONNER PCT ACCESS", "PCT/THREE LAKES TIE", "Aldrich-PCT Bypass Trail", "Old AT")
NO_CARS = ["no", "private", "permit", "forestry", "agricultural", "agricultural;forestry", "emergency", "official"]     # OpenStreetMap's motor_vehicle
BESIDE = r"(?i)\b(?:access|tie|bypass|spur|connector|connection|approach|old|to the|trail to|parking|loop trail)\b"
LONG = {"Pacific Crest Trail: no bikes": r"(?i:\bPacific Crest\b)|(?<![A-Za-z])PCT(?![A-Za-z])",
        # ANST: the Forest Service's "ANST - APPALACHIAN RD" (Appalachian National Scenic Trail, Appalachian Ranger District)
        "Appalachian Trail: no bikes": r"(?i:\bAppalachian (?:National Scenic )?Trail\b)|^ANST\b|^A\.?T\.?$",
        # Vermont's; not New Jersey's "NJ State Long Trail" (the D&R Canal towpath) or a "Long Trail Road"
        "Long Trail: foot travel only": r"(?i)^(?:the )?long trail(?: \(.*\)| ?- .*| (?:north|south))?$"}


def is_long(text, rx):
    return isinstance(text, str) and bool(re.search(rx, text)) and not re.search(BESIDE, text)


# ---- the Forest Service's months ----
def days(s):
    """"05/01-10/31,12/01-04/14" as the days of a leap year (a mask of 366), or None where it says nothing ("N/A", blank)."""
    out = np.zeros(366, bool)
    day = lambda m, d: sum(DAYS[:int(m) - 1]) + min(int(d), DAYS[int(m) - 1]) - 1
    for a, b, c, d in re.findall(r"(\d\d)/(\d\d)\s*-\s*(\d\d)/(\d\d)", s if isinstance(s, str) else ""):
        if not (1 <= int(a) <= 12 and 1 <= int(c) <= 12 and int(b) and int(d)):
            continue
        i, j = day(a, b), day(c, d)
        out[i:j + 1] = True if i <= j else out[i:j + 1]
        if i > j:                                # over the new year
            out[i:], out[:j + 1] = True, True
    return out if out.sum() >= 14 else None              # ("01/01-01/02" stands on 117 miles of e-bike records: a blank filled in, no season)


def all_year(m):
    return m is not None and int(m.sum()) >= 330          # ("01/01-12/30", "01/31-12/31")


def span(m):
    """A mask of days in words: "May 1 to October 31", "January 1 to September 14 and November 16 to December 31"; "" for all year."""
    if m is None or all_year(m) or not m.any():
        return ""
    say = lambda i: next(f"{MONTHS[k]} {i - sum(DAYS[:k]) + 1}" for k in range(11, -1, -1) if i >= sum(DAYS[:k]))
    first = np.flatnonzero(m & ~np.roll(m, 1))
    out = []
    for i in first:
        n = next((k for k in range(1, 367) if not m[(i + k) % 366]), 366)
        out.append(f"{say(i)} to {say((i + n - 1) % 366)}")
    return " and ".join(out)


def _either(*masks):
    got = [m for m in masks if m is not None]
    return np.logical_or.reduce(got) if got else None


def forest(r):
    """One Forest Service trail record (EDW TrailNFSPublish) in our words: dict(bike: "Y" yes, "N" no in July, "L" its uses listed without bikes, "" nothing;
    why; when; ebike; winter: what it is in winter, for a record of a snow trail; kept only as far as it says something)."""
    g = lambda k: (r.get(k) if isinstance(r.get(k), str) else "").strip()
    if g("trail_type") == "SNOW":
        for k, w in (("snowmobile_managed", "snowmobile trail"), ("xcountry_ski_managed", "ski trail"), ("snowshoe_managed", "snowshoe trail")):
            if days(g(k)) is not None:
                return dict(bike="", why="", when="", ebike="", winter=w)
        return dict(bike="", why="", when="", ebike="", winter="snow trail")
    if g("trail_type") == "WATER":
        return dict(bike="", why="", when="", ebike="", winter="")
    uses = g("allowed_terra_use")
    may = _either(days(g("bicycle_managed")), days(g("bicycle_accpt")))
    ban = days(g("bicycle_restricted"))
    odd = g("bicycle_restricted") not in ("", "N/A") and ban is None       # an order without dates
    bike = why = when = ""
    if odd or all_year(ban):
        bike, why = "N", "Forest Service: closed to bikes by order"
    elif ban is not None and ban[JULY]:
        bike, why, when = "N", "Forest Service: closed to bikes in summer by order", f"No bikes {span(ban)}"
    elif "3" in uses or may is not None and may[JULY]:
        bike, why = "Y", "Forest Service: bikes allowed"
        when = f"Bikes {span(may)}" if span(may) else f"No bikes {span(ban)}" if ban is not None else ""
    elif may is not None:
        bike, why, when = "L", "Forest Service: bikes only part of the year", f"Bikes {span(may)}"
    elif re.search(r"[1-6]", uses):
        bike = "L"
        why = "a forest trail; the Forest Service lists " + ("walkers and horses" if "2" in uses else "walkers") + ", with no order against bikes"
        when = f"No bikes {span(ban)}" if ban is not None else ""
    return dict(bike=bike, why=why, when=when, ebike=electric(r) if bike == "Y" else "", winter="")


def electric(r):
    """The record's e-bike fields: "No e-bikes", "Class 1 e-bikes allowed", "E-bikes allowed (classes 1 to 3) July 1 to September 9", or ""."""
    got = {}
    for c in (1, 2, 3):
        yes, no = (_either(*[days(r.get(f"e_bike_class{c}_{k}")) for k in ks]) for ks in (("managed", "accpt"), ("restricted",)))
        if yes is None and no is None:
            continue
        w = span(yes) or (f"but not {span(no)}" if yes is not None and span(no) else "")
        got.setdefault(("yes", w) if yes is not None else ("no", span(no)), []).append(str(c))
    name = lambda cs: "E-bikes allowed" if len(cs) == 3 else f"Class {' and '.join(cs)} e-bikes allowed"
    out = [f"{name(cs)}{' ' + w if w else ''}" for (v, w), cs in got.items() if v == "yes"]
    for (v, w), cs in got.items():
        if v == "no":
            out.append((f"no class {' or '.join(cs)}" if out else "No e-bikes" if len(cs) == 3 else f"No class {' or '.join(cs)} e-bikes") + (f" {w}" if w else ""))
    return ", ".join(out)


# ---- the park service's records and the published lists ----
def park_use(v):
    """TRLUSE ("Hiker/Pedestrian|Bicycle") as "Y", "N" (its uses listed, bikes not among them) or "" (Unknown)."""
    v = v if isinstance(v, str) else ""
    return "Y" if re.search(r"(?i)bicycl", v) else "N" if re.search(r"(?i)hik|pedestrian|pack|saddle|horse|foot", v) else ""


def table(path=RULES):
    """data/bike_rules.csv: rows of dict(kind, where, match, bike, whole, words, ebike, when, source, url, read). match: a pattern for a trail's names, or for
    "(fire road)". bike: "Y" the trails are open; "part" as far as their old road goes; "posted" where a sign or a pavement says so (OpenStreetMap has it)."""
    with open(path, encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f)]


def lists(rows, unit, names):
    """What a park's published list says of its trails: for each way (its park's code, the names it goes by) the row that opens it, the row of a park whose list
    is whole where it isn't on it, or None. rows: table()'s of kind "park"."""
    by = {}
    for r in rows:
        if r["kind"] == "park":
            by.setdefault(r["where"], []).append(r)
    out = []
    for u, ns in zip(unit, names):
        got = None
        for r in by.get(u, ()):
            if any(isinstance(n, str) and re.search(r["match"], n) for n in ns):
                got = r
                break
        if got is None:
            got = next((dict(r, bike="N") for r in by.get(u, ()) if r["whole"] == "yes"), None)
        out.append(got)
    return out


def uses_words(uses, bike):
    """The official uses ("hikers, bikes, horses") so that they say of bikes what the label says."""
    if not isinstance(uses, str) or not uses:
        return None
    u = [x for x in uses.split(", ") if x != "bikes"]
    if bike == "yes":
        u.insert(1 if u[:1] == ["hikers"] else 0, "bikes")
    return ", ".join(u) or None


COLS = ["bike", "bike_why", "bike_odds", "bike_when", "ebike", "rule", "closed", "closed_why", "uses"]


def decide(d, rows=()):
    """The labels of the ways d (a frame; a column that is missing says nothing): name, route, kind ("trail", "fire road"), highway, bicycle, mtb, official,
    off_name, off_bike ("Y"/"N"), uses, water_trail, wild, shut (the sentence of the closed land it lies in), kept (an agency's trail through it), closed,
    closed_why, winter (what a winter trail is), fs_bike, fs_why, fs_when, fs_ebike (forest()), csp ("Y"/"N"), inv (a park's own inventory, "Y"/"N"), park (its records' or the land's park
    code, "" outside), park_rec (an official park line), park_use, park_list (lists()), blue (on a blue-blazed trail), state_open (land a state opens to
    bikes unless posted), game (a state's game land). rows: table()'s. Returns a frame of COLS."""
    n = len(d)
    blank = pd.Series([""] * n, index=d.index, dtype=object)
    s = lambda c: d[c].astype(object).where(d[c].notna(), "").astype(str) if c in d else blank
    b = lambda c: d[c].fillna(False).astype(bool) if c in d else pd.Series(False, index=d.index)
    name, route, tag, off = s("name"), s("route"), s("bicycle"), s("off_bike")
    fire, path = s("kind").eq("fire road"), s("highway").eq("cycleway")
    osm_yes, osm_no = tag.isin(OK), tag.isin(NOT)
    drive = s("motor_vehicle")
    no_cars = drive.isin(NO_CARS) | s("access").isin(["no", "private"]) | s("gated").ne("")
    cars = drive.isin(["yes", "designated", "permissive", "destination"]) & ~no_cars
    norm = lambda x: re.sub(r"[^a-z0-9]|\btrail\b", "", x.lower())
    # a record under another name than the way's own is another trail's, that shares it (the Mid State Trail's, on the Lower Trail)
    lent = pd.Series([bool(a) and bool(c) and norm(a) != norm(c) for a, c in zip(s("own_name") if "own_name" in d else name, s("off_name"))], index=d.index)
    rail = name.str.contains(r"(?i)\brail[- ]?trail\b|\brails[- ]to[- ]|\btowpath\b|\bbike(?:way| path)\b")
    own = (path | tag.eq("designated") | rail & (osm_yes | off.eq("Y"))) & ~osm_no                     # the path's own yes
    fs, csp, inv, use = s("fs_bike"), s("csp"), s("inv"), s("park_use")
    pl = d["park_list"] if "park_list" in d else pd.Series([None] * n, index=d.index, dtype=object)
    on = pd.Series([isinstance(x, dict) and x["bike"] == "Y" for x in pl], index=d.index)
    half = lambda w: pd.Series([isinstance(x, dict) and x["bike"] == w for x in pl], index=d.index)
    onpart = half("part") & (osm_yes | path | fire) | half("posted") & (osm_yes | path)     # opened as far as its gravel goes: where the map has it so
    unlisted = pd.Series([isinstance(x, dict) and x["bike"] == "N" for x in pl], index=d.index)
    park = s("park").ne("") | b("park_rec")
    agency = s("official")

    # OpenStreetMap's "closed" or "private" gives way to an agency's record of the bikes on it (Powerline Jumps, a bikes-only trail near Jackson)
    osm_shut = b("closed") & s("closed_why").str.contains("OpenStreetMap")
    opened = osm_shut & (fs.eq("Y") | csp.eq("Y") | inv.eq("Y") | on | off.eq("Y") & ~lent) & ~osm_no
    closed = b("closed") & ~opened
    shut, kept = s("shut").ne(""), b("kept")
    R = []                                                             # (which ways, label, why)
    add = lambda c, label, why: R.append((c, label, why))
    add(b("water_trail"), "no", "a water trail")
    add(shut & ~kept, "no", "closed to everybody")
    add(s("winter").ne(""), "no", "a winter trail, over snow; no summer trail is known here")
    add(b("wild"), "no", "wilderness: no bikes")
    for why, rx in LONG.items():
        by_name = name.map(lambda x, rx=rx: is_long(x, rx))
        by_route = route.map(lambda x, rx=rx: any(is_long(y, rx) for y in x.split(", ")))
        add(by_name | by_route & ~own, "no", why)
    add(closed, "no", "closed")
    add(tag.eq("dismount"), "no", "walk your bike here")
    add(osm_no, "no", "posted no bikes")
    add(fs.eq("N"), "no", s("fs_why"))
    add(on | onpart, "yes", "on the park's list of bike routes")
    add(csp.eq("N") & ~path, "no", "State Parks: no bikes")
    add(inv.eq("N") & ~path, "no", "NPS: hikers / horses only")
    add(use.eq("N") & park & ~path & ~inv.eq("Y") & ~fs.eq("Y"), "no", "the park lists it for " + s("uses_park").where(s("uses_park").ne(""), "walkers") + " only")
    add(off.eq("N") & ~path & ~(own & (lent | rail)), "no", "agency: no bikes")
    add(b("blue") & ~off.eq("Y") & ~path & ~tag.eq("designated") & ~rail & ~(fire & (off.eq("L") | b("state_open"))), "no", "a blue-blazed trail: walkers only, except where it shares a wider trail")
    add(path, "yes", "bike path")
    add(fs.eq("Y"), "yes", "Forest Service: bikes allowed")
    add(csp.eq("Y"), "yes", "State Parks: bikes allowed")
    add(inv.eq("Y"), "yes", "NPS: multi-use trail")
    add(use.eq("Y") & park, "yes", "the park lists it for bikes")
    add(park & fire & cars, "yes", "a park road open to cars")
    add(unlisted & (~fire | no_cars), "no", "not on the park's list of bike routes")          # (an old road nobody says is closed to cars: the last rule for parks)
    add(park & ~fire, "no", "National Park Service trail: no bikes unless posted")
    add(park, "unlikely", "National Park Service land: bikes only on roads open to cars and where posted")
    add(osm_yes, "yes", "open to bikes")
    add(off.eq("Y"), "yes", "agency: open to bikes")
    add(b("game") & ~fire, "unlikely", "state game land: bikes only on its posted routes")
    add(b("game"), "likely", "a road on state game land; off its posted routes only while you fish or hunt")
    add(off.eq("L") & fire, "likely", "the state's record doesn't list bikes, but its forests are open to them unless posted")
    add(off.eq("L"), "unlikely", "the state's record lists it for walkers, not for bikes")
    add(fire, FIRE_ROAD, THUMB)
    add(fs.eq("L"), "likely", s("fs_why"))
    add(b("state_open"), "likely", "state land: open to bikes unless posted")
    add(agency.str.contains("State Park", case=False), "unlikely", "state park singletrack: bikes only where posted")
    add(agency.str.contains("Forest Service|USFS", case=False) | d["mtb"].notna() if "mtb" in d else agency.str.contains("Forest Service|USFS", case=False),
        "likely", "forest trail, no bike restriction on record")
    C = np.array([np.asarray(c, bool) for c, _, _ in R])
    first = np.where(C.any(0), C.argmax(0), len(R))
    bike = np.array([lab for _, lab, _ in R] + ["unknown"], dtype=object)[first]
    W = [np.asarray(w, dtype=object) if isinstance(w, pd.Series) else np.full(n, w, dtype=object) for _, _, w in R] + [np.full(n, "no bike information", dtype=object)]
    why = np.array([W[k][i] for i, k in enumerate(first)], dtype=object)
    # an agency's trail through closed land is never called open
    hold = np.asarray(shut & kept, bool) & np.isin(bike, ["yes", "likely"])
    why[hold] = "an agency keeps this trail, but the land around it is closed to the public: ask first"
    bike[hold] = "unlikely"

    # who says the opposite
    side = np.where(np.isin(bike, ["yes", "likely"]), "Y", np.where(np.isin(bike, ["no", "unlikely"]), "N", ""))
    law = np.isin(why, ["a water trail", "closed to everybody", "wilderness: no bikes", "closed", "a winter trail, over snow; no summer trail is known here", *LONG]) | hold
    votes = [("OpenStreetMap", np.where(osm_yes | path & ~osm_no, "Y", np.where(osm_no, "N", ""))), (FS, fs.where(fs.isin(["Y", "N"]), "").values),
             ("State Parks", csp.values), (NPS, inv.where(inv.ne(""), use.where(park, "")).values)]
    odds = []
    for i in range(n):
        o = [] if law[i] or not side[i] else [who for who, v in votes if v[i] and v[i] != side[i]]
        if not law[i] and side[i] and off.iat[i] in ("Y", "N") and off.iat[i] != side[i] and not (off.iat[i] == "N" and lent.iat[i]):
            a = whose(agency.iat[i])
            if a and a not in o:
                o.append(a)
        if opened.iat[i] and side[i] == "Y":
            odds.append("OpenStreetMap marks it closed or private")
            continue
        odds.append(f"{join(o)} say{'s' if len(o) == 1 else ''} {'no bikes' if side[i] == 'Y' else 'bikes may use it'}" if o else None)
    out = pd.DataFrame(dict(bike=bike, bike_why=why, bike_odds=odds), index=d.index)
    yes = out.bike.isin(["yes", "likely"])
    game = b("game") & yes & ~path & ~rail          # (its season is for its own posted routes; a rail trail through it has its own keeper)
    gw = next((r["when"] for r in rows if r["kind"] == "land" and r["where"] == "PA game land"), "")
    out["bike_when"] = s("fs_when").where((yes | out.bike_why.eq(s("fs_why"))) & s("fs_when").ne(""), None)
    out.loc[game & out.bike_when.isna(), "bike_when"] = gw or None
    lw = pd.Series([x["ebike"] if isinstance(x, dict) else "" for x in pl], index=d.index)
    out["ebike"] = s("fs_ebike").where(fs.eq("Y") & out.bike.eq("yes"), "").where(~(park & lw.ne("") & out.bike.eq("yes")), lw).replace("", None)
    # the published page a label rests on: its row in table()
    key = {(r["kind"], r["where"]): i for i, r in enumerate(rows)}
    rule = pd.Series(np.nan, index=d.index)
    for i, x in pl.items():
        if isinstance(x, dict) and out.bike_why[i] in ("on the park's list of bike routes", "not on the park's list of bike routes"):
            rule[i] = next(k for k, r in enumerate(rows) if r["kind"] == "park" and r["where"] == x["where"] and r["match"] == x["match"])
    for c, k in ((out.bike_why.str.startswith("a blue-blazed trail"), ("trail", "CT blue-blazed")), (game | out.bike_why.str.contains("state game land"), ("land", "PA game land")),
                 (out.bike_why.isin(["state land: open to bikes unless posted", "the state's record doesn't list bikes, but its forests are open to them unless posted"]), ("land", "CT state land")),
                 (out.bike_why.str.startswith("National Park Service"), ("land", "NPS"))):
        if k in key:
            rule[c & rule.isna()] = key[k]
    out["rule"] = rule
    out["closed"] = closed | shut & ~kept
    out["closed_why"] = s("shut").where(shut & ~kept, s("closed_why").where(closed, "")).replace("", None)
    out["uses"] = [None if c else uses_words(u, k) for u, k, c in zip(d["uses"] if "uses" in d else [None] * n, out.bike, out.closed)]
    return out[COLS]


def join(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1] if xs else ""


def whose(agency):
    """An agency in a sentence: "the state's record", "the park", "the Forest Service"; the name itself for the others."""
    a = agency or ""
    if re.search(r"(?i)forest service", a):
        return FS
    if re.search(r"(?i)national park service", a):
        return NPS
    if re.search(r"(?i)department|agency|commission|state|division|\bDNR\b|MassGIS", a) and not re.search(r"(?i)county", a):
        return "the state's trail record"
    return a and f"the record of {a}"


# ---- one trail, one label ----
STRONG = ("agency:", "Forest Service", "State Parks", "NPS", "the park", "National Park", "a blue-blazed", "the state's record", "on the park", "not on the park")


def carry(d, near=60.0):
    """A piece of a named trail that nobody speaks of takes the label of the rest of it, where the pieces that touch it (within `near`, through each other) and
    have an agency's word all agree: "likely" or "unlikely", with the reason. d: name, bike, bike_why, geometry (projected). Changes d in place; returns how
    many ways it changed."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    nm = d["name"].fillna("").str.lower().str.replace(r"[^a-z0-9 ]", " ", regex=True).str.replace(r"\btrail\b", "", regex=True).str.split().str.join(" ")
    open_ = d.bike.eq("unknown") & nm.ne("")
    want = set(nm[open_])
    pool = np.flatnonzero(nm.isin(want).to_numpy())
    if not len(pool):
        return 0
    g, k = d.geometry.values[pool], nm.to_numpy()[pool]
    a, b = shapely.STRtree(g).query(g, predicate="dwithin", distance=near)
    same = k[a] == k[b]
    comp = connected_components(coo_matrix((np.ones(same.sum()), (a[same], b[same])), shape=(len(g), len(g))), directed=False)[1]
    bike, why = d.bike.to_numpy(dtype=object)[pool].copy(), d.bike_why.to_numpy(dtype=object)[pool].copy()
    t = pd.DataFrame(dict(c=comp, b=bike, w=why))
    t["said"] = [isinstance(w, str) and w.startswith(STRONG) for w in why]
    t["side"] = t.b.map({"yes": "Y", "likely": "Y", "no": "N", "unlikely": "N"})
    said = t[t.said & t.side.notna()].groupby("c").agg(sides=("side", "nunique"), side=("side", "first"), w=("w", lambda x: x.value_counts().index[0]))
    said = said[said.sides.eq(1)]
    hit = np.flatnonzero((t.b.eq("unknown") & t.c.isin(said.index)).to_numpy())
    for i in hit:
        r = said.loc[comp[i]]
        bike[i], why[i] = ("likely" if r.side == "Y" else "unlikely"), f"as the rest of this trail ({r.w})"
    d.iloc[pool, d.columns.get_loc("bike")] = bike
    d.iloc[pool, d.columns.get_loc("bike_why")] = why
    return len(hit)
