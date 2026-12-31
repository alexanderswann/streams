"""What kind of trout a reach holds, how sure that is, how big they run, and a score for each kind an angler goes after (the user,
2026-12-29: "different scores on each stream for different species or groups of fish, like small native wild trout, brook trout, etc
... it tells you what kind of trout you are likely to find there, i want to be able to sort the streams by size of fish and likely
species"). Beside the fish score: nothing here changes it.

Evidence, wild and stocked apart (read, listed, evidence). A record says of each kind: found by a survey, found by a survey and
stocked, not found by a survey that would have said so, stocked by an agency, seen by an angler (a photo can't tell a wild trout from
a stocked one), DNA in the water; a state's list says: wild, native, or only that the fish is there. Three rules:
  - an empty record means that we hold no record, never that nobody looked, and lowers nothing;
  - a survey's silence says "not found" only of the kinds that the survey would have written down (tells);
  - a list that names several game fish (Wyoming's "brook trout, brown trout, ... snake river cutthroat" on the Snake River) says that
    each is there; it is no list of wild brook trout. The reach table's brook_water and brook_size are not read here.

How likely (likely): the chance that a survey here would find the kind, worked out from the water (temperature, size, slope, shade,
height, limestone), from what surveys found on other creeks nearby and from this creek's own records, by a model a kind and region
(data/trout_kinds.json, fitted and tested by tools/trout_kinds/ on whole river basins and on later surveys it had not seen). The words
keep a promise, or they are not used: "very likely" 9 in 10 such surveys find it, "likely" 2 in 3, "unlikely" 1 in 10 at most. Where
the tests could not show that, "not known".

Size (size): the average length of the wild fish of 4 inches and longer, in inches, with the range most creeks like it have, from
surveys that measured or weighed them; none where the test on creeks held back failed.

06_map.py calls for_map(). Its page is map_kinds.js."""
import json, os, re
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = ("brook", "brown", "rainbow", "cutthroat")
NAMES = {"brook": "brook trout", "brown": "brown trout", "rainbow": "rainbow trout", "cutthroat": "cutthroat trout"}

# ---- what a record says ----
_AS = ((r"(?i)^stocking \(fish", "caught stocked"), (r"(?i)stocking", "stocking"), (r"^iNaturalist", "photo"), (r"(?i)angler catch", "catch"),
       (r"(?i)eDNA|DNA test", "dna"), (r"(?i)fish seen|list of trout waters", "seen"), (r"(?i)genetics", "survey"), (r"(?i)survey", "survey"))
# surveys that write down one kind alone: their silence on another says nothing
_ONE = re.compile(r"(?i)brook trout (?:sample|survey|genetics|population|monitoring)|genetics|redd count|cutthroat trout (?:population|fry)|\bDNA\b")
# a trout the record can't name, or calls "other trout" (cbayfish.py: a brown or a rainbow): its silence on those says nothing
_WHICH = re.compile(r"(?i)which kind it does not say|trout present|trout species|\bother trout\b|: trout\b|: wild trout\b")
_ITEM = re.compile(r", (?![^(]*\))| and (?=[a-z ]*trout)")


def _split(label):
    """The fish of a record's line: what stands behind its first ": ", up to a ";", a trout an item."""
    t = str(label).split(": ", 1)
    return [x.strip() for x in _ITEM.split((t[1] if len(t) > 1 else t[0]).split(";")[0]) if x.strip()]


def read(kind, label, trout):
    """What one trout record says (troutdata's kind, label and trout): {"as": survey | photo | catch | dna | seen | stocking |
    caught stocked, "wild": {kind: number or None} found and called wild, "found": the same, wild or stocked not said, "stocked": the
    kinds it says were stocked, "tells": the kinds a survey's silence says were not there}."""
    import troutspecies
    how = next((w for p, w in _AS if re.search(p, str(kind))), "survey")
    out = {"as": how, "wild": {}, "found": {}, "stocked": set(), "tells": set()}
    label = str(label)
    named = lambda x: troutspecies.named(x) & set(KINDS)
    if how in ("stocking", "caught stocked"):
        out["stocked"] = named(label)
        return out
    if not trout:
        out["tells"] = set(KINDS) if how == "survey" and not _ONE.search(f"{kind} {label}") else set()
        return out
    if how == "photo":
        out["found"] = {k: None for k in named(label)}
        return out
    whole = re.search(r"(?i)\bwild brook trout population\b", label)
    for x in [label] if whole else _split(label):
        ks = named(x)
        n = re.search(r"\((\d[\d,]*)(?:\)| a mile)", x) or re.match(r"(\d+) [a-z]", x)
        n = int(n.group(1).replace(",", "")) if n and len(ks) == 1 else None
        if re.search(r"(?i)\b(?:stocked|hatchery)\b", x):
            out["stocked"] |= ks
            continue
        to = out["wild"] if re.search(r"(?i)\bwild\b", x) else out["found"]
        for k in ks:
            to[k] = n if k not in to or to[k] is None else to[k] + (n or 0)
    if how == "survey" and not _ONE.search(f"{kind} {label}"):
        there = set(out["wild"]) | set(out["found"]) | out["stocked"]
        vague = bool(_WHICH.search(label))
        # "brook trout (5), other trout (20)": no word on which of the others; "brook trout (5)": none of them
        out["tells"] = {"brook"} - there if vague and re.search(r"(?i)\bother trout\b", label) else set() if vague or not there else set(KINDS) - there
    return out


# ---- what a state's list says ----
LISTS = ("wild", "native", "there", "weak")          # how much a list's word is worth, the strongest first
RIBBON = re.compile(r"(?i)\b(blue|red|yellow|green) ribbon\b.*?(\d+)(?:-(\d+))? lb")


def listed(designation):
    """What a designated water's words say of each kind: {kind: "wild" (the state's class of wild trout streams, naming the kind),
    "native" (a list of native trout), "there" (its fish, among others: a list of game fish, a fish observed), "weak" (presumed, an
    expert's opinion, an area where it is expected)}. A water class, a fishing rule and a stocked class say nothing."""
    import troutspecies
    d = re.sub(r": [^:]*$", "", str(designation)) if re.search(r"\): ", str(designation)) else str(designation)
    ks = troutspecies.named(d) & set(KINDS)
    if re.search(r"(?i)wild brook trout patch|brook trout expected in this area", d):
        return {} if re.search(r"(?i)not by the \d{4} one", d) else {"brook": "weak"}
    if not ks or re.search(r"(?i)catch-and-release|catch and release|special regulation|stocked;|hatchery|delayed harvest", d):
        return {}
    if re.search(r"(?i)presumed|opinion|habitat evaluation|habitat observed|expected", d):
        how = "weak"
    elif re.search(r"(?i)\bnative\b.*\bwater\b|cutthroat trout population|cutthroat trout water \(IDFG", d):
        how = "native"
    elif re.search(r"(?i)\bwild\b|natural reproduction|brook trout stream|self-sustaining", d):
        how = "wild"
    else:
        how = "there"
    return dict.fromkeys(ks, how)


def ribbon(designation):
    """Wyoming's class of a trout stream: (its ribbon, the least and the most pounds of trout a mile its class stands for); None elsewhere."""
    m = RIBBON.search(str(designation))
    return None if not m else (m.group(1).lower(), int(m.group(2)), int(m.group(3)) if m.group(3) else None)


# ---- the evidence of a creek, kind by kind ----
HALF_LIFE = 20.0          # years: a survey this much older counts half (fitted: tools/trout_kinds/fit.py)


def told(ev):
    """Every record of ev (troutdata's: kind, label, trout, year) as rows (e, k, as, v, n, wild): the record's index, a kind it speaks
    of, how, v 1 found / 0 not found by a survey that would have said so / -1 a stocked fish or a stocking, the number, whether it
    calls the fish wild."""
    rows, memo = [], {}
    for e, kind, label, trout in zip(ev.index, ev.kind, ev.label, ev.trout):
        # (the same words again: a year and the numbers apart, they are read once)
        r = memo.get((kind, label, bool(trout))) or memo.setdefault((kind, label, bool(trout)), read(kind, label, bool(trout)))
        rows += [(e, k, r["as"], 1, n, True) for k, n in r["wild"].items()]
        rows += [(e, k, r["as"], 1, n, False) for k, n in r["found"].items() if k not in r["wild"]]
        rows += [(e, k, r["as"], -1, None, False) for k in r["stocked"]]
        rows += [(e, k, r["as"], 0, None, False) for k in r["tells"]]
    t = pd.DataFrame(rows, columns=["e", "k", "as", "v", "n", "wild"])
    return t.assign(year=t.e.map(pd.to_numeric(ev.year, errors="coerce")), n=pd.to_numeric(t.n, errors="coerce"))


