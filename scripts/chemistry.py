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
  - not the pipes and tunnels of the mines themselves (DISCHARGE in the station's name, unless it places the station
    on the creek above or below one: RELATIVE): their water is the discharge before it meets the creek
  - the reach the station sits on (NHDPlus V2: watertemp.area_at), and from there down the same stream until the
    drainage is CARRY times the station's (a tributary as big as the creek doubles it and dilutes the acid) or a
    station reads PH_OK or more, whichever comes first. Never upstream: above a discharge the creek can be clean
  - not a reach with trout evidence of its own (scoring.trout_signs: a survey, a designation, stocking): water that
    holds trout is no fishless water, whatever a station nearby reads
Labelled only (the popup's Notes line; no part in the score): the assessment units a state lists in EPA's ATTAINS as
impaired by pH / acidity (and by metals, mine drainage's other mark), by temperature or by low oxygen (CAUSES). A
listing says the water fails the state's criterion somewhere along the unit, often only in part, and many listed creeks
hold trout in their cleaner stretches; a cold-water criterion is failed by creeks trout live in all year.

Written per range as output/<range>/chem_streams.csv (sid, acid_ph, acid_site, listings), made again when missing,
older than the range's streams_scored.gpkg, or of other reaches. A table without listings (one of before 2026-12-25,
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
ACID_FACTOR = 0.2        # as scoring.channel_factor: near-certain fishless water
DISCHARGE = re.compile(r"(?i)\b(disch(arge)?s?|tunnel|seep(age)?|outfall|bore ?hole|adit|effluent|mine pool|"
                       r"drift|portal|treatment (system|plant) (out|eff))\b")
RELATIVE = re.compile(r"(?i)\b((up|down)stream|above|below|abv|blw|ab|bl|[ud]/?s)\b")   # "above the Korb discharge": the creek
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


def stations():
    """The area's stream stations with pH readings: id, name, lat, lon, ph (median of the recent readings), n, y1,
    discharge (a mine pipe or tunnel by its name)."""
    import wqprows
    b = _bounds()
    res, st = _wqp("Result", b), _wqp("Station", b).drop_duplicates("MonitoringLocationIdentifier") \
        .set_index("MonitoringLocationIdentifier")
    r = wqprows.readings(res, lo=1, hi=12)
    r = r[r.date.dt.year > dt.date.today().year - RECENT_YEARS]
    g = r.groupby("MonitoringLocationIdentifier").agg(ph=("v", "median"), n=("v", "size"), y1=("date", "max"))
    g = g.join(st[["MonitoringLocationName", "LatitudeMeasure", "LongitudeMeasure"]], how="inner")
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
        g = pd.concat([g, sr[sr.y1 > dt.date.today().year - RECENT_YEARS][["id", "name", "lat", "lon", "ph", "n", "y1"]]],
                      ignore_index=True)
    g["discharge"] = g.name.fillna("").astype(str).map(lambda x: bool(DISCHARGE.search(x)) and not RELATIVE.search(x))
    return g


SNAP_M = 100            # a station's flowline: NHDPlus V2's within this
SNAP_SPAN = 2.0         # ... and where those within it drain areas more than this many times apart (a confluence), the
                        # one the station's name names, else none: which creek it reads is not known


def snap(st, v2):
    """(comid, drainage km2) of each station's flowline (NaN where none or not known: SNAP_SPAN)."""
    import shapely
    pts = gpd.GeoSeries(gpd.points_from_xy(st.lon, st.lat), crs=4326).to_crs(CRS).values
    tree = shapely.STRtree(v2.geometry.values)
    out = []
    for p, name in zip(pts, st["name"].fillna("").astype(str).str.lower()):
        i = tree.query(p, predicate="dwithin", distance=SNAP_M)
        if not len(i):
            out.append((np.nan, np.nan))
            continue
        d = shapely.distance(v2.geometry.values[i], p)
        i, d = i[np.argsort(d)], np.sort(d)
        ta = v2.totdasqkm.values[i]
        if np.nanmax(ta) > SNAP_SPAN * max(np.nanmin(ta), 1e-6):
            named = [k for k in i if v2.gnis_name.values[k] and str(v2.gnis_name.values[k]).lower() in name]
            if not named:
                out.append((np.nan, np.nan))
                continue
            i = np.array(named[:1])
        out.append((int(v2.comid.values[i[0]]), float(v2.totdasqkm.values[i[0]])))
    return out


def acid_comids(st):
    """{comid: (pH, station name)}: the NHDPlus flowlines acid by the rule above, from the stations st."""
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
    out = {}
    for _, x in st[(st.ph < PH_MAX) & ~st.discharge].iterrows():
        h = hs.get(int(x.comid))
        if h is None:
            continue
        top = ta.get(h) or x.da
        lim = CARRY * (top if np.isfinite(top) and top > 0 else 0)
        first = True
        while h in cid and (first or (ta.get(h, np.inf) <= lim and h not in ok)):
            c = cid[h]
            if c not in out or x.ph < out[c][0]:
                out[c] = (round(float(x.ph), 2), str(x["name"]))
            first, h = False, dn.get(h)
    return out


# ATTAINS's cause columns that are labelled -> the code in a reach's "listings" (joined with ","); "ph+metals" where
# metals are listed beside the acidity; with a "*" where the state lists the creek only among others (GROUP_ENDS)
CAUSES = {"temperature": "temp", "oxygen_depletion": "do", "ph_acidity_caustic_conditions": "ph"}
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
    """The measured marks of one range's reaches mine (with comid): sid, acid_ph, acid_site."""
    c = pd.to_numeric(mine["comid"], errors="coerce") if "comid" in mine else pd.Series(np.nan, index=mine.index)
    hit = [acid.get(int(x)) if pd.notna(x) else None for x in c]
    return pd.DataFrame({"sid": mine.sid.values,
                         "acid_ph": [h[0] if h else np.nan for h in hit],
                         "acid_site": [h[1] if h else "" for h in hit]})


_acid = None


def attach(s, dirs):
    """s (06_map.py's reaches, any CRS, with comid) with acid_ph, acid_site and listings from each range's
    chem_streams.csv, made or made again here when missing, older than the range's streams_scored.gpkg, or of other
    reaches. A failure to read the chemistry leaves the range unmarked, with a NOTE; a failure to read the listings
    leaves them out of the table, so the next build reads them."""
    global _acid
    import netfetch
    frames, lines = [], ()
    for d in dirs:
        region, p, src = os.path.basename(d), f"{d}/{FILE}", f"{d}/streams_scored.gpkg"
        mine = s[s.sid.str.startswith(region + ":")]
        t = pd.read_csv(p, keep_default_na=False, na_values=[""]) if os.path.exists(p) else None
        if (t is None or set(t.sid) != set(mine.sid)
                or (os.path.exists(src) and os.path.getmtime(p) < os.path.getmtime(src))):
            try:
                if _acid is None:
                    _acid = acid_comids(stations())
                t = compute(mine, _acid)
            except Exception as e:     # noqa: BLE001 (no chemistry: nothing marked)
                netfetch.note(f"{region}: no water chemistry ({netfetch._short(e)}); no creek marked acid")
                t = pd.DataFrame({"sid": mine.sid.values, "acid_ph": np.nan, "acid_site": ""})
            t.to_csv(p, index=False)
        if "listings" not in t:
            try:
                if isinstance(lines, tuple):
                    lines = listing_lines()
                g = dict(zip(mine.sid, listings(mine.to_crs(CRS).geometry.values, lines)))
                t = t.drop(columns=[c for c in ["listed"] if c in t]).assign(listings=t.sid.map(g))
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
        t["acid_site"] = t.acid_site.fillna("").astype(str)
        t["listings"] = t.listings.fillna("").astype(str)
        frames.append(t[["sid", "acid_ph", "acid_site", "listings"]])
    s = s.drop(columns=[c for c in ["acid_ph", "acid_site", "listings"] if c in s])
    if not frames:
        return s.assign(acid_ph=np.nan, acid_site="", listings="")
    s = s.merge(pd.concat(frames, ignore_index=True), on="sid", how="left")
    s["acid_site"], s["listings"] = s.acid_site.fillna(""), s.listings.fillna("")
    return s
