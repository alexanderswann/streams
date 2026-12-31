"""More waterfall and swimming-spot sources for 02f_known_falls.py (follow-up falls-barriers-2 of the one data upgrade,
2026-12-10; the agency inventory's open rows). Same rules as agencyfalls.py: a layer is read once per map box, a page a
second (geomatch.esri), kept 30 days (02f's cached()), and read only where the area's states are the layer's, so a new
area needs no list. Registered into agencyfalls.py's tables on import (URL, FIELDS, WHERE, STATES, LABEL, KEYLAB).

  ArcGIS layers (small state, county, park and research lists of falls; each its own source in the row's src so the
  merge folds a fall two of them share into one, and never two points of one source):
    thrive      UT Chattanooga THRIVE region waterfalls (TN GA AL; the height is part of some names: "Holly Creek Falls 15")
    nj_falls    NJ Geological and Water Survey's natural waterfalls of 4 ft and more, with measured heights (NJ)
    wv_falls    WV Atlas waterfalls (WV)
    rg_falls    Ricketts Glen State Park waterfalls with heights (Towson University student layer) (PA)
    pa_parks    DCNR state park and forest waterfalls story map (PA)
    sullco      Sullivan County, PA waterfalls (PA)
    pa_geo      DCNR Geoheritage features that are falls or cascades (PA)
    tu_nc       Trout Unlimited's 2023 natural barrier survey: measured drops with pool depths on western NC trout streams
    vt_sga      Vermont Stream Geomorphic Assessment Phase 2: field-mapped waterfall grade controls (VT)
    yct_mt      Montana FWP Yellowstone cutthroat assessment 2025: waterfall and cascade barriers (MT WY ID)
    swimholes   swimmingholes.org listings (an ArcGIS copy of the site's snapshot), swimming holes only (national)
    or_swim     Northwest Oregon swim holes (Portland State student layer) (OR)
    va_access   Virginia DCR aquatic access points flagged for swimming (VA)
  World Waterfall Database (wwd_rows) and USGS waterfalls and rapids V2.0 (usgs_rows): their hosts refuse Claude's
    agents by name, so both read only the files the user saves under user-fetched/ (USER_FETCHED); none saved, none read.
"""
import html, io, json, re, zipfile
import userfiles       # the folder of files the user fetched by hand (USER_FETCHED)
import os
import glob
import numpy as np
import geopandas as gpd
import agencyfalls as A
from agencyfalls import _s, _num, _hi, _kind

