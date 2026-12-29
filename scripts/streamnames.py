"""Names an agency gives to stretches of a river and to creeks, for the maps' cards, labels and search (12b_facts.py; the
user, 2026-12-28, of the sandbox's section names: "i like these a lot"). The rule is the same everywhere: an agency's own
map of its waters names each line, and what it says is laid on the map's reaches by where the line runs. No name is
typed in by hand, so a name that is only local (no agency uses it) can't come in.

One reader a state in READERS gives the agency's lines: name (as the agency writes it), county, cls (its class of
water), extent (its words for the stretch), geometry. What becomes of a line (read()):
  section   its name says more than the river's own: words in brackets or after the stream word ("Jackson River (Hidden
            Valley)", "Pedlar River Upper"), or its class is one the agency describes with a start and an end (CLASS:
            delayed harvest, special regulation, catch and release): a named stretch, on the reaches under the line
  other     the agency's name for a creek is not the map's (USGS's): "Runnett Bag Creek", the map's Rennet Bag Creek;
            also for a creek the map has no name for
  which     the map has several creeks of the name in different places: the agency's name with its county, "Mill Creek
            (Rockbridge)", for the whole creek
A line whose name says nothing new gives nothing. The brackets' words that name the fork itself ("Moormans River, NF") or
its county ("South River (Rockbridge)") are no stretch.

Where the agency's stocking schedule names the same line in plainer words (stock_history), the schedule's name is shown
and the layer's kept as another name for the search ("Roanoke River (GHP)": "Roanoke River (Green Hill Park)").

A reach is in a section where half or more of it runs within NEAR_M of the agency's line, so a section's ends on the map
are the nearest breaks between reaches, not surveyed points. A reach that runs on past the stretch's end is in `partly`,
with how much of it is in the stretch: a stretch can carry its own rules, so the card says it there.

States whose agency publishes named stretches the same way (2026-12-28; only VA and WV are read):
  PA  PFBC's stocked trout sections (WtrName, section limits in words)     NC  NCWRC's Public Mountain Trout Waters
  NY  DEC's stocked and trout stream reaches (names, reach codes)          CT  DEEP's trout management areas
  GA  the DNR's stocked and delayed harvest sections                       TN  TWRA's stocked sites (points, no lines)
  VT  Fish & Wildlife's stocking list names the stretch in words, no lines NJ  the stocked streams layer (names, no stretches)
  CA, OR, WA, ID, WY  waters by name, or sites; stretches only in the regulations' text
"""
import re, html
import numpy as np, pandas as pd, geopandas as gpd, shapely
import waternames as wn
import netfetch

UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
NEAR_M = 75.0          # a reach (half of it) this near the agency's line runs under it (the lines are drawn from 1:24,000 maps)
IN_SHARE = 0.5
PART_M = 160.0         # a reach with more than this (0.1 mile) of it outside the agency's stretch is only partly in it: the card says so
OTHER_SHARE = 0.7      # a name unlike the map's needs this much of the line on the creek, and of the creek's reach by the line
FAR_M = 8000.0         # two creeks of a name this far apart are two creeks, not one river cut by a lake or the map's edge
TOUCH_M = 650.0        # reaches of one name this near are one creek (mapsearch.TOUCH_DEG)
CLASS = {"DH": "Delayed Harvest", "SR": "Special Regulation", "CR": "Catch and Release", "FF": "Fee Fishing", "YTH": "Youth Only",
         "FFO": "Fly Fishing Only"}

VA_LAYER = "https://services.dwr.virginia.gov/arcgis/rest/services/Projects/TroutApp/MapServer/1/query"
VA_PAGES = {"SR": "https://dwr.virginia.gov/fishing/trout/special-regulation-trout-waters/",
            "DH": "https://dwr.virginia.gov/fishing/trout/delayed-harvest-waters/"}
