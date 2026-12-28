"""Waterfalls from the agencies' barrier and waterfall inventories, for 02f_known_falls.py (part B of the one data
upgrade, gap #8 of the agency inventory; 2026-12-10). Each reader returns 02f's source rows (add()'s fields) for the
area's lon/lat box; each layer is read once per box, a page a second, through geomatch.esri (netfetch: a dated last good
copy offline). Which ones an area reads comes from the states it reaches into, so a new area needs no list.

  SARP      National Aquatic Barrier Inventory waterfalls (SARP / USFWS, aquaticbarriers.org): ~33,000 falls merged
            from 78 sources. Its copies of sources 02f reads itself (OpenStreetMap, NHD, CDFW's PAD where it is read,
            ODFW's inventory where it is read) are left out: those come straight from their source. The rest keep
            their own source in the row's src ("SARP:<source>"), so two of them can still merge as one fall
            (USGS's and WDFW's points of one fall) while two of one source never do (02f's rule).
  ODFW      Oregon Fish Passage Barrier Data Standard inventory: natural falls and cascades with names and heights
            (ft); removed features left out.
  BLM OR    BLM Oregon/Washington fish passage barriers: their falls and cascades (same standard, BLM's own surveys).
  TU/SARP   Nantahala lidar drops (Trout Unlimited and SARP): drops of 15 ft or more on 3rd-order and larger streams
            modelled on lidar, each looked at on imagery; only those with a waterfall visible are kept. Their height
            is lidar's drop, written "lidar drop about N ft" (never a fall's height, 06_map.py's rule).
  TNL       Tennessee Landforms (Tennessee Tech's tnlandforms.com): waterfalls with height (ft). CC BY-NC-SA 4.0: the
            maps are non-commercial academic use (the user's rule, as Vermont's CC BY-SA access data); credited with
            the licence named (credits.py).
  USFS      Forest Service Aquatic Organism Passage surveys (EDW): the natural features among them (waterfall,
            cascade, chute), with the surveyed height.
  ADF&G     (Alaska) the Anadromous Waters Catalog's barriers (scn_barrier, in the catalog's geodatabase that
            troutdata.awc_gdb() keeps): the natural ones (falls, cascades, gradient and bedrock barriers; dams, culverts
            and berms left out), unnamed (the catalog names the creek, kept in the note) and with the catalog's comment.
            Its HEIGHT_FT is in metres on some recent rows (2026: "3m drop" with HEIGHT_FT 3), so a comment that gives
            one height wins over the field, and a comment with two or more heights ("10ft. falls, 15ft. falls") gives
            none.
A height the source measured goes into the note as "N ft high", which 06_map.py's listed_height() reads.
"""
import json, re
import numpy as np, pandas as pd, geopandas as gpd
import netfetch
from geomatch import esri

FT = 3.28084
PAUSE = 1.0
URL = {
    "sarp": "https://services.arcgis.com/QVENGdaPbd4LUkLV/arcgis/rest/services/SARP_Waterfall_Database_01212020/FeatureServer/0",
    "odfw": "https://nrimp.dfw.state.or.us/arcgis/rest/services/FPB/OregonFishPassageBarriers/FeatureServer/1",
    "blm_or": "https://services1.arcgis.com/KbxwQRRfWyEYLgp4/arcgis/rest/services/BLM_OR_Fish_Passage_Barriers_Point_Hub/FeatureServer/0",
    "nantahala": "https://services.arcgis.com/QVENGdaPbd4LUkLV/arcgis/rest/services/LiDAR_Nantahala_MaxDrop15plus_3rdOrderPlus/FeatureServer/0",
    "tnl": "https://services8.arcgis.com/qJpn8feEWHB40aWm/arcgis/rest/services/TNL_Public/FeatureServer/0",
    "usfs_aop": "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_AquaticOrganismPassage_01/MapServer/1",
}
# which states each reader is for (the national ones: every area)
STATES = {"odfw": ("OR",), "blm_or": ("OR", "WA"), "nantahala": ("NC",), "tnl": ("TN",), "adfg": ("AK",)}
LABEL = {"SARP": "National Aquatic Barrier Inventory (SARP/USFWS)", "ODFW": "ODFW fish passage barrier inventory",
         "BLM OR": "BLM Oregon fish passage barriers", "TU/SARP": "Trout Unlimited & SARP lidar waterfalls (Nantahala)",
         "TNL": "Tennessee Landforms (CC BY-NC-SA 4.0)", "USFS": "USFS aquatic organism passage surveys",
         "ADF&G": "ADF&G Anadromous Waters Catalog barrier"}


