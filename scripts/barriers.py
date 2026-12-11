"""Fish passage barriers from the agencies' inventories (part B of the data upgrade, gaps #8 and #18 of the agency
inventory, 2026-12-10), for 11g_barriers.py (the map's Fish barriers layer, the stream popups' "Fish barrier
downstream" line) and the barrier-term measurement. Each layer is read once per map box, a page a second (geomatch.esri
with pause; netfetch's last good copy offline), and kept 30 days per box (boxcache, the format 02f_known_falls.py's
cached() keeps, so the waterfall layers 02f has read are not read again). Which layers an area reads comes from the
states it reaches into (STATES), so a new area needs no list.

  SARP      National Aquatic Barrier Inventory, combined dams and surveyed road-stream crossings (SARP/USFWS: NID,
            state dam lists, NAACC and SARP crossing surveys...), and its waterfalls (their barrier severity)
  USFS      Forest Service aquatic organism passage surveys (every structure, with its passability) and its passage
            work (completed: passage restored; planned)
  WDFW      Washington's Fish Passage Barrier inventory (partial, total and unknown barriers, diversions, natural
            barriers verified or not)
  ODFW      Oregon's fish passage barriers (the Oregon Fish Passage Barrier Data Standard), every type
  BLM OR    BLM Oregon/Washington fish passage barriers
  CDFW      California's Passage Assessment Database, every site type (02f reads its natural barriers as falls too)
  MassDOT   MassDOT's culvert inventory (state roads; in service, not bridges)
  MA SXP    the USGS / UMass Amherst Massachusetts stream crossings (MassDEP's culvert design tool)
  MA DER    MA Division of Ecological Restoration's crossings and dams flagged for aquatic connectivity and flooding
  NCDOT     North Carolina DOT's pipes and culverts (its structure inventory; bridges left out)
Not read (logged 2026-12-10): CDFW's North Coast fish inventory [ds9] and stream habitat [ds59] lie west of every map
(ds59's box reaches 2 mi into shasta_lassen's west edge) and are habitat-unit surveys served only inside BIOS, not a
barrier layer; the Upper Greenbrier culvert removals (USFWS project page, 2026-12-10) give no locations ("in
development", Pocahontas County WV): they reach the map through SARP's inventory (Removed, YearRemoved) and the Forest
Service's passage work when done, as every other removal does.

Each barrier: fam (built / natural), kind (dam, culvert, crossing, diversion, fishway, weir, ford, fall, cascade,
natural barrier, passage work), status (complete, partial, passable, unknown, removed, planned), name, stream,
height_ft, year, src (keys, " · "), note, url, lon, lat. Points of one barrier from several layers (30 m apart, one
family) are one, its status from the layer that knows it (a survey over an inventory), the latest first.
"""
import json, os, re, time
import numpy as np, pandas as pd, geopandas as gpd, shapely
from geomatch import esri
import agencyfalls

