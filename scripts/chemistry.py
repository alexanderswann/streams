"""Creeks too acid for trout: marked down in the fish score on measured chemistry, labelled where a state lists them
(2026-12-10; the user's "start part B", the overview's rule: "near-certain only: measured pH, listings as labels").

Mine drainage (Pennsylvania's coal fields: 58 stream stations on the central_pa map with a median under pH 5 over
the last 15 years; Contrary Creek's pyrite mines in Virginia, pH 3.9 over 135 readings) and acid rain on
thin-soiled mountains (the Smokies, the Blue Ridge, Shenandoah) leave creeks that hold no trout, however cold and
shaded they are: brook trout fail below about pH 5 (their eggs and fry first), the other trout higher. The fish score
read none of it; these creeks scored as the best cold water of their maps.

Marked down (scoring.acid_factor, x ACID_FACTOR), the same rule on every map:
  - a stream station of the Water Quality Portal (state agencies, USGS, the Chesapeake Monitoring Cooperative's
    volunteers, SRBC ...) whose pH readings of the last RECENT_YEARS years, MIN_READS or more of them, have a median
    under PH_MAX: measured acid, not a single storm's reading. Older readings alone don't count: treatment plants and
    limestone dosing have brought creeks back
  - read by a probe or a laboratory (by_kit). Paper strips and colour kits can read about two units low in soft water:
    volunteers' strips gave Ramseys Draft (Virginia) pH 4.5 where the state university's laboratory reads 6.6, 340 ft
    away. A kit's station counts only where a probe on the same creek within NEAR_M reads under PH_MAX too (the probe's
    value is then the one kept), or where the state lists the water for its pH (acid_by "list": near enough to certain
    for the marking down, not enough to outrank a state's trout water list). Two owners' names for one station are one
    station (one_station), so a copy of a kit's readings under a second name backs nothing
  - never where another station on the same creek within NEAR_M reads more than CONTRADICTS higher (same_water: of about
    the same drainage. Another creek's water in between changes the pH for good reason, which is what the carry below is
    for: Contrary Creek reads 3.9 at its mines and 7.0 in the lake's arm 1.7 mi and half as much drainage further down)
  - not the pipes and tunnels of the mines themselves (DISCHARGE in the station's name, unless it places the station
    on the creek above or below one: RELATIVE): their water is the discharge before it meets the creek
  - the reach the station sits on (NHDPlus V2: watertemp.area_at; none for a station its own words put on an unnamed side
    stream where only the named creek is mapped: Shoup Run's UNT 2 reads 4.0, Shoup Run 6.9), and from there down the same stream until the
    drainage is CARRY times the station's (a tributary as big as the creek doubles it and dilutes the acid) or a
    station reads PH_OK or more, whichever comes first. Never upstream: above a discharge the creek can be clean
  - not a reach with trout evidence of its own (scoring.trout_signs: a survey, a designation, stocking): water that
    holds trout is no fishless water, whatever a station nearby reads
Labelled only (the popup's Notes line; no part in the score): the assessment units a state lists in EPA's ATTAINS as
impaired by pH / acidity (and by metals, mine drainage's other mark), by temperature or by low oxygen (CAUSES). A
listing says the water fails the state's criterion somewhere along the unit, often only in part, and many listed creeks
hold trout in their cleaner stretches; a cold-water criterion is failed by creeks trout live in all year.

Written per range as output/<range>/chem_streams.csv (sid, acid_ph, acid_site, acid_by, listings), made again when missing,
older than the range's streams_scored.gpkg, of other reaches, or without acid_by. A table without listings (one of before 2026-12-25,
or of a build that could not read them) gets those alone; its measured marks, which the score reads, stay as they are.
"""
import os, re, datetime as dt
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import box
from config import REGIONS, CRS, SHARED

