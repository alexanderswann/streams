"""The agencies' closures beyond 07_road_closures.py's own feeds, as one table (inventory gaps #14, 2026-12-10; the
ledger, access-closures/ledger.csv in the overview's notes, gives every row read or the reason it isn't).

Four kinds, each a list of entries (state "US" = every map; read only for the states a map crosses):
  GATES   roads an agency keeps closed to public vehicles, and its gates: a closure with no dates. f(attrs) gives
          (status, name, reason) or None: status "closed" (shut in mid-July: counted in the approach times, ridden by
          bike as a closed road) or "season" (opened only in seasons the source doesn't date: shown, not counted)
  LIVE    current closures from the agencies' ArcGIS layers: f(attrs) gives dict(road, severity, reason, start, end)
          (severity "full closure", "lane / one-way" or "trail closure"; start and end datetimes or None) or None
  WZDX    work-zone feeds in the national WZDx format (keyless), read as 07 reads New England Compass's
  AREAS   closure orders drawn as areas (Forest Service orders, state parks' long-term trail closures): f(attrs) gives
          dict(name, kind, reason, start, end, link) or None; drawn as their own layer, never cut from the roads (an
          order's area holds open roads too)
WATERS (fishing closed to the public, or restricted, on a stream) is read by 11_context.py for the reach popups.

Codes were read from each layer's domains on 2026-12-10 (PGC USE_TYPE A administrative closed, S open seasonally, G
and P open; GATE_TYPE P public, S seasonal, A administrative; WVDNR PublicMotorAccess 0 closed, 1 open, 2 seasonal;
Inyo open_closed 1 CLOSED, closuredescription 0 annual winter closure ...).
"""
import re, datetime as dt
import numpy as np, pandas as pd