PAUSE = 1.0
FT = 3.28084
L = {
    "sarp_bar": ("https://services.arcgis.com/QVENGdaPbd4LUkLV/arcgis/rest/services/"
                 "Aquatic_Barrier_Prioritization_Dams_Crossings_Indicators_05242024/FeatureServer/0",
                 "SARPID,BarrierType,Name,Source,River,Height,Passability,BarrierSeverity,Removed,YearRemoved,YearSurveyed,"
                 "CrossingType,Road,Estimated,PassageFacility", "1=1"),
    "usfs_aop_all": (agencyfalls.URL["usfs_aop"],
                     "passage_sample_cn,passage_type,passage_location_name,structure_height_measured_m,"
                     "passability_assess,passage_survey_year,common_name,life_stage", "1=1"),
    "usfs_aop_work": ("https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_AquaticOrganismPassage_01/MapServer/0",
                      "activity_id,activity_name,site_name,planned_fiscal_year,completed_fiscal_year,"
                      "accomplished_fiscal_year,habitat_improved_miles,partner_names", "1=1"),
    "odfw_all": (agencyfalls.URL["odfw"], "fpbFtrID,fpbFtrTy,fpbFtrNm,fpbStrNm,fpbHeight,fpbFPasSta,fpbRmvDt,fpbStaEvDt", "1=1"),
    "blm_or_all": (agencyfalls.URL["blm_or"], "FPBFTRID,FPBFTRTY,FPBFTRNM,FPBSTRNM,FPBHEIGHT,FPBFPASSTA,FPBRMVDT,FPBSTAEVDT", "1=1"),
    "cdfw_pad_all": ("https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/biosds69_fmu/FeatureServer/0",
                     "PAD_ID,StreamName,SiteName,SiteType,BarStatus,TrtStatus,YrTreated,SurveyDate", "1=1"),
    "massdot": ("https://gis.massdot.state.ma.us/arcgis/rest/services/Assets/Culverts/MapServer/0",
                "AssetID,culvShape,St_Name,Type_Of_Flow,naaccNum,dataSource,ServiceStatus,installDate", "ServiceStatus = 0"),
    "ma_sxp": ("https://services.arcgis.com/v01gqwM5QqNysAAi/arcgis/rest/services/"
               "Massachusetts_Stream_Crossings_Project_Web_Map_Service/FeatureServer/0", "CrosCode,ROAD,STREAM", "1=1"),
    "ma_der": ("https://services1.arcgis.com/7iJyYTjCtKsZS1LR/arcgis/rest/services/"
               "Restore_Aquatic_Connectivity_for_Flood_Resilience/FeatureServer/1", "id,crosscode,Legend,AquaticSco,database_", "1=1"),
    "ncdot_pipes": ("https://gis11.services.ncdot.gov/arcgis/rest/services/NCDOT_Structures/MapServer/1",
                    "BRDG_NBR,FTR_INTRSC,F_CARRIED", "1=1"),
    "ncdot_culverts": ("https://gis11.services.ncdot.gov/arcgis/rest/services/NCDOT_Structures/MapServer/2",
                       "BRDG_NBR,FTR_INTRSC,F_CARRIED", "1=1"),
    # follow-up falls-barriers-2 (2026-12-10)
    "yct_mt_all": ("https://fwp-gis.mt.gov/arcgis/rest/services/fish/yctStatus/FeatureServer/3",
                   "OBJECTID,BARID,GNIS_NAME,BARRIERTYPEDESC,BARRIERBLOCKAGEDESC,UPDATEDATE", "1=1"),
    "tu_nc_all": ("https://services1.arcgis.com/754BERmVIq3RqSf8/arcgis/rest/services/survey123_93ca8c1f60c64f10865ce9d46e31ed12_results/FeatureServer/1",
                  "objectid,streamname,droptobottom,droptosurface,pooldepth,tiered,CreationDate", "1=1"),
    "md_block": ("https://mdgeodata.md.gov/imap/rest/services/Biota/MD_LivingResources/FeatureServer/0",
                 "OBJECTID,CODE,STREAM,TRIBUTARY,LOCATION,STRUCT__TY", "1=1"),
    "pa_breach": ("https://gis.dep.pa.gov/depgisprd/rest/services/WaterwaysEngineeringWetlands/BWEW_PAHistoricAndBreachedDams/FeatureServer/0",
                  "OBJECTID,DAM_ID,DAM_NAME,YEAR_COMPLETED,STATUS_CODE,HEIGHT", "1=1"),
}
WDFW = "https://geodataservices.wdfw.wa.gov/arcgis/rest/services/ApplicationServices/FP_Sites/MapServer"
WDFW_LAYERS = {1: "partial", 2: "complete", 3: "unknown", 4: "diversion", 5: "natural verified", 6: "natural"}
for _i in WDFW_LAYERS:
    L[f"wdfw_{_i}"] = (f"{WDFW}/{_i}", "SiteId,FeatureType,StreamName,PercentFishPassableCode,SurveyDate,"
                       "BarrierCorrectionYearsText,FormLinkURL", "1=1")
STATES = {"odfw_all": ("OR",), "blm_or_all": ("OR", "WA"), "cdfw_pad_all": ("CA",), "massdot": ("MA",),
          "ma_sxp": ("MA",), "ma_der": ("MA",), "ncdot_pipes": ("NC",), "ncdot_culverts": ("NC",),
          "yct_mt_all": ("MT", "WY", "ID"), "tu_nc_all": ("NC",), "md_block": ("MD",), "pa_breach": ("PA",),
          **{f"wdfw_{i}": ("WA",) for i in WDFW_LAYERS}}
