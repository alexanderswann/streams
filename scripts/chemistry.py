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
    stream where only the named creek is mapped: Shoup Run's UNT 2 reads 4.0, Shoup Run 6.9), and from there down the
    same stream until the drainage is CARRY times the station's (a tributary as big as the creek doubles it and dilutes
    the acid) or a station reads PH_OK or more, whichever comes first. Never upstream: above a discharge the creek can be clean
  - of the map's reaches on such a flowline only those that drain about what it does (_own, the readings' rule): a brook NHDPlus
    doesn't map carries the number of the river below it, and nobody measured the brook
  - not a reach with trout evidence of its own (scoring.trout_signs: a survey, a designation, stocking): water that
    holds trout is no fishless water, whatever a station nearby reads
On the card, not in the score (its "Water quality" line, card(); 2026-12-29):
  - the reading we hold, whatever it says (shown(), reading()): "pH 6.8 measured (2012–2024, 14 readings)"; the last
    one's year where it is over RECENT_YEARS old; a volunteers' kit named as one, and left out where a probe contradicts
    it. No reading: nothing about pH, never "fine"
  - what the state lists the water for (waterlists.py: the state's own newest list, or EPA's copy): too warm, low
    oxygen, too acid, a pH that is too high, a metal, silt. A listing says the water fails the state's criterion somewhere
    along the unit, often only in part, and many listed creeks hold trout in their cleaner stretches; a cold-water
    criterion is failed by creeks trout live in all year. "pH" alone is not called acid: the state's own words, or the
    readings on that water, tell which way (in south-east Pennsylvania 20 of 21 are too high), else neither is said

Written per range as output/<range>/chem_streams.csv (sid, MARKS, READING, listings), made again when missing, older than
the range's streams_scored.gpkg, of other reaches, or without the columns of today's. A table without listings (of a
build that could not read them) gets those alone; its measured marks, which the score reads, stay as they are.
"""
import os, re, datetime as dt
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import box
from config import REGIONS, CRS, SHARED, AREA_STATES
import waterlists

PH_MAX = 5.0             # median pH under this: too acid for trout (brook trout fail below about 5; eggs and fry first)
PH_SURE = 4.5            # under this the measurement outranks a state's trout water list (the user, 2026-12-28)
LOW, HIGH = 6.5, 8.5     # the usual limits of the states' criteria: a reading outside tells which way a listed pH is off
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


_rows = None


def _portal():
    """The Portal's pH readings in the box since 1995 (wqprows.readings) and its stations by their id, read once."""
    global _rows
    if _rows is None:
        import wqprows
        b = _bounds()
        res, st = _wqp("Result", b), _wqp("Station", b)
        _rows = (wqprows.readings(res, lo=1, hi=12),
                 st.drop_duplicates("MonitoringLocationIdentifier").set_index("MonitoringLocationIdentifier"))
    return _rows


def _places(g, st):
    """g (by station id) with name, lat, lon and side (on an unnamed side stream, by the station's name or description);
    stations of no known place are left out."""
    say = "MonitoringLocationDescriptionText"
    words = [st["MonitoringLocationName"], st[say] if say in st else pd.Series("", index=st.index)]
    side = words[0].fillna("").astype(str).map(on_side) | words[1].fillna("").astype(str).map(on_side)
    g = g.join(st[["MonitoringLocationName", "LatitudeMeasure", "LongitudeMeasure"]].assign(side=side), how="inner")
    return g.rename(columns={"MonitoringLocationName": "name", "LatitudeMeasure": "lat", "LongitudeMeasure": "lon"})


def _discharge(names):
    return names.fillna("").astype(str).map(lambda x: bool(DISCHARGE.search(x)) and not RELATIVE.search(x))


def _srbc():
    """SRBC's continuous stations (tempsites.srbc_ph: their July-August days' pH, a day counting as a reading): the Portal
    has none of them. In central PA's box they read Morris Run at pH 3.2 and the Tioga River at Blossburg at 3.8, which no
    Portal station reads (2026-12-10; the Tioga drains north, outside the map's basins today)."""
    import tempsites, netfetch
    try:
        return tempsites.srbc_ph(tuple(_bounds()))
    except Exception as e:               # noqa: BLE001 (no SRBC: the Portal's stations alone)
        netfetch.note(f"no SRBC pH ({netfetch._short(e)}); the Water Quality Portal's stations alone")
        return pd.DataFrame()


