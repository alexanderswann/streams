"""State geologic maps more detailed than the State Geologic Map Compilation (bedrock.py), read where a map lies in their
state: each is an ArcGIS layer of unit polygons with a name and a rock description, classed into bedrock.py's six classes
from the unit's own text (the rock words below), and laid over SGMC's polygons (SGMC is cut away where one covers).
bedrock.polygons() calls apply(); the popup's "Bedrock" line and the "Drains" share then read the finer map.

  key              state  what                                                                         scale
  ct_terrane       CT     CT DEEP Bedrock Terrane (units, formations, rocks; 1,892 polygons)           1:125,000
  de_piedmont      DE     DGS Bedrock Geologic Map of the Delaware Piedmont (Schenck 2021)             1:36,000
  nj_carbonate     NJ     NJDEP Carbonate Regions (2023): the limestone and dolomite areas only        1:100,000

Read on 2026-12-10 (fields and a sample record each). Not read, with the reason: NC OneMap's geology MapServer answers
"Service not started" (the server's own error); the sources that are file downloads (FGDB or shapefile zips: PA, NY, VT,
VA, WV, TN, GA, MA, ID, WA, OR, CA and the others in the inventory) are read as each is downloaded and its fields listed:
the table below takes a `files` entry the same way (a zip, a layer, the unit and rock fields).
"""
import re

# unit text -> class: the first rock named in a unit's text decides it, a carbonate named after it makes it "mix"
_CARB = r"limestone|dolostone|dolomite|marble|carbonate|calcareous|marlstone|chalk"
_VOL = r"basalt|rhyolite|andesite|volcanic|tuff|lava|dacite|ignimbrite|pyroclastic|diabase|greenstone"
_XTL = r"granit|gneiss|schist|quartzite|diorite|gabbro|amphibolite|phyllite|migmatite|granodiorite|syenite|tonalite|slate|metamorphic|intrusive|serpentin|pegmatite"
_SED = r"sandstone|shale|siltstone|conglomerate|mudstone|argillite|claystone|greywacke|graywacke|arkose|coal|sedimentary|shaly"
_UNC = r"alluvium|gravel|sand\b|till\b|colluvium|glacial|loess|clay\b|silt\b|unconsolidated|terrace deposit|outwash|fill\b|peat|dune"
_WAT = r"^\s*(water|lake|ice)\b"

LAYERS = {
    "ct_terrane": dict(
        state="CT", what="CT DEEP Bedrock Terrane", scale="1:125,000", kind="rocks",
        url="https://services1.arcgis.com/FjPcSmEFuDYlIdKC/arcgis/rest/services/Bedrock_Terrane/FeatureServer/2",
        fields="UNIT,FORMATION,DEFINITION,LITHO1,LITHO2,LITHO3,LITHO4,LITHO5", name="FORMATION", id="UNIT",
        rocks=("LITHO1", "LITHO2", "LITHO3", "LITHO4", "LITHO5"), text=("DEFINITION",)),
    "de_piedmont": dict(
        state="DE", what="DGS Delaware Piedmont bedrock map (Schenck 2021)", scale="1:36,000", kind="rocks",
        url="https://enterprise.firstmap.delaware.gov/arcgis/rest/services/Geology/DGS_Geology/FeatureServer/2",
        fields="NAME,DESCRIPTION,SYMBOL", name="NAME", id="SYMBOL", rocks=(), text=("DESCRIPTION",)),   # the unit's name can hold a place ("White Clay Creek")
    "nj_carbonate": dict(
        state="NJ", what="NJDEP Carbonate Regions", scale="1:100,000", kind="carbonate",
        url="https://services1.arcgis.com/QWdNfRs7lkPq4g4Q/arcgis/rest/services/Carbonate_Regions/FeatureServer/5",
        fields="LITHOLOGY", name="LITHOLOGY", id="OBJECTID", rocks=(), text=("LITHOLOGY",)),
}
COVERAGE = {k: dict(what=v["what"], states=(v["state"],)) for k, v in LAYERS.items()}