LABEL = {"SARP": "National Aquatic Barrier Inventory (SARP/USFWS)", "USFS": "USFS aquatic organism passage",
         "WDFW": "WDFW fish passage barrier inventory", "ODFW": "ODFW fish passage barrier inventory",
         "BLM OR": "BLM Oregon fish passage barriers", "CDFW": "CDFW Passage Assessment Database",
         "MassDOT": "MassDOT culvert inventory", "MA SXP": "USGS & UMass Massachusetts stream crossings",
         "MA DER": "MA Division of Ecological Restoration", "NCDOT": "NCDOT structure inventory",
         "MT FWP": "Montana FWP Yellowstone cutthroat barriers", "TU NC": "Trout Unlimited 2023 natural barrier survey, NC",
         "MD DNR": "Maryland DNR fish blockage locations", "PA DEP": "PA DEP historic and breached dams"}
# the order a barrier's status is taken in when its layers disagree: field surveys first, inventories last
TRUST = ["USFS", "WDFW", "ODFW", "BLM OR", "CDFW", "MT FWP", "TU NC", "MD DNR", "SARP", "PA DEP", "MA DER", "MassDOT", "MA SXP", "NCDOT"]
KNOWN = {"complete", "partial", "passable", "removed"}


def on(key, states):
    return key not in STATES or bool(set(STATES[key]) & set(states))


def boxcache(path, days, fetch, what, bbox):
    """fetch() -> JSON, kept at path for `days` with the box it was fetched for (02f_known_falls.py's cached() format);
    a failed fetch uses the copy (a NOTE), or None with a NOTE when there is none."""
    key = [round(v, 5) for v in bbox]
    old = None
    if os.path.exists(path):
        with open(path) as f:
            old = json.load(f)
        if old.get("bbox") == key and not old.get("query") and time.time() - os.path.getmtime(path) < days * 86400:
            return old["data"]
    try:
        data = fetch()
    except Exception as e:  # noqa: BLE001 (any network or service failure)
        if old is not None:
            print(f"NOTE: {what} could not be refreshed ({str(e)[:120]}); using the copy from "
                  f"{time.strftime('%Y-%m-%d', time.localtime(os.path.getmtime(path)))}"
                  + ("" if old.get("bbox") == key else " (fetched for other boxes)"))
            return old["data"]
        print(f"NOTE: {what} could not be fetched ({str(e)[:120]}) and there is no earlier copy; going on without it")
        return None
    with open(path + ".tmp", "w") as f:
        json.dump({"bbox": key, "data": data}, f)
    os.replace(path + ".tmp", path)
    return data


def layer(key, bbox, shared):
    url, fields, where = L[key]
    def fetch():
        g = esri(url, bbox, fields, where=where, pause=PAUSE)
        return json.loads(g.to_json()) if len(g) else {"type": "FeatureCollection", "features": []}
    js = boxcache(f"{shared}/barriers_{key}.json", 30, fetch, key, bbox)
    if not js or not js.get("features"):
        return gpd.GeoDataFrame({c: [] for c in fields.split(",")}, geometry=[], crs=4326)
    g = gpd.GeoDataFrame.from_features(js["features"], crs=4326)
    for c in fields.split(","):
        if c not in g:
            g[c] = None
    return g[g.geometry.notna() & ~g.geometry.is_empty & (g.geometry.geom_type == "Point")]


_s, _num = agencyfalls._s, agencyfalls._num


def status(*texts):
    """One status from a layer's words for passability (the first that says something)."""
    for t in texts:
        t = _s(str(t) if t is not None else "").lower()
        if not t or t in ("nan", "not applicable (dam)", "not applicable (road/stream crossing)"):
            continue
        if re.search(r"remov|replaced|fixed|treated|corrected|restored|retrofit", t):
            return "removed"
        if re.search(r"no barrier|insignificant|not a barrier|^passable|fully passable|full passage|^yes$|^100|no upstream habitat", t):
            return "passable"
        if re.search(r"partial|minor|moderate|significant|severe|\b(33|67)\b|reduced", t):
            return "partial"
        if re.search(r"complete|total|block|impass|barrier|^no passage|^0$|^no$", t):
            return "complete"
        if re.search(r"unknown|not assessed|unassessed|insufficient|need", t):
            return "unknown"
    return "unknown"