PH_MAX = 5.0             # median pH under this: too acid for trout (brook trout fail below about 5; eggs and fry first)
PH_SURE = 4.5            # under this the measurement outranks a state's trout water list (the user, 2026-12-28)
PH_OK = 6.0              # a station downstream at or over this ends the carry
MIN_READS = 3
RECENT_YEARS = 15
CARRY = 2.0
NEAR_M = 3219            # 2 mi: stations this near on one creek speak for or against each other (the user's overview, 2026-12-29)
CONTRADICTS = 1.0        # ... a station this much higher speaks against an acid reading
SAME_WATER = 1.25        # ... where the two drain areas no more than this many times apart
TWIN_M = 30              # stations of two owners this near that share half their readings are one station
KIT = re.compile(r"(?i)paper|strips?\b|litmus|comparator|\bkits?\b|lamotte|9041")
PROBE = re.compile(r"(?i)electro|potentiom|probe|sonde|meter\b|titrat|hydrolab|\blab\b|\bysi|\bEL0\d\d|4500-?H|\b150\.\d")
KIT_STEPS = 0.6          # an owner's readings by one method, this share of them on quarter units or more: a kit. On the
                         # 8 maps read 2026-12-29 kits stand at 0.92 to 1.00, probes at 0.00 to 0.30
ACID_FACTOR = 0.2        # as scoring.channel_factor: near-certain fishless water
DISCHARGE = re.compile(r"(?i)\b(disch(arge)?s?|tunnel|seep(age)?|outfall|bore ?hole|adit|effluent|mine pool|"
                       r"drift|portal|treatment (system|plant) (out|eff))\b")
RELATIVE = re.compile(r"(?i)\b((up|down)stream|above|below|abv|blw|ab|bl|[ud]/?s)\b")   # "above the Korb discharge": the creek
SIDE = re.compile(r"(?i)\b(unnamed trib\w*|UNT|NNT|trib\w* (to|of))\b")
FILE = "chem_streams.csv"
ATTAINS = "https://services.arcgis.com/cJ9YHowT8TU7DUyn/arcgis/rest/services/ATTAINS_Assessment/FeatureServer/1/query"
CACHE = f"{SHARED}/cache"


def _bounds():
    return gpd.GeoSeries([box(*v["bbox"]).buffer(3000) for v in REGIONS.values()], crs=CRS).to_crs(4326).total_bounds


def _wqp(kind, bounds):
    """The Water Quality Portal's pH results or stations in the box (as watertemp._wqp, kept 30 days)."""
    import netfetch, watertemp
    W, S, E, N = bounds

    def fetch(p):
        r = netfetch.fetch("GET", f"https://www.waterqualitydata.us/data/{kind}/search", tries=2, timeout=900, params=dict(
            bBox=f"{W:.3f},{S:.3f},{E:.3f},{N:.3f}", characteristicName="pH", siteType="Stream",
            startDateLo="01-01-1995", mimeType="csv", **({"dataProfile": "narrowResult"} if kind == "Result" else {})),
            headers={"User-Agent": "stream-analysis/0.1 (personal GIS project)"})
        open(p, "wb").write(r.content)
    return pd.read_csv(watertemp._cached(f"wqp_{kind.lower()}_ph.csv", fetch), low_memory=False)


def by_kit(r):
    """Which pH readings (the Portal's rows, with v) a paper strip or colour kit made: the method says so, or it names no
    instrument and the owner's readings by it stand on quarter units (KIT_STEPS: a strip is read to the nearest colour, a
    probe to a tenth or finer) or the owner is a volunteer group by the Portal's name for it."""
    def col(c):
        return r[c].fillna("").astype(str) if c in r else pd.Series("", index=r.index)
    m = col("ResultAnalyticalMethod/MethodIdentifier") + " " + col("ResultAnalyticalMethod/MethodName")
    steps = (r.v * 4).mod(1).lt(1e-6).groupby([col("OrganizationIdentifier"), m]).transform("mean") >= KIT_STEPS
    volunteers = col("OrganizationFormalName").str.contains("volunteer", case=False)
    words = {x: (bool(KIT.search(x)), bool(PROBE.search(x))) for x in m.unique()}
    return m.map(lambda x: words[x][0]) | (~m.map(lambda x: words[x][1]) & (steps | volunteers))


