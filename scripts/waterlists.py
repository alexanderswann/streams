"""The waters a state lists as impaired, and for what: the "Water quality" line of a reach's card (chemistry.py; words only, no
score reads them). 2026-12-29.

Each state's own newest list where it is served openly and says more than EPA's copy of it (STATES), else EPA's copy
(ATTAINS). Compared on 2026-12-29: California lists 104 waters for heat where EPA's copy of the same cycle has 90,
Washington 1,673 where it has 1,505 of an older list; Oregon's 2026 list is newer than EPA's 2024 and names the creek
where a whole drainage's small creeks are one unit; Pennsylvania, Vermont and North Carolina say which way a pH is off,
and which metal. A state whose server doesn't answer, and of which there is no earlier copy, keeps EPA's, with a NOTE.

lines(bounds): the listed units in a box: geometry (EPSG:4326), state, unit (the state's number for it), name, codes
(what it is listed for, joined with ","), group (the unit is several creeks: see GROUP).

Codes: temp, do (low oxygen), acid (pH too low), high (pH too high), ph (a pH out of its limits, not said which way), a
metal's own name or metals, silt, life (the insects or fish found are poorer than the state's standard and the cause isn't known: Virginia's
and West Virginia's benthic listings, 2,039 lines on lexington_va; 2026-12-30). Mercury is left out: it is listed for eating the fish, from the air, nearly everywhere.
"""
import json, re
import numpy as np, pandas as pd, geopandas as gpd

EPA = "https://services.arcgis.com/cJ9YHowT8TU7DUyn/arcgis/rest/services/ATTAINS_Assessment/FeatureServer/1"
EPA_CAUSES = {"temperature": "temp", "oxygen_depletion": "do", "ph_acidity_caustic_conditions": "ph",
              "metals_other_than_mercury": "metals", "sediment": "silt", "cause_unknown_impaired_biota": "life"}
METALS = ("aluminum", "arsenic", "cadmium", "chromium", "copper", "iron", "lead", "manganese", "nickel", "selenium",
          "silver", "zinc")
_OR = "https://services.arcgis.com/uUvqNMGPm7axC2dD/arcgis/rest/services/IR_2026_SF/FeatureServer"

# Units that are several creeks, by the state's own number for them (or, UNIT_NAME, by the unit's own name): the listing
# says one of them fails, not which. Oregon's watershed units (every small creek of a drainage), Idaho's first- and
# second-order units, New Jersey's and Maryland's subwatersheds, Tennessee's "miscellaneous tributaries". Until
# 2026-12-29 this was guessed from the lines' free ends, which called Onemile Run (Virginia) and the Little Sandy River
# (Oregon), each listed by itself, a group
GROUP = {"OR": r"^OR_WS_", "ID": r"_02$", "NJ": r"^NJ\d{14}", "MD": r"^MD-?\d{8,12}$", "TN": r"_\d*999$"}
UNIT_NAME = r"\b(HU|HA|HSA)\b|\b(misc\w*|minor|unnamed) trib|^trib\w* (to|of)\b|\btribs$|\btributaries$"