def evidence(h, t, now):
    """h: rows (key, e), which records count for what (a reach, or a survey under test with the others of its creek); t: told()'s
    rows; now: the year to count ages from, one for all or by key. One row a key and kind:
      yes, no     the surveys that found the kind and those that would have said so and did not, each counted less with its age
      yes_y, no_y the latest year of each;  n: the fish of the latest find;  wild: whether a survey called them wild
      most: the fish of its best find;  photo, photo_y, catch_y, dna_y;  fed_y: the latest year the kind was stocked or a stocked one caught"""
    q = h.merge(t, on="e")
    if not len(q):
        return pd.DataFrame(columns=["key", "k"])
    age = (q.key.map(now) if isinstance(now, dict) else now) - q.year
    q["w"] = 0.5 ** (np.clip(age.fillna(30), 0, None) / HALF_LIFE)
    sv, g = q["as"].isin(["survey", "seen"]), ["key", "k"]
    a = lambda m, c, f: q[m].groupby(g)[c].agg(f)
    out = pd.DataFrame({
        "yes": a(sv & q.v.eq(1), "w", "sum"), "no": a(sv & q.v.eq(0), "w", "sum"), "yes_n": a(sv & q.v.eq(1), "w", "size"), "no_n": a(sv & q.v.eq(0), "w", "size"),
        "yes_y": a(sv & q.v.eq(1), "year", "max"), "no_y": a(sv & q.v.eq(0), "year", "max"),
        "yes_yrs": a(sv & q.v.eq(1), "year", "nunique"),
        "wild": a(sv & q.v.eq(1), "wild", "any"), "photo": a(q["as"].eq("photo") & q.v.eq(1), "w", "size"), "photo_y": a(q["as"].eq("photo") & q.v.eq(1), "year", "max"),
        "catch_y": a(q["as"].eq("catch") & q.v.eq(1), "year", "max"), "dna_y": a(q["as"].eq("dna") & q.v.eq(1), "year", "max"),
        "fed_y": a(q.v.eq(-1), "year", "max")})
    last = q[sv & q.v.eq(1)].sort_values(["year", "n"], na_position="first").groupby(g).tail(1).set_index(g)
    out["n"], out["e"] = last.n, last.e
    out["most"] = a(sv & q.v.eq(1), "n", "max")
    for c in ("yes", "no", "yes_n", "no_n", "yes_yrs", "photo"):
        out[c] = out[c].fillna(0)
    return out.reset_index()


# ---- the states' lists on a reach ----
ON_M, NAME_M, OWN = 30.0, 90.0, 0.5      # a list's water is a reach's own where it lies along half of it within 30 m, or bears its name within 90 m


def lists(s, waters):
    """{sid: {"kinds": {kind: the strongest word (LISTS)}, "wild": whether a list of wild trout streams has it whatever the kind,
    "ribbon": Wyoming's class, "said": the lists' own words, the best first}} for the reaches s (sid, name, geometry) by the designated
    waters (Name, Designation, geometry; the same projection). Each list is read on its own creek alone: a side creek that touches a
    river's line at its mouth reads nothing of the river's. A name that only a state's lines give a reach (name_by) is held to the letter,
    and keeps no list off it that it had without one."""
    import shapely, statestreams
    w = waters[["Name", "Designation", "geometry"]].reset_index(drop=True)
    says = {d: listed(d) for d in w.Designation.unique()}
    rib = {d: ribbon(d) for d in says}
    w = w[[bool(says[d] or rib[d] or _wild(d)) for d in w.Designation]].reset_index(drop=True)
    if not len(w) or not len(s):
        return {}
    s = s.reset_index(drop=True)
    i, j = w.sindex.query(s.geometry, predicate="dwithin", distance=NAME_M)
    line, zone = s.geometry.values[i], w.geometry.values[j]
    given = statestreams.given(s)[i]
    named = np.array([isinstance(a, str) and isinstance(b, str) and statestreams.calls(a, q, b) for a, q, b in zip(s["name"].to_numpy(object)[i], given, w.Name.to_numpy(object)[j])], bool)
    other = np.array([isinstance(a, str) and isinstance(b, str) and bool(b.strip()) for a, b in zip(s["name"].to_numpy(object)[i], w.Name.to_numpy(object)[j])], bool) & ~named & ~given
    share = np.zeros(len(i))
    ask = ~named
    share[ask] = shapely.length(shapely.intersection(line[ask], shapely.buffer(_clip(zone[ask], line[ask]), ON_M))) \
        / np.maximum(shapely.length(line[ask]), 1e-9)
    own = named | (share >= (np.where(other, 0.9, OWN)))        # (another creek's list only where it lies along nearly all of the reach: a second name)
    said = {}
    for a, b in zip(i[own], j[own]):
        said.setdefault(s.sid.iat[a], []).append(w.Designation.iat[b])
    return heard(_no_scraps(said, s.sid, creek_of(s), shapely.length(s.geometry.values)))


SCRAP_M, SCRAP = 400.0, 0.25      # a list that holds less than a quarter mile of a creek, and less than a quarter of the creek, isn't the creek's


def _no_scraps(said, sid, creek, m):
    """{sid: designations} without the scraps: a state's list of a side creek runs on along the river at its mouth, over a reach of the
    river cut short there (Pheasanty Run's wild rainbow trout lay on 130 ft of the Cowpasture River, 192 sq mi; 2026-12-30: 53 such on the
    Lexington map). A patch or a catchment is an area's and is left as it is. creek, m: the creek and the length in metres of each reach sid."""
    whole = pd.Series(np.asarray(m, float), index=np.asarray(creek, object)).groupby(level=0).sum()
    at = dict(zip(sid, zip(np.asarray(creek, object), np.asarray(m, float))))
    have = {}
    for x, ds in said.items():
        for d in set(ds):
            have[(at[x][0], d)] = have.get((at[x][0], d), 0) + at[x][1]
    scrap = {k for k, v in have.items() if v < SCRAP_M and v < SCRAP * whole[k[0]] and not re.search(r"(?i)patch|catchment|watershed", str(k[1]))}
    out = {x: [d for d in dict.fromkeys(ds) if (at[x][0], d) not in scrap] for x, ds in said.items()}
    return {x: ds for x, ds in out.items() if ds}


def heard(said):
    """What the designations of each reach ({sid: designations}) say of its trout: lists()'s answer."""
    rank, out = {k: n for n, k in enumerate(LISTS)}, {}
    for x, ds in said.items():
        o = out[x] = {"kinds": {}, "wild": any(_wild(d) for d in ds), "ribbon": next((q for q in map(ribbon, ds) if q), None), "said": list(ds)}
        for d in ds:
            for k, how in listed(d).items():
                if k not in o["kinds"] or rank[how] < rank[o["kinds"][k]]:
                    o["kinds"][k] = how
    return out


def _wild(d):
    """Whether a designation is a list of wild trout streams, whatever the kind."""
    return bool(re.search(r"(?i)\bwild trout (?:stream|water)|class a wild|natural reproduction|self-sustaining|native .* water", str(d))) \
        and not re.search(r"(?i)\buse\b|presumed", str(d))


def _clip(zones, lines):
    """Each zone cut to the box of its line, 100 m more (a state's river comes whole, 80,000 points)."""
    import shapely
    b = shapely.bounds(lines) + np.array([-100, -100, 100, 100])
    return np.array([shapely.make_valid(shapely.clip_by_rect(z, *q)) for z, q in zip(zones, b)], dtype=object)


# ---- the water of a reach, and the chance that a survey finds the kind there ----
MODEL = os.path.join(HERE, "..", "data", "trout_kinds.json")
YEAR = 2026                     # the year ages are counted from
NEAR_M, NEAR_FAR, NEAR_PRIOR = 10000.0, 30000.0, 1.5      # a creek's surveys count for others by exp(-(distance / 6 mi)^2 / 2), to 19 mi; against 1.5 creeks at the region's own rate
_num = lambda s, c: pd.to_numeric(s[c], errors="coerce").to_numpy(float) if c in s else np.full(len(s), np.nan)


def water(s):
    """The columns of the model that say what the water is, for reaches with the reach table's columns (one row each, no gaps: what isn't
    known takes the middle)."""
    f = lambda x, d: np.where(np.isfinite(x), x, d)
    F = f(_num(s, "water_aug"), 19.5) * 1.8 + 32
    q = np.log2(np.clip(f(_num(s, "area_full_km2"), _num(s, "area_km2")) / 2.59, 0.1, 4000))
    q = f(q, 1.0)
    g = np.log2(np.clip(f(_num(s, "gradient_pct"), 2.0), 0.1, 30))
    h = lambda x, k: np.maximum(0, x - k)
    tw = (_num(s, "tailwater") > 0) if "tailwater" in s and pd.api.types.is_numeric_dtype(s["tailwater"]) else s["tailwater"].notna().to_numpy() if "tailwater" in s else np.zeros(len(s), bool)
    # height, as if at 38 degrees north (a degree of latitude cools as about 110 m of height does), in half kilometres above 500 m
    lat = f(_num(s, "lat"), 38.0)
    e = (f(_num(s, "elev_m") + 110 * (lat - 38), 400) - 500) / 500
    return {"one": np.ones(len(s)), "cold": (F - 66) / 5, "warm68": h(F, 68) / 5, "warm72": h(F, 72) / 5, "size": q / 3, "size2": h(q, 2) / 3, "size5": h(q, 5) / 3,
            "slope": g / 2, "slope3": h(g, 3) / 2, "shade": f(_num(s, "canopy_pct"), 60) / 100, "lime": f(_num(s, "carb_ws"), 0),
            "dry": 1 - f(_num(s, "water_term"), 1), "acid": (f(_num(s, "acid_factor"), 1) < 1).astype(float), "dam": tw.astype(float), "high": e, "high2": h(e, 0.6),
            # (the same water holds other trout in New England than in Virginia, and in the southern mountains: the terms that differ, north of 41
            # degrees and south of 37)
            **{f"{n}{t}": x * v for n, x in (("north", (lat >= 41).astype(float)), ("south", (lat < 37).astype(float)))
               for t, v in (("", 1.0), ("_size", q / 3), ("_high", e), ("_cold", (F - 66) / 5))}}


def near(xy, creek, sites, rate):
    """What surveys found on the other creeks nearby, for the points xy of the creeks `creek`: (the log odds against the region's rate,
    how much was near). sites: one row a creek surveyed (creek, x, y, v: the share of its surveys that found the kind). A creek with no
    survey near it reads the region's rate."""
    from scipy.spatial import cKDTree
    n = len(xy)
    up, all_ = np.zeros(n), np.zeros(n)
    if len(sites) and n:
        code = {c: i for i, c in enumerate(sites.creek)}
        mine = np.array([code.get(c, -1) for c in creek])
        tree, v = cKDTree(sites[["x", "y"]].to_numpy(float)), sites.v.to_numpy(float)
        for a in range(0, n, 5000):
            d = cKDTree(xy[a:a + 5000]).sparse_distance_matrix(tree, NEAR_FAR, output_type="ndarray")
            i, j = d["i"] + a, d["j"]
            w = np.exp(-d["v"] ** 2 / (2 * NEAR_M ** 2)) * (mine[i] != j)
            up += np.bincount(i, w * v[j], n)
            all_ += np.bincount(i, w, n)
    r = np.clip((up + rate * NEAR_PRIOR) / (all_ + NEAR_PRIOR), 0.01, 0.99)
    return np.log(r / (1 - r)) - np.log(rate / (1 - rate)), all_


