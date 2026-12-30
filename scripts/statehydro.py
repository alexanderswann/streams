"""States' own stream maps: their flow classes (perennial / intermittent / ephemeral) and fish-bearing flags, read along
the map's reaches by 05_score.py (2026-12-10, the data upgrade's gaps #7 and #20).

NHD's perennial / intermittent label is the only flow class the maps read. Several states map their streams again,
from lidar or from field surveys, and say which hold water all year:
  vt_vhd     Vermont's hydrography (VHD) cartographic lines, VCGI: NHD HR's own lines with the class of the USGS
             logistic-regression model (SIR 2006-5217) on each; in central_vt it maps 2,870 mi intermittent where NHD
             says perennial (the overview's inventory, 2026-12-10)
  va_dcr     Virginia DCR's perennial-stream dataset (the Soil and Water Conservation Board's method, 2025)
  or_odf     Oregon ODF's statewide flow line (the Private Forest Accord's lidar stream network): its permanence only
             where a survey set it (StreamPermanenceSource 2; the rest is copied from NHD), and its fish presence
             only where it was found on the ground (survey verified, or by physical features)
  or_blm     BLM Oregon/Washington's hydrography flowlines: flow regime, and fish presence or absence where verified
Vermont's ephemeral drainage network (vt_eph; ANR, Municipal Roads General Permit) classes every line ephemeral and runs
under rivers too: its call is stored on each reach and shown only where no map calls the creek intermittent or wetter.
How 05_score.py uses them follows the user's rule ("never show a wet creek as dry"; mark down only near-certain
non-trout water): a state's class can raise a reach's class as NHD's own class read along the reach does (perennial
along PERENNIAL_SHARE of its points; on a reach NHD leaves unmapped or ephemeral, the class on half of them), never
lower it. A state's drier class than the map's is shown in the popup ("Vermont's stream map has it intermittent")
and changes nothing. Fish presence found on the ground is shown in the popup and changes nothing; modelled, assumed
or unverified fish calls are not shown.

Each source's statewide file is downloaded once to data/raw/_national/state_hydro/ (as the agency publishes it: a file
download, or ArcGIS Hub's export of the layer; no paging through the services: the playbook's rule 8) and fetched
again after REFRESH_DAYS. Only the sources of the states the area's boxes cross (TIGER's state outlines) are fetched.
A source that can't be fetched, with no copy, is left out with a NOTE: the step goes on without it.
North Carolina's ATLAS hydrography 2.1 is not among them since 2026-12-29. It waited here for ArcGIS Hub's export of
the layer (26 million lines), which never finishes, so its file never came and no reach ever carried its word. The lines
of our three maps were read from its service on 2026-12-18 and 19 instead, and give the creeks' names (statestreams.py).
As a class they say little: every line flows "at least 3 months a year". Read here, that would raise 4,460 reaches
(2,511 mi) that NHD leaves without a class to "intermittent", nearly all of them on w_nc, where many may run all year:
not done without a test of the scores.
lines() gives the area's lines, clipped to its boxes, in the area's CRS, kept in SHARED/state_hydro.gpkg (made again
when the boxes or a source file change)."""
import os, json, time, datetime as dt, functools
import numpy as np, pandas as pd, geopandas as gpd, shapely, pyogrio
from config import CRS, NATIONAL, REGIONS, SHARED
import netfetch

DIR = f"{NATIONAL}/state_hydro"
OUT = f"{SHARED}/state_hydro.gpkg"
REFRESH_DAYS = 90
UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
HUB = "https://hub.arcgis.com/api/download/v1/items"
VERSION = 6


