"""State lake lists published as ArcGIS layers, read for 05d_lakes.py's lake popups (lakesources.extras adds them to its
own access, rules and designation facts). A layer is one entry of LISTS: the state, the layer's URL, a `where`, the fields
read, and a function that turns a record into (kind, text, link). kind is "access", "rules" or "designation": the popup
lines 05d_lakes.py already writes. A layer is matched to the lakes as every other fact is (an outline that covers a third
of a lake, or a point within 150 m of its shore). Each layer was read on 2026-12-10 (fields and a sample record).

States: GA (DNR public fishing lakes, trout-water rules, Public Fishing Area ponds), MA (DWSP reservoir fishing rules,
MassWildlife fishing sites), NY (DEC Adirondack brook trout ponds), OR (ODFW fish distribution in lakes: the trout and
salmon layers), PA (PFBC lakes), TN (TWRA community fishing lakes), VT (Public
Waters Rule), WA (WDFW lowland lakes by trout species), WV (DNR public fishing lakes), ID (family fishing
waters and mountain lakes), WY (WGFD fishing-guide lakes: game fish and depth).
"""
import pandas as pd, geopandas as gpd

IDFG = "https://gisportal-idfg.idaho.gov/hosting/rest/services/Hydrography/Hydrography_Public/MapServer/0"
OR_FHD = "https://nrimp.dfw.state.or.us/arcgis/rest/services/FHD/OregonFishHabitatDistribution/MapServer"
WA_FISH = "https://geodataservices.wdfw.wa.gov/arcgis/rest/services/ApplicationServices/FishWA_2014_AllLakes_PROD/MapServer"
GA_DNR = "https://services6.arcgis.com/9QlSLDqa0P1cHLhu/arcgis/rest/services"
MA_DCR = "https://services1.arcgis.com/7iJyYTjCtKsZS1LR/arcgis/rest/services"
VT_ATLAS = "https://anrmaps.vermont.gov/arcgis/rest/services/map_services/MAP_ANR_ANRATLASFISHWILDLIFE_WM_NOCACHE/MapServer"