def stations():
    """The area's stream stations with pH readings: id, name, lat, lon, ph (median of the recent readings, a probe's or
    laboratory's alone where there are MIN_READS of them), n, y1, kit (a strip's or a colour kit's are among them),
    side (on an unnamed side stream, by its name or description),
    discharge (a mine pipe or tunnel by its name)."""
    r, st = _portal()
    r = r[r.date.dt.year > dt.date.today().year - RECENT_YEARS]
    r = one_station(r.assign(kit=by_kit(r)), st)
    probes = r[~r.kit].groupby("MonitoringLocationIdentifier").v.transform("size") >= MIN_READS
    probed = set(r.loc[probes.index[probes], "MonitoringLocationIdentifier"])
    r = r[~r.kit | ~r.MonitoringLocationIdentifier.isin(probed)]
    g = r.groupby("MonitoringLocationIdentifier").agg(ph=("v", "median"), n=("v", "size"), y1=("date", "max"), kit=("kit", "any"))
    g = _places(g, st)
    g["y1"] = g.y1.dt.year
    g = g.rename_axis("id").reset_index()
    sr = _srbc()
    if len(sr):
        g = pd.concat([g, sr[sr.y1 > dt.date.today().year - RECENT_YEARS][["id", "name", "lat", "lon", "ph", "n", "y1"]]
                       .assign(kit=False, side=False)], ignore_index=True)
    g["discharge"] = _discharge(g.name)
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


class Creeks:
    """NHDPlus V2's flowlines, with the stations st placed on them: st's rows on a known flowline, with comid, da (its
    drainage, km2) and h (its hydroseq); the mines' own pipes (discharge) apart, in no creek. off: the stations on no
    known flowline (nor on an unnamed side stream by their words)."""

    def __init__(self, st):
        v2 = gpd.read_file(f"{SHARED}/flow/nhdplus_v2.gpkg", columns=["comid", "gnis_name", "ftype", "hydroseq", "dnhydroseq",
                                                                      "totdasqkm"]).drop_duplicates("comid").to_crs(CRS)
        v2 = v2[v2.ftype.isin(["StreamRiver", "ArtificialPath"])].reset_index(drop=True)
        sn = snap(st, v2)
        st = st.assign(comid=[c for c, _ in sn], da=[a for _, a in sn])
        self.off = st[st.comid.isna() & ~st.discharge & (~st.side.astype(bool) if "side" in st else True)]
        st = st.dropna(subset=["comid"])
        self.hs = dict(zip(v2.comid.astype("int64"), v2.hydroseq))
        self.cid = dict(zip(v2.hydroseq, v2.comid.astype("int64")))
        self.dn = dict(zip(v2.hydroseq, v2.dnhydroseq))
        self.ta = dict(zip(v2.hydroseq, v2.totdasqkm))
        self.gnis = dict(zip(v2.hydroseq, v2.gnis_name.fillna("").astype(str)))
        self.up = {}                                  # the flowline with the most drainage above each
        for h, d, a in zip(v2.hydroseq, v2.dnhydroseq, v2.totdasqkm):
            if d not in self.up or a > self.ta[self.up[d]]:
                self.up[d] = h
        st = st[~st.discharge & st.comid.astype("int64").isin(self.hs)].reset_index(drop=True)
        st["kit"] = st.kit.astype(bool) if "kit" in st else False
        st["h"] = [self.hs[int(c)] for c in st.comid]
        self.st, self.xy = st, gpd.GeoSeries(gpd.points_from_xy(st.lon, st.lat), crs=4326).to_crs(CRS)
        self.x, self.y = self.xy.x.to_numpy(), self.xy.y.to_numpy()

    def down(self, h, da, times=CARRY):
        """The flowlines from h down the same stream, until the drainage has grown `times` (doubled)."""
        top = self.ta.get(h) or da
        lim, first, path = times * (top if np.isfinite(top) and top > 0 else 0), True, []
        while h in self.cid and (first or self.ta.get(h, np.inf) <= lim):
            path.append(h)
            first, h = False, self.dn.get(h)
        return path

    def above(self, h, times):
        """The flowlines above h on the same stream while they drain h's area over `times` or more."""
        least, path, h = (self.ta.get(h) or np.inf) / times, [], self.up.get(h)
        while h in self.cid and self.ta.get(h, 0) >= least:
            path.append(h)
            h = self.up.get(h)
        return path

    def beside(self, i):
        """The other stations on station i's creek within NEAR_M (by its name, or up or down the same stream), and how far."""
        st, x, far = self.st, self.st.loc[i], np.hypot(self.x - self.x[i], self.y - self.y[i])
        mine = set(self.down(x.h, x.da))
        out = [j for j in np.flatnonzero(far <= NEAR_M) if j != i and (
            st.h[j] in mine or (self.gnis[st.h[j]] and self.gnis[st.h[j]] == self.gnis[x.h]) or x.h in self.down(st.h[j], st.da[j]))]
        return st.loc[out].assign(far=far[out])


