"""Fish passage barriers from the agencies' inventories (part B of the data upgrade, gaps #8 and #18 of the agency
inventory, 2026-12-10), for 11g_barriers.py (the map's Fish barriers layer, the stream popups' "Fish barrier
downstream" line) and the barrier-term measurement. Each layer is read once per map box, a page a second (geomatch.esri
with pause; netfetch's last good copy offline), and kept 30 days per box (boxcache, the format 02f_known_falls.py's
cached() keeps, so the waterfall layers 02f has read are not read again). Which layers an area reads comes from the
states it reaches into (STATES), so a new area needs no list.

  SARP      National Aquatic Barrier Inventory, combined dams and surveyed road-stream crossings (SARP/USFWS: NID,
            state dam lists, NAACC and SARP crossing surveys...), and its waterfalls (their barrier severity); its older
            crossings layer for the surveyor's own word ("significant" is no "complete")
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
  REGISTER  the states' own dam registers (Virginia, Connecticut, North Carolina, Georgia, South Carolina, West Virginia,
            Massachusetts, Oregon, California, Idaho, Vermont, Pennsylvania's parks and forests): dams the national inventory lacks,
            their names and heights, and which are breached, removed or no dam at all
  TAKEN OUT data/dams_removed.csv: dams taken out this year that the registers and the national inventory still show, each
            with the page that says so (Vermont's twelve of 2026, the seven with a known place); a state's new ones go there
  NBI       the National Bridge Inventory, only to tell a bridge from a culvert (bridges())
Maryland's (2 dams on our maps) and Rhode Island's registers answered nothing on 2026-12-29.
Not read (logged 2026-12-10): CDFW's North Coast fish inventory [ds9] and stream habitat [ds59] lie west of every map
(ds59's box reaches 2 mi into shasta_lassen's west edge) and are habitat-unit surveys served only inside BIOS, not a
barrier layer; the Upper Greenbrier culvert removals (USFWS project page, 2026-12-10) give no locations ("in
development", Pocahontas County WV): they reach the map through SARP's inventory (Removed, YearRemoved) and the Forest
Service's passage work when done, as every other removal does.

Each barrier: fam (built / natural), kind (dam, culvert, crossing, diversion, fishway, weir, ford, fall, cascade,
natural barrier, passage work), status (complete, partial, barrier: one, how bad is not known; passable, unknown: not
assessed, or no result; removed, breached, planned; SAID: every word a source uses and what we make of it), name, stream,
height_ft, year, src (keys, " · "), note, url, lon, lat, water (the creek as written, "Unnamed tributary to" too), da_km2 (the
drainage the inventory gives it). Points of one barrier from several layers (30 m apart, one family; a register's dam: by its
national number, its name or the nearest, merge()) are one, its status from the layer that knows it (a survey over an inventory), the latest first.
"""
import json, os, re, time
import numpy as np, pandas as pd, geopandas as gpd, shapely
from geomatch import esri
import agencyfalls, damrelease, netfetch

