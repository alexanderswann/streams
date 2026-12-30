"""The fish history of a creek for the maps' cards: the surveys and the stockings, by year and species, each with its
source (the user, 2026-12-28; 12b_facts.py). It stands outside every score: it reads what 11_context.py stored for the
map and nothing reads it but the card.

Surveys: context/fish_evidence.gpkg (every fish record of the agencies' own surveys), the DNA samples in
trout_evidence.gpkg, and all the years of USGS's brook trout counts (the trout records keep each site's latest). Left out,
since they are no survey at a known place: people's sightings (iNaturalist), museums' records (GBIF) and tables placed by
a creek's name alone. A survey is put on the creek it names: the nearest reach of that name within SAME_M; one that names
none, or lies by a creek the map has no name for, on the nearest reach within NEAR_M; one whose name and nearest creek
disagree on none. "No trout" is said only of a survey that took every fish it met (full).
Surveys of one creek within SITE_M in one year are one line: its species together, its brook trout the largest count.

Stockings: troutdata.stock_history(), every stocking of the states' dated reports with the line it was put on, by year:
the days stocked, the months and the species the report names. What a state's report doesn't give stays out of it (Virginia
and West Virginia: no numbers of fish; West Virginia: no species)."""
import difflib, os, re
import numpy as np, pandas as pd, geopandas as gpd, shapely
import waternames as wn

SAME_M, NEAR_M, SITE_M = 300.0, 100.0, 200.0
LINE_M, LINE_SHARE, OTHER_SHARE = 75.0, 0.5, 0.7               # a stocked line covers a reach: half of it within 75 m (as streamnames.py)
NO_SURVEY = re.compile(r"(?i)inaturalist|gbif|placed by|stocking|stocked|streamnet|fish seen")      # (the last: troutdata.DOC_SEEN, a sighting)
HYBRID = re.compile(r"tiger trout|splake|cutbow(?: trout)?")      # (stocked as trout; the species filter has no kind for them)
NOT_NAMED = "trout"                          # a trout record whose table names no species
WHO = (("VAFWIS", "Virginia DWR"), ("VA DWR", "Virginia DWR"), ("Shenandoah NP", "Shenandoah National Park"), ("WVDNR", "West Virginia DNR"),
       ("Monongahela", "Monongahela National Forest"), ("Eastern Ecological Science Center", "USGS and National Park Service"),
       ("Chesapeake Bay Program", "Chesapeake Bay Program"), ("eDNAtlas", "Forest Service eDNA"), ("EPA", "EPA"), ("NAWQA", "USGS"),
       ("Eastern Rivers and Mountains", "National Park Service"), ("National Park Service", "National Park Service"),
       ("Wild Fish Health", "Fish and Wildlife Service"))
BKT = {"Shenandoah Nat'l Park": "Shenandoah National Park", "VA Dept. Wildlife Resources": "Virginia DWR",
       "WV Dept. Natural Resources": "West Virginia DNR", "Clemson Univ.": "Clemson University"}


def who(kind):
    """the agency of a record's kind, in a few words"""
    for k, v in WHO:
        if k in kind:
            return v
    return re.sub(r"\s*\((?:copy|placed|brook)[^)]*\)|\s+(?:survey record|survey|observation|record)s?\b", "", kind).strip()


def _water(where):
    """a report's words for a stretch, for reading: "Jackson River Special Reg * " is "Jackson River, special regulation" """
    w = re.sub(r"\s*\*+|\s*-?\s*\(?Double stocking\)?", "", where).strip()
    w = re.sub(r"\bRt\.?\s*(?=\d)", "Route ", w)
    return re.sub(r"(?i),?\s+special reg(?:ulation)?s?\.?$", ", special regulation", w)


def _species(text):
    """the trout and salmon of a record's species, as the map names them"""
    import fishspecies
    out = set()
    for x in str(text or "").split(","):
        n = re.sub(r"\s*\(.*$", "", x.strip().lower())
        if n.startswith("wild trout"):
            out.add(NOT_NAMED)
        elif n and "seatrout" not in n and (HYBRID.fullmatch(n) or fishspecies.is_trout(n) and fishspecies.shown(n)):
            out.add(n)
    return out


