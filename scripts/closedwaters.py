"""Waters closed to entry: nobody may go there, whatever the fishing rules. Read at the map step, so nothing earlier runs again.

Two kinds, and the words say which:
  the owner's own rule   data/closed_waters.geojson: an outline, what the card says of it, whose rule it is and its address. "Closed to
                         the public: Portland's drinking water, no entry without a permit"
  only listed            PAD-US's own codes on this map (11c_land.py's last good copy): land recorded as closed (Pub_Access XA) that is
                         the military's (designation MIL, or managed by the Defense Department) or a city's or town's watershed (a local
                         government's own land, designation WPA). "Listed as closed to the public: ..., military land. Don't go in
                         without permission." Other land recorded as closed (a park, a land trust's, private land under an easement)
                         keeps the note it has: its codes are less sure, and private land is closed everywhere
Used by 06_map.py for the creeks (reaches) and the drops, falls and finds on them, by maplakes.py for the lakes, and through
stream_reaches_ranked.csv by 12_profiles.py for the creeks' list.

A reach counts only where all of it lies inside, so none is called closed along a road or trail at the edge: at least EDGE_FT inside a
surveyed outline (how well a 1:24,000 map places a line), or the row's own edge_ft inside one traced from a printed map (Bull Run:
1,000 ft)."""
import glob, gzip, json, os, re
import geopandas as gpd, numpy as np, pandas as pd, shapely

TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "closed_waters.geojson")
FT, EDGE_FT, WAY_FT, GAP_M = 0.3048, 40, 500, 2
PADUS_SRC = "PAD-US 4.1 (USGS), which lists this land as closed to the public"
PADUS_URL = "https://www.usgs.gov/programs/gap-analysis-project/science/pad-us-data-overview"
PUBLIC_ROAD = re.compile(r"(motorway|trunk|primary|secondary|tertiary)(_link)?$")


def _table(crs, table=None):
    """The owners' own rules: [(row, outline in crs, how far inside it a thing must lie, m)]."""
    if table is None:
        with open(TABLE, encoding="utf-8") as f:
            table = json.load(f)["features"]
    out = []
    for f in table:
        p = f["properties"]
        g = shapely.make_valid(gpd.GeoSeries([shapely.geometry.shape(f["geometry"])], crs=4326).to_crs(crs).iloc[0])
        out.append((dict(place=p["place"], t=f"Closed to the public: {p['words']}", s=p["src"], u=p["url"]), g,
                    p.get("edge_ft", EDGE_FT) * FT))
    return out


def _town(owner, unit):
    """The town whose watershed it is, from the owner's name ("CITY OF GREENVILLE") or the land's own ("Town of Bryson City Watershed")."""
    for v in (owner, re.sub(r"(?i)\s+watershed$", "", unit)):
        m = re.match(r"(?i)(?:city|town|village|borough|township) of (.+)$", v)
        if m:
            return m[1].title() if m[1].isupper() else m[1]
    return ""


def listed_as(r):
    """The card's sentence for one PAD-US holding (a dict of its fields) where its codes say military or a town's watershed, closed; else None."""
    v = {k: re.sub(r"\s+", " ", r.get(k) if isinstance(r.get(k), str) else "").strip()
         for k in ("Pub_Access", "FeatClass", "Des_Tp", "Mang_Name", "Own_Type", "Loc_Own", "Unit_Nm")}
    if v["Pub_Access"] != "XA" or v["FeatClass"] == "Easement":
        return None
    if v["Des_Tp"] == "MIL" or v["Mang_Name"] == "DOD":
        name = re.sub(r"^National Guard (Training Site )?(?=\S)", "", v["Unit_Nm"])
        return f"Listed as closed to the public: {name + ', ' if name else ''}military land. Don't go in without permission."
    if v["Des_Tp"] == "WPA" and v["Own_Type"] == "LOC":
        town, name = _town(v["Loc_Own"], v["Unit_Nm"]), re.sub(r"(?i)\s+watershed$", "", v["Unit_Nm"])
        whose = f"{town}'s watershed land" if town else "a town's watershed land"      # (not "drinking water": Bryson City drew its water here until the 1980s)
        return f"Listed as closed to the public: {'' if not name or town and town.lower() in name.lower() else name + ', '}{whose}. Check before you go."
    return None


