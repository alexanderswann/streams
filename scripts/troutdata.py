"""Trout records from the state agencies outside California, in the two shapes 11_context.py already uses for CDFW's:

  evidence()  points: kind ("<agency> survey" / "<agency> stocking"), water, year, trout (found or not), lake, url,
              label. A survey or stocking record counts for the creek of that name near the point (11_context.py)
  waters()    polygons: Name, Designation. Designated or documented trout water; a reach inside one gets the trout
              term's x1.2 like a CDFW Wild Trout Water. Lines are buffered 25 m so both maps draw them the same way
Both also say wild_brook: a survey that found wild brook trout, or a water the source lists for wild brook trout (a
brook trout patch, Vermont's brook trout waters, a Virginia or Pennsylvania wild stream with brook trout, the Smokies
park's brook trout segments, a Wyoming stream with brook trout among its game fish). Stocking never is. scoring.py
sizes that water for brook trout (BROOK_SCALE)

California's trout records are read in 11_context.py (CDFW's surveys and plants); here only its provisional stocking
plan (cdfw_trout: the species each water is stocked with, _ca_plan; 2026-12-02).
stock_lists(): each state's full stocking list, placed or not, which audit/scripts/stocking_recall.py holds each map to.

Which sources an area has is in config.py (`sources`); all were checked against the live services on 2026-11-18:
  ct_trout   CT DEEP: fish community samples since RECORDS_SINCE (every species per sample, wild / stocked trout told
             apart: fish(); 2026-12-02), stocked streams (with
             the species its yearly stocking report gives each: 2026-12-02) and
             lakes (latest stocking date), fisheries management areas (Wild Trout / Trout Management Areas, trophy
             trout streams)
  vt_trout   Vermont Fish & Wildlife: brook trout waters (catchments with wild brook trout or mixed wild trout),
             the stocking search's current list (every stocked stretch, its towns, species and fish: placed on the
             water's NHD lines in its towns, _stretch; 2026-12-02), the 2021 stocking list where the search places
             nothing. Vermont's GIS has no survey layer with species per site (VT DEC's fish sites carry an IBI
             rating and a report link only), but VT Fish & Wildlife's survey records are public with their species:
             the "Fishes of Vermont" atlas (Vermont Center for Ecostudies, on GBIF, CC BY 4.0), not read by this
             adapter (corrected 2026-12-02; this said Vermont published no species per site)
  va_trout   Virginia DWR: cold water stream survey (wild trout streams, classes I-IV), stocked trout reaches and lakes
             with the species stocked (its wild trout reaches with no species or frequency are not stocked; 2026-12-02)
  ga_trout   Georgia DNR: designated trout streams, recently stocked streams, this year's standardized trout sampling
  wy_trout   Wyoming Game & Fish: fishing-guide streams with trout (blue / red / yellow / green ribbon classes and
             the game fish present), native cutthroat waters. Its "Clear (no trout present)" class is a
             classification, not a dated survey, so it is not used as a no-trout record
  id_trout   Idaho Fish & Game (checked 2026-11-19): its Yellowstone cutthroat trout streams (year-round use; the 2002
             and 2023 range-wide status assessments and its own IFWIS records), as StreamNet's regional fish
             distribution serves them; its stocking records (the Fishing Planner's API: water, counties, species, number
             and date since 1968), the last STOCK_YEARS years' trout placed on NHD's lines in their counties
             (_idfg_stocking; 2026-12-02). Idaho publishes no survey layer
  pa_trout   Pennsylvania Fish & Boat Commission (checked 2026-11-19): Class A wild trout streams (as DCNR's Conservation
             Explorer serves PFBC's layer), streams with natural trout reproduction, trout special-regulation areas
             (delayed harvest, catch-and-release, fly-fishing only), the newest year's stocked sections (fish per
             species) and stocked lakes. PFBC publishes no survey layer with species per site
  de_trout   Delaware DNREC (checked 2026-11-19): the designated trout streams of New Castle County, stocked each spring,
             and their fly-fishing-only sections
  nc_trout   North Carolina WRC (checked 2026-11-19): Public Mountain Trout Waters, streams and impoundments, by class
             (Hatchery Supported and Delayed Harvest, which NCWRC stocks; catch-and-release; named Wild Trout Waters;
             Mountain Heritage town reaches). Not the game lands' blanket "Wild Trout Waters unless otherwise noted",
             which is drawn on every creek there. No dated stocking or survey layer is published
  tn_trout   Tennessee WRA (checked 2026-11-19): its trout stocking sites (current program, no dates), its wadeable-stream
             electrofishing samples (every species per sample, 1994-2022: fish(); a sample with no trout is a no-trout
             record only where it took all fish, TARSPP "ALL": 2026-12-02) and the 2016 brook trout genetics collections
  grsm_trout Great Smoky Mountains National Park's trout distribution (species per stream segment; the park's
             "No Fish" code marks unsampled streams and is not used; "Internal NPS Only" segments are left out)
  ebci_trout the Eastern Band of Cherokee Indians' fishing zones: the Raven Fork trophy section and the Enterprise Waters
  ny_trout   New York DEC (checked 2026-11-19): its categorized trout stream reaches (Wild-Quality, Stocked, Stocked-Extended,
             with the species and yearly number stocked), the waters classed for trout (T) or trout spawning (TS) in the
             state's water quality standards (6 NYCRR 701), and public fishing access along trout streams (DEC's fishing
             rights easements and other agencies'). DEC publishes no survey layer with species per site, and its stocking
             list for lakes and ponds (data.ny.gov) has towns, not coordinates
  or_trout   Oregon Department of Fish and Wildlife (checked 2026-11-30): its Fish Habitat Distribution, one stream layer
             per species, for the eight trout (rainbow, redband, coastal, westslope and Lahontan cutthroat, bull, brook,
             brown); "Historical" use (no longer there) is left out, and each water's designation says what the record
             rests on (fish observed, observed downstream, a biologist's opinion, a habitat evaluation). Redband trout are
             named as the native rainbow trout they are, so the species filter reads them as rainbow. ODFW publishes no
             survey or stocking layer as GIS. Stocking (checked 2026-12-01): ODFW's weekly trout stocking schedule
             (myodfw.com, the fish planned per water and week, two years kept) and its stocking sites (ODFW's four
             Google My Maps of "trout stocking sites"), joined by the water's name, and a scheduled stream no site
             matches on NHD's lines of its name (_odfw_stocking; 2026-12-02)
  wa_trout   Washington Department of Fish and Wildlife (checked 2026-11-30): SWIFD, its statewide fish distribution, for
             the trout species (rainbow, coastal and westslope cutthroat, bull, brook, brown; not steelhead), where the
             record is documented or presumed (its "potential" and "modeled" reaches are left out); each water's
             designation says which. WDFW publishes no survey layer as GIS. Stocking (checked 2026-12-01): WDFW's fish plants
             (data.wa.gov 6fex-3r7d, every release with its numbers, no coordinates): a stream's catchable trout are
             put on SWIFD's line of that name where the name is one stream's in the area, else on NHD's lines of the
             name in its counties, with the species (_wdfw_plants; 2026-12-02); lakes have no place there and the
             stocked score leaves lakes out
  tu_brook_trout  Trout Unlimited's latest brook trout portfolio (the EBTJV wild brook trout patches), CT to GA
Salmon, steelhead and char (the user, 2026-12-02: "add salmon to all of the other locations too if they have them"),
for the species filter only, kept apart from the trout records and waters so that no score reads them (salmon()):
  streamnet  StreamNet's fish distribution streams (Pacific States Marine Fisheries Commission, the 2026-03-12
             compilation of the agencies' own: ODFW, WDFW, IDFG, and CDFW's through CalFish), the Chinook, coho,
             sockeye, pink and chum salmon, kokanee and steelhead lines, where the area has one of those states' trout
             sources (cdfw_trout, or_trout, wa_trout, id_trout); "Historical" use (no longer there) is left out. Each
             water's designation says the run, the use and the agency ("Spring Chinook salmon: spawning and rearing
             (ODFW, via StreamNet)")
  ct_trout   CT DEEP's fish community samples that found Atlantic salmon (the broodstock fish CT DEEP stocks), as
             salmon records, from the download the trout records come from; its Atlantic salmon broodstock fishing areas
             (and kokanee management lakes: lakes, which reaches don't read) as salmon waters
An adapter adds its salmon records to _sal_ev and its salmon waters to _sal_wa (the Alaska map's, the same way).
A "no trout" record is only made from an electrofishing sample that lists other species and no trout (CT). Nothing
else here lowers a score: when unsure, a possible trout stream stays in.
Downloads are cached for a week in <area>/_shared/cache (REFRESH=1 forces). A source that can't be refreshed keeps its
earlier download, with a dated NOTE, and its records' labels and its waters' designation say "(as of <date>)"
(netfetch.py); only a source never downloaded is left out (_try) or stops the step.
"""
import os, io, re, html, time, datetime as dt, requests, shapely, numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import box
from config import REGIONS, CRS, EPSG, SHARED, NATIONAL, ROOT, has
import netfetch, fishspecies
from troutspecies import RECORDS_SINCE
from geomatch import valid_polygons

UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
CACHE = f"{SHARED}/cache"
LAKE = r"(?i)\b(?:lakes?|ponds?|reservoir)\b"
RUNNING = r"(?i)\b(?:brook|river|creek|stream|run|branch|fork|outlet)\b"     # "Mill Pond Brook" is a brook
THIS_YEAR = dt.date.today().year
_area = gpd.GeoSeries([box(*v["bbox"]).buffer(3000) for v in REGIONS.values()], crs=CRS)
_area_u = _area.union_all()
_W, _S, _E, _N = _area.to_crs(4326).total_bounds
_EMPTY = gpd.GeoDataFrame(geometry=[], crs=CRS)


def _post(url, **params):
    for attempt in range(4):
        try:
            r = netfetch.post(url, headers=UA, timeout=(20, 300), data=params)
            if r.ok and "error" not in r.text[:60]:
                return r
        except requests.RequestException:
            pass
        if attempt < 3:
            netfetch.wait(5 * (attempt + 1), url)
    raise netfetch.FetchError(f"no answer from {url}")


def fetch(key, url, where="1=1", fields="*"):
    """Every feature of an ArcGIS layer in the study area, in the area's CRS. Asks for the ids first and then the
    features by id, which also works on the servers that refuse paging (Vermont's)."""
    os.makedirs(CACHE, exist_ok=True)
    p = f"{CACHE}/trout_{key}.geojson"
    def refresh():     # written only when every part came (an earlier download stays when it fails)
        ids = _post(f"{url}/query", where=where, geometry=f"{_W},{_S},{_E},{_N}", geometryType="esriGeometryEnvelope",
                    inSR=4326, spatialRel="esriSpatialRelIntersects", returnIdsOnly="true", f="json").json().get("objectIds") or []
        feats = []
        for i in range(0, len(ids), 150):
            feats += _post(f"{url}/query", objectIds=",".join(map(str, ids[i:i + 150])), outFields=fields, outSR=EPSG,
                           f="geojson").json()["features"]
        g = gpd.GeoDataFrame.from_features(feats, crs=CRS) if feats else _EMPTY
        with open(p + ".tmp", "w") as f:
            f.write(g.to_json() if len(g) else '{"type": "FeatureCollection", "features": []}')
        os.replace(p + ".tmp", p)
    if not (os.path.exists(p) and os.environ.get("REFRESH") != "1" and time.time() - os.path.getmtime(p) < 7 * 86400):
        netfetch.keep_old(p, refresh, f"trout source {key}")
    g = gpd.read_file(p) if os.path.getsize(p) > 60 else _EMPTY
    if not len(g):
        return _EMPTY
    g = valid_polygons(g.set_crs(CRS, allow_override=True))
    g = g[g.geometry.notna() & ~g.geometry.is_empty]
    return g[g.intersects(_area_u)].reset_index(drop=True)


def _mid(g):
    """A point on each line (its middle) or inside each polygon."""
    return gpd.GeoSeries([x.interpolate(0.5, normalized=True) if x.geom_type == "LineString" else x.representative_point()
                          for x in g.geometry], index=g.index, crs=CRS)


def _ev(g, kind, water, year, trout, label, lake=None, url=None, brook=False):
    water = pd.Series(water, index=g.index).fillna("").astype(str)
    water = water.str.replace(r"\s*\(.*?\)", "", regex=True).str.strip()      # "South River (Rockbridge)"
    return gpd.GeoDataFrame(dict(kind=kind, water=water, year=pd.to_numeric(pd.Series(year, index=g.index), errors="coerce"),
                                 trout=pd.Series(trout, index=g.index).astype(bool),
                                 lake=(water.str.contains(LAKE) & ~water.str.contains(RUNNING)) if lake is None else lake, url=url,
                                 label=pd.Series(label, index=g.index),
                                 wild_brook=pd.Series(brook, index=g.index).astype(bool)),
                            geometry=_mid(g) if not (g.geom_type == "Point").all() else g.geometry, crs=CRS)


def _waters(g, name, designation, buffer=25, brook=False):
    geom = g.geometry if g.geom_type.isin(["Polygon", "MultiPolygon"]).all() else g.buffer(buffer)
    # broad: an area the record covers as a whole (a catchment, a patch), not a mapped stream line
    return gpd.GeoDataFrame(dict(Name=pd.Series(name, index=g.index).fillna("").astype(str).str.strip(),
                                 Designation=pd.Series(designation, index=g.index), Designation_Boundary=None,
                                 broad=bool(g.geom_type.isin(["Polygon", "MultiPolygon"]).all()),
                                 wild_brook=pd.Series(brook, index=g.index).astype(bool)),
                            geometry=shapely.make_valid(geom.values), crs=CRS)


# ---- stocked water (the stocked-trout score, stocked.py; the user's choice 2026-12-01) ----
# Each source's stocked streams, as the reaches 11_context.py's stock_attrs() reads them: the agency's own stocked
# lines (buffered 25 m, as _waters), or its stocking sites (points, read by name as the trout records are). prog says
# which stocking programme (stocked.PROGRAMS: when in the year it is stocked), dh that the water is a delayed-harvest
# section (stocked.DH: its catch-and-release window and tackle rules, by state), dh_text the source's own words for the
# window where it gives them (TWRA). Lakes are left out: the score is for streams. Collected while _load() reads the
# sources, from the very downloads the trout records come from (no download of its own)
_stk = []
_sal_ev, _sal_wa = [], []      # salmon, steelhead and char records and waters (salmon(); the module doc)
# Every species of every survey sample a source lists (fish(); the user, 2026-12-02: "we MUST have all of the most
# updated a accurate data"): one row per sample, its species (fishspecies.name, trout included) and whether it took
# every fish it found (full: a community sample) or targeted some (a darter or bass study), which says whether a
# sample with no trout is a sign of no trout (only a full one is). Collected from the very downloads the trout records
# come from
_fish = []
FISH_COLS = ["kind", "water", "year", "species", "full", "label", "geometry"]


def _samples(f, keys, sp, water, year, full, kind, what):
    """f: one row per species per sample (a survey layer's rows), grouped into samples by the columns `keys`; sp, water
    and year its columns; full a boolean Series (f's index): the sample took every fish. Adds one fish record per
    sample to _fish: its species (fishspecies.name; "No fish in sample" rows give a sample with none) and the label
    "<what> <year>"."""
    f = f.assign(_n=f[sp].map(fishspecies.name), _full=full.reindex(f.index).fillna(False).astype(bool))
    rows = []
    for _, g in f.groupby(keys, sort=False):
        y = pd.to_numeric(g[year], errors="coerce").max()
        rows.append((g.index[0], y, ", ".join(sorted({x for x in g._n if isinstance(x, str) and x})), bool(g._full.any())))
    if not rows:
        return
    r = pd.DataFrame(rows, columns=["i", "year", "species", "full"])
    g = f.loc[r.i.values]
    wat = g[water].fillna("").astype(str).str.replace(r"\s*\(.*?\)", "", regex=True).str.strip().str.title()
    _fish.append(gpd.GeoDataFrame(dict(kind=kind, water=wat.values, year=r.year.values, species=r.species.values,
                                       full=r.full.values,
                                       label=[f"{what} {int(y_)}" if pd.notna(y_) else what for y_ in r.year]),
                                  geometry=(_mid(g) if not (g.geom_type == "Point").all() else g.geometry).values, crs=CRS))
STOCK_COLS = ["Name", "prog", "note", "dh", "dh_text", "point", "last", "fish", "fish_year", "fish_kind", "fish_mi",
              "fish_key", "hs", "geometry"]
# The fish counts where a state publishes them (the user, 2026-12-01: "Fish counts where published"): fish (the
# number stocked in fish_year), fish_kind ("planned": an allocation or schedule; "actual": stockings done), fish_mi (the
# miles the count is for, where the source gives them: PFBC's sections), fish_key (one water the count is for: records
# of the same key share it). stocked.py turns a count into fish per mile of the stocked water. Elsewhere none


# ---- a stocked stretch on its named water, inside the towns a stocking list names (2026-12-02) ----
# A state's full stocking list names each stocked water with the town or towns of the stretch ("Otter Creek",
# "Center Rutland-Proctor") and often a stretch in words ("Center Rutland to Proctor"). Vermont's 2021 point layer,
# the only stocking the map read there until 2026-12-02, had one Otter Creek site (Middlebury); the state's own search
# lists five stocked stretches of Otter Creek with browns and rainbows, and six stocked creeks on the central VT map had
# no stocking at all (Neshobe River, East Creek, Lewis Creek, Baldwin Creek, Joiner Brook, Ridley Brook). The user:
# "i asked for all stocking data to be added". _stretch places a listed stretch on NHD's lines of that name inside its
# towns (else its county): the "X to Y" words can narrow it later
TIGERWEB = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb"
STRETCH_EVERY_M = 1000     # a stocking record every this far along a placed stretch (11_context.py reads a record for
                           # its creek within a few km of the point)
_tw, _nl = {}, []
_lists = []        # each state's full stocking list, placed or not (stock_lists(): audit/scripts/stocking_recall.py)


def _spp_named(text):
    """The trout and char a stocking list's words name (troutspecies.named, its Trout and Char groups: not kokanee or
    salmon), for keeping its trout rows. A trout hybrid stocked (tiger trout, splake, a cutbow: troutspecies names no
    species for it) is a trout stocking too: "hybrid" (2026-12-03)."""
    import troutspecies
    keep = {k for g, ks in troutspecies.GROUPS if g in ("Trout", "Char") for k in ks}
    out = troutspecies.named(str(text)) & keep
    if re.search(r"(?i)\b(?:tiger\s+trout|splake|cutbow)\b", str(text)):
        out = out | {"hybrid"}
    return out


def _tkey(n):
    """A town's or county's name as a key: "Mt. Tabor town" and "Mount Tabor" alike."""
    n = re.sub(r"(?i)\b(?:town(?:ship)?|city|village|borough|county|cdp|gore|grant|plantation)\b", "", str(n))
    n = re.sub(r"(?i)\bmt\.?\s", "mount ", n)
    n = re.sub(r"(?i)\bst\.?\s", "saint ", n)
    return re.sub(r"[^a-z]", "", n.lower())


def _places(state):
    """Towns and villages (county subdivisions, incorporated places, census designated places) and counties of one
    state (its FIPS code) in the study area: key, kind ("town" / "county"), fips (a county's), geometry. TIGERweb, the US Census Bureau's
    current boundaries (public domain)."""
    if state not in _tw:
        parts = []
        for key, url, kind in (("tiger_cousub", f"{TIGERWEB}/Places_CouSub_ConCity_SubMCD/MapServer/1", "town"),
                               ("tiger_place", f"{TIGERWEB}/Places_CouSub_ConCity_SubMCD/MapServer/4", "town"),
                               ("tiger_cdp", f"{TIGERWEB}/Places_CouSub_ConCity_SubMCD/MapServer/5", "town"),
                               ("tiger_county", f"{TIGERWEB}/State_County/MapServer/1", "county")):
            g = _try(key, url, fields="BASENAME,NAME,STATE" + (",COUNTY" if kind == "county" else ""))
            if len(g):
                g = g[g.STATE.astype(str).str.zfill(2) == state]
                parts.append(gpd.GeoDataFrame(dict(key=g.BASENAME.fillna(g.NAME).map(_tkey), kind=kind,
                                                   fips=g["COUNTY"].values if "COUNTY" in g else None),
                                              geometry=g.geometry.values, crs=CRS))
        _tw[state] = (gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=CRS) if parts
                      else gpd.GeoDataFrame(dict(key=[], kind=[], fips=[]), geometry=[], crs=CRS))
    return _tw[state]


def _named_lines():
    """NHD's named stream lines in the study area (gnis_name, key: _wkey), read once from the HU4 downloads."""
    if not _nl:
        parts = []
        for h in sorted({h for v in REGIONS.values() for h in v["hu4"]}):
            f = f"{NATIONAL}/NHD_H_{h}_HU4_GPKG.gpkg"
            if os.path.exists(f):
                g = gpd.read_file(f, layer="NHDFlowline", bbox=(_W, _S, _E, _N), columns=["gnis_name"],
                                  where="gnis_name IS NOT NULL")
                if len(g):
                    parts.append(g.to_crs(CRS))
        g = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=CRS) if parts else _EMPTY.assign(gnis_name=[])
        g["geometry"] = shapely.force_2d(g.geometry.values)
        g["key"] = g.gnis_name.map(_wkey)
        _nl.append(g)
    return _nl[0]


def _stretch(water, towns, county, state):
    """NHD's lines of the named water inside the towns (else the county or counties) a stocking list gives for a stretch, as one
    geometry; None where the water or the place isn't found in the study area."""
    nl = _named_lines()
    k = _wkey(re.sub(r"\s*\(.*?\)", "", str(water)))
    lines = nl[nl.key == k]
    if not len(lines):
        return None
    pl = _places(state)
    where = pl[(pl.kind == "town") & pl.key.isin({_tkey(t) for t in towns if str(t).strip()})]
    if not len(where) and county:
        cs = {_tkey(c) for c in ([county] if isinstance(county, str) else county) if str(c).strip()}
        where = pl[(pl.kind == "county") & pl.key.isin(cs)]
    if not len(where):
        return None
    x = lines[lines.intersects(where.buffer(200).union_all())]
    if not len(x):
        return None
    return shapely.line_merge(shapely.intersection(x.union_all(), where.buffer(200).union_all()))


def _along(geom, every=STRETCH_EVERY_M):
    """Points every `every` m along a (multi)line, at least one per part."""
    pts = []
    if geom is not None and geom.geom_type in ("Point", "MultiPoint"):      # a stocking site is its own record
        return list(getattr(geom, "geoms", [geom]))
    for ln in getattr(geom, "geoms", [geom]):
        if ln.geom_type != "LineString" or ln.length == 0:
            continue
        pts += [ln.interpolate(d) for d in np.arange(min(every / 2, ln.length / 2), ln.length, every)]
    return pts


def _stocked(g, name, prog, note, dh=False, dh_text=None, last=None, buffer=25, fish=None, fish_year=None,
             fish_kind=None, fish_mi=None, fish_key=None, hs=None):
    """(hs: the half-months the source's own dates say the water is stocked, troutcal.CHARS letters, as CDFW's plants
    give them in 11_context.py; stocked.attrs reads them before `last`)"""
    if not len(g):
        return
    pt = bool((g.geom_type == "Point").all())
    geom = g.geometry if pt or g.geom_type.isin(["Polygon", "MultiPolygon"]).all() else g.buffer(buffer)
    _stk.append(gpd.GeoDataFrame(dict(
        Name=pd.Series(name, index=g.index).fillna("").astype(str).str.replace(r"\s*\(.*?\)", "", regex=True)
        .str.replace(r"(?i)[\s-]+(?:lower|upper|middle|section\s+\w+|sec\.?\s*\d+|DH)$", "", regex=True).str.strip(),
        prog=pd.Series(prog, index=g.index).astype(str), note=pd.Series(note, index=g.index).astype(str),
        dh=pd.Series(dh, index=g.index).astype(bool), dh_text=pd.Series(dh_text, index=g.index, dtype=object),
        point=pt, last=pd.Series(last, index=g.index, dtype=object),
        fish=pd.to_numeric(pd.Series(fish, index=g.index, dtype=object), errors="coerce"),
        fish_year=pd.to_numeric(pd.Series(fish_year, index=g.index, dtype=object), errors="coerce"),
        fish_kind=pd.Series(fish_kind, index=g.index, dtype=object),
        fish_mi=pd.to_numeric(pd.Series(fish_mi, index=g.index, dtype=object), errors="coerce"),
        fish_key=pd.Series(fish_key, index=g.index, dtype=object), hs=pd.Series(hs, index=g.index, dtype=object)),
        geometry=shapely.make_valid(geom.values) if not pt else geom.values, crs=CRS))
    # every stocked water read, as a list the recall check holds the map to (stock_lists): what the source gives,
    # beside the states' full lists
    x = _stk[-1]
    _lists.extend(dict(state=str(p_).split(":")[0], source="stocked waters read", year=np.nan, water=n_, where=str(t_),
                       species=str(t_), geometry=g_) for p_, n_, t_, g_ in zip(x.prog, x.Name, x.note, g.geometry))


def _ms(v):
    return pd.to_datetime(pd.to_numeric(v, errors="coerce"), unit="ms", errors="coerce")


def _recent(when):
    return (when >= pd.Timestamp(dt.date.today()) - pd.Timedelta(days=365)).fillna(False)