_UA = {"User-Agent": "stream-maps research (non-commercial)"}
LAB = {
    "thrive": "UTC THRIVE region waterfalls",
    "nj_falls": "NJ Geological and Water Survey natural waterfalls",
    "wv_falls": "WV Atlas waterfalls",
    "rg_falls": "Towson University's Ricketts Glen waterfalls",
    "pa_parks": "PA DCNR state park waterfalls",
    "sullco": "Sullivan County PA waterfalls",
    "pa_geo": "PA DCNR geoheritage features",
    "tu_nc": "Trout Unlimited 2023 natural barrier survey, NC",
    "vt_sga": "Vermont stream geomorphic assessment, field-mapped falls",
    "yct_mt": "Montana FWP Yellowstone cutthroat barriers",
    "swimholes": "swimmingholes.org listings",
    "or_swim": "Portland State University's Northwest Oregon swim holes",
    "va_access": "Virginia DCR aquatic access points",
    "wwd": "World Waterfall Database",
    "usgs": "USGS waterfalls and rapids V2.0",
    "ga": "gawaterfalls.com (Mark Ozboyd)",
    "wv_book": "West Virginia Waterfalls (R. Hartigan), mapped by WV DEP staff",
    "riverbrain": "RiverBrain (paddlers' list)",
}
_B = "https://services.arcgis.com"
SPEC = {   # key: (url, fields, where, states)
    "thrive": (f"{_B}/UnTXoPXBYERF0OH6/arcgis/rest/services/Thrive_Region_Waterfalls/FeatureServer/0",
               "OBJECTID,Waterfall,fallNAME1,fallNAME2", "1=1", ("TN", "GA", "AL")),
    "nj_falls": ("https://services1.arcgis.com/QWdNfRs7lkPq4g4Q/arcgis/rest/services/Natural_Waterfalls_in_New_Jersey/FeatureServer/16",
                 "ID,NAME,ALTNAME,TYPE_1,HEIGHT_1,STREAM", "1=1", ("NJ",)),
    "wv_falls": (f"{_B}/xdbDcZrQnv51VAwh/arcgis/rest/services/WV_Waterfalls/FeatureServer/0", "OBJECTID,TITLE", "1=1", ("WV",)),
    "rg_falls": ("https://services1.arcgis.com/ZwA0Q1mheCEc5yXS/arcgis/rest/services/RG_Falls_Locations_WFL1/FeatureServer/0",
                 "OBJECTID,Name,Height", "1=1", ("PA",)),
    "pa_parks": (f"{_B}/CPq7UDkBXVRqtgLR/arcgis/rest/services/Waterfalls_Pics/FeatureServer/0", "objectid,name", "1=1", ("PA",)),
    "sullco": (f"{_B}/v23hD9oBVGlp45Zy/arcgis/rest/services/Waterfalls_Sullco___Copy/FeatureServer/0",
               "FID,Name,Land_Type", "1=1", ("PA",)),
    "pa_geo": ("https://mapservices.pasda.psu.edu/server/rest/services/pasda/DCNR2/MapServer/36", "OBJECTID,SiteName",
               "SiteName LIKE '%Fall%' OR SiteName LIKE '%Cascade%'", ("PA",)),
    "tu_nc": ("https://services1.arcgis.com/754BERmVIq3RqSf8/arcgis/rest/services/survey123_93ca8c1f60c64f10865ce9d46e31ed12_results/FeatureServer/1",
              "objectid,streamname,droptobottom,droptosurface,pooldepth,tiered", "1=1", ("NC",)),
    "vt_sga": ("https://anrmaps.vermont.gov/arcgis/rest/services/map_services/MAP_ANR_ANRATLASRIVERSMANAGEMENT_WM_NOCACHE/MapServer/15",
               "OBJECTID_12,SGAT_ID,RchID", "1=1", ("VT",)),
    "yct_mt": ("https://fwp-gis.mt.gov/arcgis/rest/services/fish/yctStatus/FeatureServer/3",
               "OBJECTID,BARID,GNIS_NAME,BARRIERTYPEDESC,BARRIERBLOCKAGEDESC",
               "UPPER(BARRIERTYPEDESC) LIKE '%WATERFALL%' OR UPPER(BARRIERTYPEDESC) LIKE '%CASCADE%'", ("MT", "WY", "ID")),
    "swimholes": (f"{_B}/hRUr1F8lE8Jq2uJo/arcgis/rest/services/Swimming_holes_in_the_USA/FeatureServer/0",
                  "F__OBJECTID,holename,areaname,type,accuracy", "type = 'SH'", None),
    "or_swim": ("https://services2.arcgis.com/6Miy5NqQWjMYTGFY/arcgis/rest/services/Northwest_Oregon_Swim_Holes/FeatureServer/0",
                "ID,Name,River", "1=1", ("OR",)),
    "va_access": ("https://services1.arcgis.com/PxUNqSbaWFvFgHnJ/arcgis/rest/services/Water_access_points/FeatureServer/0",
                  "OBJECTID,src_name,a_swm", "1=1", ("VA",)),
}
for _k, (_u, _f, _w, _s_) in SPEC.items():
    A.URL[_k], A.FIELDS[_k], A.WHERE[_k] = _u, _f, _w
    if _s_:
        A.STATES[_k] = _s_
    A.KEYLAB[_k] = _k
    A.LABEL[_k] = LAB[_k]
A.LABEL["wwd"], A.LABEL["usgs"] = LAB["wwd"], LAB["usgs"]
SRC_LABELS = {"NHD rapids": "USGS NHD", "NHD lines": "USGS NHD", "GA waterfalls list": LAB["ga"], "WV waterfalls book": LAB["wv_book"], "RiverBrain": LAB["riverbrain"], "WWD": LAB["wwd"], "USGS falls V2.0": LAB["usgs"], **{k: LAB[k] for k in SPEC}}


_UNNAMED = re.compile(r"(?i)\s*(un-?named|no name|unknown)( (water)?falls?| cascades?| rapids?| swimming hole)?\s*")


def _unnamed(rows):
    """A source's "Unnamed Waterfall" is no name (02f's merge joins an unnamed point to a named one within 100 m)."""
    for r in rows:
        if r.get("name") and _UNNAMED.fullmatch(r["name"]):
            r["name"] = None
    return rows