def kind_of(t, default="crossing"):
    t = _s(str(t or "")).lower()
    for k, pat in (("ford", r"\bford"), ("fall", r"water ?fall|falls"), ("cascade", r"cascade|chute|gradient|velocity"),
                   ("natural barrier", r"natural|non-structural|bedrock|log ?jam|debris"),
                   ("dam", r"dam\b|dams|reservoir|lowhead|low-head"), ("diversion", r"divers|ditch|pump|siphon|screen"),
                   ("fishway", r"fishway|fish ladder|ladder"), ("weir", r"weir|sill"),
                   ("tide gate", r"tide"), ("culvert", r"culvert|pipe"), ("bridge", r"bridge"),
                   ("crossing", r"crossing|road")):
        if re.search(pat, t):
            return k
    return default


NATURAL = {"fall", "cascade", "natural barrier"}


def _row(src, kind, st, name, stream, h_ft, year, note, url, g, ref, estimated=False):
    yr = None
    m = re.search(r"(?:19|20)\d\d", str(year or ""))
    if m:
        yr = int(m.group())
    return dict(src=src, fam="natural" if kind in NATURAL else "built", kind=kind, status=st, name=_s(name) or None,
                stream=re.sub(r"(?i)^unnamed.*", "", _s(stream)) or None, height_ft=h_ft if h_ft and h_ft > 0 else None,
                year=yr, note=note or None, url=url or None, lon=g.x, lat=g.y, ref=ref, estimated=bool(estimated))