def _hub(item, fmt, layer, path):
    """ArcGIS Hub's export of an item's layer, saved to `path`: Hub makes it once and serves it as a file."""
    def fetch():
        for _ in range(4):
            r = netfetch.fetch("GET", f"{HUB}/{item}/{fmt}", timeout=120, headers=UA,
                               params=dict(redirect="false", layers=layer), ok=lambda r: r.status_code < 500)
            js = r.json()
            if js.get("status") == "Completed" and js.get("resultUrl"):
                return _file(js["resultUrl"], path)
            if "status" not in js:
                raise netfetch.FetchError(f"Hub: {js.get('message') or js.get('errors')}")
            netfetch.wait(30, f"{HUB}/{item}")
        raise netfetch.FetchError("Hub's export is not ready")
    return fetch


def _file(url, path):
    tmp = f"{path}.part"
    netfetch.urlretrieve(url, tmp, read=300, limit=7200)
    os.replace(tmp, path)
    return path


def _item(item, path):
    return lambda: _file(f"https://www.arcgis.com/sharing/rest/content/items/{item}/data", path)


def _unzip(path, member):
    import zipfile
    d = path[:-4]
    if not os.path.exists(f"{d}/{member}") or os.path.getmtime(f"{d}/{member}") < os.path.getmtime(path):
        with zipfile.ZipFile(path) as z:
            z.extractall(d)
    return f"{d}/{member}"


def _gdb(path):
    """The one geodatabase in a zip Hub exports (its folder name is made up at each export)."""
    import glob, zipfile
    d = path[:-4]
    if not os.path.isdir(d) or os.path.getmtime(d) < os.path.getmtime(path):
        import shutil
        shutil.rmtree(d, ignore_errors=True)
        with zipfile.ZipFile(path) as z:
            z.extractall(d)
        os.utime(d)
    return sorted(glob.glob(f"{d}/*.gdb"))[0]


def _cls(m):
    return lambda v: m.get(v.strip() if isinstance(v, str) else v)


# key: (states, label (popup), credit, download file, fetch(path), opened(path) -> the file GDAL reads, layer,
#       columns, row -> (class, fish)); class in perennial / intermittent / ephemeral / None; fish a popup phrase or None
def _odf(r):
    perm = {1: "perennial", 2: "intermittent"}.get(r.StreamPermanence) if r.StreamPermanenceSource == 2 else None
    # A fish note only where someone checked the creek on the ground (a survey, or its physical features); ODF's
    # assumed and modelled calls are left out both ways: a model's "no fish" fell on 5,360 or_cascades reaches this
    # map scores 50 or more (replay 2026-12-10), and a note from a model would read as a finding.
    how = {2: "found by physical features", 3: "survey verified"}.get(r.FishVerificationMethod)
    fish = ({1: "fish-bearing", 2: "no fish"}.get(r.FishPresence))
    return perm, (f"{fish} ({how})" if fish and how else None)


def _blm(r):
    f = (r.HYD_FLOW or "").lower() if isinstance(r.HYD_FLOW, str) else ""
    cls = "perennial" if f.startswith("perennial") else "intermittent" if f.startswith("intermittent") else \
        "ephemeral" if f.startswith("ephemeral") else None
    # BLM codes fish PV (presence verified), PNV (presence not verified) or AV (absence verified); the verified two
    # only, as for ODF above.
    fb = r.FISHBEARING.strip().upper() if isinstance(r.FISHBEARING, str) else ""
    fish = {"PV": "fish-bearing (verified)", "AV": "no fish (verified)"}.get(fb)
    return cls, fish