def _row(key, name, kind, g, h=None, extra="", ref="", precise=False, rank=4, nrank=3, alt=(), onstream=False):
    return dict(name=name or None, alt=list(alt), kind=kind, src=key, precise=precise, rank=rank, nrank=nrank,
                note=" ".join(filter(None, [_hi(h) + ("," if h else ""), f"({LAB[key]}{'; ' + extra if extra else ''})"])),
                url=None, lon=g.x, lat=g.y, ref=f"{key}/{ref}", onstream=onstream)


def _trail_num(t):
    m = re.search(r"\b(\d{1,3})\s*(?:ft|feet|')?\s*$", t or "")
    return float(m.group(1)) if m and 3 <= float(m.group(1)) <= 250 else None


def _name_wo_num(t):
    return re.sub(r"\s*\b\d{1,3}\s*(?:ft|feet|')?\s*$", "", t or "").strip()


def read(key, get, kind_from_name):
    g = get(key)
    rows = []
    for r in g.itertuples():
        P = r._asdict()
        if key == "thrive":
            t = _s(r.Waterfall)
            nm = _name_wo_num(t) or _s(r.fallNAME1)
            alt = [a for a in (_s(r.fallNAME1), _s(r.fallNAME2)) if a and a != nm]
            rows.append(_row(key, nm, _kind(nm, "", kind_from_name), r.geometry, _trail_num(t), ref=r.OBJECTID, alt=alt, onstream=False))
        elif key == "nj_falls":
            nm = _s(r.NAME)
            h = _num(r.HEIGHT_1)
            rows.append(_row(key, nm, _kind(nm, r.TYPE_1, kind_from_name), r.geometry, h, extra=f"on {_s(r.STREAM)}" if _s(r.STREAM) else "",
                             ref=r.ID, precise=True, rank=2, alt=[a.strip() for a in _s(r.ALTNAME).split(";") if a.strip()]))
        elif key == "wv_falls":
            nm = _s(r.TITLE)
            rows.append(_row(key, nm, _kind(nm, "", kind_from_name), r.geometry, ref=r.OBJECTID))
        elif key == "rg_falls":
            nm = _s(r.Name)
            rows.append(_row(key, nm, _kind(nm, "", kind_from_name), r.geometry, _num(re.sub(r"[^\d.]", "", str(r.Height or "")) or None),
                             ref=r.OBJECTID, precise=True, rank=3))
        elif key == "pa_parks":
            nm = _s(r.name)
            if nm:
                rows.append(_row(key, nm, _kind(nm, "", kind_from_name), r.geometry, ref=r.objectid, rank=3))
        elif key == "sullco":
            nm = _s(r.Name)
            if nm and not re.search(r"park|lot|trailhead|trail head|access|bridge", nm, re.I):
                rows.append(_row(key, nm, _kind(nm, "", kind_from_name), r.geometry, ref=r.FID, rank=3))
        elif key == "pa_geo":
            nm = _s(r.SiteName)
            if re.search(r"fall|cascade", nm, re.I):
                rows.append(_row(key, nm, _kind(nm, "", kind_from_name), r.geometry, ref=r.OBJECTID, rank=3))
        elif key == "tu_nc":
            h = _num(r.droptobottom) or _num(r.droptosurface)
            pool = _num(r.pooldepth)
            ex = "; ".join(filter(None, [f"on {_s(r.streamname)}" if _s(r.streamname) else "", f"pool {pool:g} ft deep" if pool else ""]))
            rows.append(_row(key, None, "waterfall", r.geometry, h, extra=ex, ref=r.objectid, precise=True, rank=2, nrank=5))
        elif key == "vt_sga":
            rows.append(_row(key, None, "waterfall", r.geometry, ref=r.SGAT_ID, precise=True, rank=3, nrank=5))
        elif key == "yct_mt":
            nm = _s(r.GNIS_NAME)
            typ = _s(r.BARRIERTYPEDESC)
            rows.append(_row(key, nm if re.search(r"fall|cascade", nm, re.I) else None, "cascade" if re.search("cascade", typ, re.I) else "waterfall",
                             r.geometry, extra=f"{typ.lower()} barrier" + (f" on {nm}" if nm else ""), ref=r.BARID, rank=3, nrank=4))
        elif key == "swimholes":
            nm = _s(r.holename)
            exact = _s(r.accuracy).upper().startswith("EX")
            rows.append(_row(key, nm, "swimming hole", r.geometry, extra=_s(r.areaname), ref=r.F__OBJECTID, precise=exact,
                             rank=3 if exact else 5, nrank=3))
        elif key == "or_swim":
            nm = _s(r.Name)
            rows.append(_row(key, nm, "swimming hole", r.geometry, extra=f"on {_s(r.River)}" if _s(r.River) else "", ref=r.ID, rank=4))
        elif key == "va_access":
            if str(r.a_swm).strip().lower() not in ("1", "1.0", "y", "yes", "true"):
                continue
            nm = _s(r.src_name)
            rows.append(_row(key, nm, "swimming hole", r.geometry, extra="a swimming access point", ref=r.OBJECTID, rank=5))
    return rows


