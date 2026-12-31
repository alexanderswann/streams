"""More official access points, from one table: the agencies' trailheads, parking areas, fishing and boating access,
read the same way (the user's "everything" rule, 2026-12-10; inventory gaps #13 and #19, the access part of the
access and closures pass: every unread row read or given a reason, access-closures/ledger.csv in the overview's notes).

Each entry of SOURCES is one ArcGIS layer: the states it serves ("US" for a federal one, read on every map), its
filter, and how a feature becomes a point:
  kind    "access"     an official fishing access site or boat ramp (accesspoints.official(): typed by atype, kept by
                       the water the map draws, the "Fishing access & boat ramps" layer, a route start with parking)
          "trailhead"  an official trailhead (02e_access.py's trailheads: a route start, named after it)
          "parking"    a public parking area an agency keeps (02e_access.py's parking: a route start)
          or a function of the feature's attributes giving one of those, or None to leave it out
  atype   for "access": one of accesspoints.TYPES, or a function of the attributes
  name, water, url, status, note: functions of the attributes (a dict); status is the source's own word when a site is
          closed or seasonal, None when it says nothing
  parking True, None, or a function
A polygon (a parking lot, a recreation area) is its point on the surface. A layer that can't be read is left out with a
note (accesspoints._g), not the step. Each source is credited in credits.py (its host).
"""
import re
import numpy as np, pandas as pd, geopandas as gpd

YES = re.compile(r"(?i)^\s*(y|yes|true|1|open)\s*$")
CLOSED = re.compile(r"(?i)clos|inactive|not open|seasonal|winter|permanent")


def _s(v):
    """A clean string, or None."""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    v = re.sub(r"\s+", " ", str(v)).strip()
    return v or None


def _t(v):
    """Title case for names written in capitals ('NANTAHALA RIVER LAUNCH' -> 'Nantahala River Launch')."""
    v = _s(v)
    if v and v.upper() == v:
        v = re.sub(r"\b[A-Z][A-Z']*\b", lambda m: m.group(0).capitalize(), v)
    return v


def _y(v):
    return bool(_s(v)) and bool(YES.match(_s(v)))


def _first(*vals):
    return next((x for x in (_t(v) for v in vals) if x), None)


def _closed(v):
    """The source's own status word when it says closed or seasonal ("No Closure" says neither: five of Washington's sites read as closed)."""
    v = _s(v)
    return v.lower() if v and CLOSED.search(v) and not re.match(r"(?i)(?:no|not|none|never)\b(?! open)", v) else None


def S(key, state, url, kind, name, fields="*", where="1=1", atype=None, parking=None, water=None, link=None,
      status=None, note=None, source=None, coded=(), rough=None):
    """`coded`: fields the layer answers with the codes of its domain; read() puts the domain's words in before the functions see them.
    `rough`: some of its lots are no lots, but the middle of a park or a place up a trail: 02e_access.py keeps those within so many metres of a road
    cars may take (rough())."""
    return dict(key=key, state=state, url=url, kind=kind, name=name, fields=fields, where=where, atype=atype,
                parking=parking, water=water, link=link, status=status, note=note, source=source or key, coded=coded, rough=rough)