# state: its list's layers, each: url, where, unit and name fields, cause (the fields that name the cause), source (a field
# that tells which way a pH is off), out (causes since taken off), group (True or False where the layer itself says so),
# epa (EPA's lines of the units so numbered are read too: California draws one of the Ventura River's two channels, EPA
# both), shape (False: the layer has no lines of its own, only EPA's)
STATES = {
    "CA": [dict(url="https://gispublic.waterboards.ca.gov/portalserver/rest/services/Hosted/Final_2026_Rivers_and_Streams/FeatureServer/0",
                where="listingstatus='Listed'", unit="wbid", name="wbname", cause=("pastcyclelistings", "newpollutantslisted"),
                out="newpollutantsdelisted", order="objectid", epa="CAR%")],
    "OR": [dict(url=f"{_OR}/11", where="final_AU_cat LIKE '4%' OR final_AU_cat LIKE '5%'", unit="AU_ID", name="AU_Name",
                cause=("Char_Name",)),
           # the creeks of a watershed unit that have readings of their own, by name
           dict(url=f"{_OR}/12", where="final_GNIS_cat LIKE '4%' OR final_GNIS_cat LIKE '5%'", unit="AU_GNIS",
                name="AU_GNIS_Name", cause=("Char_Name",), group=False),
           dict(url=f"{_OR}/13", where="final_AU_cat LIKE '4%' OR final_AU_cat LIKE '5%'", unit="AU_ID", name="AU_Name",
                cause=("Char_Name",), group=True, epa="OR_WS_%", shape=False)],
    "WA": [dict(url="https://services.arcgis.com/6lCKYNJLvwTXqrmp/arcgis/rest/services/WQ/FeatureServer/5",
                where="CategoryCode IN ('5','4A','4B','4C') AND MediumName='Water' AND "
                      "AssessmentUnitTypeCode IN ('River/Streams','Large Rivers')",
                unit="AssessmentUnitNumber", name="ListingWaterbodyName", cause=("ParameterName",))],
    "VT": [dict(url="https://anrmaps.vermont.gov/arcgis/rest/services/Open_Data/OPENDATA_ANR_WATER_SP_NOCACHE_v2/MapServer/178",
                where="Part IN ('A','B','D')", unit="ASSESSMENT_UNIT_ID", name="Name", cause=("Pollutant",), page=1000)],
    "NC": [dict(url="https://services2.arcgis.com/kCu40SDxsCGcuUWO/arcgis/rest/services/NC_2022_Integrated_Report_Full_Resolution/FeatureServer/1",
                where="IR_CATEGORY LIKE '4%' OR IR_CATEGORY LIKE '5%'", unit="AU_Number", name="AU_Name", cause=("PARAMETER",),
                order="OBJECTID_1")],
    "PA": [dict(url="https://gis.dep.pa.gov/depgisprd/rest/services/BureauOfCleanWater/IR_2026_DATA/FeatureServer/1",
                where="ASSESSMENT_DECISION='Impaired' AND (IMPAIRMENT_CAUSE IN ('PH','PH, LOW','PH, HIGH','METALS','ALUMINUM',"
                      "'CADMIUM','COPPER','IRON','LEAD','MANGANESE','ZINC','SILTATION','THERMAL MODIFICATIONS','TEMPERATURE',"
                      "'DISSOLVED OXYGEN'))",
                unit="ATTAINS_ID", name="STREAM_NAME", cause=("IMPAIRMENT_CAUSE",), source="IMPAIRMENT_SOURCE", page=5000)],
}
# Tennessee's lines carry no causes; its table of causes says which way a pH is off, for EPA's lines of the same units
WAY = {"TN": dict(url="https://services5.arcgis.com/bPacKTm9cauMXVfn/arcgis/rest/services/Water_Quality_Assessment_2026/FeatureServer/8",
                  where="SOURCE_TYPE_NAME LIKE 'PH,%'", unit="ASSESSMENT_UNIT_ID", cause="SOURCE_TYPE_NAME")}

_ACID_SOURCE = re.compile(r"(?i)mine drainage|\bcoal\b|atmospheric")
_LIMIT = re.compile(r"\((\d+(?:\.\d+)?)")


def codes(cause, source=""):
    """The codes of one cause in a state's words ("Temperature, water", "PH, HIGH", "pH (6 su, AL, FW)": a criterion of 6
    is the lower limit; source: "ACID MINE DRAINAGE")."""
    t, out = " ".join(str(cause).lower().split()), set()
    if re.search(r"\btemperature\b|\bthermal\b", t):
        out.add("temp")
    if re.search(r"dissolved oxygen|oxygen, dissolved|oxygen depletion", t):
        out.add("do")
    if re.search(r"(^|[ ,/;])ph\b", t):
        lim = _LIMIT.search(t)
        out.add("high" if "high" in t or (lim and float(lim[1]) >= 7) else
                "acid" if "low" in t or lim or _ACID_SOURCE.search(str(source)) else "ph")
    if not re.search(r"bioassay|toxic|contaminat|tissue|in sediment", t):
        out |= {m for m in METALS if re.search(rf"\b{m}\b", t)}
        if re.search(r"\bmetals\b", t):
            out.add("metals")
        if re.search(r"silt|sedimentation|\bsediments?\b", t):
            out.add("silt")
    if re.search(r"impaired biota|\bbenth(?:ic|os)\b|macroinvertebrate|\bbiological\b|\bbioassessment|\bfish community\b", t):
        out.add("life")
    return out