# ---- World Waterfall Database
WWD_STATES = {"AK": "Alaska", "CA": "California", "CT": "Connecticut", "DE": "Delaware", "GA": "Georgia", "ID": "Idaho",
              "MD": "Maryland", "MA": "Massachusetts", "NJ": "New-Jersey", "NY": "New-York", "NC": "North-Carolina",
              "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode-Island", "SC": "South-Carolina", "TN": "Tennessee",
              "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West-Virginia", "WY": "Wyoming",
              "MT": "Montana", "NH": "New-Hampshire", "ME": "Maine", "AL": "Alabama", "KY": "Kentucky", "OH": "Ohio"}


# www.worldwaterfalldatabase.com and www.sciencebase.gov refuse Claude's agents by name in robots.txt (read 2026-12-15),
# so neither is fetched here: both readers take only files the user saves under USER_FETCHED/<state>/<source>/
USER_FETCHED = userfiles.ROOT


def user_files(state, source, ext):
    return sorted(glob.glob(f"{USER_FETCHED}/{state.lower()}/{source}/*{ext}"))


def wwd_rows(bbox, states, kind_from_name):
    W, S, E, N = bbox
    rows, have, missing = [], [], []
    for st in sorted(set(states) & set(WWD_STATES)):
        files = user_files(st, "wwd", ".kmz")
        if not files:
            missing.append(st)
            continue
        have.append(st)
        kml = zipfile.ZipFile(files[-1]).read("doc.kml").decode("utf-8", "replace")
        pts = []
        for pm in re.findall(r"<Placemark>(.*?)</Placemark>", kml, re.S):
            co = re.search(r"<coordinates>\s*([-\d.]+),([-\d.]+)", pm)
            if not co:
                continue
            try:
                lon, lat = float(re.sub(r"^-+", "-", co.group(1))), float(re.sub(r"^-+", "-", co.group(2)))
            except ValueError:
                continue
            if not (W <= lon <= E and S <= lat <= N):
                continue
            n_ = re.search(r"<name>(.*?)</name>", pm, re.S)
            s_ = re.search(r"<styleUrl>#(\w+)</styleUrl>", pm)
            u_ = re.search(r'href="(https://www.worldwaterfalldatabase.com/waterfall/[^"]+)"', pm)
            pts.append([n_.group(1).strip() if n_ else None, s_.group(1) if s_ else None, u_.group(1) if u_ else None, lon, lat])
        for n_, s_, u_, lon, lat in pts:
            n_ = html.unescape(n_ or "").strip()
            if not n_:
                continue
            ok = (s_ or "").lower().startswith("confirm")
            rows.append(dict(name=n_, alt=[], kind=kind_from_name(n_, "waterfall"), src="WWD", precise=False,
                             rank=4, nrank=3, note=f"({LAB['wwd']}" + (f", {s_}" if s_ else "") + ")", url=u_, lon=lon, lat=lat,
                             ref=f"wwd/{u_ or n_}", onstream=ok))
    notes = [f"World Waterfall Database: {len(rows)} points from {len(have)} saved state files" +
             (f"; no saved file for {', '.join(missing)}" if missing else "")]
    return _unnamed(rows), notes