def one_station(r, st):
    """r (readings) with the readings of a station two owners report under two names under one of them, each reading once:
    stations within TWIN_M of each other where the shorter record has half its readings (day and value) or more in the
    longer one's. st: the stations' lat and lon by their id."""
    from scipy.spatial import cKDTree
    ids = r.MonitoringLocationIdentifier.drop_duplicates()
    p = st.loc[st.index.isin(ids), ["LatitudeMeasure", "LongitudeMeasure"]].dropna()
    if len(p) < 2:
        return r
    xy = gpd.GeoSeries(gpd.points_from_xy(p.LongitudeMeasure, p.LatitudeMeasure), crs=4326).to_crs(CRS)
    pairs = cKDTree(np.c_[xy.x, xy.y]).query_pairs(TWIN_M)
    near = {p.index[i] for q in pairs for i in q}
    own = {k: set(zip(g.date.dt.date, g.v.round(2))) for k, g in r[r.MonitoringLocationIdentifier.isin(near)]
           .groupby("MonitoringLocationIdentifier")}
    top = {}

    def root(k):
        while k in top:
            k = top[k]
        return k
    for i, j in sorted(pairs):
        a, b = root(p.index[i]), root(p.index[j])
        if a == b:
            continue
        a, b = (a, b) if len(own[a]) >= len(own[b]) else (b, a)
        if 2 * len(own[a] & own[b]) >= len(own[b]):
            top[b] = a
            own[a] |= own[b]
    if not top:
        return r
    r = r.assign(MonitoringLocationIdentifier=r.MonitoringLocationIdentifier.map(root), was=r.MonitoringLocationIdentifier)
    twin = r.was.ne(r.MonitoringLocationIdentifier)
    seen = set(zip(r.MonitoringLocationIdentifier[~twin], r.date.dt.date[~twin], r.v[~twin].round(2)))
    again = twin & np.array([k in seen for k in zip(r.MonitoringLocationIdentifier, r.date.dt.date, r.v.round(2))])
    return r[~again].drop(columns="was")


def stations():
    """The area's stream stations with pH readings: id, name, lat, lon, ph (median of the recent readings, a probe's or
    laboratory's alone where there are MIN_READS of them), n, y1, kit (a strip's or a colour kit's are among them),
    side (on an unnamed side stream, by its name or description),
    discharge (a mine pipe or tunnel by its name)."""
    import wqprows
    b = _bounds()
    res, st = _wqp("Result", b), _wqp("Station", b).drop_duplicates("MonitoringLocationIdentifier") \
        .set_index("MonitoringLocationIdentifier")
    r = wqprows.readings(res, lo=1, hi=12)
    r = r[r.date.dt.year > dt.date.today().year - RECENT_YEARS]
    r = one_station(r.assign(kit=by_kit(r)), st)
    probes = r[~r.kit].groupby("MonitoringLocationIdentifier").v.transform("size") >= MIN_READS
    probed = set(r.loc[probes.index[probes], "MonitoringLocationIdentifier"])
    r = r[~r.kit | ~r.MonitoringLocationIdentifier.isin(probed)]
    g = r.groupby("MonitoringLocationIdentifier").agg(ph=("v", "median"), n=("v", "size"), y1=("date", "max"), kit=("kit", "any"))
    say = "MonitoringLocationDescriptionText"
    words = [st["MonitoringLocationName"], st[say] if say in st else pd.Series("", index=st.index)]
    side = words[0].fillna("").astype(str).map(on_side) | words[1].fillna("").astype(str).map(on_side)
    g = g.join(st[["MonitoringLocationName", "LatitudeMeasure", "LongitudeMeasure"]].assign(side=side), how="inner")
    g = g.rename(columns={"MonitoringLocationName": "name", "LatitudeMeasure": "lat", "LongitudeMeasure": "lon"})
    g["y1"] = g.y1.dt.year
    g = g.rename_axis("id").reset_index()
    # SRBC's continuous stations (tempsites.srbc_ph: their July-August days' pH, a day counting as a reading): the
    # Portal has none of them. In central PA's box they read Morris Run at pH 3.2 and the Tioga River at Blossburg at
    # 3.8, which no Portal station reads (2026-12-10; the Tioga drains north, outside the map's basins today)
    import tempsites, netfetch
    try:
        sr = tempsites.srbc_ph(tuple(b))
    except Exception as e:               # noqa: BLE001 (no SRBC: the Portal's stations alone)
        netfetch.note(f"no SRBC pH ({netfetch._short(e)}); the Water Quality Portal's stations alone")
        sr = pd.DataFrame()
    if len(sr):
        g = pd.concat([g, sr[sr.y1 > dt.date.today().year - RECENT_YEARS][["id", "name", "lat", "lon", "ph", "n", "y1"]]
                       .assign(kit=False, side=False)], ignore_index=True)
    g["discharge"] = g.name.fillna("").astype(str).map(lambda x: bool(DISCHARGE.search(x)) and not RELATIVE.search(x))
    return g