def acid_comids(st, listed=None):
    """{comid: (pH, station name, by, km2)}: the NHDPlus flowlines acid by the rule above, from the stations st, and what each
    drains; by: "probe", or "list" where a kit's reading is backed by the state's listing alone. listed(): the units the states list
    (waterlists.lines), asked for only when a kit's reading needs them."""
    st = st[st.n >= MIN_READS]
    if not len(st):
        return {}
    net = Creeks(st)
    st = net.st
    ok = set(st.h[st.ph >= PH_OK])
    lines, out = None, {}
    for i, x in st[st.ph < PH_MAX].iterrows():
        near = net.beside(i)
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
                        lines = lines[lines.codes.str.split(",").map(lambda c: bool({"acid", "ph"} & set(c)))].to_crs(CRS).geometry
                if not len(lines) or not (lines.distance(net.xy[i]) <= SNAP_M).any():
                    continue                            # a kit alone: not near-certain
                by = "list"
        for k, h in enumerate(net.down(x.h, x.da)):
            if k and h in ok:
                break
            c = net.cid[h]
            if c not in out or (by != "probe", ph) < (out[c][2] != "probe", out[c][0]):
                out[c] = (round(float(ph), 2), str(x["name"]), by, float(net.ta.get(h, np.nan)))
    return out


# ---- the readings the cards show (2026-12-29): any value, not the acid ones alone ----