# ---- Connecticut ----
CT = "https://services1.arcgis.com/FjPcSmEFuDYlIdKC/arcgis/rest/services"
CT_DAILY = "https://portal.ct.gov/-/media/deep/fishing/weekly_reports/currentstockingreport.pdf"
def _ct_dated():
    """CT DEEP's current stocking report ("The Daily Cast", a PDF replaced each season: every water planned for the
    season, its management type and towns, and the dates it was stocked; no counts), each stream on NHD's lines of its
    name in its towns. The water's name and its towns are told apart by Connecticut's own towns (TIGERweb)."""
    key = "ct-daily-stocking"
    try:
        d = netfetch.fresh_copy(key, 1) or netfetch.last_good(key, lambda: {"text": "\n".join(
            pg.extract_text() or "" for pg in __import__("pypdf").PdfReader(io.BytesIO(netfetch.get(
                CT_DAILY, headers=UA, timeout=(20, 180)).content)).pages)}, "CT DEEP's current stocking report")
    except netfetch.NetworkDown:
        raise
    except (requests.RequestException, ValueError, ImportError) as e:
        print(f"NOTE: CT DEEP's current stocking report not read ({netfetch._short(e)})")
        return []
    text = d["text"]
    m = re.search(r"as of (\d{1,2})/(\d{1,2})/(\d{4})", text)
    if not m:
        return []
    asof = dt.date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
    i, j = text.find("Table 1"), text.find("Table 2")
    body = text[i:j if j > i else None]
    towns = set(_places("09").key)
    DATES = r"((?:\d{1,2}/\d{1,2}(?:\s*\([^)]*\))?[;,]?\s*)+)$"
    rows, buf = [], ""
    for ln in body.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith(("CT DEEP", "Table", "Waterbody -")):
            continue
        buf = f"{buf} {ln}".strip()
        md = re.search(DATES, buf)
        if not md:
            continue
        head, dates = buf[:md.start()].strip(), md.group(1)
        buf = ""
        words = head.replace(",", " , ").split()
        k = len(words)                      # where the towns start: the longest run of town names at the end
        while k > 0:
            for n in (3, 2, 1):
                w_ = [x for x in words[max(0, k - n):k] if x != ","]
                if k - n >= 0 and w_ and _tkey(" ".join(w_)) in towns:
                    k -= n
                    break
            else:
                break
            while k > 0 and words[k - 1] == ",":
                k -= 1
        name = " ".join(words[:k]).replace(" ,", ",").strip()
        tw = [x.strip() for x in " ".join(words[k:]).split(",") if x.strip()]
        water = re.sub(r"\s*[–-]\s*(?:TMA|TML|WTMA.*|CFW|TP|Trout Park|OPEN|Open)\b.*$", "", name).strip()
        mw = list(re.finditer(r"(?i)\b(?:brook|river|creek|stream|run|branch|fork|outlet|lake|pond|reservoir)\b", water))
        if mw:                               # the water's name ends at its last stream or lake word (not a town's)
            water = water[:mw[-1].end()]
        for dm in re.findall(r"(\d{1,2})/(\d{1,2})", dates):
            dd = dt.date(asof.year, int(dm[0]), int(dm[1]))
            if dd > asof:
                dd = dt.date(asof.year - 1, int(dm[0]), int(dm[1]))
            rows.append(dict(date=dd.isoformat(), where=name, water=re.sub(r"\s*\(.*?\)", "", water).strip(), towns=tw))
    if not rows:
        return []
    t = pd.DataFrame(rows).assign(geometry=None, county=[[]] * len(rows), species="", number=np.nan)
    return _dated(t, "09", "CT", "CT DEEP's current stocking report (per water)", "CT DEEP", "CT DEEP stocking")


def _ct():
    ev, wa = _ct_dated(), []      # first: a reach both read takes its dated stockings (stocked.attrs keeps the first)
    # (every sample since troutspecies.RECORDS_SINCE, as the other states' surveys; until 2026-12 only since 2000)
    f = fetch("ct_fish_since", f"{CT}/fish_community_data/FeatureServer/0", where=f"Sample_Year >= {RECORDS_SINCE}",
              fields="Station_ID,Sample_Year,Sample_Type,Sample_ID,Fish_Species,Waterbody_Name,Quantity")
    if len(f):
        f["sp"] = f.Fish_Species.fillna("").str.strip()
        f["is_trout"] = f.sp.str.contains("Trout", case=False)
        f["efish"] = f.Sample_Type.fillna("").str.contains("lectrofishing")
        # every species of every sample (stored: fish()); an electrofishing sample takes every fish
        _samples(f, ["Station_ID", "Sample_Year"], "Fish_Species", "Waterbody_Name", "Sample_Year", f.efish,
                 "CT DEEP survey", "CT DEEP sample")
        rows = []
        for (st, yr), g in f.groupby(["Station_ID", "Sample_Year"]):
            t = g[g.is_trout]
            if len(t):
                q = t.groupby("sp").Quantity.sum()
                what = ", ".join(f"{re.sub(r'^(.*?), (Wild|Stocked)$', lambda m: f'{m.group(2).lower()} {m.group(1).lower()}', s)}"
                                 + (f" ({int(n)})" if pd.notna(n) and n > 0 else "") for s, n in q.items())
                rows.append((g.index[0], yr, True, f"CT DEEP sample {int(yr)}: {what}",
                             t.sp.str.fullmatch(r"(?i)brook trout, wild").any()))
            elif g.efish.any() and g.sp.nunique() >= 2:      # an electrofishing sample of other fish, and no trout
                rows.append((g.index[0], yr, False, f"CT DEEP electrofishing sample {int(yr)}: no trout "
                                                    f"({g.sp.nunique()} other species)", False))
        r = pd.DataFrame(rows, columns=["i", "year", "trout", "label", "brook"]).set_index("i")
        # per station: its latest sample, its latest sample with trout, and its latest with wild brook trout
        st = f.loc[r.index, "Station_ID"]
        keep = r.assign(st=st.values).sort_values("year").groupby(["st", "trout", "brook"]).tail(1)
        g = f.loc[keep.index]
        ev.append(_ev(g, "CT DEEP survey", g.Waterbody_Name, keep.year.values, keep.trout.values, keep.label.values,
                      brook=keep.brook.values))
        # the samples that found salmon (Atlantic salmon, "Atlantic Salmon, Stocked"): salmon records, the latest per
        # station (trout here means the fish the record is about were found)
        sal = f[f.sp.str.contains("salmon", case=False)]
        if len(sal):
            q = sal.groupby(["Station_ID", "Sample_Year", "sp"]).agg(n=("Quantity", "sum"), i=("Quantity", lambda v: v.index[0]))
            q = q.reset_index().sort_values("Sample_Year").groupby(["Station_ID", "sp"]).tail(1)
            g = f.loc[q.i.values]
            lab = [f"CT DEEP sample {int(y)}: " + re.sub(r"^(.*?), (Wild|Stocked)$", lambda m: f"{m.group(2).lower()} "
                                                          f"{m.group(1).lower()}", sp_) + (f" ({int(n)})" if pd.notna(n) and n > 0 else "")
                   for y, sp_, n in zip(q.Sample_Year, q.sp, q.n)]
            _sal_ev.append(_ev(g, "CT DEEP survey", g.Waterbody_Name, q.Sample_Year.values, True, lab))
    s = fetch("ct_stocked_streams", f"{CT}/Connecticut_Stocked_Streams/FeatureServer/0",
              fields="STREAMS_WATERBODY,STOCKING_TABLE_STOCKDATE,STOCKING_TABLE_MGT")
    k = fetch("ct_stocked_lakes", f"{CT}/Connecticut_Stocked_Lakes/FeatureServer/0", fields="*")
    for g, col, date, lake in ((s, "STREAMS_WATERBODY", "STOCKING_TABLE_STOCKDATE", False),
                               (k, next((c for c in k.columns if c.endswith("WATERBODY")), None),
                                next((c for c in k.columns if c.endswith("STOCKDATE")), None), True)):
        if len(g) and col and date:
            when = _ms(g[date])
            g, when = g[_recent(when).values], when[_recent(when).values]
            if len(g):
                ev.append(_ev(g, "CT DEEP stocking", g[col], when.dt.year.values, True,
                              [f"stocked with trout, last on {d:%b %-d, %Y}" for d in when], lake=lake or None))
                if not lake:
                    mg = g["STOCKING_TABLE_MGT"].fillna("").str.strip() if "STOCKING_TABLE_MGT" in g else pd.Series("", index=g.index)
                    fc = _ct_counts(g, col)
                    # the species the report stocks on the line (2026-12-02): a record of each line naming them
                    sp_ = fc.pop("sp", None) or [None] * len(g)
                    if any(sp_):
                        k_ = [i_ for i_, v_ in enumerate(sp_) if v_]
                        gk = g.iloc[k_]
                        ev.append(_ev(gk, "CT DEEP stocking", gk[col], (_ct_report() or {}).get("year"),
                                      True, [f"stocked with trout in the CT DEEP report ({sp_[i_]})" for i_ in k_]))
                    _stocked(g, g[col], "CT", [f"CT DEEP stocks it with trout{f' ({x_})' if x_ else ''}; last on {d:%b %-d, %Y}"
                                               + (f" ({m_})" if m_ and not m_.startswith("No ") else "") for d, m_, x_ in zip(when, mg, sp_)],
                             last=[f"{d:%Y-%m-%d}" for d in when], **fc)
    m = fetch("ct_mgmt", f"{CT}/Fisheries_management_Areas/FeatureServer/0", where="MGMT_AREA LIKE '%Trout%'",
              fields="MGMT_AREA,FISH_TYPE,STREAM")
    if len(m):
        wa.append(_waters(m, m.STREAM, m.MGMT_AREA.str.strip() + " (CT DEEP)"))
    # the Atlantic salmon broodstock fishing areas (CT DEEP stocks its retired broodstock salmon there): salmon waters
    a = _try("ct_mgmt_salmon", f"{CT}/Fisheries_management_Areas/FeatureServer/0", where="FISH_TYPE LIKE '%Salmon%'",
             fields="MGMT_AREA,FISH_TYPE,STREAM")
    if len(a):
        _sal_wa.append(_waters(a, a.STREAM, a.MGMT_AREA.str.strip() + ": " + a.FISH_TYPE.str.strip().str.lower()
                               + " (CT DEEP)"))
    return ev, wa


CT_REPORT = "https://portal.ct.gov/-/media/deep/fishing/general_information/annual-fish-stocking-report.pdf"
# the streams table's columns: yearling and adult brown (BN), brook (BK), rainbow (RW), tiger trout, the 12-inch-plus
# fish of each, broodstock, total (the report's own heads)
CT_COLS = ("BN (Y)", "BK (A)", "BN (A)", "RW (A)", "Tiger (A)", "BK 12+", "BN 12+", "RW 12+", "Tiger 12+", "Brood", "Total")
CT_STREAMS = f"{CT}/Connecticut_Stocked_Streams/FeatureServer/0"


def _ct_report():
    """CT DEEP's annual Fish Stocking Report (PDF), its "Rivers, Streams, and Brooks" table: {"year": the year it reports,
    "rows": [[the row's text before its numbers (water and towns), adult trout stocked, species stocked ("BKT, BNT")],
    ...]}. The adults: the row's
    Total less its yearling Brown Trout (BN (Y), the first of eleven numbers where a row has them). Read once a month
    (netfetch.fresh_copy); pypdf reads the PDF's text."""
    def fetch():
        import pypdf
        raw = netfetch.get(CT_REPORT, headers=UA, timeout=(20, 300)).content
        pages = [pg.extract_text() or "" for pg in pypdf.PdfReader(io.BytesIO(raw)).pages]
        whole = "\n".join(pages)
        yr = re.search(r"Catchable Trout Stocked in (\d{4})", whole)
        i0 = next((i for i, t in enumerate(pages) if "Rivers, Streams, and Brooks Summary" in t), None)
        if yr is None or i0 is None:
            raise RuntimeError("CT DEEP's stocking report: its streams table was not found")
        rows, buf = [], []
        for t in pages[i0:]:
            end = re.search(r"Other Fish Stocked|Atlantic Salmon Adults", t)
            for ln in (t[:end.start()] if end else t).splitlines():
                ln = ln.strip()
                if not ln:
                    continue
                m = re.search(r"((?:\d+\s+){9,10}\d+)\s*$", ln)
                if m:
                    n = [int(x) for x in m.group(1).split()]
                    c_ = dict(zip(CT_COLS[-len(n):], n))      # a row of ten numbers has no yearling browns
                    sp_ = ", ".join(k for k, cols in (("BKT", ("BK (A)", "BK 12+")), ("BNT", ("BN (Y)", "BN (A)", "BN 12+")),
                                                     ("RBT", ("RW (A)", "RW 12+")), ("tiger trout", ("Tiger (A)", "Tiger 12+")))
                                    if sum(c_.get(x, 0) for x in cols) > 0)
                    rows.append([" ".join(buf + [ln[:m.start()]]).strip(), n[-1] - (n[0] if len(n) == 11 else 0), sp_])
                    buf = []
                else:
                    buf = (buf + [ln])[-6:]
            if end:
                break
        if len(rows) < 20:
            raise RuntimeError(f"CT DEEP's stocking report: only {len(rows)} stream rows read")
        return {"year": int(yr.group(1)), "rows": rows}
    try:
        return netfetch.fresh_copy("ct-stocking-report-sp", 30) or netfetch.last_good("ct-stocking-report-sp", fetch,
                                                                                     "CT DEEP's stocking report")
    except netfetch.NetworkDown:
        raise
    except (RuntimeError, requests.RequestException, ValueError, ImportError):
        return None


def _ct_counts(g, col):
    """fish, fish_year, fish_kind, fish_mi, fish_key for CT DEEP's stocked stream lines g (_stocked's keywords; {}
    where the report or the lines' towns can't be read): the adult trout of the report's rows (_ct_report: actual, the
    year it reports) over the miles of DEEP's own lines they are for. A row is for a line where it names the line's water
    (DEEP's stocking name less its town in brackets, or the line's name) and one of the line's towns; rows and lines so
    linked are counted together (the Natchaug River's trophy area and its trout park, two rows on two lines, share
    their fish over their miles). The lines' towns come from the same layer (a second read of it, with the town)."""
    rep_ = _ct_report()
    if not rep_ or not len(g):
        return {}
    t = _try("ct_stocked_streams_towns", CT_STREAMS, fields="STREAMS_WATERBODY,STOCKING_TABLE_NAME,STOCKING_TABLE_TOWN")
    if not len(t):
        return {}
    w_ = lambda v: " " + re.sub(r"\s+", " ", re.sub(r"[^a-z ]", " ", str(v).lower())).strip() + " "
    # (the water's name less its town in brackets and a management area's word: "Moosup River TMA", "Natchaug River
    # Trout Park" are the Moosup's and the Natchaug's rows)
    t = t.assign(nm=[w_(re.sub(r"(?i)\s+(?:TMA|Trout Park|Trophy Trout Area|Trout Management Area)$", "",
                               re.sub(r"\s*\(.*?\)", "", str(a if isinstance(a, str) and a.strip() else b)).strip()))
                     for a, b in zip(t.STOCKING_TABLE_NAME, t.STREAMS_WATERBODY)],
                 towns=[[w_(x) for x in str(v).split(",") if x.strip()] for v in t.STOCKING_TABLE_TOWN.fillna("")],
                 mi=t.geometry.length / 1609.344)
    rows = [(w_(r_[0]), r_[1]) for r_ in rep_["rows"]]
    rsp = [r_[2] if len(r_) > 2 else "" for r_ in rep_["rows"]]
    # the links: line j -> the rows naming its water and one of its towns; then the groups they make (union-find)
    par = {}
    def root(x):
        while par.setdefault(x, x) != x:
            x = par[x]
        return x
    for j, r_ in t.iterrows():
        for i, (txt, _) in enumerate(rows):
            if r_.nm.strip() and r_.nm in txt and any(tw in txt for tw in r_.towns):
                par[root(("l", j))] = root(("r", i))
    fish, mi, spk = {}, {}, {}
    for x in list(par):
        k = root(x)
        if x[0] == "r":
            fish[k] = fish.get(k, 0) + rows[x[1]][1]
            spk.setdefault(k, set()).update(v_ for v_ in rsp[x[1]].split(", ") if v_)
        else:
            mi[k] = mi.get(k, 0.0) + float(t.mi.at[x[1]])
    # each of g's lines takes its twin in t: the same water, the nearest line (the same feature, read twice)
    out = {c: [None] * len(g) for c in ("fish", "fish_year", "fish_kind", "fish_mi", "fish_key", "sp")}
    # CT's full list for the recall check: each row of the report, on DEEP's lines it is linked to (else unplaced)
    for i, txt in enumerate(r_[0] for r_ in rep_["rows"]):
        ls_ = [x[1] for x in par if x[0] == "l" and root(x) == root(("r", i))] if ("r", i) in par else []
        nm_ = re.match(r"(.*?\b(?:river|brook|creek|stream|run|branch|fork|outlet)\b(?:\s*\([^)]*\))?(?:,\s*[EWNS]\.\s*branch)?)",
                       txt, re.I)
        water_ = (nm_.group(1) if nm_ else txt).strip()
        geom_ = t.loc[ls_].geometry.union_all() if ls_ else None
        if geom_ is None and nm_:      # a row no DEEP line is linked to: on NHD's lines of its water in its towns
            geom_ = _stretch(re.sub(r"\s*\(.*?\)", "", water_), [x.strip() for x in txt[nm_.end():].split(",")], None, "09")
        _lists.append(dict(state="CT", source="CT DEEP's fish stocking report", year=rep_["year"], water=water_,
                           where=txt, species=rsp[i], geometry=geom_))
    for i, (nm, geom) in enumerate(zip(g[col], g.geometry)):
        c = t[t.STREAMS_WATERBODY.eq(nm)]
        if not len(c):
            continue
        j = c.geometry.distance(geom).idxmin()
        if c.geometry.distance(geom).min() > 50 or ("l", j) not in par:
            continue
        k = root(("l", j))
        if fish.get(k, 0) > 0 and mi.get(k, 0) > 0:
            out["fish"][i], out["fish_year"][i], out["fish_kind"][i] = fish[k], rep_["year"], "actual"
            out["fish_mi"][i], out["fish_key"][i] = mi[k], f"CT|{k[0]}{k[1]}"
        out["sp"][i] = ", ".join(sorted(spk.get(k, ())))
    return out


# ---- Vermont ----
VT = "https://anrmaps.vermont.gov/arcgis/rest/services/map_services/MAP_ANR_ANRATLASFISHWILDLIFE_WM_NOCACHE/MapServer"
def _vt():
    ev, wa = [], []
    b = fetch("vt_brook", f"{VT}/49", fields="trout_stat,samp_year,featureid")
    if len(b):
        b = b[b.trout_stat.fillna("").str.contains("Trout")]
        yr = pd.to_numeric(b.samp_year, errors="coerce")
        # "Wild Brook Trout Only" and "Mixed Wild Trout Only" (brook trout with other wild trout: the layer marks every
        # catchment brk_trout = "brook trout", EBTJV codes 1.1-1.4)
        wa.append(_waters(b, ["Vermont Fish & Wildlife" + (f", sampled {int(y)}" if pd.notna(y) and y > 1900 else "") for y in yr],
                          b.trout_stat.str.replace(" Only", "", regex=False).str.lower().str.capitalize() + " water",
                          brook=b.trout_stat.str.contains("Wild").values))
    s = fetch("vt_stock", f"{VT}/52", fields="Waterbody,Location,Town,Species")
    d = _vt_search()
    cnt = _vt_counts(d)
    # the full current list (Vermont's stocking search): each stocked stretch on its water inside its towns, its
    # species and fish (_stretch); the 2021 point layer below only for waters the search places nowhere on the map
    placed = set()
    if d:
        _events.extend(dict(state="VT", source="Vermont's stocking search", water=r_[1], where=r_[3] or r_[2],
                            date=str(pd.to_datetime(r_[9], format="%m/%d/%y", errors="coerce").date()) if r_[9] else str(d["year"]),
                            species=r_[4], number=pd.to_numeric(str(r_[6] if d["kind"] == "actual" else r_[5]).replace(",", ""),
                                                                errors="coerce")) for r_ in d["rows"])
        rows = pd.DataFrame([r_ for r_ in d["rows"] if re.search(r"BKT|RBT|BNT|BRT", r_[4])],
                            columns=["year", "water", "towns", "stretch", "sp", "planned", "actual", "age", "len", "date",
                                     "county"]) if d["rows"] else pd.DataFrame()
        col = "actual" if d["kind"] == "actual" else "planned"
        if len(rows):
            rows["n"] = pd.to_numeric(rows[col].str.replace(",", ""), errors="coerce").fillna(0)
            rows = rows[~rows.water.str.contains(LAKE) | rows.water.str.contains(RUNNING)]
        sites = []
        for (w_, t_, st_, c_), g_ in (rows.groupby(["water", "towns", "stretch", "county"]) if len(rows) else []):
            geom = _stretch(w_, re.split(r"\s*-\s*", t_), c_, "50")
            _lists.append(dict(state="VT", source="Vermont's stocking search", year=int(d["year"]), water=w_,
                               where=st_ or t_, species=", ".join(sorted(set(g_.sp))),
                               geometry=None if geom is None or geom.is_empty else geom))
            if geom is None or geom.is_empty:
                continue
            sp_ = ", ".join(sorted(set(g_.sp)))
            where_ = st_ or t_
            # (the dates stocked, 2026-12-03: the search gives each stocking's date; unused until then)
            dd_ = pd.to_datetime(g_.date, format="%m/%d/%y", errors="coerce").dropna()
            sites.append(dict(water=w_, sp=sp_, where=where_, n=int(g_.n.sum()), key=f"VT{d['year']}|{_wkey(w_)}|{t_.lower()}",
                              last=dd_.max().strftime("%Y-%m-%d") if len(dd_) else None,
                              hs=_halfmonths(dd_.dt.strftime("%Y-%m-%d")) if len(dd_) else None, geometry=geom))
            placed.add(_wkey(w_))
        if sites:
            st = gpd.GeoDataFrame(sites, crs=CRS)
            lab = [f"on Vermont's {d['year']} trout stocking list ({x.sp}): {x.where}"
                   + (f"; last stocked {pd.Timestamp(x.last):%b %-d, %Y}" if isinstance(x.last, str) else "") for x in st.itertuples()]
            pts = [(i_, p_) for i_, g_ in zip(st.index, st.geometry) for p_ in _along(g_)]
            if pts:
                pg = gpd.GeoDataFrame(dict(i=[i_ for i_, _ in pts]), geometry=[p_ for _, p_ in pts], crs=CRS)
                ev.append(_ev(pg, "VT F&W stocking", st.water.reindex(pg.i).values, int(d["year"]), True,
                              [lab[st.index.get_loc(i_)] for i_ in pg.i]))
            _stocked(st, st.water, "VT", lab, fish=st.n.where(st.n > 0), fish_year=int(d["year"]),
                     fish_kind="actual" if d["kind"] == "actual" else "planned", fish_key=st.key,
                     last=st["last"].values, hs=st.hs.where(st.hs.fillna("").ne(""), None).values)
    if len(s):
        s = s[s.Species.fillna("").str.contains("BKT|RBT|BNT|trout", case=False)]
        g = s.dissolve(by="Waterbody", aggfunc={"Species": lambda v: ", ".join(sorted(set(", ".join(v).replace(" ", "").split(","))))}).reset_index()
        g["geometry"] = [x.geoms[0] if x.geom_type == "MultiPoint" else x for x in g.geometry]
        ev.append(_ev(g, "VT F&W stocking", g.Waterbody, 2021, True,
                      "on Vermont's 2021 trout stocking list (" + g.Species + ")"))
        # each site of the 2021 list a record of its own, with its town: Vermont's stocking search counts the fish
        # stocked on each water in each town (_vt_counts), shared by that water's sites in that town (fish_key). Only
        # for the waters the search's stretches don't place (above)
        p_ = s.copy()
        p_["Town"] = p_["Town"].fillna("").astype(str).str.strip()
        trout_ = p_.Species.fillna("").str.contains("BKT|RBT|BNT|BRT", case=False) & (
            ~p_.Waterbody.fillna("").str.contains(LAKE) | p_.Waterbody.fillna("").str.contains(RUNNING))
        p_ = p_[trout_ & ~p_.Waterbody.fillna("").map(_wkey).isin(placed)]
        p_["geometry"] = [x.geoms[0] if x.geom_type == "MultiPoint" else x for x in p_.geometry]
        # a water's count in the site's town, else the water's in all towns (rows with no town, a site's town spelled
        # otherwise): then every site of that water shares it
        key_ = [k_ if k_ in cnt else w_ + "|*" for k_, w_ in zip(
            (p_.Waterbody.fillna("").map(_wkey) + "|" + p_.Town.str.lower()).values, p_.Waterbody.fillna("").map(_wkey).values)]
        c_ = [cnt.get(k_) for k_ in key_]
        _stocked(p_, p_.Waterbody, "VT", "on Vermont's 2021 trout stocking list (" + p_.Species.fillna("") + ")",
                 fish=[c[0] if c else None for c in c_], fish_year=[c[1] if c else None for c in c_],
                 fish_kind=[c[2] if c else None for c in c_], fish_key=["VT|" + k_ if c else None for k_, c in zip(key_, c_)])
    return ev, wa


VT_STOCKING = "https://anrweb.vt.gov/FWD/FW/FishStockingSearch.aspx"
_wkey = lambda n: re.sub(r"[^a-z ]", "", str(n).lower()).strip()