PAUSE = 1.0
FT = 3.28084
L = {
    "sarp_bar": ("https://services.arcgis.com/QVENGdaPbd4LUkLV/arcgis/rest/services/"
                 "Aquatic_Barrier_Prioritization_Dams_Crossings_Indicators_05242024/FeatureServer/0",
                 "SARPID,BarrierType,Name,Source,River,Height,Passability,BarrierSeverity,Removed,YearRemoved,YearSurveyed,"
                 "CrossingType,Road,Estimated,PassageFacility,Condition,TotDASqKm,NIDID,SourceID,YearCompleted", "1=1"),
    # the same inventory's older layer keeps the surveyor's own word and score of each crossing (0 none passes, 1 all): the
    # layer above calls "significant" (median score 0.29) and "severe" (0.05) both "Complete barrier" (2026-12-29)
    "sarp_survey": ("https://services.arcgis.com/QVENGdaPbd4LUkLV/arcgis/rest/services/All_RoadBarriers_01212019/FeatureServer/0",
                    "SARPUniqueID,Potential_Project,SARP_Score",
                    "Potential_Project LIKE 'Signif%' OR Potential_Project LIKE 'Moderate%' "
                    "OR Potential_Project LIKE 'Completed%'"),
    # the National Inventory's dams that could kill if they failed: which of them people work, for the warning below them
    "nid_high": (damrelease.URL, damrelease.FIELDS, damrelease.WHERE),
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
    # bridges and culverts over 20 ft long on public roads, over water: which of the two each is (type 19 is a culvert)
    "nbi": ("https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/NTAD_National_Bridge_Inventory/FeatureServer/0",
            "FEATURES_DESC_006A,STRUCTURE_TYPE_043B,YEAR_BUILT_027", "SERVICE_UND_042B IN ('5','6','7','8','9')"),
    "pa_breach": ("https://gis.dep.pa.gov/depgisprd/rest/services/WaterwaysEngineeringWetlands/BWEW_PAHistoricAndBreachedDams/FeatureServer/0",
                  "OBJECTID,DAM_ID,DAM_NAME,YEAR_COMPLETED,STATUS_CODE,HEIGHT", "1=1"),
}
# The states' dam registers: source, states, layer, its fields (never the owners'). "/*": the layer's number changes with each
# edition (Connecticut's), so the service's first one is read. nid: the id is the National Inventory's number
VT_DAMS = "https://anrmaps.vermont.gov/arcgis/rest/services/map_services/MAP_ANR_ANRATLASRIVERSPROGRAM_WM_NOCACHE/MapServer"
REGISTER = {
    "reg_va": ("VA DCR", ("VA",), "https://dsfmportal.dcr.virginia.gov/server/rest/services/DamSafety/DamSafety_Layers/MapServer/1",
               dict(name="DamName", height="TopHeight", id="IdNumber")),
    "reg_ct": ("CT DEEP", ("CT",), "https://services1.arcgis.com/FjPcSmEFuDYlIdKC/arcgis/rest/services/Dams_Public/FeatureServer/*",
               dict(name="DAM_NAME", status="DAM_STATUS", id="DAM_NO")),
    "reg_nc": ("NC DEQ", ("NC",), "https://services2.arcgis.com/kCu40SDxsCGcuUWO/ArcGIS/rest/services/dam_inv_20201012/FeatureServer/0",
               dict(name="Dam_Name", status="DAM_STATUS", height="STRUCTURAL_HEIGHT", river="RIVER_STREAM", nid="NID_ID", id="STATE_ID")),
    "reg_ga": ("GA EPD", ("GA",), "https://services1.arcgis.com/2iUE8l8JKrP2tygQ/arcgis/rest/services/GA_EPD_Safe_Dams_Inventory_Public_View/FeatureServer/0",
               dict(name="Dam_Name", height="Dam_Height", nid="NID_ID", id="State_ID")),
    "reg_sc": ("SC DES", ("SC",), "https://gis.des.sc.gov/gisserver/rest/services/water/Dams/MapServer/0", dict(name="SiteName", id="SiteNum")),
    "reg_wv": ("WV DEP", ("WV",), "https://tagis.dep.wv.gov/arcgis/rest/services/WVDEP_enterprise/dam_safety/MapServer/0",
               dict(name="dam_name", height="damheight", nid="national_id", id="objectid")),
    "reg_ma": ("MA ODS", ("MA",), "https://services1.arcgis.com/7iJyYTjCtKsZS1LR/arcgis/rest/services/Dams/FeatureServer/9",
               dict(name="DAMNAME", nid="NATID", id="OBJECTID")),
    "reg_or": ("OR WRD", ("OR",), "https://gis.wrd.state.or.us/server/rest/services/dynamic/Dams_WGS84/FeatureServer/0",
               dict(name="dam_name", height="dam_height", river="river", nid="nidid", id="file_nbr")),
    "reg_ca": ("CA DWR", ("CA",), "https://services.arcgis.com/aa38u6OgfNoCkTJ6/arcgis/rest/services/CA_Jurisdictional_Dams_202510/FeatureServer/103",
               dict(name="Dam_Name", nid="National_I", id="State_ID")),
    "reg_id": ("ID WR", ("ID",), "https://gis.idwr.idaho.gov/hosting/rest/services/Compliance/Dams/FeatureServer/0",
               dict(name="DamName", status="Status", height="DamHeight", river="Source", nid="NIDID", id="DamID")),
    "reg_pa": ("PA DCNR", ("PA",), "https://www.gis.dcnr.pa.gov/agsprod/rest/services/DCNR/DCNR_Dams/MapServer/0",
               dict(name="Dam_Name", status="Removed_Breached", height="Dam_Height__ft_", id="Dam_No_")),
    # (Vermont keeps two layers: the dams, and those taken out)
    "reg_vt": ("VT ANR", ("VT",), VT_DAMS + "/2", dict(name="DamName", status="DamStatus", height="DamHtFt", river="Stream", nid="NationalID", id="StateID")),
    "reg_vt_gone": ("VT ANR", ("VT",), VT_DAMS + "/3", dict(name="DamName", status="DamStatus", height="DamHtFt", river="Stream", nid="NationalID", id="StateID")),
}
for _k, (_a, _b, _u, _f) in REGISTER.items():
    L[_k] = (_u, ",".join(_f.values()), "1=1")
# dams taken out that the registers and the national inventory still show (their next edition is a year away): a list with
# the position, the year and the page that says so, for any state
REMOVED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "dams_removed.csv")
WDFW = "https://geodataservices.wdfw.wa.gov/arcgis/rest/services/ApplicationServices/FP_Sites/MapServer"
# its layers' own descriptions: "only partially blocking", "completely blocks", "a barrier but not classified for percent
# passable", diversions, "a naturally occurring fish passage barrier" checked in the field or not: how far a natural one
# stops fish isn't said
WDFW_LAYERS = {1: "partial", 2: "complete", 3: "barrier", 4: "diversion", 5: "natural", 6: "natural, not checked in the field"}
for _i in WDFW_LAYERS:
    L[f"wdfw_{_i}"] = (f"{WDFW}/{_i}", "SiteId,FeatureType,StreamName,PercentFishPassableCode,FishPassageBarrierStatusCode,SurveyDate,"
                       "BarrierCorrectionYearsText,FormLinkURL", "1=1")