def _causes(p, src):
    """The codes of one row p (its fields) of a state's layer."""
    items = lambda f: [x.strip(" ,") for x in re.split(r"\(\d+\)", str(p.get(f) or "")) if x.strip(" ,")] \
        if src.get("out") else [str(p.get(f) or "")]
    off = {x for x in items(src["out"])} if src.get("out") else set()
    return set().union(set(), *(codes(x, p.get(src.get("source", ""), "") or "") for f in src["cause"] for x in items(f)
                                if x not in off))


def tidy(c):
    """Codes with what another says better left out: "metals" beside a metal's name, "ph" beside its direction."""
    c = set(c)
    c -= {"metals"} if c & set(METALS) else set()
    return c - ({"ph"} if c & {"acid", "high"} else set())


def _page(url, where, fields, bounds=None, geometry=True, order="OBJECTID", size=2000):
    """Every feature of an ArcGIS layer in the box, as GeoJSON features."""
    import netfetch
    feats, off = [], 0
    box = {} if bounds is None else dict(geometry=",".join(map(str, bounds)), geometryType="esriGeometryEnvelope", inSR=4326)
    while True:
        js = netfetch.fetch("GET", f"{url}/query", tries=2, timeout=300, headers=netfetch.UA, params=dict(
            where=where, outFields=",".join(dict.fromkeys(fields)), outSR=4326, returnGeometry=str(geometry).lower(),
            geometryPrecision=5, f="geojson" if geometry else "json", resultOffset=off, resultRecordCount=size,
            orderByFields=order, **box)).json()
        if "error" in js:                       # (a server's error comes as a page of its own, with status 200)
            raise RuntimeError(f"{url.split('/services/')[-1]}: {js['error']}")
        got = js.get("features", [])
        feats += got if geometry else [dict(properties=f["attributes"], geometry=None) for f in got]
        if not netfetch.more(js, len(got), size):
            return netfetch.once(feats) if geometry else feats
        off += len(got)


def _read(name, fetch, what, also=()):
    import netfetch
    return netfetch.fresh_copy(name, 30) or netfetch.last_good(name, fetch, what, also=also)


def epa(bounds, but=()):
    """EPA's listed lines in the box, but for the states `but`."""
    import netfetch
    skip = f" AND state NOT IN ({','.join(repr(s) for s in sorted(but))})" if but else ""
    fields = ["state", "assessmentunitidentifier", "assessmentunitname", *EPA_CAUSES]
    old = f"attains-causes-{netfetch.key(*[round(b, 4) for b in bounds], *sorted(but))}"          # (a copy of fewer causes serves only where EPA doesn't answer)
    feats = _read(f"attains-causes-{netfetch.key(*[round(b, 4) for b in bounds], *sorted(but), *EPA_CAUSES)}",
                  lambda: _page(EPA, "(" + " OR ".join(f"{c}='Cause'" for c in EPA_CAUSES) + ")" + skip, fields, bounds),
                  "ATTAINS impaired waters", also=(old,))
    return [dict(state=p["state"], unit=str(p["assessmentunitidentifier"]), name=str(p["assessmentunitname"] or ""), group=None,
                 codes={k for c, k in EPA_CAUSES.items() if p.get(c) == "Cause"}, geometry=f["geometry"])
            for f in feats for p in [f["properties"]] if f.get("geometry")]


