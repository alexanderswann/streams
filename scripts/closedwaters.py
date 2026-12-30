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
1,000 ft).

Stocking there: a state doesn't stock where nobody may go. A list that names a creek and no place on it (South Carolina's: "North Saluda
River") is read on all of the creek, its closed part too; there it is not said and counts for nothing (stocked_by_state, no_stocking, hidden). A
state's own line or site inside closed land is another matter: one of the two is wrong, so it stays, with a NOTE in the build's log and a
failed check (audit/scripts/closed_land.py)."""
import glob, gzip, json, os, re
import geopandas as gpd, numpy as np, pandas as pd, shapely

TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "closed_waters.geojson")
FT, EDGE_FT, WAY_FT, GAP_M = 0.3048, 40, 500, 2
PADUS_SRC = "PAD-US 4.1 (USGS), which lists this land as closed to the public"
PADUS_URL = "https://www.usgs.gov/programs/gap-analysis-project/science/pad-us-data-overview"
NEAR_M, OWN_SHARE, SITE_M, CREEK_M = 30, 0.25, 300, 3000      # (stocked.py: how a stocked line, and a site, mark a creek's reaches)
# the programmes whose lists name a water and no place on it, for the files written before 2026-12-29, which have no column that says so
NAMED_ONLY = {"SC", "VT", "ID", "OR", "WA", "CA:plan"}
CAUGHT = "stocking (fish"       # stocked trout caught in a survey (troutdata._survey_kinds): a find, no stocking list
PUBLIC_ROAD = re.compile(r"(motorway|trunk|primary|secondary|tertiary)(_link)?$")


def _table(crs, table=None, land=False):
    """The owners' own rules: [(row, outline in crs, how far inside it a thing must lie, m)]. A row with land_only (closed land with open
    corridors along its creeks, which no open map draws) is for the land's card alone (land=True, 11c_land.py), which has the day too."""
    if table is None:
        with open(TABLE, encoding="utf-8") as f:
            table = json.load(f)["features"]
    out = []
    for f in table:
        p = f["properties"]
        if p.get("land_only") and not land:
            continue
        g = shapely.make_valid(gpd.GeoSeries([shapely.geometry.shape(f["geometry"])], crs=4326).to_crs(crs).iloc[0])
        out.append((dict(place=p["place"], t=f"Closed to the public: {p['words']}", s=p["src"], u=p["url"], **(dict(d=p.get("read", "")) if land else {})), g,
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


def padus(folder):
    """PAD-US as this map's land layer read it: the features of 11c_land.py's newest kept copy in `folder` (in the map's CRS), or None."""
    kept = []
    for p in glob.glob(f"{folder}/land-*.json.gz"):
        with gzip.open(p, "rt") as f:
            m = re.match(r'\{"fetched": "([^"]+)", "what": "PAD-US land",', f.read(200))
        if m:
            kept.append((m[1], p))
    if not kept:
        return None
    with gzip.open(max(kept)[1], "rt") as f:
        return json.load(f)["data"]


def holdings(crs, folder):
    """The closed military and watershed land of the kept PAD-US."""
    feats = padus(folder)
    if feats is None:
        return None
    rows = [(t, shapely.geometry.shape(f["geometry"])) for f in feats if f.get("geometry") and (t := listed_as(f["properties"]))]
    return gpd.GeoDataFrame({"t": [t for t, _ in rows]}, geometry=[g for _, g in rows], crs=crs)


def areas(crs, folder=None, table=None, land=False):
    """Every closed area of the map: [(row {place, t, s, u}, outline, edge m)], the owners' own rules first (a holding PAD-US lists too
    says what its owner says)."""
    out = _table(crs, table, land)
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
        shut = (roads["access"].isin(["private", "no"]) if "access" in roads else False) | (roads["cls"].eq("bike") if "cls" in roads else False)      # (02e_access.py: closed to cars)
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


# ---- stocking on closed land ----
def says_where(rec):
    """Which stocked waters (11_context.py's stocked_waters) say where on the creek: the state's own line, or the point of its site."""
    pt = rec.geom_type.eq("Point").to_numpy()
    some = rec["somewhere"].fillna(False).astype(bool) if "somewhere" in rec else rec["prog"].isin(NAMED_ONLY)
    return pt | ~some.to_numpy(bool)


def _core(places):
    """The closed land as a thing must lie in it to count as inside: every outline, less its edge."""
    return shapely.union_all([g.buffer(-edge) for _, g, edge in places])


def _key(name):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\(.*?\)", "", name).lower()) if isinstance(name, str) else ""


def stocked_by_state(geoms, names, water, places):
    """For closed reaches (or drops): does a state's own line or site say that they are stocked? (mask, [what to print of each such record]).
    A line, along a quarter of the reach, of its name or where it has none; a site, on its creek within CREEK_M or within SITE_M of it."""
    geoms, keys = np.asarray(geoms, dtype=object), np.array([_key(n) for n in names], dtype=object)
    own, said = np.zeros(len(geoms), bool), []
    if water is None or not len(water) or not places or not len(geoms):
        return own, said
    rec, core = water[says_where(water)], _core(places)
    for r in rec[rec.intersects(core)].itertuples():
        same = keys == _key(r.Name)
        if r.geometry.geom_type == "Point":
            d = shapely.distance(geoms, r.geometry)
            hit = (d <= SITE_M) | same & (d <= CREEK_M)
        else:
            zone, long_ = r.geometry.buffer(NEAR_M), shapely.length(geoms)
            share = np.where(long_ > 0, shapely.length(shapely.intersection(geoms, zone)) / np.maximum(long_, 1e-9), shapely.intersects(geoms, zone))
            hit = (share >= OWN_SHARE) & (same | (keys == ""))
            if not hit.any():
                continue                    # (a line that ends at the closed land, or a neighbour's beside it)
        own |= hit
        said.append(f"{r.Name} ({r.prog}{', a site' if r.geometry.geom_type == 'Point' else ', its line'}): {str(r.note)[:100]}")
    return own, said


def listing(ev):
    """Which trout records are a stocking list's or report's (not stocked trout caught in a survey: that is a find)."""
    kind = ev.kind.astype(str)
    return kind.str.contains("stocking", case=False) & ~kind.str.startswith(CAUGHT)


def hidden(ev, water, places, kept):
    """The stocking records of the evidence layer that lie on closed land and know their creek by its name alone (a list's record stands at
    several points along the creek): not to be shown there. Not a lake's, nor a survey's catch, nor one beside a reach that keeps its
    stocking (kept: their geometries)."""
    out = np.zeros(len(ev), bool)
    if not places or not len(ev):
        return out
    at = (listing(ev) & ~ev.lake.astype(bool)).to_numpy(bool) & ev.intersects(_core(places)).to_numpy()
    if not at.any():
        return out
    if "somewhere" in ev:
        some = ev["somewhere"].fillna(False).astype(bool).to_numpy()
    else:                       # (an older file: by whether a line or site that says where stands there)
        own = water[says_where(water)].geometry.values if water is not None and len(water) else []
        some = ~shapely.dwithin(ev.geometry.values, shapely.union_all(own), 2 * NEAR_M) if len(own) else np.ones(len(ev), bool)
    by = shapely.dwithin(ev.geometry.values, shapely.union_all(np.asarray(kept, dtype=object)), 2 * NEAR_M) if len(kept) else out
    return at & some & ~by


def no_stocking(d, at, labels):
    """d (reaches or drops) without a word of stocking on its rows `at` (a mask): the stocked score's columns, the stocking year, and of
    the trout records' words those that are a stocking's (labels: the evidence layer's)."""
    for c in d.columns:
        if (c.startswith("stock_") or c == "trout_stocked") and at.any():
            d[c] = d[c].astype(object).where(~at, None) if d[c].dtype.kind not in "fiu" else d[c].where(~at)
    if "trout_ev" in d and at.any():
        labels = {x for x in labels if isinstance(x, str) and x}
        its = lambda x: x.startswith("stocked until ") or x in labels or any(x.startswith(l_ + ";") for l_ in labels)     # ("...; somewhere on this creek")
        d["trout_ev"] = pd.Series([v if not a or not isinstance(v, str) else " · ".join(x for x in v.split(" · ") if not its(x)) or None
                                   for v, a in zip(d["trout_ev"], at)], index=d.index, dtype=object)
    return d