# ---- USGS falls V2.0
def usgs_rows(bbox, kind_from_name):
    W, S, E, N = bbox
    files = user_files("us", "usgs_falls_v2", ".geojson")
    if not files:
        return [], ["USGS falls V2.0: no saved file (SARP's copy of its falls is still read)"]
    with open(files[-1]) as f:
        d = json.load(f)
    pts = []
    for ft in d["features"]:
        lon, lat = ft["geometry"]["coordinates"][:2]
        if not (W <= lon <= E and S <= lat <= N):
            continue
        p = ft["properties"]
        hs = [c.get("tallest drop feet") for c in (p.get("characteristics") or []) if isinstance(c, dict)]
        hs = [h for h in hs if isinstance(h, (int, float)) and h > 0]
        pts.append([p.get("name"), p.get("stream name"), p.get("fall type"), max(hs) if hs else None, lon, lat, p.get("feature id")])
    rows = []
    for nm, stream, typ, h, lon, lat, fid in pts:
        nm = _s(nm)
        kind = "rapids" if re.search(r"rapid", _s(typ), re.I) else _kind(nm, typ, kind_from_name)
        if kind == "waterfall" and not nm and not h:
            pass
        rows.append(dict(name=nm or None, alt=[], kind=kind, src="USGS falls V2.0", precise=False, rank=4, nrank=3,
                         note=" ".join(filter(None, [_hi(h) + ("," if h else ""), f"({LAB['usgs']}" + (f"; on {stream}" if _s(stream) else "") + ")"])),
                         url=None, lon=lon, lat=lat, ref=f"usgs2/{fid}", onstream=False))
    return _unnamed(rows), [f"USGS falls V2.0: {len(rows)} points, {sum(1 for r in rows if 'ft high' in r['note'])} with a height"]


# ---- the falls of the guidebook "West Virginia Waterfalls" (R. Hartigan), put on a web map by a WV DEP hydrologist in 2018: name, basin, place.
# Its points held inside the map: 18 of the 21 falls another list has lie within 430 ft of it (median 165 ft); the other three (Seneca Falls,
# High Falls, Hills Creek) stand 0.3 to 4.5 miles off, so a fall of the same name near by keeps its own list's place (elsewhere())
WV_BOOK = "https://www.arcgis.com/sharing/rest/content/items/2496a33dfbe14d34982f4cff06c017d1/data?f=json"
NEAR_KM = 8.0


def book_name(v):
    """(name, what the note says): a creek's name is its falls' ("Mill Branch" -> "Mill Branch Falls"), a park's only says where the fall is."""
    v = _s(v)
    if re.search(r"(?i)\bstate (?:park|forest)\b", v):
        return None, f"in {v}"
    return (f"{v} Falls" if re.search(r"(?i)\b(?:run|branch|creek|fork|hollow)$", v) else v), ""


def elsewhere(name, lon, lat, rows):
    """True where another list has a fall of this name within NEAR_KM: "Seneca Falls" is "Upper Falls of Seneca Creek"."""
    words = lambda v: set(re.sub(r"[^a-z0-9 ]", "", str(v or "").lower()).split()) - {"falls", "fall", "of", "the", "upper", "lower", "middle", "creek", "run", "branch", "fork", "waterfall", "waterfalls"}
    w = words(name)
    return bool(w) and any(words(r["name"]) == w and np.hypot((r["lon"] - lon) * 111.32 * np.cos(np.radians(lat)), (r["lat"] - lat) * 110.6) <= NEAR_KM for r in rows)


def wv_rows(bbox, states, kind_from_name, cached, shared, others=()):
    if "WV" not in states:
        return [], []
    import netfetch
    W, S, E, N = bbox

    def fetch():
        netfetch.wait(1.0, "https://www.arcgis.com/")
        r = netfetch.get(WV_BOOK, headers=_UA, timeout=120)
        r.raise_for_status()
        out = {}
        for l in r.json()["operationalLayers"]:
            for q in (l.get("featureCollection") or {}).get("layers", []):
                for f in q["featureSet"]["features"]:
                    a = f["attributes"]          # (four layers of the same points, some of them twice)
                    lon, lat = a.get("Longitude"), a.get("Latitude")
                    if isinstance(lon, (int, float)) and isinstance(lat, (int, float)) and W <= lon <= E and S <= lat <= N:
                        out.setdefault((_s(a.get("Falls_name")), round(lat, 3), round(lon, 3)), [_s(a.get("Falls_name")), lon, lat])
        return list(out.values())
    pts = cached(f"{shared}/wv_waterfalls_book.json", 30, fetch, "West Virginia Waterfalls (the guidebook's list)") or []
    rows, left = [], 0
    for v, lon, lat in pts:
        nm, where = book_name(v)
        if nm and elsewhere(nm, lon, lat, others):
            left += 1
            continue
        rows.append(dict(name=nm, alt=[], kind=kind_from_name(nm or "", "waterfall"), src="WV waterfalls book", precise=False, rank=5, nrank=4,
                         note=f"({LAB['wv_book']}{'; ' + where if where else ''}; the place is approximate)", url=None, lon=lon, lat=lat, ref=f"wvbook/{v}", onstream=False))
    return _unnamed(rows), [f"West Virginia Waterfalls: {len(rows)} points, {left} left to the lists that have them"]