def _vt_search():
    """Vermont's stocking search (ANR, the statewide trout stockings since 2009, with the numbers planned and stocked):
    {"year", "kind" ("actual" / "planned"), "rows": [[year, water, towns, stretch, species, planned, actual, age, length,
    date, county], ...]}, the latest year with completed stockings, else the year's scheduled ones. Read a week at a
    time (netfetch.fresh_copy); None where it can't be read."""
    def fetch():
        out = None
        for yr in (THIS_YEAR, THIS_YEAR - 1):
            for sched, kind in (("Completed Stockings", "actual"), ("Scheduled Stockings", "planned")):
                h = netfetch.get(VT_STOCKING, headers=UA, timeout=(20, 120)).text
                hid = dict(re.findall(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', h))
                data = {**{k: html.unescape(v) for k, v in hid.items()}, "ctl00$body$ddlYear": str(yr),
                        "ctl00$body$ddlWaterbody": "", "ctl00$body$ddlTown": "", "ctl00$body$ddlSpecies": "",
                        "ctl00$body$ddlCounty": "", "ctl00$body$ddlSchedule": sched, "ctl00$body$btnSearch": "Search"}
                t = netfetch.post(VT_STOCKING, headers=UA, timeout=(20, 300), data=data).text
                rows = [[html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", r_, re.S)]
                        for r_ in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S)]
                rows = [r_ for r_ in rows if len(r_) == 11 and r_[0] == str(yr)]
                if rows:
                    out = dict(year=yr, kind=kind, rows=rows)
                    break
            if out:
                break
        if out is None:
            raise RuntimeError("Vermont's stocking search gave no rows")
        return out
    try:
        return netfetch.fresh_copy("vt-stocking-counts", 7) or netfetch.last_good("vt-stocking-counts", fetch,
                                                                                     "Vermont's stocking search")
    except netfetch.NetworkDown:
        raise
    except (RuntimeError, requests.RequestException, ValueError):
        return None


def _vt_counts(d):
    """{"<water>|<town>": (trout stocked, year, "actual" / "planned")} from _vt_search()'s list; {} without one (no
    count: the stocked score stays as it is there)."""
    if not d:
        return {}
    col = 6 if d["kind"] == "actual" else 5        # Actual Number Stocked / Planned Number Stocked
    tot = {}
    for r_ in d["rows"]:
        if not re.search(r"BKT|RBT|BNT|BRT", r_[4]):
            continue
        n = pd.to_numeric(r_[col].replace(",", ""), errors="coerce")
        if pd.notna(n) and n > 0:
            for k in (_wkey(r_[1]) + "|" + r_[2].lower().strip(), _wkey(r_[1]) + "|*"):
                tot[k] = tot.get(k, 0) + int(n)
    return {k: (n, d["year"], d["kind"]) for k, n in tot.items()}


# ---- Virginia ----
VA = "https://services.dwr.virginia.gov/arcgis/rest/services/HUB_Layers"
# DWR's Fish and Wildlife Information Service: every species observation it holds (its aquatic species database, the
# warm water stream surveys, collection permits' reports, VCU's INSTAR samples...), 116,000 fish records in the
# Lexington box (the sources audit, 2026-12-02). Obscured records (Obscure = 1: rare species' sites) and excluded ones
# are left out; observers' names are not read. TargetSpp says when a survey looked for some species only, and no
# source says it took every fish, so these are records of what was found (presence), never of trout absent
VAFWIS = "https://services.dwr.virginia.gov/arcgis/rest/services/VAFWIS/Species_Observations_All_Distrib/MapServer/0"
def _va():
    ev, wa = [], []
    o = _try("va_fwis_fish", VAFWIS, where="TaxaGrp = 'Fish' AND (Obscure = 0 OR Obscure IS NULL)",
             fields="ObsID,COMMON_NAME,ObsDate,Waterbody,DB_Description,Exclude")
    if len(o):
        o = o[~o.Exclude.fillna("").astype(str).str.strip().str.upper().isin(["Y", "YES", "1", "TRUE"])]
        o["year"] = _ms(o.ObsDate).dt.year
        o = o[o.year >= RECORDS_SINCE]
        if len(o):
            _samples(o, ["ObsID"], "COMMON_NAME", "Waterbody", "year", pd.Series(False, index=o.index),
                     "VAFWIS observation", "VA DWR record")
    c = fetch("va_coldwater", f"{VA}/DWR_Cold_Water_Stream_Survey_Trout_Streams/FeatureServer/0",
              fields="NAME,CLASS_1,BROOK,BROWN,RAINBOW")
    if len(c):
        c = c[c.CLASS_1.fillna("").str.strip().isin(["I", "II", "III", "IV"])]
        spp = [", ".join(n for n, v in (("brook", r.BROOK), ("brown", r.BROWN), ("rainbow", r.RAINBOW)) if str(v).upper().startswith("Y"))
               for r in c.itertuples()]
        wa.append(_waters(c, c.NAME, ["Wild trout stream, class " + k.strip() + (f" ({s} trout)" if s else "") + " (VA DWR)"
                                      for k, s in zip(c.CLASS_1, spp)],
                          brook=[str(v).upper().startswith("Y") for v in c.BROOK]))
    ev += _va_dated()        # first: a reach both read takes its dated stockings (stocked.attrs keeps the first of equals)
    code = {"PNT": "put-and-take", "DH": "delayed harvest", "SR": "special regulation", "WT": "wild trout water also stocked"}
    # The reaches layer lists wild trout water (WT) beside the stocked reaches, most of it never stocked: its species
    # flags and stocking frequency are empty there (117 WT reaches statewide, 94 of 236 reaches in the Lexington map's
    # area, 2026-12-02), and they were all marked stocked. A reach is stocked where the layer names a species stocked
    # or a stocking frequency; its species come from the flags (2026-12-02)
    for key, lyr, lake in (("va_stock_reaches_sp", "DWR_Stocked_Trout_Reaches", None), ("va_stock_lakes_sp", "DWR_Stocked_Trout_Lakes", True)):
        s = fetch(key, f"{VA}/{lyr}/FeatureServer/0", fields="Waterbody,Designation,StockSched,RainbowTrout,BrownTrout,BrookTrout")
        if not len(s):
            continue
        sp = [", ".join(n for n, c in (("RBT", "RainbowTrout"), ("BNT", "BrownTrout"), ("BKT", "BrookTrout"))
                        if c in s and pd.to_numeric(getattr(r, c), errors="coerce") == 1) for r in s.itertuples()]
        freq = s.StockSched.fillna("").astype(str).str.strip() if "StockSched" in s else pd.Series("", index=s.index)
        s = s.assign(_sp=sp, _freq=freq.values)
        # the wild trout reaches it doesn't stock: wild trout water (a designation, as the cold water survey's streams),
        # so a reach that read the layer's "stocked" record as its trout record keeps a trout sign (never less credit)
        w_ = s[(s._sp == "") & (s._freq == "") & s.Designation.fillna("").astype(str).str.strip().eq("WT")]
        if len(w_) and not lake:
            wa.append(_waters(w_, w_.Waterbody, "Wild trout water, not stocked (VA DWR)"))
        s = s[(s._sp != "") | (s._freq != "")]
        if not len(s):
            continue
        d_ = s.Designation.fillna("").astype(str).str.strip()
        what = [", ".join(x_ for x_ in (code.get(d, d) if d else "", sp_) if x_) for d, sp_ in zip(d_, s._sp)]
        lab = ["on Virginia's trout stocking plan" + (f" ({w_})" if w_ else "") for w_ in what]
        ev.append(_ev(s, "VA DWR stocking", s.Waterbody, THIS_YEAR, True, lab, lake=lake))
        if not lake:
            _stocked(s, s.Waterbody, "VA:" + d_.where(d_.eq("DH"), "stocked"), [l_ + " (VA DWR)" for l_ in lab],
                     dh=d_.eq("DH").values)
            _lists.extend(dict(state="VA", source="Virginia DWR's stocked trout reaches", year=THIS_YEAR,
                               water=re.sub(r"\s*\(.*?\)", "", str(w_)).strip(), where=str(w_), species=sp_,
                               geometry=g_) for w_, sp_, g_ in zip(s.Waterbody, s._sp, s.geometry))
    return ev, wa



VA_DAILY = "https://dwr.virginia.gov/fishing/trout-stocking-schedule/"
def _va_dated():
    """Virginia DWR's Daily Trout Stocking Schedule and its archive (2016 on; date, county, the water with its stretch
    in brackets, species; no counts), the last STOCK_YEARS years, a year a request. A water on DWR's stocked trout reach
    of the same name (its "Waterbody", stretch words included), else on NHD's lines of its name in its county."""
    rows = []
    for y in range(THIS_YEAR - STOCK_YEARS + 1, THIS_YEAR + 1):
        key = f"va-daily-stocking-{y}"
        def fetch_(y=y):
            r = netfetch.get(VA_DAILY, headers=UA, timeout=(20, 180),
                             params={"start_date": f"01/01/{y}", "end_date": f"12/31/{y}"})
            t = r.text[r.text.find('id="stocking-table"'):]
            t = t[:t.find("</table>")]
            out = []
            for tr in re.findall(r"<tr>(.*?)</tr>", t, re.S)[1:]:
                td = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
                if len(td) < 5:
                    continue
                txt = [html.unescape(re.sub(r"<[^>]*>", " ", x)).strip() for x in td]
                sp = [html.unescape(x).strip() for x in re.findall(r"<li>(.*?)</li>", td[4], re.S)]
                out.append([txt[0], txt[1], re.sub(r"\s*\[[^\]]*\]", "", txt[2]).strip(), ", ".join(sp)])
            if not out and "stocking-table" not in r.text:
                raise RuntimeError("Virginia's stocking schedule: no table on the page")
            return {"rows": out}
        try:
            d = netfetch.fresh_copy(key, 1 if y == THIS_YEAR else 60) or netfetch.last_good(
                key, fetch_, f"Virginia DWR's daily stocking schedule ({y})")
        except netfetch.NetworkDown:
            raise
        except (RuntimeError, requests.RequestException, ValueError) as e:
            print(f"NOTE: Virginia DWR's daily stocking schedule for {y} not read ({netfetch._short(e)})")
            continue
        rows += d["rows"]
    if not rows:
        return []
    t = pd.DataFrame(rows, columns=["day", "county", "where", "species"])
    t["date"] = pd.to_datetime(t.day, format="%B %d, %Y", errors="coerce").dt.strftime("%Y-%m-%d")
    t = t[t["date"].notna() & t["where"].str.strip().ne("")]
    reach = fetch("va_stock_reaches_sp", f"{VA}/DWR_Stocked_Trout_Reaches/FeatureServer/0",
                  fields="Waterbody,Designation,StockSched,RainbowTrout,BrownTrout,BrookTrout")
    line = {}
    if len(reach):
        for n_, g_ in reach.groupby(reach.Waterbody.fillna("").str.strip().str.lower()):
            line[n_] = shapely.line_merge(g_.union_all())
    t = t.assign(water=t["where"].str.replace(r"\s*\(.*?\)", "", regex=True).str.strip(),
                 geometry=[line.get(w_.strip().lower()) for w_ in t["where"]], towns=[[]] * len(t),
                 county=[[re.sub(r"(?i)\s+county$", "", c_).strip()] for c_ in t.county], number=np.nan)
    return _dated(t, "51", "VA:stocked", "Virginia DWR's daily stocking schedule (per water)", "VA DWR", "VA DWR stocking")


# ---- West Virginia (2026-12-03: a quarter of the Lexington map, which read no West Virginia trout water) ----
WV_STOCKED = ("https://services9.arcgis.com/SQbkdxLkuQJuLGtx/ArcGIS/rest/services/West_Virginia_Stocked_Trout_Streams/"
              "FeatureServer/33")
WV_DIST = "https://services6.arcgis.com/cGI8zn9Oo7U9dF6z/arcgis/rest/services/WV_NHD_TroutDistribution/FeatureServer/0"
WV_DAILY = ("https://docs.google.com/spreadsheets/d/1jSvuo0wXsiUPg0Qppb_XGDqe4SqPP8KRQXIYytCkgHY/gviz/tq"
            "?tqx=out:csv&sheet=Sheet1")
WV_CODES = {"BA": "once in January and once in March", "BW": "twice a month February to April and once in May",
            "BW-F": "twice a month February to April, once in May and twice in October",
            "BW-Q": "twice a month February to April and once in May", "M": "once a month February to May",
            "M-F": "once a month February to May and twice in October", "MJ": "once a month January to April",
            "MJ-F": "once a month January to April and twice in October", "Q": "once in March",
            "RR": "twice each spring by railroad", "W": "every week March to May, from January",
            "W-F": "every week March to May, from January, and twice in October", "Y": "once in April",
            "XBW-F": "twice a month February to April, once in May and twice in October", "V": "on a varying schedule"}
def _wv():
    """WVDNR's stocked trout streams (lines with the stretch stocked, its counties and its stocking frequency: the
    state's list), and its daily list of the waters stocked each day (a public sheet behind wvdnr.gov/fishing/fish-
    stocking; January 2025 on; the water and its stretch in words, no counts or species): each day's water on the
    stocked line of its name (the stretch in its parentheses where the line's extent names it), else NHD's lines of its
    name in the line's counties."""
    wa = []
    # wild trout water (2026-12-03): WVDNR's trout distribution on NHDPlus reaches, the verified and high-likelihood
    # ones (its "good likelihood" reaches are a model's guess and left out); and its regulation streams it does not stock
    # (catch-and-release, fly-fishing only: Seneca, Red, Otter, Tea creeks ...), wild trout water
    w = fetch("wv_trout_dist", WV_DIST, where="w_TRT_vali IN (1, 2)", fields="GNIS_NAME,w_TRT_vali")
    if len(w):
        wa.append(_waters(w, w.GNIS_NAME, ["Wild trout water (WVDNR's trout distribution, "
                                            + ("verified" if str(v) == "1" else "high likelihood") + ")" for v in w.w_TRT_vali]))
    s = fetch("wv_stocked", WV_STOCKED, fields="Name,StockCode,StockExtent,County_1,County_2,County_3,RegType")
    if not len(s):
        return [], wa
    ns = s[s.StockCode.fillna("").eq("NS")]
    if len(ns):
        wa.append(_waters(ns, ns.Name, ["Wild trout stream, " + str(r).lower() + ", not stocked (WVDNR)" for r in ns.RegType.fillna("special regulation")]))
    s = s[s.StockCode.fillna("").ne("NS") & s.StockCode.fillna("").ne("MD")]
    how = [WV_CODES.get(str(c).strip(), "") for c in s.StockCode]
    lab = ["WVDNR stocked trout stream" + (f", stocked {h}" if h else "") + (f": {e}" if isinstance(e, str) and e.strip() else "")
           for h, e in zip(how, s.StockExtent)]
    _stocked(s, s.Name, "WV", [l_ + " (WVDNR)" for l_ in lab])
    _lists.extend(dict(state="WV", source="WVDNR's stocked trout streams", year=THIS_YEAR, water=str(n_).strip(),
                       where=str(e_ or n_), species="trout", geometry=g_) for n_, e_, g_ in zip(s.Name, s.StockExtent, s.geometry))
    ev = [_ev(s, "WVDNR stocking", s.Name, THIS_YEAR, True, lab)]
    key = "wv-daily-stocking"
    try:
        d = netfetch.fresh_copy(key, 1) or netfetch.last_good(key, lambda: {"csv": netfetch.get(
            WV_DAILY, headers=UA, timeout=(20, 120)).text}, "WVDNR's daily stocking list")
    except netfetch.NetworkDown:
        raise
    except (requests.RequestException, ValueError) as e:
        print(f"NOTE: WVDNR's daily stocking list not read ({netfetch._short(e)})")
        return ev, wa
    t = pd.read_csv(io.StringIO(d["csv"]), usecols=[0, 1], names=["day", "waters"], header=0, dtype=str)
    rows = [(dd, w_.strip()) for dd, ws in zip(t.day, t.waters.fillna("")) for w_ in str(ws).splitlines() if w_.strip()]
    if not rows:
        return ev, wa
    t = pd.DataFrame(rows, columns=["day", "where"])
    t["date"] = pd.to_datetime(t.day, format="%m/%d/%Y", errors="coerce").dt.strftime("%Y-%m-%d")
    t = t[t["date"].notna()]
    nm = s.Name.fillna("").str.strip().str.lower()
    def place(where):
        base = re.sub(r"\s*\(.*?\)", "", where).strip().lower()
        g_ = s[nm == base]
        m = re.search(r"\((.*?)\)", where)
        if m and len(g_) > 1:
            w_ = g_[g_.StockExtent.fillna("").str.contains(re.escape(m.group(1).split()[0]), case=False)]
            g_ = w_ if len(w_) else g_
        return (shapely.line_merge(g_.union_all()) if len(g_) else None,
                sorted({c for c in g_[["County_1", "County_2", "County_3"]].values.ravel() if isinstance(c, str) and c}))
    pc = {w_: place(w_) for w_ in t["where"].unique()}
    t = t.assign(water=t["where"].str.replace(r"\s*\(.*?\)", "", regex=True).str.strip(),
                 geometry=[pc[w_][0] for w_ in t["where"]], county=[pc[w_][1] for w_ in t["where"]],
                 towns=[[]] * len(t), species="", number=np.nan)
    return ev + _dated(t, "54", "WV", "WVDNR's daily stocking list (per water)", "WVDNR", "WVDNR stocking"), wa


# ---- Massachusetts, Rhode Island, Maryland, South Carolina (2026-12-03: parts of the NE CT, SE PA, western NC and
# north Georgia maps whose states were never read) ----
MA_STOCK = "https://services1.arcgis.com/7iJyYTjCtKsZS1LR/arcgis/rest/services/StockedFish_View/FeatureServer/0"
MA_CODES = {"RT": "rainbow trout", "BT": "brown trout", "BK": "brook trout", "TT": "tiger trout"}
def _ma():
    """MassWildlife's trout stocking report (the table behind mass.gov/trout: water and town, species, date stocked;
    the season's stockings), each water on NHD's lines of its name in its town."""
    try:
        r = netfetch.get(f"{MA_STOCK}/query", headers=UA, timeout=(20, 120), params=dict(
            where="1=1", outFields="Waterbody,Town,Species,Stocked_Date", returnGeometry="false", f="json",
            resultRecordCount=5000))
        rows = [f["attributes"] for f in r.json().get("features", [])]
    except netfetch.NetworkDown:
        raise
    except (requests.RequestException, ValueError) as e:
        print(f"NOTE: MassWildlife's stocking report not read ({netfetch._short(e)})")
        return [], _ma_cfr()
    if not rows:
        return [], _ma_cfr()
    t = pd.DataFrame(rows)
    t["date"] = pd.to_datetime(t.Stocked_Date, unit="ms", errors="coerce").dt.strftime("%Y-%m-%d")
    t = t[t["date"].notna()]
    t = t.assign(water=t.Waterbody.fillna("").str.replace(r"\s+-\s+[^-]*$", "", regex=True).str.strip(),
                 where=t.Waterbody, towns=[[x] for x in t.Town.fillna("")], county=[[]] * len(t), geometry=None,
                 species=t.Species.map(lambda v: MA_CODES.get(str(v).strip(), str(v))), number=np.nan)
    return _dated(t, "25", "MA", "MassWildlife's trout stocking report (per water)", "MassWildlife", "MassWildlife stocking"), _ma_cfr()


MA_CFR = "https://arcgisserver.digital.mass.gov/arcgisserver/rest/services/AGOL/DFW_CFR/FeatureServer/0"
def _ma_cfr():
    """MassWildlife's Coldwater Fisheries Resources: waters where coldwater fish (brook, brown and rainbow trout,
    landlocked salmon and others) are born or use for a life stage (321 CMR 5.02), wild coldwater water."""
    c = fetch("ma_cfr", MA_CFR, fields="STREAMNAME")
    return [_waters(c, c.STREAMNAME, "Coldwater fisheries resource: wild coldwater fish reproduce (MassWildlife)")] if len(c) else []


RI_WATERS = "https://risegis.ri.gov/hosting/rest/services/RIDEM/surface_water/FeatureServer/0"
def _ri():
    """RIDEM's rivers layer marks the trout-stocked ones (Trout = Yes): its stocked list (no dates; RIDEM's stocking
    pages refuse automated reading)."""
    s = fetch("ri_trout_rivers", RI_WATERS, where="Trout = 'Yes'", fields="NAME")
    if not len(s):
        return [], []
    _stocked(s, s.NAME, "RI", "a RIDEM trout-stocked river (RIDEM)")
    _lists.extend(dict(state="RI", source="RIDEM's trout-stocked rivers", year=THIS_YEAR, water=str(n_).strip(),
                       where=str(n_), species="trout", geometry=g_) for n_, g_ in zip(s.NAME, s.geometry))
    return [_ev(s, "RIDEM stocking", s.NAME, THIS_YEAR, True, "stocked with trout (RIDEM)")], []


MD_API = "https://webapps02.dnr.state.md.us/DNRTroutStockingAPI/api/RecentStockings"
MD_LINES = "https://dnr.geodata.md.gov/dnrdata/rest/services/Fisheries/TroutStockingActivities/MapServer/1"
def _md():
    """Maryland DNR's trout stockings (its stocking API: each stocking this year with the date, number and species), on
    DNR's own line of the stocked location (by its location ID), else NHD's lines of the water in its county."""
    key = "md-trout-stocking"
    try:
        d = netfetch.fresh_copy(key, 1) or netfetch.last_good(key, lambda: {"rows": netfetch.get(
            MD_API, headers=UA, timeout=(20, 120)).json()}, "Maryland DNR's trout stockings")
    except netfetch.NetworkDown:
        raise
    except (requests.RequestException, ValueError) as e:
        print(f"NOTE: Maryland DNR's trout stockings not read ({netfetch._short(e)})")
        return [], _md_waters()
    t = pd.DataFrame(d["rows"])
    if not len(t):
        return [], _md_waters()
    ln = fetch("md_trout_lines", MD_LINES, fields="FKintLocationID,LOCATION")
    line = {} if not len(ln) else {k_: shapely.line_merge(g_.union_all()) for k_, g_ in ln.groupby("FKintLocationID")}
    t = t.assign(date=pd.to_datetime(t.ActivityDate, errors="coerce").dt.strftime("%Y-%m-%d"), where=t.LOCATION,
                 water=t.LOCATION.fillna("").str.replace(r"\s*[-(].*$", "", regex=True).str.strip(),
                 geometry=[line.get(k_) for k_ in t.FKintLocationID], towns=[[]] * len(t),
                 county=[[c_] for c_ in t.County.fillna("")],
                 species=t.Species.fillna("").map(lambda v: ", ".join(
                     {"Rainbow": "rainbow trout", "Golden": "golden rainbow trout", "Brown": "brown trout",
                      "Brook": "brook trout"}.get(x.strip(), x.strip()) for x in str(v).split("/") if x.strip())),
                 number=pd.to_numeric(t.NumOfFish, errors="coerce"))
    return _dated(t[t["date"].notna()], "24", "MD", "Maryland DNR's trout stockings (per water)", "MD DNR",
                  "MD DNR stocking"), _md_waters()


MD_USE = "https://mde.geodata.md.gov/mdedata/rest/services/WSA_Water_Quality/MD_UseClasses/MapServer/1"
MD_SHEDS = "https://services.arcgis.com/njFNhDsUCentVYJW/arcgis/rest/services/CRMT_Trout_26Update/FeatureServer/0"
MD_FMA = "https://dnr.geodata.md.gov/dnrdata/rest/services/Biota/FisheriesManagementAreas/FeatureServer/3"
def _md_waters():
    """Maryland's trout waters: MDE's designated uses (Use III, nontidal cold water: natural trout waters; Use IV,
    recreational trout waters: stocked or holdover), DNR's wild trout watersheds by species (HUC12 areas: brook, brown,
    rainbow; read as a patch is, patch_own), and DNR's trout management areas (catch and return, delayed harvest,
    trophy trout, zero creel)."""
    wa = []
    u = fetch("md_use_trout", MD_USE, where="Des_Use IN ('III', 'III-P', 'IV', 'IV-P')", fields="Stream_Name,Des_Use")
    if len(u):
        nat = u.Des_Use.fillna("").str.startswith("III")
        wa.append(_waters(u, u.Stream_Name, np.where(nat, "Natural trout water, Use III (MDE)",
                                                     "Recreational trout water, Use IV (MDE)")))
    w = fetch("md_trout_sheds", MD_SHEDS, fields="Brook_Trou,Wild_Brown,Wild_Rainb")
    if len(w):
        y = lambda c: w[c].fillna("").astype(str).str.strip().str.upper().eq("Y")
        sp = [", ".join(n for n, v in (("brook", b), ("brown", r_), ("rainbow", rb)) if v) for b, r_, rb in
              zip(y("Brook_Trou"), y("Wild_Brown"), y("Wild_Rainb"))]
        k = np.array([bool(x) for x in sp])
        if k.any():
            wa.append(_waters(w[k], "Maryland DNR wild trout watershed",
                              [f"Wild trout watershed ({x} trout) (MD DNR)" for x, kk in zip(sp, k) if kk],
                              brook=y("Brook_Trou")[k].values))
    f = fetch("md_trout_fma", MD_FMA, fields="LOCATION,TYPE")
    if len(f):
        f = f[f.TYPE.fillna("").str.contains("Catch|Delayed|Trophy|Zero Creel|Put", case=False)]
        wa.append(_waters(f, f.LOCATION.fillna("").str.replace(r"\s*[-(].*$", "", regex=True),
                          [f"Trout management area: {t_} (MD DNR)" for t_ in f.TYPE]))
    return wa



NJ_FW = "https://services1.arcgis.com/QWdNfRs7lkPq4g4Q/arcgis/rest/services"
NJ_SWQS = "https://mapsdep.nj.gov/arcgis/rest/services/Features/Hydrography/MapServer/7"
def _nj():
    """New Jersey (2026-12-03: no map reaches it yet; se_pa stops at the state line, but a map that crosses it reads
    it): NJ Fish & Wildlife's wild trout streams (native brook trout, wild brown trout enhancement, several wild trout
    species), trout conservation and catch-and-release areas (its fishing regulation streams), NJDEP's trout production
    and trout maintenance water classes (N.J.A.C. 7:9B), and its trout-stocked streams with the season's schedule
    (planned dates and the number of trout; dep.nj.gov's own pages refuse automated reading)."""
    wa = []
    r = fetch("nj_reg_streams", f"{NJ_FW}/Freshwater_Fishing_Regulation_Streams/FeatureServer/9",
              where="CLASS LIKE 'Wild Trout%' OR CLASS = 'Trout Conservation Area' OR CLASS = 'Catch and Release Area'",
              fields="STREAM,GNIS_NAME,CLASS")
    if len(r):
        wa.append(_waters(r, r.GNIS_NAME.fillna(r.STREAM), [f"{c} (NJ Fish & Wildlife)" for c in r.CLASS],
                          brook=r.CLASS.fillna("").str.contains("Brook").values))
    q = fetch("nj_swqs_trout", NJ_SWQS, where="CATEGORY LIKE '%-TP%' OR CATEGORY LIKE '%-TM%'", fields="NAMECK,CATEGORY")
    if len(q):
        tp = q.CATEGORY.fillna("").str.contains("-TP")
        wa.append(_waters(q, q.NAMECK, np.where(tp, "Trout production water: trout spawn or nurse here (NJDEP class)",
                                                "Trout maintenance water: supports trout all year (NJDEP class)")))
    s_ = fetch("nj_stocked", f"{NJ_FW}/Trout_Stocked_Streams_in_New_Jersey/FeatureServer/51", fields="NAME,GNIS_NAME,STREAM_ID")
    if not len(s_):
        return [], wa
    _stocked(s_, s_.GNIS_NAME.fillna(s_.NAME), "NJ", "a NJ Fish & Wildlife trout-stocked stream (NJ Fish & Wildlife)")
    _lists.extend(dict(state="NJ", source="NJ Fish & Wildlife's trout-stocked streams", year=THIS_YEAR,
                       water=str(g_ or n_).strip(), where=str(n_), species="trout", geometry=geo)
                  for n_, g_, geo in zip(s_.NAME, s_.GNIS_NAME, s_.geometry))
    ev = [_ev(s_, "NJ F&W stocking", s_.GNIS_NAME.fillna(s_.NAME), THIS_YEAR, True, "stocked with trout (NJ Fish & Wildlife)")]
    try:
        rq = netfetch.get(f"{NJ_FW}/Trout_Stocked_Streams_in_New_Jersey/FeatureServer/53/query", headers=UA, timeout=(20, 120),
                          params=dict(where="1=1", outFields="PERIOD,DATES,NUM_TROUT,STREAM_ID", f="json", resultRecordCount=5000))
        sch = pd.DataFrame([f_["attributes"] for f_ in rq.json().get("features", [])])
    except netfetch.NetworkDown:
        raise
    except (requests.RequestException, ValueError) as e:
        print(f"NOTE: NJ Fish & Wildlife's stocking schedule not read ({netfetch._short(e)})")
        return ev, wa
    if not len(sch):
        return ev, wa
    line = {k_: (shapely.line_merge(g_.union_all()), str(g_.GNIS_NAME.iloc[0] or g_.NAME.iloc[0]), str(g_.NAME.iloc[0]))
            for k_, g_ in s_.groupby("STREAM_ID")}
    sch["date"] = pd.to_datetime(sch.DATES, format="%m/%d/%Y", errors="coerce")
    sch = sch[sch["date"].notna() & (sch["date"].dt.date <= dt.date.today()) & sch.STREAM_ID.isin(line.keys())]
    if not len(sch):
        return ev, wa
    t = pd.DataFrame(dict(date=sch["date"].dt.strftime("%Y-%m-%d").values,
                          geometry=[line[k_][0] for k_ in sch.STREAM_ID], water=[line[k_][1] for k_ in sch.STREAM_ID],
                          where=[line[k_][2] for k_ in sch.STREAM_ID], towns=[[]] * len(sch), county=[[]] * len(sch),
                          species="", number=pd.to_numeric(sch.NUM_TROUT, errors="coerce").values))
    return ev + _dated(t, "34", "NJ", "NJ Fish & Wildlife's stocking schedule (per water, planned dates)",
                       "NJ Fish & Wildlife", "NJ F&W stocking", planned=True), wa


# ---- Montana, Colorado (2026-12-03: the user's states no map reaches yet, read by state so a map there has them) ----
MT_PLANTS = "https://services3.arcgis.com/Cdxz8r11hT0MGzg1/arcgis/rest/services/FISH_PLANTS/FeatureServer/0"
def _mt():
    """Montana FWP's fish stocking records (its "Montana Fish Stocking Locations": every stocking since 1923 at its
    site, with the date, species and strain, number and size; all species kept, stock_events), the last STOCK_YEARS
    years: each water's stocking sites."""
    y0 = THIS_YEAR - STOCK_YEARS + 1
    p = fetch(f"mt_plants_{y0}", MT_PLANTS, where=f"PLANTDATE >= DATE '{y0}-01-01'",
              fields="WATERBODY,SPECIES,STRAIN,PLANTDATE,NUMFISH,FISHSIZE,LOCCOMMENT")
    if not len(p):
        return [], []
    d = pd.to_datetime(pd.to_numeric(p.PLANTDATE, errors="coerce"), unit="ms", errors="coerce")
    t = p.assign(date=d.dt.strftime("%Y-%m-%d"), water=p.WATERBODY.fillna("").map(_plain_name), where=p.WATERBODY,
                 species=(p.SPECIES.fillna("") + np.where(p.STRAIN.fillna("").ne(""), " (" + p.STRAIN.fillna("") + ")", "")),
                 number=pd.to_numeric(p.NUMFISH, errors="coerce"), towns=[[]] * len(p), county=[[]] * len(p))
    t = t[t["date"].notna()]
    return _dated(t, "30", "MT", "Montana FWP's fish stocking records (per water)", "Montana FWP", "MT FWP stocking"), []


CO_ATLAS = "https://ndismaps.nrel.colostate.edu/arcgis/rest/services/FishingAtlas2025/NonDisplay2025/MapServer/0"
CO_WEEKLY = "https://cpw.state.co.us/activities/fishing/fishing-awards-and-records/fish-stocking-report"
def _co():
    """Colorado Parks and Wildlife: the Fishing Atlas's fishing spots marked stocked (catchable or sub-catchable trout:
    CPW's list, no dates), and CPW's weekly trout stocking report (the waters stocked each week, ~10" catchable trout;
    no counts; kept a week a build, _kept_weeks), placed at the report's own Atlas spot. CPW publishes no per-stocking
    counts or species (its yearly distribution schedule is a scanned PDF)."""
    a = fetch("co_atlas_spots", CO_ATLAS, fields="UNI_ID,FA_NAME,DOW_NAME,COUNTYNAME,STOCKED")
    if not len(a):
        return [], []
    st_ = a[a.STOCKED.fillna("").str.contains("trout|catchable", case=False)]
    st_ = st_[~st_.FA_NAME.fillna(st_.DOW_NAME).fillna("").map(_is_lake)]
    if len(st_):
        nm = st_.FA_NAME.fillna(st_.DOW_NAME)
        _stocked(st_, nm, "CO", [f"stocked with {str(x).lower()} (CPW's Fishing Atlas) (CPW)" for x in st_.STOCKED])
        _lists.extend(dict(state="CO", source="CPW's Fishing Atlas stocked waters", year=THIS_YEAR, water=str(n_),
                           where=str(n_), species="trout", geometry=g_) for n_, g_ in zip(nm, st_.geometry))
    rows = []
    try:
        h = netfetch.get(CO_WEEKLY, headers=UA, timeout=(20, 120)).text
        h = h[h.find("<tbody"):]
        for w_, dd, v in re.findall(r"<tr>\s*<th>(.*?)</th>.*?(\d{1,2}/\d{1,2}/\d{4}).*?value=(\d+)", h, re.S):
            m_, d_, y_ = dd.split("/")
            rows.append(dict(date=f"{y_}-{int(m_):02d}-{int(d_):02d}", where=html.unescape(w_).strip(), uni=int(v)))
    except netfetch.NetworkDown:
        raise
    except (requests.RequestException, ValueError) as e:
        print(f"NOTE: CPW's weekly trout stocking report not read ({netfetch._short(e)}); the weeks kept before are used")
    t = _kept_weeks("co-weekly-stocking", rows)
    if not len(t):
        return [], []
    spot = {int(u): g_ for u, g_ in zip(a.UNI_ID, a.geometry) if pd.notna(u)}
    t = t.assign(water=t["where"], geometry=[spot.get(int(u)) for u in t.uni], towns=[[]] * len(t), county=[[]] * len(t),
                 species="", number=np.nan)
    return _dated(t, "08", "CO", "CPW's weekly trout stocking report (per water)", "CPW", "CPW stocking"), []


# ---- Utah, Nevada, New Mexico, Arizona, New Hampshire, Kentucky (2026-12-03: the user's states no map reaches yet) ----
UT_REPORT = "https://dwrapps.utah.gov/fishstocking/Fish"
UT_WORDS = {"CR": "Creek", "R": "River", "RES": "Reservoir", "L": "Lake", "FK": "Fork", "N": "North", "S": "South",
            "E": "East", "W": "West", "MID": "Middle", "LT": "Little", "BR": "Branch", "PD": "Pond", "SPR": "Spring"}
def _ut():
    """Utah DWR's fish stocking report (a page a year: water, county, species, number, length, date stocked; 2002 on),
    the last STOCK_YEARS years, each water on NHD's lines of its name in its county (Utah abbreviates: "MILL CR",
    "PROVO R")."""
    rows = []
    for y in range(THIS_YEAR - STOCK_YEARS + 1, THIS_YEAR + 1):
        key = f"ut-stocking-{y}"
        def fetch_(y=y):
            h = netfetch.get(UT_REPORT, headers=UA, params={"y": y}, timeout=(20, 180)).text
            out = []
            for tr in re.findall(r'<tr class="table\d">(.*?)</tr>', h, re.S):
                c = dict(re.findall(r'<td class="(\w+)"[^>]*>(.*?)</td>', tr, re.S))
                if c.get("watername"):
                    out.append([html.unescape(c.get(k, "")).strip() for k in ("watername", "county", "species", "quantity",
                                                                              "length", "stockdate")])
            return {"rows": out}
        try:
            d = netfetch.fresh_copy(key, 1 if y == THIS_YEAR else 60) or netfetch.last_good(key, fetch_, f"Utah DWR's stocking report ({y})")
        except netfetch.NetworkDown:
            raise
        except (requests.RequestException, ValueError) as e:
            print(f"NOTE: Utah DWR's stocking report for {y} not read ({netfetch._short(e)})")
            continue
        rows += d["rows"]
    if not rows:
        return [], []
    t = pd.DataFrame(rows, columns=["where", "county", "species", "number", "length", "day"])
    t["date"] = pd.to_datetime(t.day, format="%m/%d/%Y", errors="coerce").dt.strftime("%Y-%m-%d")
    t = t[t["date"].notna()]
    t = t.assign(water=[" ".join(UT_WORDS.get(w_, w_.title()) for w_ in str(n_).split()) for n_ in t["where"]],
                 county=[[c_.title()] for c_ in t.county], towns=[[]] * len(t), geometry=None,
                 number=pd.to_numeric(t.number.str.replace(",", ""), errors="coerce"), species=t.species.str.title())
    return _dated(t, "49", "UT", "Utah DWR's fish stocking report (per water)", "Utah DWR", "UDWR stocking"), []


NV_WATERS = "https://www.ndow.org/wp-json/wp/v2/waters"
def _nv():
    """NDOW's stocking updates (each water's page on ndow.org keeps its stockings: number, species, length, date;
    read through the site's public API, 100 waters a request), each water on NHD's lines of its name in the study
    area's Nevada part (the API gives no county)."""
    key = "nv-stocking-updates"
    def fetch_():
        out, page = [], 1
        while True:
            r = netfetch.get(NV_WATERS, headers=UA, timeout=(20, 120), params={"per_page": 100, "page": page,
                                                                                "_fields": "title,acf.stocking_updates"})
            if r.status_code == 400:
                break
            w = r.json()
            if not w:
                break
            for x in w:
                for u in ((x.get("acf") or {}).get("stocking_updates") or []):
                    out.append([html.unescape((x.get("title") or {}).get("rendered", "")), u.get("date_stocked"), u.get("species"),
                                u.get("stocked"), u.get("inches")])
            if page >= int(r.headers.get("X-WP-TotalPages", page)):
                break
            page += 1
            time.sleep(1)
        return {"rows": out}
    try:
        d = netfetch.fresh_copy(key, 1) or netfetch.last_good(key, fetch_, "NDOW's stocking updates")
    except netfetch.NetworkDown:
        raise
    except (requests.RequestException, ValueError) as e:
        print(f"NOTE: NDOW's stocking updates not read ({netfetch._short(e)})")
        return [], []
    if not d["rows"]:
        return [], []
    t = pd.DataFrame(d["rows"], columns=["where", "day", "species", "number", "inches"])
    t["date"] = pd.to_datetime(t.day.astype(str), format="%Y%m%d", errors="coerce").dt.strftime("%Y-%m-%d")
    t = t[t["date"].notna()]
    t = t.assign(water=t["where"], geometry=None, towns=[[]] * len(t), county=[[]] * len(t),
                 number=pd.to_numeric(t.number, errors="coerce"))
    return _dated(t, "32", "NV", "NDOW's stocking updates (per water)", "NDOW", "NDOW stocking"), []


NM_STREAMS = "https://services2.arcgis.com/CjbW1bVhK4dB3WOa/arcgis/rest/services/FishingStreams/FeatureServer/0"
def _nm():
    """NMDGF's fishing streams with their management (put-and-take, put-grow-and-take, wild with supplemental stocking:
    stocked; wild: wild trout water). Its weekly stocking report PDFs (2020 on) wait for a map in New Mexico."""
    f = fetch("nm_fishing_streams", NM_STREAMS, fields="Name_NHD,Management1,Management2,Management3")
    if not len(f):
        return [], []
    m = f[["Management1", "Management2", "Management3"]].fillna("").astype(str)
    stocked = m.isin(["PT", "PGT", "WPGT", "WSS"]).any(axis=1)
    wild = m.isin(["W", "WPGT", "WSS"]).any(axis=1)
    wa = [_waters(f[wild], f.Name_NHD[wild], "Wild trout water (NMDGF)")] if wild.any() else []
    s_ = f[stocked]
    if len(s_):
        _stocked(s_, s_.Name_NHD, "NM", "a NMDGF stocked trout stream (NMDGF)")
        _lists.extend(dict(state="NM", source="NMDGF's stocked fishing streams", year=THIS_YEAR, water=str(n_), where=str(n_),
                           species="trout", geometry=g_) for n_, g_ in zip(s_.Name_NHD, s_.geometry))
    return [], wa


AZ_WATERS = ("https://utility.arcgis.com/usrsvcs/servers/a463165bec8d46a1927bcd8c3788aa19/rest/services/NEW_fishingWaters/"
             "FeatureServer/7")
def _az():
    """AZGFD's fishing waters (points: stocked or not, the stocking in words, wild or stocked trout); its stocking
    schedule's pages refuse automated reading, so no dates."""
    a = fetch("az_fishing_waters", AZ_WATERS, fields="Water_Name,Stocking,Stocking_Details,Wild_or_Stocked_Trout_Challenge")
    if not len(a):
        return [], []
    s_ = a[a.Stocking.fillna("").str.strip().str.lower().eq("yes") & ~a.Water_Name.fillna("").map(_is_lake)]
    if len(s_):
        _stocked(s_, s_.Water_Name, "AZ", [f"stocked (AZGFD)" + (f": {re.sub(r'<[^>]*>', ' ', str(x)).strip()[:160]}"
                                                                if isinstance(x, str) and x.strip() else "") for x in s_.Stocking_Details])
        _lists.extend(dict(state="AZ", source="AZGFD's stocked fishing waters", year=THIS_YEAR, water=str(n_), where=str(n_),
                           species="trout", geometry=g_) for n_, g_ in zip(s_.Water_Name, s_.geometry))
    return [], []


NH_STOCK = "https://services8.arcgis.com/hg1B9Egwk1I5p300/arcgis/rest/services/FishStocking_view/FeatureServer"
NH_CODES = {"EBT": "brook trout", "RT": "rainbow trout", "BT": "brown trout", "LLS": "landlocked salmon", "TT": "tiger trout",
            "LT": "lake trout"}
def _nh():
    """NH Fish and Game's stocking report (its stocking map's data: each stocking card, the water and town, the date,
    and each species' number and age class; this season), on its own stocked stream lines (by water and town)."""
    ln = fetch("nh_stocked_streams", f"{NH_STOCK}/2", fields="BOW_TOWN,BOW,TOWN,GNIS_Name")
    def table(i):
        out, off = [], 0
        while True:
            r = netfetch.get(f"{NH_STOCK}/{i}/query", headers=UA, timeout=(20, 120), params=dict(
                where="1=1", outFields="*", f="json", resultOffset=off, resultRecordCount=1000)).json()
            out += [f_["attributes"] for f_ in r.get("features", [])]
            if not r.get("exceededTransferLimit"):
                return out
            off += 1000
    key = "nh-stocking-cards"
    try:
        d = netfetch.fresh_copy(key, 1) or netfetch.last_good(key, lambda: {"cards": table(4), "fish": table(5)},
                                                              "NH Fish and Game's stocking report")
    except netfetch.NetworkDown:
        raise
    except (requests.RequestException, ValueError) as e:
        print(f"NOTE: NH Fish and Game's stocking report not read ({netfetch._short(e)})")
        return [], []
    c, f = pd.DataFrame(d["cards"]), pd.DataFrame(d["fish"])
    if not len(c) or not len(f):
        return [], []
    t = f.merge(c, left_on="stockcardguid", right_on="GlobalID", how="inner", suffixes=("", "_c"))
    line = {} if not len(ln) else {k_: (shapely.line_merge(g_.union_all()), str(g_.GNIS_Name.iloc[0] or g_.BOW.iloc[0]))
                                   for k_, g_ in ln.groupby("BOW_TOWN")}
    t = t.assign(date=pd.to_datetime(t.STOCK_DATE, unit="ms", errors="coerce").dt.strftime("%Y-%m-%d"),
                 where=t.BOW.fillna("") + " (" + t.TOWN.fillna("") + ")",
                 water=[line.get(k_, (None, b_))[1] for k_, b_ in zip(t.BOW_TOWN, t.BOW)],
                 geometry=[line.get(k_, (None,))[0] for k_ in t.BOW_TOWN], towns=[[x] for x in t.TOWN.fillna("")],
                 county=[[x] for x in t.COUNTY.fillna("")], species=t.SPECIES.map(lambda v: NH_CODES.get(str(v), str(v))),
                 number=pd.to_numeric(t.FISH_NUMBER, errors="coerce"))
    return _dated(t[t["date"].notna()], "33", "NH", "NH Fish and Game's stocking report (per water)", "NH Fish and Game",
                  "NHFG stocking"), []


KY_MAPS = {2025: "1w2nRfFaOcYg6aY_6AD8BuiceufgpK1k", 2024: "16l089BVyi0jcsaL1OZ_vuAOvl32-Kvo"}
def _ky():
    """KDFWR's fish stocking maps (a public Google My Maps a year: each stocking site with the year's number of each
    species, every species; its dated monthly trout pages refuse automated reading), the newest years: trout sites
    are stocked water with the year's counts (a site's count over the reaches its water's sites are read on)."""
    import xml.etree.ElementTree as ET
    rows = []
    for y, mid in sorted(KY_MAPS.items()):
        if y <= THIS_YEAR - STOCK_YEARS:
            continue
        key = f"ky-stocking-{y}"
        try:
            d = netfetch.fresh_copy(key, 30) or netfetch.last_good(key, lambda mid=mid: {"kml": netfetch.get(
                f"https://www.google.com/maps/d/kml?mid={mid}&forcekml=1", headers=UA, timeout=(20, 180)).text},
                f"KDFWR's stocking map ({y})")
        except netfetch.NetworkDown:
            raise
        except (requests.RequestException, ValueError) as e:
            print(f"NOTE: KDFWR's stocking map for {y} not read ({netfetch._short(e)})")
            continue
        ns = {"k": "http://www.opengis.net/kml/2.2"}
        for pm in ET.fromstring(d["kml"].encode()).iter("{http://www.opengis.net/kml/2.2}Placemark"):
            nm = (pm.findtext("k:name", default="", namespaces=ns) or "").strip()
            co = (pm.findtext(".//k:coordinates", default="", namespaces=ns) or "").strip().split(",")
            for dt_ in pm.iter("{http://www.opengis.net/kml/2.2}Data"):
                n_ = pd.to_numeric(str(dt_.findtext("k:value", default="", namespaces=ns)).replace(",", ""), errors="coerce")
                if len(co) >= 2 and n_ == n_ and n_ > 0 and dt_.get("name") not in ("Latitude", "Longitude"):
                    rows.append(dict(year=y, where=nm, species=dt_.get("name"), number=n_, x=float(co[0]), y=float(co[1])))
    if not rows:
        return [], []
    t = pd.DataFrame(rows)
    _events.extend(dict(state="KY", source="KDFWR's stocking maps", water=r_.where.split(":")[0].strip(), where=r_.where,
                        date=str(r_.year), species=r_.species, number=r_.number) for r_ in t.itertuples())
    t = t[t.species.map(lambda v: bool(_spp_named(v)))]
    t = t[~t["where"].str.split(":").str[0].map(_is_lake)]
    if not len(t):
        return [], []
    g = gpd.GeoDataFrame(t, geometry=gpd.points_from_xy(t.x, t.y), crs=4326).to_crs(CRS)
    g = g[g.intersects(_area_u)]
    if not len(g):
        return [], []
    by = g.groupby(["where", "year"]).agg(number=("number", "sum"), sp=("species", lambda v: ", ".join(sorted(set(v)))),
                                         geometry=("geometry", "first")).reset_index()
    by = gpd.GeoDataFrame(by, geometry="geometry", crs=CRS)
    w_ = by["where"].str.split(":").str[0].str.strip()
    lab = [f"KDFWR stocked {int(n):,} {sp.lower()} here in {y} (KDFWR)" for n, sp, y in zip(by.number, by.sp, by.year)]
    _stocked(by, w_, "KY", lab, fish=by.number, fish_year=by.year, fish_kind="actual", fish_key=["KY|" + _wkey(x) for x in w_])
    _lists.extend(dict(state="KY", source="KDFWR's stocking maps", year=int(y_), water=x, where=wh, species=sp, geometry=g_)
                  for x, wh, sp, y_, g_ in zip(w_, by["where"], by.sp, by.year, by.geometry))
    return [_ev(by, "KDFWR stocking", w_, by.year, True, lab)], []

SC_WEEKLY = "https://www.dnr.sc.gov/fish/stocking/results.html"
def _sc():
    """SCDNR's weekly trout stocking summary (this week's and last week's stocked rivers and lakes by day; no counts
    per water, no archive: each build reads what it shows), on NHD's lines of the river's name in the study area's
    South Carolina part. Only the table's day and water cells are read."""
    key = "sc-weekly-stocking"
    try:
        d = netfetch.fresh_copy(key, 1) or netfetch.last_good(key, lambda: {"html": netfetch.get(
            SC_WEEKLY, headers=UA, timeout=(20, 120)).text}, "SCDNR's weekly trout stocking summary")
    except netfetch.NetworkDown:
        raise
    except (requests.RequestException, ValueError) as e:
        print(f"NOTE: SCDNR's weekly trout stocking summary not read ({netfetch._short(e)})")
        return [], _sc_waters()
    rows = []
    for _, yr, body in re.findall(r"(\w+ \d{1,2}, \d{4}) through \w+ \d{1,2}, (\d{4})(.*?)</table>", d["html"], re.S):
        yr = int(yr)
        for day, water in re.findall(r"<td[^>]*>\s*\w+day\s+(\d{1,2}/\d{1,2})\s*</td>\s*<td[^>]*>(.*?)</td>", body, re.S):
            w_ = html.unescape(re.sub(r"<[^>]*>", "", water)).strip()
            for part in re.split(r",\s*|\s+and\s+", w_):
                part = part.strip()
                if part and not re.search(r"(?i)state park", part):
                    m_, d_ = day.split("/")
                    rows.append(dict(date=f"{yr}-{int(m_):02d}-{int(d_):02d}", where=part,
                                     water=re.sub(r"(?i)^(?:lower|upper)\s+|\s*\(.*?\)", "", part).replace(" of the ", " ").strip()))
    t = _kept_weeks("sc-weekly-stocking", rows)
    if not len(t):
        return [], _sc_waters()
    t = t.assign(geometry=None, towns=[[]] * len(t), county=[[]] * len(t), species="", number=np.nan)
    return _dated(t, "45", "SC", "SCDNR's weekly trout stocking summary (per water)", "SCDNR", "SCDNR stocking"), _sc_waters()


SC_CLASSES = "https://gis.des.sc.gov/gisserver/rest/services/water/Water_Classifications/MapServer/0"
def _sc_waters():
    """South Carolina's trout water classes (R.61-69, SCDES): Trout Natural (TN, waters that support reproducing trout),
    Trout Put-Grow-Take (TPGT) and Trout Put-Take (TPT). Many trout waters are Outstanding Resource Waters with no trout
    class (the Chattooga's main stem), which this leaves to the other sources."""
    c = fetch("sc_trout_classes", SC_CLASSES, where="H2OCLASS IN ('TN', 'TPGT', 'TPT')", fields="HYDNAME,H2OCLASS")
    if not len(c):
        return []
    name = {"TN": "Trout Natural water: reproducing trout (SC water class)",
            "TPGT": "Trout Put-Grow-Take water (SC water class)", "TPT": "Trout Put-Take water (SC water class)"}
    return [_waters(c, c.HYDNAME, [name.get(str(k).strip(), "Trout water (SC water class)") for k in c.H2OCLASS])]

# ---- Georgia ----
GA = "https://services6.arcgis.com/9QlSLDqa0P1cHLhu/arcgis/rest/services"
def _kept_weeks(prefix, rows):
    """A weekly report that shows only this week (Georgia's, South Carolina's): this week's rows kept as their own copy
    (netfetch, named for the week), then every week kept so far read back: the history builds up, a week a build."""
    import glob, gzip, json
    if rows:
        wk = max(r_["date"] for r_ in rows)
        netfetch.last_good(f"{prefix}-{wk}", lambda: rows, f"{prefix} {wk}")
    out = []
    for p_ in sorted(glob.glob(f"{netfetch._dir()}/{prefix}-*.json.gz")):
        try:
            with gzip.open(p_, "rt") as f:
                out += json.load(f)["data"]
        except (OSError, ValueError, KeyError):
            continue
    return pd.DataFrame(out).drop_duplicates(subset=["date", "where"]) if out else pd.DataFrame()


GA_WEEKLY = "https://georgiawildlife.com/sites/default/files/wrd/pdf/trout/Weekly_Stocking_Report.pdf"
def _ga_dated():
    """GA WRD's Weekly Trout Stocking Report (a PDF of this week's stockings: date, county, water with its section
    marks; replaced each week; no counts or species), kept a week a build (_kept_weeks), each water on NHD's lines of
    its name in its county."""
    rows = []
    try:
        pdf = netfetch.get(GA_WEEKLY, headers=UA, timeout=(20, 120)).content
        text = "\n".join(pg.extract_text(extraction_mode="layout") or "" for pg in __import__("pypdf").PdfReader(io.BytesIO(pdf)).pages)
        for m in re.finditer(r"^\s*(\d{1,2})/(\d{1,2})/(\d{4})\s{2,}(\S.*?)\s{2,}(\S.*?)\s*$", text, re.M):
            rows.append(dict(date=f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}", county=m.group(4).strip(),
                             where=m.group(5).strip()))
    except netfetch.NetworkDown:
        raise
    except (requests.RequestException, ValueError, ImportError) as e:
        print(f"NOTE: GA WRD's weekly stocking report not read ({netfetch._short(e)}); the weeks kept before are used")
    t = _kept_weeks("ga-weekly-stocking", rows)
    if not len(t):
        return []
    t = t.assign(water=t["where"].str.replace(r"\s*\(.*?\)", "", regex=True).str.strip(), county=[[c_] for c_ in t.county],
                 geometry=None, towns=[[]] * len(t), species="", number=np.nan)
    return _dated(t, "13", "GA:stocked", "GA WRD's weekly stocking reports (per water)", "GA WRD", "GA DNR stocking")


def _ga():
    ev, wa = _ga_dated(), []      # first: a reach both read takes its dated stockings (stocked.attrs keeps the first)
    t = fetch("ga_trout_streams", f"{GA}/Georgia_Trout_Streams_Public_Download_All_Layers/FeatureServer/1",
              fields="Name,Spec_Reg,Delay_har,Hvy_stock")
    if len(t):
        yes = lambda v: str(v).strip().lower() in ("y", "yes", "1", "true")
        wa.append(_waters(t, t.Name, ["Georgia designated trout stream" + (", special regulations" if yes(a) else "")
                                      + (", delayed harvest" if yes(b) else "") + " (GA DNR)" for a, b in zip(t.Spec_Reg, t.Delay_har)]))
        hv, dh_ = t.Hvy_stock.map(yes).astype(bool), t.Delay_har.map(yes).astype(bool)
        _stocked(t[hv | dh_], t.Name[hv | dh_], np.where(dh_[hv | dh_], "GA:DH", "GA:stocked"),
                 np.where(dh_[hv | dh_], "a delayed-harvest trout stream (GA DNR)", "a heavily stocked trout stream (GA DNR)"),
                 dh=dh_[hv | dh_].values)
    s = fetch("ga_recent_stock", f"{GA}/Recently_Stocked_Streams/FeatureServer/0", fields="Name,LastStock")
    if len(s):
        when = _ms(s.LastStock)
        s, when = s[_recent(when).values], when[_recent(when).values]
        if len(s):
            ev.append(_ev(s, "GA DNR stocking", s.Name, when.dt.year.values, True,
                          [f"stocked with trout, last on {d:%b %-d, %Y}" for d in when]))
            # GA DNR's names mark the delayed-harvest sections ("Smith Creek DH", "Morgan Falls T.W. DH")
            dh_ = s.Name.fillna("").str.contains(r"\bDH\b")
            st_ = ~s.Name.fillna("").str.contains(LAKE) | s.Name.fillna("").str.contains(RUNNING)
            _stocked(s[st_], s.Name[st_].str.replace(r"\s*\bDH\b|\s*\((?:Mgt\.|[A-Z])\)|\s*-\s*\d+$", "", regex=True),
                     np.where(dh_[st_], "GA:DH", "GA:stocked"),
                     [f"stocked with trout, last on {d:%b %-d, %Y} (GA DNR)" for d in when[st_.values]], dh=dh_[st_].values,
                     last=[f"{d:%Y-%m-%d}" for d in when[st_.values]])
    m = fetch("ga_sampling", f"{GA}/Trout_Standardized_Sampling_view/FeatureServer/0",
              fields="master_stream,master_sample_date,master_species,total_fish")
    if len(m):
        sp = {"BKT": "brook trout", "RBT": "rainbow trout", "BRT": "brown trout", "BNT": "brown trout"}
        m["when"], m["n"] = _ms(m.master_sample_date), pd.to_numeric(m.total_fish, errors="coerce").fillna(0)
        m = m[m.n > 0]
        if len(m):
            g = m.dissolve(by="master_stream", aggfunc={"when": "max", "master_species": lambda v: ", ".join(
                sorted({sp.get(str(x).strip().upper(), str(x).strip().lower()) for x in v}))}).reset_index()
            ev.append(_ev(g, "GA DNR survey", g.master_stream, g.when.dt.year.values, True,
                          [f"GA DNR trout sample {d:%Y}: {s_}" for d, s_ in zip(g.when, g.master_species)],
                          brook=g.master_species.str.contains("brook trout").values))
    return ev, wa


# ---- Wyoming ----
WY = "https://services6.arcgis.com/cWzdqIyxbijuhPLw/arcgis/rest/services"
def _wy():
    wa = []
    g = fetch("wy_guide", f"{WY}/Streams_FishingGuide_PublicView/FeatureServer/0",
              fields="WaterName,StreamClass,GameFishPresent")
    if len(g):
        fish = g.GameFishPresent.fillna("")
        g = g[fish.str.contains("Trout|Cutthroat", case=False) & ~g.StreamClass.fillna("").str.startswith("Clear")]
        cls = g.StreamClass.fillna("").str.extract(r"^(\w+)")[0].str.lower()
        # brook trout among the game fish: wild in Wyoming's streams, though not native
        wa.append(_waters(g, g.WaterName, ["Wyoming trout stream" + (f", {c} ribbon" if isinstance(c, str) and c else "")
                                           + f": {f_.lower()} (WGFD)" for c, f_ in zip(cls, g.GameFishPresent)],
                          brook=g.GameFishPresent.str.contains("brook trout", case=False).values))
    c = fetch("wy_cutt", f"{WY}/CuttslamRivers/FeatureServer/0", fields="Species,WaterName")
    if len(c):
        wa.append(_waters(c, c.WaterName, "Native " + c.Species.fillna("cutthroat").str.strip() + " water (WGFD)"))
    # every fish of the University of Wyoming's stream species dataset (uwfish.py: WGFD's RiverStation surveys among
    # its sources; presence records)
    import uwfish
    u = uwfish.samples((_W, _S, _E, _N), _area_u)
    if len(u):
        _fish.append(gpd.GeoDataFrame(dict(kind="UW stream species record", water=u.water.str.title().values,
                                           year=u.year.values, species=u.species.values, full=False,
                                           label=[f"University of Wyoming stream species record {y}" for y in u.year]),
                                      geometry=u.geometry.values, crs=CRS))
    return _wgfd_stocking(), wa


# ---- Idaho ----
STREAMNET = "https://gis.psmfc.org/server/rest/services/StreamNet/Fish_Dist/MapServer"
def _id():
    # layer 13 = Yellowstone cutthroat trout; only Idaho's agency compiles it here (Wyoming's waters are in wy_trout)
    y = fetch("id_yct", f"{STREAMNET}/13", where="CompiledBy = 'IDFG'", fields="StreamName,UseType,Year")
    wa = []
    if len(y):
        name = y.StreamName.fillna("").str.replace(r"^Unnamed Stream.*$", "", regex=True)
        wa = [_waters(y, name, "Yellowstone cutthroat trout water (IDFG, via StreamNet)")]
    return _idfg_stocking(), wa


IDFG_STOCKING = "https://idfg.idaho.gov/ifwis/fishingplanner/api/2.0/stocking/"
STOCK_YEARS = 3     # a state's stockings of the last this many years are its current ones, where it keeps decades
def _idfg_stocking():
    """IDFG's stocking records (its Fishing Planner's API: water, counties, species and strain, number, size, date;
    since 1968), for the counties of the study area (IDFG numbers them alphabetically, as the FIPS codes run: (FIPS +
    1) / 2). The trout stocked in the last STOCK_YEARS years, each water on NHD's lines of its name in its counties
    (_stretch): stocking records along it (species for the filter and popup) and a stocked water. Until 2026-12-02 the
    map read no Idaho stocking at all (the module doc said IDFG published none)."""
    cty = _places("16")
    ids = sorted({(int(f) + 1) // 2 for f in pd.to_numeric(cty.fips[cty.kind == "county"], errors="coerce").dropna()})
    if not ids:
        return []
    def fetch_():
        rows = []
        for c in ids:
            r = netfetch.get(IDFG_STOCKING, headers=UA, params={"county": c, "limit": 10000}, timeout=(20, 180)).json()
            if r.get("response") != "success":
                raise RuntimeError(f"IDFG's stocking records: {r.get('msg')}")
            rows += r.get("rows") or []
        return {"rows": rows}
    try:
        d = netfetch.fresh_copy(f"idfg-stocking-{'-'.join(map(str, ids))}", 7) or netfetch.last_good(
            f"idfg-stocking-{'-'.join(map(str, ids))}", fetch_, "IDFG's stocking records")
    except netfetch.NetworkDown:
        raise
    except (RuntimeError, requests.RequestException, ValueError):
        return []
    r = pd.DataFrame(d["rows"])
    if not len(r):
        return []
    r["year"] = pd.to_numeric(r.stocked.astype(str).str[-4:], errors="coerce")
    r = r[r.year > THIS_YEAR - STOCK_YEARS]
    _events.extend(dict(state="ID", source="IDFG's stocking records", water=w_, where=str(l_) + " County", date=str(d_),
                        species=str(sp_), number=n_) for w_, l_, d_, sp_, n_ in zip(r["name"], r["loc"], r["stocked"], r["spp"], r["n"]))
    r = r[r.spp.fillna("").map(lambda v: bool(_spp_named(v)))]
    ev = []
    sites = []
    for (w_, loc_), g_ in r.groupby(["name", "loc"]):
        lake = bool(re.search(LAKE, w_) and not re.search(RUNNING, w_))
        if lake:
            continue
        geom = _stretch(w_, [], [c.strip() for c in str(loc_).split(",")], "16")
        sp_ = ", ".join(sorted(set(g_.spp)))
        yrs = f"{int(g_.year.min())}" + (f"-{int(g_.year.max())}" if g_.year.max() > g_.year.min() else "")
        _lists.append(dict(state="ID", source="IDFG's stocking records", year=int(g_.year.max()), water=w_,
                           where=str(loc_) + " County", species=sp_, geometry=geom))
        if geom is None or geom.is_empty:
            continue
        n_ = pd.to_numeric(g_.n.astype(str).str.replace(",", ""), errors="coerce")
        sites.append(dict(water=w_, sp=sp_, yrs=yrs, year=int(g_.year.max()),
                          n=n_[g_.year == g_.year.max()].sum(), geometry=geom))
    if not sites:
        return []
    st = gpd.GeoDataFrame(sites, crs=CRS)
    lab = [f"stocked by IDFG in {x.yrs} ({x.sp})" for x in st.itertuples()]
    pts = [(i_, p_) for i_, g_ in zip(st.index, st.geometry) for p_ in _along(g_)]
    if pts:
        pg = gpd.GeoDataFrame(dict(i=[i_ for i_, _ in pts]), geometry=[p_ for _, p_ in pts], crs=CRS)
        ev.append(_ev(pg, "IDFG stocking", st.water.reindex(pg.i).values, st.year.reindex(pg.i).values, True,
                      [lab[st.index.get_loc(i_)] for i_ in pg.i]))
    _stocked(st, st.water, "ID", [l_ + " (IDFG)" for l_ in lab], fish=st.n.where(st.n > 0), fish_year=st.year,
             fish_kind="actual", fish_key=["ID|" + _wkey(w_) for w_ in st.water])
    return ev


# ---- the agencies' per-water stocking reports (2026-12-03) ----
# The user, 2026-12-03: "have you found the specific stocking reports for the different rivers? those exist and should
# be accounted for". Beside each state's yearly list or plan, most agencies publish each water's stockings with their
# dates (and some the number and the species): Wyoming's Fish Stocking Report, Virginia's daily stocking archive,
# Maryland's stocking API, ... Each is read into one table (_dated: one row per stocking) and placed here: a water on
# the line its report or the state's own layer gives, else on NHD's lines of its name in its towns or county
# (_stretch). A placed water is a stocked water (the latest date, the half-months of the last 12 months' dates, the
# latest year's count where the report gives counts) and its records name the species stocked; every water the report
# names is a row of the map's full lists, under the report's own name, for stocking_recall.py.
_events = []       # every stocking the per-water reports give, every species (stock_events(); the map reads trout)


def stock_events():
    """Every stocking the agencies' per-water reports give, of every species (the user, 2026-12-03: "still collect data
    on all fish"): state, source, water, where, date, species, number. Only trout and char stockings mark stocked water
    or become the map's records (_dated)."""
    _load()
    if not _events:
        return pd.DataFrame(columns=["state", "source", "water", "where", "date", "species", "number"])
    return pd.DataFrame(_events)


def _halfmonths(dates):
    """troutcal.CHARS letters of the half-months of these dates (a "YYYY-MM" month: both its halves)."""
    import troutcal
    hs = set()
    for d in dates:
        d = str(d)
        m = re.match(r"(\d{4})-(\d{2})(?:-(\d{2}))?", d)
        if not m:
            continue
        k = 2 * (int(m.group(2)) - 1)
        hs |= {k, k + 1} if m.group(3) is None else {k + (int(m.group(3)) >= 16)}
    return "".join(troutcal.CHARS[h] for h in sorted(hs))


def _is_lake(name):
    """A lake by its name: its last lake word comes after its last stream word ("Mink Creek Lake", "Swift Creek
    Reservoir, Upper"; not "Mill Pond Brook")."""
    lk = [m.end() for m in re.finditer(LAKE + r"|\b[Pp][Dd]\b", str(name))]
    rn = [m.end() for m in re.finditer(RUNNING, str(name))]
    return bool(lk) and (not rn or lk[-1] > rn[-1])


def _plain_name(name):
    """A report's inverted name as NHD names the stream: "Piney Creek, Middle" -> "Middle Piney Creek", "Buffalo
    Fork, South" -> "South Buffalo Fork"; a part word ("Lower", "Upper", "Section 2") dropped."""
    n = re.sub(r"\s*\(.*?\)\s*", " ", str(name)).strip()
    n = re.sub(r"(?i)\s+section\s+\d+.*$", "", n)
    m = re.match(r"(?i)^(.*?),\s*((?:north|south|east|west|middle|little)(?:\s+fork)?)$", n)
    if m:
        n = f"{m.group(2)} {m.group(1)}"
    n = re.sub(r"(?i),?\s+(?:lower|upper|middle)$", "", n)
    return re.sub(r"\s+", " ", n).strip().title()


def _dated(t, state, prog, source, who, kind, planned=False):
    """Place a per-water stocking report and record it. t: one row per stocking, columns water, date ("YYYY-MM-DD" or
    "YYYY-MM"), species (words; may be ""), number (may be NaN), and where it lies: geometry (a line of the water from
    the report or the state's layer, may be None), towns (list), county (list), where (the report's place words).
    Returns trout records (for the species filter and popup)."""
    if not len(t):
        return []
    t = t.copy()
    t["date"] = t["date"].astype(str)
    _events.extend(dict(state=_STATE_ABBR.get(state, state), source=source, water=w_, where=wh_, date=d_, species=sp_,
                        number=n_) for w_, wh_, d_, sp_, n_ in zip(t.water, t["where"].astype(str), t["date"],
                                                                    t.species.fillna("").astype(str), t.number))
    # what the map reads: trout and char stockings (a report that names no species stocks trout only)
    sp_ = t.species.fillna("").astype(str)
    t = t[sp_.str.strip().eq("") | sp_.map(lambda v: bool(_spp_named(v)))]
    t["year"] = pd.to_numeric(t["date"].str[:4], errors="coerce")
    t = t[t.year > THIS_YEAR - STOCK_YEARS]
    t = t[t.water.fillna("").str.count(r"[A-Za-z]") >= 3]
    t = t[~t.water.map(_is_lake) & ~t["where"].fillna("").map(_is_lake)]       # the stocked score is for streams
    if not len(t):
        return []
    sites, ev = [], []
    for w_, g_ in t.groupby(t.water.str.strip() + "|" + t["where"].fillna("").astype(str)):
        water, where = w_.split("|", 1)
        geom = next((x for x in g_.geometry if x is not None and not getattr(x, "is_empty", True)), None)
        if geom is None:
            towns = sorted({x for l_ in g_.towns for x in (l_ or [])})
            counties = sorted({x for l_ in g_.county for x in (l_ or [])})
            if not towns and not counties:      # a report that names no place: the state's part of the study area
                pl = _places(state)
                counties = pl[pl.kind == "county"].key.tolist()
            geom = _stretch(water, towns, counties, state)
        sp_ = sorted({x.strip() for v_ in g_.species.fillna("") for x in str(v_).split(",") if x.strip()})
        _lists.append(dict(state=_STATE_ABBR.get(state, state), source=source, year=int(g_.year.max()), water=water,
                           where=where or water, species=", ".join(sp_), geometry=geom))
        if geom is None or geom.is_empty:
            continue
        last = max(g_["date"])
        recent = g_[g_["date"] >= f"{THIS_YEAR - 1}{last[4:]}"] if len(last) >= 7 else g_
        n_ = pd.to_numeric(g_.number, errors="coerce")
        ny = n_[g_.year == g_.year.max()]
        sites.append(dict(water=water, where=where, last=last, n=ny.sum() if ny.notna().any() else np.nan,
                          year=int(g_.year.max()), nst=len(g_[g_.year == g_.year.max()]),
                          sp=", ".join(sp_), hs=_halfmonths(recent["date"]), geometry=geom))
    if not sites:
        return []
    st = gpd.GeoDataFrame(sites, crs=CRS)
    when = lambda d: (pd.Timestamp(d).strftime("%b %-d, %Y") if len(d) >= 10 else pd.Timestamp(d + "-01").strftime("%B %Y"))
    lab = [(f"on {who}'s {x.year} stocking schedule, {x.nst} stocking{'s' if x.nst > 1 else ''}, the last on {when(x.last)}" if planned else
            f"{who} stocked it {x.nst}x in {x.year}, last {when(x.last)}") + (f" ({x.sp})" if x.sp else "")
           + (f", {int(x.n):,} fish" if x.n == x.n and x.n > 0 else "") + (f": {x.where}" if x.where and _wkey(x.where) != _wkey(x.water) else "")
           for x in st.itertuples()]
    pts = [(i_, p_) for i_, g_ in zip(st.index, st.geometry) for p_ in _along(g_)]
    if pts:
        pg = gpd.GeoDataFrame(dict(i=[i_ for i_, _ in pts]), geometry=[p_ for _, p_ in pts], crs=CRS)
        ev.append(_ev(pg, kind, st.water.reindex(pg.i).values, st.year.reindex(pg.i).values, True,
                      [lab[st.index.get_loc(i_)] for i_ in pg.i]))
    _stocked(st, st.water, prog, [f"{l_} ({who})" for l_ in lab], last=[x[:10] if len(x) >= 10 else x + "-15" for x in st["last"]],
             fish=st.n.where(st.n > 0), fish_year=st.year, fish_kind="actual",
             fish_key=[f"{prog}|{_wkey(w_)}|{wh_}" for w_, wh_ in zip(st.water, st["where"])],
             hs=st.hs.where(st.hs.ne(""), None))
    return ev


_STATE_ABBR = {"30": "MT", "08": "CO", "49": "UT", "32": "NV", "35": "NM", "04": "AZ", "33": "NH", "21": "KY", "56": "WY", "51": "VA", "54": "WV", "24": "MD", "25": "MA", "34": "NJ", "36": "NY", "09": "CT", "42": "PA",
               "37": "NC", "45": "SC", "47": "TN", "13": "GA", "06": "CA", "41": "OR", "53": "WA", "16": "ID", "50": "VT"}


def _wgfd_stocking():
    """Wyoming Game and Fish's Fish Stocking Report (wgfdstock.py): every stocking of the last STOCK_YEARS years in the
    study area's Wyoming counties, by water, month, species, number and size. A water on its Fishing Guide line (the
    report's names are the guide's, ignoring case: "Green River (Below New Fork River)"), else on NHD's lines of its
    name in its county. Until 2026-12-03 the map read no Wyoming stocking (the module doc called it an app only)."""
    import wgfdstock
    pl = _places("56")
    keys = set(pl[pl.kind == "county"].key)
    cty = [c_ for c_ in wgfdstock.COUNTIES if _tkey(c_) in keys]
    if not cty:
        return []
    t = wgfdstock.rows(cty, THIS_YEAR - STOCK_YEARS + 1)
    if not len(t):
        return []
    guide = fetch("wy_guide_lines", f"{WY}/Streams_FishingGuide_PublicView/FeatureServer/0", fields="WaterName")
    line = {}
    if len(guide):
        for n_, g_ in guide.groupby(guide.WaterName.fillna("").str.upper().str.strip()):
            line[n_] = shapely.line_merge(g_.union_all())
    t = t.assign(date=t.month, geometry=[line.get(w_.upper().strip()) for w_ in t.water], towns=[[]] * len(t),
                 county=[[c_.title()] for c_ in t.county], where=t.water,
                 water=t.water.map(_plain_name),
                 species=t.species.str.title())
    return _dated(t, "56", "WY", "WGFD's stocking report (per water)", "WGFD", "WGFD stocking")


# ---- salmon, steelhead and kokanee in the western states (StreamNet; the module doc) ----
STREAMNET_ALL = ("https://gis.psmfc.org/server/rest/services/StreamNet/FishDistStreams_AllSpecies_20260312/MapServer/0")
_SN_FISH = {"Chinook Salmon": "Chinook salmon", "Coho Salmon": "coho salmon", "Sockeye Salmon": "sockeye salmon",
            "Kokanee": "kokanee", "Pink Salmon": "pink salmon", "Chum Salmon": "chum salmon", "Steelhead": "steelhead",
            "Golden Trout": "golden trout", "Bull Trout": "bull trout", "Mountain Whitefish": "mountain whitefish"}
_SN_STATES = ("cdfw_trout", "or_trout", "wa_trout", "id_trout")      # the states StreamNet / CalFish compile
def _streamnet():
    g = _try("streamnet_salmon", STREAMNET_ALL,
             where="Species IN ({}) AND UseType NOT LIKE 'Historical%'".format(", ".join(f"'{k}'" for k in _SN_FISH)),
             fields="StreamName,Species,Run,UseType,CompiledBy")
    if not len(g):
        return
    name = g.StreamName.fillna("").str.replace(r"(?i)^unnamed.*$", "", regex=True)
    run = g.Run.fillna("").str.strip().where(~g.Run.fillna("").str.strip().isin(["N/A", "Unknown"]), "")
    fish = g.Species.map(_SN_FISH)
    use = g.UseType.fillna("").str.strip().str.lower().where(~g.UseType.fillna("").str.strip().isin(["Unknown", ""]), "")
    by = g.CompiledBy.fillna("").str.strip()
    des = [(f"{r} {f}" if r else f[0].upper() + f[1:]) + " habitat" + (f": {u}" if u else "")
           + f" ({b + ', via ' if b else ''}StreamNet)" for r, f, u, b in zip(run, fish, use, by)]
    _sal_wa.append(_waters(g, name, des))


# ---- Pennsylvania ----
PFBC = "https://fbweb.pa.gov/arcgis/rest/services/PFBC_Map_Services"
# PFBC's Class A wild trout layer: its own map services leave it out, DCNR's Conservation Explorer serves it
PA_CLASS_A = "https://conservationexplorer.dcnr.pa.gov/arcgis/rest/services/PA_Public/ClassAStreams/MapServer/0"


def _pfbc_stocked():
    """(year, service) of the newest of PFBC's yearly stocked-sections services (TroutStocked2025,
    TroutStockedSections_2026, ...): a new one is published each season."""
    try:
        names = netfetch.last_good("pfbc-services", lambda: [s["name"].split("/")[-1] for s in netfetch.fetch(
            "GET", f"{PFBC}?f=json", headers=UA, timeout=60).json()["services"]], "PFBC's list of services")
    except (requests.RequestException, RuntimeError, ValueError, KeyError):
        return None, None
    yrs = {int(m.group(1)): n for n in names if (m := re.fullmatch(r"TroutStocked(?:Sections)?_?(\d{4})", n))}
    return (max(yrs), yrs[max(yrs)]) if yrs else (None, None)


def _pa():
    ev, wa = [], []
    a = fetch("pa_class_a", PA_CLASS_A, fields="WtrName,Fishery")
    if len(a):
        # Fishery: "Brown", "Brook", "Mixed Brook/Brown", "Wild Brown Trout Fishery"
        fish = a.Fishery.fillna("").str.replace(r"(?i)^wild\s+|\s*trout fishery$", "", regex=True).str.strip().str.lower()
        wa.append(_waters(a, a.WtrName, ["Class A wild trout stream" + (f" ({f_} trout)" if f_ else "") + " (PFBC)"
                                         for f_ in fish], brook=fish.str.contains("brook").values))
    n = fetch("pa_natural_repro", f"{PFBC}/Trout_NaturalReproduction/MapServer/0", fields="WtrName,Limits")
    if len(n):
        wa.append(_waters(n, n.WtrName, "Wild trout stream: natural reproduction (PFBC)"))
    r = fetch("pa_special_regs", f"{PFBC}/Special_Regulations/MapServer/2", where="Reg_Type = 'Trout'",
              fields="WtrName,Spec_Reg_1")
    if len(r):
        wa.append(_waters(r, r.WtrName, r.Spec_Reg_1.fillna("Special trout regulations").str.strip() + " (PFBC)"))
        dh_ = r.Spec_Reg_1.fillna("").str.contains("Delayed Harvest", case=False)
        _stocked(r[dh_], r.WtrName[dh_], "PA:DH", r.Spec_Reg_1[dh_].str.strip() + " (PFBC)", dh=True)
    yr, svc = _pfbc_stocked()
    s = fetch(f"pa_stocked_{yr}", f"{PFBC}/{svc}/MapServer/0") if svc else _EMPTY
    if len(s) and "WtrName" in s:
        num = lambda c: pd.to_numeric(s[c], errors="coerce").fillna(0) if c in s else pd.Series(0, index=s.index)
        spp = (("brook", num("TotalBrookStocked")), ("brown", num("TotalBrownStocked")),
               ("rainbow", num("TotalRainbowStocked")), ("golden", num("TotalGoldenStocked")))
        what = [", ".join(f"{int(v[i]):,} {sp}" for sp, v in spp if v[i] > 0) for i in s.index]
        y = pd.to_numeric(s["StockingYear"], errors="coerce").fillna(yr) if "StockingYear" in s else pd.Series(yr, index=s.index)
        ev.append(_ev(s, "PFBC stocking", s.WtrName, y.values, True,
                      [f"stocked with trout in {int(y_)}" + (f" ({w_})" if w_ else "") for y_, w_ in zip(y, what)], lake=False))
        reg = s["Reg_Name"].fillna("").astype(str).str.strip() if "Reg_Name" in s else pd.Series("", index=s.index)
        dh_ = reg.str.contains("Delayed Harvest", case=False)
        # PFBC's yearly allocation per section: the adult trout it stocks there (brood fish apart), over the section's
        # length (a plan for the year: "planned")
        n_ = num("TotalAdultStocked_minusBrood")
        mi_ = num("Length_MI_")
        sec_ = s["SecNum"].astype(str) if "SecNum" in s else pd.Series("", index=s.index)
        _stocked(s, s.WtrName, np.where(dh_, "PA:DH", "PA:stocked"),
                 [f"stocked with trout in {int(y_)}" + (f" ({w_})" if w_ else "") + (f"; {r_}" if r_ and r_ != "Stocked Trout Water" else "")
                  + " (PFBC)" for y_, w_, r_ in zip(y, what, reg)], dh=dh_.values,
                 fish=n_.where(n_ > 0).values, fish_year=y.values, fish_kind="planned", fish_mi=mi_.where(mi_ > 0).values,
                 fish_key=("PA|" + s.WtrName.astype(str) + "|" + sec_).values)
    k = fetch("pa_stocked_lakes", f"{PFBC}/PFBC_Stocked_Trout_Waters/MapServer/5", fields="WtrName,GNIS_NAME")
    if len(k):
        ev.append(_ev(k, "PFBC stocking", k.WtrName.fillna(k.GNIS_NAME), THIS_YEAR, True,
                      "on PFBC's list of trout-stocked lakes (approved trout waters)", lake=True))
    return ev, wa


# ---- Delaware ----
DE = "https://enterprise.firstmap.delaware.gov/arcgis/rest/services/Society/DE_Fishing_Access/FeatureServer/1"
def _de():
    t = fetch("de_trout", DE, fields="WATERBODYNAME,RESTRICTION")
    if not len(t):
        return [], []
    ffo = t.RESTRICTION.fillna("").str.contains("Fly Fishing Only", case=False)
    ev = [_ev(t, "DE DNREC stocking", t.WATERBODYNAME, THIS_YEAR, True,
              ["a Delaware designated trout stream, stocked each spring" + (" (fly fishing only)" if f_ else "") for f_ in ffo],
              lake=False)]
    wa = [_waters(t, t.WATERBODYNAME, ["Delaware designated trout stream" + (", fly fishing only" if f_ else "") + " (DNREC)"
                                       for f_ in ffo])]
    _stocked(t, t.WATERBODYNAME, "DE", ["a Delaware designated trout stream, stocked each spring" + (" (fly fishing only)" if f_ else "")
                                        + " (DNREC)" for f_ in ffo])
    return ev, wa


def _try(key, url, **kw):
    """fetch(), but a source that doesn't answer is left out with a note instead of stopping the step (the
    Smokies sources are many and some are yearly services that get renamed)."""
    try:
        return fetch(key, url, **kw)
    except netfetch.NetworkDown:     # the network, not the source: a drop doesn't thin the evidence quietly
        raise
    except (RuntimeError, requests.RequestException, KeyError, ValueError) as e:
        print(f"NOTE: trout source {key} not read ({e})")
        return _EMPTY


# ---- North Carolina ----
NCWRC = "https://services1.arcgis.com/YfqBAUM5nWR3yhGP/arcgis/rest/services"


def _ncwrc_newest(kind):
    """(year, service) of the newest of NCWRC's yearly Public Mountain Trout Waters services (PMTW_Streams_2026,
    PMTW_Impoundments_2026, ...); 2026's if the list can't be read."""
    try:
        names = netfetch.last_good("ncwrc-services", lambda: [s["name"].split("/")[-1] for s in netfetch.fetch(
            "GET", f"{NCWRC}?f=json", headers=UA, timeout=60).json()["services"]], "NCWRC's list of services")
    except (requests.RequestException, RuntimeError, ValueError, KeyError):
        names = []
    yrs = {int(m.group(1)): n for n in names if (m := re.fullmatch(rf"PMTW_{kind}_(\d{{4}})", n))}
    return (max(yrs), yrs[max(yrs)]) if yrs else (2026, f"PMTW_{kind}_2026")


NC_LAKE_FIELDS = "WRC_Class,DISPL_NAME,GNIS_Name,Reg_Name,Reg_Descri"     # one download for _nc and lakesources.py


def nc_lake_entries(k):
    """NCWRC's impoundments that are entries of its list, with DISPL_NAME filled in: the display name, else the lake's
    GNIS name, else the name of the water its rule covers (2026: Potato Hill Lake in Watauga County has only the last
    two). Not the game lands' blanket "Wild Trout Waters unless otherwise noted" (a rule, see _nc), nor a nameless one.
    A download made before GNIS_Name and Reg_Name were asked for has the display names only."""
    nm = pd.Series("", index=k.index)
    for c in ("Reg_Name", "GNIS_Name", "DISPL_NAME"):          # the last one set wins
        if c in k:
            v = k[c].fillna("").astype(str).str.strip()
            nm = nm.where(v.eq(""), v)
    keep = ~k.Reg_Descri.fillna("").str.contains("unless otherwise noted", case=False) & nm.ne("")
    return k[keep].assign(DISPL_NAME=nm[keep])


NC_SCHEDULE = "https://ncpaws.org/PAWS/Fish/Stocking/Reports/RSReports.aspx?ReportType=Public"
NC_MONTHS = {"APRIL": 4, "MAY": 5, "JUNE": 6, "JULY": 7, "AUGUST": 8, "OCT": 10, "NOV": 11, "DEC": 12}
def _nc_dated():
    """NCWRC's trout stocking schedule (its public report: each Hatchery Supported water by county, the day of each
    month April-December it is stocked; no counts or species; 2026 cut back for the Setzer hatchery's renovation), the
    dates up to today, each water on NHD's lines of its name in its county. The report's PDF runs some words together
    ("LINVILLERIVER"): a name is matched to NHD's spelling without spaces."""
    key = "nc-stocking-schedule"
    try:
        d = netfetch.fresh_copy(key, 7) or netfetch.last_good(key, lambda: {"pages": [
            pg.extract_text(extraction_mode="layout") or "" for pg in __import__("pypdf").PdfReader(io.BytesIO(
                netfetch.get(NC_SCHEDULE, headers=UA, timeout=(20, 300)).content)).pages]}, "NCWRC's trout stocking schedule")
    except netfetch.NetworkDown:
        raise
    except (requests.RequestException, ValueError, ImportError) as e:
        print(f"NOTE: NCWRC's trout stocking schedule not read ({netfetch._short(e)})")
        return []
    nl = _named_lines()
    spelled = {re.sub(r"[^a-z]", "", str(n).lower()): n for n in nl.gnis_name.dropna().unique()}
    today = dt.date.today()
    rows = []
    for page in d["pages"]:
        mc = re.search(r"COUNTY:\s*([A-Z][A-Z ]+?)\s{2,}", page)
        my = re.search(r"YEAR:\s*(\d{4})", page)
        hd = next((ln for ln in page.splitlines() if "STREAM" in ln and "APRIL" in ln), None)
        if not (mc and my and hd):
            continue
        cols = [(m.start() + len(m.group()) / 2, NC_MONTHS[m.group()]) for m in re.finditer(r"APRIL|MAY|JUNE|JULY|AUGUST|OCT|NOV|DEC", hd)]
        name_end = cols[0][0] - 6
        for ln in page.splitlines()[page.splitlines().index(hd) + 1:]:
            nm = ln[:int(name_end)].strip()
            days = [(m.start(), int(m.group())) for m in re.finditer(r"\b\d{1,2}\b", ln) if m.start() > name_end]
            if not nm or not days or not re.search(r"[A-Z]{3}", nm):
                continue
            plain = re.sub(r"\s*\(.*?\)?$", "", nm).strip()
            water = spelled.get(re.sub(r"[^a-z]", "", plain.lower()), plain.title())
            for x, day in days:
                mon = min(cols, key=lambda c: abs(c[0] - x))[1]
                try:
                    dd = dt.date(int(my.group(1)), mon, day)
                except ValueError:
                    continue
                if dd <= today:
                    rows.append(dict(date=dd.isoformat(), where=re.sub(r"\s+", " ", nm).title(), water=water,
                                     county=[mc.group(1).strip().title()]))
    if not rows:
        return []
    t = pd.DataFrame(rows).assign(geometry=None, towns=[[]] * len(rows), species="", number=np.nan)
    return _dated(t, "37", "NC:HS", "NCWRC's trout stocking schedule (per water, planned dates)", "NCWRC", "NCWRC stocking",
                  planned=True)


def _nc():
    ev, wa = _nc_dated(), []      # first: a reach both read takes its dated stockings (stocked.attrs keeps the first)
    yr, svc = _ncwrc_newest("Streams")
    s = _try(f"nc_pmtw_streams_{yr}", f"{NCWRC}/{svc}/FeatureServer/0",
             fields="Displ_Name,FIRST_Reg_Name,FIRST_Reg_Descri,FIRST_WRC_CLASS,FIRST_MHTW_City")
    if len(s):
        # Every water on the Nantahala, Pisgah and other game lands is "Wild Trout Waters unless otherwise noted": a rule
        # drawn on every mapped creek there (85% of the km in the Smokies' boxes), not a record of trout. Left out
        s = s[~s.FIRST_Reg_Descri.fillna("").str.contains("unless otherwise noted", case=False)]
        cls = s.FIRST_WRC_CLASS.fillna("").str.replace(r"\s*Trout Waters$", "", regex=True).str.strip()
        name = s.Displ_Name.where(s.Displ_Name.fillna("").str.strip().ne(""), s.FIRST_Reg_Name).fillna("")
        town = s.FIRST_MHTW_City.fillna("").str.strip()
        wa.append(_waters(s, name, [f"{c} trout water" + (f", Mountain Heritage Trout Water ({t})" if t else "") + " (NCWRC)"
                                    for c, t in zip(cls, town)]))
        stocked = cls.str.contains("Hatchery Supported|Delayed Harvest", case=False)    # the classes NCWRC stocks
        dh_ = cls.str.contains("Delayed Harvest", case=False)
        sec_ = s.FIRST_Reg_Descri.fillna("").str.strip()
        _stocked(s[stocked], name[stocked], np.where(dh_[stocked], "NC:DH", "NC:HS"),
                 [f"{c} trout water" + (f": {d}" if d else "") + " (NCWRC)" for c, d in zip(cls[stocked], sec_[stocked])],
                 dh=dh_[stocked].values)
        if stocked.any():
            ev.append(_ev(s[stocked], "NCWRC stocking", name[stocked], THIS_YEAR, True,
                          [f"{c.lower()} trout water: NCWRC stocks it each season" for c in cls[stocked]], lake=False))
    yr, svc = _ncwrc_newest("Impoundments")
    k = _try(f"nc_pmtw_lakes_{yr}", f"{NCWRC}/{svc}/FeatureServer/0", fields=NC_LAKE_FIELDS)
    if len(k):
        k = nc_lake_entries(k)
        cls = k.WRC_Class.fillna("").str.replace(r"\s*Trout Waters$", "", regex=True).str.strip()
        if len(k):
            wa.append(_waters(k, k.DISPL_NAME, cls + " trout water (NCWRC)"))
            st = cls.str.contains("Hatchery Supported|Delayed Harvest", case=False)
            if st.any():
                ev.append(_ev(k[st], "NCWRC stocking", k.DISPL_NAME[st], THIS_YEAR, True,
                              "hatchery-supported trout water: NCWRC stocks it each season", lake=True))
    return ev, wa


# ---- Tennessee ----
TWRA = "https://services3.arcgis.com/PWXNAH2YKmZY7lBq/arcgis/rest/services"


def _tn():
    ev, wa = [], []
    # the stocking sites of TWRA's current program (its fishing map's layer; no dates in it)
    # (with each site's NumStocked, 2026-12-03: TWRA's yearly number for the site, no date; set on about 3 sites in 5)
    s = _try("tn_stocking_n", f"{TWRA}/TWRA_Trout_Stocking_Locations/FeatureServer/0",
             fields="StreamName,StockingProgram,WaterClass,Species,DelayedHarvestSeason,DailyPermitRequired,NumStocked")
    if len(s):
        s = s[s.StreamName.fillna("").str.strip().ne("")]
        sp = s.Species.fillna("").str.split("_").map(lambda v: " and ".join([", ".join(v[:-1]), v[-1]] if len(v) > 2 else v))
        none = lambda v: str(v).strip() in ("", "None", "No", "nan")
        label = [f"on TWRA's trout stocking list ({str(p).lower()} program" + (f", {x} trout" if x else "") + ")"
                 + ("" if none(d) else f"; {d}") + ("" if none(m) else f"; {'daily permit required' if m == 'Yes' else m}")
                 for p, x, d, m in zip(s.StockingProgram, sp, s.DelayedHarvestSeason, s.DailyPermitRequired)]
        lake = (s.WaterClass.fillna("").str.contains("lake|reservoir", case=False) | s.StockingProgram.eq("Reservoir")).values
        ev.append(_ev(s, "TWRA stocking", s.StreamName.str.strip(), THIS_YEAR, True, label, lake=lake))
        dh_ = ~s.DelayedHarvestSeason.map(none).astype(bool)
        _stocked(s[~lake], s.StreamName.str.strip()[~lake], "TN:" + s.StockingProgram.fillna("Seasonal").astype(str).str.lower()[~lake],
                 [l_ + " (TWRA)" for l_, k_ in zip(label, lake) if not k_], dh=dh_[~lake].values,
                 dh_text=s.DelayedHarvestSeason.where(dh_, None)[~lake].values,
                 fish=pd.to_numeric(s.NumStocked, errors="coerce").where(lambda v: v > 0)[~lake].values
                 if "NumStocked" in s else None, fish_year=THIS_YEAR, fish_kind="planned",
                 fish_key=["TN|" + _wkey(n_) for n_ in s.StreamName.str.strip()[~lake]])
    # TWRA's wadeable-stream electrofishing samples (one row per species per sample, 1996-2022). A sample of 2+ other
    # species and no trout is a no-trout record, as Connecticut's are
    # (TARSPP, the sample's target: "ALL" / "ALL FISH" for a sample of every fish, 13,201 of 13,658 rows; the rest
    # darter, dace and chub studies, whose missing trout say nothing)
    f = _try("tn_surveys_all", f"{TWRA}/TADS_WadeSites2022/FeatureServer/0",
             fields="SITECODE,WATERNAME,YEAR_1,Common_Name,NUM_FISH,TARSPP,SAMPLE_TYP")
    if len(f):
        f["sp"] = f.Common_Name.fillna("").str.strip()
        f["is_trout"] = f.sp.str.contains("trout", case=False)
        f["all"] = f.TARSPP.fillna("").str.contains(r"(?i)\ball\b")
        _samples(f, ["SITECODE", "YEAR_1"], "Common_Name", "WATERNAME", "YEAR_1", f["all"], "TWRA survey",
                 "TWRA electrofishing sample")
        rows = []
        for (st, yr), g in f.groupby(["SITECODE", "YEAR_1"]):
            t = g[g.is_trout]
            if len(t):
                q = t.groupby(t.sp.str.lower()).NUM_FISH.sum()       # 0 = present, not counted
                rows.append((g.index[0], yr, True, f"TWRA electrofishing sample {int(yr)}: "
                             + ", ".join(sp_ + (f" ({int(n)})" if pd.notna(n) and n > 0 else "") for sp_, n in q.items()),
                             "brook trout" in q.index))
            elif g["all"].any() and g.sp.str.lower().nunique() >= 2:      # a sample of every fish, and no trout
                rows.append((g.index[0], yr, False, f"TWRA electrofishing sample {int(yr)}: no trout ({g.sp.str.lower().nunique()} other species)",
                             False))
        if rows:
            r = pd.DataFrame(rows, columns=["i", "year", "trout", "label", "brook"]).set_index("i")
            # per site: its latest sample, its latest with trout, and its latest with brook trout
            keep = r.assign(st=f.loc[r.index, "SITECODE"].values).sort_values("year").groupby(["st", "trout", "brook"]).tail(1)
            g = f.loc[keep.index]
            ev.append(_ev(g, "TWRA survey", g.WATERNAME.fillna("").str.title(), keep.year.values, keep.trout.values,
                          keep.label.values, lake=False, brook=keep.brook.values))
    # brook trout collected for TWRA's genetics study
    b = _try("tn_brook_genetics", f"{TWRA}/Brook_Trout_Genetics_ArcFormat_2025/FeatureServer/0",
             fields="Waterbody,Date,Genotyped_Samples__trimmed_")
    if len(b):
        yr = pd.to_datetime(b.Date, errors="coerce").dt.year
        n = pd.to_numeric(b.Genotyped_Samples__trimmed_, errors="coerce")
        ev.append(_ev(b, "TWRA survey", b.Waterbody, yr.values, True,
                      [f"TWRA brook trout genetics collection{f' {int(y)}' if pd.notna(y) else ''}"
                       + (f": {int(k)} brook trout" if pd.notna(k) else ": brook trout") for y, k in zip(yr, n)], lake=False,
                      brook=True))
    return ev, wa


# ---- Great Smoky Mountains National Park ----
GRSM_TROUT = "https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services/GRSM_TROUT_DISTRIBUTION/FeatureServer/0"


def _grsm():
    """The park's trout distribution map (its fisheries crew's sampling, mostly 2014 and 2018). Species codes 1-7
    only: code 8 ("No Fish") and blanks are streams not yet sampled, nearly all marked Raw or Invalid, not findings.
    Segments the park marks "Internal NPS Only" are left out, though the service hands them out."""
    t = _try("grsm_trout", GRSM_TROUT, where="DATAACCESS = 'Unrestricted' AND SPECIESCOMP IN ('1','2','3','4','5','6','7')",
             fields="STREAMNAME,SPECIESCOMP,VALID_RESULT,SOURCEDATE")
    if not len(t):
        return [], []
    t = t[t.VALID_RESULT.fillna("").ne("Invalid")]
    comp = {"1": "rainbow trout", "2": "brook trout", "3": "brown trout", "4": "rainbow and brown trout",
            "5": "rainbow and brook trout", "6": "brook and brown trout", "7": "rainbow, brook and brown trout"}
    yr = _ms(t.SOURCEDATE).dt.year
    return [], [_waters(t, t.STREAMNAME, [f"Trout stream: {comp.get(str(c).strip(), 'trout')} (GRSM fish distribution"
                                          + (f", {int(y)})" if pd.notna(y) else ")") for c, y in zip(t.SPECIESCOMP, yr)],
                        brook=[("brook" in comp.get(str(c).strip(), "")) for c in t.SPECIESCOMP])]


# ---- Eastern Band of Cherokee Indians (the Qualla Boundary) ----
EBCI = "https://services.arcgis.com/IT5YbezrAr6F9SXt/arcgis/rest/services"


def _ebci():
    """The tribe's fishing zones as its licensing map draws them: the Raven Fork trophy section and the stocked
    Enterprise Waters (both need a tribal fishing permit; the other Qualla Boundary waters are for enrolled members)."""
    wa = []
    for key, lyr, des in (("ebci_trophy", "Fish_Zone_Fly_Fishing_CR",
                           "Cherokee trophy water: fly fishing only, catch and release; tribal permit and special-use permit (EBCI)"),
                          ("ebci_enterprise", "Fish_Zone_Public_Fishing_Waters",
                           "Cherokee Enterprise Waters: stocked; tribal fishing permit (EBCI)")):
        z = _try(key, f"{EBCI}/{lyr}/FeatureServer/0", fields="Stream_Name,Zone")
        if len(z):
            wa.append(_waters(z, z.Stream_Name, des))
            if key == "ebci_enterprise":
                _stocked(z, z.Stream_Name, "EBCI", "Cherokee Enterprise Waters: stocked; tribal fishing permit (EBCI)")
    return [], wa


# ---- New York ----
NYDEC = "https://services6.arcgis.com/DZHaqZm9cxOD4CWM/ArcGIS/rest/services"


def _ny():
    ev, wa = [], []
    # DEC's categorized trout stream reaches (the 2020 statewide trout stream management plan): Wild-Quality, Stocked
    # and Stocked-Extended (a longer season), with the species stocked, when, and how many a year
    t = _try("ny_trout_streams", f"{NYDEC}/Inland_Trout_Stream_Fishing/FeatureServer/0",
             fields="WATER,MGMTCAT,HARVESTREG,STOCKEDSPECIES,SCHEDULE,TOTALTROUT")
    if len(t):
        cat = t.MGMTCAT.fillna("").str.strip()
        spp = t.STOCKEDSPECIES.fillna("").str.replace(r",\s*$", "", regex=True).str.strip().str.lower()
        cr = t.HARVESTREG.fillna("").str.contains("Catch and Release", case=False)
        kind = np.select([cat.eq("Wild-Quality"), cat.eq("Stocked-Extended"), cat.str.startswith("Stocked")],
                         ["Wild quality trout stream", "Stocked trout stream, extended season", "Stocked trout stream"],
                         "Trout stream")
        wa.append(_waters(t, t.WATER, [k + (f" ({s})" if s else "") + (", catch and release all year" if r else "")
                                       + " (NYSDEC)" for k, s, r in zip(kind, spp, cr)]))
        st = t[cat.str.startswith("Stocked").values & spp.ne("").values]
        if len(st):
            n = pd.to_numeric(st.TOTALTROUT, errors="coerce")
            ev.append(_ev(st, "NYSDEC stocking", st.WATER, THIS_YEAR, True,
                          [f"on New York's trout stocking list: {s}" + (f", {int(k):,} a year" if pd.notna(k) and k > 0 else "")
                           + (f" ({w.strip()})" if isinstance(w, str) and w.strip() else "")
                           for s, k, w in zip(spp[st.index], n, st.SCHEDULE)], lake=False))
    # waters classed for trout (T) or trout spawning (TS) in the water quality standards: DEC gives a water that class
    # where it holds trout, so it is the state's record of trout water. Stream lines only; lakes are left out
    c = _try("ny_wq_trout", f"{NYDEC}/Water_Quality_Classifications/FeatureServer/1", where="STANDARD LIKE '%(T%'",
             fields="STANDARD")
    if len(c):
        std = c.STANDARD.fillna("").str.strip()
        wa.append(_waters(c, "", [("Trout spawning water" if "(TS)" in s_ else "Trout water") + f", NY class {s_} (NYSDEC)"
                                  for s_ in std]))
    # public fishing access along trout streams: DEC's fishing rights easements (usually 33 ft of bank), and other
    # agencies' banks open to anglers
    p = _try("ny_pfr", f"{NYDEC}/Trout_Stream_Fishing_Access/FeatureServer/1", fields="WATER,AGENCY")
    if len(p):
        wa.append(_waters(p, p.WATER, "Public fishing access on a trout stream (" + p.AGENCY.fillna("NYS DEC").str.strip() + ")"))
    return ev, wa


# ---- Oregon ----
ODFW_FHD = "https://nrimp.dfw.state.or.us/arcgis/rest/services/FHD/OregonFishHabitatDistribution/MapServer"
# (layer, what the designation calls the fish, a water the source lists for wild brook trout): the stream layers; the
# lake layers beside them are left out (reaches stop at lake shores)
_OR_LAYERS = ((17, "rainbow trout", False), (15, "redband trout (native rainbow trout)", False),
              (19, "coastal cutthroat trout", False), (22, "westslope cutthroat trout", False),
              (21, "Lahontan cutthroat trout", False), (1, "bull trout", False), (24, "brook trout", True),
              (26, "brown trout", False))
_OR_BASIS = {"DocObsFish": "fish observed", "UndocObsFish": "fish observed", "DownstreamDocObsFish": "fish observed downstream",
             "ConcurProfOpinion": "biologists' opinion", "IndivProfOpinion": "a biologist's opinion",
             "HabitatEval": "habitat evaluation", "DocObsHabitat": "habitat observed"}


# ODFW's trout stocking (the user, 2026-12-01: the Oregon map gets "the Oregon/Washington stocking counts"). The
# schedule names a water and its section ("MCKENZIE R-2 (above Leaburg Dam)", "SANTIAM R, N FK-2"); the sites map names
# a water and a place on it ("North Santiam River - Idanha Bridge", "McKenzie River - upper"). They are joined by the
# water's words (_okey): abbreviations spelled out, "fork" and the section number dropped. Where the schedule stocks two
# sections of one water and a site says "lower" or "upper", the site takes the lowest or highest section; else a site
# takes all the water's sections. The fish: legals, trophies and brood fish (fingerlings are grown in lakes, not
# caught that year), planned for this calendar year (ODFW plans the year's weeks ahead; the weeks past are stocked
# as planned unless its weekly updates say otherwise)
ODFW_SCHEDULE = "https://myodfw.com/fishing/species/trout/stocking-schedule-print"
ODFW_SITES = ("1XrU6o1hz6iE7LCDCylxeF68umTc", "1LG-uzfXhVY0P0_JUBDUuBE6HSGI", "1NjkYZm2ah_UmHIzugZl11CfkLYc",
              "1g7kA11OVF21hcpatZCsu3UoUZSs")     # NW, SW, High Desert and NE Oregon, from myodfw.com/articles/trout-stocking-maps
# the schedule's zone -> the sites map of its region (ODFW_SITES' order): a water is matched within its own region, so a
# "BLUE LK" of one zone never takes another region's Blue Lake
ODFW_REGION = {"Willamette": 0, "Northwest": 0, "Southwest": 1, "Central": 2, "Southeast": 2, "Northeast": 3}
ODFW_SAME_LAKE_M = 5000     # sites of one lake's name farther apart than this are two lakes: the count is not given to either
ODFW_PAGE_CAP = 500                                # the print page's rows at most: a month that fills it is read by halves
_ABBR = {"r": "river", "cr": "creek", "crk": "creek", "fk": "fork", "n": "north", "s": "south", "m": "middle",
         "mid": "middle", "e": "east", "w": "west", "cst": "coast", "lk": "lake", "lks": "lakes", "pd": "pond",
         "pds": "ponds", "res": "reservoir", "mt": "mount", "ltl": "little", "littl": "little", "st": "saint"}


def _okey(name):
    """A water's name as a set of words, so ODFW's schedule and sites, and WDFW's release names, read alike."""
    w = re.sub(r"\(.*?\)|\d+(?:\.\d+)?", " ", str(name).replace("-", " - ").split(" - ")[0]).lower()
    words = [_ABBR.get(x, x) for x in re.findall(r"[a-z]+", w)]
    return frozenset(x for x in words if x not in ("fork", "the", "of", "and", "fmr", "formerly"))


def _week_start(txt):
    m = re.match(r"\s*([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),\s*(\d{4})", str(txt))
    return pd.to_datetime(f"{m.group(1)} {m.group(2)} {m.group(3)}", format="%b %d %Y", errors="coerce") if m else pd.NaT


def _odfw_schedule():
    """ODFW's stocking schedule for this calendar year: {"year", "rows": [[week, water, zone, legals, trophy, brood,
    fingerling, total], ...]}, read a week at a time (netfetch.fresh_copy); None where it can't be read."""
    def rows_of(a, b):
        r = netfetch.fetch("GET", ODFW_SCHEDULE, headers=UA, timeout=(20, 180),
                           params=dict(field_planned_stocking_date_value=f"{a:%Y-%m-%d}",
                                       field_planned_stocking_date_end_value=f"{b:%Y-%m-%d}"))
        out = []
        for tr in re.findall(r"<tr.*?</tr>", r.text, re.S):
            c = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()
                 for x in re.findall(r"<td.*?</td>", tr, re.S)]
            if len(c) >= 8:
                out.append(c[:8])
        return out

    def fetch():
        rows = []
        for m in range(1, 13):
            a = dt.date(THIS_YEAR, m, 1)
            b = dt.date(THIS_YEAR + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)
            got = rows_of(a, b)
            if len(got) >= ODFW_PAGE_CAP:
                got = rows_of(a, dt.date(THIS_YEAR, m, 15)) + rows_of(dt.date(THIS_YEAR, m, 16), b)
                if len(got) >= 2 * ODFW_PAGE_CAP - 1:
                    raise RuntimeError(f"ODFW's stocking schedule: {a:%B} fills the page even by halves")
            rows += got
        if not rows:
            raise RuntimeError("ODFW's stocking schedule gave no rows")
        return dict(year=THIS_YEAR, rows=rows)
    try:
        d = netfetch.fresh_copy("odfw-stocking", 7)
        if not d or d.get("year") != THIS_YEAR:
            d = netfetch.last_good("odfw-stocking", fetch, "ODFW's trout stocking schedule")
    except netfetch.NetworkDown:
        raise
    except (RuntimeError, requests.RequestException, ValueError):
        return None
    return d


def _odfw_sites():
    """ODFW's trout stocking sites: [[name, lon, lat, region], ...] from its four regional Google My Maps (KML); [] where
    they can't be read."""
    def fetch():
        out = []
        for mid in ODFW_SITES:
            t = netfetch.fetch("GET", f"https://www.google.com/maps/d/kml?mid={mid}&forcekml=1", headers=UA,
                               timeout=(20, 180)).text
            for pm in re.findall(r"<Placemark>(.*?)</Placemark>", t, re.S):
                n = re.search(r"<name>(.*?)</name>", pm, re.S)
                c = re.search(r"<Point>\s*<coordinates>\s*([-\d.]+),([-\d.]+)", pm, re.S)
                if n and c:
                    out.append([html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", n.group(1))).strip(),
                                float(c.group(1)), float(c.group(2)), ODFW_SITES.index(mid)])
        if len(out) < 100:
            raise RuntimeError(f"ODFW's stocking sites: only {len(out)} read")
        return out
    try:
        return netfetch.fresh_copy("odfw-stocking-sites-2", 30) or netfetch.last_good(
            "odfw-stocking-sites-2", fetch, "ODFW's trout stocking sites")
    except netfetch.NetworkDown:
        raise
    except (RuntimeError, requests.RequestException, ValueError):
        return []


ODFW_ONE_WATER_KM = 60     # a stream's NHD lines of one name lying no farther apart than this are one water
_ODFW_ABBR = (("R", "River"), ("Cr", "Creek"), ("Fk", "Fork"), ("N", "North"), ("S", "South"), ("E", "East"),
              ("W", "West"), ("MF", "Middle Fork"), ("NF", "North Fork"), ("SF", "South Fork"), ("L", "Lake"),
              ("Lk", "Lake"), ("Res", "Reservoir"), ("Pd", "Pond"), ("Ltl", "Little"))
def _odfw_name(w):
    """A schedule's water as NHD names it: "BLUE R" Blue River, "FALL CR (WILLAMETTE R)" Fall Creek, "POWDER R-2"
    Powder River (its basin and section dropped)."""
    n = re.sub(r"\s*\(.*?\)|-\d+\b", "", str(w)).strip()
    n = re.sub(r"'S\b", "'s", n.title())
    for a_, b_ in _ODFW_ABBR:
        n = re.sub(rf"(?<!')\b{a_}\b", b_, n, flags=re.I)
    return re.sub(r"\s+", " ", n).strip()


def _odfw_stocking():
    """ODFW's stocking sites in the area with this year's scheduled fish: stocking records (evidence) for streams
    and lakes, and stocked points with their counts and weeks for streams (_stocked). [] where either part is
    missing."""
    import troutcal
    d, sites = _odfw_schedule(), _odfw_sites()
    if not d or not sites:
        print("NOTE: ODFW's stocking schedule or sites not read: no Oregon stocking records this build")
        return []
    t = pd.DataFrame(d["rows"], columns=["week", "water", "zone", "legals", "trophy", "brood", "fingerling", "total"])
    t = t.drop_duplicates()
    num = lambda c: pd.to_numeric(t[c].astype(str).str.replace(",", ""), errors="coerce").fillna(0)
    t["n"] = num("legals") + num("trophy") + num("brood")
    t["when"] = t.week.map(_week_start)
    t = t[(t.n > 0) & t.when.notna()]
    t["key"] = t.water.map(_okey)
    t["region"] = t.zone.str.split("/").str[0].str.strip().map(ODFW_REGION)
    t["sec"] = pd.to_numeric(t.water.str.extract(r"-(\d+)\b", expand=False), errors="coerce")
    g = gpd.GeoDataFrame(pd.DataFrame(sites, columns=["name", "lon", "lat", "region"]),
                         geometry=gpd.points_from_xy([s[1] for s in sites], [s[2] for s in sites]), crs=4326).to_crs(CRS)
    g = g[g.intersects(_area_u)].reset_index(drop=True)
    g["key"] = g.name.map(_okey)
    # a lake, pond or reservoir: the last water word of the water's name says ("North Fork Reservoir", "Mill Pond Brook")
    kinds = g.name.str.split(" - ").str[0].str.findall(r"(?i)\b(?:lakes?|ponds?|reservoirs?|brook|river|creek|stream|run|"
                                                        r"branch|fork|outlet|canal|slough)\b")
    g["lake"] = [bool(k_) and bool(re.match(LAKE, k_[-1])) for k_ in kinds]
    rec, used = [], set()
    for _, s_ in g.iterrows():
        k = s_["key"]
        w = t[(t.key == k) & (t.region == s_["region"])]
        if not len(w):
            continue                   # a site not on this year's schedule
        used.update(w.water)
        same = g[(g.key == k) & (g.region == s_["region"])]
        if s_["lake"] and same.distance(s_.geometry).max() > ODFW_SAME_LAKE_M:
            continue                   # two lakes of one name: which one the schedule means is not known
        place = s_["name"].split(" - ", 1)[1].lower() if " - " in s_["name"] else ""
        secs = sorted(w.sec.dropna().unique())
        if len(secs) > 1 and re.search(r"\b(?:lower|upper)\b", place):
            w = w[w.sec == (secs[0] if "lower" in place else secs[-1])]
        hs = "".join(troutcal.CHARS[h] for h in sorted({2 * (x.month - 1) + (x.day >= 16) for x in w.when}))
        rec.append(dict(name=s_["name"], water=s_["name"].split(" - ")[0], n=int(w.n.sum()), k=len(w),
                        first=w.when.min(), last=w.when.max(), hs=hs, fish_key="OR|" + "|".join(sorted(w.water.unique())),
                        lake=s_["lake"], src="site",
                        geometry=s_.geometry))
    # a scheduled stream no stocking site matches (2026-12-02: 94 of 2026's 255 scheduled waters, 7 of them streams,
    # Blue River and Fall Creek among them, were left out): on NHD's lines of its name in the study area, where those
    # lie together (ODFW_ONE_WATER_KM across), so a name two creeks share stays unplaced
    for w_, gw in t[~t.water.isin(used)].groupby("water"):
        nm = _odfw_name(w_)
        if not nm or re.search(LAKE, nm) and not re.search(RUNNING, nm):
            continue
        nl = _named_lines()
        x = nl[(nl.key == _wkey(nm)) & nl.intersects(_area_u)]
        geom = x.union_all() if len(x) else None
        if geom is not None:
            b = geom.bounds
            if ((b[2] - b[0]) ** 2 + (b[3] - b[1]) ** 2) ** 0.5 > ODFW_ONE_WATER_KM * 1000:
                geom = None
        _lists.append(dict(state="OR", source="ODFW's stocking schedule", year=d["year"], water=nm, where=w_,
                           species="", geometry=geom))
        if geom is None:
            continue
        hs = "".join(troutcal.CHARS[h] for h in sorted({2 * (x_.month - 1) + (x_.day >= 16) for x_ in gw.when}))
        for p_ in _along(geom):
            rec.append(dict(name=nm, water=nm, n=int(gw.n.sum()), k=len(gw), first=gw.when.min(), last=gw.when.max(),
                            hs=hs, fish_key="OR|" + w_, lake=False, src="nhd", geometry=p_))
    if not rec:
        return []
    r = gpd.GeoDataFrame(rec, geometry="geometry", crs=CRS)
    _lists.extend(dict(state="OR", source="ODFW's stocking schedule", year=d["year"], water=w_, where=w_, species="",
                       geometry=g_) for w_, g_, s_ in zip(r.water, r.geometry, r.src) if s_ == "site" and not re.search(LAKE, w_))
    words = [f"ODFW's {d['year']} schedule: {n:,} trout in {k} stocking{'s' if k > 1 else ''}, "
             + (f"the week of {a:%b %-d}" if k == 1 else f"{a:%b %-d} to {b:%b %-d}")
             for n, k, a, b in zip(r.n, r.k, r["first"], r["last"])]
    ev = _ev(r, "ODFW stocking", r.water, d["year"], True, words, lake=r.lake.values)
    st = r[~r.lake]
    if len(st):
        _stocked(st, st.water, "OR", [words[i] for i in st.index], fish=st.n, fish_year=d["year"], fish_kind="planned",
                 fish_key=st.fish_key, hs=st.hs, last=st["last"].dt.strftime("%Y-%m-%d"))
    return [ev]


def _or():
    wa = []
    for lyr, fish, brook in _OR_LAYERS:
        g = _try(f"or_fhd_{lyr}", f"{ODFW_FHD}/{lyr}", where="fhdUseTy <> 'Historical'",
                 fields="fhdStNm,fhdUseTy,fhdBasis,fhdLifeHst")
        if not len(g):
            continue
        name = g.fhdStNm.fillna("").str.replace(r"(?i)^unnamed.*$", "", regex=True)
        basis = g.fhdBasis.map(_OR_BASIS).fillna("other basis")
        wa.append(_waters(g, name, [f"{fish[0].upper()}{fish[1:]} habitat ({b}; ODFW Fish Habitat Distribution)"
                                    for b in basis], brook=brook))
    return _odfw_stocking(), wa


# ---- Washington ----
SWIFD = "https://geodataservices.wdfw.wa.gov/arcgis/rest/services/MapServices/SWIFD/MapServer/0"
_WA_FISH = {"Rainbow Trout": "rainbow trout", "Coastal Cutthroat": "coastal cutthroat trout",
            "Westslope Cutthroat": "westslope cutthroat trout", "Dolly Varden/ Bull Trout": "bull trout (or Dolly Varden)",
            "Eastern Brook Trout": "brook trout", "Brown Trout": "brown trout"}
_WA_DIST = ("Documented", "Presumed", "Artificial - Documented", "Artificial - Presumed")


# WDFW's fish plants (the user, 2026-12-01, as for Oregon): every hatchery release with its numbers, place name and
# county, no coordinates. A stream's catchable trout ("Legals"; fry and fingerlings are for lakes and grow there) of this
# year, else last year's where this year has none yet, are put on SWIFD's line of that name (_okey) where exactly one
# stream (one LLID) in the area has it; a name two streams share, a lake or a pond has no place and is left out
WDFW_PLANTS = "https://data.wa.gov/resource/6fex-3r7d.json"


def _wdfw_plants(swifd):
    """Stocked lines (_stocked) for WDFW's stream plants on SWIFD's lines `swifd` (LLID, LLID_STRM_NAME)."""
    import troutcal
    def fetch():
        for yr in (THIS_YEAR, THIS_YEAR - 1):
            r = netfetch.fetch("GET", WDFW_PLANTS, headers=UA, timeout=(20, 180), params={
                "$select": "release_location,county,geo_code,species,release_start_date,number_released",
                "$where": f"release_year='{yr}' AND species_type='Trout/Kokanee' AND species<>'Kokanee' AND lifestage='Legals'",
                "$limit": 50000})
            rows = r.json()
            if not isinstance(rows, list):
                raise RuntimeError(f"WDFW's fish plants: {str(rows)[:100]}")
            if rows:
                return dict(year=yr, rows=rows)
        raise RuntimeError("WDFW's fish plants: no trout released this year or last")
    try:
        d = netfetch.fresh_copy("wdfw-plants", 7)
        if not d or d.get("year") not in (THIS_YEAR, THIS_YEAR - 1):
            d = netfetch.last_good("wdfw-plants", fetch, "WDFW's fish plants")
    except netfetch.NetworkDown:
        raise
    except (RuntimeError, requests.RequestException, ValueError):
        print("NOTE: WDFW's fish plants not read: no Washington stocking counts this build")
        return []
    p = pd.DataFrame(d["rows"])
    if not len(p) or not len(swifd):
        return []
    p["n"] = pd.to_numeric(p.number_released, errors="coerce").fillna(0)
    p["when"] = pd.to_datetime(p.release_start_date, errors="coerce")
    loc = p.release_location.fillna("").str.strip()
    stream = ~loc.str.contains(r"(?i)\b(?:LKS?|PDS?|RES|LAKES?|PONDS?|RESERVOIR|CANAL)\b") \
        & ~p.geo_code.fillna("").str.startswith("L")
    p = p[stream & (p.n > 0) & p.when.notna()].assign(key=loc[stream].map(_okey))
    sw = swifd.assign(key=swifd.LLID_STRM_NAME.fillna("").map(_okey))
    kind = frozenset(("river", "creek"))
    ev = []
    for key, w in p.groupby("key"):
        if not key:
            continue
        line = sw[sw.key == key] if key & kind else sw[sw.key.map(lambda x: x - kind) == key]
        n, k = int(w.n.sum()), len(w)
        hs = "".join(troutcal.CHARS[h] for h in sorted({2 * (x.month - 1) + (x.day >= 16) for x in w.when}))
        a, b = w.when.min(), w.when.max()
        sp = ", ".join(sorted({f"{x.strip().lower()} trout" for x in w.species.fillna("") if x.strip()}))
        note = (f"WDFW released {n:,} catchable trout here in {d['year']}" + (f" ({sp})" if sp else "")
                + f", in {k} plant{'s' if k > 1 else ''}, " + (f"on {a:%b %-d}" if k == 1 else f"{a:%b %-d} to {b:%b %-d}"))
        if line.LLID.nunique() == 1:
            line = line.drop_duplicates("geometry")
            name, geom = line.LLID_STRM_NAME.iat[0], line.union_all()
        else:
            # no SWIFD line of the name, or a name two streams share: NHD's lines of the name in the release's
            # counties (_stretch; 2026-12-02: these releases were left out)
            name = _odfw_name(re.sub(r"\s*\d+\.\d+\s*$", "", w.release_location.iat[0]))     # less its WRIA number
            geom = _stretch(name, [], sorted({c.strip() for c in w.county.fillna("") if c.strip()}), "53")
            line = gpd.GeoDataFrame(geometry=[geom], crs=CRS) if geom is not None and not geom.is_empty else None
        _lists.append(dict(state="WA", source="WDFW's fish plants", year=d["year"], water=name,
                           where=", ".join(sorted(w.release_location.str.strip().unique())), species=sp,
                           geometry=None if line is None else line.union_all()))
        if line is None:
            continue
        _stocked(line, name, "WA", note, fish=n, fish_year=d["year"], fish_kind="actual",
                 fish_key="WA|" + "|".join(sorted(w.release_location.str.strip().unique())), hs=hs,
                 last=f"{b:%Y-%m-%d}")
        pts = _along(line.union_all())
        if pts:
            pg = gpd.GeoDataFrame(geometry=pts, crs=CRS)
            ev.append(_ev(pg, "WDFW stocking", [name] * len(pg), d["year"], True, note))
    return ev


def _wa():
    # (cached as wa_swifd_llid since 2026-12-01: each line's LLID, for _wdfw_plants)
    g = _try("wa_swifd_llid", SWIFD, where="SPECIESRUN IN ({}) AND DISTTYPE_DESC IN ({})".format(
                 ", ".join(f"'{k}'" for k in _WA_FISH), ", ".join(f"'{d}'" for d in _WA_DIST)),
             fields="LLID,LLID_STRM_NAME,SPECIESRUN,DISTTYPE_DESC,USETYPE_DESC")
    if not len(g):
        return [], []
    ev = _wdfw_plants(g) or []
    name = g.LLID_STRM_NAME.fillna("").str.replace(r"(?i)^unnamed.*$", "", regex=True)
    fish = g.SPECIESRUN.map(_WA_FISH)
    dist = g.DISTTYPE_DESC.str.lower().str.replace("artificial - ", "introduced, ", regex=False)
    return ev, [_waters(g, name, [f"{f[0].upper()}{f[1:]}, {d} (WDFW SWIFD)" for f, d in zip(fish, dist)],
                        brook=(g.SPECIESRUN == "Eastern Brook Trout").values)]


# ---- eastern brook trout patches ----
TU = ("https://services1.arcgis.com/754BERmVIq3RqSf8/arcgis/rest/services/"
      "Most_Recent_Brook_Trout_Portolio_Assessment_Results/FeatureServer/0")
def _tu():
    p = fetch("tu_brook", TU, fields="Trout_community,Portfolio_category")
    if not len(p):
        return [], []
    # New York's patches (the only ones seen with these values, 2026-11-19) also cover catchments with no trout on
    # record and ones where brook trout are only predicted by a model: neither is a record of trout, so they are left
    # out (no trout-water label; nothing here lowers a score either). Brown-only and rainbow-only catchments have trout
    # but no brook trout
    raw = p.Trout_community.fillna("").str.strip()
    keep = ~raw.isin(["No trout documented", "Brook trout predicted"]).values
    p, raw = p[keep], raw[keep]
    if not len(p):
        return [], []
    # (Pennsylvania's patches say only "Allopatric" / "Sympatric": alone, or with other trout species not named)
    com = raw.replace({"Allopatric EBT": "brook trout only", "Sympatric EBT & BNT": "brook and brown trout",
                       "Sympatric EBT, BNT, & RBT": "brook, brown and rainbow trout",
                       "Sympatric EBT & RBT": "brook and rainbow trout", "Allopatric": "brook trout only",
                       "Allopatric brook trout": "brook trout only", "Sympatric": "brook trout with other trout",
                       "Sympatric brook trout": "brook trout with other trout",
                       "Brown trout only": "brown trout, no brook trout", "Rainbow trout only": "rainbow trout, no brook trout",
                       "Brown & rainbow trout only": "brown and rainbow trout, no brook trout"})
    # a community that names no brook trout (Pennsylvania's "Allopatric" / "Sympatric" are brook trout's): other trout
    other = ~raw.str.contains(r"(?i)brook|EBT|allopatric|sympatric").values
    return [], [_waters(p, com, np.where(other, "Wild trout patch (EBTJV / Trout Unlimited)",
                                         "Wild brook trout patch (EBTJV / Trout Unlimited)"), brook=~other)]



# ---- California's provisional stocking plan (2026-12-02) ----
# CDFW's yearly Provisional Stocking Document lists every water it plans to stock with trout and inland salmon: its
# county, the species, size, program and months. The map's California stocking came only from BIOS's plants of the
# last 12 months, which call every fish "Trout" (11_context.py); about two waters in five of the plan weren't among
# them. Read here for the species each water is stocked with (records along the water, for the species filter and the
# popup), as California's full list for the recall check, and as stocked water for the stocked score, as every other
# state's plan or schedule is (2026-12-03: 15 plan waters named on the maps, Bishop, Lone Pine and Independence Creeks
# among them, weren't marked stocked), its season the plan's months; where CDFW planted the water in the last 12 months,
# its plants stand for it (11_context.py)
CA_PLAN = "https://nrm.dfg.ca.gov/FileHandler.ashx?DocumentID=74004"
CA_SIZES = r"(?:Catchable|Sub-?catchable|Fingerling|Fry|Yearling|Brood(?:stock)?|Trophy|Adult|Advanced Fingerling)"
def _ca_plan_rows():
    """The plan's rows: [region, the words before the species (county and water), species, size, program, months]."""
    def fetch_():
        import pypdf
        raw = netfetch.get(CA_PLAN, headers=UA, timeout=(20, 300)).content
        text = "\n".join(pg.extract_text() or "" for pg in pypdf.PdfReader(io.BytesIO(raw)).pages)
        yr = re.search(r"(\d{4}) Provisional Stocking", text)
        rows = []
        for ln in text.splitlines():
            m = re.match(rf"^(R\d)\s+(.+?)\s+({CA_SIZES})\s+(Put and (?:Take|Grow))\s*(.*)$", ln.strip())
            if m:
                rows.append([m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)])
        if len(rows) < 100:
            raise RuntimeError(f"CDFW's provisional stocking document: only {len(rows)} rows read")
        return {"year": int(yr.group(1)) if yr else THIS_YEAR, "rows": rows}
    try:
        return netfetch.fresh_copy("ca-stocking-plan", 30) or netfetch.last_good("ca-stocking-plan", fetch_,
                                                                                 "CDFW's provisional stocking document")
    except netfetch.NetworkDown:
        raise
    except (RuntimeError, requests.RequestException, ValueError, ImportError):
        return None


_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
           "december"]