SNAP_M = 100            # a station's flowline: NHDPlus V2's within this
SNAP_SPAN = 2.0         # ... and where those within it drain areas more than this many times apart (a confluence), the
                        # one the station's name names, else none: which creek it reads is not known


def on_side(words):
    """Does the station's name or description put it on an unnamed side stream ("Shoup Run Unnamed Trib 2, 250 yards
    upstream bridge")? Not where it only places the station by one ("Shoup Run upstream the mouth of UNT 2")."""
    m = SIDE.search(words)
    return bool(m) and not RELATIVE.search(words[:m.start()])


def snap(st, v2):
    """(comid, drainage km2) of each station's flowline (NaN where none or not known: SNAP_SPAN, or a station on an unnamed
    side stream (on_side) where only a named creek runs: its water is not that creek's)."""
    import shapely
    pts = gpd.GeoSeries(gpd.points_from_xy(st.lon, st.lat), crs=4326).to_crs(CRS).values
    tree = shapely.STRtree(v2.geometry.values)
    out = []
    side = (st["side"] if "side" in st else st["name"].fillna("").astype(str).map(on_side)).to_numpy()
    gnis = v2.gnis_name.fillna("").astype(str).str.strip().str.lower().to_numpy()
    for p, name, trib in zip(pts, st["name"].fillna("").astype(str).str.lower(), side):
        i = tree.query(p, predicate="dwithin", distance=SNAP_M)
        if not len(i):
            out.append((np.nan, np.nan))
            continue
        d = shapely.distance(v2.geometry.values[i], p)
        i = i[np.argsort(d)]
        if trib:
            i = i[gnis[i] == ""]
            if not len(i):
                out.append((np.nan, np.nan))
                continue
        ta = v2.totdasqkm.values[i]
        if np.nanmax(ta) > SNAP_SPAN * max(np.nanmin(ta), 1e-6):
            named = [k for k in i if gnis[k] and gnis[k] in name]
            if not named:
                out.append((np.nan, np.nan))
                continue
            i = np.array(named[:1])
        out.append((int(v2.comid.values[i[0]]), float(v2.totdasqkm.values[i[0]])))
    return out


