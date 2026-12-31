"""How far a record of trout speaks along its creek (11_context.py's trout_attrs).

A find counts for the creek of its name up to 3.1 miles from its site (record_hits). It does not speak past a survey that
took every fish, in the same year or later, and found no trout: not for the piece that survey sampled, nor for those
beyond it (answered; 2026-12-29). Rock Run in Pine Creek gorge: brook trout at river mile 2.14, no
fish at all 1,000 ft below on the same day in 2005, under a mine's drainage; the find had made the mile and a half
below trout water.
"""
import collections, heapq
import numpy as np, pandas as pd
from shapely.geometry import Point

FAR_M = 12000       # along the creek: more than any record goes (5 km in a straight line)
SAME_M = 50         # two records this near each other on one piece were taken at one place
DNA_KM2 = 51.8      # 20 sq mi: DNA alone raises no bigger stream (adrift)
BY_LINE = 1.15      # where the drawn lines do not meet (a lake between): a survey on the same creek is between where the way
                    # over it is no more than this much longer


def network(s):
    """{sid: {sid it meets: metres from middle to middle}} by the pieces' ends."""
    ends, near = collections.defaultdict(set), collections.defaultdict(dict)
    for sid, g in zip(s.sid, s.geometry):
        for line in getattr(g, "geoms", [g]):
            for c in (line.coords[0], line.coords[-1]):
                ends[round(c[0]), round(c[1])].add(sid)
    long = dict(zip(s.sid, s.geometry.length))
    for v in ends.values():
        for a in v:
            for b in v - {a}:
                near[a][b] = (long[a] + long[b]) / 2
    return near


def ways(near, home):
    """{sid: the piece before it on the way from home}, as far as FAR_M."""
    far, came, todo = {home: 0.0}, {home: None}, [(0.0, home)]
    while todo:
        d, a = heapq.heappop(todo)
        if d > far[a]:
            continue
        for b, m in near[a].items() if a in near else ():
            if d + m <= FAR_M and d + m < far.get(b, np.inf):
                far[b], came[b] = d + m, a
                heapq.heappush(todo, (d + m, b))
    return came


def answered(s, h, ev, none, find):
    """Which rows of h (record_hits': sid, e the record's index in ev, year) are finds (find: a mask) carried to a piece
    that a survey with no trout (none: a mask) of the same year or later sampled, or that lies beyond that survey's site. A find on
    its own piece always speaks there. A record that names its NHDPlus line and no point is carried nowhere."""
    out = np.zeros(len(h), bool)
    none, find = np.asarray(none, bool), np.asarray(find, bool)
    if not none.any() or not find.any():
        return out
    geom, name = dict(zip(s.sid, s.geometry)), dict(zip(s.sid, s["name"]))
    comid = ev.comid.notna() if "comid" in ev else pd.Series(False, index=ev.index)
    def homes(rows):
        """{record: the pieces it was taken on}: the nearest it counts for, or all on its NHDPlus line."""
        return {e: set(v) if comid[e] else {min(v, key=lambda k: geom[k].distance(ev.geometry[e]))}
                for e, v in rows.groupby("e").sid.agg(list).items()}
    at_none = homes(h[none])
    n = pd.DataFrame(dict(e=list(at_none), year=[ev.year[e] for e in at_none], x=[ev.geometry[e].x for e in at_none], y=[ev.geometry[e].y for e in at_none]))
    near, came = None, {}
    row = pd.Series(np.arange(len(h)), index=h.index)
    for e, g in h[find].groupby("e"):
        if comid[e] or len(g) < 2:
            continue
        p, year = ev.geometry[e], ev.year[e]
        c = n[(n.year >= year) & (np.hypot(n.x - p.x, n.y - p.y) <= FAR_M)]
        if not len(c):
            continue
        near = near or network(s)
        home, = homes(g).get(e)
        if home not in came:
            came[home] = ways(near, home)
        back, sites = came[home], [(ev.geometry[k], at_none[k]) for k in c.e]
        on = set().union(*(v for _, v in sites))
        for sid, i in zip(g.sid, row[g.index]):
            if sid == home:
                continue
            if sid in on:
                out[i] = True
            elif sid in back:
                way = [sid]
                while back[way[-1]] is not None:
                    way.append(back[way[-1]])
                out[i] = bool(on & set(way[:-1])) or _on_the_way(geom, home, geom[way[-2]], p, [q for q, v in sites if home in v])
            else:
                d = geom[sid].distance(p)
                out[i] = _on_the_way(geom, home, geom[sid], p, [q for q, v in sites if home in v]) or any(
                    home not in v and name[sid] in {name[k] for k in v} and q.distance(p) + geom[sid].distance(q) <= BY_LINE * d
                    for q, v in sites)
    return out