# ---- the surveys of a map: one row a visit, whoever wrote it down ----
# the Sierra's lake survey (nets in the lakes, and walks along the inlets for frogs): its "no trout" is no word on a creek
LAKE_WORK = r"(?i)High Mountain Lakes|Sierra Lakes Inventory|lake survey"
SAME_M, SINCE = 150.0, 1985        # records of one year within this of each other are one visit; surveys before then are left out
PLACE_NAMED, PLACE_NEAR = 400.0, 60.0     # a visit stands on its creek's reach (by name) within 400 m, else on the nearest within 60 m


def told_all(fish):
    """told() for the stored samples of every fish (troutdata.fish(): kind, species, full): a trout named was found, and a sample that
    took every fish, or names a trout, tells of the other trout too."""
    import troutspecies
    rows = []
    q = fish[fish.kind.astype(str).str.endswith("survey") & ~fish.kind.astype(str).str.contains(_ONE)]
    for e, species, full in zip(q.index, q.species, q.full):
        it = [x.strip() for x in str(species or "").split(",") if x.strip()]
        put = [x for x in it if re.search(r"(?i)stocked|hatchery", x)]
        free, fed = (set().union(*[troutspecies.named(x) for x in part]) & set(KINDS) for part in ([x for x in it if x not in put], put))
        if any(x.lower() in ("trout species", "trout", "other trout", "salmonidae", "unidentified trout") for x in it):
            full, tells = False, set()
        else:
            tells = set(KINDS) - free - fed if full or free else set()
        rows += [(e, k, "survey", 1, None, False) for k in free] + [(e, k, "survey", 0, None, False) for k in tells]
    t = pd.DataFrame(rows, columns=["e", "k", "as", "v", "n", "wild"])
    return t.assign(year=t.e.map(pd.to_numeric(fish.year, errors="coerce")), n=np.nan)


def surveys(ev, fish, hits, fhits):
    """The visits behind the trout records ev and the fish samples `fish` (both with x, y in the map's metres), and which reaches each
    speaks for (hits, fhits: sid, e, as 11_context.py's record_hits gives them). Returns
      V    one row a visit: x, y, year, water (index c)
      T    one row a visit and kind it can tell of: e (c), k, as, v (1 found, 0 not), n, wild, year: told()'s columns
      H    sid, c: the visits that count for a reach"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    parts, where, says = [], [], []
    for p, tab, t, h in (("e", ev, told(ev), hits), ("f", fish, told_all(fish), fhits)):
        t = t[~t.e.map(tab.kind).astype(str).str.contains(LAKE_WORK) | t.v.gt(0)]
        t = t[t["as"].eq("survey") & t.v.ge(0) & t.year.ge(SINCE)]
        parts.append(t.assign(id=p + t.e.astype(str)))
        q = tab.loc[pd.unique(t.e)]
        where.append(pd.DataFrame({"id": p + q.index.astype(str), "x": q.x, "y": q.y, "water": q.water, "year": pd.to_numeric(q.year, errors="coerce"),
                                   "lake": q.lake.fillna(False).astype(bool), "who": q.kind}))
        says.append(pd.DataFrame({"sid": h.sid, "id": p + h.e.astype(str)}))
    t, u, h = (pd.concat(x, ignore_index=True) for x in (parts, where, says))
    u = u[~u.lake & u.x.notna()].reset_index(drop=True)
    pairs = cKDTree(np.c_[u.x, u.y, u.year * 1e5]).query_pairs(SAME_M, output_type="ndarray") if len(u) else []
    u["c"] = connected_components(coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(u),) * 2), directed=False)[1] if len(pairs) else np.arange(len(u))
    first = lambda q: next((z for z in q if isinstance(z, str) and z), "")
    V = u.groupby("c").agg(x=("x", "mean"), y=("y", "mean"), year=("year", "first"), water=("water", first), who=("who", lambda q: "; ".join(sorted(set(q)))))
    T = t.merge(u[["id", "c"]], on="id").groupby(["c", "k"]).agg(v=("v", "max"), n=("n", "max"), wild=("wild", "any")).reset_index().rename(columns={"c": "e"})
    T["as"], T["year"] = "survey", T.e.map(V.year)
    return V, T, h.merge(u[["id", "c"]], on="id")[["sid", "c"]].drop_duplicates()


# ---- the states' trout samples of 2001 to 2012, one word a catchment (Eastern Brook Trout Joint Venture / USGS, 2013) ----
# They went up the small creeks that few of the other surveys of the southern mountains reach. Only catchments where wild trout were found are
# held: the file does not tell "none" from "never sampled", so it never says that a creek has no trout, only which kinds the trout were.
SAMPLES = os.path.join(HERE, "..", "data", "trout_samples_2001_2012.csv.gz")
SAMPLE_KM2 = 25.9          # (10 sq mi)
SAMPLED, SAMPLED_BY = 2006.5, "States' trout samples of 2001-2012 (EBTJV)"          # (the year within the twelve is not told: half a year marks it)


def add_samples(V, T, H, r, rows, crs):
    """V, T, H (surveys(), with V.sid and V.creek) and the samples in rows (state, brook, brown, rainbow, area: the catchment, in EPSG:3857) on the
    reaches r (sid, creek, mx, my in crs, area_full_km2). A catchment's sample speaks for its largest creek, on the reaches of it that lie in
    the catchment; not of a kind that another survey of those years tells of there, which is likely the same visit. Where that creek drains
    more than SAMPLE_KM2 the sample is left out: it was made on a brook at the river's side. In the South brook trout are in 73 of 100 samples that
    found trout under 10 sq mi and in 76 surveys of 100 made at a known place, but above it in 62 samples of 100 and in 25 surveys, and over 150 sq mi
    in 75 against 5 (2026-12-30)."""
    import geopandas as gpd
    q = r[_num(r, "mx") == _num(r, "mx")].reset_index(drop=True)
    if not len(rows) or not len(q):
        return V, T, H
    c = gpd.GeoDataFrame(rows[["brook", "brown", "rainbow"]].reset_index(drop=True), geometry=gpd.GeoSeries.from_wkt(rows.area.values), crs=3857)
    p = gpd.GeoDataFrame({"i": q.index}, geometry=gpd.points_from_xy(q.mx, q.my), crs=crs).to_crs(3857)
    j = gpd.sjoin(p, c[["geometry"]], predicate="within").drop_duplicates("i")
    if not len(j):
        return V, T, H
    size_ = _num(q, "area_full_km2")
    size_ = np.where(np.isfinite(size_), size_, np.nan_to_num(_num(q, "area_km2")))
    j = j.assign(sid=q.sid.to_numpy()[j.i], creek=q.creek.to_numpy()[j.i], x=q.mx.to_numpy()[j.i], y=q.my.to_numpy()[j.i], big=size_[j.i]).sort_values("big", ascending=False)
    top = j.drop_duplicates("index_right").set_index("index_right")
    top = top[~(top.big > SAMPLE_KM2)]
    j = j[j.creek == j.index_right.map(top.creek)]
    told_ = H.merge(T[T.v.ge(0)][["e", "k", "year"]], left_on="c", right_on="e")
    told_ = told_[told_.year.between(2001, 2012)][["sid", "k"]].drop_duplicates()
    had = set(j.merge(told_, on="sid")[["index_right", "k"]].itertuples(index=False, name=None))
    n0 = int(max([-1, *V.index])) + 1
    v, t, h = [], [], []
    for n, (i, w) in enumerate(top.iterrows()):
        says = [(k, c[k].iloc[i]) for k in ("brook", "brown", "rainbow") if pd.notna(c[k].iloc[i]) and (i, k) not in had]
        if says:
            v.append((n0 + n, w.x, w.y, SAMPLED, "", SAMPLED_BY, w.sid, w.creek))
            t += [(n0 + n, k, int(x), np.nan, x == 1, "survey", SAMPLED) for k, x in says]
    v = pd.DataFrame(v, columns=["c", "x", "y", "year", "water", "who", "sid", "creek"]).set_index("c")
    t = pd.DataFrame(t, columns=["e", "k", "v", "n", "wild", "as", "year"])
    at = {i: n0 + n for n, i in enumerate(top.index)}
    h = pd.DataFrame({"sid": j.sid.to_numpy(), "c": j.index_right.map(at).to_numpy()})
    return pd.concat([V, v]), pd.concat([T, t], ignore_index=True), pd.concat([H, h[h.c.isin(v.index)]], ignore_index=True)


def place(V, s):
    """The reach each visit was made on (s: sid, name, geometry): its own creek's by name within PLACE_NAMED, else the nearest within
    PLACE_NEAR; None where neither is."""
    import geopandas as gpd, statestreams
    names, given, sid, geom, index, out = s["name"].to_numpy(object), statestreams.given(s), s.sid.to_numpy(object), s.geometry, s.sindex, []
    for w, p in zip(V.water, gpd.points_from_xy(V.x, V.y)):
        i = index.query(p, predicate="dwithin", distance=PLACE_NAMED)
        d = geom.iloc[i].distance(p).to_numpy() if len(i) else np.array([])
        same = np.array([bool(w) and isinstance(names[j], str) and statestreams.calls(names[j], given[j], w) for j in i], bool)
        ok = same if same.any() else d <= PLACE_NEAR
        out.append(sid[i[ok][np.argmin(d[ok])]] if len(i) and ok.any() else None)
    return pd.Series(out, index=V.index, dtype=object)


def creek_of(r):
    """A reach's creek, as one name: its drainage and its name; a reach without a name is a creek of its own."""
    d = r["drainage"].astype(str) if "drainage" in r else pd.Series("", index=r.index)
    return d + "|" + r["name"].where(r["name"].notna(), r["sid"]).astype(str)