def _plan_months(text):
    """The half-months (troutcal.CHARS letters) of a plan's months ("April-November", "January-April & October-December",
    "March & October"); a run the document's line cut off ("January-March &", "January-April & November-") gives what
    it names"""
    import troutcal
    hs = set()
    for part in re.split(r"\s*[&,]\s*", str(text or "").lower()):
        m = [_MONTHS.index(w) for w in re.findall(r"[a-z]+", part) if w in _MONTHS]
        if not m:
            continue
        a, b = (m[0], m[-1]) if "-" in part and len(m) > 1 else (m[0], m[0])
        for k in range(a, b + 1 if b >= a else b + 13):
            hs |= {2 * (k % 12), 2 * (k % 12) + 1}
    return "".join(troutcal.CHARS[h] for h in sorted(hs))


def _ca_plan():
    import troutspecies
    d = _ca_plan_rows()
    if not d:
        return [], []
    cty = _places("06")
    cty = cty[cty.kind == "county"]
    ckeys = set(cty.key)
    sites = []
    for reg, left, size, prog, months in d["rows"]:
        w = left.split()
        # the species: the shortest run of last words that names one, longer while a longer run names another
        # ("Eagle Lake Trout" is an Eagle Lake rainbow, not a lake trout)
        k, best = None, None
        for i in range(1, min(6, len(w))):
            sp = troutspecies.named(" ".join(w[-i:]), with_kinds=True)
            if sp and (best is None or sp != best):
                k, best = i, sp
            elif best is not None:
                break
        if k is None or not (_spp_named(" ".join(w[-k:]))):
            continue
        rest = w[:-k]
        # the county: the longest run of first words that names a county of the study area
        c = next((j for j in range(min(3, len(rest) - 1), 0, -1) if _tkey(" ".join(rest[:j])) in ckeys), None)
        if c is None:
            continue
        water, county, species = " ".join(rest[c:]), " ".join(rest[:c]), " ".join(w[-k:])
        if re.search(LAKE, water) and not re.search(RUNNING, water):
            continue
        base = re.sub(r"(?i)[\s,]+(?:lower|middle|upper)$", "", water).strip(" ,")
        geom = _stretch(base, [], county, "06")
        _lists.append(dict(state="CA", source="CDFW's provisional stocking document", year=d["year"], water=base,
                           where=f"{water}, {county} County ({months})", species=species, geometry=geom))
        if geom is not None and not geom.is_empty:
            mo = re.sub(r"[\s,&-]+$", "", months)
            sites.append(dict(water=base, label=f"on CDFW's {d['year']} stocking plan ({species}, {size.lower()}, "
                                                 f"{prog.lower()}, {mo})", hs=_plan_months(months), geometry=geom))
    if not sites:
        return [], []
    st = gpd.GeoDataFrame(sites, crs=CRS)
    _stocked(st, st.water, "CA:plan", [f"{l_} (CDFW)" for l_ in st.label], hs=st.hs.where(st.hs.ne(""), None))
    pts = [(i_, p_) for i_, g_ in zip(st.index, st.geometry) for p_ in _along(g_)]
    if not pts:
        return [], []
    pg = gpd.GeoDataFrame(dict(i=[i_ for i_, _ in pts]), geometry=[p_ for _, p_ in pts], crs=CRS)
    return [_ev(pg, "CDFW stocking plan", st.water.reindex(pg.i).values, d["year"], True,
                st.label.reindex(pg.i).values)], []