def shown():
    """The pH readings for the cards, by flowline: {comid: dict(ph_med, ph_lo, ph_hi, ph_n, ph_y0, ph_y1, ph_kit, km2)}, and the
    stations they come from (id, lat, lon, low, high: a probe's readings under LOW and over HIGH), by which a listing "for
    pH" gets its direction (direction()); and the probes' stations on no known flowline (compute() looks for their reach).

    A flowline's value is the median of all readings at its stations over the last RECENT_YEARS years; with none in them,
    of the older ones (the card then says when it was last measured). Where its stations differ by more than CONTRADICTS
    (below and above a treatment plant), the lowest and the highest station's median. A probe's or laboratory's
    readings; strips' and colour kits' only where there are none, and not where a probe on the same creek within NEAR_M
    reads more than CONTRADICTS off. The value holds up and down the same stream while its drainage is about the same
    (SAME_WATER); a flowline with stations of its own keeps its own."""
    r, st = _portal()
    r = one_station(r.assign(kit=by_kit(r)), st)
    r = pd.DataFrame(dict(id=r.MonitoringLocationIdentifier, y=r.date.dt.year, v=r.v, kit=r.kit))
    # each station's probe and kit readings apart: the last RECENT_YEARS years', or the older ones
    r = r[r.y.gt(dt.date.today().year - RECENT_YEARS) | r.groupby(["id", "kit"]).y.transform("max").le(dt.date.today().year - RECENT_YEARS)]
    g = r.groupby(["id", "kit"]).agg(ph=("v", "median"), n=("v", "size"), y0=("y", "min"), y1=("y", "max"),
                                     low=("v", lambda v: int((v < LOW).sum())), high=("v", lambda v: int((v > HIGH).sum())))
    g = _places(g.reset_index("kit"), st).rename_axis("id").reset_index()
    sr = _srbc()
    if len(sr):
        g = pd.concat([g, sr.assign(kit=False, side=False, low=(sr.ph < LOW) * sr.n, high=(sr.ph > HIGH) * sr.n)], ignore_index=True)
    g["discharge"] = _discharge(g.name)
    if not len(g):
        return {}, g, g
    net = Creeks(g)
    g, loose = net.st, net.off[~net.off.kit.astype(bool)]
    vals = {k: x.to_numpy() for k, x in r.groupby(["id", "kit"]).v}
    drop = []
    for i, x in g[g.kit].iterrows():
        near = net.beside(i)
        # (the station's own probe too, where it has both)
        near = pd.concat([near, g[g.id.eq(x.id) & ~g.kit]])
        if ((near.ph - x.ph).abs().gt(CONTRADICTS) & ~near.kit).any():
            drop.append(i)
    g = g.drop(index=drop)
    recent, out = dt.date.today().year - RECENT_YEARS, {}
    for kit in (False, True):
        here = {}
        for h, x in g[g.kit.eq(kit)].groupby("h"):
            if x.y1.max() > recent:
                x = x[x.y1 > recent]
            v = np.concatenate([vals.get((i, kit), np.repeat(p, n)) for i, p, n in zip(x.id, x.ph, x.n)])
            sure = x[x.n >= MIN_READS]
            apart = len(sure) > 1 and sure.ph.max() - sure.ph.min() > CONTRADICTS
            here[h] = dict(ph_med=round(float(np.median(v)), 2), ph_lo=round(float(sure.ph.min()), 2) if apart else np.nan,
                           ph_hi=round(float(sure.ph.max()), 2) if apart else np.nan, ph_n=int(x.n.sum()), ph_y0=int(x.y0.min()),
                           ph_y1=int(x.y1.max()), ph_kit=int(kit), km2=net.ta.get(h, np.nan))
        far = {}
        for h, d in here.items():
            for k in (*net.above(h, SAME_WATER), *net.down(h, d["km2"], SAME_WATER)[1:]):
                if k in here:
                    break                               # another station's own water from here on
                off = abs(np.log((net.ta.get(k) or np.nan) / d["km2"])) if d["km2"] else np.inf
                if k not in far or off < far[k][0]:
                    far[k] = (off, d)
        for h, d in {**{k: dict(d, km2=net.ta.get(k, np.nan)) for k, (_, d) in far.items()}, **here}.items():
            out.setdefault(net.cid[h], d)
    return out, g, loose


def _tenth(ph):
    return f"{ph + 1e-6:.1f}"                          # (4.35 is 4.4, as anyone rounds it)


def reading(ph, n, y0, y1, kit=0, lo=np.nan, hi=np.nan):
    """The card's words for a pH reading: "pH 6.8 measured (2012–2024, 14 readings)"; "" for none (nothing is said of a
    creek without one: "no reading" is not "fine")."""
    if pd.isna(ph):
        return ""
    val = f"{_tenth(lo)} to {_tenth(hi)}" if pd.notna(lo) and pd.notna(hi) else _tenth(ph)
    n, y1, y0 = int(n), int(y1), int(y1 if pd.isna(y0) else y0)
    who, many = "volunteers' kit, " if kit else "", f"{n:,} reading{'s' if n != 1 else ''}"
    if y1 <= dt.date.today().year - RECENT_YEARS:
        return f"pH last measured {y1}: {val} ({who}{many})"
    return f"pH {val} measured ({who}{y0 if y0 == y1 else f'{y0}–{y1}'}, {many})"


# ---- what the states list the waters for (waterlists.py): its codes, in the order and words of the card ----
WORDS = {"temp": "too warm", "do": "low oxygen", "acid": "too acid", "high": "pH too high", "ph": "pH out of limits",
         **{m: m for m in waterlists.METALS}, "metals": "metals", "silt": "silt", "life": "poor stream life"}
MANY = 3                 # more metals than this by name: "metals"