def brook_counts(bounds):
    """USGS's brook trout counts of the southern Appalachians (doi 10.5066/P9DQID6G, public domain), every sample inside
    bounds (lon/lat): water, year, n, who, geometry; none where the file isn't kept"""
    import surveyfiles
    p = surveyfiles.user_file("usgs_se_brook_trout", ".csv")
    if not p:
        return None
    t = pd.read_csv(p, na_values=["NA"], low_memory=False)
    t = t[t.Longitude.between(bounds[0], bounds[2]) & t.Latitude.between(bounds[1], bounds[3])]
    if not len(t):
        return None
    n = t.filter(regex=r"^pass\d_(?:YOY|Adult)$").sum(axis=1, min_count=1)
    y = pd.to_datetime(t.SampleDate, errors="coerce", format="%m/%d/%Y").dt.year
    d = pd.DataFrame(dict(water=t.StreamName.fillna("").astype(str), year=y, n=n, who=t.Source.map(lambda s: BKT.get(s, s))))
    d["species"] = [{"brook trout"} if k > 0 else set() for k in n.fillna(0)]
    d["full"] = False              # (it counts brook trout alone: a 0 is no brook trout, whatever else was there)
    d = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(t.Longitude, t.Latitude), crs=4326)
    return d[d.n.notna() & d.year.notna()]


def surveys(ctx, crs, bounds):
    """the survey records of a map: water, year (NaN: not given), species (set), full, n (brook trout counted), who"""
    p = []
    for f in ("fish_evidence", "trout_evidence"):
        if not os.path.exists(f"{ctx}/{f}.gpkg"):
            continue
        g = gpd.read_file(f"{ctx}/{f}.gpkg")
        if f == "trout_evidence":        # (the rest of its surveys are fish_evidence's, or USGS's counts)
            g = g[g.kind.str.contains("eDNA")]
            g = g.assign(species=g.label.map(lambda s: "brook trout" if re.search(r"(?i)brook", str(s)) else ", ".join(
                re.findall(r"(?i)(?:brown|rainbow|cutthroat|bull|lake) trout", str(s)))), full=False)
        g = g[~g.kind.str.contains(NO_SURVEY)].to_crs(crs)
        sp = g.species.map(_species)
        keep = (sp.map(len) > 0) | g.full.fillna(False).astype(bool)
        p.append(gpd.GeoDataFrame(dict(water=g.water.fillna("").astype(str), year=pd.to_numeric(g.year, errors="coerce"), species=sp,
                                       full=g.full.fillna(False).astype(bool), n=np.nan, who=g.kind.map(who)), geometry=g.geometry.values, crs=crs)[keep.to_numpy()])
    b = brook_counts(bounds)
    if b is not None and len(b):
        p.append(b.to_crs(crs))
    if not p:
        return None
    s = pd.concat(p, ignore_index=True)
    s = s[s.geometry.notna() & ~s.geometry.is_empty]
    return s.assign(geometry=s.geometry.representative_point()).reset_index(drop=True)


_FORKS = {"n": "North", "s": "South", "e": "East", "w": "West", "m": "Middle"}


def _plain(w):
    """a survey table's short forms written out: "St. Marys River", "Thornton River, NF" """
    w = re.sub(r"\bSt\.?(?=\s+[A-Z])", "Saint", re.sub(r"\bMt\.?(?=\s)", "Mountain" if re.search(r"\bMt\.? Run", str(w)) else "Mount", str(w)))
    return re.sub(r"\b([NSEWM])(?:[Ff]\b|\.? ?F(?:or)?k\b)", lambda m: _FORKS[m.group(1).lower()] + " Fork", w)


def _spelled(w, n):
    """one name in two spellings: "Stoney Creek" and "Stony Creek", "Thorton River" and "Thornton River" """
    a, b = (" ".join(sorted(wn.words(x))) for x in (w, n))
    return min(len(a), len(b)) >= 8 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.88