# ---- the Water Quality Portal's fish community samples, on every map (wqpfish.py) ----
WQP_ORGS = {"21NC01WQ": "NC DEQ", "21NC03WQ": "NC DEQ", "GAEPD": "GA EPD", "GAEPD_WQX": "GA EPD", "NJDEP_BFBM": "NJDEP",
            "IDEQ_WQX": "Idaho DEQ", "TDECWR": "TDEC", "NARS_WQX": "EPA NRSA", "NARS": "EPA NRSA",
            "DRBC": "Delaware River Basin Commission", "11NPSWRD_WQX": "National Park Service"}
WQP_SKIP = ("CT_DEP01_WQX",)       # CT DEEP's own samples, read whole from its layer (_ct)
# the water a Portal site's name names: "Big Laurel Ck at SR 1234 nr Marshall" -> "Big Laurel Ck"
WQP_AT = re.compile(r"(?i)\s+(?:at|nr\.?|near|above|abv\.?|below|blw\.?|upstream|downstream|@|off|in|from|-|,).*$")


def _wqp():
    """Every fish community sample the Water Quality Portal holds on the map (wqpfish.samples): all its species to
    fish() (full samples: the programs sample every fish), and, as CT DEEP's, the trout records: per site its latest
    sample with trout, and its latest of 2 species or more with none ("no trout")."""
    import wqpfish
    s = wqpfish.samples((_W, _S, _E, _N), _area_u)
    s = s[~s.org.isin(WQP_SKIP)] if len(s) else s
    if not len(s):
        return [], []
    who = s.org.map(lambda o: WQP_ORGS.get(o, o))
    s["water"] = s.water.fillna("").str.replace(WQP_AT, "", regex=True).str.replace(r"\b(?:Ck|Cr|Crk)\b\.?", "Creek", regex=True)\
        .str.replace(r"\bR\b\.?$", "River", regex=True).str.strip().str.title()
    return [_community(s, who)], []


