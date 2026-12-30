"""The agencies' own trail lines (state parks and forests, wildlife agencies, counties and regional trail groups, the
federal trail layers National Digital Trails doesn't carry), for 02d_trails.py: each read in the area's boxes and put
in National Digital Trails' columns, so 02d matches OSM's ways to them as it does to NDT's lines (official name, trail
number, allowed uses, the agency), and adds a named one OSM lacks (inventory gaps "trails", 2026-12-10).

A line that mostly follows an NDT line (02d's follow(): 25 m over 60 % of it) is NDT's: it only fills the uses NDT
leaves blank. Proposed, planned and closed or decommissioned lines are left out where the layer says so, and water
trails are marked as NDT's are (trailtype "Water Trail").

SOURCES: T(key, state, url, fields, fn, where, source), state "US" for every map. fn(record) -> dict(name, number,
hike, bike, horse, type) with "Y" / "N" / None for the uses, or None to leave the line out.
"""
import re
import pandas as pd, geopandas as gpd

YES = re.compile(r"(?i)^\s*(y|yes|true|1|allowed|open|designated|permitted)\b")
NO = re.compile(r"(?i)^\s*(n|no|false|0|not allowed|prohibited|closed)\b")
DEAD = re.compile(r"(?i)\b(proposed|planned|future|concept|unbuilt|under construction|decommission\w*|abandon\w*|closed|"
                  r"removed|retired|study|potential|feasibility|gap)\b")


def yn(v):
    """'Y', 'N' or None from a yes/no-ish field."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    s = str(v).strip()
    return "Y" if YES.match(s) else "N" if NO.match(s) else None


def _s(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    s = " ".join(str(v).split())
    return s if s and s.lower() not in ("none", "null", "n/a", "na", "unnamed", "unknown", "<null>", "0") else None


def uses_in(text, word):
    """'Y' when a uses text names `word` (hik, bik, hors ...), 'N' when it says no or not before it, else None."""
    if not isinstance(text, str) or not text.strip():
        return None
    t = text.lower()
    if re.search(r"\b(no|not|prohibited)\b[^,;.]{0,25}" + word, t):
        return "N"
    return "Y" if re.search(word, t) else None


def T(key, state, url, fields, fn, where="1=1", source=None):
    return dict(key=key, state=state, url=url, fields=fields, fn=fn, where=where, source=source or key)


def rec(name, number=None, hike=None, bike=None, horse=None, type_=None):
    return dict(name=_s(name), number=_s(number), hike=hike, bike=bike, horse=horse, type=type_)


def _code(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _tf(v):
    s = str(v).strip().lower()
    return "Y" if s in ("true", "yes", "y") else "N" if s in ("false", "no", "n") else None


def _ct(r):
    """The state's trail record: MTNBIKE is the mountain bike's column, BIKE the road bike's (National Digital Trails copies BIKE alone, so the Air Line
    rail trail's detour said "no bikes"). Neither ticked is "L": listed for others; the state's trails are open to bikes unless posted (data/bike_rules.csv)."""
    if _tf(r.get("PUBACCESS")) == "N":
        return None
    bike = "Y" if "Y" in (_tf(r.get("MTNBIKE")), _tf(r.get("BIKE"))) else "L" if "N" in (_tf(r.get("MTNBIKE")), _tf(r.get("BIKE"))) else None
    return rec(_s(r.get("TRAILNAME")) or r.get("ROADNAME"), hike=_tf(r.get("HIKE")), bike=bike, horse=_tf(r.get("EQUESTRIAN")))


# a source that National Digital Trails has copied: its own record goes before NDT's copy of it. {key: NDT's name for the agency}
NDT_COPY = {"ct_deep_trails": "Connecticut Department of Energy"}


def own_word(line, ndt_agency):
    """Is `line` (its permanentidentifier here) the agency's own record of an NDT line that `ndt_agency` gave NDT?"""
    who = NDT_COPY.get(str(line).split(":")[0])
    return bool(who) and str(ndt_agency).startswith(who)