def _opposed(a, b):
    """the names of two sides: "Moormans River (N. Fork)" and "South Fork Moormans River" """
    x, y = set(wn.words(_plain(a))), set(wn.words(_plain(b)))
    return any(u in x and v in y and u not in y or v in x and u in y and v not in y
               for u, v in (("north", "south"), ("east", "west"), ("left", "right"), ("upper", "lower")))


def _place(s, g):
    """per survey the reach it is on (-1: none), and why not"""
    pts = s.geometry.values
    tree = shapely.STRtree(g.geometry.values)
    a, b = tree.query(pts, predicate="dwithin", distance=SAME_M)
    d = shapely.distance(pts[a], g.geometry.values[b])
    c = pd.DataFrame(dict(a=a, b=b, d=d)).sort_values(["a", "d"])
    base = g.base.to_numpy()
    fits = {}
    def fit(w, n):
        if (w, n) not in fits:
            f = wn.fit(w, n) if n else None
            fits[w, n] = f is not None and f[0] <= 1
        return fits[w, n]
    out, why = np.full(len(s), -1), np.full(len(s), "no creek of the map near it", object)
    water = s.water.map(_plain).to_numpy()
    for i, q in c.groupby("a", sort=False):
        w = water[i]
        r, m = q.b.to_numpy(), q.d.to_numpy()
        named = [j for j in range(len(r)) if w and fit(w, base[r[j]])]
        if named:
            out[i], why[i] = r[named[0]], ""
        elif m[0] <= NEAR_M and (not w or not base[r[0]] or _spelled(w, base[r[0]])):
            out[i], why[i] = r[0], ""
        else:
            why[i] = "its creek's name is not the nearest creek's" if w and m[0] <= NEAR_M else why[i]
    return out, why