# ---- the columns of the model for a table of reaches, and its answer ----
WATER = ("one", "cold", "warm68", "warm72", "size", "size2", "size5", "slope", "slope3", "shade", "lime", "dry", "acid", "dam", "high", "high2",
         "north", "north_size", "north_high", "north_cold", "south", "south_size", "south_high", "south_cold", "near", "finds")
OWN_ = ("found", "found1", "none", "none1", "both", "photo", "dna", "fed", "wild", "native", "there", "weak", "stale")


def source(who):
    """The surveys behind a visit, as names: "PFBC survey; EPA NRSA survey record" -> {"PFBC survey", "EPA NRSA survey"}; one whose visits
    without fish are kept apart ("Friends of the Teton River survey, none found") is one source."""
    return {re.sub(r"(?: record|, none found)$", "", x) for x in str(who).split("; ")}


def columns(r, k, V, T, H, other, said, rate, hidden=(), now=None, open_=()):
    """What the model reads for the kind k on the rows r (reaches: sid, creek, mx, my and the reach table's columns; a reach may come
    twice), as {"X": WATER's columns, "O": OWN_'s, "e": evidence()'s row of each}. V, T, H: surveys(), with V.creek; other: (told()'s
    rows of the photos, DNA and stockings, their reaches); said: lists(); rate: how often a survey of the region finds the kind.
    hidden: visits taken as never made; now: a year for each row, whose own creek's visits from then on are left out as well.
    open_: the surveys that also write down the visits without trout (data/trout_kinds.json). How often a survey nearby found the kind is
    read from them alone ("near"); the others, which hold the finds and seldom a visit in vain, say that it lives nearby ("finds")."""
    r = r.reset_index(drop=True)
    seen = ~V.index.isin(list(hidden))
    v = T[T.k.eq(k)].set_index("e").v.reindex(V.index)
    p = V[seen & V.creek.notna() & v.notna()].assign(v=v)
    free = np.array([bool(source(w) & set(open_)) for w in p.who], bool)
    sites = lambda q: q.groupby("creek").agg(x=("x", "mean"), y=("y", "mean"), v=("v", "mean")).reset_index()
    xy, own_ = r[["mx", "my"]].to_numpy(float), r.creek.to_numpy(object)
    z, much = near(xy, own_, sites(p[free]), rate)
    X = np.column_stack([*water(r).values(), z, np.log1p(near(xy, own_, sites(p[~free & p.v.gt(0)]), rate)[1])])
    h = pd.DataFrame({"key": r.index, "sid": r.sid}).merge(H[H.c.isin(V.index[seen])], on="sid")
    if now is not None:
        now = np.asarray(now)
        h = h[h.c.map(V.year).to_numpy() < now[h.key]]
    year = {i: y for i, y in enumerate(now)} if now is not None else YEAR
    a = evidence(h[["key", "c"]].rename(columns={"c": "e"}), T[T.k.eq(k)], year)
    t, ho = other
    b = evidence(pd.DataFrame({"key": r.index, "sid": r.sid}).merge(ho, on="sid")[["key", "e"]], t[t.k.eq(k)], YEAR)
    a, b = (x.set_index("key").reindex(r.index) if len(x) else pd.DataFrame(index=r.index) for x in (a, b))
    f = lambda q, c: q[c].fillna(0).to_numpy(float) if c in q else np.zeros(len(r))
    there = lambda q, c: q[c].notna().to_numpy(float) if c in q else np.zeros(len(r))
    how = [(said.get(s) or {}).get("kinds", {}).get(k) for s in r.sid]
    yes, no = f(a, "yes"), f(a, "no")
    age = np.clip(((now if now is not None else YEAR) - a["yes_y"].to_numpy(float)) / 30, 0, 1) if "yes_y" in a else np.zeros(len(r))      # (the last find's: 1 at 30 years)
    O = np.column_stack([np.log1p(yes), yes > 0, np.log1p(no), no > 0, np.minimum(yes, no), np.log1p(f(b, "photo")), there(b, "dna_y"), there(b, "fed_y"),
                         *([h_ == w for h_ in how] for w in ("wild", "native", "there", "weak")), np.where(yes > 0, np.nan_to_num(age), 0)]).astype(float)
    return {"X": X, "O": O, "surveys": a, "others": b, "list": how, "near": much}


def chance(c, m):
    """The chance that a survey finds the kind (columns()'s c, the model m of the kind: {"water": weights, "own": weights})."""
    z = c["X"] @ np.array(m["water"])
    own = c["O"] @ np.array(m["own"][2:])
    if len(m["own"]):
        z = np.where(c["O"].any(axis=1), m["own"][0] + m["own"][1] * z + own, z)
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


# ---- how big they run ----
MIN_IN = 4.0           # the average is of the fish of this length and longer: this year's young are left out


def size_columns(r):
    """The size model's columns: drainage (log), summer water temperature, slope, limestone; NaN where the drainage isn't known."""
    a = _num(r, "area_full_km2")
    sq = np.log10(np.clip(np.where(np.isfinite(a), a, _num(r, "area_km2")) / 2.59, 0.1, 3000))
    f = lambda x, d: np.where(np.isfinite(x), x, d)
    F = (f(_num(r, "water_aug"), 19.5) * 1.8 + 32 - 66) / 5
    return np.column_stack([np.ones(len(r)), sq, sq ** 2, F, F ** 2, np.log2(np.clip(f(_num(r, "gradient_pct"), 2.0), 0.2, 16)), f(_num(r, "carb_ws"), 0)])


def size(r, m):
    """(the average length in inches, the low and the high end of most creeks', a length 1 fish in 10 beats) of a kind's wild fish on the
    reaches r by its size model m; all NaN where the kind has none (its test failed). Not outside the water it was fitted on: drainages and
    warmth past the fitted creeks' ends read the ends' own."""
    if not m:
        return np.full((len(r), 4), np.nan)
    X = size_columns(r)
    lo, hi = np.array(m["from"]), np.array(m["to"])
    X = np.where(np.isfinite(X), np.clip(X, lo, hi), X)
    X[:, 2], X[:, 4] = X[:, 1] ** 2, X[:, 3] ** 2
    v = X @ np.array(m["w"])
    return np.column_stack([v, v * m["range"][0], v * m["range"][1], v * m["good"] if m.get("good") else np.full(len(r), np.nan)])


# ---- a score for each kind an angler goes after ----
def _ip(x, a, b):
    return np.interp(np.where(np.isfinite(x), x, a[0]), a, b)


def _water(r):
    """The fish score's own terms for water, acid, channel and burn, as they stand in the reach table."""
    out = np.ones(len(r))
    for c in ("water_term", "acid_factor", "channel_factor", "burn_factor"):
        v = _num(r, c)
        out *= np.where(np.isfinite(v), v, 1.0)
    return out


AMOUNT = [0.49, -0.234, 0.254, -0.043]          # flow and slope to the log of counted brook trout: the model file's "amount"
RIBBON_GOOD = {"blue": 1.0, "red": 0.85, "yellow": 0.65, "green": 0.45}       # how good Wyoming's classes say the fishing is: 600 lb of trout a mile and more, 300, 50, 1


def native_worth(r, p, reg="East", ribbons=None, model=None):
    """0-1: how likely wild native trout are (p), times how many the water holds: the amount by the creek's flow and
    slope (AMOUNT, fitted to counted trout: tools/trout_kinds/amount.py), as the fourth root of it, for trout counts swing: the same
    stretch's earlier count orders the later one right in 6 of 10 pairs. Cold water, shade, limestone, miles of cold water joined to it and
    the stretch's own earlier counts were tried and order the counts no better; how cold it stays speaks through p. (The
    Pacific's rainbows by the same curve: it found them there as well as a curve of its own.) The Rockies: cold, and any size from a creek of 3
    sq mi up; where Wyoming counted the pounds of trout a
    mile (ribbons: a class or None for each reach), that class says how good."""
    if reg != "Rockies":
        cfs, g = np.log10(np.clip(_num(r, "q_ann_cfs"), 0.05, 300)), np.log2(np.clip(_num(r, "gradient_pct"), 0.2, 30))
        q, g = (np.where(np.isfinite(cfs), cfs, 0.6) - 0.6) / 0.6, (np.where(np.isfinite(g), g, 1.5) - 1.5) / 1.2
        return p * np.exp(np.column_stack([q, q ** 2, g, g ** 2]) @ np.array((model or {}).get("amount", AMOUNT)) / 4) * _water(r)
    F, a = _num(r, "water_aug") * 1.8 + 32, np.where(np.isfinite(_num(r, "area_full_km2")), _num(r, "area_full_km2"), _num(r, "area_km2")) / 2.59
    good = 0.6 * _ip(F, [56, 60, 66, 70, 74], [1.08, 1, 0.8, 0.45, 0]) + 0.4 * _ip(np.log10(np.clip(a, 0.1, None)), np.log10([0.3, 3, 100]), [0.3, 1, 1.05])
    good = np.clip((good - 0.35) / 0.55, 0, None)
    if ribbons is not None:
        good = np.array([RIBBON_GOOD.get(x, g) for x, g in zip(ribbons, good)])
    return p * (0.4 + 0.6 * good) * _water(r)


def bigger_kinds(reg, P=("brown", "rainbow", "cutthroat")):
    """The kinds that "Bigger" is about: browns and rainbows; in the Rockies cutthroats too, the biggest wild trout of the Snake, Flat Creek and the
    Hoback (8 to 13 in on average where they were weighed)."""
    return [k for k in ("brown", "rainbow") + (("cutthroat",) if reg == "Rockies" else ()) if k in P]