def acid_comids(st, listed=None):
    """{comid: (pH, station name, by)}: the NHDPlus flowlines acid by the rule above, from the stations st; by: "probe", or
    "list" where a kit's reading is backed by the state's listing alone. listed(): the state's listed lines (listing_lines),
    asked for only when a kit's reading needs them."""
    st = st[st.n >= MIN_READS]
    if not len(st):
        return {}
    v2 = gpd.read_file(f"{SHARED}/flow/nhdplus_v2.gpkg", columns=["comid", "gnis_name", "ftype", "hydroseq", "dnhydroseq",
                                                                  "totdasqkm"]).drop_duplicates("comid").to_crs(CRS)
    v2 = v2[v2.ftype.isin(["StreamRiver", "ArtificialPath"])].reset_index(drop=True)
    sn = snap(st, v2)
    st = st.assign(comid=[c for c, _ in sn], da=[a for _, a in sn]).dropna(subset=["comid"])
    hs = dict(zip(v2.comid.astype("int64"), v2.hydroseq))
    cid = dict(zip(v2.hydroseq, v2.comid.astype("int64")))
    dn = dict(zip(v2.hydroseq, v2.dnhydroseq))
    ta = dict(zip(v2.hydroseq, v2.totdasqkm))
    ok = {hs.get(int(c)) for c in st.comid[(st.ph >= PH_OK) & ~st.discharge]}
    st = st[~st.discharge & st.comid.astype("int64").isin(hs)].reset_index(drop=True)
    st["kit"] = st.kit.astype(bool) if "kit" in st else False
    gnis = dict(zip(v2.hydroseq, v2.gnis_name.fillna("").astype(str)))
    st["h"] = [hs[int(c)] for c in st.comid]
    xy = gpd.GeoSeries(gpd.points_from_xy(st.lon, st.lat), crs=4326).to_crs(CRS)
    x_, y_ = xy.x.to_numpy(), xy.y.to_numpy()

    def limit(h, da):
        top = ta.get(h) or da
        return CARRY * (top if np.isfinite(top) and top > 0 else 0)

    def down(h, da):
        """The flowlines from h down the same stream, until the drainage has doubled."""
        lim, first, path = limit(h, da), True, []
        while h in cid and (first or ta.get(h, np.inf) <= lim):
            path.append(h)
            first, h = False, dn.get(h)
        return path

    def beside(i):
        """The other stations on station i's creek within NEAR_M (by its name, or up or down the same stream)."""
        x, mine, out = st.loc[i], set(down(st.h[i], st.da[i])), []
        for j in np.flatnonzero(np.hypot(x_ - x_[i], y_ - y_[i]) <= NEAR_M):
            if j != i and (st.h[j] in mine or (gnis[st.h[j]] and gnis[st.h[j]] == gnis[x.h])
                           or x.h in down(st.h[j], st.da[j])):
                out.append(j)
        return st.loc[out].assign(far=np.hypot(x_ - x_[i], y_ - y_[i])[out])

    lines, out = None, {}
    for i, x in st[st.ph < PH_MAX].iterrows():
        near = beside(i)
        lo, hi = np.minimum(near.da, x.da), np.maximum(near.da, x.da)
        if (near.ph.gt(x.ph + CONTRADICTS) & (hi <= SAME_WATER * lo)).any():
            continue                                    # another station on this water says otherwise
        ph, by = x.ph, "probe"
        if x.kit:
            back = near[~near.kit & near.ph.lt(PH_MAX)].sort_values("far")
            if len(back):
                ph = back.ph.iloc[0]
            else:
                if lines is None:
                    lines = listed() if listed else None
                    lines = lines if lines is not None else ()
                    if len(lines):
                        lines = lines[lines[PH_CAUSE].eq("Cause")].to_crs(CRS).geometry
                if not len(lines) or not (lines.distance(xy[i]) <= SNAP_M).any():
                    continue                            # a kit alone: not near-certain
                by = "list"
        for k, h in enumerate(down(x.h, x.da)):
            if k and h in ok:
                break
            c = cid[h]
            if c not in out or (by != "probe", ph) < (out[c][2] != "probe", out[c][0]):
                out[c] = (round(float(ph), 2), str(x["name"]), by)
    return out


# ATTAINS's cause columns that are labelled -> the code in a reach's "listings" (joined with ","); "ph+metals" where
# metals are listed beside the acidity; with a "*" where the state lists the creek only among others (GROUP_ENDS)
CAUSES = {"temperature": "temp", "oxygen_depletion": "do", "ph_acidity_caustic_conditions": "ph"}
PH_CAUSE = "ph_acidity_caustic_conditions"
METALS = "metals_other_than_mercury"
WORDS = {"temp": "warmer than its standard", "do": "low oxygen", "ph": "acid water (low pH)",
         "ph+metals": "acid water with metals (as mine drainage leaves it)"}       # in the order the popup names them


# a unit with this many free ends or more is several creeks listed as one (a creek alone has 2, with a fork 3): Oregon
# lists the small creeks of a whole drainage together (126 of its 378 units over or_cascades have 10 ends or more, and
# 12,183 of their 13,892 mi), tested somewhere among them, so many of them are cold
GROUP_ENDS = 4