# ---- RiverBrain's rapids: the paddlers' names and classes of a map's big water (one request a map box), named rapids only
CURATED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "known_falls_curated.csv")
RAPIDS_URL = "https://riverbrain.com/map/markers"


def rapids_rows(bbox, cached, shared):
    import netfetch
    W, S, E, N = bbox

    def fetch():
        netfetch.wait(1.0, "https://riverbrain.com/")
        r = netfetch.get(RAPIDS_URL, headers=_UA, timeout=120, params=dict(sw_lat=S, sw_lng=W, ne_lat=N, ne_lng=E))
        r.raise_for_status()
        l = r.json()["layers"]["rapids"]
        if l.get("capped"):
            print(f"NOTE: RiverBrain gave the first {len(l['markers'])} rapids of the box, not all")
        return [[m["id"], m.get("name"), m.get("detail"), (m.get("river") or {}).get("name"), m["lng"], m["lat"]] for m in l["markers"]]
    with open(CURATED, encoding="utf-8") as f:          # (nine of the Chattooga's are in the curated table, with words of their own)
        have = set(re.findall(r"riverbrain\.com/rapids/(\d+)", f.read()))
    rows = []
    for i, nm, cls, river, lon, lat in cached(f"{shared}/riverbrain_rapids.json", 30, fetch, "RiverBrain's rapids") or []:
        nm = _s(nm)
        if not nm or str(i) in have or re.search(r"(?i)\bsurf(?:ing)? wave\b|\bplay ?(?:park|spot)\b", nm):          # (a wave to surf is no rapid of the river's own)
            continue
        rows.append(dict(name=nm, alt=[], kind="rapids", src="RiverBrain", precise=False, rank=5, nrank=4, url=f"https://riverbrain.com/rapids/{i}", lon=lon, lat=lat, ref=f"riverbrain/{i}", onstream=False,
                         note="(" + "; ".join(filter(None, [LAB["riverbrain"], _s(cls), f"on {_s(river)}" if _s(river) else ""])) + ")"))
    return _unnamed(rows), [f"RiverBrain: {len(rows)} rapids"]


# ---- Georgia's public and private waterfalls lists (gawaterfalls.com's data as ArcGIS Online CSV items: name, creek, county,
# position, height in feet, page); src differs from the curated gawaterfalls rows' so the merge folds the two
GA_ITEMS = ("02ace3e6afc04d6aab483a013d71be7b", "f602c574b68d495ba06bcdb436f7fb94")


GA_PRIVATE = GA_ITEMS[1][:6]          # "Private Georgia Waterfalls": the note says so, and placerules.py first on the card


def ga_rows(bbox, states, kind_from_name, cached, shared):
    if "GA" not in states:
        return [], []
    import netfetch, csv
    W, S, E, N = bbox

    def fetch():
        out = []
        for it in GA_ITEMS:
            netfetch.wait(1.0, "https://www.arcgis.com/")
            r = netfetch.get(f"https://www.arcgis.com/sharing/rest/content/items/{it}/data", headers=_UA, timeout=120)
            r.raise_for_status()
            for c in csv.DictReader(io.StringIO(r.content.decode("utf-8-sig", "replace"))):
                try:
                    lat, lon = float(c["Latitude"]), float(c["Longitude"])
                except (KeyError, ValueError):
                    continue
                if W <= lon <= E and S <= lat <= N:
                    out.append([c.get("Name"), c.get("Creek"), c.get("County Name"), c.get("Height"), c.get("URL"), lon, lat, it[:6]])
        return out
    pts = cached(f"{shared}/ga_waterfalls_csv.json", 30, fetch, "Georgia waterfalls lists (gawaterfalls.com)") or []
    rows = []
    for nm, creek, county, h, url, lon, lat, it in pts:
        nm = _s(nm)
        if not nm:
            continue
        hh = _num(re.sub(r"[^\d.]", "", _s(h)) or None)
        rows.append(dict(name=nm, alt=[], kind=kind_from_name(nm, "waterfall"), src="GA waterfalls list", precise=False, rank=4, nrank=2,
                         note=" ".join(filter(None, ["Private property." if it == GA_PRIVATE else "", _hi(hh) + ("," if hh else ""), f"({LAB['ga']}" + (f"; on {_s(creek)}" if _s(creek) else "") + ")"])),
                         url=_s(url) or None, lon=lon, lat=lat, ref=f"gawf/{it}/{nm}", onstream=True))
    return _unnamed(rows), [f"Georgia waterfalls lists: {len(rows)} points"]