STATES = {"odfw_all": ("OR",), "blm_or_all": ("OR", "WA"), "cdfw_pad_all": ("CA",), "massdot": ("MA",),
          "ma_sxp": ("MA",), "ma_der": ("MA",), "ncdot_pipes": ("NC",), "ncdot_culverts": ("NC",),
          "yct_mt_all": ("MT", "WY", "ID"), "tu_nc_all": ("NC",), "md_block": ("MD",), "pa_breach": ("PA",),
          **{f"wdfw_{i}": ("WA",) for i in WDFW_LAYERS}, **{k: r[1] for k, r in REGISTER.items()}}
LABEL = {"SARP": "National Aquatic Barrier Inventory (SARP/USFWS)", "USFS": "USFS aquatic organism passage",
         "WDFW": "WDFW fish passage barrier inventory", "ODFW": "ODFW fish passage barrier inventory",
         "BLM OR": "BLM Oregon fish passage barriers", "CDFW": "CDFW Passage Assessment Database",
         "MassDOT": "MassDOT culvert inventory", "MA SXP": "USGS & UMass Massachusetts stream crossings",
         "MA DER": "MA Division of Ecological Restoration", "NCDOT": "NCDOT structure inventory",
         "MT FWP": "Montana FWP Yellowstone cutthroat barriers", "TU NC": "Trout Unlimited 2023 natural barrier survey, NC",
         "MD DNR": "Maryland DNR fish blockage locations", "PA DEP": "PA DEP historic and breached dams",
         "VA DCR": "Virginia DCR dam register", "CT DEEP": "Connecticut DEEP dam register", "NC DEQ": "North Carolina DEQ dam register",
         "GA EPD": "Georgia EPD Safe Dams inventory", "SC DES": "South Carolina DES regulated dams", "WV DEP": "West Virginia DEP dam register",
         "MA ODS": "Massachusetts dam register", "OR WRD": "Oregon WRD dam register", "CA DWR": "California DWR jurisdictional dams",
         "ID WR": "Idaho DWR dam register", "PA DCNR": "Pennsylvania DCNR park and forest dams",
         "VT ANR": "Vermont ANR dam inventory", "TAKEN OUT": "Vermont Dam Task Force, dams removed in 2026"}
# the order a barrier's status is taken in when its layers disagree: field surveys first, inventories last
TRUST = ["TAKEN OUT", "USFS", "WDFW", "ODFW", "BLM OR", "CDFW", "MT FWP", "TU NC", "MD DNR", "SARP", "PA DEP", "MA DER", "MassDOT", "MA SXP", "NCDOT"] + [
    x for x in dict.fromkeys(r[0] for r in REGISTER.values())]
REGISTERS = {r[0] for r in REGISTER.values()} | {"TAKEN OUT"}
KNOWN = {"complete", "partial", "barrier", "passable", "removed", "breached"}
GONE = {"removed", "breached"}                       # these block nothing
SURVEYS = {"USFS", "WDFW", "ODFW", "BLM OR", "CDFW", "MT FWP", "TU NC"}   # fish passage surveys; the other layers are inventories

# Every word the sources use for how fish pass, and what we make of it: never more than the source says (2026-12-29; until
# then a pattern took any "barrier" for a complete one: "Barrier - unknown severity", "Indeterminate", "Likely"). A word not
# listed here reads "unknown", with a NOTE. None: no barrier's record (left off)
_SEVERITY = {"complete barrier": "complete", "complete": "complete", "severe barrier": "complete", "significant barrier": "partial",
             "moderate barrier": "partial", "minor barrier": "partial", "partial": "partial", "insignificant barrier": "passable",
             "no barrier": "passable", "unknown": "unknown", "barrier - unknown severity": "barrier", "indeterminate barrier": "barrier",
             "likely barrier": "barrier", "no upstream habitat": "unknown"}      # (nothing about passing)
_OREGON = {"blocked": "complete", "partial": "partial", "passable": "passable", "unknown": "unknown",
           "unkanad": "unknown"}                     # "unknown passage, within the range of anadromy"