VA_MAP = "https://dwr.virginia.gov/fishing/trout-fishing-map/"
WV_LAYER = ("https://services9.arcgis.com/SQbkdxLkuQJuLGtx/ArcGIS/rest/services/West_Virginia_Stocked_Trout_Streams/"
            "FeatureServer/33/query")
WV_PAGE = "https://wvdnr.gov/fishing/fish-stocking/"


def _layer(url, key, what):
    """an ArcGIS layer's features as the server gives them (GeoJSON, WGS84), its last good copy when it can't be read"""
    def fetch():
        r = netfetch.get(url, headers=UA, timeout=(20, 180), params=dict(where="1=1", outFields="*", outSR=4326, f="geojson"))
        f = r.json().get("features") or []
        if not f:
            raise RuntimeError(f"{what}: no features")
        return f
    return gpd.GeoDataFrame.from_features(netfetch.last_good(key, fetch, what), crs=4326)


def page_lines(page):
    """a page's words, a paragraph a line"""
    m = re.search(r"(?s)<main.*?</main>", page)
    s = re.sub(r"(?s)<(script|style|nav|footer).*?</\1>", " ", m.group(0) if m else page)
    s = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"</(p|li|tr|h\d|div)>|<br ?/?>", "\n", s)))
    return [x for x in (re.sub(r"[ \t\xa0]+", " ", y).strip() for y in s.split("\n")) if x]


_MI = r"(?:approximately |about )?[\d.]+[ -]miles?"
_STOP = re.compile(r"[.;:](?:\s|$)| located | in the City| and also | and was | and (?:its|all|in) |, including|, just ")
def ends(text):
    """(start, end, length) an agency's words give a stretch, None where they give none: the places alone, not its
    sentences. "from A downstream 2.7 miles to B"; "from A downstream 1.2 miles"; "upstream from A"; "within A"."""
    t = re.sub(r"\s+", " ", text).replace("U.S.", "US")
    t = re.sub(r"\b(Rt|Rd|St|Ave|Mt|Jct|N|S|E|W|F)\.(?=\s)", r"\1", t)         # (short forms: no sentence ends there)
    t = t.split(". ")[0]
    n = re.search(rf"(?:down|up)stream,? ({_MI})|({_MI}) (?:down|up)stream|({_MI}) (?:special |trophy |trout |long )*(?:portion|section|stretch)", t)
    n = re.sub(r"^approximately ", "about ", next(x for x in n.groups() if x).replace("-mile", " mile")) if n else None
    n = re.sub(r"mile$", "miles", n) if n and not re.search(r"\b1 mile$", n) else n
    def cut(x):
        x = re.sub(r"\s*[(\[].*$", "", re.sub(r"\s*\([^)]*\)(?= (?:Bridge|Dam|Road|and )\b)", "", _STOP.split(x)[0])).strip(" ,.*").replace("/ ", "/")
        x = re.sub(r"\bRd (?=\d)", "Road ", re.sub(r"\bCR (?=\d)", "County Route ", re.sub(r"\bSt (?=(?:Route|Rt)\b)", "State ", x)))
        x = re.sub(r"\bRt (?=\d)", "Route ", re.sub(r"\bSt (?=Bridge)", "Street ", re.sub(r"\bAve (?=Bridge)", "Avenue ", x)))
        return re.sub(r"^(?:a|an|the) (?=[A-Z])", "", re.sub(r"\bapproximately ", "about ", x))
    m = (re.search(rf"[Ff]rom (?:the )?(.+?),? (?:(?:down|up)stream(?:,? {_MI})?|{_MI} (?:down|up)stream) to (?:and including )?(?:the |its )?(?:portion within (?:the )?)?(.+)", t)
         or re.search(rf"(?:portion|section)[^.]*? ()(?:down|up)stream from (?:the )?(.+?) to (?:the )?(.+)", t)
         or re.search(r"\bstretches from (?:the )?(.+?) (?:down|up)stream (?:.*? )?to (?:the )?(.+)", t)
         or re.search(r"\bfrom (?:the )?((?:(?!stream).)+?) to (?:the )?(.+)", t) or re.search(r"\bbetween (?:the )?(.+?) and (?:the )?(.+)", t))
    if m:
        a, b = [x for x in m.groups() if x][:2]
        return cut(a), cut(b), n
    m = re.search(r"\bupstream (?:from|of) (?:the )?(.+)", t) or re.search(r"(?i)^all portions.*?\babove (?:the )?(.+)", t)
    if m:
        return cut(m.group(1)), "upstream", n
    m = re.search(rf"[Ff]rom (?:the )?(.+?),? (?:down|up)stream", t)
    if m and n:
        return cut(m.group(1)), None, n
    m = re.search(r"\bwithin (?:the )?(.+)", t)
    return ("inside " + cut(m.group(1)), None, n) if m else None