BIG = {"allowance": [1.3, 20.0], "heat": [[66, 68, 70, 72, 74, 78], [1, 0.9, 0.8, 0.65, 0.45, 0.1]], "most": [[0, 0.1, 0.66, 2 / 3, 0.8, 0.9], [0, 5, 25, 70, 86, 100]], "least": 20}


def bigger_chance(r, P, reg, model, own, area=None):
    """How often a survey finds browns or rainbows (or cutthroats, bigger_kinds) on the reaches r, by the chances P of each kind: what the tests
    on hidden creeks and later surveys counted (the model file's "bigger": tools/trout_kinds/bigger.py), apart for creeks with a record of their
    own (own) and without."""
    u = 1 - np.prod([1 - np.asarray(P[k], float) for k in bigger_kinds(reg, P)], axis=0)
    m = ((model or {}).get("bigger") or {}).get(reg) or {}
    f = lambda c: np.interp(u, *m[c]) if c in m else np.minimum(u, 0.66)            # (never tested there: no more than "possible")
    q = np.where(np.asarray(own, bool), f("own"), f("hidden"))
    return np.where(np.isfinite(u), np.minimum(q, 0.66) if area in m.get("broke", ()) else q, np.nan)


def bigger_inches(r, reg, model, sizes_=None, kinds=("brown", "rainbow")):
    """(the average length in inches to be looked for on the reaches r, the fish measured there): the size that goes with a creek of its drainage
    (the model file's "grows"), moved to the size measured on it by how many were measured: "allowance" [a, b]: 1 / (a + b / fish) of the way, as an earlier
    survey told of a later one. 6 fish count a sixth, 20 a third, 200 and more two thirds and up; where nobody wrote down how many, as 20."""
    m = (model or {}).get("bigger") or {}
    lo, up, top = (m.get(reg) or m.get("East") or {}).get("grows", [6.55, 1.25, 2.6])
    a = np.where(np.isfinite(_num(r, "area_full_km2")), _num(r, "area_full_km2"), _num(r, "area_km2")) / 2.59
    est = lo + up * np.clip(np.log10(np.clip(np.where(np.isfinite(a), a, 1), 0.3, None)), -0.5, top)
    n, inch = np.zeros(len(r)), np.zeros(len(r))
    for i, s in enumerate(r.sid if sizes_ and "sid" in r else ()):
        for k in kinds:
            if (s, k) in sizes_:
                x, f = sizes_[(s, k)][0], sizes_[(s, k)][3]
                f = 20.0 if not np.isfinite(f) else max(float(f), 1.0)
                inch[i], n[i] = inch[i] + x * f, n[i] + f
    g, h = m.get("allowance") or BIG["allowance"]
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(n > 0, est + (inch / np.maximum(n, 1) - est) / (g + h / np.maximum(n, 1)), est), n


RIVERS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "rivers_measured.csv")
_RIVERS = None


def summer(r, area=None):
    """The summer water °F of the reaches r for the score of bigger trout: the estimate (water_aug), but where thermometers stood on the river itself
    what they read in July and August, between the sites by drainage and a third past the last ones (data/rivers_measured.csv: tools/trout_kinds/river_temps.py);
    without one, 66 at most on a cold river below a dam (tailwater, the fish score's own: tailwaters.py), of which the estimate knows nothing."""
    global _RIVERS
    F = np.array(_num(r, "water_aug") * 1.8 + 32, float)
    dam = np.array([isinstance(t, str) and bool(t.strip()) for t in r["tailwater"]], bool) if "tailwater" in r else np.zeros(len(r), bool)
    F = np.where(dam, np.minimum(F, 66), F)
    if _RIVERS is None:
        t = pd.read_csv(RIVERS) if os.path.exists(RIVERS) else pd.DataFrame(columns=["map", "creek", "sq_mi", "measured_f"])
        _RIVERS = {k: (np.log(q.sq_mi.to_numpy(float)), q.measured_f.to_numpy(float)) for k, q in t.sort_values("sq_mi").groupby(["map", "creek"])}
    if "creek" in r and _RIVERS:
        sq = np.log(np.maximum(np.nan_to_num(_num(r, "area_full_km2")) / 2.59, 0.01))
        at = r["area"].to_numpy(object) if area is None and "area" in r else [area] * len(r)
        for i, (a, c) in enumerate(zip(at, r["creek"])):
            q = _RIVERS.get((a, c))
            if q is not None and q[0][0] - 0.35 <= sq[i] <= q[0][-1] + 0.35:
                F[i] = np.interp(sq[i], *q)
    return F


def bigger_score(r, P, reg="East", model=None, own=None, words=None, sizes_=None, area=None, ribbons=None, one=None):
    """The score 0-100 for bigger trout on the reaches r: how surely browns or rainbows live there sets the most it can be, and how big they run takes
    it from there. P: {kind: chances}; own: which reaches have a survey or a list of their own; words: {kind: the words shown}; sizes_: measured().
      the most   "very likely" 100; "likely" (2 surveys of 3 or more find them) 76 to 100; "possible" and "not known" 25 at most; "unlikely" 5
      the least  where they are likely the size works above 20, so that a creek where they are only possible never stands above one where they are
                 likely, unless that one's water is too warm, too steep or too dry (the next line but one)
      size       of 100 creeks where they were measured, on how many they run smaller (the model file's "sizes"): 9 in 80, 12 in 98
      less       where the summer water is above 66 °F: a survey finds 50 of them on a stretch below 68 and 5 above (half at 74 °F, as in the
                 fish score; below a dam that releases cold water, not at all), on a steep creek, by the water's own terms (_water), and by Wyoming's
                 pounds of trout a mile (ribbons: a class or None for each reach, as in native_worth): 600 and more 1, 300 0.91, 50 0.79, 1 0.67;
                 0.85 on that map's creeks without a class
    one: a single kind by the same rules, its own chance and its own sizes (kind_score)"""
    m, n = (model or {}).get("bigger") or {}, len(r)
    ks = [one] if one else bigger_kinds(reg, P)
    if not ks:
        return np.full(n, np.nan)
    q = np.asarray(P[one], float) if one else bigger_chance(r, P, reg, model, np.ones(n, bool) if own is None else own, area)
    if words is not None:
        w = np.array([words[k] for k in ks], object)
        any_ = lambda x: (w == x).any(axis=0)
        q = np.where(any_("v"), np.maximum(q, 0.9), np.where(any_("l"), np.maximum(q, 2 / 3), np.where((w == "u").all(axis=0), np.minimum(q, 0.1), np.where((w != "u").sum(axis=0) < 2, np.minimum(q, 0.66), q))))
    most = np.interp(np.where(q < 2 / 3, np.minimum(q, 0.66), q), *(m.get("most") or BIG["most"]))       # (no step between: likely, or not)
    inch, _ = bigger_inches(r, reg, model, sizes_, ks)
    F, g = summer(r, area), _num(r, "gradient_pct")
    size_ = np.interp(inch, *(m.get("sizes") or [[5.5, 6.1, 6.6, 7.3, 8.6, 9.7, 10.5, 12, 15], [0, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.985, 1]]))
    if ribbons is not None and any(ribbons):
        size_ = size_ * np.array([0.4 + 0.6 * RIBBON_GOOD[x] if x in RIBBON_GOOD else 0.85 for x in ribbons])
    least = np.where(q >= 2 / 3, BIG["least"], 0)
    return np.where(np.isfinite(q), (least + (1 - least / 100) * most * size_) * _ip(F, *BIG["heat"]) * _ip(g, [0, 4, 10], [1, 1, 0.7]) * _water(r), np.nan)


def scaled(x, how):
    """The score 0-100 of a worth x: one scale for all maps (the model file's "scale": worths and the score each stands for, set so that about
    1 mile in 20 of all maps reaches 90 and hardly any 100: tools/trout_kinds/scale.py), never stretched to a map."""
    return 100 * np.clip(x, 0, 1) if not how else np.where(np.isfinite(x), np.interp(x, how["worth"], how["score"]), np.nan)


def native_score(r, p, reg="East", ribbons=None, model=None):
    return scaled(native_worth(r, p, reg, ribbons, model), ((model or {}).get("scale") or {}).get("native"))


def kind_score(r, k, p, reg="East", nat=("brook",), ribbons=None, model=None, words=None, sizes_=None, area=None):
    """The score 0-100 for one kind alone (the user, 2026-12-29: "different scores on each stream for different species"; Brook, Brown, Rainbow
    and Cutthroat beside Native and Bigger): how surely that kind lives there and how good the water is for it. Two scales, those the map
    has already, so that a creek never carries a third number: a small wild trout (brook trout everywhere, a kind native there) as
    native_score, with the chance p of this kind alone; browns and rainbows as bigger_score, by this kind's own chance, word and sizes."""
    if k == "brook" or k in nat:
        return native_score(r, p, "East" if k == "brook" else reg, ribbons if k != "brook" else None, model)
    return bigger_score(r, {k: p}, reg, model, None, None if words is None else {k: words}, sizes_, area, ribbons, one=k)


# ---- how big they were where somebody measured them ----
SIZES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "trout_sizes.csv")
SPAN_M = 1609.344          # a site's fish speak for its creek a mile each way