def words(codes):
    """The popup's words for a reach's listings, "" for none."""
    has = str(codes).split(",")
    own, group = ([w for c, w in WORDS.items() if c + s in has] for s in ("", "*"))
    # "these waters", not the reach: the state's test was somewhere along the unit
    return "; ".join(x for x in (
        "the state lists these waters as impaired: " + ", ".join(own) if own else "",
        "the state lists the small creeks here as one group, impaired somewhere among them (not known for this one): "
        + ", ".join(group) if group else "") if x)


def _free_ends(g):
    """The ends of a unit's lines where no other of its lines goes on (within 5 m)."""
    import shapely
    ends = {}
    for part in shapely.get_parts(shapely.line_merge(g)):
        c = shapely.get_coordinates(part)
        for x, y in (c[0], c[-1]):
            k = round(x / 5), round(y / 5)
            ends[k] = ends.get(k, 0) + 1
    return sum(n == 1 for n in ends.values())


def listing_lines():
    """The area's ATTAINS assessment lines listed for one of CAUSES, fetched once (kept 30 days)."""
    import netfetch
    W, S, E, N = _bounds()
    name = f"attains-listed-{netfetch.key(round(W, 4), round(S, 4), round(E, 4), round(N, 4))}"

    def fetch():
        feats, off = [], 0
        while True:
            js = netfetch.fetch("GET", ATTAINS, tries=2, timeout=300, headers=netfetch.UA, params=dict(
                where=" OR ".join(f"{c}='Cause'" for c in CAUSES), outFields=",".join([*CAUSES, METALS]),
                geometry=f"{W},{S},{E},{N}", geometryType="esriGeometryEnvelope", inSR=4326, outSR=4326, f="geojson",
                resultOffset=off, orderByFields="OBJECTID")).json()
            if "error" in js:                   # (a server's error comes as a page of its own, with status 200)
                raise RuntimeError(f"ATTAINS: {js['error']}")
            feats += js.get("features", [])
            if not netfetch.more(js, len(js.get("features", [])), 2000):
                return netfetch.once(feats)
            off += len(js.get("features", []))
    feats = netfetch.fresh_copy(name, 30) or netfetch.last_good(name, fetch, "ATTAINS impaired waters")
    return gpd.GeoDataFrame.from_features(feats, crs=4326) if feats else None


def listings(region_geoms, lines):
    """For reach lines (CRS): the codes (CAUSES) of the listed assessment lines they run along (within 30 m for half
    their length), "" for none. A code only a group of creeks gives has a "*"."""
    import shapely
    out = np.full(len(region_geoms), "", object)
    if lines is None or not len(lines):
        return out
    lines = lines.to_crs(CRS)
    cause = {c: lines[col].eq("Cause").to_numpy(dtype=bool) for col, c in {**CAUSES, METALS: "metals"}.items()}
    zone = shapely.buffer(lines.geometry.values, 30)
    tree = shapely.STRtree(zone)
    group = ["*" if _free_ends(g) >= GROUP_ENDS else "" for g in lines.geometry.values]
    for i, g in enumerate(region_geoms):
        if g is None or g.is_empty:
            continue
        codes = set()
        for j in tree.query(g, predicate="intersects"):
            if shapely.length(shapely.intersection(g, zone[j])) >= 0.5 * g.length:
                acid = "ph+metals" if cause["metals"][j] else "ph"
                codes |= {(acid if c == "ph" else c) + group[j] for c in CAUSES.values() if cause[c][j]}
        for s in ("", "*"):
            if "ph+metals" + s in codes:
                codes.discard("ph" + s)
        # listed by itself too (or more exactly): the group's says no more
        codes -= {c + "*" for c in codes} | ({"ph*"} if "ph+metals" in codes else set())
        out[i] = ",".join(sorted(codes))
    return out


def compute(mine, acid):
    """The measured marks of one range's reaches mine (with comid): sid, acid_ph, acid_site, acid_by."""
    c = pd.to_numeric(mine["comid"], errors="coerce") if "comid" in mine else pd.Series(np.nan, index=mine.index)
    hit = [acid.get(int(x)) if pd.notna(x) else None for x in c]
    return pd.DataFrame({"sid": mine.sid.values,
                         "acid_ph": [h[0] if h else np.nan for h in hit],
                         "acid_site": [h[1] if h else "" for h in hit],
                         "acid_by": [h[2] if h else "" for h in hit]})