ALONE_M = 1609      # a mile: a find this near on the same creek, of whatever year, and a survey with none does not speak alone


def alone(s, told, none, hits, fed=()):
    """{sid: year}: where a survey that took every fish found no trout (told: record_hits' rows without the finds a later survey answered;
    none: their mask; the latest year from RECORDS_SINCE on) and no record of trout is known at all: none of any kind on the piece's card (a
    survey, a stocking, a catch, a sighting, DNA), and no stored find, of whatever year, within a mile of the piece on the same creek
    (hits: pairs of record_hits' rows and the records they index; the finds answered since and those kept for the species line are in them). fed: pieces of a creek that is stocked, on whatever stretch.
    What scoring.none_factor marks down. A record that names its NHDPlus line and no point counts for all of that line."""
    from troutspecies import RECORDS_SINCE
    year = told[none & (told.year >= RECORDS_SINCE)].groupby("sid").year.max()
    known = set(told.sid[told.trout.astype(bool)]) | set(fed)
    geom = dict(zip(s.sid, s.geometry))
    for h, ev in hits:
        if h is None or not len(h):
            continue
        line = ev.comid.notna() if "comid" in ev else pd.Series(False, index=ev.index)
        for k, e in zip(*(h.loc[h.trout.astype(bool) & h.sid.isin(set(year.index) - known), c] for c in ("sid", "e"))):
            if line[e] or geom[k].distance(ev.geometry[e]) <= ALONE_M:
                known.add(k)
    return year[~year.index.isin(known)].astype(int).to_dict()


def _on_the_way(geom, home, onward, p, sites):
    """Whether one of the sites on the find's own piece lies between the find (p) and the piece's end that meets onward."""
    g = geom[home]
    if not sites or g.geom_type != "LineString":
        return False
    first = Point(g.coords[0]).distance(onward) <= Point(g.coords[-1]).distance(onward)
    left = lambda q: g.project(q) if first else g.length - g.project(q)
    return any(left(q) < left(p) - SAME_M for q in sites)


def adrift(s, h, ev, dna, km2):
    """Which rows of h (as in answered) are DNA (dna: a mask) that says too little of its stream: DNA drifts down from the creeks
    above, so in a river it need not mean that trout live there. km2: {sid: its whole drainage}. Measured on the 14 maps
    (2026-12-29), DNA of a trout beside a survey that caught or counted fish on the same creek within a mile and 5 years: the
    nets had trout at 17 of 18 tests under 5 sq mi and 12 of 12 at 5 to 20, at the one test between 20 and 50, and at 11 of 16
    over 50 (Piru Creek, 295 to 372 sq mi). Within 3.1 miles, as far as a find speaks, and 10 years: 44 of 45 under 20, 2 of 2 and
    25 of 35. So a test counts where nets bear out 9 in 10 and there are enough to say so: taken on 20 sq mi or less, for the pieces
    of 20 sq mi or less. By summer water temperature: 30 of 31 up to 72 F, Piru Creek's 11 of 16 above it, the same streams again."""
    out = np.asarray(dna, bool).copy()
    if out.any():
        geom, small = dict(zip(s.sid, s.geometry)), {k for k, v in km2.items() if v <= DNA_KM2}
        at = {e: min(v, key=lambda k: geom[k].distance(ev.geometry[e])) for e, v in h[out].groupby("e").sid.agg(list).items()}
        out &= ~np.array([k in small and at.get(e) in small for k, e in zip(h.sid, h.e)], bool)
    return out


