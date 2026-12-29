"""State geologic maps more detailed than the State Geologic Map Compilation (bedrock.py), read where a map lies in their
state: each is an ArcGIS layer of unit polygons with a name and a rock description, classed into bedrock.py's six classes
from the unit's own text (the rock words below), and laid over SGMC's polygons (SGMC is cut away where one covers).
bedrock.polygons() calls apply(); the popup's "Bedrock" line and the "Drains" share then read the finer map.

  key              state  what                                                                         scale
  ct_terrane       CT     CT DEEP Bedrock Terrane (units, formations, rocks; 1,892 polygons)           1:125,000
  de_piedmont      DE     DGS Bedrock Geologic Map of the Delaware Piedmont (Schenck 2021)             1:36,000
  nj_carbonate     NJ     NJDEP Carbonate Regions (2023): the limestone and dolomite areas only        1:100,000
  va_carbonate     VA     Virginia Energy's Carbonate Rock of Virginia (from its 2021 map): the state's  1:250,000
                          limestone in three classes (carbonate, mixed, minor), the whole state looked at
  tn_grsm          TN NC  USGS Open-File Report 2005-1225, the Great Smoky Mountains National Park     1:100,000
                          region: its units of limestone and of limestone with other rocks

Which maps are read is measured, not chosen by scale: a finer map goes in where its share of a watershed on limestone
fits the creeks' measured alkalinity better than SGMC's does, at creeks left out of the fit (2026-12-29,
docs/data-coverage-playbook.md "Geology"). Virginia's: 618 reaches of 283 creeks, the miss a quarter less (0.660 -> 0.491
on the log scale, 90 % interval of the difference -0.21 to -0.13, in both halves of the creeks), creeks of soft water
shown on limestone 152 -> 73, of hard water shown without 12 -> 6. The park region's: 30 reaches of 17 creeks, 0.603 ->
0.526 (-0.15 to -0.01), and at the park's 265 thermometers no better and no worse. Virginia's "minor" class counts as none (39 creeks on it
hold 0.7 mg/L, the median). SGMC's older Virginia map gave the ridges' Silurian and Devonian sandstones as mixed.
Measured and left out: Virginia's 1:24,000 karst strip along I-81 (174 reaches: no better than the class map, 0.342 ->
0.366), West Virginia's 2021 edition (the same 1968 map as SGMC's, no better at the weight it names: 0.468 for 0.468),
the map of units itself of Virginia 2021 (a third of its limestone units carry no rock name), and the state maps that
are SGMC's own source (Vermont, Pennsylvania's statewide map, Tennessee, Wyoming).

Read on 2026-12-10 (fields and a sample record each). Not read, with the reason: NC OneMap's geology MapServer answers
"Service not started" (the server's own error); the sources that are file downloads (FGDB or shapefile zips: PA, NY, VT,
VA, WV, TN, GA, MA, ID, WA, OR, CA and the others in the inventory) are read as each is downloaded and its fields listed:
the table below takes a `files` entry the same way (a zip, a layer, the unit and rock fields).
"""
import re
from shapely.geometry import box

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
    "va_carbonate": dict(
        state="VA", what="Virginia Energy Carbonate Rock of Virginia (2021)", scale="1:250,000", kind="classes",
        url="https://www.energy.virginia.gov/gis/rest/services/DGMR/CarbonateRock/MapServer/0",
        fields="OBJECTID,MapUnit", name="MapUnit", id="OBJECTID", rocks=(), text=(), whole=True,
        classes={"Carbonate": "carb", "Mixed carbonate and non-carbonate": "mix"}),
    "tn_grsm": dict(          # (the 2022 database of the same map, 10.5066/P966CGHN, is on a host closed to Claude)
        state=("TN", "NC"), what="USGS map of the Great Smoky Mountains National Park region (2005)", scale="1:100,000",
        kind="units", url="https://pubs.usgs.gov/of/2005/1225/Shapefiles.zip", file="Shapefiles/bedrock.shp", id="MAP_UNIT",
        # its explanation of map units (EMU.pdf): limestone, dolomite or marble; limestone beds among other rocks
        classes={**{u: "carb" for u in ("OCk", "Oj", "Olh", "Ocm", "Cml", "Crt", "Cs", "Css")},
                 **{u: "mix" for u in ("Cno", "Oc", "Oo", "Mgc", "Zwl", "Zsl")}}),
}
# a layer asked for whole (whole=True: a few hundred polygons for the state): one kept copy serves every box asked for
STATES_LL = (-125.0, 24.0, -66.0, 50.0)
def _states(k):
    s = LAYERS[k]["state"]
    return (s,) if isinstance(s, str) else tuple(s)


COVERAGE = {k: dict(what=v["what"], states=_states(k)) for k, v in LAYERS.items()}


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


def unit_file(key):
    """The map's file on disk (data/raw/_national/geomaps/<key>.zip), fetched once: a published report doesn't change."""
    import os
    import netfetch
    from config import NATIONAL
    p = f"{NATIONAL}/geomaps/{key}.zip"
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        netfetch.urlretrieve(LAYERS[key]["url"], p)
    return p