_acid = None


def attach(s, dirs):
    """s (06_map.py's reaches, any CRS, with comid) with acid_ph, acid_site, acid_by and listings from each range's
    chem_streams.csv, made or made again here when missing, older than the range's streams_scored.gpkg, of other
    reaches, or without acid_by (one of before 2026-12-29, when a colour kit's reading alone could mark a creek). A
    failure to read the chemistry leaves the range unmarked, with a NOTE; one to read the listings leaves them out.
    Neither is kept, so the next build reads them."""
    global _acid
    import netfetch
    frames, got = [], []

    def lines():
        if not got:
            got.append(listing_lines())
        return got[0]
    for d in dirs:
        region, p, src = os.path.basename(d), f"{d}/{FILE}", f"{d}/streams_scored.gpkg"
        mine = s[s.sid.str.startswith(region + ":")]
        t = pd.read_csv(p, keep_default_na=False, na_values=[""]) if os.path.exists(p) else None
        old, read = t, True
        if (t is None or set(t.sid) != set(mine.sid) or "acid_by" not in t
                or (os.path.exists(src) and os.path.getmtime(p) < os.path.getmtime(src))):
            try:
                if _acid is None:
                    _acid = acid_comids(stations(), lines)
                t = compute(mine, _acid)
                if old is not None and "listings" in old and set(old.sid) == set(mine.sid) and not (
                        os.path.exists(src) and os.path.getmtime(p) < os.path.getmtime(src)):
                    t = t.merge(old[["sid", "listings"]], on="sid", how="left")      # (only the marks were out of date)
            except Exception as e:     # noqa: BLE001 (no chemistry: nothing marked)
                netfetch.note(f"{region}: no water chemistry ({netfetch._short(e)}); no creek marked acid")
                t, read = pd.DataFrame({"sid": mine.sid.values, "acid_ph": np.nan, "acid_site": "", "acid_by": ""}), False
            if read:
                t.to_csv(p, index=False)
        if "listings" not in t:
            try:
                g = dict(zip(mine.sid, listings(mine.to_crs(CRS).geometry.values, lines())))
                t = t.drop(columns=[c for c in ["listed"] if c in t]).assign(listings=t.sid.map(g))
                if read:
                    t.to_csv(p, index=False)
            except Exception as e:     # noqa: BLE001 (no listings: no labels; the measured marks stand)
                netfetch.note(f"{region}: no state listings ({netfetch._short(e)}); no reach labelled listed")
                t = t.assign(listings="")
            ls = t.listings.fillna("").astype(str)
            n = pd.Series([c.rstrip("*") for x in ls for c in x.split(",") if c]).value_counts()
            print(f"{region}: water chemistry (chemistry.py): {int(t.acid_ph.notna().sum())} reaches measured under "
                  f"pH {PH_MAX}, {int(ls.ne('').sum())} on waters a state lists as impaired ("
                  f"{n.get('temp', 0)} too warm, {n.get('do', 0)} low oxygen, {n.get('ph', 0) + n.get('ph+metals', 0)} acid; "
                  f"{int(ls.map(lambda x: bool(x) and all(c.endswith('*') for c in x.split(','))).sum())} only in a group of creeks)")
        t["acid_site"], t["acid_by"] = t.acid_site.fillna("").astype(str), t.acid_by.fillna("").astype(str)
        t["listings"] = t.listings.fillna("").astype(str)
        frames.append(t[["sid", "acid_ph", "acid_site", "acid_by", "listings"]])
    s = s.drop(columns=[c for c in ["acid_ph", "acid_site", "acid_by", "listings"] if c in s])
    if not frames:
        return s.assign(acid_ph=np.nan, acid_site="", acid_by="", listings="")
    s = s.merge(pd.concat(frames, ignore_index=True), on="sid", how="left")
    for c in ("acid_site", "acid_by", "listings"):
        s[c] = s[c].fillna("")
    return s