def words(codes):
    """The card's words for a reach's listings, "" for none."""
    has = [c for c in str(codes).split(",") if c]

    def say(cs):
        cs = set(cs)
        if len(cs & set(waterlists.METALS)) > MANY:
            cs = cs - set(waterlists.METALS) | {"metals"}
        return ", ".join(w for c, w in WORDS.items() if c in cs)
    own, group = say(c for c in has if not c.endswith("*")), say(c[:-1] for c in has if c.endswith("*"))
    # (a group: the state's test was somewhere among them, and many of its creeks are fine)
    if not own:
        return f"State's impaired list (small creeks here as one group): {group}" if group else ""
    return f"State's impaired list: {own}" + (f" · small creeks here as one group: {group}" if group else "")


def listing_lines():
    """The listed units of the map's states (waterlists.lines), a "pH" of no stated direction given one by the readings on
    that water where they tell (direction)."""
    g = waterlists.lines(tuple(_bounds()), AREA_STATES)
    if g is None or not g.codes.str.split(",").map(lambda c: "ph" in c).any():
        return g
    import netfetch
    try:
        return direction(g, _shown()[1])
    except Exception as e:             # noqa: BLE001 (no readings: "pH out of limits" says neither way)
        netfetch.note(f"which way the pH listings are off: no readings ({netfetch._short(e)})")
        return g


def direction(lines, st):
    """lines (waterlists.lines) with "ph" made "acid" or "high" where the probes' readings at the stations st on that unit
    are out of the usual limits (LOW, HIGH) on one side, twice as often as on the other or more."""
    st = st[~st.kit.astype(bool)]
    pts = gpd.GeoSeries(gpd.points_from_xy(st.lon, st.lat), crs=4326).to_crs(CRS).values
    lines = lines.copy()
    tell = lines.index[lines.codes.str.split(",").map(lambda c: "ph" in c)]
    geo = lines.geometry.loc[tell].to_crs(CRS)
    # a unit drawn in pieces is one water: its stations together
    at = {}
    if len(pts):
        import shapely
        tree = shapely.STRtree(pts)
        for i, g in geo.items():
            at.setdefault((lines.state[i], lines.unit[i]), set()).update(tree.query(g, predicate="dwithin", distance=SNAP_M).tolist())
    codes = lines.codes.copy()
    for i in tell:
        k = sorted(at.get((lines.state[i], lines.unit[i]), ()))
        low, high = st.low.iloc[k].sum(), st.high.iloc[k].sum()
        way = "acid" if low and low >= 2 * high else "high" if high and high >= 2 * low else "ph"
        codes[i] = ",".join(sorted(waterlists.tidy(set(codes[i].split(",")) - {"ph"} | {way})))
    lines["codes"] = codes
    return lines


def listings(region_geoms, lines):
    """For reach lines (CRS): the codes of the listed units they run along (within 30 m, for half their length or more,
    a unit's pieces together), "" for none. A code only a group of creeks gives has a "*"."""
    import shapely
    out = np.full(len(region_geoms), "", object)
    if lines is None or not len(lines):
        return out
    # piece by piece: a watershed unit's hundreds of creeks are one shape, slow to cut a reach with
    lines = lines.to_crs(CRS).explode(index_parts=False)
    lines = lines[~lines.geometry.is_empty]
    geo = lines.geometry.values
    zone = np.where(shapely.get_dimensions(geo) == 2, geo, shapely.buffer(geo, 30))      # (Washington's are strips already)
    tree = shapely.STRtree(zone)
    codes = [[c + ("*" if g else "") for c in str(x).split(",") if c] for x, g in zip(lines.codes, lines.group)]
    for i, g in enumerate(region_geoms):
        if g is None or g.is_empty:
            continue
        along = {}
        for j in tree.query(g, predicate="intersects"):
            cut = shapely.intersection(g, zone[j])
            for c in codes[j]:
                along.setdefault(c, []).append(cut)
        got = {c for c, cuts in along.items() if shapely.length(shapely.union_all(cuts)) >= 0.5 * g.length}
        # listed by itself too (or more exactly): the group's says no more
        own, group = waterlists.tidy(c for c in got if not c.endswith("*")), {c[:-1] for c in got if c.endswith("*")}
        group = waterlists.tidy(group | own) - own - ({"metals"} if own & set(waterlists.METALS) else set()) \
            - ({"ph"} if own & {"acid", "high"} else set())
        out[i] = ",".join(sorted([*own, *(c + "*" for c in group)]))
    return out