def va_stretches(pages):
    """[(class, water, county, (start, end, length))] of DWR's special-regulation and delayed-harvest pages: each water is a
    line "Water (County):" and its stretch the paragraph after it"""
    out = []
    for cls, page in pages.items():
        L = page_lines(page)
        for i, l in enumerate(L[:-1]):
            m = re.match(r"^\*?\s*([A-Z][\w .’'/&-]+?)\s*\(([^)]*)\)\s*:\s*$", l)
            if not m:
                continue
            e = ends(L[i + 1])
            for w in re.split(r"\s*/\s*", m.group(1)):
                out.append((cls, w.strip(), m.group(2).strip(), e))
    return out


def va():
    """Virginia DWR: the layer its own trout map draws (TroutApp, stocked and special regulation streams) and its pages of
    special regulation and delayed harvest waters"""
    g = _layer(VA_LAYER, "names-va-troutapp", "Virginia DWR's trout map")
    pages = {}
    for k, u in VA_PAGES.items():
        pages[k] = netfetch.last_good(f"names-va-page-{k}", lambda u=u: netfetch.get(u, headers=UA, timeout=(20, 120)).text,
                                      "Virginia DWR's trout regulation pages")
    st = va_stretches(pages)
    rows = []
    for r in g.itertuples():
        cls = str(r.Designation or "").strip()
        county = re.sub(r"(?i)\s+county$", "", str(r.County or "")).strip()
        name = re.sub(r"\s+", " ", re.sub(r"(?<=\w)\(", " (", str(r.Waterbody or ""))).strip()
        # DWR's page of the class names the water and its place: the one whose words fit this line's stretch, or, for a line
        # without any, the one place that adds nothing to the county; two that fit: none
        same = lambda w: wn.fit(re.sub(r"\(.*?\)", "", name), w) is not None
        part = _bag(part_of(name)[1])
        e = [x for x in st if x[0] == cls and x[3] and county and re.search(rf"\b{re.escape(county)}\b", x[2]) and same(x[1])]
        k = sum(1 for q in g.itertuples() if str(q.Designation or "").strip() == cls and str(q.County or "").strip().startswith(county)
                and same(re.sub(r"\s*\(.*?\)", "", str(q.Waterbody or ""))))       # DWR's lines of that water, class and county
        if len(e) > 1 or k > 1:
            said = lambda x: _bag(f"{x[3][0]} {x[3][1]}") | (_bag(x[2]) if len(e) >= k else set())
            e = [x for x in e if (part <= said(x) if part - _CLASSY else len(e) >= k and "/" not in x[2])]
        e = [x[3] for x in e]
        cls = {"PNT": "", "WT": ""}.get(cls, cls)
        rows.append(dict(name=name, county=county, cls=cls, extent=e[0] if len(e) == 1 else None, geometry=r.geometry,
                         url=VA_PAGES["DH"] if cls == "DH" else VA_PAGES["SR"] if cls == "SR" else VA_MAP))
    return gpd.GeoDataFrame(rows, crs=4326).assign(state="VA", who="Virginia DWR")