def _community(s, who):
    """Community samples (s: water, year, species, geometry; who: each one's agency) that took every fish: all their
    species to fish() (full), and, as CT DEEP's, the trout records: per site its latest sample with trout, and its
    latest of 2 species or more with none ("no trout")."""
    s = s.assign(who=pd.Series(who, index=s.index).values)
    s["trout"] = [any(fishspecies.is_trout(x) for x in str(v).split(", ")) for v in s.species]
    _fish.append(gpd.GeoDataFrame(dict(kind=[f"{w} survey" for w in s.who], water=s.water.values, year=s.year.values,
                                       species=s.species.values, full=True,
                                       label=[f"{w} fish sample {int(y)}" for w, y in zip(s.who, s.year)]),
                                  geometry=s.geometry.values, crs=CRS))
    n = s.species.str.split(", ").map(lambda v: len([x for x in v if x]))
    s = s.assign(n=n.values, site=[f"{g.x:.0f},{g.y:.0f}" for g in s.geometry])
    s = s[s.trout | (s.n >= 2)].sort_values("year")
    keep = s.groupby(["site", "trout"]).tail(1)
    tr = keep.species.str.split(", ").map(lambda v: ", ".join(x for x in v if fishspecies.is_trout(x)))
    lab = [f"{w} fish sample {int(y)}: " + (t_ if f_ else f"no trout ({k} other species)")
           for w, y, t_, f_, k in zip(keep.who, keep.year, tr, keep.trout, keep.n)]
    return _ev(keep, [f"{w} survey" for w in keep.who], keep.water, keep.year.values, keep.trout.values, lab, lake=False,
               brook=tr.str.contains("brook trout").values)