def domain(url, field):
    """{code (a string): its words} of a layer's field, from the layer's own description."""
    import netfetch

    def ask():
        r = netfetch.request("GET", url, params=dict(f="json"), headers={"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}, timeout=60)
        r.raise_for_status()
        d = {f["name"]: f.get("domain") or {} for f in r.json()["fields"]}
        return {str(c["code"]): c["name"] for c in d[field]["codedValues"]}
    return netfetch.last_good(re.sub(r"\W+", "_", f"domain_{url.split('/services/')[-1]}_{field}").lower(), ask, f"the words of {field} ({url.split('/services/')[-1]})")


def decoded(v, words):
    """A code's words ("792.0" as a table with gaps has it is code 792); a value the domain doesn't know is None, never a bare number."""
    v = _s(v)
    v = v and re.sub(r"(?<=\d)\.0$", "", v)
    return words.get(v) or (None if v is None or re.fullmatch(r"[\d.]+", v) else v)


NPS_POI = "https://mapservices.nps.gov/arcgis/rest/services/NationalDatasets/NPS_Public_POIs/FeatureServer/0"
EDW = "https://apps.fs.usda.gov/arcx/rest/services/EDW"


def _blm_fac(r):
    t = (_s(r.get("FacilityTypeDescription")) or "").lower()
    return "trailhead" if "trailhead" in t else "access" if re.search(r"boat|launch|fish", t) else \
        "parking" if re.search(r"day use|parking|staging", t) else None


def _nps_kind(r):
    t = _s(r.get("POITYPE")) or ""
    return "trailhead" if t == "Trailhead" else "parking"


def _ct_kind(r):
    return "access" if _y(r.get("FISH_FRESH")) and re.search(r"(?i)boat|launch|fish|pier|shore", _s(r.get("ACCSS_TYPE")) or
                                                            _s(r.get("ACCSS_NAME")) or "") else "parking"


def _ct_atype(r):
    t = (_s(r.get("ACCSS_TYPE")) or "") + " " + (_s(r.get("ACCSS_NAME")) or "")
    return ("boat ramp" if re.search(r"(?i)trailer|ramp", t) else "hand launch" if re.search(r"(?i)car.?top|cartop|launch|canoe|kayak", t)
            else "fishing pier" if re.search(r"(?i)pier", t) else "walk-in access")


def _md_atype(r):
    return ("boat ramp" if _y(r.get("Ramp_1")) else "fishing pier" if _y(r.get("Piers_1"))
            else "hand launch" if _y(r.get("SoftLaunch_1")) else "walk-in access")


def _or_atype(r):
    exact = {"Hand Carry Boat Launch": "hand launch", "Boat Slide": "hand launch", "Trailered Boat Launch": "boat ramp"}.get(_s(r.get("launch_type")))
    if exact:          # (the general field says "Boat Ramp" of 68 of the 72 hand-carry launches)
        return exact
    t = (_s(r.get("launch_type")) or "") + " " + (_s(r.get("facility_type")) or "")
    return ("boat ramp" if re.search(r"Trailered|Boat Ramp", t) or _y(r.get("RAMP")) else
            "hand launch" if re.search(r"Hand Carry|Kayak|Slide", t) or _y(r.get("HAND")) else None)


def _oprd_kind(r):
    t = _s(r.get("SITE_TYPE")) or ""
    return "trailhead" if t == "Trailhead" else "access" if re.search(r"Boat|Fishing", t) else \
        "parking" if re.search(r"Day Use|Viewpoint|Wayside", t) else None


ON_FOOT = re.compile(r"(?i)\b(?:shelter|lean-?to|lodge|cabin|hut|yurt|lookout|tent (?:area|site|platform)s?|tentsites?|back ?country|hike-?in|walk-?in|boat-?in|wilderness)\b")
SPOT = re.compile(r"(?i)\bdispersed\b|\d[a-z]?$")


def _fs_place(r):
    """The public name of a Forest Service campground, picnic or day-use site one drives to, or None (a shelter on a trail; one camp spot of
    many along a road: "Curtis 1", "Pacific Creek Dispersed Camping Area")."""
    n = _first(r.get("public_site_name"))
    return None if not n or SPOT.search(n) or ON_FOOT.search(f"{n} {_s(r.get('site_name')) or ''}") else n


def _tn_park(r):
    t = _s(r.get("Asset_Type")) or ""
    return "trailhead" if t == "Trailhead" else "access" if re.search(r"Paddl|Boat Ramp|Boat Launch|Fishing", t) else \
        "parking" if re.search(r"Parking", t) else None


def _tn_park_atype(r):
    t = _s(r.get("Asset_Type")) or ""
    return "boat ramp" if re.search(r"Boat Ramp|Boat Launch", t) else "fishing pier" if "Pier" in t else \
        "hand launch" if "Paddl" in t else "walk-in access"


def _va_wma(r):
    t = _s(r.get("TYPE")) or ""
    return "parking" if t == "Parking" else "access" if t in ("Boat Ramp", "Fishing Pier", "Canoe Launch") else None


def _wa_dnr(r):
    t = _s(r.get("SITE_TYPE")) or ""          # (the layer answers with the codes of its domain, not its words: none of its sites was kept, 2026-12-30)
    if _s(r.get("SITE_STATUS")) in ("P", "Planned"):
        return None
    return "trailhead" if t in ("TH", "Trailhead") else "parking" if t in ("DUA", "Day Use Area") else None


WA_DNR = {"CT": "closed for now", "CP": "closed for good"}
ODF_KIND = {"6": "trailhead", "5": "parking", "2": "parking"}          # its domain: 1 campground, 2 OHV staging, 3 OHV camp, 4 dispersed, 5 day use, 6 trailhead, 7 boat ramp, 8 shooting, 9 equestrian
ODF_NAME = {"6": "State forest trailhead", "5": "State forest day-use area", "2": "State forest OHV staging area"}
ODF_STATUS = {"1": "closed for the season", "2": "closed for forest work"}


def _wdfw_atype(r):
    n = lambda f: pd.to_numeric(r.get(f), errors="coerce")
    return ("boat ramp" if n("BoatRamps") > 0 else "hand launch" if n("HandLaunches") > 0
            else "fishing pier" if n("FishingPlatforms") > 0 else "walk-in access")


def _wv_atype(r):
    t = " ".join(_s(r.get(f)) or "" for f in ("SiteType", "AccessType", "LaunchType"))
    return ("boat ramp" if re.search(r"(?i)ramp|trailer", t) else "hand launch" if re.search(r"(?i)canoe|kayak|carry|hand", t)
            else "fishing pier" if _y(r.get("Pier")) else "walk-in access")


_VTM = "https://services1.arcgis.com/YiULsZbgRKmBtdZN/arcgis/rest/services/Vermont_Municipal_Recreation_Resources_Database_2025_WFL1/FeatureServer"


def _vt_town(name):
    """What a town's place at the water is, by its name (its layer says "Water Access" of each)."""
    n = str(name or "").lower()
    return "fishing pier" if "pier" in n and "boat" not in n else "hand launch" if "canoe" in n else "boat ramp" if re.search(r"\bboat (launch|access|ramp)", n) else "walk-in access"


def _vt_lot(r):
    """Vermont Fish & Wildlife's lots: a Streambank Management Area is riverbank the state bought for anglers, so its lot is an access site; the
    lots of its Wildlife Management Areas are parking."""
    return "access" if re.search(r"(?i)\bstreambank\b", _s(r.get("ANRUnit")) or "") else "parking" if _s(r.get("ANRUnit")) else None


def _vt_lot_name(r):
    """"Lamoille River Streambank Management Area", "Dead Creek WMA parking (Stone Bridge)": the unit's name, with the lot's own where that says more."""
    u, n = _s(r.get("ANRUnit")) or "", _first(r.get("Name")) or ""
    if re.search(r"(?i)\bstreambank\b", u):
        return re.sub(r"(?i)\s*\bstreambank\b.*", "", u) + " Streambank Management Area"
    n = re.sub(r"(?i)\b(?:suggested )?parking(?: lot| area)?\b|\bWMA\b", " ", n).strip(" -")
    core = re.sub(r"(?i)\b(?:WMA|access)\b", " ", u).strip()
    n = re.sub(rf"(?i){re.escape(core)}", " ", n).strip(" -")
    return (u if re.search(r"(?i)\baccess$", u) else f"{u} parking") + (f" ({re.sub(' +', ' ', n)})" if n else "")


SOURCES = [
    # ---- federal: on every map ----
    S("A.T. parking (NPS)", "US", "https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services/ANST_Facilities/FeatureServer/2",
      "parking", lambda r: _first(r.get("Name")), fields="Name,Status", status=lambda r: _closed(r.get("Status")),
      link=lambda r: "https://www.nps.gov/appa/"),
    S("BLM", "US", "https://gis.blm.gov/arcgis/rest/services/recreation/BLM_Natl_Recreation_Sites_Facilities/MapServer/0",
      _blm_fac, lambda r: _first(r.get("FacilityName")), fields="FacilityName,FacilityTypeDescription,BLMFacURL",
      atype=lambda r: "boat ramp" if re.search(r"(?i)boat|launch", _s(r.get("FacilityTypeDescription")) or "") else "walk-in access",
      link=lambda r: _s(r.get("BLMFacURL"))),
    S("BLM fishing sites", "US", "https://gis.blm.gov/arcgis/rest/services/recreation/BLM_Natl_Recreation/MapServer/1",
      "access", lambda r: _first(r.get("RecAreaName")), fields="RecAreaName,BLMRecURL", where="ActivityNames LIKE '%FISHING%'",
      atype="walk-in access", link=lambda r: _s(r.get("BLMRecURL"))),
    S("USFS", "US", f"{EDW}/EDW_RecInfraRecreationSites_02/MapServer/0", "trailhead",
      lambda r: _first(r.get("public_site_name"), r.get("site_name")),
      fields="site_name,public_site_name,seasonal_operational_status,op_status_reason,usda_portal_url",
      where="site_type='TRAILHEAD' AND development_status='EXISTING'",
      status=lambda r: _closed(r.get("seasonal_operational_status")), note=lambda r: _s(r.get("op_status_reason")),
      link=lambda r: _s(r.get("usda_portal_url"))),
    # its campgrounds, picnic grounds and day-use areas: public ground with a road and a place for the car, many of them the only one on a
    # forest creek (Big Rock and Bishop Knob on the Cranberry; 2026-12-30). Not the huts and trail shelters, reached on foot, nor the
    # dispersed camp spots it only numbers
    S("USFS places", "US", f"{EDW}/EDW_RecInfraRecreationSites_02/MapServer/0", lambda r: "parking" if _fs_place(r) else None,
      lambda r: _fs_place(r), source="USFS", rough=100,
      fields="site_name,public_site_name,site_type,seasonal_operational_status,op_status_reason,usda_portal_url",
      where="site_type IN ('CAMPGROUND','GROUP CAMPGROUND','CAMPING AREA','HORSE CAMP','PICNIC SITE','GROUP PICNIC SITE','DAY USE AREA','SWIMMING SITE') "
            "AND development_status='EXISTING'",
      status=lambda r: _closed(r.get("seasonal_operational_status")), note=lambda r: _s(r.get("op_status_reason")),
      link=lambda r: _s(r.get("usda_portal_url"))),
    S("FLTFI", "US", "https://services3.arcgis.com/9Ij3DUv1U3250Rno/arcgis/rest/services/Current_FLTFI_Parking_Areas/FeatureServer/0",
      lambda r: None if re.search(r"(?i)restrict|admin|employee|private|closed|government", _s(r.get("USER_ACCESS")) or "")
      else "parking", lambda r: _first(r.get("NAME")),
      fields="NAME,AGENCY,USER_ACCESS,SEASONAL_CLOSURE_DATES",
      note=lambda r: (f"Closed seasonally: {_s(r.get('SEASONAL_CLOSURE_DATES'))}" if _s(r.get("SEASONAL_CLOSURE_DATES")) else None),
      source="FLTFI (FHWA)"),
    S("NPS", "US", "https://mapservices.nps.gov/arcgis/rest/services/NationalDatasets/NPS_Public_ParkingLots/FeatureServer/0",
      lambda r: "parking" if (_s(r.get("OPENTOPUBLIC")) or "Yes").lower().startswith("y")
      and (_s(r.get("ISEXTANT")) or "True") in ("True", "Yes", "true") else None,
      lambda r: _first(r.get("LOTNAME"), r.get("MAPLABEL")), fields="LOTNAME,MAPLABEL,OPENTOPUBLIC,ISEXTANT,SEASONAL,SEASDESC,UNITCODE",
      status=lambda r: "seasonal" if _y(r.get("SEASONAL")) else None, note=lambda r: _s(r.get("SEASDESC")),
      link=lambda r: f"https://www.nps.gov/{r['UNITCODE'].lower()}/" if _s(r.get("UNITCODE")) else None),
    S("NPS", "US", NPS_POI, _nps_kind, lambda r: _first(r.get("POINAME")),
      fields="POINAME,POITYPE,POISTATUS,PUBLICDISPLAY,DATAACCESS,ISEXTANT,UNITCODE,SEASONAL,SEASDESC",
      where="POITYPE IN ('Trailhead','Parking Lot','Parking','Roadside Pullout') AND PUBLICDISPLAY LIKE '%Public%' "
            "AND (DATAACCESS IS NULL OR DATAACCESS='Unrestricted')",
      status=lambda r: _closed(r.get("POISTATUS")) or ("seasonal" if _y(r.get("SEASONAL")) else None),
      note=lambda r: _s(r.get("SEASDESC")),
      link=lambda r: f"https://www.nps.gov/{r['UNITCODE'].lower()}/" if _s(r.get("UNITCODE")) else None),
    S("TVA", "US", "https://services.arcgis.com/w8auYAijfGK1Mydj/ArcGIS/rest/services/TVA_Recreation_Layers_Hosted/FeatureServer/1",
      "access", lambda r: _first(r.get("NAME")), fields="NAME", atype="walk-in access",
      link=lambda r: "https://www.tva.com/environment/recreation"),
    S("USACE", "US", "https://services7.arcgis.com/n1YM8pTrFmm7L4hs/arcgis/rest/services/usace_recreation_areas/FeatureServer/0",
      "parking", lambda r: _first(r.get("RECPROJECTSITEAREANAME"), r.get("FEATURENAME")),
      fields="RECPROJECTSITEAREANAME,FEATURENAME,MANAGINGAGENCY",
      # (the kind of area, which chose the open ones, is blank on every row now: 0 areas on all maps, 2026-12-25. The
      # Corps' own and the state and local governments' areas; not the marinas, clubs and camps it leases ground to)
      where="MANAGINGAGENCY LIKE 'Corps of Engineers%' OR MANAGINGAGENCY LIKE 'State Agency%' "
            "OR MANAGINGAGENCY LIKE 'Local Government%'"),
    # ---- California ----
    S("CA State Parks", "CA", "https://services2.arcgis.com/AhxrK3F6WM8ECvDi/arcgis/rest/services/ParkingPoints/FeatureServer/0",
      lambda r: "trailhead" if _y(r.get("TRAILHEAD")) else "parking", lambda r: _first(r.get("NAME"), r.get("UNITNAME")),
      fields="NAME,UNITNAME,TRAILHEAD", link=lambda r: "https://www.parks.ca.gov/"),
    S("CA State Parks", "CA", "https://services2.arcgis.com/AhxrK3F6WM8ECvDi/arcgis/rest/services/ParkEntryPoints/FeatureServer/2",
      "parking", lambda r: (_first(r.get("PARK_NAME")) or "") + " entrance" if _s(r.get("PARK_NAME")) else None,
      fields="PARK_NAME,PARK_WEB_PG", link=lambda r: _s(r.get("PARK_WEB_PG"))),
    S("CA OHV", "CA", "https://services2.arcgis.com/AhxrK3F6WM8ECvDi/arcgis/rest/services/OHV_Trailheads_withUse/FeatureServer/101",
      "trailhead", lambda r: _first(r.get("RECAREANAM")), fields="RECAREANAM,MANAGEMENT,TYPE",
      note=lambda r: "Off-highway vehicle staging area"),
    S("Santa Monica Mtns trailheads", "CA",
      "https://services2.arcgis.com/AhxrK3F6WM8ECvDi/arcgis/rest/services/Trailheads%20Geodatabase/FeatureServer/0",
      lambda r: "trailhead" if _s(r.get("CS")) == "System trailhead" else None,
      lambda r: _first(r.get("REFNAME"), r.get("PARKNAME")), fields="REFNAME,PARKNAME,CS,PARKING,MANAGER",
      parking=lambda r: True if _y(r.get("PARKING")) else None),
    S("DWR State Water Project", "CA", "https://services.arcgis.com/aa38u6OgfNoCkTJ6/arcgis/rest/services/SWP_Recreation_point/FeatureServer/0",
      "parking", lambda r: _first(r.get("name_label"), r.get("Name_short")), fields="Name_short,name_label,Website",
      link=lambda r: _s(r.get("Website"))),
    S("CDFW piers", "CA", "https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/biosds3090_fmu/FeatureServer/0",
      "access", lambda r: _first(r.get("pier")), fields="pier,notes", atype="fishing pier", note=lambda r: _s(r.get("notes"))),
    S("CA Coastal Commission", "CA", "https://services3.arcgis.com/5aaQCuq3e4GRvkFG/arcgis/rest/services/Coastal_Access_Locations/FeatureServer/0",
      lambda r: "parking" if _y(r.get("O_PUBLIC")) and _y(r.get("PARKING")) else None, lambda r: _first(r.get("Name")),
      fields="Name,O_PUBLIC,PARKING"),
    # ---- Connecticut, Delaware ----
    S("CT DEEP", "CT", "https://services1.arcgis.com/FjPcSmEFuDYlIdKC/arcgis/rest/services/DEEP_Property_Access_Locations/FeatureServer/0",
      _ct_kind, lambda r: _first(r.get("ACCSS_NAME"), r.get("PROPERTY")),
      fields="ACCSS_NAME,PROPERTY,ACCSS_TYPE,STATUS,LINK,FISH_FRESH,VEHICLES_ALLOWED",
      atype=_ct_atype, status=lambda r: _closed(r.get("STATUS")), link=lambda r: _s(r.get("LINK"))),
    S("CT DEEP", "CT", "https://services1.arcgis.com/FjPcSmEFuDYlIdKC/arcgis/rest/services/Access_Test/FeatureServer/0",
      "parking", lambda r: _first(r.get("PROPERTY")), fields="PROPERTY,PROPERTY_TYPE,LINK", link=lambda r: _s(r.get("LINK"))),
    S("DNREC Parks", "DE", "https://services2.arcgis.com/JSw5FPLGACZknOZv/arcgis/rest/services/Parking_Areas_State_Parks/FeatureServer/0",
      "parking", lambda r: _first(r.get("Name")), fields="Name,Park,Status", where="Status='Existing'"),
    # ---- Georgia ----
    S("Georgia DNR", "GA", "https://services6.arcgis.com/9QlSLDqa0P1cHLhu/arcgis/rest/services/DNR_Points/FeatureServer/1",
      "access", lambda r: _first(r.get("Label")), fields="Label,Type,WMA", atype="walk-in access",
      note=lambda r: "Public fishing area"),
    S("Georgia DNR", "GA", "https://services6.arcgis.com/9QlSLDqa0P1cHLhu/arcgis/rest/services/Georgia_Trout_Streams_Public_Download_All_Layers/FeatureServer/0",
      "access", lambda r: _first(r.get("Location")), fields="Location,Type,Directions", atype="walk-in access",
      note=lambda r: "Accessible trout fishing site"),
    # ---- Idaho ----
    S("IDFG", "ID", "https://gisportal-idfg.idaho.gov/hosting/rest/services/Hosted/Roads_Trails_Trailheads_Offline/FeatureServer/0",
      lambda r: "trailhead" if re.search(r"(?i)trailhead", _s(r.get("site_type")) or "") else None,
      lambda r: _first(r.get("site_name")), fields="site_name,site_type,url_1", link=lambda r: _s(r.get("url_1"))),
    # ---- Maryland ----
    S("Maryland DNR", "MD", "https://services.arcgis.com/njFNhDsUCentVYJW/arcgis/rest/services/Public_View_Angler_Access_Sites_/FeatureServer/0",
      "access", lambda r: _first(r.get("Name_1")),
      fields="Name_1,Waterbody_1,WebLink_1,SeasonalOp_1,Ramp_1,Piers_1,SoftLaunch_1,UsePermit_1",
      atype=_md_atype, water=lambda r: _t(r.get("Waterbody_1")), link=lambda r: _s(r.get("WebLink_1")),
      status=lambda r: "seasonal" if _y(r.get("SeasonalOp_1")) else None,
      note=lambda r: "Use permit required" if _y(r.get("UsePermit_1")) else None),
    # ---- North Carolina ----
    S("NCWRC", "NC", "https://services1.arcgis.com/YfqBAUM5nWR3yhGP/arcgis/rest/services/Game_Land_Access/FeatureServer/1",
      lambda r: "parking" if re.search(r"(?i)park", _s(r.get("TYPE")) or "") else None,
      lambda r: "Game land parking", fields="TYPE"),
    S("Jackson County NC", "NC", "https://gis.jacksonnc.org/jcgis/rest/services/GIS/Trails/FeatureServer/0",
      "trailhead", lambda r: _first(r.get("Name")), fields="Name,Trail_Head,Road_Access"),
    # ---- Oregon ----
    S("Oregon State Marine Board", "OR", "https://services.arcgis.com/uUvqNMGPm7axC2dD/arcgis/rest/services/Boating_Access_Sites_OA/FeatureServer/0",
      lambda r: "access" if _or_atype(r) else None, lambda r: _first(r.get("name")),
      fields="name,waterway_name,web_url,operating_dates,facility_type,launch_type,RAMP,HAND,PARKING,public_display",
      where="public_display='Yes'", atype=_or_atype, water=lambda r: _t(r.get("waterway_name")),
      parking=lambda r: _y(r.get("PARKING")) if _s(r.get("PARKING")) else None, link=lambda r: _s(r.get("web_url")),
      note=lambda r: f"Open {_s(r.get('operating_dates'))}" if _s(r.get("operating_dates")) else None),
    S("ODFW", "OR", "https://services.arcgis.com/uUvqNMGPm7axC2dD/arcgis/rest/services/Disabled_Angling_Access_Points/FeatureServer/0",
      "access", lambda r: _first(r.get("Name")), fields="Name", atype="walk-in access",
      note=lambda r: "Accessible angling site"),
    S("Oregon Metro", "OR", "https://services2.arcgis.com/McQ0OlIABe29rJJy/arcgis/rest/services/DestinationAccessPoints/FeatureServer/0",
      "parking", lambda r: _first(r.get("ACCESS_POINT_NAME"), r.get("SITENAME")), fields="ACCESS_POINT_NAME,SITENAME"),
    S("ODF", "OR", "https://services.arcgis.com/uUvqNMGPm7axC2dD/arcgis/rest/services/Recreation_Inventory_Public_View/FeatureServer/2",
      lambda r: ODF_KIND.get(str(r.get("facilitytype"))), lambda r: ODF_NAME.get(str(r.get("facilitytype"))), fields="facilitytype,facilitystatus,season,websitedocumentlink",
      status=lambda r: ODF_STATUS.get(str(r.get("facilitystatus"))), link=lambda r: _s(r.get("websitedocumentlink"))),
    S("Oregon Parks", "OR", "https://services.arcgis.com/uUvqNMGPm7axC2dD/arcgis/rest/services/OPRD_Rec_Features_View_Hosted_view/FeatureServer/2",
      _oprd_kind, lambda r: _first(r.get("LABEL"), r.get("NAME")),
      fields="NAME,LABEL,SITE_TYPE,STATUS,STATUS_CHG_REASON,OPERATING_DATES,WEB_URL,PUBLIC_DISPLAY", where="PUBLIC_DISPLAY='YES'",
      atype=lambda r: "boat ramp" if "Boat" in (_s(r.get("SITE_TYPE")) or "") else "walk-in access",
      status=lambda r: _closed(r.get("STATUS")), note=lambda r: _s(r.get("STATUS_CHG_REASON")) if _closed(r.get("STATUS")) else None,
      link=lambda r: _s(r.get("WEB_URL"))),
    S("Oregon Parks", "OR", "https://services.arcgis.com/uUvqNMGPm7axC2dD/arcgis/rest/services/Day_Use_Fee_Parks_Points/FeatureServer/0",
      "parking", lambda r: _first(r.get("FULL_NAME")), fields="FULL_NAME,PARK_INFO_WEBLINK",
      link=lambda r: _s(r.get("PARK_INFO_WEBLINK")), note=lambda r: "Day-use parking permit required"),
    S("ODOT Sno-Parks", "OR", "https://services.arcgis.com/uUvqNMGPm7axC2dD/arcgis/rest/services/SnoParks/FeatureServer/0",
      "parking", lambda r: _first(r.get("Name")), fields="Name", status=lambda r: "seasonal",
      note=lambda r: "Sno-Park: winter permit required (Nov-Apr)"),
    # ---- Pennsylvania ----
    S("Chester County", "PA", "https://services.arcgis.com/G4S1dGvn7PIgYd6Y/arcgis/rest/services/Trailheads_2025_Trailfinder/FeatureServer/0",
      "trailhead", lambda r: _first(r.get("NAME"), r.get("LOCATION_N")), fields="NAME,LOCATION_N,PARKING,ACCESS,DISPLAY_ON_MAP",
      where="DISPLAY_ON_MAP='YES' AND ACCESS='PUBLIC'", parking=lambda r: True if _y(r.get("PARKING")) else None),
    S("DCNR Explore PA Trails", "PA", "https://www.gis.dcnr.pa.gov/agsprod/rest/services/BRC/EPAT_NEW/MapServer/0",
      "trailhead", lambda r: _first(r.get("NAME01")), fields="NAME01,STATUS,MGMT_WEBSITE",
      link=lambda r: _s(r.get("MGMT_WEBSITE")), status=lambda r: _closed(r.get("STATUS"))),
    S("PGC", "PA", "https://services1.arcgis.com/k8yxvICm95iIFicb/arcgis/rest/services/PGC_Infrastructure/FeatureServer/100",
      "parking", lambda r: f"State Game Land {_s(r.get('sgl'))} parking" if _s(r.get("sgl")) else "State Game Land parking",
      fields="sgl,parking_area_exists", where="parking_area_exists='Yes'"),
    S("PGC", "PA", "https://services1.arcgis.com/k8yxvICm95iIFicb/arcgis/rest/services/PGC_Infrastructure/FeatureServer/105",
      "access", lambda r: f"State Game Land {_s(r.get('sgl'))} boat launch" if _s(r.get("sgl")) else "State Game Land boat launch",
      fields="sgl,launch_exists", where="launch_exists='Yes'", atype="hand launch"),
    # ---- Rhode Island, South Carolina ----
    S("RIDEM", "RI", "https://services1.arcgis.com/HAt3zp2GOzn12Lxk/arcgis/rest/services/RIDEM_Outdoor_Recreation_Map_v2_WFL1/FeatureServer/17",
      lambda r: "trailhead" if _s(r.get("Name")) and len(_s(r.get("Name"))) > 2 else None, lambda r: _first(r.get("Name")),
      fields="Name,Seasonal", status=lambda r: "seasonal" if _y(r.get("Seasonal")) else None),
    S("RI SCORP", "RI", "https://services2.arcgis.com/S8zZg9pg23JUEexQ/arcgis/rest/services/SCORP_Inventory_2024/FeatureServer/0",
      "access", lambda r: _first(r.get("F_Name")), fields="F_Name,Fishing,Boating", where="Fishing=1",
      atype=lambda r: "hand launch" if r.get("Boating") == 1 else "walk-in access", source="RIDEM (SCORP)"),
    S("SCDNR", "SC", "https://services.arcgis.com/acgZYxoN5Oj8pDLa/arcgis/rest/services/DEV_-_SCDNR_Public_Lands_Viewer/FeatureServer/5",
      "parking", lambda r: _first(r.get("EntranceName")), fields="EntranceName,EntranceType,PublicAccess,Status",
      where="PublicAccess='Open' AND Status='Active'"),
    # ---- Tennessee ----
    S("NPS", "TN", "https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services/GRSM_PARKING/FeatureServer/0",
      "parking", lambda r: _first(r.get("LOC_NAME")), fields="LOC_NAME,TYPE,DATAACCESS",
      where="TYPE='Public' AND (DATAACCESS IS NULL OR DATAACCESS='Unrestricted')",
      link=lambda r: "https://www.nps.gov/grsm/"),
    S("TN State Parks", "TN", "https://services5.arcgis.com/bPacKTm9cauMXVfn/arcgis/rest/services/TN_State_Parks_Recreation_Assets_(Public_View)/FeatureServer/0",
      _tn_park, lambda r: _first(r.get("Name")) or (f"{_s(r.get('Park'))} {(_s(r.get('Asset_Type')) or '').lower()}"
                                                     if _s(r.get("Park")) else None),
      fields="Park,Asset_Type,Name", atype=_tn_park_atype,
      where="Asset_Type LIKE '%Trailhead%' OR Asset_Type LIKE '%Parking%' OR Asset_Type LIKE '%Paddl%' "
            "OR Asset_Type LIKE '%Boat Ramp%' OR Asset_Type LIKE '%Boat Launch%' OR Asset_Type LIKE '%Fishing%'"),
    S("TWRA", "TN", "https://services3.arcgis.com/PWXNAH2YKmZY7lBq/arcgis/rest/services/WMA_Entrances/FeatureServer/0",
      "parking", lambda r: f"{_t(r.get('WMA'))} entrance" if _s(r.get("WMA")) else None, fields="WMA,Entrance_R"),
    # ---- Virginia ----
    S("Virginia DCR", "VA", "https://services1.arcgis.com/PxUNqSbaWFvFgHnJ/arcgis/rest/services/Aquatic_recreation_access_points/FeatureServer/0",
      lambda r: "access" if _y(r.get("a_fsh")) else None, lambda r: _first(r.get("src_name")),
      fields="src_name,a_fsh,a_wct", atype=lambda r: "hand launch" if _y(r.get("a_wct")) else "walk-in access"),
    S("Virginia DWR", "VA", "https://services.dwr.virginia.gov/arcgis/rest/services/HUB_Layers/DWR_WMA_Facilities/FeatureServer/0",
      _va_wma, lambda r: _first(r.get("Label")) or (f"{_t(r.get('WMA'))} {(_s(r.get('TYPE')) or '').lower()}" if _s(r.get("WMA")) else None),
      fields="TYPE,WMA,Label", where="TYPE IN ('Parking','Boat Ramp','Fishing Pier','Canoe Launch')",
      atype=lambda r: {"Boat Ramp": "boat ramp", "Fishing Pier": "fishing pier", "Canoe Launch": "hand launch"}.get(_s(r.get("TYPE")))),
    S("Virginia DWR", "VA", "https://services.dwr.virginia.gov/arcgis/rest/services/HUB_Layers/DWR_Fishing_Piers/FeatureServer/0",
      "access", lambda r: _first(r.get("Facility_N")), fields="Facility_N,Body_of_Wa", atype="fishing pier",
      water=lambda r: _t(r.get("Body_of_Wa"))),
    # (Virginia DWR's ShenandoahWatershedRiverAccess layer is no list of access sites but a plan: the places on the Shenandoah's rivers where one
    # could be bought or built, on private land. Its 24 points stood on the map as walk-in access until 2026-12-30)
    S("Virginia State Parks", "VA", "https://services1.arcgis.com/PxUNqSbaWFvFgHnJ/arcgis/rest/services/StatePark_FacilitiesPOI/FeatureServer/12",
      lambda r: "trailhead" if re.search(r"(?i)trailhead", _s(r.get("Use_Type")) or "") else
      "access" if re.search(r"(?i)launch|ramp|pier|fishing", _s(r.get("Use_Type")) or "") else
      "parking" if re.search(r"(?i)parking", _s(r.get("Use_Type")) or "") else None,
      lambda r: _first(r.get("Facility_Name")) or _s(r.get("ParkAbbr")), fields="Facility_Name,ParkAbbr,Use_Type",
      atype=lambda r: "boat ramp" if re.search(r"(?i)ramp|boat", _s(r.get("Use_Type")) or "") else
      "fishing pier" if re.search(r"(?i)pier", _s(r.get("Use_Type")) or "") else "hand launch"),
    S("Virginia DCR", "VA", "https://services1.arcgis.com/PxUNqSbaWFvFgHnJ/arcgis/rest/services/Virginia_Trailheads/FeatureServer/0",
      "trailhead", lambda r: _first(r.get("Name")) or _s(r.get("Park_Name")), fields="Name,Park_Name,Uses"),
    # ---- Vermont ----
    S("Vermont ANR", "VT", "https://anrmaps.vermont.gov/arcgis/rest/services/map_services/MAP_ANR_ANRATLASFPR_WM_NOCACHE/MapServer/23",
      "parking", lambda r: _first(r.get("Name"), r.get("ANRUnit")), fields="Name,ANRUnit,Access,Condition", coded=("ANRUnit",),
      status=lambda r: _s(r.get("Access")).lower() if _s(r.get("Access")) in ("Seasonal", "Winter") else
      ("closed" if _s(r.get("Condition")) == "Impassable" else None)),
    S("Vermont ANR", "VT", "https://anrmaps.vermont.gov/arcgis/rest/services/map_services/MAP_ANR_ANRATLASFISHWILDLIFE_WM_NOCACHE/MapServer/53",
      "access", lambda r: _first(r.get("FacilityName")), fields="FacilityName,Town", atype="walk-in access",
      note=lambda r: "Family-friendly fishing site"),
    # (54: the fishing places of Chittenden County's shores and rivers, Burlington's among them; 3: the lots of the wildlife and streambank
    # management areas. Its Notes hold the staff's remarks: never asked for)
    S("Vermont F&W", "VT", "https://anrmaps.vermont.gov/arcgis/rest/services/map_services/MAP_ANR_ANRATLASFISHWILDLIFE_WM_NOCACHE/MapServer/54",
      "access", lambda r: _first(r.get("FacilityName")), fields="FacilityName,Town", atype="walk-in access"),
    S("Vermont F&W", "VT", "https://anrmaps.vermont.gov/arcgis/rest/services/map_services/MAP_ANR_ANRATLASFISHWILDLIFE_WM_NOCACHE/MapServer/3",
      _vt_lot, _vt_lot_name, fields="Name,ANRUnit,Access", coded=("ANRUnit",), atype="walk-in access", parking=True,
      water=lambda r: re.sub(r"(?i)\s*streambank.*", "", _s(r.get("ANRUnit"))) if _vt_lot(r) == "access" else None,
      status=lambda r: _s(r.get("Access")).lower() if _s(r.get("Access")) in ("Seasonal", "Winter") else None),
    # (the Vermont River Conservancy's sites: vrcsites.py, its own list)
    # the towns' own places by the water and at their trails, listed by the University of Vermont in 2025: of 29 at the water 20 are the agencies'
    # (half within 119 ft of theirs), 9 nobody else has (Freemans Launch on the White River, Sycamore Park on the New Haven). "Free_Access" No: a
    # place for a town's residents or members, or with a fee: left out
    S("Vermont towns", "VT", f"{_VTM}/6", "access", lambda r: _first(r.get("Water_Access_Title")), fields="Water_Access_Title,Town_Name,Free_Access",
      where="Free_Access='Yes' OR (Municipal='Yes' AND Free_Access IS NULL)", atype=lambda r: _vt_town(r.get("Water_Access_Title"))),
    S("Vermont towns", "VT", f"{_VTM}/8", "parking", lambda r: _first(r.get("Trailhead_Title")), fields="Trailhead_Title,Town_Name,Free_Access",
      where="Free_Access='Yes'", rough=200),
    # ---- Washington ----
    S("WA DNR", "WA", "https://gis.dnr.wa.gov/site2/rest/services/Recreation/DNR_Recreation_Sites/MapServer/0",
      _wa_dnr, lambda r: _first(r.get("NAME")), fields="NAME,SITE_TYPE,SITE_STATUS,WEBSITE",
      status=lambda r: WA_DNR.get(_s(r.get("SITE_STATUS"))) or _closed(r.get("SITE_STATUS")), link=lambda r: _s(r.get("WEBSITE"))),
    S("WA Ecology", "WA", "https://gis.ecology.wa.gov/serverext/rest/services/GIS/Lakes/MapServer/2",
      "access", lambda r: _first(r.get("SITE_NAME")), fields="SITE_NAME,MANAGER", atype="boat ramp"),
    S("WA State Parks", "WA", "https://services5.arcgis.com/4LKAHwqnBooVDUlX/arcgis/rest/services/SnoParks_(Public)/FeatureServer/0",
      "parking", lambda r: _first(r.get("ProperName")), fields="ProperName,Permits", status=lambda r: "seasonal",
      note=lambda r: "Sno-Park: winter permit required"),
    S("WDFW", "WA", "https://geodataservices.wdfw.wa.gov/arcgis/rest/services/FP_FishMaps/ShoreFishingSites/MapServer/0",
      "access", lambda r: _first(r.get("Description"), r.get("LakeName")), fields="LakeName,Description",
      atype="walk-in access", water=lambda r: _t(r.get("LakeName"))),
    S("WA State Parks", "WA", "https://services5.arcgis.com/4LKAHwqnBooVDUlX/arcgis/rest/services/ParkingAreas/FeatureServer/0",
      "parking", lambda r: _first(r.get("ParkName")), fields="ParkName"),
    S("WA State Parks", "WA", "https://services5.arcgis.com/4LKAHwqnBooVDUlX/arcgis/rest/services/WAStateParks_BoatLaunches/FeatureServer/0",
      lambda r: None if _y(r.get("HideFeature")) or _s(r.get("LaunchType")) == "Unofficial" else "access",
      lambda r: _first(r.get("Identifier")), fields="Identifier,LaunchType,HideFeature",
      atype=lambda r: "hand launch" if _s(r.get("LaunchType")) == "Hand" else "boat ramp"),
    S("WDFW", "WA", "https://geodataservices.wdfw.wa.gov/arcgis/rest/services/WP_RealEstate/WaterAccessSites/FeatureServer/1",
      "access", lambda r: _first(r.get("WaterAccessSiteName")),
      fields="WaterAccessSiteName,ClosureType,OpenDates,ParkingLots,BoatRamps,HandLaunches,FishingPlatforms",
      atype=_wdfw_atype, status=lambda r: _closed(r.get("ClosureType")),
      parking=lambda r: True if pd.to_numeric(r.get("ParkingLots"), errors="coerce") > 0 else None,
      note=lambda r: f"Open {_s(r.get('OpenDates'))}" if _s(r.get("OpenDates")) else None,
      link=lambda r: "https://wdfw.wa.gov/places-to-go/water-access-sites"),
    S("WDFW", "WA", "https://geodataservices.wdfw.wa.gov/arcgis/rest/services/ApplicationServices/Facilities/FeatureServer/5",
      "access", lambda r: _first(r.get("BoatRampName")), fields="BoatRampName", atype="boat ramp"),
    # ---- West Virginia (WVDNR: derived data with credit and a link; not an exact copy, 2026-12-10) ----
    S("WVDNR", "WV", "https://services9.arcgis.com/SQbkdxLkuQJuLGtx/arcgis/rest/services/West_Virginia_Public_Fishing_Access_Sites/FeatureServer/28",
      "access", lambda r: _first(r.get("SiteName")), fields="SiteName,SiteType,AccessType,Waterbody,ParkingLot,LaunchType,Pier",
      atype=_wv_atype, water=lambda r: _t(r.get("Waterbody")),
      parking=lambda r: True if _s(r.get("ParkingLot")) == "Yes" else (False if _s(r.get("ParkingLot")) == "No" else None),
      link=lambda r: "https://wvdnr.gov/fishing/"),
    S("WVDNR", "WV", "https://services9.arcgis.com/SQbkdxLkuQJuLGtx/arcgis/rest/services/West_Virginia_Parking_Areas/FeatureServer/38",
      "parking", lambda r: _first(r.get("Name")) or "WMA parking", fields="Name,Type,Subtype",
      link=lambda r: "https://wvdnr.gov/"),
    S("WV GIS Technical Center", "WV", "https://services.wvgis.wvu.edu/arcgis/rest/services/Applications/trails_trailService/MapServer/0",
      lambda r: "parking" if _s(r.get("Points_Of_Interest")) == "Parking" else
      "access" if _s(r.get("Points_Of_Interest")) == "Water Access" else None,
      lambda r: _first(r.get("AssociatedName")) or _s(r.get("Points_Of_Interest")),
      fields="Points_Of_Interest,AssociatedName", where="Points_Of_Interest IN ('Parking','Water Access')",
      atype="walk-in access"),
    # ---- Wyoming ----
    S("NPS", "WY", "https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services/GRTE_TRANS_Parking_1/FeatureServer/0",
      lambda r: "parking" if (_s(r.get("ISEXTANT")) or "True") == "True" and "Public" in (_s(r.get("PUBLICDISPLAY")) or "Public")
      else None, lambda r: _first(r.get("POINAME")), fields="POINAME,ISEXTANT,PUBLICDISPLAY",
      link=lambda r: "https://www.nps.gov/grte/"),
    S("NPS", "WY", "https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services/Snake_River_Features/FeatureServer/0",
      lambda r: "access" if re.search(r"(?i)launch|landing|access|put.?in|take.?out", (_s(r.get("Type")) or "") + " " +
                                      (_s(r.get("Name")) or "")) else None,
      lambda r: _first(r.get("Name")), fields="Name,Type", atype="boat ramp", water=lambda r: "Snake River",
      link=lambda r: "https://www.nps.gov/grte/planyourvisit/floating.htm"),
]


def rough():
    """{source: metres}: the sources whose lots are kept only that near a road cars may take: Hunger Mountain's "trailhead" lies 1,856 ft up its trail,
    McKenzie Park's in a field; the picnic area at the Falls of Lana 512 ft above the road, up the trail."""
    return {s["source"]: float(s["rough"]) for s in SOURCES if s["rough"]}


def state_sources():
    """The sources that are a state's own (not the federal inventories, whose lots are also those of lodges, shops and visitor centers)."""
    return {s["source"] for s in SOURCES if s["state"] != "US"} - {s["source"] for s in SOURCES if s["state"] == "US"}


def read(states, bounds_ll, kinds=("access", "trailhead", "parking")):
    """The points of SOURCES for `states` and the federal ones, in the lon/lat box, EPSG:4326: name, kind, atype,
    water, source, url, parking, status, note."""
    from accesspoints import _g
    parts = []
    for s in SOURCES:
        if s["state"] != "US" and s["state"] not in states:
            continue
        g = _g(s["url"], bounds_ll, s["fields"], where=s["where"])
        if g is None or not len(g):
            continue
        g = g.reset_index(drop=True)
        g["geometry"] = g.geometry.representative_point()
        for c in s["coded"]:
            try:
                w = domain(s["url"], c)
            except Exception as ex:          # no words: the field is left empty, so that no code stands as a name
                print(f"  official points: {s['source']}: the words of {c} were not read ({str(ex)[:80]})")
                w = {}
            g[c] = [decoded(v, w) for v in g[c]]
        recs = g.drop(columns="geometry").to_dict("records")
        val = lambda f, r, d=None: (f(r) if callable(f) else f) if f is not None else d
        kind = [val(s["kind"], r) for r in recs]
        rows = []
        for r, k, geom in zip(recs, kind, g.geometry):
            if k not in kinds:
                continue
            nm = val(s["name"], r)
            if not nm:
                continue
            at = val(s["atype"], r) if k == "access" else None
            if k == "access" and not at:
                continue
            rows.append(dict(name=nm, kind=k, atype=at, water=val(s["water"], r), source=s["source"],
                             url=val(s["link"], r), parking=val(s["parking"], r), status=val(s["status"], r),
                             note=val(s["note"], r), geometry=geom))
        if rows:
            print(f"  official points: {s['source']} {s['url'].split('/services/')[-1][:70]}: "
                  f"{pd.Series([x['kind'] for x in rows]).value_counts().to_dict()}")
            parts.append(gpd.GeoDataFrame(rows, crs=4326))
    import ridb                 # Recreation.gov's federal facilities (its full export)
    try:
        r_ = ridb.points(bounds_ll, kinds)
    except Exception as e:          # no export and none fetched: left out with a note
        import netfetch
        netfetch.note(f"RIDB not read ({str(e)[:80]}): left out")
        r_ = None
    if r_ is not None and len(r_):
        print(f"  official points: RIDB: {r_.kind.value_counts().to_dict()}")
        parts.append(r_)
    cols = ["name", "kind", "atype", "water", "source", "url", "parking", "status", "note"]
    if not parts:
        return gpd.GeoDataFrame({c: [] for c in cols}, geometry=[], crs=4326)
    return gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326)