def holdings(crs, folder):
    """PAD-US as this map's land layer read it (11c_land.py's newest kept copy in `folder`), the closed military and watershed land of it."""
    kept = []
    for p in glob.glob(f"{folder}/land-*.json.gz"):
        with gzip.open(p, "rt") as f:
            m = re.match(r'\{"fetched": "([^"]+)", "what": "PAD-US land",', f.read(200))
        if m:
            kept.append((m[1], p))
    if not kept:
        return None
    with gzip.open(max(kept)[1], "rt") as f:
        feats = json.load(f)["data"]
    rows = [(t, shapely.geometry.shape(f["geometry"])) for f in feats if f.get("geometry") and (t := listed_as(f["properties"]))]
    return gpd.GeoDataFrame({"t": [t for t, _ in rows]}, geometry=[g for _, g in rows], crs=crs)


def areas(crs, folder=None, table=None):
    """Every closed area of the map: [(row {place, t, s, u}, outline, edge m)], the owners' own rules first (a holding PAD-US lists too
    says what its owner says)."""
    out = _table(crs, table)
    h = holdings(crs, folder) if folder else None
    if folder and h is None:
        print("NOTE no kept copy of PAD-US's land (11c_land.py): only the closed waters of data/closed_waters.geojson are marked")
    if h is not None and len(h):
        for t, g in h.groupby("t").geometry:      # (one place in pieces, and the slivers between them, is one outline)
            out.append((dict(place="", t=t, s=PADUS_SRC, u=PADUS_URL),
                        shapely.union_all(shapely.make_valid(g.values)).buffer(GAP_M).buffer(-GAP_M), EDGE_FT * FT))
    return out


def inside(geoms, places):
    """The row that closes each geometry (all of it lies that far inside the outline), or None. geoms in the areas' CRS."""
    geoms = np.asarray(geoms, dtype=object)
    out = [None] * len(geoms)
    ok = ~(shapely.is_missing(geoms) | shapely.is_empty(geoms))
    if not ok.any():
        return out
    tree = shapely.STRtree(np.where(ok, geoms, None))
    for row, g, edge in places:
        core = g.buffer(-edge)
        for i in ([] if core.is_empty else tree.query(core, predicate="covers")):
            out[i] = out[i] or row
    return out


def ways(roads, trails, places):
    """The public ways that run through the closed areas: numbered and through roads (OpenStreetMap's tertiary and up, not private) and
    trails an agency or a trail club keeps. roads, trails: frames in the areas' CRS (or None)."""
    g = []
    if roads is not None and len(roads):
        shut = roads["access"].isin(["private", "no"]) if "access" in roads else False
        g.append(roads.geometry[roads.highway.fillna("").str.fullmatch(PUBLIC_ROAD) & ~shut])
    if trails is not None and len(trails):
        shut = trails["closed"].fillna(False).astype(bool) if "closed" in trails else False
        g.append(trails.geometry[(trails["official"].notna() if "official" in trails else True) & ~shut])
    if not g or not places:
        return np.array([], dtype=object)
    g = np.concatenate([x.values for x in g])
    allp = shapely.union_all([a for _, a, _ in places])
    return shapely.intersection(g[shapely.intersects(g, allp)], allp)


def parking_outside(geoms, parking, ways, places):
    """For closed reaches: does a public road or trail run by (within WAY_FT), and does the parking of their way in lie outside every
    closed area? Its card then still leads to that public place, though not beyond it."""
    if not len(ways) or not len(geoms):
        return np.zeros(len(geoms), bool)
    allp, w = shapely.union_all([a for _, a, _ in places]), shapely.union_all(ways)
    parking = np.asarray(parking, dtype=object)
    has = ~(shapely.is_missing(parking) | shapely.is_empty(parking))
    return has & ~shapely.intersects(parking, allp) & shapely.dwithin(np.asarray(geoms, dtype=object), w, WAY_FT * FT)