READING = ["ph_med", "ph_lo", "ph_hi", "ph_n", "ph_y0", "ph_y1", "ph_kit"]


REACH_M = 30             # a station on no NHDPlus flowline reads the drawn reach within this


def compute(mine, acid, read=None, off=None):
    """The measured marks of one range's reaches mine (with comid): sid, MARKS; and READING, the reading its card shows (read:
    shown()'s flowlines); both only where the reach drains about what the flowline does (a brook NHDPlus doesn't map is
    matched to the river it joins: not its water. Until 2026-12-30 only the readings asked that, not the marks). off: shown()'s stations on creeks NHDPlus doesn't
    map or draws elsewhere (Rocky Brook's of 2023): the reach within REACH_M of one gets its reading."""
    c = pd.to_numeric(mine["comid"], errors="coerce") if "comid" in mine else pd.Series(np.nan, index=mine.index)
    hit = [acid.get(int(x)) if pd.notna(x) else None for x in c]
    hit = [h if h and _own(h[3], a) else (np.nan, "", "", np.nan) for h, a in zip(hit, _drains(mine))]
    return pd.DataFrame({"sid": mine.sid.values, **{k: [h[i] for h in hit] for i, k in enumerate(MARKS)}}).assign(**_reading(mine, c, read or {}, off))


def _drains(mine):
    return next((pd.to_numeric(mine[k], errors="coerce") for k in ("area_full_km2", "area_km2") if k in mine), pd.Series(np.nan, index=mine.index))


def _own(line, reach):
    """Is a flowline that drains `line` km2 the reach's own, which drains `reach`? (not known: yes)"""
    return not (line > SNAP_SPAN * reach or reach > SNAP_SPAN * line)


def _reading(mine, comid, read, off=None):
    km2 = _drains(mine)
    got = [read.get(int(x)) if pd.notna(x) else None for x in comid]
    got = [d if d and _own(d["km2"], a) else {} for d, a in zip(got, km2)]
    if off is not None and len(off) and len(mine):
        import shapely
        pts = gpd.GeoSeries(gpd.points_from_xy(off.lon, off.lat), crs=4326).to_crs(CRS).values
        tree = shapely.STRtree(mine.to_crs(CRS).geometry.values)
        names = (mine["name"] if "name" in mine else pd.Series("", index=mine.index)).fillna("").astype(str).str.lower().to_numpy()
        # (the latest record first: a reach with two such stations shows that one's)
        for _, x in off.assign(p=pts).sort_values(["y1", "n"], ascending=False).iterrows():
            i, d = tree.query(x.p, predicate="dwithin", distance=REACH_M), None
            if not len(i):
                continue
            i, a = i[np.argsort(shapely.distance(tree.geometries[i], x.p))], km2.to_numpy()[i]
            if np.isfinite(a).any() and np.nanmax(a) > SNAP_SPAN * max(np.nanmin(a), 1e-6):       # (a confluence, as snap())
                i = [k for k in i if names[k] and names[k] in str(x["name"]).lower()]
            if len(i) and not got[i[0]]:
                got[i[0]] = dict(ph_med=round(float(x.ph), 2), ph_n=int(x.n), ph_y0=int(x.y0), ph_y1=int(x.y1), ph_kit=0)
    return {c: [d.get(c, np.nan) for d in got] for c in READING}


_acid = _read = None
MARKS = ["acid_ph", "acid_site", "acid_by", "acid_km2"]       # (acid_km2: what the marked flowline drains)


def _shown():
    """shown(), worked out once."""
    global _read
    if _read is None:
        _read = shown()
    return _read