# USGS's compilation of brook trout counts in southern Appalachia, 1958-2021 (ScienceBase 6439af5dd34ee8d4ade231f8,
# doi:10.5066/P9DQID6G, public domain): 7,939 samples by ten agencies and universities (Shenandoah National Park, VA
# DWR, NCWRC, TWRA, GA DNR, the Smokies...), YOY and adults per pass, zero catches kept (the sources audit's studies
# list, 2026-12-03). A sample that caught brook trout is a trout record (wild brook trout: the counts are of wild fish).
# A zero catch says only that no brook trout were caught, not that no trout were (the samples count brook trout
# alone), so it is no "no trout" record. Samples with no coordinates (some GA DNR rows give a COMID only) are left out
USGS_BKT_ITEM = "https://www.sciencebase.gov/catalog/item/6439af5dd34ee8d4ade231f8"


def _usgs_bkt():
    p = f"{NATIONAL}/usgs_se_brook_trout/SE_BKT_SampleCounts.csv"
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)

        def refresh():
            fs = netfetch.fetch("GET", USGS_BKT_ITEM, params=dict(format="json"), headers=UA, timeout=60).json()["files"]
            u = next(f["url"] for f in fs if f["name"] == "SE_BKT_SampleCounts.csv")
            open(p + ".tmp", "wb").write(netfetch.fetch("GET", u, headers=UA, timeout=300).content)
            os.replace(p + ".tmp", p)
        try:
            netfetch.keep_old(p, refresh, "USGS's southern Appalachian brook trout counts")
        except Exception as e:     # noqa: BLE001
            print(f"NOTE: USGS's southern Appalachian brook trout counts not read ({netfetch._short(e)}); left out")
            return [], []
    t = pd.read_csv(p, na_values=["NA"])
    t = t[t.Latitude.between(_S, _N) & t.Longitude.between(_W, _E)]
    if not len(t):
        return [], []
    n = t.filter(regex=r"^pass\d_(?:YOY|Adult)$").sum(axis=1, min_count=1)
    t = t.assign(n=n, year=pd.to_datetime(t.SampleDate, errors="coerce", format="%m/%d/%Y").dt.year)
    t = t[(t.n > 0) & (t.year >= RECORDS_SINCE)]
    g = gpd.GeoDataFrame(t, geometry=gpd.points_from_xy(t.Longitude, t.Latitude), crs=4326).to_crs(CRS)
    g = g[g.intersects(_area_u)]
    if not len(g):
        return [], []
    g = g.sort_values("year").groupby([g.Latitude.round(5), g.Longitude.round(5)]).tail(1)    # each site's latest
    lab = [f"{s_} brook trout sample {int(y)}: brook trout ({int(k)})" for s_, y, k in zip(g.Source, g.year, g.n)]
    return [_ev(g, "USGS brook trout survey", g.StreamName.fillna("").astype(str), g.year.values, True, lab, lake=False,
                brook=True)], []