def read_all(bbox, states, shared):
    """Every barrier layer the area's states call for: a DataFrame of _row()s and {layer: rows}."""
    rows, n = [], {}

    def take(key, fn):
        if not on(key, states):
            return
        g = layer(key, bbox, shared)
        k0 = len(rows)
        for r in g.itertuples():
            x = fn(r)
            if x:
                rows.append(x)
        n[key] = len(rows) - k0

    def sarp(r):
        bt = _s(r.BarrierType)
        k = kind_of(bt + " " + _s(r.CrossingType), "crossing")
        if k == "bridge":
            k = "crossing"
        removed = _s(str(r.Removed)).lower() in ("yes", "true", "1")
        st = "removed" if removed else status(r.BarrierSeverity, r.Passability)
        h = _num(r.Height)
        est = _s(str(r.Estimated)).lower() in ("yes", "true", "1")
        nm = _s(r.Name)
        nm = "" if re.match(r"(?i)^(surveyed road/stream crossing|estimated dam)", nm) else nm
        yr = r.YearRemoved if removed and _num(r.YearRemoved) else (r.YearSurveyed if _num(r.YearSurveyed) else None)
        note = "; ".join(filter(None, [
            f"{_s(r.CrossingType).lower()}" if _s(r.CrossingType) and "not applicable" not in _s(r.CrossingType).lower() else "",
            f"road: {_s(r.Road)}" if _s(r.Road) and _s(r.Road) != "None" else "",
            "estimated from a pond outline (not seen)" if est else "",
            f"fishway: {_s(r.PassageFacility).lower()}" if _s(r.PassageFacility) and "unknown" not in _s(r.PassageFacility).lower() else "",
            f"from {agencyfalls.sarp_label(_s(r.Source))}" if _s(r.Source) else ""]))
        sid = _s(r.SARPID)
        return _row("SARP", k, st, nm, r.River, h, yr, note,
                    f"https://tool.aquaticbarriers.org/report/{'dams' if k == 'dam' else 'combined_barriers'}/{sid}" if sid else None,
                    r.geometry, f"sarp/{sid}", est)
    take("sarp_bar", sarp)

    # SARP's waterfalls (the layer 02f reads as falls; here their barrier severity)
    g = None
    try:
        get = agencyfalls.getter(bbox, lambda path, days, fetch, what: boxcache(path, days, fetch, what, bbox), shared)
        g = get("sarp")
    except Exception as e:  # noqa: BLE001
        print(f"NOTE: SARP waterfalls not read for the barriers ({str(e)[:120]})")
    if g is not None:
        k0 = len(rows)
        for r in g.itertuples():
            if _s(r.Source).lower().startswith(agencyfalls.SARP_WITHHELD):     # the park's internal barrier set
                continue
            h = _num(r.max_drop) or _num(r.total_drop)
            rows.append(_row("SARP", kind_of(r.fall_type, "fall") if _s(r.fall_type) != "rapids" else "cascade",
                             status(r.BarrierSeverity), _s(r.name) or _s(r.gnis_name_), r.stream_nam, h, None,
                             f"waterfall, from {agencyfalls.sarp_label(_s(r.Source))}", None, r.geometry,
                             f"sarpfall/{r.SARPUniqueId}"))
        n["sarp_falls"] = len(rows) - k0

    def usfs(r):
        k = kind_of(r.passage_type, "crossing")
        if k == "bridge":
            k = "crossing"
        hm = _num(r.structure_height_measured_m)
        return _row("USFS", k, status(r.passability_assess), _s(r.passage_location_name), None,
                    hm * FT if hm else None, r.passage_survey_year,
                    "; ".join(filter(None, [_s(r.passage_type).lower(), f"assessed for {_s(r.common_name).lower()}"
                                            + (f" ({_s(r.life_stage).lower()})" if _s(r.life_stage) else "") if _s(r.common_name) else ""])),
                    None, r.geometry, f"usfs/{r.passage_sample_cn}")
    # a site has a row per species and life stage assessed: its trout's (or salmon's) rows first, the least
    # passable of them (a passage for adults is not one for the young)
    if on("usfs_aop_all", states):
        g = layer("usfs_aop_all", bbox, shared)
        if len(g):
            g["_trout"] = g.common_name.fillna("").str.contains(r"trout|salmon|steelhead|char", case=False)
            g["_st"] = [status(v) for v in g.passability_assess]
            g["_rk"] = g._st.map({"complete": 0, "partial": 1, "passable": 2, "removed": 3}).fillna(4)
            g = g.sort_values(["_trout", "_rk"], ascending=[False, True]).drop_duplicates("passage_sample_cn")
        k0 = len(rows)
        rows.extend(x for x in (usfs(r) for r in g.itertuples()) if x)
        n["usfs_aop_all"] = len(rows) - k0

    def usfs_work(r):
        done = _num(r.completed_fiscal_year) or _num(r.accomplished_fiscal_year)
        yr = int(done) if done else (int(_num(r.planned_fiscal_year)) if _num(r.planned_fiscal_year) else None)
        mi = _num(r.habitat_improved_miles)
        note = "; ".join(filter(None, [_s(r.activity_name), f"{mi:.1f} mi of habitat opened" if mi else "",
                                       f"with {_s(r.partner_names)}" if _s(r.partner_names) else ""]))
        return _row("USFS", "passage work", "removed" if done else "planned", _s(r.site_name), None, None, yr, note,
                    None, r.geometry, f"usfswork/{r.activity_id}")
    take("usfs_aop_work", usfs_work)

    for i, what in WDFW_LAYERS.items():
        def wdfw(r, i=i, what=what):
            nat = what.startswith("natural")
            k = kind_of(r.FeatureType, "natural barrier" if nat else "crossing")
            if nat and k not in NATURAL:
                k = "natural barrier"
            corr = _s(r.BarrierCorrectionYearsText)
            pct = {10: "0", 20: "33", 30: "67", 40: "100"}.get(int(_num(r.PercentFishPassableCode) or 0))
            st = "removed" if corr else ("complete" if nat else "unknown" if what == "diversion" else
                                         status(what if what != "unknown" else (pct or "unknown")))
            note = "; ".join(filter(None, [what if nat else "", f"{pct}% passable" if pct else "",
                                           f"corrected {corr}" if corr else ""]))
            return _row("WDFW", "diversion" if what == "diversion" else k, st, None, r.StreamName, None, r.SurveyDate,
                        note, _s(r.FormLinkURL), r.geometry, f"wdfw/{r.SiteId}")
        take(f"wdfw_{i}", wdfw)

    def ofpbds(src, F):
        def fn(r):
            typ = _s(getattr(r, F[1]))
            k = kind_of(typ, "crossing")
            if k == "bridge":
                return None
            rm = _s(getattr(r, F[6]))
            h = _num(getattr(r, F[4]))
            return _row(src, k, "removed" if rm else status(getattr(r, F[5])), getattr(r, F[2]), getattr(r, F[3]), h,
                        rm or getattr(r, F[7]), typ.lower(), None, r.geometry, f"{src.lower().replace(' ', '')}/{getattr(r, F[0])}")
        return fn
    take("odfw_all", ofpbds("ODFW", ("fpbFtrID", "fpbFtrTy", "fpbFtrNm", "fpbStrNm", "fpbHeight", "fpbFPasSta", "fpbRmvDt", "fpbStaEvDt")))
    take("blm_or_all", ofpbds("BLM OR", ("FPBFTRID", "FPBFTRTY", "FPBFTRNM", "FPBSTRNM", "FPBHEIGHT", "FPBFPASSTA", "FPBRMVDT", "FPBSTAEVDT")))

    def pad(r):
        k = kind_of(r.SiteType, "crossing")
        if k == "bridge":
            return None
        tr = _s(r.TrtStatus)
        st = "removed" if re.search(r"(?i)complete|treated|removed", tr) and not re.search(r"(?i)not|partial", tr) else status(r.BarStatus)
        return _row("CDFW", k, st, r.SiteName, r.StreamName, None, r.YrTreated if st == "removed" else r.SurveyDate,
                    "; ".join(filter(None, [_s(r.SiteType).lower(), f"treatment: {tr.lower()}" if tr else ""])), None,
                    r.geometry, f"cdfw/{r.PAD_ID}")
    take("cdfw_pad_all", pad)

    def massdot(r):
        if str(r.culvShape).split(".")[0] in ("5", "6", "7") or str(r.dataSource).split(".")[0] == "4":
            return None             # bridges, and culverts the inventory marks for deletion
        return _row("MassDOT", "culvert", "unknown", None, None, None, r.installDate,
                    "state road culvert" + (f" under {_s(r.St_Name)}" if _s(r.St_Name) else "")
                    + (f"; NAACC {_s(str(r.naaccNum))}" if _s(str(r.naaccNum or "")) else ""), None, r.geometry, f"massdot/{r.AssetID}")
    take("massdot", massdot)
    take("ma_sxp", lambda r: _row("MA SXP", "crossing", "unknown", None, r.STREAM, None, None,
                                  f"road crossing{' under ' + _s(r.ROAD) if _s(r.ROAD) else ''}", None, r.geometry, f"masxp/{r.CrosCode}"))
    take("ma_der", lambda r: _row("MA DER", kind_of(r.Legend, "crossing"), "unknown", None, None, None, None,
                                  "flagged to restore aquatic connectivity and flood resilience"
                                  + (f" ({_s(r.Legend)})" if _s(r.Legend) else ""), None, r.geometry, f"mader/{r.id}"))
    for key, k in (("ncdot_pipes", "culvert"), ("ncdot_culverts", "culvert")):
        take(key, lambda r, k=k, key=key: _row("NCDOT", k, "unknown", None, _s(r.FTR_INTRSC).title(), None, None,
                                               f"{key.split('_')[1][:-1]} under {_s(r.F_CARRIED).title() or 'a road'}",
                                               None, r.geometry, f"ncdot/{r.BRDG_NBR}"))

    def yct(r):
        typ = _s(r.BARRIERTYPEDESC)
        k = "cascade" if re.search(r"(?i)cascade", typ) else kind_of(typ, "natural barrier")
        if k not in NATURAL and re.search(r"(?i)waterfall|bedrock|velocity|flow|debris", typ):
            k = "fall" if re.search(r"(?i)waterfall", typ) else "natural barrier"
        built = bool(re.search(r"(?i)culvert|diversion|dam|restoration barrier", typ))
        k = k if not built or k not in NATURAL else "crossing"
        return _row("MT FWP", k, "complete" if re.search(r"(?i)complete|total|full", _s(r.BARRIERBLOCKAGEDESC)) else
                    status(_s(r.BARRIERBLOCKAGEDESC)), _s(r.GNIS_NAME) if re.search(r"(?i)fall|cascade", _s(r.GNIS_NAME)) else None,
                    r.GNIS_NAME, None, r.UPDATEDATE, "; ".join(filter(None, [typ.lower(), _s(r.BARRIERBLOCKAGEDESC).lower()])),
                    None, r.geometry, f"mtfwp/{r.BARID}")
    take("yct_mt_all", yct)

    def tunc(r):
        h = _num(r.droptosurface) or _num(r.droptobottom)
        pool = _num(r.pooldepth)
        return _row("TU NC", "fall", "unknown", None, r.streamname, h, r.CreationDate,
                    "drop measured in the field (2023)" + (f"; pool {pool:g} ft deep" if pool else ""), None, r.geometry,
                    f"tunc/{r.objectid}")
    take("tu_nc_all", tunc)
    take("md_block", lambda r: _row("MD DNR", kind_of(r.STRUCT__TY, "crossing"), "unknown", None, r.STREAM, None, None,
                                    "; ".join(filter(None, [_s(r.STRUCT__TY).lower(), _s(r.LOCATION)])), None, r.geometry,
                                    f"mddnr/{r.CODE or r.OBJECTID}"))
    # the whole set is dams "no longer operational"; the codes carry no domain: B... breached and RA removed taken as
    # gone, NB left out (not built), the rest unknown (a remnant may still stand)
    take("pa_breach", lambda r: None if _s(r.STATUS_CODE) == "NB" else _row(
        "PA DEP", "dam", "removed" if _s(r.STATUS_CODE).startswith("B") or _s(r.STATUS_CODE) == "RA" else "unknown",
        r.DAM_NAME, None, _num(r.HEIGHT), r.YEAR_COMPLETED, "historic or breached dam (no longer operating)", None, r.geometry,
        f"padep/{r.DAM_ID}"))
    return pd.DataFrame(rows), n