SOURCES = {
    "vt_vhd": dict(
        states=("VT",), label="Vermont's stream map (VHD)", file="vt/vhdcarto.gpkg",
        credit="Vermont Hydrography Dataset cartographic lines (VCGI / VT ANR; classes from USGS SIR 2006-5217)",
        fetch=lambda p: _hub("5a8b0092518b4d409b87b4b51741a7a6", "geopackage", 0, p), opened=lambda p: p,
        cols=["FCODE"], row=lambda r: ({46006: "perennial", 46003: "intermittent"}.get(r.FCODE), None)),
    # Every line of it is ephemeral drainage and the layer has no other field. Its lines run under rivers too (23,520 of
    # central_vt's 24,702 reaches), so its call is stored on every reach and said in the popup only where no wetter
    # class stands (only_dry): "ephemeral" on the Winooski would show a wet river as dry.
    "vt_eph": dict(
        states=("VT",), label="Vermont's ephemeral drainage map", file="vt/ephemeral.zip", only_dry=True,
        credit="Vermont Ephemeral Drainage Network (Vermont ANR, Municipal Roads General Permit)",
        fetch=lambda p: _hub("3b0863d870654b8ab4a1b166e4076b0b", "filegdb", 1, p), opened=_gdb,
        cols=[], row=lambda r: ("ephemeral", None)),
    "va_dcr": dict(
        states=("VA",), label="Virginia DCR's perennial-stream map", file="va/perennial_streams.zip",
        credit="Perennial Streams (Virginia DCR, Soil and Water Conservation Board method)",
        fetch=lambda p: _hub("c8149b9e297347e1adc78c97d50a25ff", "shapefile", 0, p),
        opened=lambda p: f"/vsizip/{p}/Perennial_Streams.shp", cols=["Designatio"],
        row=lambda r: (_cls({"Perennial": "perennial", "Intermittent": "intermittent"})(r.Designatio), None)),
    "or_odf": dict(
        states=("OR",), label="Oregon ODF's stream map", file="odf/Hydrography_Flow_Line.zip",
        credit="Statewide Flow Line (Oregon Department of Forestry, Private Forest Accord)",
        fetch=lambda p: _item("07990886191242fa839e3f57ee19c242", p)(),
        opened=lambda p: _unzip(p, "Hydrography_Flow_Line.gdb"),
        cols=["FishPresence", "FishVerificationMethod", "StreamPermanence", "StreamPermanenceSource"], row=_odf),
    "or_blm": dict(
        states=("OR", "WA"), label="BLM's Oregon/Washington stream map", file="blm/blm_or_flowline.gpkg",
        credit="BLM OR/WA Hydrography Flowline (Bureau of Land Management, Oregon/Washington State Office)",
        fetch=lambda p: _hub("1bea60704baf4e2d838f803bd82a52f6", "geopackage", 1, p), opened=lambda p: p,
        cols=["HYD_FLOW", "FISHBEARING"], row=_blm),
}


@functools.lru_cache(None)
def boxes(crs=CRS):
    return gpd.GeoSeries([shapely.box(*v["bbox"]) for v in REGIONS.values()], crs=CRS).to_crs(crs).union_all()


@functools.lru_cache(None)
def area_states():
    """The states the boxes cross (TIGER 2024 outlines, areaclip's download)."""
    import areaclip
    if not os.path.exists(areaclip.ZIP):
        r = netfetch.fetch("GET", areaclip.URL, timeout=600, headers=UA)
        with open(areaclip.ZIP + ".tmp", "wb") as f:
            f.write(r.content)
        os.replace(areaclip.ZIP + ".tmp", areaclip.ZIP)
    st = gpd.read_file(f"zip://{areaclip.ZIP}", columns=["STUSPS"])
    b = boxes(st.crs)
    return tuple(sorted(st[st.intersects(b)].STUSPS))


def _path(key):
    """The source's statewide file, fetched when missing or older than REFRESH_DAYS; None when it can't be had."""
    s = SOURCES[key]
    p = f"{DIR}/{s['file']}"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p) and time.time() - os.path.getmtime(p) < REFRESH_DAYS * 86400:
        return p
    try:
        netfetch.keep_old(p, lambda: s["fetch"](p), s["label"])
    except Exception:                  # noqa: BLE001 (no copy: the step goes on without this source)
        return None
    return p if os.path.exists(p) else None


def keys():
    """The sources for this area's states."""
    st = set(area_states())
    return [k for k, s in SOURCES.items() if st & set(s["states"])]