HERE_M = 300        # a record this near a drawn line is on that creek (record_hits' nearest reach)
SITE_M = 100        # ... and this near another record, at its place
NO_REASON = "no reason known"
TOLD_BY = "another survey of its creek that year is told, with all its trout"
NOT_DRAWN = "a survey of a creek that this map does not draw"


def left_out(s, ev, hits, cards, fish, names_trout, why, side_stream, lake_name):
    """The stored finds of trout on the creeks the map draws (s: sid, name, geometry) that no card names, one row each with the
    reason: so that none is lost unseen (2026-12-29: 632 samples of the University of Wyoming's were kept for the species line, and a
    creek with cutthroat in 2015 said that a survey of 2005 found no trout). ev: the trout records; hits: record_hits' rows (sid, e)
    of every reach; cards: {sid: the card's records of trout}; fish: every stored sample (kind, water, year, species);
    names_trout(species), why(kind), side_stream(water), lake_name(water): troutdata's. A reason nobody gave is NO_REASON."""
    import shapely, troutspecies
    from waternames import one_creek
    out = []
    def near(g):
        """The index in s of the nearest drawn reach within HERE_M of each, -1 for none."""
        n = np.full(len(g), -1)
        if len(g):
            (i, j), d = s.sindex.nearest(g.geometry, max_distance=HERE_M, return_all=False, return_distance=True)
            n[i] = j
        return n
    t = ev[ev.trout & ~ev.kind.str.contains("stocking") & ev.geometry.notna()]
    by = hits.groupby("e").sid.agg(list) if len(hits) else pd.Series(dtype=object)
    drawn = {(w, l) for w, l in zip(t.water[t.index.isin(by.index)], t.label[t.index.isin(by.index)])}
    for (i, r), n in zip(t.iterrows(), near(t)):
        if n < 0 and i not in by.index:
            continue
        on = by.get(i, [])
        said = [cards.get(k) for k in on]
        if any(isinstance(c, str) and (str(r.label) in c or r.kind == "iNaturalist" and "iNaturalist" in c) for c in said):
            continue
        # (a survey that gives no place stands at several points of its creek: those on a stretch the map draws speak for it)
        some = i not in by.index and getattr(r, "somewhere", False) == 1
        if some and (r.water, r.label) in drawn:
            continue
        reason = ("a lake's" if r.lake else "the card names newer records" if any(isinstance(c, str) for c in said)
                  else "a creek's own tributary that the map does not draw" if side_stream(r.water) is not None
                  else NOT_DRAWN if some
                  else "a sighting more than 500 ft from the creek" if r.kind in ("iNaturalist", "fish seen (document)") else NO_REASON)
        out.append((r.kind, r.water, r.year, r.label, r.geometry, n, reason))
    f = fish[[names_trout(x) for x in fish.species]] if len(fish) else fish
    f = f[near(f) >= 0] if len(f) else f
    if len(f):
        # (a survey that caught stocked trout alone is told as that)
        k = ev[ev.trout & (~ev.kind.str.contains("stocking") | ev.kind.str.startswith("stocking (fish in a")) & ev.geometry.notna()]
        # (a sample known by its creek and a square, near: within that of its place a record of that creek is at it, as told_once has it.
        # Wyoming's surveys in MARIS are the University of Wyoming's: 95 of them stood here with no reason, 2026-12-30)
        far = np.maximum(pd.to_numeric(f["near"], errors="coerce").fillna(SITE_M).to_numpy(float), SITE_M) if "near" in f else np.full(len(f), float(SITE_M))
        a, b = k.sindex.query(f.geometry, predicate="dwithin", distance=far)
        site = shapely.distance(f.geometry.values[a], k.geometry.values[b]) <= SITE_M
        if (far > SITE_M).any():
            here = site.copy()
            here |= np.array([not h and one_creek(w, v) for h, w, v in zip(here, f.water.to_numpy()[a], k.water.to_numpy()[b])], bool)
            a, b, site = a[here], b[here], site[here]
        same = k.year.to_numpy(float)[b] == f.year.to_numpy(float)[a]
        newer = k.year.to_numpy(float)[b] > f.year.to_numpy(float)[a]
        # (one known by its creek alone, near: NAMED_M: another survey there tells of it only where it names every trout of it, as
        # troutdata._not_told_again has it; its own record stands at its place. Two such stood here with no reason, and a third was lost in
        # earnest, 2026-12-31)
        whole = far[a] >= NAMED_M
        kinds = lambda species: {n for x in str(species).split(", ") if names_trout(x) for n in troutspecies.named(x)}
        def by_all(on):
            """Which of f the records at `on` tell of, every trout of it."""
            names = {}
            for i, j in zip(a[on], b[on]):
                names[i] = names.get(i, set()) | set(troutspecies.named(str(k.label.iat[j])))
            return {i for i, v in names.items() if kinds(f.species.iat[i]) <= v}
        told, later, other = set(a[same & ~whole]) | by_all(same & whole & site), set(a[newer]), by_all(same & whole)
        for k, (r, n) in enumerate(zip(f.itertuples(), near(f))):
            if k in told:
                continue
            reason = (TOLD_BY if k in other else "a newer find at its place is told" if k in later else "a lake's" if lake_name(r.water)
                      else why(r.kind) or ("its source gives no year" if pd.isna(r.year) else NO_REASON))
            out.append((r.kind, r.water, r.year, r.species, r.geometry, n, reason))
    o = pd.DataFrame(out, columns=["kind", "water", "year", "record", "geometry", "n", "why"])
    o["sid"] = [s.sid.iat[n] if n >= 0 else None for n in o.n]
    o["creek"] = [s["name"].iat[n] if n >= 0 else None for n in o.n]
    return o.drop(columns="n")