def read(key, bounds_ll):
    """The layer's polygons in the lon/lat box with cls, rocks, UNIT_NAME and UNIT_LINK (EPSG:4326), or None; a 'classes'
    or 'units' layer's with cls alone (carb, mix; a 'units' layer's other units None: the ground it covers)."""
    import geopandas as gpd
    from geomatch import esri
    c = LAYERS[key]
    if c["kind"] == "units":
        g = gpd.read_file(f"zip://{unit_file(key)}!{c['file']}").to_crs(4326)
        g = g[g.intersects(box(*bounds_ll))]
        return gpd.GeoDataFrame({"cls": g[c["id"]].map(c["classes"])}, geometry=g.geometry.values, crs=4326) if len(g) else None
    g = esri(c["url"], STATES_LL if c.get("whole") else bounds_ll, c["fields"])
    if not len(g):
        return None
    g = gpd.GeoDataFrame(g, crs=4326)
    if c["kind"] == "classes":
        known = set(g[c["name"]]) & set(c["classes"])
        if known != set(c["classes"]):           # renamed classes would read as "no limestone in the state"
            raise ValueError(f"{key}: classes {sorted(set(map(str, g[c['name']])))[:6]}, not {sorted(c['classes'])}")
        return gpd.GeoDataFrame({"cls": g[c["name"]].map(c["classes"])}, geometry=g.geometry.values, crs=4326).dropna(subset=["cls"])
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


def without_carbonate(r):
    """The class of an SGMC unit where the state's own limestone map shows none: its rocks other than limestone, in the
    unit's order, else by what SGMC calls the unit (a metamorphic one xtl, any other sed)."""
    rest = [x for x in (r.MAJOR1, r.MAJOR2, r.MAJOR3) if isinstance(x, str) and x and not re.search(_CARB, x.lower())]
    if rest and re.search(f"{_VOL}|{_XTL}|{_SED}", " ".join(rest).lower()):
        return classify(rest)
    return "xtl" if (r.GENERALIZED_LITH or "").startswith("Metamorphic") else "sed"


def lay_classes(g, d, name, state=None):
    """g with the limestone classes of d (cls carb or mix) in place of SGMC's own on the ground d speaks for: the units
    of `state` (their UNIT_LINK starts with its letters), or, without one, the ground d's polygons cover (cls None: no
    limestone there). The part of each unit under a class takes it, and a unit SGMC has as limestone or mixed where d
    shows none loses it (without_carbonate). The units keep their names and rocks; one that names no limestone under a
    class is named after the map (`name`)."""
    import geopandas as gpd, pandas as pd, shapely
    if state:
        own = g.UNIT_LINK.fillna("").astype(str).str.startswith(state) & g.cls.ne("wat")
        s, rest = g[own].copy(), g[~own]
        s["geometry"] = shapely.make_valid(s.geometry.values)
    else:
        ground = shapely.union_all(d.geometry.values)
        own = g.intersects(ground) & g.cls.ne("wat")
        s, cut, rest = g[own].copy(), g[own].copy(), g[~own]
        valid = shapely.make_valid(s.geometry.values)
        s["geometry"] = shapely.make_valid(shapely.intersection(valid, ground))
        cut["geometry"] = shapely.make_valid(shapely.difference(valid, ground))
        rest = pd.concat([rest, cut])
    if not len(s):
        return g
    parts, taken = [], shapely.Polygon()
    for k in ("carb", "mix"):
        a = shapely.difference(shapely.union_all(d.geometry.values[(d.cls == k).to_numpy()]), taken)
        taken = shapely.union(taken, a)
        p = s[shapely.intersects(s.geometry.values, a)].copy()
        p["geometry"] = shapely.make_valid(shapely.intersection(p.geometry.values, a))
        new = ~p.cls.isin(["carb", "mix"])
        p.loc[new, "UNIT_NAME"], p.loc[new, "rocks"] = name, "limestone, dolostone"
        parts.append(p.assign(cls=k))
    s["geometry"] = shapely.make_valid(shapely.difference(s.geometry.values, taken))
    lost = s.cls.isin(["carb", "mix"])
    if lost.any():
        s.loc[lost, "cls"] = [without_carbonate(r) for r in s[lost].itertuples()]
    out = pd.concat([rest, s, *parts], ignore_index=True)
    out = gpd.GeoDataFrame(out, geometry="geometry", crs=g.crs).explode(index_parts=False, ignore_index=True)
    return out[out.geom_type.eq("Polygon") & ~out.geometry.is_empty].reset_index(drop=True)


def apply(g, bounds, crs, states):
    """g: bedrock.polygons()'s SGMC polygons (in crs) with cls and rocks; the finer maps of `states` laid over them. A
    'rocks' layer cuts SGMC away where it covers; a 'carbonate' layer paints its areas carbonate and leaves the rest of
    SGMC as it is; a 'classes' layer says where the whole state's limestone is and isn't, a 'units' layer where that of
    the ground it covers is and isn't (lay_classes)."""
    import geopandas as gpd, pandas as pd, shapely
    wanted = [k for k in LAYERS if set(_states(k)) & set(states)]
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
        if LAYERS[k]["kind"] in ("classes", "units"):
            g = lay_classes(g, d, LAYERS[k]["what"], LAYERS[k]["state"] if LAYERS[k]["kind"] == "classes" else None)
            print(f"  geologic map {k}: {d.cls.notna().sum():,} areas in place of SGMC's limestone ({LAYERS[k]['what']}, "
                  f"{LAYERS[k]['scale']})")
            continue
        cover = shapely.union_all(d.geometry.values)
        keep = g.copy()
        keep["geometry"] = shapely.make_valid(shapely.difference(keep.geometry.values, cover))
        keep = keep[~keep.geometry.is_empty]
        g = gpd.GeoDataFrame(pd.concat([keep, d], ignore_index=True), crs=crs)
        print(f"  geologic map {k}: {len(d):,} units laid over SGMC ({LAYERS[k]['what']}, {LAYERS[k]['scale']})")
    return g