def _read(key, p):
    s = SOURCES[key]
    src = s["opened"](p)
    info = pyogrio.read_info(src)
    bb = tuple(gpd.GeoSeries([boxes()], crs=CRS).to_crs(info["crs"]).total_bounds)
    df = pyogrio.read_dataframe(src, bbox=bb, columns=s["cols"])
    tb = info.get("total_bounds")
    if not len(df) and tb is not None and shapely.box(*tb).intersects(shapely.box(*bb)):
        # a file whose extent meets the boxes and gives nothing there: its spatial index is broken (Hub's export of
        # Vermont's ephemeral network, 2026-12-10): read it whole
        df = pyogrio.read_dataframe(src, columns=s["cols"])
        df = df[df.intersects(shapely.box(*bb))]
    if not len(df):
        return None
    df = df.to_crs(CRS)
    df.geometry = shapely.force_2d(df.geometry.values)
    cf = [s["row"](r) for r in df.itertuples()]
    out = gpd.GeoDataFrame({"src": key, "cls": [c for c, _ in cf], "fish": [f for _, f in cf]},
                           geometry=df.geometry.values, crs=CRS)
    out = out[out.cls.notna() | out.fish.notna()]
    out = out.explode(ignore_index=True)
    return out[out.intersects(boxes())]


@functools.lru_cache(None)
def lines():
    """The area's state lines (src, cls, fish, geometry) in the area's CRS; an empty frame when no source covers it."""
    ks = keys()
    paths = {k: _path(k) for k in ks}
    stamp = dict(v=VERSION, boxes=[list(v["bbox"]) for v in REGIONS.values()],
                 files={k: (os.path.getmtime(p) if p else None) for k, p in paths.items()})
    if os.path.exists(OUT) and os.path.exists(OUT + ".json"):
        with open(OUT + ".json") as f:
            if json.load(f) == stamp:
                return gpd.read_file(OUT)
    parts = [x for k, p in paths.items() if p for x in [_read(k, p)] if x is not None and len(x)]
    g = (pd.concat(parts, ignore_index=True) if parts else
         gpd.GeoDataFrame({"src": [], "cls": [], "fish": []}, geometry=[], crs=CRS))
    g = gpd.GeoDataFrame(g, geometry="geometry", crs=CRS)
    os.makedirs(SHARED, exist_ok=True)
    tmp = OUT[:-5] + ".tmp.gpkg"
    g.to_file(tmp, driver="GPKG") if len(g) else gpd.GeoDataFrame(
        {"src": ["x"], "cls": ["x"], "fish": ["x"]}, geometry=[shapely.Point(0, 0)], crs=CRS).iloc[:0].to_file(tmp)
    os.replace(tmp, OUT)
    with open(OUT + ".json", "w") as f:
        json.dump(stamp, f)
    missing = [SOURCES[k]["label"] for k, p in paths.items() if not p]
    if missing:
        netfetch.note(f"state stream maps not had, left out: {', '.join(missing)}")
    return g


STATE_FCODE = 9946006       # not an NHD code: marks a state's perennial line among the floor's lines


def floor_rows():
    """The area's perennial lines of every state source with a flow class, as rows beside NHD's (gnis_name, flow, fcode,
    geometry) for 05_score's floor vote: a state agency's year-round line counts like NHD's. Empty when no source has
    one for the area. Perennial only: a state's intermittent or ephemeral line is never a reason to draw a creek."""
    g = lines()
    g = g[g.cls.astype(str).eq("perennial")] if len(g) else g
    if not len(g):
        return gpd.GeoDataFrame({"gnis_name": [], "flow": [], "fcode": []}, geometry=[], crs=CRS)
    return gpd.GeoDataFrame({"gnis_name": None, "flow": "perennial", "fcode": STATE_FCODE}, index=range(len(g)), geometry=g.geometry.values, crs=CRS)


def classes(read):
    """Every source's class along a reach, for the reach's own columns: "vt_eph=ephemeral;vt_vhd=intermittent"."""
    return ";".join(f"{src}={most}" for src, (_, most, _) in sorted(read.items()) if most)