def _s(v):
    return v.strip() if isinstance(v, str) and v.strip() and v.strip().lower() not in ("none", "null", "unknown", "n/a") else ""


def _num(v):
    try:
        f = float(v)
        return f if np.isfinite(f) and f > 0 else None
    except (TypeError, ValueError):
        return None


def _hi(ft):
    """The note's height phrase for a measured height in feet (06_map.py reads "N ft high")."""
    return f"{ft:.0f} ft high" if ft and ft >= 1 else ""


def _kind(name, typ, kind_from_name):
    t = _s(typ).lower()
    return kind_from_name(name or "", "cascade" if re.search(r"cascade|chute|gradient|rapid", t) else "waterfall")


FIELDS = {
    "sarp": "SARPUniqueId,name,stream_nam,gnis_name_,fall_type,max_drop,total_drop,Source,BarrierSeverity,Link,surveyed",
    "odfw": "fpbFtrID,fpbFtrTy,fpbFtrNm,fpbStrNm,fpbHeight,fpbFPasSta,fpbRmvDt,fpbLocAccu,fpbLocMd",
    "blm_or": "FPBFTRID,FPBFTRTY,FPBFTRNM,FPBSTRNM,FPBHEIGHT,FPBFPASSTA,FPBRMVDT,FPBLOCACCU,FPBLOCMD",
    "nantahala": "OBJECTID,resultstbl_maxdrop,resultstbl_sumdrop,Waterfall_Visible,Duplicate",
    "tnl": "id,name,alt_name,type,height,visible",
    "usfs_aop": "passage_sample_cn,passage_type,passage_location_name,structure_height_measured_m,jump_height_calc_m,"
                "passability_assess,passage_survey_year",
}
# the server-side filter: only the natural features (the Forest Service's and Oregon's layers are mostly culverts)
WHERE = {"odfw": "fpbFtrTy IN ('Falls','CascadeGradientVelocity')",
         "blm_or": "FPBFTRTY IN ('Waterfall','Cascades')",
         "usfs_aop": "passage_type IN ('Waterfall','Cascade','Chute')",
         "tnl": "type = 'Waterfall'"}
# SARP's sources that 02f reads itself, by the start of their Source (lower case): always, and where 02f reads the
# source directly (a key of config SOURCES, or a reader here an area's states turn on)
SARP_DIRECT = ("openstreetmap", "nhd waterfalls", "gnis", "usfs national surveys")
SARP_DIRECT_IF = {"cdfw_pad": ("calfish",), "odfw": ("odfw",)}
# never read from SARP's copy: Great Smoky Mountains NP's 2021 barrier points are the park's fish-barrier set its own
# service marks "Internal NPS Only" (02f reads only the park's unrestricted waterfalls layer, grsm_falls)
SARP_WITHHELD = ("great smoky mountain",)