def of_state(state, bounds):
    """A state's own listed lines in the box."""
    import netfetch
    out = []
    for i, src in enumerate(STATES[state]):
        fields = [src["unit"], src["name"], *src["cause"], *([src["out"]] if src.get("out") else []),
                  *([src["source"]] if src.get("source") else [])]
        lay = "-".join(src["url"].split("/")[-3::2])                       # (the service and its layer: a new list is a new copy)
        own = src.get("shape", True)
        feats = _read(f"statelist-{state.lower()}-{lay}-{netfetch.key(*[round(b, 4) for b in bounds], src['where'])}",
                      lambda: _page(src["url"], src["where"], fields, bounds, geometry=own,
                                    order=src.get("order", "OBJECTID"), size=src.get("page", 2000)),
                      f"{state}'s list of impaired waters")
        geo = {}
        if src.get("epa") and feats:
            g = _read(f"attains-units-{state.lower()}-{i}-{netfetch.key(*[round(b, 4) for b in bounds])}",
                      lambda: _page(EPA, f"assessmentunitidentifier LIKE '{src['epa']}'", ["assessmentunitidentifier"], bounds),
                      f"ATTAINS's lines of {state}'s units")
            for f in g:
                geo.setdefault(f["properties"]["assessmentunitidentifier"], []).append(f["geometry"])
        for f in feats:
            p = f["properties"]
            c = _causes(p, src)
            for geom in (([f.get("geometry")] if own else []) + geo.get(p[src["unit"]], [])):
                if c and geom:
                    out.append(dict(state=state, unit=str(p[src["unit"]]), name=str(p[src["name"]] or ""), codes=c,
                                    group=src.get("group"), geometry=geom))
    return out


def lines(bounds, states):
    """The listed units in the box (W, S, E, N), of the map's states: see the module's docstring. None without any."""
    import netfetch
    rows, read = [], []
    for s in sorted(set(states) & set(STATES)):
        try:
            rows += of_state(s, bounds)
            read.append(s)
        except Exception as e:                  # noqa: BLE001 (its server is down and there is no earlier copy: EPA's stands)
            netfetch.note(f"{s}'s own list of impaired waters not read ({netfetch._short(e)}); EPA's copy of it stands")
    rows += epa(bounds, read)
    for s in sorted(set(states) & set(WAY)):
        w = WAY[s]
        try:
            t = _read(f"statelist-{s.lower()}-ph", lambda: _page(w["url"], w["where"], [w["unit"], w["cause"]], geometry=False),
                      f"{s}'s pH listings")
            way = {}
            for f in t:
                way.setdefault(f["properties"][w["unit"]], set()).update(codes(f["properties"][w["cause"]]))
            for r in rows:
                if r["state"] == s and "ph" in r["codes"]:
                    r["codes"] = r["codes"] | (way.get(r["unit"], set()) & {"acid", "high"})
        except Exception as e:                  # noqa: BLE001 (the direction then comes from readings, or isn't said)
            netfetch.note(f"which way {s}'s pH listings are off not read ({netfetch._short(e)})")
    if not rows:
        return None
    # one row for each line of a unit, with all it is listed for there
    keep = {}
    for r in rows:
        k = (r["state"], r["unit"], json.dumps(r["geometry"], sort_keys=True))
        if k in keep:
            keep[k]["codes"] = keep[k]["codes"] | r["codes"]
        else:
            keep[k] = dict(r, codes=set(r["codes"]))
    rows = list(keep.values())
    g = gpd.GeoDataFrame.from_features([dict(type="Feature", properties={}, geometry=r["geometry"]) for r in rows], crs=4326)
    g["state"], g["unit"], g["name"] = ([r[k] for r in rows] for k in ("state", "unit", "name"))
    g["codes"] = [",".join(sorted(tidy(r["codes"]))) for r in rows]
    g["group"] = [r["group"] if r["group"] is not None else is_group(r["state"], r["unit"], r["name"]) for r in rows]
    return g


def is_group(state, unit, name=""):
    """Whether a unit is several creeks, by the state's number for it or by its own name."""
    return bool(re.search(GROUP[state], unit) if state in GROUP else False) or bool(re.search(UNIT_NAME, name))