SAID = {
    "SARP": _SEVERITY,
    "SARP passability": {"complete barrier": "complete", "partial passability": "partial", "partial passability - salmonid": "partial",
                         "partial passability - non salmonid": "partial", "seasonably passable - salmonid": "partial",
                         "seasonably passable - non salmonid": "partial", "no barrier": "passable", "unknown": "unknown"},
    # the Forest Service: "passage is inadequate for the analysis species": a barrier, to that fish; how bad isn't said
    "USFS": {"adequate": "passable", "resembles natural": "passable", "inadequate": "barrier", "indeterminate": "unknown",
             "no upstream habitat": "unknown", "non-native mgt barrier": "barrier"},
    "ODFW": _OREGON, "BLM OR": _OREGON,
    # CDFW: temporal: "only a barrier at certain flows"; an off-stream pond is no barrier's record; a screen says nothing of passing
    "CDFW": {"total": "complete", "partial": "partial", "temporal": "partial", "temporal & partial": "partial",
             "temporal & total": "partial", "not a barrier": "passable", "remediated, fish response unconfirmed": "removed",
             "unassessed": "unknown", "unknown": "unknown", "unknown/diversion": "unknown", "screened": "unknown",
             "unscreened": "unknown", "structure may not still be in existence": "unknown", "offstream/unrated": None},
    "MT FWP": {"complete": "complete", "partial": "partial", "unknown": "unknown"},
    "MA DER": _SEVERITY,
    # Pennsylvania's dam codes (its data dictionary): breached (by permit, by waiver); not found; never built as far as
    # known: not built, application denied, returned, withdrawn or new, permit new; the others stand
    "PA DEP": {"b": "breached", "bp": "breached", "bw": "breached", "nf": "breached", "nb": None, "ad": None, "ra": None, "wa": None,
               "an": None, "pn": None, **dict.fromkeys("wb pb e nj cl la uc cc c".split(), "unknown")},
    # the registers: a dam that stands says nothing of passing; "reclaimed" and "drained" are kept in the note. "no dam": the
    # state looked, and there is none (merge() takes the inventories' point there off too)
    "CT DEEP": {"active in use": "unknown", "active in used": "unknown", "unknown": "unknown", "partially breached": "unknown", "breached": "breached",
                "removed": "removed", "no dam - dug or natural pond": "no dam", "no dam - dug out pond": "no dam"},
    "NC DEQ": {**dict.fromkeys(("impounding", "dry detention", "pending", "reclaimed", "drained"), "unknown"), "breached": "breached", "failed": "breached",
               "proposed": None},
    "ID WR": {**dict.fromkeys(("regulated", "non regulated", "pending", "reclaimed", "ag or deq exempt"), "unknown"), "breached": "breached", "never built": None},
    "VT ANR": {**dict.fromkeys(("in service", "not in use", "drained", "breached (partial)"), "unknown"), "breached": "breached", "removed": "removed"},
}
_new = {}


def said(src, word):
    """The status of one of the source's words (SAID); "unknown" for none, and for a new word, which is noted."""
    w = _s(str(word) if word is not None else "").lower()
    if w in ("", "nan", "none", "na", "n/a"):
        return "unknown"
    if w not in SAID[src]:
        _new[(src, w)] = _new.get((src, w), 0) + 1
    return SAID[src].get(w, "unknown")


def on(key, states):
    return key not in STATES or bool(set(STATES[key]) & set(states))


def boxcache(path, days, fetch, what, bbox, fields=()):
    """fetch() -> JSON, kept at path for `days` with the box it was fetched for (02f_known_falls.py's cached() format);
    a failed fetch uses the copy (a NOTE), or None with a NOTE when there is none. A copy without one of `fields` (the
    layer is asked for more than when it was kept) is fetched again."""
    key = [round(v, 5) for v in bbox]
    old = None
    if os.path.exists(path):
        with open(path) as f:
            old = json.load(f)
        feats = (old["data"] or {}).get("features") or []
        whole = not feats or set(fields) <= set(feats[0].get("properties") or {})
        if whole and old.get("bbox") == key and not old.get("query") and time.time() - os.path.getmtime(path) < days * 86400:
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
        nonlocal url
        if url.endswith("/*"):
            js = netfetch.get(url[:-2], headers=netfetch.UA, timeout=120, params=dict(f="json")).json()
            url = f"{url[:-1]}{js['layers'][0]['id']}"
        g = esri(url, bbox, fields, where=where, pause=PAUSE)
        return json.loads(g.to_json()) if len(g) else {"type": "FeatureCollection", "features": []}
    js = boxcache(f"{shared}/barriers_{key}.json", 30, fetch, key, bbox, fields.split(","))
    if not js or not js.get("features"):
        return gpd.GeoDataFrame({c: [] for c in fields.split(",")}, geometry=[], crs=4326)
    g = gpd.GeoDataFrame.from_features(js["features"], crs=4326)
    for c in fields.split(","):
        if c not in g:
            g[c] = None
    return g[g.geometry.notna() & ~g.geometry.is_empty & (g.geometry.geom_type == "Point")]


_s, _num = agencyfalls._s, agencyfalls._num