def _s(v):
    """A record's value as clean text, or ''."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    v = str(v).strip()
    return "" if v.lower() in ("none", "null", "nan", "n/a", "unknown", "0", "") else v


def _yes(v):
    return str(v).strip().upper() in ("Y", "YES", "1", "TRUE")


def _acres(v):
    try:
        return f" ({float(v):,.0f} acres)"
    except (TypeError, ValueError):
        return ""


def _ma_dwsp(r):
    parts = ["fishing " + (_s(r.get("Season")).lower() or "allowed") if _yes(r.get("Fishing_Allowed")) else "no fishing"]
    if _s(r.get("Permit_Type")):
        parts.append(f"{r['Permit_Type']} licence")
    if _s(r.get("Boats_Allowed")):
        parts.append(r["Boats_Allowed"].lower())
    if _yes(r.get("ShorelineFishing_Allowed")) and _yes(r.get("Fishing_Allowed")):
        parts.append("shore fishing allowed")
    if _yes(r.get("IceFishing_Allowed")):
        parts.append("ice fishing allowed")
    return ("rules", "Water-supply reservoir (DCR): " + ", ".join(parts), r.get("Fish_URL"))


def _ma_lands(r):
    parts = [_s(r.get("Season")).lower() or ("fishing allowed" if _yes(r.get("Fishing_Allowed")) else "no fishing")]
    if _s(r.get("Fishing_Permit_Type")):
        parts.append(f"{r['Fishing_Permit_Type']} permit")
    if _s(r.get("Fishing_Waders")) and not _yes(r.get("Fishing_Waders")):
        parts.append("no wading")
    return ("rules", "Water-supply land (DCR): " + ", ".join(parts), None)


def _ma_sites(r):
    sp = _s(r.get("Species"))
    t = f"Public fishing site: {_s(r.get('Waterbody')) or 'MassWildlife'}"
    ex = [x for x in (("boat ramp: " + r["RAMPTYPE"].lower()) if _s(r.get("RAMPTYPE")) else "", sp) if x]
    return ("access", t + (f" ({'; '.join(ex)})" if ex else "") + " (MassWildlife)", None)


def _wv(r):
    sp = [n for n, k in (("trout", "Trout"), ("largemouth bass", "LrgmthBass"), ("smallmouth bass", "SmmthBass"),
                         ("musky", "Musky"), ("walleye", "Walleye"), ("crappie", "Crappie"), ("channel catfish", "ChanCatfish"),
                         ("striped bass", "StripBass"), ("white bass", "WhtBass")) if _yes(r.get(k))]
    stock = {"M": "stocked", "S": "stocked", "N": "not stocked"}.get(_s(r.get("StockCode")), "")
    t = "WV DNR public fishing lake" + (f" ({', '.join(x for x in (stock, 'fish: ' + ', '.join(sp) if sp else '') if x)})" if sp or stock else "")
    if _yes(r.get("ConsumptionAdv")):
        t += "; fish consumption advisory"
    return ("designation", t, None)


def _wy(r):
    gf = _s(r.get("GameFishPresent")) or _s(r.get("CommonGameFish"))
    md = _s(r.get("MaxDepth"))
    if not gf and not (md and md.replace(".", "").isdigit()):
        return None                                  # the guide lists it and says nothing about its fish or depth
    t = "WGFD fishing-guide lake" + (f": game fish {gf}" if gf else "") + (f"; max depth {md} ft" if md and md.replace(".", "").isdigit() else "")
    return ("designation", t, None)


def _vt(r):
    t = "Public Waters Rule: " + ", ".join(x for x in (
        "internal-combustion motors allowed" if _yes(r.get("ICMOTORS")) else "no internal-combustion motors",
        f"speed limit {r['MAXSPEED']}" if _s(r.get("MAXSPEED")) else "",
        "personal watercraft allowed" if _yes(r.get("PWCALLOWED")) else "no personal watercraft") if x)
    return ("rules", t, None)


def _tn(r):
    ty = _s(r.get("Type"))
    return ("designation", "TWRA community fishing lake" + (f", {ty.lower()}" if ty and ty.lower() != "community" else "") +
            (_acres(r.get("AreaSize")) if _s(r.get("AreaSize")) else ""), None)


def _ny_pond(r):
    mi = _s(r.get("Min_Hike_Length_Miles"))
    cat = _s(r.get("Access_Cat")).lower()
    return ("designation", "DEC Adirondack brook trout pond" + (f": {cat}" if cat else "") +
            (f", {mi} mi hike" if mi else ""), None)


def _or(sp):
    return lambda r: ("designation", f"{sp} recorded (ODFW fish distribution)" +
                      (", non-native" if _s(r.get("fhdOrig")).lower().startswith("non") else ""), None)


def _wa(sp):
    return lambda r: ("designation", f"{sp} (WDFW Fish Washington" +
                      (f", {r['PublicManagementType']}" if _s(r.get("PublicManagementType")) else "") + ")", r.get("WebsiteURL") or None)


def _pa(r):
    ex = [x for x in (_s(r.get("Reg_Name")), "boating special regulations" if _yes(r.get("BSR")) else "",
                      "special fishing regulations" if _yes(r.get("Spec_Reg")) else "") if x]
    return ("designation", "PFBC lake" + (": " + "; ".join(ex) if ex else ""), r.get("Ftr_Page"))


LISTS = [
    dict(key="ga_fishing_lakes", state="GA", url=f"{GA_DNR}/Gateway_to_Fishing_Lakes/FeatureServer/1", fields="GNIS_Name,Area,Acres",
         row=lambda r: ("designation", f"Georgia DNR public fishing lake{' in ' + r['Area'] if _s(r.get('Area')) else ''}", None)),
    dict(key="ga_trout_waterbodies", state="GA", url=f"{GA_DNR}/Georgia_Trout_Streams_Public_Download_All_Layers/FeatureServer/4",
         fields="GNIS_Name,Regs,URL", where="Regs <> 'None' AND Regs <> ' '",
         row=lambda r: ("rules", f"Georgia trout-water regulation: {r['Regs']}", r.get("URL") if str(r.get("URL", "")).startswith("http") else None)),
    dict(key="ga_pfa_ponds", state="GA", url=f"{GA_DNR}/PFA_Ponds/FeatureServer/0", fields="PropName,Name",
         row=lambda r: ("designation", f"Public Fishing Area: {_s(r.get('PropName')) or _s(r.get('Name'))} (Georgia DNR)", None)),
    dict(key="ma_dwsp_points", state="MA", url=f"{MA_DCR}/DWSP_Fishing_Opportunities_Public_View/FeatureServer/1", fields="*", row=_ma_dwsp),
    dict(key="ma_dwsp_lands", state="MA", url=f"{MA_DCR}/DWSP_Lands_by_Seasonal_Fishing_Access_(Public_View)/FeatureServer/2",
         fields="*", row=_ma_lands),
    dict(key="ma_fishing_sites", state="MA", url=f"{MA_DCR}/Fishing_Sites_Public_View/FeatureServer/0", fields="*", row=_ma_sites),
    dict(key="ny_st_ponds", state="NY",
         url="https://services6.arcgis.com/DZHaqZm9cxOD4CWM/ArcGIS/rest/services/ST_POND_Claimed/FeatureServer/26",
         fields="WATER,Access_Cat,Min_Hike_Length_Miles", row=_ny_pond),
    dict(key="pa_pfbc_lakes", state="PA", url="https://fbweb.pa.gov/arcgis/rest/services/PFBC_Map_Services/Lakes_Point/MapServer/1",
         fields="Reg_Name,BSR,Spec_Reg,Ftr_Page", row=_pa),
    dict(key="tn_community_lakes", state="TN",
         url="https://services3.arcgis.com/PWXNAH2YKmZY7lBq/arcgis/rest/services/TN_FishingLakes/FeatureServer/0",
         fields="SiteName,AreaSize,Type", row=_tn),
    dict(key="vt_public_waters_rule", state="VT", url=f"{VT_ATLAS}/70", fields="WATERBODY,ICMOTORS,MAXSPEED,PWCALLOWED", row=_vt),
    dict(key="wv_public_fishing_lakes", state="WV",
         url="https://services9.arcgis.com/SQbkdxLkuQJuLGtx/arcgis/rest/services/West_Virginia_Public_Fishing_Lakes/FeatureServer/29",
         fields="*", row=_wv),
    dict(key="id_family_mountain_lakes", state="ID", url=IDFG, fields="NAME,FFW,MntLake", where="FFW = 1",
         row=lambda r: ("designation", "Idaho family fishing water (IDFG)", None)),
    dict(key="wy_guide_lakes", state="WY",
         url="https://services6.arcgis.com/cWzdqIyxbijuhPLw/arcgis/rest/services/FishingGuideLakes_OnX/FeatureServer/0",
         fields="WaterName,GameFishPresent,CommonGameFish,MaxDepth", row=_wy),
] + [dict(key=f"or_{n.lower().replace(' ', '_')}", state="OR", url=f"{OR_FHD}/{i}", fields="fhdSpNm,fhdOrig", row=_or(n))
     for i, n in ((16, "Redband trout"), (18, "Rainbow trout"), (20, "Coastal cutthroat trout"), (25, "Brook trout"),
                  (27, "Brown trout"), (28, "Lake trout"), (10, "Sockeye (kokanee)"))
] + [dict(key=f"wa_{n.lower().replace(' ', '_')}", state="WA", url=f"{WA_FISH}/{i}", fields="LakeName,PublicManagementType,WebsiteURL",
          row=_wa(n)) for i, n in ((4, "Rainbow trout"), (5, "Brown trout"), (6, "Brook trout"), (7, "Tiger trout"),
                                    (8, "Coastal cutthroat"), (9, "Kokanee"))]

STATES = tuple(sorted({e["state"] for e in LISTS}))


def read(states, bounds_ll, only=None):
    """Every listed layer of `states` in the lon/lat box, as a GeoDataFrame (EPSG:4326) of kind, text, url, geometry."""
    from geomatch import esri
    parts = []
    for e in LISTS:
        if e["state"] not in states or (only and e["key"] not in only):
            continue
        try:
            g = esri(e["url"], bounds_ll, e["fields"], e.get("where", "1=1"))
        except Exception as ex:                      # a state service that is down leaves its facts out, not the lakes
            print(f"  lake list unavailable: {e['key']} ({str(ex)[:80]})")
            continue
        if not len(g):
            continue
        g = gpd.GeoDataFrame(g, crs=4326)
        recs = g.drop(columns="geometry").to_dict("records")
        keep = [(o, i) for i, o in enumerate(map(e["row"], recs)) if o]
        if not keep:
            continue
        out = [o for o, _ in keep]
        g = g.iloc[[i for _, i in keep]]
        parts.append(gpd.GeoDataFrame({"kind": [o[0] for o in out], "text": [o[1] for o in out],
                                       "url": [o[2] if isinstance(o[2], str) and o[2].startswith("http") else None for o in out]},
                                      geometry=g.geometry.values, crs=4326))
    if not parts:
        return gpd.GeoDataFrame({"kind": [], "text": [], "url": []}, geometry=[], crs=4326)
    return gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326)