def build(g, ctx, stock, bounds):
    """g: the map's reaches (metric CRS; index 0..n-1 = its tile ids) with base (its creek's name) and creek (number, -1
    where it has none: streamnames._creeks_of). stock: troutdata.stock_history() or load_stock(). Returns dict(creeks, lines,
    notes): creeks [dict(ids, sites [(lon, lat, [(year or None, who set, species set or empty: no trout, or with n 0 no brook trout, n brook trout or None)])], lines
    [index])], lines [dict(ids, where, place, dh, state, who, years {year: (days, months mask, species, fish or None)}, since: the first month of the state's list)]"""
    key = np.where(g.creek >= 0, g.creek, -2 - np.arange(len(g)))          # (an unnamed reach is its own creek)
    notes, C = [], {}
    s = surveys(ctx, g.crs, bounds)
    if s is not None and len(s):
        r, why = _place(s, g)
        notes.append(f"surveys: {len(s):,} records, {int((r >= 0).sum()):,} on a creek of the map; not placed: "
                     + "; ".join(f"{k} {v:,}" for k, v in pd.Series(why[why != ""]).value_counts().items()))
        s = s.assign(r=r)[r >= 0]
        s["key"] = key[s.r.to_numpy()]
        ll = s.geometry.to_crs(4326)
        s["lon"], s["lat"] = ll.x.round(4), ll.y.round(4)
        for k, q in s.groupby("key"):
            xy, at = shapely.get_coordinates(q.geometry.values), []
            si = np.full(len(q), -1)
            for i in range(len(q)):                                        # sites: the first record's place, and all within SITE_M
                for j, c_ in enumerate(at):
                    if np.hypot(*(xy[i] - xy[c_])) <= SITE_M:
                        si[i] = j
                        break
                else:
                    si[i] = len(at)
                    at.append(i)
            sites = []
            for j, c_ in enumerate(at):
                h = []
                for y, z in q[si == j].groupby(q.year[si == j].fillna(-1)):
                    n = z.n.max()
                    h.append((None if y < 0 else int(y), sorted(set(z.who)), sorted(set().union(*z.species)), None if n != n or z.full.any() and n <= 0 else int(n)))
                sites.append((float(q.lon.iloc[c_]), float(q.lat.iloc[c_]), sorted(h, key=lambda v: -(v[0] or 0))))
            C[int(k)] = dict(sites=sites, lines=[])
    lines = []
    if stock is not None and len(stock):
        stock = stock.to_crs(g.crs)
        tree, ln = shapely.STRtree(g.geometry.values), g.length.to_numpy()
        lost, since = 0, stock.groupby("who").date.min().to_dict()
        # (one stretch under several names, "Special Reg", "Special Regulation* (Double stocking)", is one: its commonest)
        stock["line"] = pd.factorize(stock.geometry.to_wkb())[0]
        for (st, w, _, dh), q in stock.groupby(["state", "water", "line", "dh"], sort=False):
            wh, pl = q.groupby(["where", "place"]).size().idxmax()
            zone = q.geometry.iloc[0].buffer(LINE_M)
            c = tree.query(zone, predicate="intersects")
            cov = shapely.length(shapely.intersection(g.geometry.values[c], zone))
            on = cov >= LINE_SHARE * np.maximum(ln[c], 1)
            c, cov = c[on], cov[on]
            fits = np.array([g.base.iat[i] == w or bool(g.base.iat[i]) and wn.fit(w, g.base.iat[i]) is not None for i in c], dtype=bool)
            own = c[fits]
            if not len(own) and len(c):        # the map's name for it is another: where the line plainly follows one creek
                by = pd.Series(cov, index=g.base.iloc[c]).groupby(level=0).sum().drop("", errors="ignore")
                if len(by) and by.max() >= OTHER_SHARE * q.geometry.iloc[0].length and not _opposed(f"{w} {wh}", by.idxmax()):
                    own = c[(g.base.iloc[c] == by.idxmax()).to_numpy()]
            if not len(own):
                lost += 1
                continue
            years = {}
            d = pd.to_datetime(q.date.where(q.date.str.len() >= 10, q.date + "-01"), errors="coerce")
            for y, z in q.groupby(d.dt.year):
                sp = set().union(*(_species(re.sub(r"\s*[,;/&]\s*", ",", str(v))) for v in z.species))
                fish = pd.to_numeric(z.number, errors="coerce")
                years[int(y)] = (int(z.date.nunique()), int(sum(1 << (m - 1) for m in set(d[z.index].dt.month))), sorted(sp),
                                 int(fish.sum()) if fish.notna().all() and fish.sum() > 0 else None)
            lines.append(dict(ids=sorted(int(i) for i in own), where=_water(wh or w), place=pl, dh=bool(dh), state=st, who=who(q.who.iloc[0]), since=since[q.who.iloc[0]][:7], years=years))
            for k in set(key[own]):
                C.setdefault(int(k), dict(sites=[], lines=[]))["lines"].append(len(lines) - 1)
        notes.append(f"stockings: {len(stock):,} on {len(lines)} waters" + (f"; {lost} waters lie on no creek of the map" if lost else ""))
    by = pd.Series(np.arange(len(g))).groupby(key).indices
    return dict(creeks=[dict(ids=[int(i) for i in by[k]], **v) for k, v in sorted(C.items())], lines=lines, notes=notes)


def save_stock(h, ctx):
    """troutdata.stock_history() beside the map's other context: its lines once (stock_history.gpkg), its rows as a table"""
    for f in ("stock_history.gpkg", "stock_history.csv"):
        if os.path.exists(f"{ctx}/{f}"):
            os.remove(f"{ctx}/{f}")
    if not len(h):
        return
    k = pd.factorize(h.geometry.to_wkb())[0]
    first = pd.Series(k).drop_duplicates().index
    gpd.GeoDataFrame(dict(line=k[first]), geometry=h.geometry.values[first], crs=h.crs).to_file(f"{ctx}/stock_history.gpkg")
    pd.DataFrame(h.drop(columns="geometry")).assign(line=k).to_csv(f"{ctx}/stock_history.csv", index=False)


def load_stock(ctx):
    if not os.path.exists(f"{ctx}/stock_history.csv"):
        return None
    t = pd.read_csv(f"{ctx}/stock_history.csv", dtype=dict(species=str, where=str, place=str, date=str), keep_default_na=True)
    t = t.assign(**{c: t[c].fillna("") for c in ("species", "where", "place")})
    g = gpd.read_file(f"{ctx}/stock_history.gpkg").set_index("line").geometry
    return gpd.GeoDataFrame(t.drop(columns="line"), geometry=g.reindex(t.line).values, crs=g.crs)