def sarp_source(src):
    """One name per source for SARP's Source values: its yearly copies (WDFW Dec152023, WDFW July28 2025; 2010 NCWRC
    field observations...) and the two versions of USGS's are one source, so 02f merges their points of one fall."""
    t = re.sub(r"\(.*?\)|https?://\S+", "", src.lower())
    if t.startswith("usgs waterfalls"):
        return "USGS waterfalls"
    t = re.sub(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\d*\b|\d+", "", t)
    return re.sub(r"\s+", " ", t).strip(" ,;-") or "unknown"


def sarp_label(src):
    """A SARP source as the notes name it: short, without its dates or a citation's tail."""
    t = re.sub(r"\s*\(https?://.*?\)|,? *https?://\S+", "", src).strip()
    t = re.split(r" Linked to | in the Conterminous", t)[0]
    t = re.sub(r"[<>]", "", t)                                  # "<wncwaterfalls.info> & <ncwaterfalls.com>"
    t = t.replace("wncwaterfalls.info", "the former WNC waterfalls guide")   # (its address leads to a gambling site now)
    t = re.sub(r"\s*[-,]?\s*\b(19|20)\d{6}\b", "", t).strip()      # "World Waterfall Database - 20160415"
    t = re.sub(r"(?i)\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s*\d{1,2},?\s*(19|20)\d\d\b", "", t)   # "WDFW Dec152023"
    return t if len(t) <= 60 else t[:57].rstrip() + "..."


def getter(bbox, cached, shared):
    """get(key) -> the layer's features in the box as a GeoDataFrame (EPSG:4326), through 02f's cached() (a copy kept
    30 days per box) and geomatch.esri (a page a second; netfetch's last good copy when offline)."""
    def get(key):
        def fetch():
            g = esri(URL[key], bbox, FIELDS[key], where=WHERE.get(key, "1=1"), pause=PAUSE)
            return json.loads(g.to_json()) if len(g) else {"type": "FeatureCollection", "features": []}
        js = cached(f"{shared}/agency_{key}.json", 30, fetch, LABEL[KEYLAB[key]])
        if not js or not js.get("features"):
            return gpd.GeoDataFrame({c: [] for c in FIELDS[key].split(",")}, geometry=[], crs=4326)
        g = gpd.GeoDataFrame.from_features(js["features"], crs=4326)
        for c in FIELDS[key].split(","):
            if c not in g:
                g[c] = None
        return g
    return get


KEYLAB = {"sarp": "SARP", "odfw": "ODFW", "blm_or": "BLM OR", "nantahala": "TU/SARP", "tnl": "TNL", "usfs_aop": "USFS"}


def on(key, states):
    return key not in STATES or bool(set(STATES[key]) & set(states))


def sarp(get, kind_from_name, skip_sources):
    """skip_sources: lower-cased prefixes of SARP's Source values 02f reads itself."""
    g = get("sarp")
    rows, skipped = [], 0
    for r in g.itertuples():
        src = _s(r.Source) or "unknown"
        if any(src.lower().startswith(p) for p in skip_sources):
            skipped += 1
            continue
        nm = _s(r.name) or _s(r.gnis_name_)
        creek = _s(r.stream_nam)
        h = _num(r.max_drop) or _num(r.total_drop)
        sev = _s(r.BarrierSeverity)
        note = " ".join(filter(None, [_hi(h) + ("," if h else ""),
                                      f"(National Aquatic Barrier Inventory, from {sarp_label(src)}" + (f"; on {creek}" if creek and creek.lower() not in nm.lower() else "")
                                      + (f"; barrier to fish: {sev.lower()}" if sev else "") + ")"]))
        surveyed = str(r.surveyed or "").lower() in ("yes", "1", "true") or "survey" in src.lower() or "helene" in src.lower()
        rows.append(dict(name=nm or None, alt=[], kind=_kind(nm, r.fall_type, kind_from_name), src=f"SARP:{sarp_source(src)}",
                         precise=surveyed, rank=2 if surveyed else 4, nrank=4, note=note.replace(" ,", ","),
                         url=_s(r.Link) or None, lon=r.geometry.x, lat=r.geometry.y, ref=f"sarp/{r.SARPUniqueId}",
                         onstream=True))
    return rows, skipped


def _ofpbds(g, src, F, kind_from_name):
    """Falls and cascades of an Oregon Fish Passage Barrier Data Standard layer (F: its field names, by role)."""
    rows = []
    for r in g.itertuples():
        typ = _s(getattr(r, F["type"]))
        if not re.search(r"fall|cascade", typ, re.I) or _s(getattr(r, F["removed"])):
            continue
        nm, creek = _s(getattr(r, F["name"])), _s(getattr(r, F["stream"]))
        if nm and creek and creek.lower() not in nm.lower() and not re.search(r"fall|cascade", nm, re.I):
            nm = f"{nm}, {creek}"
        h = _num(getattr(r, F["height"]))
        pas = _s(getattr(r, F["passage"]))
        acc = _s(getattr(r, F["acc"]))
        exact = bool(re.match(r"\s*(<|0|[1-9]\b|1[0-5]\b)", acc)) or "gps" in _s(getattr(r, F["method"])).lower()
        note = " ".join(filter(None, [_hi(h) + ("," if h else ""), f"({LABEL[src]}" + (f"; passage: {pas.lower()}" if pas else "") + ")"]))
        rows.append(dict(name=nm or None, alt=[], kind=_kind(nm, typ, kind_from_name), src=src, precise=exact,
                         rank=2 if exact else 4, nrank=3, note=note, url=None, lon=r.geometry.x, lat=r.geometry.y,
                         ref=f"{src.lower().replace(' ', '')}/{getattr(r, F['id'])}", onstream=True))
    return rows


def odfw(get, kind_from_name):
    g = get("odfw")
    return _ofpbds(g, "ODFW", dict(id="fpbFtrID", type="fpbFtrTy", name="fpbFtrNm", stream="fpbStrNm", height="fpbHeight",
                                   passage="fpbFPasSta", removed="fpbRmvDt", acc="fpbLocAccu", method="fpbLocMd"), kind_from_name)


def blm_or(get, kind_from_name):
    g = get("blm_or")
    return _ofpbds(g, "BLM OR", dict(id="FPBFTRID", type="FPBFTRTY", name="FPBFTRNM", stream="FPBSTRNM", height="FPBHEIGHT",
                                     passage="FPBFPASSTA", removed="FPBRMVDT", acc="FPBLOCACCU", method="FPBLOCMD"), kind_from_name)


def nantahala(get, kind_from_name):
    g = get("nantahala")
    rows = []
    for r in g.itertuples():
        # review codes (the layer's domain): Waterfall_Visible 1 Yes, 2 nothing, 3 unsure (canopy), 4 dam, 5 road
        # crossing, 6 duplicate; Duplicate 1 Yes. The service gives the codes; the names are taken too
        if str(r.Waterfall_Visible).split(".")[0] not in ("1", "Yes") or str(r.Duplicate).split(".")[0] in ("1", "Yes"):
            continue
        h = _num(r.resultstbl_maxdrop)
        rows.append(dict(name=None, alt=[], kind="waterfall", src="TU/SARP", precise=True, rank=3, nrank=5,
                         note=f"Waterfall seen on imagery at a lidar drop{f' of about {h:.0f} ft' if h else ''} "
                              f"({LABEL['TU/SARP']})", url=None, lon=r.geometry.x, lat=r.geometry.y,
                         ref=f"tusarp/{r.OBJECTID}", onstream=False))
    return rows


def tnl(get, kind_from_name):
    g = get("tnl")
    rows = []
    for r in g.itertuples():
        # visible: Public or Private (a record its author keeps out of the public view): only the public ones
        if not re.search(r"water ?fall|cascade", _s(r.type), re.I) or _s(str(r.visible)).lower() == "private":
            continue
        nm = _s(r.name)
        h = _num(r.height)
        rows.append(dict(name=nm or None, alt=[a.strip() for a in _s(r.alt_name).split(";") if a.strip()],
                         kind=_kind(nm, r.type, kind_from_name), src="TNL", precise=False, rank=4, nrank=3,
                         note=" ".join(filter(None, [_hi(h) + ("," if h else ""), f"({LABEL['TNL']})"])), url=None,
                         lon=r.geometry.x, lat=r.geometry.y, ref=f"tnl/{r.id}", onstream=False))
    return rows


def usfs_aop(get, kind_from_name):
    g = get("usfs_aop")
    rows = []
    for r in g.itertuples():
        typ = _s(r.passage_type)
        if not re.search(r"waterfall|cascade|chute|natural", typ, re.I):
            continue
        nm = _s(r.passage_location_name)
        nm = nm if re.search(r"fall|cascade|chute", nm, re.I) else ""
        hm = _num(r.structure_height_measured_m) or _num(r.jump_height_calc_m)
        pas = _s(r.passability_assess)
        yr = _s(str(r.passage_survey_year or "")).split(".")[0]
        note = " ".join(filter(None, [_hi(hm * FT if hm else None) + ("," if hm else ""),
                                      f"({LABEL['USFS']}: {typ.lower()}" + (f", {yr}" if yr[:2] in ("19", "20") else "")
                                      + (f"; passage: {pas.lower()}" if pas else "") + ")"]))
        rows.append(dict(name=nm or None, alt=[], kind=_kind(nm, typ, kind_from_name), src="USFS", precise=True, rank=2,
                         nrank=4, note=note, url=None, lon=r.geometry.x, lat=r.geometry.y,
                         ref=f"usfs/{r.passage_sample_cn}", onstream=False))
    return rows


_NATURAL = re.compile(r"fall|cascade|gradient|bedrock|velocity|chute|step", re.I)
_BUILT = re.compile(r"\bdam\b|culvert|berm|weir|flood control", re.I)
# a height: "25 ft.", "4 meter", "2-2.5m"; not a length ("200 ft above the railroad", "3m drop in <1m")
_HT = re.compile(r"(?<![<\d.])(\d+(?:\.\d+)?)\s*(?:-\s*\d+(?:\.\d+)?\s*)?(ft\b|ft\.|foot|feet|'|m\b|meters?|metres?)"
                 r"(?!\s*(?:above|below|up|down|from|away))", re.I)


def _adfg_height(comment, field):
    """Feet: the one height a comment gives (m converted), none when it gives two or more or a range, else the field."""
    hs = [(m.group(0), float(m.group(1)), m.group(2).lower()) for m in _HT.finditer(comment)]
    if len(hs) == 1 and "-" not in hs[0][0]:
        v, u = hs[0][1], hs[0][2]
        return v * FT if u.startswith("m") else v
    return None if hs else _num(field)


def adfg_barriers(bbox):
    """ADF&G's natural barriers in the box (see the module's note)."""
    import pyogrio, shapely
    import troutdata
    try:
        gdb = troutdata.awc_gdb()
    except Exception as e:                       # noqa: BLE001  the catalog's host down and never downloaded: no rows, said so
        if isinstance(e, netfetch.NetworkDown) and not netfetch.source_out(e):
            raise                                # the network itself dropped: the step is run again (netretry.sh)
        netfetch.note(f"ADF&G's natural barriers not read ({netfetch.reason(e)}): none among the known falls this build")
        return []
    crs = pyogrio.read_info(gdb, layer="scn_barrier")["crs"]
    bb = tuple(gpd.GeoSeries([shapely.box(*bbox)], crs=4326).to_crs(crs).total_bounds)
    g = gpd.read_file(gdb, layer="scn_barrier", bbox=bb).to_crs(4326)
    rows = []
    for r in g.itertuples():
        typ, com = _s(r.BARRIER_TYPE), _s(r.COMMENTS)
        if _BUILT.search(f"{typ} {com}") or not _NATURAL.search(f"{typ} {com}"):
            continue
        if not (bbox[0] <= r.geometry.x <= bbox[2] and bbox[1] <= r.geometry.y <= bbox[3]):
            continue
        creek = _s(r.NAME).lstrip("*").strip()
        h = _adfg_height(com, r.HEIGHT_FT)
        yr = str(int(r.UPDATE_YEAR)) if _num(r.UPDATE_YEAR) else ""
        what = com if _NATURAL.search(com) else typ or com          # "location correction" says nothing of the barrier
        note = " ".join(filter(None, [_hi(h) + ("," if h else ""), f"({LABEL['ADF&G']}" + (f" on {creek}" if creek else "")
                                      + f": {what.rstrip('. ')}" + (f", {yr}" if yr else "") + ")"]))
        nm = creek if re.search(r"\bfalls?$", creek, re.I) else None      # "Johnson Bay falls"; else the creek's name
        rows.append(dict(name=nm, alt=[], kind="waterfall" if re.search(r"fall", f"{typ} {com}", re.I) else "cascade",
                         src="ADF&G", precise=False, rank=4, nrank=4, note=note, url=None, lon=r.geometry.x,
                         lat=r.geometry.y, ref=f"adfg/{_s(r.AWC_CODE) or round(r.geometry.x, 5)}", onstream=True))
    return rows


def all_rows(bbox, states, kind_from_name, read_directly, cached, shared):
    """Every agency reader the area's states call for: (rows, {source: count}, notes).
    read_directly: the config sources 02f reads itself (config SOURCES), whose copies in SARP's layer are left out."""
    rows, counts, notes = [], {}, []
    get = getter(bbox, cached, shared)
    direct = SARP_DIRECT + SARP_WITHHELD + tuple(p for k, ps in SARP_DIRECT_IF.items()
                                 if k in read_directly or (k in STATES and on(k, states)) for p in ps)
    got, skipped = sarp(get, kind_from_name, direct)
    rows += got
    counts["SARP"] = len(got)
    notes.append(f"SARP waterfalls: {skipped} copies of sources read directly left out")
    for key, fn in (("odfw", odfw), ("blm_or", blm_or), ("nantahala", nantahala), ("tnl", tnl), ("usfs_aop", usfs_aop)):
        if on(key, states):
            got = fn(get, kind_from_name)
            rows += got
            counts[key] = len(got)
    if on("adfg", states):
        got = adfg_barriers(bbox)
        for r in got:                            # a falls' own name has the last word on its kind
            r["kind"] = kind_from_name(r["name"] or "", r["kind"])
        rows += got
        counts["adfg"] = len(got)
    return rows, counts, notes