def attach(s, dirs):
    """s (06_map.py's reaches, any CRS, with comid) with MARKS, READING and listings from each range's chem_streams.csv,
    made or made again here when missing, older than the range's streams_scored.gpkg, of other reaches, or without the
    columns of today's (acid_by, 2026-12-29: before it a colour kit's reading alone could mark a creek; ph_n, the same
    day: before it no reading of 5.0 or more was kept, and the listings were EPA's alone; acid_km2, 2026-12-30: before it a
    brook NHDPlus doesn't map had the mark of the river it joins).
    A failure to read the chemistry leaves the range unmarked, with a NOTE (its last marks stay where only the readings
    are missing); one to read the listings leaves them out. Neither is kept, so the next build reads them."""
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
        read = True
        marks = (t is not None and set(t.sid) == set(mine.sid) and "acid_by" in t
                 and not (os.path.exists(src) and os.path.getmtime(p) < os.path.getmtime(src)))
        if not (marks and "ph_n" in t and "acid_km2" in t):
            old = t
            try:
                if _acid is None:
                    _acid = acid_comids(stations(), lines)
                t = compute(mine, _acid, _shown()[0], _shown()[2])
            except Exception as e:     # noqa: BLE001 (no chemistry: nothing marked)
                netfetch.note(f"{region}: no water chemistry ({netfetch._short(e)}); "
                              + ("its last marks stay, no reading on the cards" if marks else "no creek marked acid"))
                t = (old.reindex(columns=["sid", *MARKS]) if marks else pd.DataFrame({"sid": mine.sid.values, "acid_ph": np.nan, "acid_site": "",
                                                                      "acid_by": "", "acid_km2": np.nan})).assign(**{c: np.nan for c in READING})
                read = False
            if read:
                t.to_csv(p, index=False)
        if "listings" not in t:
            try:
                g = dict(zip(mine.sid, listings(mine.to_crs(CRS).geometry.values, lines())))
                t = t.assign(listings=t.sid.map(g))
                if read:
                    t.to_csv(p, index=False)
            except Exception as e:     # noqa: BLE001 (no listings: no labels; the measured marks stand)
                netfetch.note(f"{region}: no state listings ({netfetch._short(e)}); no reach labelled listed")
                t = t.assign(listings="")
            ls = t.listings.fillna("").astype(str)
            n = pd.Series([c.rstrip("*") for x in ls for c in x.split(",") if c]).value_counts()
            print(f"{region}: water chemistry (chemistry.py): {int(t.acid_ph.notna().sum())} reaches measured under "
                  f"pH {PH_MAX}, a pH reading on {int(t.ph_med.notna().sum())}; {int(ls.ne('').sum())} on waters a state lists as "
                  f"impaired ({', '.join(f'{n[c]} {w}' for c, w in WORDS.items() if n.get(c)) or 'none'}; "
                  f"{int(ls.map(lambda x: bool(x) and all(c.endswith('*') for c in x.split(','))).sum())} only in a group of creeks)")
        for c in ("acid_site", "acid_by", "listings"):
            t[c] = t[c].fillna("").astype(str)
        frames.append(t[["sid", *MARKS, *READING, "listings"]])
    s = s.drop(columns=[c for c in [*MARKS, *READING, "listings"] if c in s])
    if not frames:
        return s.assign(acid_ph=np.nan, acid_site="", acid_by="", acid_km2=np.nan, **{c: np.nan for c in READING}, listings="")
    s = s.merge(pd.concat(frames, ignore_index=True), on="sid", how="left")
    for c in ("acid_site", "acid_by", "listings"):
        s[c] = s[c].fillna("")
    return s


def card(r):
    """The card's "Water quality" line of one reach (a row with acid_factor, acid_ph, READING and listings), "" where nothing is
    known: the reading we hold, that the water is too acid for trout where the score is marked down for it, and what the
    state lists it for."""
    low = r.get("acid_factor", 1.0) < 1
    ph = reading(r.get("ph_med"), r.get("ph_n"), r.get("ph_y0"), r.get("ph_y1"), r.get("ph_kit") == 1, r.get("ph_lo"), r.get("ph_hi"))
    if low:
        if not ph or r.get("ph_med") >= PH_MAX:            # (its own station reads better: the one above it decides)
            ph = (ph + " · " if ph else "") + f"pH {_tenth(r['acid_ph'])} measured upstream"
        ph += ": too acid for trout (fish score × 0.2)"
    return " · ".join(x for x in (ph, words(r.get("listings") or "")) if x)