_WV_CLS = (("DH", r"(?i)delayed harvest"), ("CR", r"C&R"), ("FFO", r"(?i)fly fishing only"))
def wv():
    """West Virginia DNR: its stocked trout streams layer; each has its stretch in words (StockExtent)"""
    g = _layer(WV_LAYER, "names-wv-stocked", "West Virginia DNR's stocked trout streams")
    rows = []
    for r in g.itertuples():
        name = re.sub(r"\s+", " ", str(r.Name or "")).strip()
        if re.search(r"(?i)\blake\b|\brail\b|\bRR\b", name):          # (lakes; stretches stocked from the railroad: not places)
            continue
        cls = next((k for k, p in _WV_CLS if re.search(p, name)), "")
        rows.append(dict(name=re.sub(r"\s*\((?:C&R|Delayed Harvest|Fly Fishing Only)\)", "", name), county=str(r.County_1 or "").strip(),
                         counties=" ".join(str(x) for x in (r.County_1, r.County_2, r.County_3) if x), cls=cls,
                         extent=ends(str(r.StockExtent or "").replace("Stocked from", "from")), geometry=r.geometry, url=WV_PAGE))
    return gpd.GeoDataFrame(rows, crs=4326).assign(state="WV", who="West Virginia DNR")


READERS = {"VA": va, "WV": wv}
_CLASSY = {"delayedharvest", "specialreg", "catchrelease", "dh", "hv", "spec", "reg", "tailwater"}    # a stretch by its rules, no place

_PIECE = re.compile(r"(?i)\s+(?:section\s+)?[A-D]$")     # DWR cuts a long stretch into pieces: "Section A", "Upper B"
_EVENT = re.compile(r"(?i)kid|double|event|youth|only\)|was named|c&|catch|special reg|rail|rush|stocking|locations|section below")


def part_of(name):
    """(the water, the words for its stretch) of an agency's name: ("Jackson River", "Hidden Valley"), ("Pedlar River",
    "Upper"), ("Shavers Fork", "Upper Section"); ("Piney River, SF", "") has none"""
    name = _PIECE.sub("", re.sub(r"\s+", " ", html.unescape(name)).strip())
    name = re.sub(r"(?i)\s+(?:and|&) tributaries$", "", name)
    m = re.match(r"^(.*?)\s*\((.*)\)\s*$", name)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    m = re.match(rf"(?i)^(.*\b(?:{'|'.join(wn.STREAM - {'fork', 'branch', 'prong'})})\b(?:, [NSEWM]F)?)\s+((?:above|below|upper|lower|tail)\b.*)$", name)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    m = re.match(r"(?i)^(.*\b(?:river|creek|run))\s+(tailwaters?)$", name)
    return (m.group(1).strip(), m.group(2).strip()) if m else (name, "")


def tidy(part):
    """a stretch's words written out: "Rt. 623" is Route 623, "upper" Upper"""
    part = re.sub(r"(?i)\s+section$", "", part)
    p = re.sub(r"(?i)\brt\.?\s*(?=\d)", "Route ", part).replace("&", "and")
    p = re.sub(r"\bS\. ?Fork\b", "South Fork", re.sub(r"\bN\. ?Fork\b", "North Fork", p))
    return p[:1].upper() + p[1:]


def _bag(text):
    return set(wn.words(re.sub(r"\bSt\.?(?=\s+[A-Z])", "Saint", str(text)))) - {"the", "of"}


def _letters(text):
    return "".join(sorted(_bag(text)))


def _county_rows(state):
    global _COUNTIES
    if _COUNTIES is None:
        from config import NATIONAL
        st = gpd.read_file(f"{NATIONAL}/tl_2024_us_state.zip", columns=["STATEFP", "STUSPS"], ignore_geometry=True)
        c = gpd.read_file(f"{NATIONAL}/tl_2024_us_county.zip", columns=["STATEFP", "NAME", "NAMELSAD"])
        _COUNTIES = c.merge(st, on="STATEFP")
    return _COUNTIES[_COUNTIES.STUSPS == state]