def measured(r, rows):
    """{(sid, kind): (inches, low, high, fish, year)}: the average size of the fish of 4 in and longer where a survey measured or weighed them
    (data/trout_sizes.csv), on the reaches r (sid, name, creek, lat, lon, mx, my, area_full_km2). A site speaks for the stretches of its own
    creek within a mile; a section (to_lat, to_lon) for the river between its ends. A site whose creek the map does not find by name within
    300 m of it is left out; the latest year wins."""
    import statestreams
    out, given = {}, statestreams.given(r)
    if not len(rows):
        return out
    lat, lon, area = _num(r, "lat"), _num(r, "lon"), _num(r, "area_full_km2")
    name, creek, sid = r.name.to_numpy(object) if isinstance(r.name, pd.Series) else r["name"].to_numpy(object), r.creek.to_numpy(object), r.sid.to_numpy(object)
    k = np.cos(np.radians(np.nanmean(lat))) if len(r) else 1.0
    far = lambda y, x: np.hypot((lat - y) * 111195, (lon - x) * 111195 * k)
    for w in rows.sort_values("year").itertuples():
        d = far(w.lat, w.lon)
        near_ = [i for i in np.where(d <= 2000)[0] if isinstance(name[i], str) and isinstance(w.water, str) and statestreams.calls(name[i], given[i], w.water)] if isinstance(w.water, str) and w.water else []
        near_ = near_ or [i for i in np.where(d <= 60)[0] if not (isinstance(w.water, str) and w.water)]
        if not near_:
            continue
        i = min(near_, key=lambda j: d[j])
        same = creek == creek[i] if isinstance(creek[i], str) else np.arange(len(r)) == i
        if np.isfinite(w.to_lat):
            e = np.where(same, far(w.to_lat, w.to_lon), np.inf).argmin()
            on = same & (area >= area[i] - 1e-6) & (area <= area[e] + 1e-6)
        else:
            on = same & (d <= SPAN_M)
            on[i] = True
        for j in np.where(on)[0]:
            out[(sid[j], w.kind)] = (w.inches, w.low, w.high, w.fish if w.fish == w.fish and w.fish is not pd.NA else np.nan, int(w.year))
    return out


# ---- what the map shows ----
CODE = {"brook": "b", "brown": "n", "rainbow": "r", "cutthroat": "c"}
LETTER = {"very likely": "v", "likely": "l", "possible": "p", "unlikely": "u", "not known": "x"}
RECENT = 10                # a find of the last ten years, or the state's own list, never reads "unlikely"
AGENCY = re.compile(r"\(([^()]*(?:\([^()]*\))?[^()]*)\)\s*$")
CUTTHROAT = {"snake river": "Snake River cutthroat trout", "yellowstone": "Yellowstone cutthroat trout", "coastal": "Coastal cutthroat trout",
             "lahontan": "Lahontan cutthroat trout", "paiute": "Paiute cutthroat trout", "colorado river": "Colorado River cutthroat trout",
             "bonneville": "Bonneville cutthroat trout", "westslope": "Westslope cutthroat trout"}


def region(states):
    """The region whose models a map reads: East where the brook trout is the native trout, Pacific where the rainbow is (the coast's, or
    the redband), Rockies where the cutthroat alone is."""
    import troutspecies
    nat = troutspecies.native(states)
    return "East" if "brook" in nat else "Pacific" if "rainbow" in nat else "Rockies"


def native_kinds(states):
    """The kinds native to the states of the map ("rainbow": the coast's own, and the redband)."""
    import troutspecies
    return [k for k in KINDS if k in troutspecies.native(states)]


def word(p, cuts, holds="vlu"):
    """The likelihood's word: v very likely, l likely, p possible, u unlikely, x not known (the chance says one the tests could not hold).
    holds: the words that kept their promise."""
    v, l, u = (c if w in holds else None for c, w in zip(cuts, "vlu"))
    if v is not None and p >= v:
        return "v"
    if l is not None and p >= l:
        return "l"
    if p >= 0.9 and v is None and l is None or p >= 2 / 3 and l is None:
        return "x"
    if p <= 0.1 and u is None:
        return "x"
    return "u" if u is not None and p <= u else "p"


def steady(s):
    """Whether three surveys or more were made and 9 of 10 found the kind (s: columns()'s "surveys")."""
    f = lambda c: np.nan_to_num(s[c].to_numpy(float)) if c in s else np.zeros(len(s))
    a, b = f("yes_n"), f("no_n")
    return (a >= 3) & (a >= 0.9 * (a + b))


def _miles(r, V, T, most=10):
    """Miles from each reach to the nearest survey that says yes or no to a kind of trout, most where none is nearer."""
    from scipy.spatial import cKDTree
    v = V.loc[V.index.isin(T.e[T.v.isin([0, 1])])]
    if not len(v) or "mx" not in r:
        return np.full(len(r), float(most))
    xy = np.nan_to_num(np.c_[_num(r, "mx"), _num(r, "my")], nan=1e9)
    return np.minimum(cKDTree(np.c_[v.x, v.y]).query(xy)[0] / 1609.344, most)


MANY, LEAST = 10, 0.25
# On creeks without a record "unlikely" gives way to "possible" on the maps where the surveys that sought trout, and found some, broke it (the model
# file's "sought": more than 1 creek in 5 had the kind); for brook trout up to this summer water only (°F): above it the word held
BROOK_WARM = 72.0


CROWD, TWICE = 100, 15
# Browns and rainbows last found more than FADED years before, fewer than MANY counted, on water no list names, were there again on 38 of 100 creeks
# (68; on 43 where the model gave them an even chance or more; browns or rainbows on 4 of 10 where both were such finds): "possible" at most. With
# MANY counted on 65 (26 creeks), brook trout on 73 (107).
FADED, FADED_P = 15, 0.45


def firm(p, most, how, yes_y, no_y, kind=None, last=np.nan, years=0, never=True):
    """The least a creek's own strong evidence says, whatever the model's word: a survey that counted MANY of the kind or more, or finds in two
    different years with none in vain, the last not older than TWICE years, or the state's list of wild trout streams naming it, and no later survey of
    every fish without it: "l" (likely). A last count of CROWD or more browns or brook trout in the last TWICE years: "v" (the next survey found them again on 93 of 100
    creeks, 35 of them, and on 98, 105; rainbows on 76). Where the model gives it less than one chance in four, "p" (possible): there the next survey
    found it on half of the creeks at most (tools/trout_kinds/own.py: elsewhere brook 92 %, brown 78 %, rainbow 83 % of the creeks with such a count; after two finds and
    none in vain 93, 80 and 81 % of 323, 146 and 122). None without such evidence. last: the latest find's count; years: how many it was found in; never: no
    survey was in vain."""
    seen, none = np.isfinite(yes_y), np.isfinite(no_y)
    if none and (not seen or no_y > yes_y):
        return None
    if last >= CROWD and kind in ("brown", "brook") and p >= LEAST and YEAR - yes_y <= TWICE:
        return "v"
    if not (most >= MANY or how == "wild" or years >= 2 and never and YEAR - yes_y <= TWICE):
        return None
    return "l" if p >= LEAST else "p"


def add_measured(V, T, H, r, sizes_):
    """V, T, H with the trout measured on the reaches r (measured()) as finds of their kind: where no survey on file tells of them that year."""
    if not sizes_:
        return V, T, H
    at = r.drop_duplicates("sid").set_index("sid")         # (06_map.py draws a reach that meets a lake in two pieces: Jackson, 2026-12-30)
    q = pd.DataFrame([(s, k, x[3], x[4], x[0], at.creek.get(s)) for (s, k), x in sizes_.items()], columns=["sid", "k", "n", "year", "inch", "creek"])
    q = q[q.creek.notna()]
    told_ = H.merge(T[T.v.ge(0)][["e", "k", "year"]], left_on="c", right_on="e")[["sid", "k", "year"]].drop_duplicates()
    q = q.merge(told_.assign(told=True), on=["sid", "k", "year"], how="left")
    n0, v, t, h = int(max([-1, *V.index])) + 1, [], [], []
    for (c, k, y, inch), g in q.groupby(["creek", "k", "year", "inch"]):
        if g.told.eq(True).any():
            continue
        i = n0 + len(v)
        w = at.loc[g.sid]
        v.append((i, float(w.mx.mean()), float(w.my.mean()), float(y), str(c).split("|")[-1], "trout measured there", g.sid.iloc[0], c))
        t.append((i, k, 1, g.n.iloc[0], False, "survey", float(y)))
        h += [(s, i) for s in g.sid]
    if not v:
        return V, T, H
    v = pd.DataFrame(v, columns=["c", "x", "y", "year", "water", "who", "sid", "creek"]).set_index("c")
    return (pd.concat([V, v]), pd.concat([T, pd.DataFrame(t, columns=["e", "k", "v", "n", "wild", "as", "year"])], ignore_index=True),
            pd.concat([H, pd.DataFrame(h, columns=["sid", "c"])], ignore_index=True))