def _s(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    v = re.sub(r"\s+", " ", str(v)).strip()
    return v or None


def _ms(v):
    try:
        return dt.datetime.fromtimestamp(float(v) / 1000) if v not in (None, "") and not (isinstance(v, float) and np.isnan(v)) else None
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def iso(v):
    """A feed's ISO moment ("2027-05-14T08:00:00Z") on the area's clock, with that day's own summer or winter offset.
    (It was today's offset, from two clock readings a few microseconds apart: an hour off half the year, and a time on
    the full hour read 12:59 in one build and 13:00 in the next.)"""
    return dt.datetime.fromtimestamp(round(pd.Timestamp(v).timestamp())) if v else None


def incident(r, row, days=60):
    """An incident layer's record as a closure row, or None: nothing is closed (LanesOpen) or nobody has touched the
    record in `days` (the layer is left standing when its incident is over, and gives no end)."""
    lanes, seen = (_s(r.get("LanesOpen")) or "").lower(), _ms(r.get("UPDATE_DATE")) or _ms(r.get("CREATE_DATE"))
    if seen is None or dt.datetime.now() - seen > dt.timedelta(days=days) or lanes not in ("all lanes closed", "partially open"):
        return None
    return dict(row, severity="full closure" if lanes == "all lanes closed" else "lane / one-way")


def E(key, state, url, fields, fn, where="1=1", source=None, beside=False):
    """beside: a gate standing on a road the same source already closes is left out (07_road_closures.py): the road says it."""
    return dict(key=key, state=state, url=url, fields=fields, fn=fn, where=where, source=source or key, beside=beside)


SEASONS = "opened to vehicles only in set seasons the source doesn't date: not counted"

def pgc_road(r, july=(7, 15)):
    """A Game Commission road: closed to cars all year (administrative), closed for now, or open between the days it gives ("Sep 19 to Feb 7 and Apr 23
    to Jun 1"); None for a public road or one that doesn't exist (yet). "closed" where a car can't use it in mid-July."""
    if (_s(r.get("road_exists")) or "Yes") != "Yes":
        return None
    name, kind = _s(r.get("road_name")) or f"State Game Land {_s(r.get('sgl')) or ''} road".strip(), _s(r.get("road_classification")) or ""
    if kind.startswith("III"):
        return "closed", name, "Game land road closed to vehicle travel (administrative)"
    if _s(r.get("temporary_closure")) == "Yes":
        return "closed", name, f"Closed for now: {_s(r.get('temporary_closure_notes')) or 'no reason given'}"
    if not kind.startswith("II "):
        return None
    d = lambda k: (lambda t: t and (t + dt.timedelta(hours=12)))(_ms(r.get(k)))
    w = [(a, b) for a, b in ((d("date_opened_fall"), d("date_closed_fall")), (d("date_opened_spring"), d("date_closed_spring"))) if a and b]
    if not w:
        return "closed", name, "Game land road open to vehicles only in set seasons (the fall hunting seasons and spring gobbler); closed in summer"
    inside = lambda a, b, x: a <= x <= b if a <= b else x >= a or x <= b
    open_ = any(inside((a.month, a.day), (b.month, b.day), july) for a, b in w)
    days = " and ".join(f"{a:%b} {a.day} to {b:%b} {b.day}" for a, b in w)
    return "season" if open_ else "closed", name, f"Game land road open to vehicles {days} only"


GATES = [
    # the Commission's own list of roads (edited daily; the days its seasonal roads are open): until 2026-12-30 pgcmaps' "Minor Roads", without days
    E("PGC game land roads", "PA", "https://services1.arcgis.com/k8yxvICm95iIFicb/arcgis/rest/services/PGC_Roads/FeatureServer/200",
      "road_name,sgl,road_classification,date_opened_fall,date_closed_fall,date_opened_spring,date_closed_spring,temporary_closure,temporary_closure_notes,road_exists",
      lambda r: pgc_road(r), where="road_classification IN ('II - Seasonal Road','III - Admin Road') OR temporary_closure='Yes'", source="Pennsylvania Game Commission"),
    E("PGC game land gates", "PA", "https://pgcmaps.pa.gov/arcgis/rest/services/PGC/NEW_PUBLIC/MapServer/3",
      "SGL,GATE_TYPE,CURRENT_,GATE_ID", lambda r: (
          "closed", f"State Game Land {_s(r.get('SGL')) or ''} gate".strip(),
          "Administrative gate (closed to vehicles)" if r.get("GATE_TYPE") == "A" else
          "Seasonal gate (open in set hunting seasons; closed in summer)"),
      where="CURRENT_='Y' AND GATE_TYPE IN ('A','S')", source="Pennsylvania Game Commission"),
    E("PA state forest hunting roads", "PA", "https://www.gis.dcnr.pa.gov/agsprod/rest/services/BOF/HuntStateForest/MapServer/9",
      "Name,Notes", lambda r: ("closed", _s(r.get("Name")) or "State forest gated road",
                               "State forest gated road, opened to vehicles only for the deer seasons; closed in summer"),
      source="DCNR Bureau of Forestry"),
    E("Allegheny NF seasonal roads", "PA", "https://apps.fs.usda.gov/fsgisx02/rest/services/r09/r09anf_RoadStatusDuringHuntingSeason_01/MapServer/0",
      "id,seasonal", lambda r: ("season", f"FS {_s(r.get('id'))}" if _s(r.get("id")) else "Forest road",
                                f"Allegheny NF seasonal road, {SEASONS}") if _s(r.get("seasonal")) == "seasonal" else None,
      source="Allegheny NF (USFS)"),
    E("Georgia WMA roads", "GA", "https://services6.arcgis.com/9QlSLDqa0P1cHLhu/arcgis/rest/services/WRD_WMA_Public/FeatureServer/12",
      "PropName,Name,Status,Access", lambda r: (
          ("closed", _s(r.get("Name")) or f"{(_s(r.get('PropName')) or 'WMA').title()} road",
           f"WMA road {(_s(r.get('Status')) or 'closed').lower()}") if re.match(r"(?i)closed|no vehicular", _s(r.get("Status")) or "")
          else ("closed", _s(r.get("Name")) or f"{(_s(r.get('PropName')) or 'WMA').title()} road",
                "WMA road for administrative use only") if _s(r.get("Access")) == "Administrative"
          else ("season", _s(r.get("Name")) or f"{(_s(r.get('PropName')) or 'WMA').title()} road",
                f"WMA road {SEASONS}") if _s(r.get("Access")) == "Seasonal" else None),
      source="Georgia DNR"),
    E("NCWRC game land roads", "NC", "https://services1.arcgis.com/YfqBAUM5nWR3yhGP/arcgis/rest/services/GLtrails_roads/FeatureServer/1",
      "FNAME,GML_RD_TYP,GLNAME", lambda r: (
          ("closed", _s(r.get("FNAME")) or f"{_s(r.get('GLNAME')) or 'Game land'} road",
           "Game land road for disabled sportsman permit holders only") if re.match(r"(?i)disabled", _s(r.get("GML_RD_TYP")) or "")
          else ("season", _s(r.get("FNAME")) or f"{_s(r.get('GLNAME')) or 'Game land'} road",
                f"Game land hunter access road, {SEASONS}")),
      source="NC Wildlife Resources Commission"),
    E("Virginia DWR WMA roads", "VA", "https://services.dwr.virginia.gov/arcgis/rest/services/HUB_Layers/DWR_WMA_Road_Features/FeatureServer/0",
      "WMA,Name,Type", lambda r: (
          ("closed", _s(r.get("Name")) or f"{_s(r.get('WMA')) or 'WMA'} road", "WMA road closed to vehicles")
          if _s(r.get("Type")) == "Closed to Vehicles" else
          ("season", _s(r.get("Name")) or f"{_s(r.get('WMA')) or 'WMA'} road", f"WMA seasonal road, {SEASONS}")
          if _s(r.get("Type")) == "Seasonal Road" else None),
      source="Virginia DWR"),
    # its gates with a word on when they open (167 "Closed Gate", 44 "Seasonal Gate" on lexington_va); its 51 plain "Gate"s say nothing. 21 closed ones stand
    # on roads the list above doesn't have (Fairystone, the Smith Mountain Lake land). Its notes and editors' names: never asked for. The area's name in brackets: spot_roads would take
    # "Fairystone gate" for the gate of Fairystone Farm Lane, a street beside it (2026-12-30)
    E("Virginia DWR WMA gates", "VA", "https://services.dwr.virginia.gov/arcgis/rest/services/HUB_Layers/DWR_WMA_Facilities/FeatureServer/0",
      "TYPE,WMA", lambda r: (
          ("closed", f"WMA gate ({_s(r.get('WMA')) or 'WMA'})", "WMA gate kept closed to vehicles (Virginia DWR)") if _s(r.get("TYPE")) == "Closed Gate" else
          ("season", f"WMA gate ({_s(r.get('WMA')) or 'WMA'})", f"WMA seasonal gate, {SEASONS}") if _s(r.get("TYPE")) == "Seasonal Gate" else None),
      where="TYPE IN ('Closed Gate','Seasonal Gate')", source="Virginia DWR", beside=True),
    E("Virginia State Parks gates", "VA", "https://services1.arcgis.com/PxUNqSbaWFvFgHnJ/arcgis/rest/services/Gates_AMGMT_phase2_VIEW/FeatureServer/42",
      "Status", lambda r: ("closed", "State park gate", "Gate normally closed (Virginia State Parks)")
      if _s(r.get("Status")) == "Normally Closed" else None, source="Virginia DCR"),
    # Vermont's state forests and parks: the Agency's own classes of its roads. Only those it answers for: a town's road on the list is the
    # town's to close (Notch Road, Stevensville Road). Its Notes hold people's names and lock codes: never asked for
    E("Vermont ANR roads", "VT", "https://anrmaps.vermont.gov/arcgis/rest/services/map_services/MAP_ANR_ANRATLASFPR_WM_NOCACHE/MapServer/10",
      "RoadName,RoadClass", lambda r: (
          ("closed", _s(r.get("RoadName")) or "State land road", "State land road not generally open to public vehicles (Vermont ANR, Class C)")
          if _s(r.get("RoadClass")) == "Class C" else
          ("season", _s(r.get("RoadName")) or "State land road", f"State land road closed at certain times of the year (Vermont ANR, Class B), {SEASONS}")
          if _s(r.get("RoadClass")) == "Class B" else None),
      where="RoadClass IN ('Class B','Class C') AND Jurisdiction IN ('ANR','ANRshare') AND RouteType<>'Trail' AND Status='EX'", source="Vermont ANR"),
    E("WVDNR roads", "WV", "https://services9.arcgis.com/SQbkdxLkuQJuLGtx/arcgis/rest/services/WVDNR_Roads/FeatureServer/45",
      "RouteName_09,PublicMotorAccess_WVDNR", lambda r: (
          ("closed", _s(r.get("RouteName_09")) or "WMA road", "Not open to public motor vehicle use (WVDNR)")
          if r.get("PublicMotorAccess_WVDNR") == 0 else
          ("season", _s(r.get("RouteName_09")) or "WMA road", f"Seasonally open to public motor vehicles, {SEASONS[:-17]}")
          if r.get("PublicMotorAccess_WVDNR") == 2 else None),
      source="West Virginia DNR"),
    E("ODF gates", "OR", "https://gis.odf.oregon.gov/ags3/rest/services/Basemaps/ProtectionMap/MapServer/34",
      "GateName,SeasonUse,AccessDescription", lambda r: (
          ("closed", _s(r.get("GateName")) or "Forest gate", "Gate closed year-round (Oregon Department of Forestry)")
          if _s(r.get("SeasonUse")) == "Permanent" else
          ("season", _s(r.get("GateName")) or "Forest gate", f"Seasonal gate, {SEASONS}")
          if _s(r.get("SeasonUse")) == "Seasonal" else None),
      source="Oregon Department of Forestry"),
]

LIVE = [
    E("Inyo County", "CA", "https://services.arcgis.com/0jRlQ17Qmni5zEMr/arcgis/rest/services/Road_Closures_edits_view/FeatureServer/2",
      "inyo_name,open_closed,closuredescription,locationdescription", lambda r: dict(
          road=_s(r.get("inyo_name")), severity="full closure",
          reason=" · ".join(x for x in ({"0": "Annual winter closure", "1": "Construction", "2": "Road damaged",
                                         "3": "Flooding", "4": "Avalanche danger", "5": "Fire", "6": "Emergency closure",
                                         "7": "Heavy winter conditions"}.get(str(r.get("closuredescription")), ""),
                                        _s(r.get("locationdescription")) or "") if x),
          start=None, end=None) if str(r.get("open_closed")) == "1" else None, source="Inyo County"),
    E("Mono County", "CA", "https://services.arcgis.com/rQj5FcfuWPllzwY8/arcgis/rest/services/Mono_County_Road_Segment_Closures_Public_View/FeatureServer/0",
      "FullStreetName,Notes,status", lambda r: dict(road=_s(r.get("FullStreetName")), severity="full closure",
                                                    reason=_s(r.get("Notes")) or "", start=None, end=None)
      if _s(r.get("status")) == "Closed" else None, source="Mono County"),
    E("Fresno County", "CA", "https://gisprod10.co.fresno.ca.us/server/rest/services/Hosted/Fresno_County_Road_Closures_Public/FeatureServer/0",
      "blocknm,locdesc,blocktype,comment,fullclose,active,startdate,enddate", lambda r: dict(
          road=_s(r.get("blocknm")), severity="full closure" if _s(r.get("fullclose")) == "Yes" else "lane / one-way",
          reason=" · ".join(x for x in (_s(r.get("blocktype")), _s(r.get("locdesc")), _s(r.get("comment"))) if x),
          start=_ms(r.get("startdate")), end=_ms(r.get("enddate"))) if _s(r.get("active")) == "Yes" else None,
      source="Fresno County"),
    E("Oregon state forest closures", "OR", "https://services.arcgis.com/uUvqNMGPm7axC2dD/arcgis/rest/services/Road_Closures/FeatureServer/5",
      "Incident_Name,Comments,Status", lambda r: dict(road=_s(r.get("Incident_Name")), severity="full closure",
                                                      reason=_s(r.get("Comments")) or "", start=None, end=None)
      if _s(r.get("Status")) == "Actual" else None, source="Oregon Department of Forestry"),
    E("WSDOT road alerts", "WA", "https://data.wsdot.wa.gov/arcgis/rest/services/TravelInformation/TravelInfoRoadAlerts/FeatureServer/2",
      "Road,HeadlineMessage,EventCategoryDescription,RoadClosedFlag", lambda r: dict(
          road=_s(r.get("Road")), severity="full closure",
          reason=" · ".join(x for x in (_s(r.get("EventCategoryDescription")), _s(r.get("HeadlineMessage"))) if x),
          start=None, end=None) if str(r.get("RoadClosedFlag")).lower() in ("1", "true", "y", "yes") else None,
      source="WSDOT"),
    E("Clark County WA", "WA", "https://gis.clark.wa.gov/arcgisfed/rest/services/Hosted/RoadClosures_public_0f5e6cf1378b4b1b97cf533967f0b7bd/FeatureServer/0",
      "street,reason,accessallowed,description,starttime,endtime,activeincid", lambda r: dict(
          road=_s(r.get("street")), severity="full closure",
          reason=" · ".join(x for x in (_s(r.get("reason")), _s(r.get("description")),
                                        f"access: {_s(r.get('accessallowed'))}" if _s(r.get("accessallowed")) else "") if x),
          start=_ms(r.get("starttime")), end=_ms(r.get("endtime"))) if _s(r.get("activeincid")) == "Yes" else None,
      source="Clark County, WA"),
    # (closed bridges: closedbridges.py. SCDOT's layer of them, last edited in April 2020 with 44 of its 56 bridges marked open, is no longer read)
    E("Washington State Parks winter closures", "WA", "https://services5.arcgis.com/4LKAHwqnBooVDUlX/arcgis/rest/services/Temporary_Closure_(Public)/FeatureServer/0",
      "Name", lambda r: dict(road=_s(r.get("Name")), severity="trail closure", reason="Winter trail closure", start=None,
                             end=None), source="Washington State Parks"),
    E("Oroville trail closures", "CA", "https://services.arcgis.com/aa38u6OgfNoCkTJ6/arcgis/rest/services/2024_Trail_Closures/FeatureServer/0",
      "TrailName,Trailmgmt", lambda r: dict(road=_s(r.get("TrailName")), severity="trail closure",
                                            reason="Trail closed (Oroville Wildlife Area, California DWR; no end date)",
                                            start=None, end=None), source="California DWR"),
    # VTrans' incident layer, filled during a flood or storm (it holds July 11-12, 2024, and nothing since) and listing
    # reopened segments too: only lanes still closed, on a record touched in the last 60 days. Until 2026-12-24 every
    # record counted as a full closure in force: 74 miles of state highway shut on central_vt, 29 months after the flood.
    # Vermont's standing closures come from New England Compass (07_road_closures.py)
    E("VTrans closures", "VT", "https://maps.vtrans.vermont.gov/arcgis/rest/services/Damage/ICS_COPS_Highway_Segment_Closures/MapServer/1",
      "desc_,startLocation_roadway,CREATE_DATE,UPDATE_DATE,LanesOpen", lambda r: incident(
          r, dict(road=_s(r.get("startLocation_roadway")), reason=_s(r.get("desc_")) or "", start=_ms(r.get("CREATE_DATE")), end=None)),
      source="VTrans"),
]

WZDX = [("DelDOT", "DE", "https://wzdx.e-dot.com/del_dot_feed_wzdx_v4.1.geojson"),
        ("MDOT SHA", "MD", "https://filter.ritis.org/wzdx_v4.1/mdot.geojson"),
        ("WSDOT", "WA", "https://wzdx.wsdot.wa.gov/api/v4/WorkZoneFeed")]

AREAS = [
    E("R04 forest orders", "US", "https://apps.fs.usda.gov/fsgisx02/rest/services/r04/R04_Alerts_And_Closures_01/MapServer/0",
      "forestname,ordername,ordernum,ordertype,description,startdate,enddate,rescinddate,hyperlink,temporaltype",
      lambda r: dict(name=_s(r.get("ordername")), kind=_s(r.get("ordertype")),
                     reason=" · ".join(x for x in (_s(r.get("forestname")), _s(r.get("ordernum")),
                                                   _s(r.get("temporaltype")), (_s(r.get("description")) or "")[:200]) if x),
                     start=_ms(r.get("startdate")), end=_ms(r.get("rescinddate")) or _ms(r.get("enddate")),
                     link=_s(r.get("hyperlink")))
      if re.search(r"(?i)closure|prohibition", _s(r.get("ordertype")) or "") else None, source="USFS Region 4"),
    E("R06 fire closure orders", "US", "https://services1.arcgis.com/gGHDlz6USftL5Pau/arcgis/rest/services/R06_FireClosureOrders_PublicView/FeatureServer/0",
      "ForestUnit,FireName,ClosureOrderName,ClosureOrderNumber,ClosureDescription,ClosureStatus,ClosureStartDate,ClosureEndDate",
      lambda r: dict(name=_s(r.get("ClosureOrderName")) or _s(r.get("FireName")), kind="Fire closure",
                     reason=" · ".join(x for x in (_s(r.get("ForestUnit")), _s(r.get("ClosureOrderNumber")),
                                                   (_s(r.get("ClosureDescription")) or "")[:200]) if x),
                     start=_ms(r.get("ClosureStartDate")), end=_ms(r.get("ClosureEndDate")), link=None)
      if _s(r.get("ClosureStatus")) in ("Active", "Signed") else None, source="USFS Region 6"),
    E("Angeles District trail closures", "CA", "https://services2.arcgis.com/AhxrK3F6WM8ECvDi/arcgis/rest/services/Angeles_Long_Term_Trail_Closures/FeatureServer/0",
      "*", lambda r: dict(name="Long-term trail closure", kind="Trail closure",
                          reason="California State Parks, Angeles District (fire area; no dates)", start=None, end=None,
                          link=None), source="California State Parks"),
]

WATERS = [
    E("Cherokee enrolled-only waters", "NC", "https://services.arcgis.com/IT5YbezrAr6F9SXt/arcgis/rest/services/Fish_Zone_Enrolled_Only/FeatureServer/0",
      "Stream_Name,Zone", lambda r: (_s(r.get("Stream_Name")),
                                     "Closed to the public: fishing for enrolled members of the Eastern Band of Cherokee "
                                     "Indians only (EBCI Fisheries)"), source="EBCI Fish & Wildlife"),
    E("PA special waters", "PA", "https://fbweb.pa.gov/arcgis/rest/services/PFBC_Map_Services/Special_Waters/MapServer/1",
      "Wtrname,Children,Dis_Only,Area_Description", lambda r: (_s(r.get("Wtrname")), "Restricted: " + " and ".join(
          x for x in ("children only" if _s(r.get("Children")) in ("Y", "Yes", "1") else "",
                      "anglers with disabilities only" if _s(r.get("Dis_Only")) in ("Y", "Yes", "1") else "") if x)
          + " (PFBC)") if (_s(r.get("Children")) in ("Y", "Yes", "1") or _s(r.get("Dis_Only")) in ("Y", "Yes", "1"))
      else None, source="PFBC"),
    E("RI trout waters pre-season", "RI", "https://services1.arcgis.com/HAt3zp2GOzn12Lxk/arcgis/rest/services/RIDEM_Outdoor_Recreation_Map_v2_WFL1/FeatureServer/4",
      "NAME", lambda r: (_s(r.get("NAME")), "Closed to all fishing from March 1 to the April opening day (Rhode Island "
                                           "designated trout water, RIDEM)"), source="RIDEM"),
    # the special regulation sections DWR's landowner-permit page names (Mossy Creek, Upper South River in Augusta
    # County, Buffalo Creek in Rockbridge; dwr.virginia.gov/fishing/trout/landowner-permits, 2026-12-10), drawn from
    # its stocked-trout reaches layer's special regulation (SR) sections of those names
    E("VA landowner-permit trout waters", "VA", "https://services.dwr.virginia.gov/arcgis/rest/services/HUB_Layers/DWR_Stocked_Trout_Reaches/FeatureServer/0",
      "Waterbody,Designation", lambda r: (_s(r.get("Waterbody")), "Landowner permit required: an annual, no-cost permit "
                                          "from DWR (Go Outdoors Virginia) to fish this special regulation section"),
      where="Designation='SR' AND Waterbody IN ('Mossy Creek','Buffalo Creek','South River')", source="Virginia DWR"),
    E("CDFW emergency regulations", "CA", "https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/regLinkFishing/FeatureServer/5",
      "verbatim", lambda r: (None, f"Fishing regulation notice: {(_s(r.get('verbatim')) or '')[:200]} (CDFW)")
      if _s(r.get("verbatim")) else None, source="CDFW"),
]


def take(specs, states):
    """The entries for `states` (and the national ones)."""
    return [s for s in specs if s["state"] == "US" or s["state"] in states]


# ---- the National Forests in North Carolina's seasonal road closures (its seasonal closures page: windows by forest
# and district, roads by Forest Service road number), matched to the Forest Service's road lines (EDW RoadBasic) by
# number, inside the NC forests (admin unit 0811) and with the page's name in the road's name, or an unnamed one.
# A closure whose window takes in mid-July (the maps' approach times) counts as closed; the others are shown only.
EDW_ROADS = "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_RoadBasic_01/MapServer/0"
_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
           "november", "december"]