def _county_share(lines, county, state):
    """the share of a creek (its reaches' lines) that lies in the county, None where the county isn't known"""
    c = _county_rows(state)
    c = c[c.NAME.str.lower() == county.lower()]
    if not len(c):
        return None
    a = c.to_crs(lines.crs).union_all()
    return float(lines.intersection(a).length.sum() / max(lines.length.sum(), 1))


def _counties(lines, state):
    """the counties (and Virginia's cities) that hold 5 % or more of the lines, the most first: [(name, "Bath County" or
    "City of Salem")]"""
    c = _county_rows(state)
    c = c[c.intersects(shapely.box(*lines.to_crs(c.crs).total_bounds))].to_crs(lines.crs)
    u = shapely.union_all(lines.geometry.values)
    ln = c.geometry.intersection(u).length / max(u.length, 1)
    c = c.loc[ln[ln >= 0.05].sort_values(ascending=False).index]
    return [(a, re.sub(r"^(.*) city$", r"City of \1", b)) for a, b in zip(c.NAME, c.NAMELSAD)]


_COUNTIES = None


def _creeks_of(g):
    """per reach of g (a metric CRS; name): the number of its creek: reaches of one name that touch (TOUCH_M)"""
    out = np.full(len(g), -1)
    k = 0
    geo = g.geometry.values
    for n, ix in g.groupby("base").indices.items():
        if not n:
            continue
        t = shapely.STRtree(geo[ix])
        a, b = t.query(geo[ix], predicate="dwithin", distance=TOUCH_M)
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        c = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(len(ix), len(ix))), directed=False)
        out[ix] = c[1] + k
        k += c[0]
    return out