# ---- NHD High Resolution: rapids (FType 431: points, lines, areas) and falls drawn as lines (NHDLine 487), from the HU4
# files each map already holds (inventory rows 412 and 414); NHDPoint 487 is 02f's own "NHD" source
def nhd_rows(hu4s, national, bbox, kind_from_name):
    import os, pyogrio
    W, S, E, N = bbox
    rows = []
    for hu in sorted(hu4s):
        f = f"{national}/NHD_H_{hu}_HU4_GPKG.gpkg"
        if not os.path.exists(f):
            continue
        have = {l.lower(): l for l in pyogrio.list_layers(f)[:, 0]}
        for lay, ft in (("nhdline", (487, 431)), ("nhdarea", (431,)), ("nhdpoint", (431,))):
            if lay not in have:
                continue
            g = gpd.read_file(f, layer=have[lay], bbox=(W, S, E, N))
            if not len(g):
                continue
            g.columns = [c.lower() if c != "geometry" else c for c in g.columns]
            g = g[g.ftype.isin(ft)]
            for r in g.itertuples():
                if r.geometry is None or r.geometry.is_empty:
                    continue
                pt = r.geometry.representative_point() if lay != "nhdpoint" else r.geometry
                nm = _s(r.gnis_name)
                rapid = r.ftype == 431
                src = "NHD rapids" if rapid else "NHD lines"
                rows.append(dict(name=nm or None, alt=[], kind="rapids" if rapid else _kind(nm, "", kind_from_name),
                                 src=src, precise=True, rank=3, nrank=3, note=None, url=None, lon=pt.x, lat=pt.y,
                                 ref=f"nhdhr/{lay}/{getattr(r, 'permanent_identifier', '') or r.Index}", onstream=True))
    return _unnamed(rows)


# swimmingholes.org closes on December 31, 2026, and the ArcGIS copy of its listings has no keeper either: the whole list, read once on
# 2026-12-29 (1,570 places), is a file beside the national ones. No build asks for it again and none writes it, so none can lose it
SWIM_ALL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "raw", "_national", "swimmingholes", "swimming_holes.json")


def kept_swimholes(bbox):
    """The kept list's swimming holes (its type SH; HS are hot springs) in the box, as getter()'s answer; None without the file."""
    if not os.path.exists(SWIM_ALL):
        return None
    W, S, E, N = bbox
    with open(SWIM_ALL) as f:
        feats = json.load(f)["data"]["features"]
    at = lambda f: (f.get("geometry") or {}).get("coordinates") or (999, 999)
    feats = [f for f in feats if f["properties"]["type"] == "SH" and W <= at(f)[0] <= E and S <= at(f)[1] <= N]
    return gpd.GeoDataFrame.from_features(feats, crs=4326) if feats else gpd.GeoDataFrame({c: [] for c in A.FIELDS["swimholes"].split(",")}, geometry=[], crs=4326)


def more_rows(bbox, states, kind_from_name, cached, shared):
    """All the readers above for the area's states: (rows, {source: count}, notes)."""
    rows, counts, notes = [], {}, []
    get, swim = A.getter(bbox, cached, shared), kept_swimholes(bbox)
    if swim is None:
        notes.append("swimmingholes.org listings: no kept copy (data/raw/_national/swimmingholes), its ArcGIS copy asked")
    for key in SPEC:
        if A.on(key, states):
            got = read(key, (lambda _k: swim) if key == "swimholes" and swim is not None else get, kind_from_name)
            rows += got
            counts[key] = len(got)
    return _unnamed(rows), counts, notes