def classify(texts):
    """A class key from a unit's rock words, in the order the unit lists them (first rock named decides)."""
    t = " ; ".join(str(x).lower() for x in texts if isinstance(x, str) and x.strip())
    if not t:
        return "xtl"
    if re.search(_WAT, t):
        return "wat"
    hits = {k: re.search(p, t) for k, p in (("carb", _CARB), ("vol", _VOL), ("xtl", _XTL), ("sed", _SED), ("unc", _UNC))}
    hits = {k: m.start() for k, m in hits.items() if m}
    if not hits:
        return "xtl"
    first = min(hits, key=hits.get)
    if first == "carb":
        return "carb"
    if "carb" in hits and first in ("sed", "xtl"):
        return "mix"
    return first


def _words(texts):
    """The rock words of a description, in order, without repeats (at most two): 'gneiss, amphibolite'."""
    t = " ".join(str(x).lower() for x in texts if isinstance(x, str))
    found = sorted((m.start(), m.group().rstrip(". ;,")) for m in re.finditer(
        "|".join(f"(?:{p})\\w*" for p in (_CARB, _VOL, _XTL, _SED)), t))
    out = []
    for _, w in found:
        if not any(w[:5] == o[:5] for o in out):            # gneiss / gneisses, gabbro / gabbroic: one
            out.append(w)
    return ", ".join(out[:2])


def _rocks(texts):
    seen = []
    for x in texts:
        if isinstance(x, str) and x.strip() and x.strip().lower() not in seen:
            seen.append(x.strip().lower())
    return ", ".join(seen[:3])


def read(key, bounds_ll):
    """The layer's polygons in the lon/lat box with cls, rocks, UNIT_NAME and UNIT_LINK (EPSG:4326), or None."""
    import geopandas as gpd
    from geomatch import esri
    c = LAYERS[key]
    g = esri(c["url"], bounds_ll, c["fields"])
    if not len(g):
        return None
    g = gpd.GeoDataFrame(g, crs=4326)
    rows = g.drop(columns="geometry").to_dict("records")
    if c["kind"] == "carbonate":
        cls = ["carb"] * len(g)
        rocks = [_rocks([r.get(c["name"])]) or "carbonate rock" for r in rows]
    else:
        cls = [classify([r.get(f) for f in c["rocks"]] or [r.get(f) for f in c["text"]]) for r in rows]
        rocks = [_rocks([r.get(f) for f in c["rocks"]]) if c["rocks"] else _words([r.get(f) for f in c["text"]]) for r in rows]
    return gpd.GeoDataFrame({"UNIT_LINK": [f"{key}:{r.get(c['id'])}" for r in rows],
                             "UNIT_NAME": [r.get(c["name"]) if c["kind"] != "carbonate" else "Carbonate Regions (NJDEP)" for r in rows],
                             "MAJOR1": None, "MAJOR2": None, "MAJOR3": None, "GENERALIZED_LITH": None,
                             "cls": cls, "rocks": rocks}, geometry=g.geometry.values, crs=4326)


def apply(g, bounds, crs, states):
    """g: bedrock.polygons()'s SGMC polygons (in crs) with cls and rocks; the finer maps of `states` laid over them. A
    'rocks' layer cuts SGMC away where it covers; a 'carbonate' layer paints its areas carbonate and leaves the rest of
    SGMC as it is."""
    import geopandas as gpd, pandas as pd, shapely
    wanted = [k for k, v in LAYERS.items() if v["state"] in states]
    if not wanted:
        return g
    bb = tuple(gpd.GeoSeries([shapely.box(*bounds)], crs=crs).to_crs(4326).total_bounds)
    for k in wanted:
        try:
            d = read(k, bb)
        except Exception as e:                      # a state service that is down leaves SGMC's map, not no map
            print(f"  geologic map unavailable: {k} ({str(e)[:80]})")
            continue
        if d is None:
            continue
        d = d.to_crs(crs)
        d["geometry"] = shapely.make_valid(d.geometry.values)
        cover = shapely.union_all(d.geometry.values)
        keep = g.copy()
        keep["geometry"] = shapely.make_valid(shapely.difference(keep.geometry.values, cover))
        keep = keep[~keep.geometry.is_empty]
        g = gpd.GeoDataFrame(pd.concat([keep, d], ignore_index=True), crs=crs)
        print(f"  geologic map {k}: {len(d):,} units laid over SGMC ({LAYERS[k]['what']}, {LAYERS[k]['scale']})")
    return g