def read(g, states, history=None, crs=None):
    """The names for a map. g: its reaches as drawn (id, name, fs, a, geometry in a metric CRS); states: the states it
    lies in; history: troutdata.stock_history() in the same CRS (the schedules' names), or None. Returns (rows, notes):
    rows [dict(kind, name, river, also, start, end, mi, county, cls, who, url, ids)]; notes: what was left out, and why"""
    crs = crs or g.crs
    L = [READERS[s]() for s in states if s in READERS]
    if not L:
        return [], []
    L = pd.concat(L, ignore_index=True)
    L["counties"] = L["counties"].where(L["counties"].notna(), L.county) if "counties" in L else L.county
    L = L[L.geometry.notna() & ~L.geometry.is_empty].to_crs(crs)
    L = L[L.intersects(shapely.box(*g.total_bounds))].reset_index(drop=True)
    g = g.reset_index(drop=True)
    g["base"] = g["name"].fillna("").astype(str).str.replace(" (side channel)", "", regex=False)
    g["creek"] = _creeks_of(g)
    tree, ln = shapely.STRtree(g.geometry.values), g.length.to_numpy()
    H = None
    if history is not None and len(history):
        H = history.drop_duplicates(["state", "where", "place"]).reset_index(drop=True)
        H["said_as"] = [re.sub(r"\s*[*]+|\s*-\s*Double.*$", "", w).strip() for w in H["where"]]
    # one stretch cut into pieces, or given twice, is one line
    L["water"], L["part"] = zip(*[part_of(n) for n in L.name])
    L["_k"] = [f"{s}|{wn.words(w)}|{sorted(_bag(p))}|{c}|{k}" for s, w, p, c, k in zip(L.state, L.water, L.part, L.county, L.cls)]
    rows, notes = [], []
    for _, q in L.groupby("_k", sort=False):
        x = q.iloc[0]
        line = shapely.union_all(q.geometry.values)
        zone = line.buffer(NEAR_M)
        c = tree.query(zone, predicate="intersects")
        cov = shapely.length(shapely.intersection(g.geometry.values[c], zone))
        share = cov / np.maximum(ln[c], 1)
        under = c[share >= IN_SHARE]
        if not len(under):
            notes.append((x["name"], x.county, "no creek of the map under the agency's line"))
            continue
        cv = dict(zip(c, cov))
        full = f"{x.water} {x.part}"
        fits = [wn.fit(x["name"], n) is not None or wn.fit(full, n) is not None or _bag(n) == _bag(full) for n in g.base.iloc[under]]
        ids = under[np.array(fits, bool)] if any(fits) else under[:0]
        kind, river = None, None
        if len(ids):
            by = pd.Series([cv[i] for i in ids], index=g.base.iloc[ids]).groupby(level=0).sum()
            river = by.idxmax()
            ids = ids[(g.base.iloc[ids] == river).to_numpy()]
        else:        # the agency's name is not like the map's: only where the line and the creek are plainly one
            strong = c[share >= OTHER_SHARE]
            by = pd.Series([cv[i] for i in strong], index=g.base.iloc[strong], dtype=float).groupby(level=0).sum()
            if not len(by) or by.max() < OTHER_SHARE * line.length:
                notes.append((x["name"], x.county, "the map names the water under it otherwise, and the line does not follow it closely: "
                              + (", ".join(k or "no name" for k in by.index) if len(by) else "nothing near enough")))
                continue
            river = by.idxmax()
            ids = strong[(g.base.iloc[strong] == river).to_numpy()]
        own = bool(x.part) and bool(river) and _bag(full) == _bag(river)      # "Moormans River (South Fork)": the fork's own name
        water, part = re.sub(r"(?i)\s+of (?:the )?.*$", "", x.water) if river and " of " not in river else x.water, x.part
        if re.fullmatch(r"(?i)(?:north|south|east|west|middle|left|right) (?:fork|branch)", part) and not own:
            notes.append((x["name"], x.county, "the brackets name the river it runs to, no stretch"))
            continue
        if own or _bag(part) and _bag(part) <= _bag(x.counties) | {"county"}:
            part = ""
        m = re.match(r"(?i)^(upper|lower)\s+(.*)$", water)              # "Upper Passage Creek": Passage Creek (Upper)
        if m and river and not part and _bag(m.group(2)) == _bag(river):
            water, part = m.group(2), m.group(1)
        also = {html.unescape(x["name"])}
        # the schedule's plainer words for the same line, of the same water by name
        said = None
        if H is not None:
            near = H[(H.state == x.state) & H.intersects(zone)]
            for h in near.itertuples():
                if shapely.length(shapely.intersection(h.geometry, zone)) < 0.8 * h.geometry.length or bool(h.dh) != (x.cls == "DH"):
                    continue
                if shapely.length(shapely.intersection(line, h.geometry.buffer(NEAR_M))) < 0.8 * line.length:
                    continue
                w_, p_ = part_of(h.said_as)
                if _EVENT.search(f"({p_})") or len(p_) > 30:
                    continue
                also.add(f"{w_} ({p_})" if p_ else w_)
                if p_ and _bag(w_) == _bag(x.water) and _bag(f"{w_} {p_}") != _bag(river or "") and not _bag(p_) <= _bag(x.counties):
                    said = p_ if said is None or len(p_) > len(said) else said
        # the shown words: the layer's, unless they are short forms the schedule writes out
        if part and said and (re.search(r"\b[A-Z]{2,}\b|/", part) or not re.search(r"[a-z]{3}", part)):
            part = said
        elif not part and said and not own:
            part = said
        abbr = part and re.search(r"\b(?:HV|GHP)\b", part)
        if x.cls in CLASS and (not part or abbr or re.search(r"(?i)^(?:DH|spec)", part)):
            others = L[(L.state == x.state) & (L.county == x.county) & (L.water.map(wn.words).map(tuple) == tuple(wn.words(x.water))) & (L._k != x._k)]
            if x.extent or len(others):
                part = CLASS[x.cls]
        # the river's name as the map has it, where the agency's is the same words, or fewer of them ("North Fork Shenandoah")
        less = bool(river) and _bag(water) < _bag(river) and not _bag(river) - _bag(water) <= {"fork"}
        if own or less or river and _bag(river) == _bag(water):
            water = river
        if len(part) > 30:
            notes.append((x["name"], x.county, "its words for the stretch are a description, no name"))
            continue
        if part:
            kind, name = "section", f"{water} ({tidy(part)})"
            if re.fullmatch(r"(?i)tailwaters?", part):
                name = f"{water} Tailwater"
        elif not river or _letters(river) != _letters(water):
            kind, name = "other", water
        else:
            # several creeks of the name: which one, by its county, where most of the creek is in it
            cr = set(g.creek.iloc[ids]) - {-1}
            mine, rest = g[g.creek.isin(cr)], g[(g.base == river) & ~g.creek.isin(cr)]
            if "k" in g and (mine.k == river).any():         # (the river its drainage is named after: its parts above and below a lake are one)
                rest = rest[rest.k != river]
            if not len(rest) or not x.county or rest.distance(shapely.union_all(mine.geometry.values)).max() < FAR_M:
                continue
            if (_county_share(mine, x.county, x.state) or 0) < 0.6:
                continue
            kind, name = "which", f"{river} ({x.county})"
        if kind != "section":            # the whole creek it lies on
            cr = set(g.creek.iloc[ids][g.creek.iloc[ids] >= 0])
            ids = np.flatnonzero(g.creek.isin(cr)) if cr else ids
        base_ = {_letters(name), _letters(river or ""), ""}
        also = sorted({_letters(a): a for a in sorted(also) if _letters(a) not in base_}.values())
        e = x.extent if isinstance(x.extent, tuple) else None
        said_mi = float(re.search(r"\d*\.?\d+", e[2]).group(0)) if e and e[2] else None
        if said_mi and not 0.6 < said_mi * 1609.344 / max(line.length, 1) < 1.67:         # (its words are for another length than its line)
            e = (e[0], e[1], None)
        # the county: the agency's, or the one its line is in where that is another
        at = _counties(g.geometry.iloc[ids], x.state)
        place = next((b for a, b in at if a.lower() == x.county.lower()), at[0][1] if at else f"{x.county} County" if x.county else "")
        if kind == "section" and x.county and at and x.county.lower() not in {a.lower() for a, _ in at}:
            notes.append((name, x.county, f"the agency's line lies in {' and '.join(b for _, b in at)}: that is shown"))
        # the reaches that run on past the stretch's end: how much of each is in it, and its length (m)
        partly = {int(g.id.iloc[i]): (float(cv[i]), float(ln[i])) for i in ids if ln[i] - cv.get(i, ln[i]) > PART_M} if kind == "section" else {}
        rows.append(dict(kind=kind, name=name, river=river or "", also=also, partly=partly, start=e[0] if e else None, end=e[1] if e else None, mi=e[2] if e else None,
                         line_mi=round(line.length / 1609.344, 1), county=x.county, place=place, cls=x.cls, who=x.who, state=x.state, url=x.url,
                         ids=sorted(int(i) for i in g.id.iloc[ids])))
    for r in rows:
        if r["kind"] == "section" and r["cls"] in CLASS and any(o is not r and o["name"] == r["name"] and o["county"] == r["county"] and o["cls"] != r["cls"] for o in rows):
            r["name"] = re.sub(r"\)$", f", {CLASS[r['cls']]})", r["name"])
    # two lines that come to one name (a creek's two stocked stretches) are one entry
    out = {}
    for r in rows:
        k = (r["kind"], r["name"], r["county"], r["state"])
        if k in out and r["kind"] != "section":
            out[k]["ids"] = sorted(set(out[k]["ids"]) | set(r["ids"])); out[k]["also"] = sorted(set(out[k]["also"]) | set(r["also"]))
        elif k in out:
            o = out[k]
            o["ids"] = sorted(set(o["ids"]) | set(r["ids"])); o["also"] = sorted(set(o["also"]) | set(r["also"])); o["line_mi"] = round(o["line_mi"] + r["line_mi"], 1)
        else:
            out[k] = r
    return list(out.values()), notes