def kind_of(t, default="crossing"):
    t = _s(str(t or "")).lower()
    for k, pat in (("ford", r"\bford"), ("fall", r"water ?fall|falls"), ("cascade", r"cascade|chute|gradient|velocity"),
                   ("natural barrier", r"natural|non-structural|bedrock|log ?jam|debris"),
                   ("dam", r"dam\b|dams|reservoir|lowhead|low-head"), ("diversion", r"divers|ditch|pump|siphon|screen"),
                   ("fishway", r"fishway|fish ladder|ladder"), ("weir", r"weir|sill"),
                   ("tide gate", r"tide"), ("culvert", r"culvert|pipe"), ("bridge", r"bridge"),
                   ("buried stream", r"buried"), ("crossing", r"crossing|road")):
        if re.search(pat, t):
            return k
    return default


NATURAL = {"fall", "cascade", "natural barrier"}


# a name that only says what it is, or a survey's number ("culvert", "Unnamed dam", "14N28 Road Crossing"), is none
KIND_WORDS = re.compile(r"(?i)^(un-?named|unknown|no name|road|stream|small|private|existing|abandoned|barrier|dam|culverts?|crossing|bridge|ford|diversion|falls?|waterfall|"
                        r"weir|pond|lake|structure|site|\S*\d\S*|[\s,.:;()/-])+$")
TRIB = re.compile(r"(?i)\btrib(utary)?\b|^unt\b|^ut\b|^unnamed t$")      # ("unnamed" alone only says no name was written down)


def _row(src, kind, st, name, stream, h_ft, year, note, url, g, ref, estimated=False, da=None, nid=None):
    yr = None
    m = re.search(r"(?:19|20)\d\d", str(year or ""))
    if m:
        yr = int(m.group())
    name, stream = _s(name), _s(stream)
    return dict(src=src, fam="natural" if kind in NATURAL else "built", kind=kind, status=st, name=None if KIND_WORDS.match(name) else name or None,
                stream=re.sub(r"(?i)^(unnamed|unknown).*", "", stream) or None, water=stream or None, da_km2=da if da and da > 0 else None,
                nid=nid if re.fullmatch(r"[A-Z]{2}\w{3,6}", nid or "") else None, height_ft=h_ft if h_ft and h_ft > 0 else None,
                year=yr, note=note or None, url=url or None, lon=g.x, lat=g.y, ref=ref, estimated=bool(estimated))