NAMED_M, BY_M, ALONG_M = 5000, 300, 1500             # record_hits' own: a survey counts for the creek of its name within 5 km of its
                                                     # place; else for the reach it lies by, and that creek within 1.5 km
_GENERIC = {"creek", "canyon", "wash", "river", "ck", "cyn"}


def somewhere(rec):
    """Which records stand at a place taken from the line of the creek they name, the survey giving none (troutdata._on_creeks): where the
    map draws no reach of that creek, theirs is a nameless reach on that line (SITE_M), never the next creek's."""
    return rec["somewhere"].eq(1).to_numpy(bool) if "somewhere" in rec else np.zeros(len(rec), bool)


def near_creek(s, rec):
    """Which reaches of s (sid, name; metric) lie on the creek a record of rec (water: the creek it names; geometry) was made on, and
    how far off: (positions in s, positions in rec, metres). The rule is that of 11_context.py's record_hits for a survey, whose trout
    records are its answer; this one takes any record, for what a card says of the surveys near it (measuredwords.surveyed)."""
    import difflib
    import shapely, statestreams
    from waternames import long_name, one_creek, short_name, side_stream
    norm = lambda n: " ".join(sorted(long_name(n).replace("secco", "seco").split()))
    raw = s["name"].fillna("").to_numpy(object)
    name = np.array([norm(n) for n in raw], object)
    geom = s.geometry.values
    given, called = statestreams.given(s), name       # (a name from a state's lines alone: statestreams.lands)
    name = np.where(given, "", name)
    p = pd.DataFrame(dict(water=rec.water.fillna("").astype(str).to_numpy(), x=rec.geometry.x.to_numpy().round(1), y=rec.geometry.y.to_numpy().round(1), some=somewhere(rec)))
    site = p.groupby(["water", "x", "y", "some"], sort=False).ngroup().to_numpy()
    first = p.drop_duplicates(["water", "x", "y", "some"]).reset_index(drop=True)
    pts = shapely.points(first.x, first.y)
    a, b = shapely.STRtree(geom).query(pts, predicate="dwithin", distance=NAMED_M)
    d = shapely.distance(pts[a], geom[b])
    o = np.argsort(a, kind="stable")
    a, b, d = a[o], b[o], d[o]
    cut = np.searchsorted(a, np.arange(len(first) + 1))
    said, alike = {}, {}

    def like(n, want):
        if (n, want) not in alike:
            c = set(n.split()) - _GENERIC
            alike[n, want] = difflib.SequenceMatcher(None, n, want).ratio() >= 0.85 or len(c) >= 2 and c <= set(want.split()) - _GENERIC
        return alike[n, want]
    at = [[], [], []]
    for i, w in enumerate(first.water):
        r, m = b[cut[i]:cut[i + 1]], d[cut[i]:cut[i + 1]]
        if not len(r):
            continue
        n, j = name[r], int(np.argmin(m))
        if w not in said:
            said[w] = norm(w), side_stream(w) is not None
        want, side = said[w]
        if side:             # another creek's tributary with no name of its own: the reach without a name that it lies by
            q = np.flatnonzero((m <= BY_M) & (n == ""))
            sel = q[np.argmin(m[q])][None] if len(q) else q
        else:
            here, ok = set(n) - {""}, set()
            if want in here:
                ok = {want}
                if m[j] <= SAME_M and m[n == want].min() > 100 and n[j] and like(n[j], want):
                    ok.add(n[j])          # (the site lies on what the map calls by a name like it)
            elif want:
                ok = {x for x in {name[k] for k in r[m <= BY_M]} - {""} if short_name(raw[r[n == x][0]], w)}
                ok = {max(ok, key=len)} if ok else {x for x in here if like(x, want)}
            sel = np.flatnonzero(np.isin(n, list(ok))) if ok else np.array([], int)
            if not len(sel) and m[j] <= (SITE_M if first.some[i] else BY_M):
                sel = np.flatnonzero((m <= ALONG_M) & (n == n[j])) if n[j] else np.array([j])
        if given[r].any() and not side:
            by = lambda v: np.array([x != "" and (x == want or like(x, want)) for x in v], bool)
            its = given[r] & np.array([x != "" and (x == want or one_creek(x, want)) for x in called[r]], bool)
            its &= (called[r] == want) | (not (its & (called[r] == want)).any())
            on = np.isin(np.arange(len(r)), sel)
            sel = np.flatnonzero(statestreams.lands(geom[r], m, its, on & by(n), on))
        at[0].append(r[sel]), at[1].append(np.full(len(sel), i)), at[2].append(m[sel])
    if not at[0]:
        return np.array([], int), np.array([], int), np.array([])
    r, i, m = (np.concatenate(x) for x in at)
    # (each site's records)
    recs = pd.Series(np.arange(len(site))).groupby(site).agg(np.array)
    n_ = recs.map(len).to_numpy()[i]
    return np.repeat(r, n_), np.concatenate([recs[k] for k in i]) if len(i) else i, np.repeat(m, n_)


def told(recs, far, room=3):
    """The records a card has room for, newest first (recs: label, year, sorted newest first; far: those of a survey whose place on the
    creek nobody gives). Such a survey never takes the line of one made here (the Teton River's 2021 count of 370 cutthroat a mile gave
    way to a list of kinds; 2026-12-30): it fills what room is left, and is told beside a full card only where it is newer than all."""
    far = np.asarray(far, bool)
    here, away = recs[~far], recs[far]
    out = list(dict.fromkeys(here.label))[:room]
    more = [x for x in dict.fromkeys(away.label) if x not in out]
    newer = len(away) > 0 and not here.year.max() >= away.year.max()
    return out + more[:max(room - len(out), int(newer))]