def for_map(r, V, T, H, other, said, states, model, fed=None, state=None, area=None, sizes_=None):
    """The kinds of trout on the reaches r (the reach table's rows, one a sid, with creek, mx, my), a row each in their order: ns and bs, the
    scores for native and for bigger trout (None where the chance isn't known); kb, kn, kr, kc, those for one kind alone, where the map offers
    them; tk, the card's rows (map_kinds.js); chance_<kind>.
    V, T, H, other, said: see columns(). fed: {sid: (season, latest year)} of stocked water; state: each reach's state."""
    reg, nat, sizes = region(states), native_kinds(states), model.get("size", {})
    m_ = model.get(reg, {})
    r = r.reset_index(drop=True)
    V, T, H = add_measured(V, T, H, r, sizes_)
    n, fed = len(r), fed or {}
    state = np.asarray(state if state is not None else [states[0] if len(states) == 1 else None] * n, object)
    rows, P = [[] for _ in range(n)], {}
    warm = _num(r, "water_aug") * 1.8 + 32
    # why a kind isn't known: how far the nearest survey is that could tell (miles, 10 at most), and whether this creek has one of any kind
    asked, own_, near_ = {}, {}, _miles(r, V, T)
    for k in KINDS:
        if k not in m_:
            continue
        c = columns(r, k, V, T, H, other, said, m_[k]["rate"], open_=model.get("open", ()))
        p = P[k] = chance(c, m_[k])
        a, b = c["surveys"], c["others"]
        g = lambda q, col: q[col].to_numpy(float) if col in q else np.full(n, np.nan)
        yes_y, no_y, num, most, wild, photo_y, dna_y, fed_y = (g(a, "yes_y"), g(a, "no_y"), g(a, "n"), g(a, "most"), (a["wild"].eq(True).to_numpy() if "wild" in a else np.zeros(n, bool)),
                                                       g(b, "photo_y"), g(b, "dna_y"), g(b, "fed_y"))
        had = np.isfinite(yes_y) | np.isfinite(no_y) | np.array([x in ("wild", "native") for x in c["list"]], bool)       # (a record of its own: a survey, or the state's list)
        asked[k] = np.isfinite(yes_y) | np.isfinite(no_y)
        own_[k] = had
        swap = [{LETTER[a]: LETTER[b] for a, b in ((m_[k].get(n) or {}).get(area) or {}).items()} for n in ("swap", "swap_own")]       # words this map's creeks do not bear out
        keeps = [set(h.get("all", ())) | set(h.get(area, ())) if h else set("vlu") for h in (m_[k].get("holds"), m_[k].get("holds_own"))]
        blind = not m_[k].get("blind_ok", True)                          # no better than a guess on creeks without a record: they read "not known"
        sz = sizes.get(reg, {}).get(k)
        S = size(r, sz)
        st = m_[k].get("steady") or [None]
        always = steady(a) & (st[0] == "v" and area not in st[-1])
        yrs = g(a, "yes_yrs")
        listed_ = np.array([((said.get(x) or {}).get("kinds") or {}).get(k) in ("wild", "native") for x in r.sid], bool)
        faded = (k in ("brown", "rainbow")) & ~listed_ & (YEAR - yes_y > FADED) & ~(most >= MANY)
        p = P[k] = np.where(faded, np.minimum(p, FADED_P), p)
        for i, sid in enumerate(r.sid):
            l = said.get(sid) or {}
            how = l.get("kinds", {}).get(k)
            w = word(p[i], m_[k]["cuts_own"], keeps[1]) if had[i] else word(p[i], m_[k]["cuts"], keeps[0])
            if always[i]:
                w = "v"
            if w == "u" and (yes_y[i] >= YEAR - RECENT or how in ("wild", "native", "there")):
                w = "p"
            w = swap[int(had[i])].get(w, w)
            if w == "u" and not had[i] and area in (m_[k].get("sought") or ()) and not (k == "brook" and warm[i] > BROOK_WARM):
                w = "p"
            if blind and not had[i] and how is None:
                w = "x"
            if w == "x" and (np.isfinite(yes_y[i]) or np.isfinite(no_y[i])):              # no word of the model's holds here: what the last survey says of the next
                w = (m_[k].get("again" if np.nan_to_num(yes_y[i]) >= np.nan_to_num(no_y[i]) else "gone") or ["x"])[0] or "x"
            seen, on_wild = np.isfinite(yes_y[i]), how in ("wild", "native")
            if w == "x" and on_wild and not seen and not np.isfinite(no_y[i]):            # ... or what a survey finds on a creek so listed, with Wyoming's count of trout or without
                w = (m_[k].get("counted" if l.get("ribbon") else "listed") or ["x"])[0] or "x"
            if w in ("x", "p", "u", "l"):                                                 # the creek's own evidence before the model's word and a map's rule
                w = firm(p[i], np.nan_to_num(most[i]), how, yes_y[i], no_y[i], k, num[i], yrs[i], not np.isfinite(no_y[i])) or w
            if faded[i] and w in ("v", "l"):
                w = "p"
            if w == "x" and how in ("wild", "native", "there"):                           # the state names the kind here: at least "possible", a word that promises nothing
                w = "p"
            stock = np.isfinite(fed_y[i]) or (sid in fed and k != "cutthroat" and not (wild[i] or on_wild))
            from_ = ("n" if k in nat else "w") if wild[i] or on_wild or (seen and not stock) else "u" if stock and (seen or np.isfinite(photo_y[i])) else "n" if k in nat and not stock else ""
            ev = []
            if seen:
                ev.append("j" if yes_y[i] == SAMPLED else f"s{yes_y[i]:.0f}" + (f":{num[i]:.0f}" if num[i] > 0 else ""))
            if np.isfinite(no_y[i]) and (not seen or no_y[i] > yes_y[i]):
                ev.append("i" if no_y[i] == SAMPLED else f"z{no_y[i]:.0f}")          # (j, i: those samples found it, or other trout alone)
            if how:
                d = next((x for x in l["said"] if listed(x).get(k) == how), "")
                who = AGENCY.search(d)
                ev.append({"wild": "lw", "native": "ln", "there": "lt", "weak": "lk"}[how] + ":" + re.sub(r"[;,|]", " ", who.group(1) if who else "the state"))
            if np.isfinite(photo_y[i]) and not seen:
                ev.append(f"p{photo_y[i]:.0f}")
            if np.isfinite(dna_y[i]) and not seen:
                ev.append(f"d{dna_y[i]:.0f}")
            if np.isfinite(fed_y[i]):
                ev.append(f"f{fed_y[i]:.0f}")
            known = sz and from_ != "u" and w not in ("u", "x") and np.isfinite(S[i, 0]) and (sz["states"] == "all" or state[i] in sz["states"])
            z = [f"{x:.1f}" if known and np.isfinite(x) else "" for x in S[i]]
            if (sid, k) in (sizes_ or {}) and w != "u":                                   # measured on this creek: before any estimate
                inch, lo, hi, fish, year = sizes_[(sid, k)]
                z = [f"{inch:.1f}", *(f"{x:.1f}" if np.isfinite(x) else "" for x in (lo, hi)), ""]
                ev.append(f"m{year}" + (f":{int(fish)}" if np.isfinite(fish) else ""))
            sub = next((v for t, v in CUTTHROAT.items() if any(t in x.lower() for x in l.get("said", ()))), "") if k == "cutthroat" else ""
            rows[i].append((w, k, p[i], [CODE[k], w, from_, *z, "", ",".join(ev), sub]))
    any_ = np.any(list(asked.values()), axis=0) if asked else np.zeros(n, bool)
    for i in range(n):
        for w, k, _, f in rows[i]:
            if not asked[k][i] and w != "u" and (r.sid[i], k) not in (sizes_ or {}):
                f[8] = ",".join(x for x in (f[8], "o" if any_[i] else f"a:{near_[i]:.0f}") if x)
    nat_ = [k for k in nat if k in P]
    big_ = bigger_kinds(reg, P)
    rib = [((said.get(s) or {}).get("ribbon") or (None,))[0] for s in r.sid]
    ns = native_score(r, 1 - np.prod([1 - P[k] for k in nat_], axis=0), reg, rib, model) if nat_ else np.full(n, np.nan)
    words = {k: [next(w for w, k_, *_ in rows[i] if k_ == k) for i in range(n)] for k in big_}
    of_own = np.any([own_[k] for k in big_], axis=0) if big_ else np.zeros(n, bool)
    bs = bigger_score(r, P, reg, model, of_own, words, sizes_, area, rib)
    # (browns or rainbows likely, but not which: said on the row of the one with the better chance, "e"; not where all but one are "unlikely":
    # there it is that one's own word that counts)
    if big_:
        sure = bigger_chance(r, P, reg, model, of_own, area) >= 2 / 3
        for i in np.where(sure)[0]:
            if sum(words[k][i] != "u" for k in big_) > 1 and not any(words[k][i] in "vl" for k in big_):
                k0 = max(big_, key=lambda k: P[k][i])
                j = next(j for j, q in enumerate(rows[i]) if q[1] == k0)
                w, k, p_, f = rows[i][j]
                f[1], f[8] = "p", ",".join(x for x in (f[8], "e") if x)
                rows[i][j] = ("p", k, p_, f)
    # one kind alone (kind_score): none where the kind is "not known", and only on maps where it ranks creeks better than the fish score (the
    # model file's "kind_off": tools/trout_kinds/species.py --save; no such list, never tested: none)
    ones = {}
    for k in (P if "kind_off" in model else ()):
        if area not in model["kind_off"].get(CODE[k], ()):
            w_ = np.array([next(q[0] for q in rows[i] if q[1] == k) for i in range(n)], object)
            ones[k] = np.where(w_ == "x", np.nan, kind_score(r, k, P[k], reg, nat, rib, model, w_, sizes_, area))
    # (a score is not shown on a map where it did not rank the creeks better than the fish score: tools/trout_kinds/scores.py --save)
    ns, bs = (np.full(n, np.nan) if area in model.get(c, ()) else v for c, v in (("native_off", ns), ("bigger_off", bs)))
    order = {"v": 0, "l": 1, "p": 2, "x": 3, "u": 4}
    tk = []
    for i, sid in enumerate(r.sid):
        out = []
        # (the likeliest word first, a kind that the state lists as its wild or native water before the "possible" ones; within a word the native
        # trout, then the greater chance)
        listed_ = (said.get(sid) or {}).get("kinds", {})
        for w, k, _, f in sorted(rows[i], key=lambda q: (1.5 if q[0] == "x" and listed_.get(q[1]) in ("wild", "native") else order[q[0]], q[1] not in nat, -q[2])):
            s = ns[i] if k in nat and np.isfinite(ns[i]) else bs[i] if k in big_ else np.nan
            # ("Bigger" on the rows that it comes from: not beside "possible rainbows" where it is the browns that are likely)
            if w == "p" and k in big_ and not (k in nat and np.isfinite(ns[i])) and "e" not in f[8].split(",") and any(q[0] in "vl" or "e" in q[3][8].split(",") for q in rows[i] if q[1] in big_):
                s = np.nan
            if k in ones:                                                      # the kind's own score, the one its choice colours the map by
                s = ones[k][i]
            f[7] = "" if w in "ux" or not np.isfinite(s) else str(int(round(s)))
            out.append(";".join(f).rstrip(";"))
        b = (said.get(sid) or {}).get("ribbon")
        if b and out:                                                   # Wyoming's pounds of trout a mile, on the likeliest kind's row
            f = (out[0] + ";" * 9).split(";")[:10]
            f[8] = ",".join(x for x in (f[8], f"r:{b[1]} or more" if b[2] is None else f"r:{b[1]} to {b[2]}") if x)
            out[0] = ";".join(f).rstrip(";")
        if sid in fed:
            when, year = fed[sid][:2]
            ss = fed[sid][2] if len(fed[sid]) > 2 else None
            z = ";".join(f"{x:.1f}" for x in (sizes.get("stocked") or {}).get(state[i], ())) or ";;"          # (measured stocked fish of the state, where held)
            # (after the wild fish that are likely here: native, or wild by a survey or the state's list; before the kinds that are only possible)
            out.insert(sum(w in "vl" and (k in nat or f[2] == "w") for w, k, _, f in rows[i]), f"s;;s;{z};;{'' if ss is None or not np.isfinite(ss) else int(round(ss))};{'' if not year == year else f'f{year:.0f}'};{re.sub(r'[;|]', ',', when or '')}")
        tk.append("|".join(out))
    i_ = lambda v: [None if not np.isfinite(x) else int(round(x)) for x in v]
    return pd.DataFrame({"sid": r.sid, "ns": pd.Series(i_(ns), dtype=object), "bs": pd.Series(i_(bs), dtype=object), "tk": tk,
                         **{f"k{CODE[k]}": pd.Series(i_(v), dtype=object) for k, v in ones.items()}, **{f"chance_{k}": p.round(3) for k, p in P.items()}})