def copied_by_ndt(agency):
    """Is an NDT line's agency one whose own layer is read here?"""
    return any(str(agency).startswith(w) for w in NDT_COPY.values())


SOURCES = [
    T("ct_deep_trails", "CT", "https://services1.arcgis.com/FjPcSmEFuDYlIdKC/arcgis/rest/services/DEEP_Trails_Set/FeatureServer/3",
      "OBJECTID,TRAILNAME,ROADNAME,PUBACCESS,HIKE,BIKE,MTNBIKE,EQUESTRIAN", _ct, source="Connecticut Department of Energy and Environmental Protection"),
    # MassGIS' statewide trail segments: left out when prohibited (1) or private (2), planned (1) or decommissioned (3)
    T("massgis_trails", "MA", "https://services1.arcgis.com/hGdibHYSPO59RG1h/arcgis/rest/services/TrailsSegments_ForPublishing/FeatureServer/0",
      "OBJECTID,NAME,PUBLIC_ACCESS,LIFECYCLE", lambda r: None if _code(r.get("PUBLIC_ACCESS")) in (1, 2) or
      _code(r.get("LIFECYCLE")) in (1, 3) else rec(r.get("NAME")), source="MassGIS"),
    T("tn_park_trails", "TN", "https://services5.arcgis.com/bPacKTm9cauMXVfn/arcgis/rest/services/Tennessee_State_Park_Trails_(public_view)/FeatureServer/0",
      "OBJECTID,TR_NAME,Trail_Name,TRSTAT", lambda r: None if str(r.get("TRSTAT")).lower() == "closed" else
      rec(_s(r.get("TR_NAME")) or r.get("Trail_Name"), hike="Y"), source="Tennessee State Parks"),
    T("wa_park_trails", "WA", "https://services5.arcgis.com/4LKAHwqnBooVDUlX/arcgis/rest/services/Trails/FeatureServer/0",
      "OBJECTID,TR_NM,TR_NUM,BICYCLE,HIKER_PEDESTRIAN,PACK_AND_SADDLE", lambda r: rec(r.get("TR_NM"), r.get("TR_NUM"),
      yn(r.get("HIKER_PEDESTRIAN")), yn(r.get("BICYCLE")), yn(r.get("PACK_AND_SADDLE"))), source="Washington State Parks"),
]


def take(states):
    return [s for s in SOURCES if s["state"] == "US" or s["state"] in states]


def read(spec, bbox, esri_lines):
    """One source's lines in a lon/lat box in NDT's columns (EPSG:4326); esri_lines is 02d's pager."""
    g = esri_lines(spec["url"], bbox, spec["fields"], where=spec["where"])
    cols = ["permanentidentifier", "name", "trailnumber", "sourceoriginator", "hikerpedestrian", "bicycle",
            "packsaddle", "trailtype", "trailsurface"]
    if g is None or not len(g):
        return gpd.GeoDataFrame({c: [] for c in cols}, geometry=[], crs=4326)
    rows, geoms = [], []
    for i, (r, geom) in enumerate(zip(g.drop(columns="geometry").to_dict("records"), g.geometry)):
        x = spec["fn"](r)
        if not x or geom is None or geom.is_empty or geom.geom_type not in ("LineString", "MultiLineString"):
            continue
        oid = next((r[k] for k in ("OBJECTID", "objectid", "FID", "OBJECTID_1", "ObjectID") if k in r), i)
        rows.append(dict(permanentidentifier=f"{spec['key']}:{oid}", name=x["name"], trailnumber=x["number"],
                         sourceoriginator=spec["source"], hikerpedestrian=x["hike"], bicycle=x["bike"],
                         packsaddle=x["horse"], trailtype=x["type"], trailsurface="Water" if x["type"] == "Water Trail" else None))
        geoms.append(geom)
    return gpd.GeoDataFrame(rows, geometry=geoms, crs=4326) if rows else \
        gpd.GeoDataFrame({c: [] for c in cols}, geometry=[], crs=4326)