def read_all(bbox, states, shared):
    """Every barrier layer the area's states call for: a DataFrame of _row()s and {layer: rows}."""
    rows, n = [], {}
    _new.clear()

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

    # the surveyor's own word where it says less than the inventory's "Complete barrier", or that the crossing was fixed
    g = layer("sarp_survey", bbox, shared)
    survey = {_s(i): (_s(w), _num(v)) for i, w, v in zip(g.SARPUniqueID, g.Potential_Project, g.SARP_Score)}
    n["sarp_survey"] = len(survey)

    def sarp(r):
        bt = _s(r.BarrierType)
        k = kind_of(bt + " " + _s(r.CrossingType), "crossing")
        if k == "bridge":
            k = "crossing"
        dam, sid = bt.lower().startswith("dam"), _s(r.SARPID)
        if not dam and _s(r.CrossingType).lower() == "no crossing" and said("SARP", r.BarrierSeverity) in ("passable", "unknown"):
            return None                                     # (the surveyors found no crossing there)
        word, score = survey.get(sid, ("", None))
        st = said("SARP passability", r.Passability) if dam else said("SARP", r.BarrierSeverity)
        if st == "barrier":                                 # how bad: the inventory's own word for passing, where it has one
            st = {"unknown": "barrier"}.get(said("SARP passability", r.Passability), said("SARP passability", r.Passability))
        if st == "complete" and not dam and _SEVERITY.get(word.lower()) == "partial":
            st = "partial"
        else:
            score = None
        broke = dam and re.search(r"(?i)breach|failed", _s(r.Condition))
        removed = _s(str(r.Removed)).lower() in ("yes", "true", "1") or word.lower().startswith("completed")
        st = "removed" if removed else "breached" if broke else st
        h = _num(r.Height)
        est = _s(str(r.Estimated)).lower() in ("yes", "true", "1")
        nm = _s(r.Name)
        nm = "" if re.match(r"(?i)^(surveyed road/stream crossing|estimated dam)", nm) else nm
        yr = r.YearRemoved if removed and _num(r.YearRemoved) else (r.YearSurveyed if _num(r.YearSurveyed) else None)
        note = "; ".join(filter(None, [
            f"{_s(r.CrossingType).lower()}" if _s(r.CrossingType) and "not applicable" not in _s(r.CrossingType).lower() else "",
            f"road: {_s(r.Road)}" if _s(r.Road) and _s(r.Road) != "None" else "",
            GUESS if est else "",
            f"surveyed: {word.lower()}, scored {score:.2f} of 1 for passing" if score is not None else "",
            f"fishway: {_s(r.PassageFacility).lower()}" if _s(r.PassageFacility) and "unknown" not in _s(r.PassageFacility).lower() else "",
            f"from {agencyfalls.sarp_label(_s(r.Source))}" if _s(r.Source) else ""]))
        return _row("SARP", k, st, nm, r.River, h, yr, note,
                    f"https://tool.aquaticbarriers.org/report/{'dams' if k == 'dam' else 'combined_barriers'}/{sid}" if sid else None,
                    r.geometry, f"sarp/{sid}", est, _num(r.TotDASqKm), _s(r.NIDID))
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
            run = h if h and agencyfalls.LENGTHS.search(_s(r.Source)) else None          # (how long a stretch of cascades is, no height)
            h = None if run else h
            rows.append(_row("SARP", kind_of(r.fall_type, "fall") if _s(r.fall_type) != "rapids" else "cascade",
                             said("SARP", r.BarrierSeverity), _s(r.name) or _s(r.gnis_name_), r.stream_nam, h, None,
                             f"waterfall, from {agencyfalls.sarp_label(_s(r.Source))}" + (f"; {agencyfalls.length_words(run)[0].lower()}{agencyfalls.length_words(run)[1:]}" if run else ""), None, r.geometry,
                             f"sarpfall/{r.SARPUniqueId}"))
        n["sarp_falls"] = len(rows) - k0

    def usfs(r):
        k = kind_of(r.passage_type, "crossing")
        if k == "bridge":
            k = "crossing"
        hm = _num(r.structure_height_measured_m)
        return _row("USFS", k, said("USFS", r.passability_assess), _s(r.passage_location_name), None,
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
            g["_st"] = [said("USFS", v) for v in g.passability_assess]
            g["_rk"] = g._st.map({"barrier": 0, "passable": 1}).fillna(2)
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
            # its own "Barrier?" field: 20 is no (7 of the 111 natural ones checked in the field, 5 of the 51 others)
            isbar = int(_num(r.FishPassageBarrierStatusCode) or 0)
            st = ("removed" if corr else "passable" if isbar == 20 else "barrier" if nat and isbar == 10 else "unknown" if nat else
                  {"0": "complete", "33": "partial", "67": "partial", "100": "passable"}.get(pct, "unknown") if what == "diversion" else what)
            note = "; ".join(filter(None, [what.replace("natural, ", "") if nat and "," in what else "", f"{pct}% passable" if pct else "",
                                           f"corrected {corr}" if corr else ""]))
            return _row("WDFW", "diversion" if what == "diversion" else k, st, None, r.StreamName, None, r.SurveyDate,
                        note, _s(r.FormLinkURL), r.geometry, f"wdfw/{r.SiteId}", estimated="not checked" in what)
        take(f"wdfw_{i}", wdfw)

    def ofpbds(src, F):
        def fn(r):
            typ = _s(getattr(r, F[1]))
            k = kind_of(typ, "crossing")
            if k == "bridge":
                return None
            rm = _s(getattr(r, F[6]))
            h = _num(getattr(r, F[4]))
            return _row(src, k, "removed" if rm else said(src, getattr(r, F[5])), getattr(r, F[2]), getattr(r, F[3]), h,
                        rm or getattr(r, F[7]), typ.lower(), None, r.geometry, f"{src.lower().replace(' ', '')}/{getattr(r, F[0])}")
        return fn
    take("odfw_all", ofpbds("ODFW", ("fpbFtrID", "fpbFtrTy", "fpbFtrNm", "fpbStrNm", "fpbHeight", "fpbFPasSta", "fpbRmvDt", "fpbStaEvDt")))
    take("blm_or_all", ofpbds("BLM OR", ("FPBFTRID", "FPBFTRTY", "FPBFTRNM", "FPBSTRNM", "FPBHEIGHT", "FPBFPASSTA", "FPBRMVDT", "FPBSTAEVDT")))

    def pad(r):
        k = kind_of(r.SiteType, "crossing")
        if k == "bridge":
            return None
        tr = _s(r.TrtStatus)
        st = "removed" if re.search(r"(?i)complete|treated|removed", tr) and not re.search(r"(?i)not|partial", tr) else said("CDFW", r.BarStatus)
        if st is None:
            return None
        return _row("CDFW", k, st, r.SiteName, r.StreamName, None, r.YrTreated if st == "removed" else r.SurveyDate,
                    "; ".join(filter(None, [_s(r.SiteType).lower(), f"treatment: {tr.lower()}" if tr else "", "may no longer be there" if "existence" in _s(r.BarStatus) else ""])), None,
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
    take("ma_der", lambda r: _row("MA DER", kind_of(r.Legend, "crossing"), said("MA DER", r.AquaticSco), None, None, None, None,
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
        return _row("MT FWP", k, said("MT FWP", r.BARRIERBLOCKAGEDESC), _s(r.GNIS_NAME) if re.search(r"(?i)fall|cascade", _s(r.GNIS_NAME)) else None,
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
    # the whole set is dams "no longer operational"; what each code says: SAID
    def padep(r):
        code = _s(r.STATUS_CODE).lower()
        st = said("PA DEP", code)
        return None if st is None else _row(
            "PA DEP", "dam", st, r.DAM_NAME, None, _num(r.HEIGHT), r.YEAR_COMPLETED,
            "historic dam" + (", not found by the state" if code == "nf" else ", breached" if st == "breached" else " (no longer operating)"),
            None, r.geometry, f"padep/{r.DAM_ID}")
    take("pa_breach", padep)

    for key, (src, _, _, F) in REGISTER.items():
        def register(r, src=src, F=F):
            v = {k: getattr(r, f, None) for k, f in F.items()}
            word = _s(v.get("status"))
            if src == "PA DCNR":                            # (the year it was removed or breached)
                st, yr, word = ("breached", word, "removed or breached") if _num(word) else ("unknown", None, "")
            else:
                st, yr = said(src, word) if word else "unknown", None
            if st is None:
                return None
            nm = _s(v["name"])
            nm = nm.title() if nm.isupper() else nm
            return _row(src, "dam", st, nm, _s(v.get("river")).title() or None, _num(v.get("height")), yr,
                        "in the state's dam register" + (f": {word.lower()}" if word and word.lower() not in ("active in use", "active in used", "unknown", "impounding", "in service") else ""),
                        None, r.geometry, f"{key}/{v['id']}", nid=_s(v.get("nid")).upper())
        take(key, register)
    if os.path.exists(REMOVED):
        w, s, e, nn = bbox
        r = pd.read_csv(REMOVED)
        r = r[r.state.isin(states) & r.lon.between(w, e) & r.lat.between(s, nn)]
        rows += [_row("TAKEN OUT", "dam", "removed", x.dam, x.stream, _num(x.height_ft), x.year, f"taken out in {x.year} ({x.source})",
                      x.url, shapely.Point(x.lon, x.lat), f"out/{x.url}") for x in r.itertuples()]
        n["removed"] = len(r)
    if _new:
        print("NOTE: words of the barrier inventories we don't know, read as not assessed: "
              + "; ".join(f"{a} {w!r} ({k})" for (a, w), k in sorted(_new.items())))
    return pd.DataFrame(rows), n


GUESS = "estimated from a pond outline (not seen)"
REG_NID, REG_NAME, REG_NEAR = 2000.0, 300.0, 100.0


def _words(name):
    return {w for w in re.sub(r"[^a-z0-9 ]", " ", str(name or "").lower()).split() if w not in ("dam", "lake", "pond", "the", "of", "and", "no", "nan", "none")}


def register_pairs(g, tree):
    """(a, b): the points of the states' registers and the other inventories' dams that are the same dam (merge())."""
    reg = np.flatnonzero(g.src.isin(REGISTERS).to_numpy())
    dams = ((g.kind == "dam") & ~g.src.isin(REGISTERS)).to_numpy()
    if not len(reg) or not dams.any():
        return np.array([], int), np.array([], int)
    geo, nid = g.geometry.values, g.nid.to_numpy(object)
    words = {}
    w = lambda i: words.setdefault(i, _words(g["name"].iat[i]))
    number = {}
    for j in np.flatnonzero(dams & g.nid.notna().to_numpy()):
        number.setdefault(nid[j], []).append(j)
    cand = [(0, 0, shapely.distance(geo[i], geo[j]), i, j) for i in reg if isinstance(nid[i], str) for j in number.get(nid[i], ())
            if shapely.distance(geo[i], geo[j]) <= REG_NID]
    ai, bj = tree.query(geo[reg], predicate="dwithin", distance=REG_NAME)
    for i, j in zip(reg[ai], bj):
        if dams[j]:
            m, dd = len(w(i) & w(j)), shapely.distance(geo[i], geo[j])
            if m and not {"upper", "lower"} <= (w(i) ^ w(j)):
                cand.append((1, -m, dd, i, j))
            elif dd <= REG_NEAR:
                cand.append((2, 0, dd, i, j))
    done, out = set(), []
    for *_, i, j in sorted(cand):
        if i not in done and (g.src.iat[i], j) not in done:
            done |= {i, (g.src.iat[i], j)}
            out.append((i, j))
    x = np.array(out, int).reshape(-1, 2)
    return x[:, 0], x[:, 1]


def bridges(bbox, shared, crs):
    """The public roads' bridges and long culverts over water (the National Bridge Inventory): feature (what it crosses),
    kind (bridge, culvert), year."""
    g = layer("nbi", bbox, shared)
    return gpd.GeoDataFrame(dict(feature=[_s(x).strip("'\" ").title() for x in g.FEATURES_DESC_006A],
                                 kind=["culvert" if str(t).split(".")[0].zfill(2) == "19" else "bridge" for t in g.STRUCTURE_TYPE_043B],
                                 year=pd.to_numeric(g.YEAR_BUILT_027, errors="coerce").to_numpy(float)), geometry=g.geometry.to_numpy(), crs=4326).to_crs(crs)


def merge(d, crs, dist=30.0):
    """One barrier per place and family: the points of several layers within `dist` m are one, its status from the most
    trusted layer that knows one (TRUST; the latest year first), its name, stream, height and year from any. "A barrier, how
    bad is not known" gives way to the next layer that says how bad; an inventory's word for passing gives way to another's
    that the dam is breached or removed. A state register's dam is the inventories' dam of its national number, else the
    one within REG_NAME m that shares most of its name, else the nearest dam within REG_NEAR m (their points lie on the
    pond, the crest or the road: 90 % of the registers' dams have one within 100 m, 94 % of them of the same name); each
    dam of theirs takes one, and stays where the inventory has it."""
    if not len(d):
        return gpd.GeoDataFrame(d.assign(geometry=[]), crs=crs)
    g = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.lon, d.lat), crs=4326).to_crs(crs).reset_index(drop=True)
    tree = shapely.STRtree(g.geometry.values)
    a, b = tree.query(g.geometry.values, predicate="dwithin", distance=dist)
    keep = (a < b) & (g.fam.values[a] == g.fam.values[b]) & (g.src.values[a] != g.src.values[b])
    pairs = register_pairs(g, tree)
    parent = np.arange(len(g))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i, j in zip(np.r_[a[keep], pairs[0]], np.r_[b[keep], pairs[1]]):
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[rj] = ri
    g["cl"] = [find(i) for i in range(len(g))]
    g["_t"] = g.src.map({s: i for i, s in enumerate(TRUST)}).fillna(len(TRUST))
    # (a barrier nobody checked in the field, how bad not known, speaks after every layer that knows: Shipherd Falls, which the
    # national inventory calls no barrier)
    g["_k"] = np.where(~g.status.isin(KNOWN), 2, np.where(g.status.eq("barrier") & g.estimated.astype(bool), 1, 0))
    out = []
    for _, c in g.sort_values(["_k", "_t", "year"], ascending=[True, True, False]).groupby("cl", sort=False):
        top = c.iloc[0]
        gone, bad = c[c.status.isin(GONE)], c[c.status.isin(["complete", "partial"])]
        if len(gone) and top.src not in SURVEYS:
            top = gone.iloc[0]
        elif top.status == "barrier" and len(bad):
            top = bad.iloc[0]
        if (c.status == "no dam").any() and top.src not in SURVEYS and top.status in ("unknown", "no dam"):
            continue
        srcs = list(dict.fromkeys(c.src))
        at = c[~c.src.isin(REGISTERS)]
        seen = not c.estimated.all()                        # (another source knows the dam: no longer a guess from its pond)
        notes = [n.replace(GUESS, "").strip("; ") if seen else n for n in c.note if isinstance(n, str)]
        first = lambda col: next((v for v in c[col] if isinstance(v, str) and v), None)
        h, da = c.height_ft.dropna(), c.da_km2.dropna()
        out.append(dict(fam=top.fam, kind=top.kind if top.kind != "crossing" else next(
                            (k for k in c.kind if k != "crossing"), "crossing"), status=top.status,
                        name=first("name"), stream=first("stream"), height_ft=float(h.iloc[0]) if len(h) else None,
                        year=top.year if pd.notna(top.year) else (c.year.dropna().max() if c.year.notna().any() else None),
                        src=" · ".join(srcs), note=" | ".join(dict.fromkeys(n for n in notes if n))[:400] or None,
                        url=first("url"), estimated=bool(c.estimated.all()), ref=top.ref, n_src=len(srcs),
                        water=first("water"), da_km2=da.iloc[0] if len(da) else None,
                        geometry=at.geometry.iloc[0] if top.src in REGISTERS and len(at) else top.geometry))
    return gpd.GeoDataFrame(out, crs=crs) if out else gpd.GeoDataFrame(d.iloc[:0].assign(geometry=[]), crs=crs)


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
    return down, shapely.length(s.geometry.values), downstream_first(down)


def joins(s, down, tol=1.0):
    """network()'s down with the creeks that end on the side of another reach, not at its start (the small creeks added from
    the national lines: 3,850 of Central Vermont's), flowing into it: (down, at), at the place on it (0 its start, 1 its end)."""
    down, at = down.copy(), np.zeros(len(down))
    geo = s.geometry.values
    ends = np.flatnonzero(down < 0)
    ei, sj = shapely.STRtree(geo).query(shapely.get_point(geo[ends], -1), predicate="dwithin", distance=tol)
    for i, j in zip(ends[ei], sj):
        t = shapely.line_locate_point(geo[j], shapely.get_point(geo[i], -1), normalized=True)
        k = j
        while k != i and down[k] >= 0:
            k = down[k]
        if k != i and down[i] < 0 and t < 1:
            down[i], at[i] = j, t
    return down, at


def downstream_first(down):
    """The reaches in an order in which each one comes after the one it flows into (loops, if any, are cut where they close)."""
    order, state = [], np.zeros(len(down), np.int8)
    for i0 in range(len(down)):
        path, i = [], i0
        while i >= 0 and state[i] == 0:
            state[i] = 1
            path.append(i)
            i = down[i]
        order.extend(reversed(path))
        for j in path:
            state[j] = 2
    return order