def label(key):
    return SOURCES[key]["label"] if key in SOURCES else key


RANK = {"unmapped": 0, "other": 0, "ephemeral": 1, "intermittent": 2, "perennial": 3}


def along(geoms, g, near_m, end_m, min_m, half=0.5, step=25.0):
    """What the state lines `g` (lines()) say along each line of `geoms`, read as 05_score.py reads NHD's class and
    names along a reach (name_by_share): points every `step` m short of its last `end_m`, each near a line within
    `near_m`. Per line a dict {source: (perennial share, the class on `half` or more of its points or None, the fish
    phrase on `half` or more or None)} and whether it is long enough (`min_m` short of its end) for its class to be
    raised. A line under that is read whole, for the popup's words alone."""
    out = [dict() for _ in geoms]
    long_ = np.zeros(len(geoms), bool)
    if not len(g):
        return out, long_
    P, own = [], []
    for i, ln in enumerate(geoms):
        if ln is None or ln.is_empty or ln.length == 0:
            continue
        L = ln.length - end_m
        long_[i] = L >= min_m
        L = L if long_[i] else ln.length
        d = np.arange(0.0, L + 1e-6, step)
        P.append(shapely.line_interpolate_point(ln, d))
        own.append(np.full(len(d), i))
    if not P:
        return out, long_
    P, own = np.concatenate(P), np.concatenate(own)
    npts = np.bincount(own, minlength=len(geoms))
    tree = shapely.STRtree(g.geometry.values)
    pi, li = tree.query(P, predicate="dwithin", distance=near_m)
    if not len(pi):
        return out, long_
    df = pd.DataFrame({"r": own[pi], "p": pi, "src": g.src.values[li], "cls": g.cls.values[li],
                       "fish": g.fish.values[li]})
    for (r, src), d in df.groupby(["r", "src"]):
        n = npts[r]
        c = d.dropna(subset=["cls"]).drop_duplicates(["p", "cls"]).groupby("cls").p.size() / n
        f = d.dropna(subset=["fish"]).drop_duplicates(["p", "fish"]).groupby("fish").p.size() / n
        out[r][src] = (float(c.get("perennial", 0.0)),
                       c.idxmax() if len(c) and c.max() >= half else None,
                       f.idxmax() if len(f) and f.max() >= half else None)
    return out, long_


def raised(read, cur, per_share):
    """(class, source) a state's lines raise a reach of class `cur` to, read along it (along()): perennial where one
    source's perennial lines lie along `per_share` of its points; on a reach NHD leaves unmapped, unclassified or
    ephemeral, the class on half of them when that is intermittent or perennial (an ephemeral line is no more water
    than none: the map values a reach NHD leaves unmapped above an ephemeral one); the highest, only above `cur`.
    (None, "") otherwise."""
    best = (None, "")
    for src, (per, most, _) in sorted(read.items()):
        c = ("perennial" if per >= per_share else most if cur in ("unmapped", "other", "ephemeral")
             and most in ("perennial", "intermittent") else None)
        if c and RANK[c] > RANK.get(cur, 0) and (best[0] is None or RANK[c] > RANK[best[0]]):
            best = (c, src)
    return best


def words(read, cls):
    """The popup's words for what the states' maps say along a reach now of class `cls`: a source's drier class
    ("Vermont's stream map (VHD) has it intermittent") and its fish flag ("Oregon ODF's stream map: fish-bearing
    (survey verified)"); "" when they say nothing."""
    w = []
    for src, (_, most, fish) in sorted(read.items()):
        if most and SOURCES.get(src, {}).get("only_dry"):
            if RANK.get(cls, 0) <= RANK["ephemeral"]:
                w.append(f"{label(src)} has it {most}")
        elif most and RANK[most] < RANK.get(cls, 0):
            w.append(f"{label(src)} has it {most}")
        if fish:
            w.append(f"{label(src)}: {fish}")
    return "; ".join(w)