def short(tk):
    """A reach's rows (for_map's tk) for the page's creek list, a word a kind: its letter, how likely (v, l; V, L with a survey that found it here; p possible, P possible with a record of
    its own, M one measured there, E possible but it or the other bigger kind likely, F that and measured), wild (n native, w wild, u wild or stocked, - not known; s stocked) and its size in half inches where it is known: "bvn12 nPw s-s20".
    Unlikely and unknown kinds are left out."""
    out = []
    for t in (tk or "").split("|"):
        f = (t + ";" * 9).split(";")
        if f[0] == "s" or f[1] in ("v", "l", "p"):
            either = "e" in f[8].split(",")
            w = "-" if f[0] == "s" else (f[1].upper() if re.search(r"(?:^|,)(?:s\d|j\b|m\d)", f[8]) else f[1]) if f[1] != "p" else ("F" if either else "M") if re.search(r"(?:^|,)m\d", f[8]) else "E" if either else "P" if re.search(r"(?:^|,)(?:s\d|j\b|l[wnt]:)", f[8]) else "p"
            out.append(f[0] + w + (f[2] or "-") + (str(round(float(f[3]) * 2)) if f[3] else ""))
    return " ".join(out)


PARTS = ("visits", "told", "speaks", "others", "others_at")


def fish_samples(fish):
    """The stored samples of every fish that are visits to one place (11_context.py's fish_ev), as record_hits takes them."""
    import spread, troutdata
    f = fish[fish.geometry.notna() & ~fish.geometry.is_empty & ~fish.kind.isin(["GBIF record (coarse)", spread.SQUARE, troutdata.NOT_EXACT])]
    f = f[~f.kind.str.startswith("iNaturalist")].reset_index(drop=True)
    return f.assign(trout=True, lake=[bool(troutdata.lake_name(w)) for w in f.water], wild_brook=False, comid=np.nan)


def speaks(record_hits, s, fish):
    """record_hits (11_context.py) of the samples of every fish, asked once a place and name: which reaches a sample speaks for goes by
    those alone, and a site is sampled year after year. [sid, e], or None."""
    if not len(fish):
        return None
    import finds, troutdata
    g = pd.DataFrame({"w": fish.water.fillna("").astype(str), "x": fish.geometry.x.round(0), "y": fish.geometry.y.round(0), "seen": fish.kind.eq(troutdata.DOC_SEEN), "some": finds.somewhere(fish), "c": fish.comid.fillna(-1)})
    g["g"] = g.groupby(["w", "x", "y", "seen", "some", "c"]).ngroup()
    one = g.drop_duplicates("g")
    h = record_hits(s, fish.loc[one.index])
    if h is None:
        return None
    return h[["sid", "e"]].assign(g=h.e.map(one.g)).drop(columns="e").merge(g.reset_index(names="e")[["g", "e"]], on="g")[["sid", "e"]]


def save(folder, ev, hits, fish, fhits):
    """The visits, what they tell and which reaches they speak for, with the photos, DNA and stockings, as kinds_<part>.csv.gz."""
    at = lambda q: pd.DataFrame(q.drop(columns=[c for c in ("geometry", "extent") if c in q])).assign(x=q.geometry.x.values, y=q.geometry.y.values)
    none = pd.DataFrame(columns=["sid", "e"])
    hits, fhits = (pd.concat(h, ignore_index=True)[["sid", "e"]].drop_duplicates() if h else none for h in (hits, fhits))
    V, T, H = surveys(at(ev), at(fish), hits, fhits)
    t = told(ev)
    o = t[~t["as"].eq("survey") | t.v.eq(-1)]
    for n, q in zip(PARTS, (V.reset_index(), T, H, o, hits[hits.e.isin(o.e)])):
        q.to_csv(f"{folder}/kinds_{n}.csv.gz", index=False)


def read_saved(folder):
    """save()'s tables; None where 11_context.py has not written them."""
    if not all(os.path.exists(f"{folder}/kinds_{n}.csv.gz") for n in PARTS):
        return None
    V, T, H, o, ho = (pd.read_csv(f"{folder}/kinds_{n}.csv.gz", low_memory=False) for n in PARTS)
    return V.set_index("c"), T, H, (o, ho)


def missing(folder):
    """The files on_map() can't do without that aren't there: the model beside scripts/ and save()'s tables in folder."""
    return [p for p in (os.path.normpath(MODEL), *(f"{folder}/kinds_{n}.csv.gz" for n in PARTS)) if not os.path.exists(p)]


def on_map(s, folder, states, area=None, fed=None):
    """for_map() for the drawn reaches s (06_map.py's: sid, name, drainage, geometry and the reach table's columns), from the records saved
    in folder and the model in data/trout_kinds.json; and the words for the page. (None, {}) without either."""
    import geopandas as gpd
    from config import CRS
    gone = missing(folder)
    if gone:
        print(f"kinds of trout: none on this map; not there: {', '.join(gone)}")
        return None, {}
    V, T, H, other = read_saved(folder)
    model = json.load(open(MODEL))
    g = s.to_crs(CRS).reset_index(drop=True)
    m = g.geometry.interpolate(0.5, normalized=True)
    ll = gpd.GeoSeries(m.values, crs=g.crs).to_crs(4326)
    r = pd.DataFrame(g.drop(columns="geometry")).assign(creek=creek_of(g), mx=m.x, my=m.y)
    # the model reads how far north a creek is (water()), and the drawn reaches come without it: until 2026-12-30 every map was read as if at
    # 38 degrees north, while the tests, on the reach table, had the true one. Vermont's brook trout stood too low
    r["lat"], r["lon"] = ll.y.to_numpy(), ll.x.to_numpy()
    V["sid"] = place(V, g)
    V["creek"] = V.sid.map(dict(zip(r.sid, r.creek)))
    if os.path.exists(SAMPLES):
        z = pd.read_csv(SAMPLES)
        V, T, H = add_samples(V, T, H, r, z[z.state.isin(states)], CRS)
    w = f"{folder}/wild_trout_waters.gpkg"
    said = lists(g[[c for c in ("sid", "name", "name_by", "drainage", "geometry") if c in g]], gpd.read_file(w).to_crs(CRS)) if os.path.exists(w) else {}
    big = pd.read_csv(SIZES, dtype={"water": str}) if os.path.exists(SIZES) else pd.DataFrame()
    big = measured(r, big[big.state.isin(states)]) if len(big) else {}
    out = for_map(r, V, T, H, other, said, states, model, fed=fed, state=state_at(m) if len(states) > 1 else None, area=area, sizes_=big)
    nat = native_kinds(states)
    print(f"kinds of trout: {len(V):,} visits, {V.sid.notna().sum():,} on a drawn reach; native ({', '.join(nat)}) score 60+ on {int((pd.to_numeric(out.ns) >= 60).sum()):,} reaches, "
          f"bigger 60+ on {int((pd.to_numeric(out.bs) >= 60).sum()):,}")
    off = {c: 1 for c, key in (("n", "native_off"), ("g", "bigger_off")) if area in model.get(key, ())}
    big_ = [k for k in bigger_kinds(region(states)) if k in model.get(region(states), {})]
    one = "".join(CODE[k] for k in KINDS if f"k{CODE[k]}" in out)            # the kinds with a score of their own here
    return out, {**({"one": one} if one else {}), "native": " and ".join([k for k in nat[:-1]] + nat[-1:]) + " trout", "big": "".join(CODE[k] for k in big_), **({"off": off} if off else {})}


def state_at(points):
    """The state (two letters) each point lies in; the nearest one's where it lies in none (a shore)."""
    import geopandas as gpd, derive
    g = gpd.GeoDataFrame({"i": range(len(points))}, geometry=points.values, crs=points.crs).to_crs(derive.EQUAL_AREA)
    st = derive._state_outlines()
    st = st[st.intersects(gpd.GeoSeries([g.union_all().envelope], crs=g.crs).iloc[0])] if len(g) else st
    got = gpd.sjoin(g, st, predicate="within").drop_duplicates("i").set_index("i").STUSPS.reindex(range(len(points)))
    left = g[got.isna().to_numpy()]
    if len(left):
        got = got.fillna(gpd.sjoin_nearest(left, derive._state_outlines()).drop_duplicates("i").set_index("i").STUSPS)
    return got.to_numpy(object)