def _window(text):
    """(start, end) as (month, day) from a window line ("January 2nd- April 1st", "End of November- Mid-March"), or
    None."""
    ends = []
    for part in re.split(r"\s*[-–]\s*", text, maxsplit=1):
        m = re.search(r"(?i)\b(" + "|".join(_MONTHS) + r")\b", part)
        if not m:
            return None
        mo = _MONTHS.index(m.group(1).lower()) + 1
        d = re.search(r"(?i)\b" + m.group(1) + r"\s+(\d{1,2})", part)
        day = int(d.group(1)) if d else (1 if re.search(r"(?i)\b(early|first|beginning)\b", part)
                                         else 28 if re.search(r"(?i)\b(end|late)\b", part) else 15)
        ends.append((mo, day))
    return tuple(ends) if len(ends) == 2 else None


def _covers_july(w):
    a, b, j = w[0], w[1], (7, 15)
    return a <= j <= b if a <= b else (j >= a or j <= b)


def nfsnc_rows(bounds_ll):
    """[(road, reason, gate, geometry EPSG:4326)] for the seasonal road closures in the box, by the forests' page as last read (fspages.py: the site
    refuses readers; its day goes with the source); [] when nothing of it is held or the road lines can't be read (a note says so)."""
    import fspages, netfetch
    from accesspoints import _g
    roads, _ = fspages.kept("nc_seasonal")
    if not roads:
        netfetch.note("National Forests in NC seasonal closures: no copy held (data/fs_pages.json): left out")
        return []
    ids = sorted({r["id"] for r in roads} | {r["id"].replace("-", ".") for r in roads})
    g = _g(EDW_ROADS, bounds_ll, "id,name,admin_org",
           where="admin_org LIKE '0811%' AND id IN (" + ",".join(f"'{i}'" for i in ids) + ")")
    if g is None or not len(g):
        return []
    key = lambda s: re.sub(r"[^a-z]", "", str(s or "").lower())
    out = []
    for r in roads:
        k = key(re.split(r"[/(]", r["name"])[0].replace("Road", ""))[:6]
        hit = g[g["id"].astype(str).str.upper().isin({r["id"], r["id"].replace("-", ".")})]
        ok_ = [(not isinstance(n, str)) or not n.strip() or k in key(n) or key(n)[:6] in key(r["name"]) for n in hit["name"]]
        for geom in hit.geometry[ok_]:
            out.append((f"{r['name']} (FS {r['id']})",
                        f"Seasonal closure {r['window']}" + (f": {r['extra']}" if r["extra"] else ""),
                        "closed" if r["july"] else "season", geom))
    return out