def merge(d, crs, dist=30.0):
    """One barrier per place and family: the points of several layers within `dist` m are one, its status from the most
    trusted layer that knows one (TRUST; the latest year first), its name, stream, height and year from any."""
    if not len(d):
        return gpd.GeoDataFrame(d.assign(geometry=[]), crs=crs)
    g = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.lon, d.lat), crs=4326).to_crs(crs).reset_index(drop=True)
    tree = shapely.STRtree(g.geometry.values)
    a, b = tree.query(g.geometry.values, predicate="dwithin", distance=dist)
    keep = (a < b) & (g.fam.values[a] == g.fam.values[b]) & (g.src.values[a] != g.src.values[b])
    parent = np.arange(len(g))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i, j in zip(a[keep], b[keep]):
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[rj] = ri
    g["cl"] = [find(i) for i in range(len(g))]
    g["_t"] = g.src.map({s: i for i, s in enumerate(TRUST)}).fillna(len(TRUST))
    g["_k"] = ~g.status.isin(KNOWN)
    out = []
    for _, c in g.sort_values(["_k", "_t", "year"], ascending=[True, True, False]).groupby("cl", sort=False):
        top = c.iloc[0]
        srcs = list(dict.fromkeys(c.src))
        first = lambda col: next((v for v in c[col] if isinstance(v, str) and v), None)
        h = c.height_ft.dropna()
        out.append(dict(fam=top.fam, kind=top.kind if top.kind != "crossing" else next(
                            (k for k in c.kind if k != "crossing"), "crossing"), status=top.status,
                        name=first("name"), stream=first("stream"), height_ft=float(h.iloc[0]) if len(h) else None,
                        year=top.year if pd.notna(top.year) else (c.year.dropna().max() if c.year.notna().any() else None),
                        src=" · ".join(srcs), note=" | ".join(dict.fromkeys(n for n in c.note if isinstance(n, str) and n))[:400] or None,
                        url=first("url"), estimated=bool(c.estimated.all()), ref=top.ref, n_src=len(srcs),
                        geometry=top.geometry))
    return gpd.GeoDataFrame(out, crs=crs)


# ---- the network: which reaches lie above a barrier ----
def network(s):
    """s: the area's drawn reaches (projected), lines drawn downstream (05_score.py). Returns down (the reach each one
    flows into, -1 at an outlet), its length (m) and a downstream-first order."""
    first = shapely.get_point(s.geometry.values, 0)
    last = shapely.get_point(s.geometry.values, -1)
    key = lambda p: (round(shapely.get_x(p) * 2), round(shapely.get_y(p) * 2))      # half-metre grid
    by_first = {}
    area = s.area_km2.fillna(0).values
    for i, p in enumerate(first):
        k = key(p)
        if k not in by_first or area[i] > area[by_first[k]]:
            by_first[k] = i
    down = np.array([by_first.get(key(p), -1) for p in last])
    down[down == np.arange(len(s))] = -1
    length = shapely.length(s.geometry.values)
    # downstream first: each reach after the one it flows into (loops, if any, are cut where they close)
    order, state = [], np.zeros(len(s), np.int8)
    for i0 in range(len(s)):
        path, i = [], i0
        while i >= 0 and state[i] == 0:
            state[i] = 1
            path.append(i)
            i = down[i]
        order.extend(reversed(path))
        for j in path:
            state[j] = 2
    return down, length, order