# Field studies' fish samples from EDI (the Environmental Data Initiative), converted to one table by
# tools/edi_fish.py from the packages the user's EDI account downloaded (2026-12-03): Coweeta LTER's fish communities
# and assemblages, Peeks Creek and six reference streams (USFS), the H.J. Andrews Forest's stream vertebrates and Mack
# Creek's cutthroat. Every sample took every fish it met (multi-pass electrofishing), so they are community samples
# (_community). Only samples with coordinates are kept in data/edi_fish_samples.csv (the Sierra Lakes Inventory
# withholds its lakes' places)
EDI_FISH = f"{ROOT}/data/edi_fish_samples.csv"
EDI_WHO = {"knb-lter-cwt": "Coweeta LTER", "knb-lter-and": "Andrews Forest LTER", "edi.704": "USFS Peeks Creek"}


def _edi():
    if not os.path.exists(EDI_FISH):
        return [], []
    t = pd.read_csv(EDI_FISH)
    t = t[t.lat.between(_S, _N) & t.lon.between(_W, _E)]
    if not len(t):
        return [], []
    g = gpd.GeoDataFrame(t.assign(species=t.species.fillna(""), water=t.water.fillna("")),
                         geometry=gpd.points_from_xy(t.lon, t.lat), crs=4326).to_crs(CRS)
    g = g[g.intersects(_area_u)]
    if not len(g):
        return [], []
    who = [next((v for k, v in EDI_WHO.items() if p_.startswith(k)), p_) for p_ in g.package]
    return [_community(g, who)], []


def _nfhp():
    """NFHP's 2010 community fish data (nfhpfish.py: whole-community samples, 1990-2008), as the Portal's."""
    import nfhpfish
    s = nfhpfish.samples((_W, _S, _E, _N), _area_u)
    return ([_community(s, s.source)] if len(s) else []), []


# CDFW's "Fish - High Mountain Lakes" [ds102] (BIOS, CC BY 4.0): every species caught in each lake survey, 1995-2010
# (CDFW's own, the Sierra Lakes Inventory Project's part, Redwood Sciences Lab's; the national parks are not in it), all
# stored (fish()). A survey is a lake and a year: a record at the lake (lake True, which no creek reads) naming the
# salmonids it caught (hybrids name none), or, where it caught none of them, a record of none ("no fish caught", or "no
# trout, char or salmon caught (N other species)"): the lakes' fish class and their species (maplakes.py), never a score
CDFW_LAKES = "https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/biosds102_fmu/FeatureServer/0"


def _cdfw_lakes():
    g = _try("cdfw_lakes", CDFW_LAKES, fields="SpeciesName,ScientificName,SurveyDate,FishCount,FishNotPresent,"
             "CaLakesID,HML_ID,LakeName")
    if not len(g):
        return [], []
    g["yr"] = _ms(g.SurveyDate).dt.year
    g = g[g.yr >= RECORDS_SINCE]
    g["lake_id"] = g.CaLakesID.fillna(g.HML_ID).astype(str)
    # every species of each survey (fish(): stored, the map reads the shown ones); "Unknown fish or herp" names none
    _samples(g, ["lake_id", "yr"], "SpeciesName", "LakeName", "yr", pd.Series(False, index=g.index),
             "CDFW lake survey", "CDFW lake survey")
    g["sal"] = [bool(n_) and fishspecies.is_trout(n_) and fishspecies.shown(fishspecies.name(n_))
                and not re.search(r"(?i)hybrid", str(n_)) for n_ in g.SpeciesName.fillna("")]
    rows = []
    for (lk, y), x in g.groupby(["lake_id", "yr"]):
        mine = x[x.sal]
        if len(mine):
            q = mine.groupby(mine.SpeciesName.map(fishspecies.name)).FishCount.apply(
                lambda v: pd.to_numeric(v, errors="coerce").sum(min_count=1))
            what = ", ".join(s_ + (f" ({int(k)})" if pd.notna(k) and k > 0 else "") for s_, k in q.items())
            rows.append((x.index[0], y, True, f"CDFW lake survey {int(y)}: {what}"))
        else:
            other = x.SpeciesName.dropna().map(fishspecies.name).dropna().nunique()
            rows.append((x.index[0], y, False, f"CDFW lake survey {int(y)}: " + (
                f"no trout, char or salmon caught ({other} other species)" if other else "no fish caught")))
    if not rows:
        return [], []
    r = pd.DataFrame(rows, columns=["i", "year", "trout", "label"])
    x = g.loc[r.i.values]
    return [_ev(x, "CDFW lake survey", x.LakeName, r.year.values, r.trout.values, r.label.values, lake=True)], []


# ---- More agency fish surveys of Virginia and Vermont (the inventory's unread survey rows, 2026-12-10): every species
# stored (fish()), the trout records from full community samples as the others' (_community) ----
def _meets(ext):
    w, s, e, n = ext
    return not (_E < w or _W > e or _N < s or _S > n)


def _irma_file(ref, pick, path, what, days=180):
    """A public file of an NPS DataStore reference (IRMA's REST list of its files; pick(name, description) chooses one),
    kept at path and refreshed every `days` days; its last kept copy when IRMA can't be read."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path) and os.environ.get("REFRESH") != "1" and time.time() - os.path.getmtime(path) < days * 86400:
        return path
    def refresh():
        fs = netfetch.fetch("GET", f"https://irmaservices.nps.gov/datastore/v7/rest/Reference/{ref}/DigitalFiles",
                            headers=UA, timeout=60).json()
        f = next(x for x in fs if pick(x.get("fileName", ""), x.get("description", "")))
        with open(path + ".tmp", "wb") as o:
            o.write(netfetch.fetch("GET", f["downloadLink"], headers=UA, timeout=(30, 900)).content)
        os.replace(path + ".tmp", path)
    netfetch.keep_old(path, refresh, what)
    return path


# Shenandoah National Park's Aquatic Macroinvertebrate and Fisheries Monitoring (NPS DataStore 2317445, the 2026-03-09
# export, public domain): the park's electrofishing visits since 1982 at about 250 sites, every species found (game fish
# measured one by one, the others counted), "No Fish" visits kept. The CSV tables of its Access database: R_SiteVisits
# (visit, date, site), W_FI_Gamefish and W_FI_Non_Gamefish (species per visit), R_zdd_Sites (UTM 17N, NAD83: the
# lat/lon columns are rounded to 0.01 degree), W_FI_zdd_FISH_Species (codes). Its VA_DGIF_CWSS tables are the same visits
# as DGIF's cold water stream survey holds them (1,544 of 1,549 shared), so they aren't read twice. A park visit takes
# every fish: a community sample (_community; a visit with no trout among two or more species is a "no trout" record
# under the scores' rule: recent, and no later survey found trout)
SHEN_FISH_REF, SHEN_FISH_EXTENT = 2317445, (-78.85, 38.15, -77.95, 39.05)


def _shen_fish():
    if not _meets(SHEN_FISH_EXTENT):
        return [], []
    import zipfile
    try:
        z = zipfile.ZipFile(_irma_file(SHEN_FISH_REF, lambda n, d: n.lower().endswith(".zip") and "text" in d.lower(),
                                       f"{NATIONAL}/shen_fish/shen_fish_csv.zip", "Shenandoah NP's fisheries monitoring"))
    except Exception as e:      # noqa: BLE001
        print(f"NOTE: Shenandoah NP's fisheries monitoring not read ({netfetch._short(e)}); left out")
        return [], []
    tab = lambda n: pd.read_csv(z.open(next(x for x in z.namelist() if x.endswith(f"__{n}.txt"))), low_memory=False,
                                encoding="latin-1")
    v, g, ng, st, sp = (tab(n) for n in ("R_SiteVisits", "W_FI_Gamefish", "W_FI_Non_Gamefish", "R_zdd_Sites",
                                          "W_FI_zdd_FISH_Species"))
    # "Trout- Brook" -> "brook trout", "Chubsucker, Creek" -> "creek chubsucker"; "No Fish", "Not Shocked" name none
    cn = {a: fishspecies.name(re.sub(r"^\s*(.+?)-\s+(.+?)\s*$", r"\2 \1", str(c)))
          for a, c in zip(sp.ACRONYM, sp.COMMONNAME)}
    rows = pd.concat([g[["SiteVisit_ID", "SPECIES"]], ng[["SiteVisit_ID", "SPECIES"]]], ignore_index=True)
    skip = set(rows.SiteVisit_ID[rows.SPECIES.astype(str).str.fullmatch("NotShockd")])
    rows = rows[~rows.SiteVisit_ID.isin(skip)]
    per = rows.groupby("SiteVisit_ID").SPECIES.agg(lambda c: ", ".join(sorted({cn.get(x) for x in c if cn.get(x)})))
    v = v[v.SiteVisit_ID.isin(per.index)].assign(year=pd.to_datetime(v.sDate, errors="coerce", format="mixed").dt.year)
    v = v[v.year >= RECORDS_SINCE].merge(st[["SiteID", "STREAM", "UTMX_E", "UTMY_N"]], left_on="SITEID",
                                         right_on="SiteID", how="inner").dropna(subset=["UTMX_E", "UTMY_N"])
    if not len(v):
        return [], []
    s = gpd.GeoDataFrame(dict(water=v.STREAM.fillna("").astype(str).str.strip().values, year=v.year.values,
                              species=v.SiteVisit_ID.map(per).values),
                         geometry=gpd.points_from_xy(v.UTMX_E, v.UTMY_N), crs=26917).to_crs(CRS)
    s = s[s.intersects(_area_u)].reset_index(drop=True)
    return ([_community(s, pd.Series("Shenandoah NP", index=s.index))] if len(s) else []), []


# USGS's "Fish communities in Shenandoah Valley streams, 2021" (Virginia Tech for USGS, doi:10.5066/P9WJ7ZT5, public
# domain): two-pass electrofishing at 30 valley streams, every species with its count. The data give each site's stream
# name and HUC12, no coordinates: a site is put on the NHD line of its name inside its HUC12 (the middle of that creek's
# line there; a name with a county added, "Mill Creek Rockbridge", is the creek "Mill Creek"). So placed, a sample says
# the creek, not the spot: its species are stored and shown as presence, and it makes no trout record (no "no trout")
USGS_SHEN_VALLEY = "https://www.sciencebase.gov/catalog/item/63f53ef9d34efa0476b04ecd"
USGS_SHEN_VALLEY_EXTENT = (-79.7, 37.6, -77.6, 39.7)


def _usgs_shen_valley():
    if not _meets(USGS_SHEN_VALLEY_EXTENT):
        return [], []
    d = f"{NATIONAL}/usgs_shen_valley_2021"
    ps = [f"{d}/reach.csv", f"{d}/catch.csv"]
    os.makedirs(d, exist_ok=True)
    if not all(os.path.exists(p) for p in ps):
        def refresh():
            fs = netfetch.fetch("GET", USGS_SHEN_VALLEY, params=dict(format="json"), headers=UA, timeout=60).json()["files"]
            for key, p in (("ReachInfo", ps[0]), ("FishCatch", ps[1])):
                u = next(f["url"] for f in fs if key in f["name"])
                with open(p + ".tmp", "wb") as o:
                    o.write(netfetch.fetch("GET", u, headers=UA, timeout=300).content)
            for p in ps:
                os.replace(p + ".tmp", p)
        try:
            netfetch.keep_old(ps, refresh, "USGS's Shenandoah Valley fish communities 2021")
        except Exception as e:      # noqa: BLE001
            print(f"NOTE: USGS's Shenandoah Valley fish communities not read ({netfetch._short(e)}); left out")
            return [], []
    r = pd.read_csv(ps[0], encoding="latin-1").drop_duplicates("SiteID")
    c = pd.read_csv(ps[1], encoding="latin-1")
    c = c[pd.to_numeric(c.TotalCatch, errors="coerce").fillna(0) > 0]
    spp = c.groupby("SiteID").CommonName.agg(lambda v: ", ".join(sorted({n for n in map(fishspecies.name, v) if n})))
    r = r.assign(huc12=r.HUC12.astype(str).str.replace("huc_", "", regex=False),
                 year=pd.to_datetime(r.Date, errors="coerce", format="mixed").dt.year)
    rows = []
    for hu4, rr in r.groupby(r.huc12.str[:4]):
        p = f"{NATIONAL}/NHD_H_{hu4}_HU4_GPKG.gpkg"
        if not os.path.exists(p):
            continue
        hu = gpd.read_file(p, layer="WBDHU12", where="huc12 IN ({})".format(",".join(f"'{h}'" for h in set(rr.huc12))))
        hu_crs, hu = hu.crs, hu.to_crs(CRS)
        for x in rr.itertuples():
            poly = hu[hu.huc12 == x.huc12]
            if not len(poly):
                continue
            fl = gpd.read_file(p, layer="NHDFlowline", bbox=tuple(poly.to_crs(hu_crs).total_bounds), columns=["gnis_name"]).to_crs(CRS)
            fl = fl[fl.gnis_name.notna() & fl.intersects(poly.geometry.iat[0])]
            nm = str(x.SiteName).strip().lower()
            ok = fl.gnis_name.str.lower().map(lambda g: nm == g or (nm.startswith(g + " ") and len(nm[len(g):].split()) == 1))
            if not ok.any():
                continue
            g_ = fl[ok]
            best = g_.assign(L=g_.length).groupby("gnis_name").L.sum().idxmax()
            line = shapely.line_merge(shapely.union_all(g_[g_.gnis_name == best].geometry.intersection(poly.geometry.iat[0]).values))
            pt = line.interpolate(0.5, normalized=True) if line.geom_type == "LineString" else line.representative_point()
            rows.append(dict(water=best, year=x.year, species=spp.get(x.SiteID, ""), geometry=pt))
    if not rows:
        return [], []
    g = gpd.GeoDataFrame(pd.DataFrame(rows), geometry="geometry", crs=CRS)
    g = g[g.intersects(_area_u) & (g.year >= RECORDS_SINCE)]
    if len(g):
        _fish.append(gpd.GeoDataFrame(dict(kind="USGS fish survey (placed by creek name)", water=g.water.values,
                                           year=g.year.values, species=g.species.values, full=False,
                                           label=[f"USGS Shenandoah Valley fish sample {int(y)}" for y in g.year]),
                                      geometry=g.geometry.values, crs=CRS))
    return [], []


# Vermont Fish & Wildlife's historic e-fishing sites as USFWS's Lake Champlain office hosts them (VFWD_HistoricSites:
# one row per species per visit, with its date, place and VT F&W species code): presence records (no score)
USFWS_VT = "https://services.arcgis.com/QVENGdaPbd4LUkLV/arcgis/rest/services"
VT_CODES = {"BKT": "brook trout", "BNT": "brown trout", "BRT": "brown trout", "RBT": "rainbow trout", "LAT": "lake trout",
            "LLS": "atlantic salmon", "SLS": "slimy sculpin", "BND": "blacknose dace", "LND": "longnose dace",
            "CRC": "creek chub", "WHS": "white sucker"}


def _vfwd_historic():
    h = _try("vfwd_historic", f"{USFWS_VT}/VFWD_HistoricSites/FeatureServer/0", fields="SiteName,Date,FishCode")
    if not len(h):
        return [], []
    h["year"] = pd.to_datetime(h.Date, errors="coerce", format="mixed").dt.year
    h["sp"] = h.FishCode.fillna("").astype(str).str.strip().str.upper().map(lambda c: VT_CODES.get(c, c.lower()))
    h = h[h.year >= RECORDS_SINCE]
    if len(h):
        _samples(h, ["SiteName", "Date"], "sp", "SiteName", "year", pd.Series(False, index=h.index),
                 "VT F&W e-fishing record", "VT Fish & Wildlife e-fishing record")
    return [], []


def _survey_files():
    """Every agency survey of data/survey_sources.json and the report tables of data/survey_pdf (surveyfiles.py) whose
    extent meets the map: all species stored (fish()); a full community sample is also a trout record, found or none
    (_community); a lake's samples are stored and read as lake presence only."""
    import surveyfiles
    ev = []
    bounds = (_W, _S, _E, _N)

    def put(s, who, key, full, title):
        if not len(s):
            return
        g = gpd.GeoDataFrame(s.assign(water=s.water.fillna("").astype(str).str.strip()),
                             geometry=gpd.points_from_xy(s.lon, s.lat), crs=4326).to_crs(CRS)
        g = g[g.intersects(_area_u) & (g.year.isna() | (g.year >= RECORDS_SINCE))]
        if "absent" in g:       # a list of sites that found no trout (Maryland's NoTrout layer): trout-none records
            nz = g[g.absent.fillna(False).astype(bool) & g.year.notna()].reset_index(drop=True)
            if len(nz):
                ev.append(_ev(nz, f"{who} survey", nz.water, nz.year.values, False,
                              [f"{title} {int(y)}: no trout found" for y in nz.year], lake=False))
            g = g[~g.absent.fillna(False).astype(bool)]
        g = g[g.species.ne("")]
        if not len(g):
            return
        comm = g[full & ~g.lake.astype(bool) & g.year.notna()].reset_index(drop=True)
        if len(comm):
            ev.append(_community(comm, pd.Series(who, index=comm.index)))
        rest = g[~(full & ~g.lake.astype(bool) & g.year.notna())]
        if len(rest):
            _fish.append(gpd.GeoDataFrame(dict(
                kind=f"{who} survey record", water=rest.water.values, year=rest.year.values, species=rest.species.values,
                full=False, label=[f"{title} {int(y)}" if pd.notna(y) else title for y in rest.year]),
                geometry=rest.geometry.values, crs=CRS))

    for sp in surveyfiles.specs():
        if not surveyfiles.meets(sp.get("extent") or (-180, -90, 180, 90), bounds):
            continue
        put(surveyfiles.samples(sp, bounds), sp.get("agency") or sp["key"], sp["key"], bool(sp.get("full_community")),
            sp.get("agency") or sp["key"])
    for key, t_ in surveyfiles.pdf_samples(bounds).items():
        for full, g in t_.groupby("full"):
            put(g, key.replace("_", " "), key, bool(full), key.replace("_", " "))
    return ev, []


_BY_SOURCE = (("cdfw_trout", _ca_plan), ("ct_trout", _ct), ("vt_trout", _vt), ("va_trout", _va), ("ga_trout", _ga), ("wy_trout", _wy),
              ("id_trout", _id), ("pa_trout", _pa), ("de_trout", _de), ("ebci_trout", _ebci), ("nc_trout", _nc),
              ("tn_trout", _tn), ("grsm_trout", _grsm), ("ny_trout", _ny), ("or_trout", _or), ("wa_trout", _wa), ("wv_trout", _wv), ("ma_trout", _ma), ("ri_trout", _ri), ("md_trout", _md),
              ("sc_trout", _sc), ("nj_trout", _nj), ("mt_trout", _mt), ("co_trout", _co), ("ut_trout", _ut), ("nv_trout", _nv),
              ("nm_trout", _nm), ("az_trout", _az), ("nh_trout", _nh), ("ky_trout", _ky),
              ("tu_brook_trout", _tu))       # state designations first: a reach's label is the first that covers it
_done = None
def _load():
    global _done
    if _done is None:
        ev, wa = [], []
        del _stk[:], _sal_ev[:], _sal_wa[:], _lists[:], _events[:], _fish[:]
        for src, fn in _BY_SOURCE + (("streamnet", _streamnet), ("wqp_fish", _wqp), ("nfhp_fish", _nfhp),
                                      ("usgs_bkt", _usgs_bkt), ("edi_fish", _edi), ("cdfw_lakes", _cdfw_lakes),
                                      ("shen_fish", _shen_fish), ("usgs_shen_valley", _usgs_shen_valley),
                                      ("vfwd_historic", _vfwd_historic), ("survey_files", _survey_files)):
            if src in ("wqp_fish", "nfhp_fish", "usgs_bkt", "edi_fish", "shen_fish", "usgs_shen_valley", "vfwd_historic",
                       "survey_files") or (has(src) if src not in ("streamnet", "cdfw_lakes")
                                                                             else any(has(x) for x in _SN_STATES) if src == "streamnet"
                                                                             else has("cdfw_trout")):
                before, k0, s0, w0, f0 = netfetch.stale_names(), len(_stk), len(_sal_ev), len(_sal_wa), len(_fish)
                e, w = fn() or ([], [])
                old = netfetch.stale_names() - before      # this source's downloads read from an earlier copy
                ev += [netfetch.tag(x, "label", *old) for x in e]
                wa += [netfetch.tag(x, "Designation", *old) for x in w]
                _stk[k0:] = [netfetch.tag(x, "note", *old) for x in _stk[k0:]]
                _sal_ev[s0:] = [netfetch.tag(x, "label", *old) for x in _sal_ev[s0:]]
                _sal_wa[w0:] = [netfetch.tag(x, "Designation", *old) for x in _sal_wa[w0:]]
                _fish[f0:] = [netfetch.tag(x, "label", *old) for x in _fish[f0:]]
        _done = (ev, wa)
    return _done


def stock_lists():
    """Each state's full stocking list as the map's sources read it, one row per listed stretch of a stream: state,
    source, year, water, where (the stretch's words or towns), species (the list's codes), geometry (the stretch
    placed on the water's NHD lines, None where it wasn't: _stretch). The reference audit/scripts/stocking_recall.py
    checks the map's stocked reaches and species against."""
    _load()
    if not _lists:
        return gpd.GeoDataFrame(dict(state=[], source=[], year=[], water=[], where=[], species=[]), geometry=[], crs=CRS)
    return gpd.GeoDataFrame(pd.DataFrame(_lists), geometry="geometry", crs=CRS)


def fish():
    """Every species of every survey sample the sources list (_samples; FISH_COLS), one row per sample, in the area's
    CRS; possibly empty. All species are kept (the user, 2026-12-03: "still collect data on all fish if we want to change
    in the future"); what the maps show is cut where they read it (fishspecies.shown)."""
    _load()
    f = [x for x in _fish if len(x)]
    if not f:
        return gpd.GeoDataFrame({c: [] for c in FISH_COLS if c != "geometry"}, geometry=[], crs=CRS)
    out = gpd.GeoDataFrame(pd.concat(f, ignore_index=True), crs=CRS)
    return out[out.geometry.notna() & ~out.geometry.is_empty].reset_index(drop=True)


def stocked_waters():
    """One GeoDataFrame of stocked streams (STOCK_COLS; possibly empty), in the area's CRS: see _stocked."""
    _load()
    st = [x for x in _stk if len(x)]
    if not st:
        return gpd.GeoDataFrame({c: pd.Series(dtype=object) for c in STOCK_COLS if c != "geometry"}, geometry=[], crs=CRS)
    out = gpd.GeoDataFrame(pd.concat(st, ignore_index=True), crs=CRS)
    return out[~out.geometry.is_empty & out.geometry.notna()].reset_index(drop=True)


def salmon():
    """The salmon, steelhead and char records (a list of evidence GeoDataFrames, as evidence()) and waters (one
    GeoDataFrame in waters()' columns, possibly empty) the sources give: for the species filter only (the module doc)."""
    _load()
    ev = [e for e in _sal_ev if len(e)]
    wa = [w for w in _sal_wa if len(w)]
    if not wa:
        return ev, _no_waters()
    out = gpd.GeoDataFrame(pd.concat(wa, ignore_index=True), crs=CRS)
    return ev, out[~out.geometry.is_empty & out.geometry.notna()].reset_index(drop=True)


def evidence():
    """List of evidence GeoDataFrames (possibly empty)."""
    return [e for e in _load()[0] if len(e)]


def _no_waters():
    return gpd.GeoDataFrame({"Name": pd.Series(dtype=str), "Designation": pd.Series(dtype=str),
                             "Designation_Boundary": pd.Series(dtype=str), "broad": pd.Series(dtype=bool),
                             "wild_brook": pd.Series(dtype=bool)}, geometry=[], crs=CRS)


def waters():
    """One GeoDataFrame of trout-water polygons (possibly empty), in the columns 11_context.py uses."""
    wa = [w for w in _load()[1] if len(w)]
    if not wa:
        return _no_waters()
    out = gpd.GeoDataFrame(pd.concat(wa, ignore_index=True), crs=CRS)
    return out[~out.geometry.is_empty & out.geometry.notna()].reset_index(drop=True)


if __name__ == "__main__":
    ev, wa = evidence(), waters()
    for e in ev:
        print(e.kind.iat[0], len(e), "| trout found", int(e.trout.sum()), "| none", int((~e.trout).sum()), "| at lakes", int(e.lake.sum()))
        print("   e.g.", e.label.iat[0], "|", e.water.iat[0])
    print("trout waters", len(wa), wa.Designation.str.replace(r":.*| \(.*", "", regex=True).value_counts().head(8).to_dict() if len(wa) else {})
