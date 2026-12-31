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
  tu_brook_trout  the EBTJV's brook trout patches, areas where brook trout are expected (brookpatches.py): its 2024 edition,
             and the one before as Trout Unlimited's portfolio, CT to GA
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
from urllib.parse import urlparse
import userfiles       # the folder of files the user fetched by hand (USER_FETCHED)
import glob, os, io, re, html, time, datetime as dt, requests, shapely, numpy as np, pandas as pd, geopandas as gpd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from shapely.geometry import box
from shapely.ops import substring
from config import REGIONS, CRS, EPSG, SHARED, SHARED_DERIVED, NATIONAL, ROOT, has
import netfetch, fishspecies, troutspecies, nhdline, waternames, brookpatches
from troutspecies import RECORDS_SINCE
from geomatch import valid_polygons

UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
CACHE = f"{SHARED}/cache"
LAKE = r"(?i)\b(?:lakes?|ponds?|reservoir)\b"
RUNNING = r"(?i)\b(?:brook|river|creek|stream|run|branch|fork|outlet)\b"     # "Mill Pond Brook" is a brook
# (a landform's name after the lake's is no lake: "Reservoir Hollow", "Lake Canyon"; nor is a lake's tributary)
_NO_LAKE = r"(?i)\b(?:lakes?|ponds?|reservoir)\s+(?:\w+\s+)?(?:hollow|prong|gulch|canyon|draw|kill|wash|drain|swamp|slough)\b|^UT\b|\btributar"


def lake_name(water):
    """Whether a water's name is a lake's, pond's or reservoir's."""
    w = str(water or "") if not isinstance(water, float) else ""
    return bool(re.search(LAKE, w)) and not re.search(RUNNING, w) and not re.search(_NO_LAKE, w)


def told(g, field):
    """The surveys g that say what they found: "NA" or "unknown" in the species' field is no "none" (CDFW's 2024 survey of the South
    Fork Kern River read "no trout found (found NA)"); an empty field, as CDFW leaves it, is."""
    return g[~g[field].fillna("").astype(str).str.strip().str.fullmatch(r"(?i)n\s?/?\s?a\.?|unknown|not (?:recorded|available)|pending|tbd")]


def lake_surveys(ev):
    """Trout or salmon records with every survey of a lake marked the lake's (lake True: no creek reads it, neither its trout
    nor its none), whatever its reader said: by its water's name. 11_context.py's surveys pass through here (2026-12-29:
    CDFW's surveys of the Cottonwood Lakes had put golden trout on the creeks below them)."""
    sv = ev.kind.str.contains("survey") & ~ev.lake.fillna(False).astype(bool)
    return ev.assign(lake=ev.lake.fillna(False).astype(bool) | sv & ev.water.map(lake_name).astype(bool))
THIS_YEAR = dt.date.today().year
_area = gpd.GeoSeries([box(*v["bbox"]).buffer(3000) for v in REGIONS.values()], crs=CRS)
_area_u = _area.union_all()
_W, _S, _E, _N = _area.to_crs(4326).total_bounds
_EMPTY = gpd.GeoDataFrame(geometry=[], crs=CRS)



def label_rank(designation):
    """Which designation a reach's popup names where several lie on the same part of it, the lowest first: 0 a state's
    own class of wild trout water (Class A, classes I to IV), 1 other water known to hold trout (wild, natural
    reproduction, a mapped or documented population), 2 a fishing rule and the rest, 3 a state's existing use, 4 its
    designated use. Pennsylvania draws its Class A list, its natural reproduction list and DEP's uses on one line per
    creek, so a reach is covered alike by all of them, and which one showed was chance: 830 reaches of central_pa
    changed theirs between two builds from the same lists, 168 of them from Class A to natural reproduction
    (2026-12-25). Which label shows only: no score reads it."""
    d = str(designation).lower()
    if d.startswith("existing use"):
        return 3
    if d.startswith(("designated use", "trout waters, class")) or ", designated use" in d:
        return 4
    if re.search(r"class a wild trout|wild trout stream, class", d):
        return 0
    if "presumed" not in d and re.search(r"\bwild\b|natural|self-sustaining|population|documented|native|reproduc|habitat", d):
        return 1
    return 2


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


def fetch(key, url, where="1=1", fields="*", whole=False):
    """Every feature of an ArcGIS layer in the study area, in the area's CRS (whole: all the layer's). Asks for the ids first and then the
    features by id, which also works on the servers that refuse paging (Vermont's)."""
    os.makedirs(CACHE, exist_ok=True)
    p = f"{CACHE}/trout_{key}.geojson"
    def refresh():     # written only when every part came (an earlier download stays when it fails)
        box_ = {} if whole else dict(geometry=f"{_W},{_S},{_E},{_N}", geometryType="esriGeometryEnvelope", inSR=4326,
                                     spatialRel="esriSpatialRelIntersects")
        ids = _post(f"{url}/query", where=where, **box_, returnIdsOnly="true", f="json").json().get("objectIds") or []
        feats = []
        for i in range(0, len(ids), 150):
            # (plain x, y: a layer with z or m values, PA DEP's Chapter 93 streams, would give 4 numbers a point)
            feats += _post(f"{url}/query", objectIds=",".join(map(str, ids[i:i + 150])), outFields=fields, outSR=EPSG,
                           returnZ="false", returnM="false", f="geojson").json()["features"]
        def xy(c):          # each coordinate to x, y (the server can keep z and m in GeoJSON whatever it is asked)
            return [xy(v) for v in c] if c and isinstance(c[0], list) else c[:2]
        for f_ in feats:
            if f_.get("geometry") and f_["geometry"].get("coordinates") is not None:
                f_["geometry"]["coordinates"] = xy(f_["geometry"]["coordinates"])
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
    return g.reset_index(drop=True) if whole else g[g.intersects(_area_u)].reset_index(drop=True)


def _mid(g):
    """A point on each line (its middle) or inside each polygon."""
    return gpd.GeoSeries([x.interpolate(0.5, normalized=True) if x.geom_type == "LineString" else x.representative_point()
                          for x in g.geometry], index=g.index, crs=CRS)


# A state's classes of trout water that say how much trout is in it: the class's key (scoring.CLASS_LIFT, the cards: map_score.js), how good it is (3 the
# best, 0 the least) and its words. Wyoming's ribbons are pounds of trout a mile as its crews estimated them (blue 600 and more, red 300-600, yellow
# 50-300, green under 50; WGFD's stream categorization), Pennsylvania's Class A is pounds of wild trout an acre, Virginia's I to IV the quality of its
# wild trout streams
CLASSES = {"blue": (3, "Wyoming's blue ribbon water"), "red": (2, "Wyoming's red ribbon water"), "yellow": (1, "Wyoming's yellow ribbon water"),
           "green": (0, "Wyoming's green ribbon water"), "A": (3, "Pennsylvania's Class A wild trout water"),
           "I": (3, "Virginia's class I wild trout stream"), "II": (2, "Virginia's class II wild trout stream"),
           "III": (1, "Virginia's class III wild trout stream"), "IV": (0, "Virginia's class IV wild trout stream")}
_CLASS_OF = re.compile(r"(?i:\b(blue|red|yellow|green) ribbon)|Class (A) wild trout|Wild trout stream, class (IV|III|II|I)\b")


def trout_class(label):
    """The state's class of trout water a designation gives (a key of CLASSES), or None."""
    m = _CLASS_OF.search(label) if isinstance(label, str) else None
    return next((g if g in CLASSES else g.lower() for g in m.groups() if g), None) if m else None


# Wild brook trout found sizes a creek for brook trout (scoring.py's BROOK_SCALE), as they live in smaller creeks: it asks what water
# it is, not whether a brook trout was in it. The median drainage of the surveyed reaches by brook trout's share of the wild trout
# counted, 2,121 surveys on the 14 maps (2026-12-29): none 23.7 sq mi, under 10 % 18.7, 10-25 % 8.4, 25-50 % 6.8, over 50 % 2.1
# (50-60 % 5.7, 60-80 % 4.0, all of them 1.7); east of the Mississippi 7.3, 7.8, 7.8, 5.7 and 1.9. From half on a creek is nearer to
# those of brook trout alone than to those with none (the middle of 1.7 and 23.7, by ratio, is 6.3)
BROOK_SHARE = 0.5


def brook_share(line):
    """Brook trout's share of the wild trout a survey counted, read from its card line ("PFBC electrofishing 2015: brown trout (282 a
    mile), brook trout (35 a mile); one pass"); None where it gives a trout no number. A trout with a bare number beside estimates "a
    mile" was too few to estimate: it is left out."""
    n, a_mile = {}, {}
    for x in re.split(r", (?![^(]*\))", re.sub(r"^.*?: ", "", str(line)).split(";")[0]):
        m = re.fullmatch(r"(.+?)(?: \(([\d,.]+)( a mile)?\))?", x.strip())
        if not m or not fishspecies.is_trout(m.group(1)) or re.search(_ORIGIN, m.group(1)):
            continue
        if not m.group(2):
            return None
        to, fish = a_mile if m.group(3) else n, fishspecies.name(re.sub(r"(?i)\bwild ", "", m.group(1)))
        to[fish] = to.get(fish, 0) + float(m.group(2).replace(",", ""))
    n = a_mile or n
    return n.get("brook trout", 0) / sum(n.values()) if sum(n.values()) else None


def _brook_creek(brook, line):
    """Whether a survey with wild brook trout (brook) says that its creek is brook trout water: by its count, where the line has one."""
    share = brook_share(line) if brook else None
    return bool(brook) and (share is None or share >= BROOK_SHARE)


def _most(r):
    """_brook_creek of each sample of r (brook, label): of a site's samples the latest of a brook trout creek is kept beside the latest
    with brook trout, however few."""
    return [_brook_creek(b, x) for b, x in zip(r.brook, r.label)]


SAME_SITE_M = 100
def same_survey_brook(ev):
    """ev (all the trout records) with wild_brook of one survey told twice settled by its whole count: a table of its brook trout alone
    (USGS's compilation) or a list with no numbers says nothing of their share, the other table's line for that place and year does."""
    ev = ev.reset_index(drop=True)
    known = ev[ev.trout & ev.kind.str.endswith("survey") & ev.kind.ne(BKT_KIND) & ev.geometry.notna()]
    known = known[known.label.map(brook_share).notna()]
    ask = ev[ev.wild_brook.fillna(False).astype(bool) & (ev.kind.eq(BKT_KIND) | ev.label.map(brook_share).isna()) & ev.geometry.notna()]
    if not len(known) or not len(ask):
        return ev
    i, k = known.sindex.query(ask.geometry, predicate="dwithin", distance=SAME_SITE_M)
    few = (ask.year.to_numpy()[i] == known.year.to_numpy()[k]) & (known.label.map(brook_share).to_numpy(float)[k] < BROOK_SHARE)
    ev.loc[ask.index[np.unique(i[few])], "wild_brook"] = False
    return ev


def _ev(g, kind, water, year, trout, label, lake=None, url=None, brook=False, extent=None, somewhere=False):
    """extent: a stocking record's own stocked line or area (stocked.marked marks only the reaches on it), a list by g's rows; a
    stocking whose g holds lines or areas has them. somewhere: the extent is the creek a list names, not where on it."""
    pts_ = bool((g.geom_type == "Point").all())
    if extent is None:
        extent = [None] * len(g) if pts_ or "stocking" not in str(kind) else [None if q is None or q.is_empty or q.geom_type == "Point" else q for q in g.geometry]
    water = pd.Series(water, index=g.index).fillna("").astype(str)
    water = water.str.replace(r"\s*\(.*?\)", "", regex=True).str.strip()      # "South River (Rockbridge)"
    return gpd.GeoDataFrame(dict(kind=kind, water=water, year=pd.to_numeric(pd.Series(year, index=g.index), errors="coerce"),
                                 trout=pd.Series(trout, index=g.index).astype(bool),
                                 lake=water.map(lake_name).astype(bool) if lake is None else lake, url=url,
                                 label=pd.Series(label, index=g.index),
                                 wild_brook=np.array([_brook_creek(b, x) for b, x in zip(pd.Series(brook, index=g.index), pd.Series(label, index=g.index))], bool),
                                 extent=pd.Series(list(extent), index=g.index, dtype=object),
                                 somewhere=pd.Series(somewhere, index=g.index).astype(bool)),
                            geometry=_mid(g) if not pts_ else g.geometry, crs=CRS)


def _waters(g, name, designation, buffer=25, brook=False, text=None):
    """text: the row's own words on where its class holds ("... including all named and unnamed tributaries"), which say whether it
    speaks for the side creeks too (classscope.py)."""
    geom = g.geometry if g.geom_type.isin(["Polygon", "MultiPolygon"]).all() else g.buffer(buffer)
    # broad: an area the record covers as a whole (a catchment, a patch), not a mapped stream line
    return gpd.GeoDataFrame(dict(Name=pd.Series(name, index=g.index).fillna("").astype(str).str.strip(),
                                 Designation=pd.Series(designation, index=g.index), Designation_Boundary=pd.Series(text, index=g.index, dtype=object),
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
              "fish_key", "hs", "somewhere", "geometry"]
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
_missing = []      # sources not read, with no earlier copy (missing_sources())
_hist = []         # every placed stocking of the dated reports, all their years (stock_history())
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
    """A town's or county's name as a key: "Mt. Tabor town" and "Mount Tabor", "City of Salem" and "Salem" alike."""
    n = re.sub(r"(?i)^\s*(?:city|town|county)\s+of\s+", "", str(n))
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
    """NHD's named stream lines in the study area (gnis_id: one id a named creek; gnis_name; key: _wkey), read once from
    the HU4 downloads."""
    if not _nl:
        parts = []
        for h in sorted({h for v in REGIONS.values() for h in v["hu4"]}):
            f = f"{NATIONAL}/NHD_H_{h}_HU4_GPKG.gpkg"
            if os.path.exists(f):
                g = gpd.read_file(f, layer="NHDFlowline", bbox=(_W, _S, _E, _N), columns=["gnis_id", "gnis_name", "reachcode"],
                                  where="gnis_name IS NOT NULL")
                if len(g):
                    parts.append(g.to_crs(CRS))
        g = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=CRS) if parts else _EMPTY.assign(gnis_id=[], gnis_name=[])
        g["geometry"] = shapely.force_2d(g.geometry.values)
        g["hu8"] = g.reachcode.fillna("").astype(str).str[:8] if "reachcode" in g else ""
        g["key"] = g.gnis_name.map(_wkey)
        _nl.append(g)
    return _nl[0]


ONE_CREEK = 5            # two creeks of a report's name in its place: the report means the longest where it is this many
                         # times as long as the others together, else it can't be told which (the record isn't placed)
ONE_CREEK_M = 100        # lines of one name this near one another are one creek, whatever their GNIS ids
# why a listed water has no line, where the map can't say more: its place is no part of the map, or only a part of it, or the
# list names no place (the other reasons are names to fix or to tell apart: _dated's log, stocking_recall.py)
OUTSIDE, NOT_HERE = "outside the map", "no creek of that name in the part of its place on this map"


def _place_area(towns, county, state):
    """The ground a stocking list's towns (else its county or counties) cover, 200 m wider: the state's own lines and
    NHD's run along borders. A county with the independent cities inside it (Virginia's lists put Waynesboro's stretch
    of the South River in Augusta County, Salem's of the Roanoke in Roanoke County). None where the study area has none
    of them."""
    pl = _places(state)
    where = pl[(pl.kind == "town") & pl.key.isin({_tkey(t) for t in towns if str(t).strip()})]
    if not len(where) and county:
        cs = {_tkey(c) for c in ([county] if isinstance(county, str) else county) if str(c).strip()}
        where = pl[(pl.kind == "county") & pl.key.isin(cs)]
        where = where.set_geometry([shapely.union_all([shapely.Polygon(p.exterior) for p in getattr(g, "geoms", [g])
                                                       if p.geom_type == "Polygon"]) for g in where.geometry], crs=CRS) if len(where) else where
    return where.buffer(200).union_all() if len(where) else None


def _creeks(lines):
    """NHD lines of one name as the creeks they are, the longest first: a creek is a GNIS feature, with any whose lines
    come within ONE_CREEK_M of it."""
    if not len(lines):
        return []
    ids = lines.gnis_id.where(lines.gnis_id.notna(), pd.Series([f"line {i}" for i in range(len(lines))], index=lines.index))
    by = [shapely.union_all(g.values) for _, g in lines.geometry.groupby(ids.values)]
    if len(by) > 1:
        tree = shapely.STRtree(by)
        a, b = tree.query(by, predicate="dwithin", distance=ONE_CREEK_M)
        lab = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(len(by), len(by))), directed=False)[1]
        by = [shapely.union_all([g for g, l_ in zip(by, lab) if l_ == k]) for k in range(lab.max() + 1)]
    return sorted((g for g in by if g.length > 0), key=lambda g: -g.length)


STOCK_SITES = {}         # by state: (a water's name, a site's point) of stockings told by their site (11_context.py: CDFW's plants)
SITE_M = 3000            # a site this near a creek of its name is on it (stocked.STOCK_PT_M)


def _one_creek(lines, where="there", at=(), longest=None):
    """(the one creek a report means among NHD's lines of its name, why none). Where its place has two creeks of the name, the
    one nearest a stocking site or section of that water (at: points and lines), else neither: a county's other creek is as
    likely (2026-12-29: Tulare County's two Deer Creeks). longest: a fish document's reader takes the longest where it is this
    many times as long as the others together (ONE_CREEK)."""
    c = _creeks(lines)
    if not c:
        return None, f"no creek of that name {where}"
    if len(c) > 1:
        d = [min((g.distance(p_) for p_ in at), default=np.inf) for g in c]
        k = int(np.argmin(d))
        if d[k] <= SITE_M and sorted(d)[1] > d[k]:
            c = [c[k]]
        elif not longest or c[0].length < longest * sum(g.length for g in c[1:]):
            return None, f"{len(c)} creeks of that name {where}, and nothing says which"
    return shapely.line_merge(c[0]) if c[0].geom_type != "LineString" else c[0], ""


def _sites_of(state, water):
    """The stocking sites a state gives for a water of this name (STOCK_SITES)."""
    return [p_ for n_, p_ in STOCK_SITES.get(state, ()) if waternames.same_water(n_, water)]


def _stretch_why(water, towns, county, state, area=None, at=()):
    """(_stretch's geometry, why there is none). area: the ground of its towns or counties, where it is known already. at: what
    is known of where on the ground this water is stocked (_one_creek)."""
    area = _place_area(towns, county, state) if area is None else area
    if area is None:
        return None, OUTSIDE
    nl = _named_lines()
    x = nl[nl.key == _wkey(re.sub(r"\s*\(.*?\)", "", str(water)))]
    x = x[x.intersects(area)]
    x = x.set_geometry(shapely.intersection(x.geometry.values, area), crs=CRS) if len(x) else x
    if not len(x) and area.difference(_area_u).area > 0.02 * area.area:
        return None, NOT_HERE
    return _one_creek(x, at=[*at, *_sites_of(_STATE_ABBR.get(state, state), water)])


def _stretch(water, towns, county, state):
    """NHD's lines of the named water inside the towns (else the county or counties) a stocking list gives for a
    stretch, as one geometry; None where the water or the place isn't found in the study area, or where the place has two
    creeks of the name and nothing says which is meant (_one_creek; named in the log)."""
    g, why = _stretch_why(water, towns, county, state)
    if "creeks of that name" in why:
        print(f"a listed stocking NOT PLACED: {water}, {_place_words(towns, [county] if isinstance(county, str) else county or [])} ({why})")
    return g


def _sections(g, name, extent="", code="", county=None, whole=False, dh=None):
    """A state's map of its stocked sections (lines or areas), for _dated: the section's name, its extent in words, its
    stocking category and its counties, where the map gives them (else the counties its line lies in). whole: the
    state's whole map, not its part in the study area (_statewide). dh: which are delayed harvest (else by the category
    "DH" or the name's words)."""
    import waternames as wn
    out = gpd.GeoDataFrame(dict(name=pd.Series(name, index=g.index).fillna("").astype(str).str.strip().values,
                                 extent=pd.Series(extent, index=g.index).fillna("").astype(str).values,
                                 code=pd.Series(code, index=g.index).fillna("").astype(str).str.strip().values,
                                 county=[None] * len(g) if county is None else list(county)),
                            geometry=g.geometry.values, crs=CRS)
    out["dh"] = [c == "DH" or "delayedharvest" in wn.words(n) for c, n in zip(out.code, out.name)] if dh is None else list(map(bool, dh))
    out.attrs["whole"] = whole
    return out


def _own_name(geom, water, where=""):
    """(NHD's name of the creek a stocked section lies on, as the map's reaches have it; its lines along the section),
    ("", none) where NHD has no such name there: the maps match a stocked water to a reach by the reach's own name, and a
    state's "Meadow Creek of New River" is Meadow Creek, its "Moormans River (S. Fork)" South Fork Moormans River and its
    "Morgan Falls TW" the river the section lies on. where: the report's or the state's whole words for it."""
    import waternames as wn
    zone = geom.buffer(ONE_CREEK_M)
    nl = _named_lines()
    nl = nl[nl.intersects(zone)]
    if not len(nl):
        return "", nl
    nl = nl.set_geometry(shapely.intersection(nl.geometry.values, zone), crs=CRS)
    w0, w1 = set(wn.words(re.sub(r"\(.*?(?:\)|$)", " ", str(water)))), set(wn.words(where or water))
    own = nl[[wn.fit(n_, water) is not None or w0 <= set(wn.words(n_)) <= w1 for n_ in nl.gnis_name]]
    if not len(own) and not w0 & wn.STREAM:
        by = nl.length.groupby(nl.gnis_name.values).sum()
        own = nl[nl.gnis_name == by.idxmax()] if by.max() >= 0.8 * geom.length else own
    if not len(own):
        return "", own
    n_ = own.length.groupby(own.gnis_name.values).sum().idxmax()
    return n_, own[own.gnis_name == n_]


SECTION_SHARE, SECTION_M, SECTION_NEAR_M = 0.1, 800, 1000


def _in_place(secs, area, counties):
    """Which sections lie in a record's place: in its counties by the state's own word, else by the line (SECTION_SHARE of
    it, or SECTION_M); where none does, those of the name within SECTION_NEAR_M of it (Virginia's Mill Creek section of
    Rockbridge County lies just over the line in Bath)."""
    keys = {_tkey(c) for c in counties}
    L = secs.geometry.intersection(area).length if area is not None else pd.Series(0.0, index=secs.index)
    ok = np.array([bool(keys & {_tkey(c) for c in cs}) if isinstance(cs, (list, tuple, set)) and len(cs)
                   else l_ >= min(SECTION_SHARE * g_.length, SECTION_M) and l_ > 0
                   for cs, l_, g_ in zip(secs.county, L, secs.geometry)], dtype=bool)
    if not ok.any() and area is not None:
        ok = np.array([not (isinstance(cs, (list, tuple, set)) and len(cs)) for cs in secs.county], dtype=bool) \
             & (secs.distance(area) <= SECTION_NEAR_M).to_numpy()
    return secs[ok]


def _section_of(recs, secs):
    """The stocked section each record of a per-water report is for: {record: rows of secs}, the records in none left
    out. recs (index: the record): where (the report's words), counties (those it names), area (_place_area's, None
    where it names none), code (its stocking category). A record goes to sections of its own water (waternames.fit) in its
    own place, never by the name alone; there to those of its category, where the map has any; then by the words that tell
    a stretch ("(Natural Chimneys)" and "(Natural Chimney/Lower)", "(Marlinton)" and an extent "... to Marlinton"). A
    record without such words, or with words on no section, is for the water's sections that no other record names."""
    import waternames as wn
    pick, rest = {}, {}
    fits = {}
    for r in recs.itertuples():
        if r.where not in fits:
            f = {n: wn.fit(r.where, n) for n in set(secs.name)}
            fits[r.where] = {n: v for n, v in f.items() if v is not None}
        f = fits[r.where]
        c = secs[secs.name.isin(f.keys())]
        if len(c) and r.counties:
            c = _in_place(c, r.area, r.counties)
        if not len(c):
            continue
        own = set(wn.words(" ".join(r.counties)))          # "(Rockbridge)" on a section says its county, no stretch
        rows = []
        for i, n, e, cd in zip(c.index, c.name, c.extent, c.code):
            rank, rw, sw = f[n]
            want, has = wn.stretch(rw, own), wn.stretch(sw, own)
            if wn.against(rw, sw):
                continue
            rows.append((i, rank, cd, len(want & (has | wn.stretch(wn.words(e)))), len(want & has), len(has - want),
                         not (wn.stretch(wn.split(n)[1], own) if rank == 3 else has)))      # ("of Dry Fork" says which creek, no stretch)
        c = pd.DataFrame(rows, columns=["i", "rank", "code", "n", "n_name", "extra", "plain"])
        if r.code and c.code.eq(r.code).any():
            c = c[c.code == r.code]
            by_code = True
        else:
            by_code = False
        exact = c[c.i.map(secs.name).map(_wkey) == _wkey(r.where)] if len(c) and wn.split(r.where)[1] else c[:0]
        if len(exact):                                    # the section's own name, stretch words and all
            pick[r.Index] = sorted(exact.i)
        elif len(c) and c.n.max() > 0:
            for col, best in (("n", max), ("n_name", max), ("rank", min), ("extra", min)):
                c = c[c[col] == best(c[col])]
            if "proper" in wn.words(r.where):             # "(S. Fork & Proper)": the fork and the stream itself
                more = [x[0] for x in rows if x[6] and x[1] <= 1 and (not by_code or x[2] == r.code)]
                pick[r.Index] = sorted(set(c.i) | set(more))
            else:
                pick[r.Index] = sorted(c.i)
        elif len(c):
            rest[r.Index] = (c, by_code)
    told = {i for v in pick.values() for i in v}
    for k, (c, by_code) in rest.items():
        # (a section with no words of its own is always the water's own: another record can be told by its extent)
        free = c[~c.i.isin(told) | c.plain]
        free = c if by_code and not len(free) else free
        for near in (free[free["rank"] <= 1], free[free["rank"] == 2], free[free["rank"] == 3]):
            if not len(near):
                continue
            if near["rank"].iat[0] == 3:      # "Laurel Fork" and the map's "Laurel Fork of Dry Fork": where it is the only one
                if near.i.map(secs.name.map(lambda n: " ".join(wn.split(n)[0]))).nunique() == 1:
                    pick[k] = sorted(near.i)
            else:
                pick[k] = sorted(near.i)
            break
        else:
            if not recs.counties.at[k]:       # every section is another record's, and no county to look in: the creek is known
                pick[k] = sorted(c.i[c["rank"] == c["rank"].min()])
    return pick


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
             fish_kind=None, fish_mi=None, fish_key=None, hs=None, somewhere=False):
    """somewhere: the line is the creek its list names in a place, not where on it (stocked.marked; a site's point always is).
    (hs: the half-months the source's own dates say the water is stocked, troutcal.CHARS letters, as CDFW's plants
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
        fish_key=pd.Series(fish_key, index=g.index, dtype=object), hs=pd.Series(hs, index=g.index, dtype=object),
        somewhere=pt or pd.Series(somewhere, index=g.index).astype(bool)),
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
        if not tw:
            # every row of the report names its towns: none of them in this map's towns means the stretch lies
            # outside the map, not that the report names no place (which _dated would read as the whole map:
            # ne_ct 2026-12-21 put Oxford's Little River, Glastonbury's Roaring Brook and Kent's Tenmile River on
            # eastern Connecticut's waters of those names, 165 reaches)
            tw = ["(outside this map)"]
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


def _ct_samples(f):
    """CT DEEP's fish community samples (f: a row a species) as trout records: a station's latest sample with trout (wild
    brook trout apart), its latest with stocked trout only (a stocking record: _catch) and its latest with none; every
    species stored (fish()), and the salmon ones' records."""
    f = f.copy()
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
            what = ", ".join(_origin_first(s) + (f" ({int(n)})" if pd.notna(n) and n > 0 else "") for s, n in q.items())
            _, only, brook = _catch(", ".join(q.index))
            rows.append((g.index[0], yr, True, _stocked_words("CT DEEP", yr, what) if only else f"CT DEEP sample {int(yr)}: {what}", brook, only))
        elif g.efish.any() and g.sp.nunique() >= 2:      # an electrofishing sample of other fish, and no trout
            rows.append((g.index[0], yr, False, f"CT DEEP electrofishing sample {int(yr)}: no trout "
                                                f"({g.sp.nunique()} other species)", False, False))
    r = pd.DataFrame(rows, columns=["i", "year", "trout", "label", "brook", "only"]).set_index("i")
    # per station: its latest sample, its latest sample with trout, and its latest with wild brook trout
    keep = r.assign(st=f.loc[r.index, "Station_ID"].values, most=_most(r)).sort_values("year").groupby(["st", "trout", "brook", "most", "only"]).tail(1)
    g = f.loc[keep.index]
    ev = [_ev(g, _survey_kinds(["CT DEEP"] * len(keep), keep.only), g.Waterbody_Name, keep.year.values, keep.trout.values, keep.label.values,
              brook=keep.brook.values)]
    # the samples that found salmon (Atlantic salmon, "Atlantic Salmon, Stocked"): salmon records, the latest per
    # station (trout here means the fish the record is about were found)
    sal = f[f.sp.str.contains("salmon", case=False)]
    if len(sal):
        q = sal.groupby(["Station_ID", "Sample_Year", "sp"]).agg(n=("Quantity", "sum"), i=("Quantity", lambda v: v.index[0]))
        q = q.reset_index().sort_values("Sample_Year").groupby(["Station_ID", "sp"]).tail(1)
        g = f.loc[q.i.values]
        lab = [f"CT DEEP sample {int(y)}: {_origin_first(sp_)}" + (f" ({int(n)})" if pd.notna(n) and n > 0 else "")
               for y, sp_, n in zip(q.Sample_Year, q.sp, q.n)]
        _sal_ev.append(_ev(g, "CT DEEP survey", g.Waterbody_Name, q.Sample_Year.values, True, lab))
    return ev


def _ct():
    _ct_more()          # CT DEEP's annual reports' text, stops layer, 2021 survey and map list: read by _settle
    ev, wa = _ct_dated(), []      # first: a reach both read takes its dated stockings (stocked.attrs keeps the first)
    # (every sample since troutspecies.RECORDS_SINCE, as the other states' surveys; until 2026-12 only since 2000)
    f = fetch("ct_fish_since", f"{CT}/fish_community_data/FeatureServer/0", where=f"Sample_Year >= {RECORDS_SINCE}",
              fields="Station_ID,Sample_Year,Sample_Type,Sample_ID,Fish_Species,Waterbody_Name,Quantity")
    if len(f):
        ev += _ct_samples(f)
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
def _vt_sampled(year, count):
    """Who says a Vermont catchment holds wild trout, and from which year's sample. count is EBTJV's CATCH_CNT: 1 for a catchment
    with a sample of its own, more for one that took over the answer of the catchment downstream, a step each (694 of the 1,099 on
    central_vt, 2026-12-16), whose year it carries. A year of 1900 or 0 is EBTJV's word for not known."""
    y, n = pd.to_numeric(year, errors="coerce"), pd.to_numeric(count, errors="coerce")
    y = f"sampled {int(y)}" if pd.notna(y) and y > 1900 else ""
    if pd.notna(n) and n > 1:
        return f"Vermont Fish & Wildlife, carried over from a catchment downstream{', ' + y if y else ''}"
    return "Vermont Fish & Wildlife" + (f", {y}" if y else "")


def _vt():
    _west("VT")
    ev, wa = [], []
    b = fetch("vt_brook_waters", f"{VT}/49", fields="trout_stat,samp_year,catch_cnt,featureid")
    if len(b):
        b = b[b.trout_stat.fillna("").str.contains("Trout")]
        # "Wild Brook Trout Only" and "Mixed Wild Trout Only" (brook trout with other wild trout: the layer marks every
        # catchment brk_trout = "brook trout", EBTJV codes 1.1-1.4)
        wa.append(_waters(b, [_vt_sampled(y, n) for y, n in zip(b.samp_year, b.catch_cnt)],
                          b.trout_stat.str.replace(" Only", "", regex=False).str.lower().str.capitalize() + " water",
                          brook=b.trout_stat.str.contains("Wild").values))
    s = fetch("vt_stock", f"{VT}/52", fields="Waterbody,Location,Town,Species")
    _vt_archive()            # every year of the stocking search since 2009, kept (stock_events)
    _vt_points_2023()        # the 2023 stocking stops, kept
    trophy = _vt_plan()      # this year's trophy-trout streams: their planned weeks join their stocked season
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
            hs_ = _halfmonths(dd_.dt.strftime("%Y-%m-%d")) if len(dd_) else ""
            hs_ = "".join(sorted(set(hs_ + trophy.get(f"{_wkey(w_)}|{t_.lower()}", "")), key=lambda c: __import__("troutcal").CHARS.index(c)))
            sites.append(dict(water=w_, sp=sp_, where=where_, n=int(g_.n.sum()), key=f"VT{d['year']}|{_wkey(w_)}|{t_.lower()}",
                              last=dd_.max().strftime("%Y-%m-%d") if len(dd_) else None,
                              hs=hs_ or None, geometry=geom))
            placed.add(_wkey(w_))
        if sites:
            st = gpd.GeoDataFrame(sites, crs=CRS)
            lab = [f"on Vermont's {d['year']} trout stocking list ({x.sp}): {x.where}"
                   + (f"; last stocked {pd.Timestamp(x.last):%b %-d, %Y}" if isinstance(x.last, str) else "") for x in st.itertuples()]
            pts = [(i_, p_) for i_, g_ in zip(st.index, st.geometry) for p_ in _along(g_)]
            if pts:
                pg = gpd.GeoDataFrame(dict(i=[i_ for i_, _ in pts]), geometry=[p_ for _, p_ in pts], crs=CRS)
                ev.append(_ev(pg, "VT F&W stocking", st.water.reindex(pg.i).values, int(d["year"]), True,
                              [lab[st.index.get_loc(i_)] for i_ in pg.i], extent=st.geometry.reindex(pg.i).values, somewhere=True))      # (the creek in its towns)
            _stocked(st, st.water, "VT", lab, somewhere=True, fish=st.n.where(st.n > 0), fish_year=int(d["year"]),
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
        # (a water of the 2021 list that the stocking search no longer has isn't stocked now: its record keeps the year 2021)
        now = {_wkey(r_[1]) for r_ in d["rows"]} if d else None
        p_ = p_ if now is None else p_[p_.Waterbody.fillna("").map(_wkey).isin(now)]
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


def _vt_form(year, sched, county=""):
    """(HTTP status, page, the search form's page) of one search of Vermont's stocking search: the form is fetched, then
    posted with its session cookie, which the server requires (since 2026-12-10 a post without it answers HTTP 500)."""
    time.sleep(3)
    g = netfetch.request("GET", VT_STOCKING, headers=UA, timeout=(20, 120))
    hid = dict(re.findall(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', g.text))
    data = {**{k: html.unescape(v) for k, v in hid.items()}, "ctl00$body$ddlYear": str(year), "ctl00$body$ddlWaterbody": "",
            "ctl00$body$ddlTown": "", "ctl00$body$ddlSpecies": "", "ctl00$body$ddlCounty": county,
            "ctl00$body$ddlSchedule": sched, "ctl00$body$btnSearch": "Search"}
    r = netfetch.request("POST", VT_STOCKING, headers=UA, cookies=g.cookies, timeout=(20, 300), data=data)
    return r.status_code, r.text, g.text


def _vt_rows(t, year):
    return [x for x in ([html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", r_, re.S)]
                        for r_ in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S)) if len(x) == 11 and x[0] == str(year)]


def _vt_search():
    """Vermont's stocking search (ANR, the statewide trout stockings since 2009, with the numbers planned and stocked):
    {"year", "kind" ("actual" / "planned"), "rows": [[year, water, towns, stretch, species, planned, actual, age, length,
    date, county], ...]}, the latest year with completed stockings, else the year's scheduled ones. Read a week at a
    time (netfetch.fresh_copy); None where it can't be read."""
    def fetch():
        out = None
        for yr in (THIS_YEAR, THIS_YEAR - 1):
            for sched, kind in (("Completed Stockings", "actual"), ("Scheduled Stockings", "planned")):
                code, t, _ = _vt_form(yr, sched)
                rows = _vt_rows(t, yr) if code == 200 else []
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



# ---- Vermont and Virginia: the rest of their stocking records (gap #11's follow-up, 2026-12-10) ----
# Each source below is read and kept: stockings in stock_events (planned ones marked "planned"), plans and program
# lists in stock_plans, notices in stock_notices. Only Vermont's 2026 trophy-stream plan adds to the map (the
# stocked season of the waters it names); the rest is stored for later, as the user asked ("store everything").
VT_PLAN = "https://anrweb.vt.gov/FWD/FW/FishStockingSchedule.aspx"
VT_POINTS_2023 = "https://services5.arcgis.com/Uzks6LSde6r23wwG/arcgis/rest/services/2023_Stocking_Points/FeatureServer/0"
VT_FIRST_YEAR = 2009        # the stocking search's first year
VT_SEED = os.path.normpath(os.path.join(NATIONAL, "..", "..", "seed", "vt"))
VA_PLAN = "https://dwr.virginia.gov/wp-content/uploads/media/catchable-trout-stocking-plan.pdf"
VA_PAGES = {"monthly": "https://dwr.virginia.gov/fishing/trout/monthly-trout-stocking-schedule/",
            "preannounced": "https://dwr.virginia.gov/fishing/trout/pre-announced-trout-stocking/",
            "youth": "https://dwr.virginia.gov/fishing/trout/youth-only-stocked-trout-program/",
            "urban": "https://dwr.virginia.gov/fishing/trout/urban/",
            "fingerling": "https://dwr.virginia.gov/fishing/trout/fingerling-stocking-program/",
            "walleye": "https://dwr.virginia.gov/fishing/forecasts-and-reports/walleye-and-saugeye-production-and-stocking/"}
VA_ALERTS = "https://dwr.virginia.gov/wp-json/wp/v2/alerts"
VA_WARMWATER = "https://dwr.virginia.gov/wp-content/uploads/media/{y}-Warmwater-Stocking-Summary.pdf"
VA_WARMWATER_FIRST = 2017
VA_SEED = os.path.normpath(os.path.join(NATIONAL, "..", "..", "seed", "va"))


def _kept(key, fetch_, what, days, seed=None):
    """netfetch's copy of `key` while younger than `days`, else a fresh read kept as the last good copy; on failure that
    copy, else `seed` (a file in data/seed, read by seed()), else None, with a NOTE. A network drop with neither copy
    nor seed stops the step, as for every source."""
    try:
        return netfetch.fresh_copy(key, days) or netfetch.last_good(key, fetch_, what)
    except netfetch.NetworkDown:
        if seed is None:
            raise
        d = seed()
        if d is None:
            raise
        print(f"NOTE: {what} not read (the network is down); its seed copy is used (data/seed)")
        return d
    except (RuntimeError, requests.RequestException, ValueError, KeyError) as e:
        d = seed() if seed else None
        print(f"NOTE: {what} not read ({netfetch._short(e)})" + ("; its seed copy is used (data/seed)" if d else ""))
        return d


def _page_lines(t):
    """The visible lines of a DWR page's main content."""
    t = re.sub(r"<style.*?</style>|<script.*?</script>|<header.*?</header>|<footer.*?</footer>", "", t, flags=re.S)
    m = re.search(r"<main.*?</main>", t, re.S)
    t = m.group(0) if m else t
    return [l.strip() for l in html.unescape(re.sub(r"<[^>]+>", "\n", t)).splitlines() if l.strip()]


def _vt_archive():
    """Vermont's stocking search, every year from VT_FIRST_YEAR (completed stockings: the numbers stocked and the
    date), and this year's scheduled stockings too, all species, into stock_events. A past year is read once and kept,
    this year's each week; a year a request, a few seconds apart."""
    for y in range(VT_FIRST_YEAR, THIS_YEAR + 1):
        for sched, status in (("Completed Stockings", "actual"),) + ((("Scheduled Stockings", "planned"),) if y == THIS_YEAR else ()):
            def fetch_(y=y, sched=sched):
                def ask(county):
                    """The search's rows for a year (and a county), or None where the server errors; and the form page."""
                    code, t, h = _vt_form(y, sched, county)
                    return (_vt_rows(t, y) if code == 200 and "ddlYear" in t else None), h
                rows, h = ask("")
                if rows is not None:
                    return {"rows": rows}
                m = re.search(r'<select name="ctl00\$body\$ddlCounty".*?</select>', h, re.S)
                counties = [c for c in re.findall(r'value="([^"]+)"', m.group(0))] if m else []
                rows, failed = [], []
                for c in counties:
                    r_, _ = ask(c)
                    if r_ is None:
                        failed.append(c)
                    else:
                        rows += r_
                seen, uniq = set(), []
                for r_ in rows:                          # (a stocking listed under two counties is one stocking)
                    if tuple(r_) not in seen:
                        seen.add(tuple(r_))
                        uniq.append(r_)
                if not uniq:
                    raise RuntimeError(f"Vermont's stocking search: {y} gave no rows")
                d_ = {"rows": uniq}
                return netfetch.Partial(d_, f"counties {', '.join(failed)} refused") if failed else d_
            d = _kept(f"vt-stocking-{y}-{status}", fetch_, f"Vermont's stocking search ({y}, {status})",
                      7 if y == THIS_YEAR else 10 ** 6)
            for r_ in (d or {}).get("rows", []):
                when = pd.to_datetime(r_[9], format="%m/%d/%y", errors="coerce")
                _events.append(dict(state="VT", source="Vermont's stocking search", water=r_[1], where=(r_[3] or r_[2]).replace("\xa0", " ").strip(),
                                    date=when.strftime("%Y-%m-%d") if pd.notna(when) else str(y), species=r_[4],
                                    number=pd.to_numeric(str(r_[6] if status == "actual" else r_[5]).replace(",", ""), errors="coerce"),
                                    status=status, place=r_[2].strip() or f"{r_[10].title()} County"))


def _vt_plan():
    """Vermont's Proposed Stocking Plan (Fish Stocking Schedule page): the trophy-trout streams with their week-of dates
    and planned 2-year-old fish, the trophy lakes and ponds with their planned numbers. The streams' weeks go to
    stock_events (planned) and plans; the lakes to plans. {"<water key>|<town>": half-months} for the streams (_vt
    adds them to those waters' stocked season)."""
    def fetch_():
        t = netfetch.get(VT_PLAN, headers=UA, timeout=(20, 120)).text
        L = [l.strip() for l in html.unescape(re.sub(r"<[^>]+>", "\n", re.sub(r"<style.*?</style>|<script.*?</script>", "", t, flags=re.S))).splitlines() if l.strip()]
        yr = re.search(r"Proposed Stocking Plan for (\d{4})", " ".join(L))
        if not yr or "Trophy Trout Stream Stocking" not in L:
            raise RuntimeError("Vermont's stocking plan: no plan tables on the page")
        return {"year": int(yr.group(1)), "lines": L}
    def seed_():
        f = os.path.join(VT_SEED, "stocking_plan_%d_lines.txt" % THIS_YEAR)
        return {"year": THIS_YEAR, "lines": [l.rstrip("\n") for l in open(f)]} if os.path.exists(f) else None
    d = _kept("vt-stocking-plan", fetch_, "Vermont's proposed stocking plan", 7, seed_)
    out = {}
    if not d:
        return out
    L, y = d["lines"], d["year"]
    i = L.index("Trophy Trout Stream Stocking")
    j = L.index("Trophy Trout Lakes and Pond Stocking") if "Trophy Trout Lakes and Pond Stocking" in L else len(L)
    k = i + 1
    while k < j and L[k] != "Total":
        k += 1
    k += 1
    while k + 2 < j:                             # water, town, weeks, then the numbers up to the next water
        water, town, weeks = L[k], L[k + 1], L[k + 2]
        nums, k = [], k + 3
        while k < j and re.fullmatch(r"[\d,]+", L[k]):
            nums.append(int(L[k].replace(",", "")))
            k += 1
        days = [pd.Timestamp(f"{y}-{a}-{b}") for a, b in re.findall(r"(\d{1,2})/(\d{1,2})", weeks)]
        for dd in days:
            _events.append(dict(state="VT", source="Vermont's proposed stocking plan (trophy trout streams)", water=water,
                                where=town, date=dd.strftime("%Y-%m-%d"), species="2YR trout",
                                number=(nums[-1] / len(days)) if nums else np.nan, status="planned"))
        _plans.append(dict(state="VT", source="Vermont's proposed stocking plan", year=y, water=water, where=town,
                           program="trophy trout stream", window=weeks, flags="", species=f"{nums[-1] if nums else ''} 2YR trout"))
        out[f"{_wkey(water)}|{town.lower()}"] = _halfmonths([dd.strftime("%Y-%m-%d") for dd in days])
    k = j + 1
    while k < len(L) and L[k] != "Number Planned":
        k += 1
    k += 1
    while k + 3 < len(L) and re.fullmatch(r"[\d,]+", L[k + 3]):
        _plans.append(dict(state="VT", source="Vermont's proposed stocking plan", year=y, water=L[k], where=L[k + 1],
                           program="trophy trout lake or pond", window="", flags="", species=f"{L[k + 3]} {L[k + 2]}"))
        k += 4
    return out


def _vt_points_2023():
    """Vermont F&W's 2023 stocking stops (ArcGIS: water, stop, species, fish per stop, age class): kept in
    stock_events with the year only. Not placed: 2023 is outside the stocking window the map reads (STOCK_YEARS)."""
    g = _try("vt_stock_points_2023", VT_POINTS_2023, fields="Wtrbdy_Name,Stop_Number,Stop_description,Species,Fish,Age_Class")
    for r in g.itertuples() if len(g) else []:
        _events.append(dict(state="VT", source="Vermont F&W 2023 stocking stops", water=r.Wtrbdy_Name,
                            where=f"stop {r.Stop_Number}: {r.Stop_description or ''}".strip(), date="2023",
                            species=f"{r.Species or ''} {r.Age_Class or ''}".strip(),
                            number=pd.to_numeric(r.Fish, errors="coerce"), status="actual"))


def _va_plan_rows(raw):
    """DWR's Catchable Trout Stocking Plan PDF -> [county, water, category, flags], read by position: three columns of
    county blocks, a water's name on the left and its category (A B C U CR DH +) and flags on the right."""
    import io as io_, pypdf
    rows = []
    for page in pypdf.PdfReader(io_.BytesIO(raw)).pages:
        frags = []
        def v(text, cm, tm, fd, fs):
            if text.strip():
                frags.append((tm[4] * cm[0] + cm[4], tm[5] * cm[3] + cm[5], text.strip()))
        page.extract_text(visitor_text=v)
        head = lambda t: re.fullmatch(r"[A-Z .']+ (COUNTY|CITY)", re.sub(r"\s+", " ", t))
        for lo, hi in ((0, 200), (200, 370), (370, 1000)):
            cf = [f for f in frags if lo <= f[0] < hi]
            tops = [f[1] for f in cf if head(f[2])]
            if not tops:
                continue
            lines = {}
            for x, y, t in sorted([f for f in cf if f[1] <= max(tops) + 1], key=lambda f: (-f[1], f[0])):
                k = next((k for k in lines if abs(k - y) <= 2.0), y)
                lines.setdefault(k, []).append((x, t))
            county, pend = None, None
            for y in sorted(lines, reverse=True):
                parts = sorted(lines[y])
                txt = re.sub(r"\s+", " ", " ".join(t for _, t in parts))
                if head(txt):
                    county, pend = re.sub(r"\b([A-Z]) ([A-Z]{2,})", r"\1\2", txt).title(), None
                    continue
                name = " ".join(t for x, t in parts if x < lo + 100)
                m = re.match(r"^(A|B|C|U|CR|DH|\+)(?=\s|$)\s*(.*)$", " ".join(t for x, t in parts if x >= lo + 100).strip())
                if not m:
                    if name:
                        pend = (pend + " " + name) if pend else name
                    continue
                full = ((pend + " ") if pend and name.startswith("(") else "") + name if name else (pend or "")
                pend = None
                if county and full:
                    flags = re.sub(r"\s+", " ", m.group(2) + (" *" if "*" in full else "")).strip()
                    full = re.sub(r"\b([A-Z]) ([a-z]{2,})", r"\1\2", re.sub(r"\s*\*+\s*", " ", full)).strip()
                    rows.append([county, full, m.group(1), flags])
    return rows


_VA_CAT = {"A": "stocked 8 times, Oct 1 to May 31", "B": "stocked 5 times, Oct 1 to May 15",
           "C": "stocked 3 times, Oct 1 to Apr 30", "CR": "catch and release, stocked 3 times, Oct 1 to May 31",
           "DH": "delayed harvest, stocked 3 times", "U": "urban water, stocked 5 times, Nov 1 to Apr 15",
           "+": "stocked outside the fee-fishing season"}


def _guarded(fn):
    """A reader of a state's further lists that can't stop the state's own step: a fault is noted and the step goes on (a network drop is still raised).
    A host that is down leaves out this reader's records alone, named in missing_sources() for the publish gate: until 2026-12-24 it left out
    the whole state (risegis.ri.gov down: no Rhode Island trout water, though its rivers have a second server)."""
    def run(*a, **k):
        try:
            return fn(*a, **k)
        except netfetch.NetworkDown as e:
            if not netfetch.source_out(e):
                raise
            name = "_".join([fn.__name__.strip("_"), *(x.lower() for x in a if isinstance(x, str) and len(x) == 2)])     # ri_more, west_ma
            print(f"NOTE: SOURCE NOT READ: {name}: {netfetch.reason(e)}; its records are left out of this build, the state's others stay")
            _missing.append(dict(state=next((x.upper() for x in name.split("_") if len(x) == 2), ""), source=name, reason=netfetch.reason(e)))
        except Exception as e:                           # noqa: BLE001
            print(f"NOTE: {fn.__name__[1:]} not read ({type(e).__name__}: {str(e)[:100]})")
    run.__name__ = fn.__name__
    return run


@_guarded
def _va_more():
    """Virginia DWR's other stocking records, kept for _settle, which places what the daily archive doesn't (_va_dated places the waters
    and their dates): the Catchable Trout Stocking Plan (each water's category: how often and when it is stocked; a
    seed of it in data/seed/va), the Monthly Trout Stocking Schedule (next month's planned dates), the pre-announced
    stockings, the Youth-Only waters (address and dates), the Urban Program waters, the walleye and saugeye waters,
    the Warmwater Stocking Summaries (every year from VA_WARMWATER_FIRST: water, county, date, number per species; none
    of them trout), and DWR's alerts (stocking notices). The Fingerling Program page names no waters (kept as a note)."""
    def seed_plan():
        f = os.path.join(VA_SEED, "catchable_trout_stocking_plan_2026.csv")
        return {"year": 2026, "rows": pd.read_csv(f, dtype=str, keep_default_na=False).values.tolist()} if os.path.exists(f) else None
    def plan_():
        raw = netfetch.get(VA_PLAN, headers=UA, timeout=(20, 180)).content
        rows = _va_plan_rows(raw)
        if len(rows) < 50:
            raise RuntimeError(f"Virginia's stocking plan: only {len(rows)} waters read")
        import io as io_, pypdf
        yr = re.search(r"(\d{4}) Catchable Trout Stocking Plan", pypdf.PdfReader(io_.BytesIO(raw)).pages[0].extract_text() or "")
        return {"year": int(yr.group(1)) if yr else THIS_YEAR, "rows": rows}
    d = _kept("va-stocking-plan", plan_, "Virginia DWR's catchable trout stocking plan", 30, seed_plan)
    for c, w, cat, fl in (d or {}).get("rows", []):
        _plans.append(dict(state="VA", source="Virginia DWR's catchable trout stocking plan", year=d["year"], water=w,
                           where=c, program=f"category {cat}", window=_VA_CAT.get(cat, ""), flags=fl, species="trout"))
    pages = {}
    for k, url in VA_PAGES.items():
        def page_(url=url):
            time.sleep(3)
            return {"lines": _page_lines(netfetch.get(url, headers=UA, timeout=(20, 120)).text)}
        pages[k] = (_kept(f"va-page-{k}", page_, f"Virginia DWR's {k} stocking page", 7) or {}).get("lines", [])
    L = pages["monthly"]                      # date, water, county
    for i in range(len(L) - 2):
        if re.fullmatch(r"\d{2}/\d{2}/\d{4}", L[i]):
            _events.append(dict(state="VA", source="Virginia DWR's monthly trout stocking schedule", water=re.sub(r"\s*\[.*?\]", "", L[i + 1]).strip(),
                                where=L[i + 1], date=pd.to_datetime(L[i], format="%m/%d/%Y").strftime("%Y-%m-%d"),
                                species="trout", number=np.nan, status="planned",
                                place=L[i + 2] if re.search(r"(?i)\bcount(?:y|ies)$|^city of ", L[i + 2]) else ""))
    L = pages["preannounced"]                 # water (and its place, on one or two lines), date
    i = next((n for n, l in enumerate(L) if l == "Stocking Date"), len(L)) + 1
    buf = []
    for l in L[i:]:
        m = re.fullmatch(r"([A-Z][a-z]+ \d{1,2}),\s*(\d{4})", l.replace(", ", ","). replace(",", ", "))
        if m:
            w = " ".join(buf)
            _events.append(dict(state="VA", source="Virginia DWR's pre-announced trout stockings", water=re.split(r"\s*[–(-]", w)[0].strip(),
                                where=w, date=pd.to_datetime(l.replace(",", ", ").replace("  ", " "), errors="coerce").strftime("%Y-%m-%d"),
                                species="trout", number=np.nan, status="planned"))
            buf = []
        else:
            buf.append(l)
    L = pages["youth"]                        # "Water (Town), address" then "April 1; April 16; ..."
    i = next((n for n, l in enumerate(L) if l.startswith("Water (Street Address)")), len(L)) + 2
    for n in range(i, len(L) - 1):
        if re.match(r"^[A-Z][a-z]+ \d{1,2}(;|$)", L[n + 1]) and not re.match(r"^[A-Z][a-z]+ \d{1,2}(;|$)", L[n]):
            w = L[n]
            for dd in re.findall(r"([A-Z][a-z]+ \d{1,2})", L[n + 1]):
                _events.append(dict(state="VA", source="Virginia DWR's youth-only stocked trout waters", water=re.split(r"\s*[–(,]", w)[0].strip(),
                                    where=w, date=pd.to_datetime(f"{dd} {THIS_YEAR}", errors="coerce").strftime("%Y-%m-%d"),
                                    species="trout", number=np.nan, status="planned"))
            _plans.append(dict(state="VA", source="Virginia DWR's youth-only stocked trout program", year=THIS_YEAR,
                               water=re.split(r"\s*[–(,]", w)[0].strip(), where=w, program="youth only (15 and under)",
                               window="Apr 1 to Jun 15, stocked 3 times", flags="", species="trout"))
    L = pages["urban"]                        # water, (city)
    i = next((n for n, l in enumerate(L) if l.startswith("Urban Program Waters (")), len(L)) + 1
    for n in range(i, len(L) - 1, 2):
        if L[n + 1].startswith("("):
            _plans.append(dict(state="VA", source="Virginia DWR's urban program waters", year=THIS_YEAR, water=L[n],
                               where=L[n + 1].strip("()"), program="urban", window="Nov 1 to Apr 30", flags="", species="trout"))
    for l in pages["walleye"]:
        if re.search(r"(?i)\b(river|lake|reservoir)\b", l) and len(l) < 60 and not l.endswith(":"):
            _plans.append(dict(state="VA", source="Virginia DWR's walleye and saugeye stocking", year=THIS_YEAR, water=l,
                               where="", program="walleye / saugeye", window="", flags="", species="walleye, saugeye"))
    if pages["fingerling"]:
        _plans.append(dict(state="VA", source="Virginia DWR's fingerling stocking program", year=THIS_YEAR, water="",
                           where="", program="fingerling (sub-catchable trout once a year)", window="",
                           flags="the page names no waters", species="trout"))
    for y in range(VA_WARMWATER_FIRST, THIS_YEAR + 1):    # one PDF a year; a missing year (not yet posted) is skipped
        def ww_(y=y):
            import io as io_, pypdf
            time.sleep(3)
            r = netfetch.request("GET", VA_WARMWATER.format(y=y), headers=UA, timeout=(20, 180))
            if r.status_code == 404:                  # not posted yet (the summary comes after the year)
                return {"rows": []}
            if r.status_code != 200:
                raise RuntimeError(f"Virginia's warmwater summary {y}: HTTP {r.status_code}")
            out, sp = [], ""
            for pg in pypdf.PdfReader(io_.BytesIO(r.content)).pages:
                for l in (pg.extract_text() or "").splitlines():
                    l = l.strip()
                    m = re.match(r"^(.+?)\s+(\d{1,2}/\d{1,2}/?\d{2,4})\s+([\d,]+)\s*$", l)       # (the PDFs have typos: "6/182024")
                    if m:
                        out.append([sp, m.group(1), m.group(2), m.group(3).replace(",", "")])
                    elif re.fullmatch(r"[A-Z][A-Z ()/&0-9.\-]{3,}", l):
                        sp = l
            if not out:
                print(f"NOTE: Virginia's warmwater summary {y} gave no rows (a scan?): read it by eye into {VA_SEED}/warmwater_stocking_{y}.csv")
            return {"rows": out}
        seen = os.path.join(VA_SEED, f"warmwater_stocking_{y}.csv")          # (a summary put up as a scan, with no text in it: read by eye)
        d = {"rows": pd.read_csv(seen, dtype=str, keep_default_na=False).values.tolist()} if os.path.exists(seen) else \
            _kept(f"va-warmwater-{y}", ww_, f"Virginia DWR's warmwater stocking summary ({y})", 10 ** 6 if y < THIS_YEAR - 1 else 30)
        for sp, wc, day, n in (d or {}).get("rows", []):
            mm = re.match(r"^(\d{1,2})/(\d{1,2})/?(\d{4}|\d{2})$", day)
            when = pd.to_datetime(f"{mm.group(3) if len(mm.group(3)) == 4 else '20' + mm.group(3)}-{int(mm.group(1)):02d}-{int(mm.group(2)):02d}",
                                  errors="coerce") if mm else pd.NaT
            if pd.notna(when) and abs(when.year - y) > 1:       # a mistyped year: the summary's own
                when = pd.NaT
            _events.append(dict(state="VA", source="Virginia DWR's warmwater stocking summary", water=wc, where=wc,
                                date=when.strftime("%Y-%m-%d") if pd.notna(when) else str(y),
                                species=sp.title(), number=pd.to_numeric(n, errors="coerce"), status="actual"))
    def alerts_():
        out = []
        for pg in range(1, 20):
            time.sleep(2)
            r = netfetch.fetch("GET", VA_ALERTS, headers=UA, timeout=(20, 120), params={"per_page": 100, "page": pg},
                               ok=lambda r_: r_.status_code in (200, 400))
            if r.status_code == 400:
                break
            js = r.json()
            if not js:
                break
            out += [dict(date=a.get("date", "")[:10], title=html.unescape(a.get("title", {}).get("rendered", "")),
                         link=a.get("link", ""), text=html.unescape(re.sub(r"<[^>]+>", " ", a.get("content", {}).get("rendered", "")))[:4000])
                    for a in js]
        return {"rows": out}
    for a in (_kept("va-alerts", alerts_, "Virginia DWR's alerts", 1) or {}).get("rows", []):
        _notices.append(dict(state="VA", source="Virginia DWR's alerts", host=urlparse(VA_ALERTS).hostname, **a))


# ---- Pennsylvania: the rest of PFBC's stocking records (gap #11's follow-up, 2026-12-10) ----
# Read and kept, as Vermont's and Virginia's: stockings into stock_events, layers, lists and pages into stock_plans.
PFBC_WW_HIST = "https://fbweb.pa.gov/Stocking/WWCWStockingDetailsHistorical_RFP.aspx"
PFBC_WW_NOW = "https://fbweb.pa.gov/WWCWTroutStockings/Home/StockingResults"
PFBC_FINGERLING = ("https://www.pa.gov/content/dam/copapwp-pagov/en/fishandboat/documents/fishing/stocking/"
                   "fingerlingtroutstocking{y}.pdf")
PFBC_PAGES = {"changes": "https://www.pa.gov/agencies/fishandboat/fishing/stocking/trout-stocking/trout-stocking-program-changes",
              "factsheet": "https://www.pa.gov/content/dam/copapwp-pagov/en/fishandboat/documents/fishing/stocking/trout-stocking-fact-sheet.pdf",
              "wwsummary": "https://www.pa.gov/content/dam/copapwp-pagov/en/fishandboat/documents/fishing/stocking/warmcoolstockinghistoricalsummay.pdf"}
PFBC_LAYERS = (("pfbc_coop_nurseries", "Coop_nurseries/MapServer/0", "cooperative nursery"),
               ("pfbc_keystone_select", "KeystoneSelect_Waters/MapServer/1", "Keystone Select stocked trout water"),
               ("pfbc_stocked_lakes_pt", "PFBC_Stocked_Trout_Waters/MapServer/0", "stocked trout lake or pond"),
               ("pfbc_stocked_waters_pt", "PFBC_Stocked_Trout_Waters/MapServer/1", "stocked trout water (point)"),
               ("pfbc_fingerling_waters", "PFBC_Stocked_Trout_Waters/MapServer/2", "fingerling stocked water"),
               ("pfbc_stocked_waters", "PFBC_Stocked_Trout_Waters/MapServer/3", "stocked trout water"),
               ("pfbc_fingerling_lakes", "PFBC_Stocked_Trout_Waters/MapServer/4", "fingerling stocked lake"))
PASDA_ARCHIVE = "https://www.pasda.psu.edu/download/pafish/historic/TroutStockedStreams/"
PASDA_DIR = os.path.join(NATIONAL, "pfbc_archive")


def _pa_plan(rows, **kw):
    for r in rows:
        _plans.append(dict(state="PA", source=kw.get("source", "PFBC"), year=r.get("year") or kw.get("year", THIS_YEAR), water=r.get("water", ""),
                           where=r.get("where", ""), program=kw.get("program", ""), window=r.get("window", ""),
                           flags=r.get("flags", ""), species=r.get("species", ""), geometry=r.get("geometry")))


def _pa_layers():
    """PFBC's stocking layers other than the newest sections (read by _pa): each feature in the study area a plan row,
    and the earlier years' stocked sections (TroutStocked<year>: the year's allocation per section)."""
    g = lambda r, *c: next((str(getattr(r, k)).strip() for k in c if hasattr(r, k) and pd.notna(getattr(r, k)) and str(getattr(r, k)).strip() not in ("", "None")), "")
    for key, path, prog in PFBC_LAYERS:
        t = _try(key, f"{PFBC}/{path}")
        _pa_plan([dict(water=g(r, "WtrName", "GNIS_NAME", "GNIS_Name", "NURSERY_NA"), geometry=r.geometry if "nursery" not in prog else None,
                       # (the fingerling layers say their year, 2022: until 2026-12-29 this year's)
                       year=(lambda y_: int(float(y_)) if re.fullmatch(r"20\d\d(?:\.0)?", y_) else None)(g(r, "StockingYear", "StockingYe")),
                       where=", ".join(x for x in (f"section {g(r, 'SecNum', 'SectionNum')}" if g(r, "SecNum", "SectionNum") else "",
                                                   g(r, "SPONSOR_NA"), (g(r, "County", "COUNTY") + " County") if g(r, "County", "COUNTY") else "",
                                                   g(r, "Limits")) if x),
                       window=("year round" if g(r, "Year_Round") in ("Y", "Yes", "1") else
                               ("early opening" if g(r, "Early_Open") in ("Y", "Yes", "1") else g(r, "OPEN_DATE"))),
                       flags="; ".join(x for x in (g(r, "Reg_Name", "Spec_Reg"), g(r, "EarlyOpen_Desc", "EarlyOpen_Desc")) if x),
                       species=", ".join(f"{g(r, c)} {n}" for c, n in (("TotalBrook", "brook"), ("TotalBrown", "brown"), ("TotalRainbow", "rainbow"),
                                                                         ("TotalRainb", "rainbow")) if g(r, c) not in ("", "0")))
                  for r in t.itertuples()] if len(t) else [], source="PFBC map services", year=THIS_YEAR, program=prog)
    # PFBC's hatcheries (a Penn State ArcGIS Online item: warm, cool and trout culture), by the item's own service
    try:
        item = netfetch.last_good("pfbc-hatcheries-item", lambda: netfetch.fetch(
            "GET", "https://www.arcgis.com/sharing/rest/content/items/b569e5c3aee64892a0af40ac06dcfb9d?f=json", headers=UA, timeout=60).json(),
                                  "PFBC's hatcheries item")
        h = _try("pfbc_hatcheries", f"{item['url'].rstrip('/')}/0") if item.get("url") else _EMPTY
        _pa_plan([dict(water=g(r, "FULL_NAME", "NAME"), where=g(r, "COUNTY") + " County",
                       flags=", ".join(n for c, n in (("TROUT", "trout"), ("WARM_COOL", "warm/cool water"), ("STEEL_SALM", "steelhead/salmon"))
                                       if g(r, c).lower() == "y"), species="") for r in h.itertuples()] if len(h) else [],
                 source="PFBC hatcheries (Penn State item)", year=2023, program="hatchery")
    except (requests.RequestException, RuntimeError, ValueError, KeyError):
        pass
    try:
        names = netfetch.last_good("pfbc-services", lambda: [s["name"].split("/")[-1] for s in netfetch.fetch(
            "GET", f"{PFBC}?f=json", headers=UA, timeout=60).json()["services"]], "PFBC's list of services")
    except (requests.RequestException, RuntimeError, ValueError, KeyError):
        return
    yrs = {int(m.group(1)): n for n in names if (m := re.fullmatch(r"TroutStocked(?:Sections)?_?(\d{4})", n))}
    for y, svc in sorted(yrs.items()):
        if y == max(yrs):
            continue                               # the newest year is _pa's
        try:
            lid = netfetch.fetch("GET", f"{PFBC}/{svc}/MapServer?f=json", headers=UA, timeout=60).json()["layers"][0]["id"]
        except (requests.RequestException, RuntimeError, ValueError, KeyError, IndexError):
            continue
        t = _try(f"pfbc_stocked_{y}", f"{PFBC}/{svc}/MapServer/{lid}")
        for r in t.itertuples() if len(t) else []:
            n = lambda c: int(float(getattr(r, c))) if hasattr(r, c) and pd.notna(getattr(r, c)) else 0
            _pa_plan([dict(water=g(r, "WtrName"), where=f"section {g(r, 'SecNum')}, {g(r, 'County')} County", geometry=r.geometry,
                           flags=g(r, "Description", "Reg_Name"),
                           species=f"{n('TotalAdultStocked_minusBrood')} adults ({n('TotalBrownStocked')} brown, {n('TotalRainbowStocked')} rainbow, "
                                   f"{n('TotalBrookStocked')} brook, {n('TotalGoldenStocked')} golden)")],
                     source=f"PFBC {svc}", year=y, program="annual allocation per section")


def _pdf_text_runs(content):
    """Each page's text runs with the place the PDF draws them at: [(x, y, text)], from the text operators (pypdf's own visitor
    reports no place for runs inside marked content)."""
    import io as io_, pypdf
    out = []
    for pg in pypdf.PdfReader(io_.BytesIO(content)).pages:
        runs = []
        def vb(op, args, cm, tm, runs=runs):
            if op in (b"Tj", b"TJ"):
                a_ = args[0]
                t = "".join(x.decode("latin-1") if isinstance(x, bytes) else "" for x in (a_ if isinstance(a_, list) else [a_]))
                if t.strip():
                    runs.append((round(tm[4], 1), round(tm[5], 1), re.sub(r"\s+", " ", t).strip()))
        pg.extract_text(visitor_operand_before=vb)
        out.append(runs)
    return out


def _pa_fingerling():
    """PFBC's fingerling trout stocking schedule PDFs (2020 on): a section's week-of date and the species marked
    (BRK brook, BRO brown, RB rainbow, GD golden: read by the column the X is in), meeting place and upper limit."""
    import io as io_, pypdf
    got = {}
    for y in range(2020, THIS_YEAR + 1):
        def pdf_(y=y):
            time.sleep(3)
            raw = netfetch.request("GET", PFBC_FINGERLING.format(y=y), headers=UA, timeout=(20, 120))
            if raw.status_code == 404:
                return {"rows": []}
            if raw.status_code != 200:
                raise RuntimeError(f"PFBC's fingerling schedule {y}: HTTP {raw.status_code}")
            out = []
            sq = lambda t: re.sub(r"\s+", "", t).lower()
            for pg in pypdf.PdfReader(io_.BytesIO(raw.content)).pages:
                hdr = None                                       # the species columns' places, from the header line
                for l in (pg.extract_text(extraction_mode="layout") or "").splitlines():
                    cells = [(m.start(), m.group().strip()) for m in re.finditer(r"\S+(?: \S+)*", l)]
                    if "county" in sq(l) and re.search(r"brk|brook", sq(l)) and re.search(r"rb|rainbow", sq(l)):
                        hdr = {("brook" if sq(t) in ("brk", "brook") else "brown" if sq(t) in ("bro", "brown") else
                                "rainbow" if sq(t) in ("rb", "rainbow") else "golden"): x
                               for x, t in cells if sq(t) in ("brk", "brook", "bro", "brown", "rb", "rainbow", "gd", "golden")}
                        continue
                    d_ = re.search(r"(\d{1,2}/\d{1,2}/\d{4})", l)
                    if not d_ or not hdr or len(cells) < 3:
                        continue
                    xs = [x for x, t in cells if t == "X"]
                    sp = [n for n, hx in hdr.items() for x in xs if abs(hx - x) <= 3]   # (2022 on: the header is over the Xs)
                    txt = [(x, t) for x, t in cells if t != "X" and not re.fullmatch(r"(?:wk of )?\d{1,2}/\d{1,2}/\d{4}", t) and not re.fullmatch(r"\d{1,2}:\d{2}", t)]
                    sec = next((t for x, t in txt[2:3] if re.fullmatch(r"\d+", t)), "")
                    rest = [t for x, t in txt[3 if sec else 2:]]
                    out.append(dict(cw=txt[0][1], water=txt[1][1], sec=sec, date=d_.group(1), meet=(rest[0] if len(rest) > 2 else ""),
                                    upper=" to ".join(rest[-2:]) if len(rest) >= 2 else (rest[0] if rest else ""), sp=sp, xs=xs))
            if y in (2020, 2021):          # these years' header is not over the Xs: the three columns are the three clusters of X places
                cl = sorted({x for r in out for x in r["xs"]})
                cols, last = [], None
                for x in cl:
                    if last is None or x - last > 6:
                        cols.append([])
                    cols[-1].append(x)
                    last = x
                if len(cols) == 3:
                    for r in out:
                        r["sp"] = [("brook", "brown", "rainbow")[next(n for n, c in enumerate(cols) if x in c)] for x in r["xs"]]
            if y == 2023:                  # this year's header is one text run: the species are read from the text operators' own places
                try:
                    ops = _pdf_text_runs(raw.content)
                    hx = {t: x for pg_ in ops for x, y_, t in pg_ if t in ("BRK", "BRO", "RB", "GD")}
                    dated = [[(x, y_, t) for x, y_, t in pg_ if re.search(r"\d{1,2}/\d{1,2}/\d{4}", t)] for pg_ in ops]
                    q = {}                                     # each date's lines in the order the PDF draws them, with the X places on them
                    for pg_, dl in zip(ops, dated):
                        dl = sorted(dl, key=lambda z: -z[1])
                        mine = [[] for _ in dl]
                        for x, y_, t in pg_:
                            if t == "X" and dl:
                                mine[min(range(len(dl)), key=lambda i: abs(dl[i][1] - y_))].append(x)
                        for (x, y_, t), m_ in zip(dl, mine):
                            q.setdefault(re.search(r"\d{1,2}/\d{1,2}/\d{4}", t).group(0), []).append(m_)
                    miss = 0
                    for r in out:
                        lst = q.get(r["date"])
                        if len(hx) == 4 and lst:
                            r["sp"] = [{"BRK": "brook", "BRO": "brown", "RB": "rainbow", "GD": "golden"}[min(hx, key=lambda k: abs(hx[k] - xx))] for xx in lst.pop(0)]
                        else:
                            miss += 1
                    if miss:
                        print(f"NOTE: PFBC 2023 fingerling: {miss} rows without a matching dated line keep 'trout'")
                except Exception as e:                        # noqa: BLE001
                    print(f"NOTE: PFBC 2023 fingerling species not read ({type(e).__name__}: {str(e)[:80]})")
            return {"rows": out}
        got[y] = _kept(f"pfbc-fingerling-v5-{y}", pdf_, f"PFBC's fingerling stocking schedule ({y})", 7 if y == THIS_YEAR else 10 ** 6)
    clean = {}
    for d in got.values():                                       # each name's cleanest spelling (fewest stray spaces) over the years
        for r in (d or {}).get("rows", []):
            k = re.sub(r"\s+", "", r["water"]).lower()
            if r["water"] and (k not in clean or r["water"].count(" ") < clean[k].count(" ")):
                clean[k] = r["water"]
    names = {"brook": "brook trout", "brown": "brown trout", "rainbow": "rainbow trout", "golden": "golden rainbow trout"}
    # each section's own line, from PFBC's layer of its fingerling waters (_pa_layers): water and section number
    of = {(_wkey(p_["water"]), m_.group(1)): p_.get("geometry") for p_ in _plans if p_["state"] == "PA" and p_["program"].startswith("fingerling")
          and (m_ := re.match(r"section (\d+)", p_["where"]))}
    for y, d in got.items():
        for r in (d or {}).get("rows", []):
            water = r["water"] or r["cw"]
            water = clean.get(re.sub(r"\s+", "", water).lower(), water)
            tk = water.split()
            if len(tk) >= 3 and sum(len(t) for t in tk) / len(tk) < 3 and all(t[0].islower() for t in tk[1:]):   # "B e ltzv ille"
                water = "".join(tk)
            water = re.sub(r"\b([A-Z]) (?=[a-z])", r"\1", water)         # a capital cut from its word ("W inola")
            when = pd.to_datetime(r["date"], format="%m/%d/%Y", errors="coerce")
            _events.append(dict(state="PA", source="PFBC's fingerling trout stocking schedule", water=water.strip(), geometry=of.get((_wkey(water), str(r["sec"]).strip())),
                                where=f"section {r['sec']}: {r['meet']}; from {r['upper']}".strip(),
                                date=when.strftime("%Y-%m-%d") if pd.notna(when) else str(y),
                                species=", ".join(names[s] for s in r["sp"]) or "trout", number=np.nan,
                                status="planned" if y == THIS_YEAR else "actual", place=f"{r['cw']} County" if r["water"] else ""))


def _pa_warmwater():
    """PFBC's warmwater and coolwater stockings (none of them trout but the Lake Erie browns and steelhead): the
    historical report by county, 2000 on, every species (each water's limits and its yearly stockings by species,
    lifestage and number), and this year's by county."""
    counties = []
    f = os.path.join(os.path.normpath(os.path.join(NATIONAL, "..", "..", "seed", "pfbc")), "pfbc_schedule_2026.csv")
    if os.path.exists(f):
        counties = sorted(set(pd.read_csv(f, usecols=["county"], dtype=str).county))
    for c in counties:
        def hist_(c=c):
            time.sleep(3)
            g = netfetch.request("GET", PFBC_WW_HIST, headers=UA, timeout=(20, 120))
            hid = {k: html.unescape(v) for k, v in re.findall(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', g.text)}
            r = netfetch.request("POST", PFBC_WW_HIST, headers=UA, cookies=g.cookies, timeout=(20, 300), data={
                **hid, "DropDownList1": c, "ddlFrom": "2000      ", "ddlTo": f"{THIS_YEAR}      ", "DropDownList2": "All Species",
                "btnCtySel": "Go"})
            if r.status_code != 200 or "Body of Water" not in r.text:
                if r.status_code == 200 and "Search Results" in r.text or r.status_code == 200 and "No " in r.text:
                    return {"rows": []}            # a county with no warmwater stockings answers without a table
                raise RuntimeError(f"PFBC's warmwater history for {c} County: no results page")
            t, out = r.text, []
            marks = [m.start() for m in re.finditer(r'id="GridView1_Label4_\d+"', t)]
            for n, a in enumerate(marks):
                seg = t[max(0, a - 400): marks[n + 1] - 400 if n + 1 < len(marks) else len(t)]
                w = re.findall(r'<td><font[^>]*>([^<]+)</font></td>\s*<td>', t[max(0, a - 400):a])
                up = re.search(r'Label4_\d+"[^>]*>([^<]*)</span>', t[a:a + 600])
                lo = re.search(r'Label5_\d+"[^>]*>([^<]*)</span>', t[a:a + 1500])
                kids = re.findall(r'<td><font[^>]*>\s*(\d{4})\s*</font></td><td><font[^>]*>([^<]*)</font></td><td><font[^>]*>([^<]*)</font></td><td[^>]*><font[^>]*>\s*(?:<span[^>]*>)?\s*([\d,]+)\s*(?:</span>)?\s*</font></td>',
                                  t[a: marks[n + 1] - 400 if n + 1 < len(marks) else len(t)])
                if w:
                    out.append(dict(water=html.unescape(w[-1]).strip(), upper=(up.group(1).strip(" :") if up else ""),
                                    lower=(lo.group(1).strip(" :") if lo else ""),
                                    rows=[[y, html.unescape(s).strip(), html.unescape(l).strip(), n_.replace(",", "")] for y, s, l, n_ in kids]))
            return {"rows": out}
        d = _kept(f"pfbc-ww-history-v2-{_wkey(c).replace(' ', '-')}", hist_, f"PFBC's warmwater stocking history ({c} County)", 30)
        for w in (d or {}).get("rows", []):
            for y, sp, ls, n in w["rows"]:
                _events.append(dict(state="PA", source="PFBC's warmwater and coolwater stocking history", water=w["water"],
                                    where=", ".join(x for x in (c + " County", f"{w['upper']} to {w['lower']}".strip(" to")) if x),
                                    date=y, species=f"{sp} ({ls})", number=pd.to_numeric(n, errors="coerce"), status="actual"))
        def now_(c=c):
            time.sleep(3)
            r = netfetch.request("POST", PFBC_WW_NOW, headers=UA, json={"County": c, "Species": "All Species"}, timeout=(20, 120))
            if r.status_code != 200:
                raise RuntimeError(f"PFBC's warmwater schedule for {c} County: HTTP {r.status_code}")
            tb = r.text[:r.text.find("Warmwater Coldwater")] if "Warmwater Coldwater" in r.text else r.text
            rows = []
            for blk in tb.split('<div class="row table-bordered"')[1:]:        # a water per row: name, limits, species, lifestage
                sp = [html.unescape(x).strip() for x in re.findall(r'<span aria-hidden="true">(.*?)</span>', blk, re.S)]
                if len(sp) >= 5:
                    ll = re.findall(r'aria-label="(Upper|Lower) Limit location is ([^"]*)"', blk)
                    rows.append([sp[0], sp[1] or (dict(ll).get("Upper", "").strip()), sp[2] or (dict(ll).get("Lower", "").strip()), sp[3], sp[4]])
            return {"rows": rows}
        d = _kept(f"pfbc-ww-now-v2-{_wkey(c).replace(' ', '-')}", now_, f"PFBC's warmwater stockings this year ({c} County)", 7)
        for w_, up, lo, sp, ls in (d or {}).get("rows", []):
            _events.append(dict(state="PA", source="PFBC's warmwater and coolwater stockings (this year)", water=w_,
                                where=f"{c} County; {up} to {lo}".replace(" to  ", ""), date=str(THIS_YEAR),
                                species=f"{sp} ({ls})", number=np.nan, status="planned"))


def _pa_text_pages():
    """PFBC's program-changes page and two PDFs (the trout stocking fact sheet, the warmwater/coolwater historical
    summary): their lines kept as stock_plans rows, for reading later (statewide totals and the year's changes)."""
    import io as io_, pypdf
    for k, url in PFBC_PAGES.items():
        def get_(url=url, k=k):
            time.sleep(3)
            r = netfetch.request("GET", url, headers=UA, timeout=(20, 120))
            if r.status_code != 200:
                raise RuntimeError(f"PFBC's {k} page: HTTP {r.status_code}")
            if url.endswith(".pdf"):
                L = [l.strip() for pg in pypdf.PdfReader(io_.BytesIO(r.content)).pages for l in (pg.extract_text() or "").splitlines() if l.strip()]
            else:
                L = _page_lines(r.text)
                i = next((n for n, l in enumerate(L) if l.startswith("Trout Stocking Program Changes")), 0)
                L = L[i + 1:]
            return {"lines": L}
        d = _kept(f"pfbc-page-{k}", get_, f"PFBC's {k} page", 30)
        for l in (d or {}).get("lines", []):
            _plans.append(dict(state="PA", source=f"PFBC {k}", year=THIS_YEAR, water="", where=l[:300], program="text",
                               window="", flags="", species=""))


def _pa_archive():
    """PASDA's archive of PFBC's trout stocked stream layers (2008 on): each year's zip downloaded once, kept for good
    in data/raw/_national/pfbc_archive, and read into stock_plans (water, section, county). Paced; not refetched."""
    os.makedirs(PASDA_DIR, exist_ok=True)
    try:
        listing = netfetch.last_good("pasda-pfbc-archive", lambda: {"html": netfetch.get(PASDA_ARCHIVE, headers=UA, timeout=(20, 60)).text},
                                     "PASDA's PFBC trout stocked streams archive")["html"]
    except (requests.RequestException, RuntimeError, ValueError):
        return
    for name in sorted(set(re.findall(r'HREF="[^"]*/([^"/]+\.zip)"', listing))):
        path = os.path.join(PASDA_DIR, name)
        if not os.path.exists(path):
            try:
                time.sleep(4)
                raw = netfetch.get(PASDA_ARCHIVE + name, headers=UA, timeout=(20, 300)).content
                with open(path + ".tmp", "wb") as f:
                    f.write(raw)
                os.replace(path + ".tmp", path)
            except (requests.RequestException, RuntimeError, OSError) as e:
                print(f"NOTE: PASDA's {name} not downloaded ({netfetch._short(e)})")
                continue
        yr = re.search(r"(20\d\d)", name)
        try:
            gdf = gpd.read_file(f"zip://{path}")
        except Exception as e:                           # noqa: BLE001 (a file this reader can't open: noted, kept)
            print(f"NOTE: PASDA's {name} not read ({str(e)[:80]})")
            continue
        col = lambda *c: next((k for k in gdf.columns if k.lower() in c), None)
        # (the last seasons' sections with their own lines: _settle)
        y_ = int(yr.group(1)) if yr else THIS_YEAR
        gdf = gdf.to_crs(CRS) if y_ > THIS_YEAR - STOCK_YEARS and gdf.crs is not None else gdf.assign(geometry=None)
        w_, s_, c_ = col("wtrname", "waterway", "name", "stream_nam", "stream_name"), col("secnum", "sectionnum", "section"), col("county")
        _pa_plan([dict(water=str(getattr(r, w_, "") or ""), where=", ".join(x for x in (
                        f"section {getattr(r, s_)}" if s_ and pd.notna(getattr(r, s_)) else "",
                        f"{getattr(r, c_)} County" if c_ and pd.notna(getattr(r, c_)) else "") if x), geometry=r.geometry)
                  for r in gdf.itertuples()] if w_ else [], source=f"PASDA archive {name}", year=int(yr.group(1)) if yr else THIS_YEAR,
                 program="stocked stream section (archive)")


def _pa_more():
    """Everything of PFBC's stocking records the map doesn't place: see the section's header."""
    for fn in (_pa_layers, _pa_fingerling, _pa_warmwater, _pa_text_pages, _pa_archive):
        try:
            fn()
        except netfetch.NetworkDown:
            raise
        except Exception as e:                           # noqa: BLE001 (one source's fault doesn't stop the others)
            print(f"NOTE: PFBC's {fn.__name__[4:]} not read ({type(e).__name__}: {str(e)[:100]})")


# ---- Virginia ----
VA = "https://services.dwr.virginia.gov/arcgis/rest/services/HUB_Layers"
# DWR's Fish and Wildlife Information Service: every species observation it holds (its aquatic species database, the
# warm water stream surveys, collection permits' reports, VCU's INSTAR samples...), 116,000 fish records in the
# Lexington box (the sources audit, 2026-12-02). Obscured records (Obscure = 1: rare species' sites) and excluded ones
# are left out; observers' names are not read. TargetSpp says when a survey looked for some species only, and no
# source says it took every fish, so these are records of what was found (presence), never of trout absent
VAFWIS = "https://services.dwr.virginia.gov/arcgis/rest/services/VAFWIS/Species_Observations_All_Distrib/MapServer/0"
def _va_fingerling(s):
    """Which reaches DWR's plan names as fingerling water (data/seed/va): the special-regulation reach of the name in its county."""
    f = os.path.join(VA_SEED, "fingerling_waters_2026.csv")
    k = {(_tkey(r.county), _wkey(r.water)) for r in pd.read_csv(f, dtype=str).itertuples()} if os.path.exists(f) else set()
    c = s.County if "County" in s else pd.Series("", index=s.index)
    return [(_tkey(c_), _wkey(w_)) in k for c_, w_ in zip(c.fillna(""), s.Waterbody.fillna(""))]


def _va_lake_dated(names):
    """Which lakes DWR's daily schedule has a stocking of the last STOCK_YEARS for, by name."""
    k = {_wkey(re.sub(r"\s*\(.*?\)", "", e["water"])) for e in _events if e["state"] == "VA" and "daily stocking schedule" in e["source"]
         and str(e["date"])[:4] > str(THIS_YEAR - STOCK_YEARS)}
    return [_wkey(re.sub(r"\s*\(.*?\)", "", str(n))) in k for n in names]


_picked = {}       # by state: the stocked sections its per-water report has a stocking of the last STOCK_YEARS on (_dated)
def _on_section(g, names, picked):
    """Which rows of a layer are sections a per-water report has stockings on (picked: [(name, geometry)])."""
    out = []
    for n, x in zip(names.fillna("").astype(str).str.strip(), g.geometry):
        z = [y for m, y in picked if m == n]
        out.append(bool(z) and shapely.union_all(z).buffer(30).intersection(x).length >= 0.5 * x.length)
    return out


def _va():
    import stocklists
    _west("VA")
    _warm_plans("VA")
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
            ev.append(_finds(_fish[-1], "VA DWR", "fish record"))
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
    _va_more()               # the plan, schedules, program lists, warmwater summaries and alerts: read by _settle
    code = {"PNT": "put-and-take", "DH": "delayed harvest", "SR": "special regulation", "FF": "fee fishing area", "YTH": "youth water"}
    # The reaches layer lists water DWR does not stock beside the stocked reaches (stocklists.va_kind): until 2026-12-29 any stocking
    # code counted, "WT" (wild trout) and "SR" (a special regulation) too, and the species flags, which on those reaches name
    # the fish that live there: the Rapidan, the Conway and the St. Marys read as stocked, with "Wild trout (no stockings)" in
    # DWR's own notes
    for key, lyr, lake in (("va_stock_reaches_n", "DWR_Stocked_Trout_Reaches", None), ("va_stock_lakes_sp", "DWR_Stocked_Trout_Lakes", True)):
        s = fetch(key, f"{VA}/{lyr}/FeatureServer/0", fields="Waterbody,Designation,StockSched,RainbowTrout,BrownTrout,BrookTrout" + ("" if lake else ",Notes,County"))
        if not len(s):
            continue
        txt = lambda c: s[c].fillna("").astype(str).str.strip() if c in s else pd.Series("", index=s.index)
        d_, freq, notes = txt("Designation"), txt("StockSched"), txt("Notes")
        dated = _va_lake_dated(s.Waterbody) if lake else _on_section(s, s.Waterbody, _picked.get("VA", []))
        kind = [stocklists.va_kind(*x) for x in zip(freq, d_, notes, dated, [False] * len(s) if lake else _va_fingerling(s))]
        s = s.assign(_kind=kind)
        odd = s[s._kind.eq("unknown")]
        if len(odd):
            print("Virginia DWR's stocked waters: " + "; ".join(f"{w_}: code {f_ or 'none'!r}, designation {x_ or 'none'!r}" for w_, f_, x_ in zip(odd.Waterbody, freq[odd.index], d_[odd.index]))
                  + ": NOT KNOWN to be stocked, not taken as stocked")
        if not lake:
            # wild trout water is a designation, as the cold water survey's streams; so is a reach with special trout
            # regulations, as other states' are (Pennsylvania's, West Virginia's), with no word of stocking in it
            wild = s._kind.eq("wild") | s._kind.eq("rule") & notes.str.contains(r"\bwild\b", case=False)
            rule = s._kind.eq("rule") & ~wild
            for m_, w_ in ((wild, "Wild trout water, not stocked (VA DWR)"), (rule, "Special regulation trout water, no stocking on record (VA DWR)")):
                if m_.any():
                    wa.append(_waters(s[m_], s.Waterbody[m_], w_))
            if rule.any() or wild[s._kind.eq("rule")].any():
                print("Virginia DWR's special-regulation reaches with no stocking on record, not taken as stocked: " + "; ".join(sorted(set(s.Waterbody[s._kind.eq("rule")]))))
        s = s[s._kind.isin(["stocked", "fingerling"])]
        if not len(s):
            continue
        d_, fing = d_[s.index], s._kind.eq("fingerling")
        sp = [", ".join(n for n, c in (("RBT", "RainbowTrout"), ("BNT", "BrownTrout"), ("BKT", "BrookTrout"))
                        if c in s and pd.to_numeric(getattr(r, c), errors="coerce") == 1) for r in s.itertuples()]
        what = [", ".join(x_ for x_ in (code.get(d, d) if d else "", sp_) if x_) for d, sp_ in zip(d_, sp)]
        lab = [("stocked by Virginia with fingerling trout, to grow in the stream" if f_ else "on Virginia's trout stocking plan") + (f" ({w_})" if w_ else "") for w_, f_ in zip(what, fing)]
        ev.append(_ev(s, "VA DWR stocking", s.Waterbody, THIS_YEAR, True, lab, lake=lake))
        if not lake:
            _stocked(s, s.Waterbody, "VA:" + d_.where(d_.eq("DH"), "stocked"), [l_ + " (VA DWR)" for l_ in lab],
                     dh=d_.eq("DH").values)
            _lists.extend(dict(state="VA", source="Virginia DWR's stocked trout reaches", year=THIS_YEAR,
                               water=re.sub(r"\s*\(.*?\)", "", str(w_)).strip(), where=str(w_), species=sp_,
                               geometry=g_) for w_, sp_, g_ in zip(s.Waterbody, sp, s.geometry))
    return ev, wa



VA_DAILY = "https://dwr.virginia.gov/fishing/trout-stocking-schedule/"
VA_FIRST_YEAR = 2016        # the archive's first stockings (October 2016)
def _va_dated():
    """Virginia DWR's Daily Trout Stocking Schedule and its archive (2016 on; date, county, the water with its stretch
    in brackets, species; no counts), every year from VA_FIRST_YEAR, a year a request a few seconds apart: a past year
    is read once and kept (it no longer changes), this year's each day. All of them go to stock_events; _dated places the
    last STOCK_YEARS: a water on DWR's stocked trout reaches of its name in its county (its stretch by the words and the
    category), else on NHD's creek of its name in its county."""
    rows = []
    for y in range(VA_FIRST_YEAR, THIS_YEAR + 1):
        key = f"va-daily-stocking-{y}"
        def fetch_(y=y):
            time.sleep(3)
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
                out.append([txt[0], txt[1], re.sub(r"\s*\[[^\]]*\]", "", txt[2]).strip(), ", ".join(sp), txt[3]])
            if not out and "stocking-table" not in r.text:
                raise RuntimeError("Virginia's stocking schedule: no table on the page")
            return {"rows": out}
        try:
            d = netfetch.fresh_copy(key, 1 if y == THIS_YEAR else 10 ** 6) or netfetch.last_good(
                key, fetch_, f"Virginia DWR's daily stocking schedule ({y})")
        except netfetch.NetworkDown:
            raise
        except (RuntimeError, requests.RequestException, ValueError) as e:
            print(f"NOTE: Virginia DWR's daily stocking schedule for {y} not read ({netfetch._short(e)})")
            continue
        rows += d["rows"]
    if not rows:
        return []
    # (the category, "A" ... "DH", kept since 2026-12-28: a year read before has none)
    t = pd.DataFrame([(r_ + [""])[:5] for r_ in rows], columns=["day", "county", "where", "species", "code"])
    t["date"] = pd.to_datetime(t.day, format="%B %d, %Y", errors="coerce").dt.strftime("%Y-%m-%d")
    t = t[t["date"].notna() & t["where"].str.strip().ne("")]
    lyr = f"{VA}/DWR_Stocked_Trout_Reaches/FeatureServer/0"
    reach = fetch("va_stock_reaches_n", lyr, fields="Waterbody,Designation,StockSched,RainbowTrout,BrownTrout,BrookTrout,Notes,County")
    reach, whole = _statewide("va_stock_all_n", lyr, reach, fields="Waterbody,Designation,StockSched,Notes")
    if len(reach):                        # (its wild trout reaches are not stocked: a schedule's row is another stretch's)
        k_ = [str(a or b or "").strip() for a, b in zip(reach.StockSched.where(reach.StockSched.notna(), None), reach.Designation.where(reach.Designation.notna(), None))]
        reach = reach[[x != "WT" for x in k_]]
        # its special regulation is the schedule's "catch and release" where its notes say so: the South River's two such
        # reaches, of which one is stocked with catchable trout and the other with fingerlings
        cr = reach.Notes.fillna("").str.contains(r"catch and release", case=False) if "Notes" in reach else pd.Series(True, index=reach.index)
        reach = reach.assign(StockSched=reach.StockSched.where(~(reach.StockSched.eq("SR") & cr), "CR").replace({"FF": "+"}))
    t = t.assign(water=t["where"].str.replace(r"\s*\(.*?\)", "", regex=True).str.strip(), geometry=None, towns=[[]] * len(t),
                 county=[[re.sub(r"(?i)\s+county$", "", c_).strip()] for c_ in t.county], number=np.nan)
    return _dated(t, "51", "VA:stocked", "Virginia DWR's daily stocking schedule (per water)", "VA DWR", "VA DWR stocking",
                  sections=_sections(reach, reach.Waterbody, code=reach.StockSched, whole=whole) if len(reach) else None)


# ---- West Virginia (2026-12-03: a quarter of the Lexington map, which read no West Virginia trout water) ----
WV_STOCKED = ("https://services9.arcgis.com/SQbkdxLkuQJuLGtx/ArcGIS/rest/services/West_Virginia_Stocked_Trout_Streams/"
              "FeatureServer/33")
WV_B2 = "https://tagis.dep.wv.gov/arcgis/rest/services/WVDEP_enterprise/watershed_assessment/MapServer/21"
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
# ---- West Virginia: the rest of WVDNR's stocking records (2026-12-10) ----
WV_GOLD = "https://wvdnr.gov/wp-content/uploads/2026/03/Gold-Rush-2026-Stockings.pdf"
WV_REGS = "https://wvdnr.gov/wp-content/uploads/2026/02/Pub_Regs_Fishing_2026_DNR_WILD_pp.pdf"
WV_POSTS = "https://wvdnr.gov/wp-json/wp/v2/posts"
WV_HATCH = "https://services9.arcgis.com/SQbkdxLkuQJuLGtx/arcgis/rest/services/Fish_Hatcheries_view/FeatureServer/25"


@_guarded
def _wv_more():
    """WVDNR's other records: the Gold Rush stocking PDF (waters by stocking week), its weekly 'stocks N waters during week of'
    news posts (WordPress API), the hatcheries layer (33), and the fishing regulations PDF's text (its stocked-stream code table;
    the PDF is AES-encrypted, so it needs the 'cryptography' package: noted and skipped without it)."""
    gold = _pdf_lines(WV_GOLD, "wv-gold-rush-2026-pdf", "WVDNR's Gold Rush 2026 stocking PDF", 30)
    week = ""
    for l in gold:
        m = re.match(r"^([A-Z][a-z]+ \d+ ?- ?(?:[A-Z][a-z]+ )?\d+)$", l.strip())
        if m:
            week = m.group(1)
            continue
        m = re.match(r"^\d+\.\s+(.+)$", l.strip())
        if m and week:
            _plans.append(dict(state="WV", source="WVDNR Gold Rush 2026 stocking PDF", year=2026, water=re.sub(r"\s{2,}|\s*\|\s*", " ", m.group(1)).strip(),
                               where=f"Gold Rush stocking week {week}", program="Gold Rush (trout stocking)", window=week, flags="", species="trout"))
    def posts_():
        out = []
        for page in (1, 2):
            time.sleep(3)
            r = netfetch.request("GET", WV_POSTS, params={"search": "stocks waters", "per_page": 100, "page": page, "_fields": "date,title,link,content"},
                                 headers={**UA, "Accept": "*/*"}, timeout=(20, 120))
            if r.status_code != 200:
                break
            part = r.json()
            out += [dict(date=p["date"][:10], title=html.unescape(p["title"]["rendered"]),
                         text=re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", p["content"]["rendered"])))[:1500]) for p in part]
            if len(part) < 100:
                break
        return {"posts": out}
    for p in (_kept("wv-news-stocks", posts_, "WVDNR's weekly stocking posts", 7) or {}).get("posts", []):
        _plans.append(dict(state="WV", source="WVDNR weekly stocking post", year=int(p["date"][:4]), water="", where=f"{p['title']}: {p['text']}"[:700],
                           program="dated weekly stocking", window=p["date"], flags="", species="trout"))
    for r in _arc_all(WV_HATCH):
        _plans.append(dict(state="WV", source="WVDNR fish hatcheries", year=THIS_YEAR, water=str(r.get("HatcheryName") or ""),
                           where=f"{r.get('AdminAgency') or ''}", program="hatchery", window="", flags="", species=str(r.get("Fishery") or "")))
    try:
        try:
            lines = _pdf_lines(WV_REGS, "wv-regs-2026-pdf", "WVDNR's 2026 fishing regulations PDF", 60)
        except Exception:                                # noqa: BLE001 (the PDF is AES-encrypted: needs 'cryptography'; the seed holds its text)
            f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "seed", "wv", "regs_2026_lines.txt")
            lines = open(f).read().splitlines() if os.path.exists(f) else []
        for l in lines:
            _plans.append(dict(state="WV", source="WVDNR 2026 fishing regulations PDF", year=2026, water="", where=l[:300], program="text", window="", flags="", species=""))
    except Exception as e:                               # noqa: BLE001
        print(f"NOTE: WVDNR's regulations PDF not read ({type(e).__name__}: {str(e)[:80]}); it needs the cryptography package")



def _wv():
    """WVDNR's stocked trout streams (lines with the stretch stocked, its counties and its stocking frequency: the
    state's list), and its daily list of the waters stocked each day (a public sheet behind wvdnr.gov/fishing/fish-
    stocking; January 2025 on; the water and its stretch in words, no counts or species): each day's water on the
    stocked section of its name (the one its words tell: _section_of), else, where its brackets name a county, on NHD's
    creek of its name there; a water that is on no section here and has no county is another part of the state's."""
    _warm_plans("WV")
    _wv_more()          # WVDNR's Gold Rush PDF, weekly posts, hatcheries and regulations text: read by _settle
    wa = []
    # wild trout water (2026-12-03): WVDNR's trout distribution on NHDPlus reaches, the verified and high-likelihood
    # ones (its "good likelihood" reaches are a model's guess and left out); and its regulation streams it does not stock
    # (catch-and-release, fly-fishing only: Seneca, Red, Otter, Tea creeks ...), wild trout water
    w = _try("wv_trout_dist", WV_DIST, where="w_TRT_vali IN (1, 2)", fields="GNIS_NAME,w_TRT_vali")
    # the check against the maps' trout records (2026-12-10; the overview: score a class only where its reaches show trout
    # about as often as the existing designations do): verified reaches 1.87 times as often, high-likelihood ones 0.68
    # times: the verified ones are designated trout water, the high-likelihood ones a class (the popup's Water class line)
    if len(w):
        ver = w.w_TRT_vali.astype(str).eq("1").values
        if ver.any():
            wa.append(_waters(w[ver], w.GNIS_NAME[ver], "Wild trout water (WVDNR's trout distribution, verified)"))
        _class_waters(w[~ver], w.GNIS_NAME[~ver], "Trout water, high likelihood (WVDNR's trout distribution)")
    s = _try("wv_stocked", WV_STOCKED, fields="Name,StockCode,StockExtent,County_1,County_2,County_3,RegType")
    if not len(s):
        return [], wa
    ns = s[s.StockCode.fillna("").eq("NS")]
    if len(ns):
        # trout found on 0.16 times as many of their reaches as on the existing designations (2026-12-10): a class
        _class_waters(ns, ns.Name, ["Wild trout stream, " + str(r).lower() + ", not stocked (WVDNR)" for r in ns.RegType.fillna("special regulation")])
    s = s[s.StockCode.fillna("").ne("NS") & s.StockCode.fillna("").ne("MD")]
    odd = ~s.StockCode.fillna("").astype(str).str.strip().isin(WV_CODES)        # (a code it has not had before is no word of stocking)
    if odd.any():
        print("WVDNR's stocked trout streams: " + "; ".join(f"{n_}: code {c_!r}" for n_, c_ in zip(s.Name[odd], s.StockCode[odd])) + ": NOT KNOWN to be stocked, not taken as stocked")
        s = s[~odd]
    if not len(s):
        return [], wa
    how = [WV_CODES.get(str(c).strip(), "") for c in s.StockCode]
    reg = s.RegType.fillna("").astype(str).str.strip()
    lab = ["WVDNR stocked trout stream" + (f", stocked {h}" if h else "")
           + (f", {r_.lower()}" if r_ and r_ != "General" else "") + (f": {e}" if isinstance(e, str) and e.strip() else "")
           for h, r_, e in zip(how, reg, s.StockExtent)]
    dh_ = reg.str.contains("Delayed", case=False).values
    # (each section under its creek's own name: "Shavers Fork of Cheat River" marked no reach of Shavers Fork)
    own = pd.Series([_own_name(g_, n_)[0] or n_ for g_, n_ in zip(s.geometry, s.Name.fillna("").astype(str).str.strip())], index=s.index, dtype=object)
    _stocked(s, own, np.where(dh_, "WV:DH", "WV"), [l_ + " (WVDNR)" for l_ in lab], dh=dh_)
    # the regulation waters it stocks (catch-and-release, fly-fishing only, delayed harvest, children and Class Q):
    # designated trout water, as other states' special-regulation streams are (2026-12-10)
    rg = s[reg.ne("") & reg.ne("General") & ~reg.str.contains("Maryland", case=False)]
    # (fly fishing only: no trout record on its reaches, 2026-12-10: a class)
    fly = rg.RegType.fillna("").str.contains("fly", case=False).values
    if (~fly).any():
        wa.append(_waters(rg[~fly], rg.Name[~fly], [f"Trout water, {str(r_).lower()} (WVDNR)" for r_ in rg.RegType[~fly]]))
    _class_waters(rg[fly], rg.Name[fly], [f"Trout water, {str(r_).lower()} (WVDNR)" for r_ in rg.RegType[fly]])
    # WVDEP's designated trout use (Category B2 trout waters, 47CSR2): the whole stream, or part of it (its extent)
    b2 = _try("wv_b2_trout", WV_B2, fields="wv_strname,trout_e_p,trout_rch")
    if len(b2):
        wa.append(_waters(b2, b2.wv_strname.fillna("").str.title(),
                          ["Trout water, designated use B2 (WVDEP)" + (f": {str(x).strip().lower()}" if isinstance(x, str) and x.strip() else "")
                           for x in b2.trout_rch]))
    _lists.extend(dict(state="WV", source="WVDNR's stocked trout streams", year=THIS_YEAR, water=o_,
                       where=str(n_).strip() + (f": {e_}" if e_ else ""), species="trout", geometry=g_) for o_, n_, e_, g_ in zip(own, s.Name, s.StockExtent, s.geometry))
    ev = [_ev(s, "WVDNR stocking", own, THIS_YEAR, True, lab)]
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
    # (not the sheet's own notes: "No waters stocked today.", "TROUT STOCKINGS", "This concludes the catfish stocking")
    t = t[t["date"].notna() & ~t["where"].str.contains(
        r"(?i)^(?:channel\s+)?(?:catfish|trout)\s+stockings?\W*$|\bno\s+(?:waters|stockings?)\b|\bconcludes?\b")]
    a_, whole = _statewide("wv_stocked_all", WV_STOCKED, s, fields="Name,StockCode,StockExtent,County_1,County_2,County_3")
    a_ = a_[a_.StockCode.fillna("").astype(str).str.strip().isin(WV_CODES)]
    wv_ = _state_counties("WV")
    def place(where):
        """The counties a water's brackets name ("Laurel Fork (Wyoming)", "Elk River (Randolph, Webster)"): that county's stream,
        not a same-named one of another county; its county is the list's, outside the map or not."""
        for m in re.findall(r"\((.*?)\)", where):
            cs = [re.sub(r"(?i)\s+(?:county|counties)$", "", x).strip() for x in re.split(r",|/|&|\band\b", m)]
            if cs and all(c.lower() in wv_ for c in cs):
                return [c.title() for c in cs]
        return []
    pc = {w_: place(w_) for w_ in t["where"].unique()}
    t = t.assign(water=t["where"].str.replace(r"\s*\(.*?(?:\)|$)", "", regex=True).str.strip(), geometry=None,
                 county=[pc[w_] for w_ in t["where"]], towns=[[]] * len(t), species="", number=np.nan)
    return ev + _dated(t, "54", "WV", "WVDNR's daily stocking list (per water)", "WVDNR", "WVDNR stocking",
                       sections=_sections(a_, a_.Name, a_.StockExtent, whole=whole, county=[
                           [c for c in cs if isinstance(c, str) and c.strip()] for cs in a_[["County_1", "County_2", "County_3"]].values])), wa


# ---- Massachusetts, Rhode Island, Maryland, South Carolina (2026-12-03: parts of the NE CT, SE PA, western NC and
# north Georgia maps whose states were never read) ----
MA_STOCK = "https://services1.arcgis.com/7iJyYTjCtKsZS1LR/arcgis/rest/services/StockedFish_View/FeatureServer/0"
MA_CODES = {"RT": "rainbow trout", "BT": "brown trout", "BK": "brook trout", "TT": "tiger trout"}

# ---- Connecticut and Massachusetts: the rest of their stocking records (2026-12-10) ----
CT_FS = "https://services1.arcgis.com/FjPcSmEFuDYlIdKC/arcgis/rest/services"
CT_2019 = "https://portal.ct.gov/-/media/deep/fishing/fisheries_management/2019-fish-stocking-report-final-04092020.pdf"
CT_MAPS = "https://portal.ct.gov/deep/fishing/general-information/trout-stocking-maps"
MA_FS = "https://services1.arcgis.com/7iJyYTjCtKsZS1LR/arcgis/rest/services"


def _accumulate(name, rows, key):
    """A feed that keeps only the current season (MassWildlife's stocked-fish view, say) kept for good: this run's rows
    merged into data/raw/_national/stock_archive/<name>.csv on `key`, and all the rows kept so far returned."""
    d = os.path.join(NATIONAL, "stock_archive")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name + ".csv")
    old = pd.read_csv(p, dtype=str) if os.path.exists(p) else pd.DataFrame()
    new = pd.DataFrame(rows).astype(str) if len(rows) else pd.DataFrame()
    allr = pd.concat([old, new], ignore_index=True).drop_duplicates(subset=key, keep="last") if len(new) else old
    if len(new):
        allr.to_csv(p + ".tmp", index=False)
        os.replace(p + ".tmp", p)
    return allr.fillna("").to_dict("records")


def _pdf_lines(url, key, what, days):
    """A PDF's text lines (layout mode, runs of spaces cut to ' | '), kept; [] where the file answers 404."""
    import io as io_, pypdf
    def get_():
        time.sleep(3)
        r = netfetch.request("GET", url, headers=UA, timeout=(20, 300))
        if r.status_code == 404:
            return {"lines": []}
        if r.status_code != 200:
            raise RuntimeError(f"{what}: HTTP {r.status_code}")
        def txt(pg):
            try:
                return pg.extract_text(extraction_mode="layout") or ""
            except Exception:                            # noqa: BLE001 (layout mode fails on some fonts: the plain text then)
                return pg.extract_text() or ""
        return {"lines": [re.sub(r"\s{2,}", " | ", x.strip()) for pg in pypdf.PdfReader(io_.BytesIO(r.content)).pages
                          for x in txt(pg).splitlines() if x.strip()]}
    return (_kept(key, get_, what, days) or {}).get("lines", [])


@_guarded
def _ct_more():
    """CT DEEP's other stocking records: the annual reports' whole text (2025, 2019: every table, lakes and ponds and the
    other species too), the stocking-site stops layer, the 2021 spring survey of stockings and the trout stocking maps' list."""
    for y, url, days in ((THIS_YEAR - 1, CT_REPORT, 30), (2019, CT_2019, 10 ** 6)):
        for l in _pdf_lines(url, f"ct-annual-text-{y}", f"CT DEEP's annual stocking report ({y})", days):
            _plans.append(dict(state="CT", source=f"CT DEEP annual stocking report {y}", year=y, water="", where=l[:300], program="text",
                               window="", flags="", species=""))
    for r in _arc_all(f"{CT_FS}/CT_Fisheries_Stocking_Sites/FeatureServer/0", fields="route_name,route_numb,stop_numb,active,wtrbdytype,Avg_Width,Notes"):
        _plans.append(dict(state="CT", source="CT DEEP fisheries stocking sites (stops)", year=THIS_YEAR, water=str(r.get("route_name") or ""),
                           where=f"stop {r.get('stop_numb')} of route {r.get('route_numb')}; {'active' if r.get('active') == 'Y' else 'inactive (' + str(r.get('active')) + ')'}",
                           program=str(r.get("wtrbdytype") or ""), window="", flags=str(r.get("Notes") or "")[:80], species=""))
    for r in _arc_all(f"{CT_FS}/survey123_2870c136e5d24d8599c4c33bdcb744cc/FeatureServer/0",
                      fields="datetime,name_of_waterbody_stocked,town_of_waterbody_stocked,was_waterbody_stocked_yn,what_was_stocked"):   # not the surveyor's name
        d = pd.to_datetime(r.get("datetime"), unit="ms", errors="coerce")
        if str(r.get("was_waterbody_stocked_yn")).lower().startswith("y"):
            _events.append(dict(state="CT", source="CT DEEP stocking survey (spring 2021)", water=str(r.get("name_of_waterbody_stocked") or "").replace("_", " ").strip(),
                                where=f"{r.get('town_of_waterbody_stocked')}", date=d.strftime("%Y-%m-%d") if pd.notna(d) else "2021",
                                species=str(r.get("what_was_stocked") or "").replace("_", " ").lower(), number=np.nan, status="actual"))
    def maps_():
        r = netfetch.request("GET", CT_MAPS, headers=UA, timeout=(20, 120))
        return {"lines": _page_lines(r.text) if r.status_code == 200 else []}
    for l in (_kept("ct-trout-maps-page", maps_, "CT DEEP's trout stocking maps page", 30) or {}).get("lines", []):
        _plans.append(dict(state="CT", source="CT DEEP trout stocking maps (list of mapped waters)", year=THIS_YEAR, water="", where=l[:600],
                           program="text", window="", flags="", species=""))


@_guarded
def _ma_more():
    """MassWildlife's other records: the trout-stocked waterbodies (566 polygons / 622 centroids: name, town, season,
    district), the joined view (planned or not, first stocking date this season), hatchery and headquarters sites, and
    the stocked-fish view kept season after season (it holds only the current one)."""
    seen = set()
    for r in _arc_all(f"{MA_FS}/Trout_Stocking_Waterbodies_ALL/FeatureServer/1"):
        k = (r.get("mdfw_name"), r.get("TOWN"))
        if k in seen:
            continue
        seen.add(k)
        _plans.append(dict(state="MA", source="MassWildlife trout stocking waterbodies", year=THIS_YEAR, water=str(r.get("mdfw_name") or "").strip(),
                           where=f"{str(r.get('TOWN') or '').title()}; {str(r.get('DISTRICT') or '').title()} district", program=f"stocked {str(r.get('Season') or '').lower()}",
                           window=str(r.get("Season") or ""), flags=f"SARIS {r.get('saris_pal') or ''}", species="trout"))
    for r in _arc_all(f"{MA_FS}/Stocking_Waterbodies_(Joined_View)/FeatureServer/1"):
        d = pd.to_datetime(r.get("Stocked_Date_min"), unit="ms", errors="coerce")
        if r.get("Planned") == "Y" and pd.notna(d):
            _events.append(dict(state="MA", source="MassWildlife stocking waterbodies (joined view)", water=str(r.get("Waterbody") or ""),
                                where=str(r.get("Water_Town_Label") or ""), date=d.strftime("%Y-%m-%d"), species="trout", number=np.nan,
                                status="planned" if d.date() >= dt.date.today() else "actual"))
    for r in _arc_all(f"{MA_FS}/DFW_Installations/FeatureServer/0"):
        _plans.append(dict(state="MA", source="MassWildlife installations", year=THIS_YEAR, water=str(r.get("SITE_NAME") or "").title(), where=str(r.get("District") or ""),
                           program=str(r.get("F_TYPE") or ""), window="", flags="", species=""))
    rows = _accumulate("ma_stockedfish", _arc_all(f"{MA_FS}/StockedFish_View/FeatureServer/0", fields="Waterbody,Town,Species,Stocked_Date,Water_Town_Code"),
                       ["Water_Town_Code", "Species", "Stocked_Date"])
    for r in rows:
        d = pd.to_datetime(pd.to_numeric(r.get("Stocked_Date"), errors="coerce"), unit="ms", errors="coerce")
        if pd.notna(d):
            _events.append(dict(state="MA", source="MassWildlife stocked fish (kept season after season)", water=str(r.get("Waterbody") or ""),
                                where=str(r.get("Town") or ""), date=d.strftime("%Y-%m-%d"), species=MA_CODES.get(str(r.get("Species")), str(r.get("Species"))),
                                number=np.nan, status="actual"))



# ---- New Jersey, Delaware (and Rhode Island): the rest of their stocking records (2026-12-10) ----
NJ_FS = "https://services1.arcgis.com/QWdNfRs7lkPq4g4Q/arcgis/rest/services"
NJ_EREG = "https://www.eregulations.com/newjersey/fishing/freshwater/stocking-programs"
DE_NEWS = "https://news.delaware.gov/wp-json/wp/v2/posts"
DE_LICENSES = "https://data.delaware.gov/resource/5bd6-z97c.json"
RI_OUTDOOR = "https://risegis.ri.gov/hosting/rest/services/RIDEM/Outdoor_Recreation_Map_v4/MapServer"
RI_PRESS = "https://www.ri.gov/press/view/43420"


@_guarded
def _nj_more():
    """NJ's stocked lakes: the schedule table (period, date, number of trout per lake id: 43 rows) joined to the lakes layer's
    names; and the eRegulations stocking-programs page (hatchery production by species and water, other species)."""
    names = {r.get("LAKE_ID"): r.get("WATERBODY") for r in _arc_all(f"{NJ_FS}/Trout_Stocked_Lakes_in_New_Jersey/FeatureServer/49", fields="LAKE_ID,WATERBODY,CLOSURES,ACRES")}
    for r in _arc_all(f"{NJ_FS}/Trout_Stocked_Lakes_in_New_Jersey/FeatureServer/52"):
        d = pd.to_datetime(r.get("DATES"), format="%m/%d/%Y", errors="coerce")
        if pd.notna(d):
            _events.append(dict(state="NJ", source="NJ DEP trout stocking schedule, lakes, ponds and reservoirs", water=str(names.get(r.get("LAKE_ID")) or f"lake {r.get('LAKE_ID')}"),
                                where=str(r.get("PERIOD") or "").title(), date=d.strftime("%Y-%m-%d"), species="trout",
                                number=float(r["NUM_TROUT"]) if r.get("NUM_TROUT") is not None else np.nan,
                                status="planned" if d.date() >= dt.date.today() else "actual"))
    def get_():
        r = netfetch.request("GET", NJ_EREG, headers={**UA, "Accept": "*/*"}, timeout=(20, 120))
        if r.status_code != 200:
            raise RuntimeError(f"NJ eRegulations: HTTP {r.status_code}")
        page = r.content.decode("utf-8", "replace")
        x = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S))))
        i = x.find("Hatchery-Supported Fisheries")
        blocks = re.split(r"(?=\b(?:Muskellunge|Northern Pike|Smallmouth Bass|Walleye|Hybrid Striped Bass|Landlocked Salmon|Channel Catfish|Largemouth Bass|Striped Bass|Trout)\b[^:()]{0,40}:)", x[i:i + 9000]) if i >= 0 else []
        return {"blocks": [b.strip() for b in blocks if b.strip()], "lines": _page_lines(page)}
    d = _kept("nj-eregs-stocking", get_, "NJ's eRegulations stocking page", 30) or {}
    for b in d.get("blocks", []):
        _plans.append(dict(state="NJ", source="NJ eRegulations: hatchery-supported fisheries (by species)", year=THIS_YEAR, water="", where=b[:600], program="species block",
                           window="", flags="", species=b.split(":")[0][:40]))
    for l in d.get("lines", []):
        _plans.append(dict(state="NJ", source="NJ eRegulations stocking page", year=THIS_YEAR, water="", where=l[:300], program="text", window="", flags="", species=""))


@_guarded
def _de_more():
    """Delaware: the licence and trout stamp counts by year (data.delaware.gov) and the state's news posts about trout
    stocking (WordPress API: opening days, weekly White Clay Creek stockings, schedule changes)."""
    def lic_():
        r = netfetch.request("GET", DE_LICENSES, params={"$limit": 5000}, headers={**UA, "Accept": "*/*"}, timeout=(20, 120))
        if r.status_code != 200:
            raise RuntimeError(f"Delaware licence counts: HTTP {r.status_code}")
        return {"rows": r.json()}
    for r in (_kept("de-licenses", lic_, "Delaware's licence and trout stamp counts", 30) or {}).get("rows", []):
        _plans.append(dict(state="DE", source="Delaware fishing licences and trout stamps (data.delaware.gov)", year=int(r.get("year", THIS_YEAR) or THIS_YEAR), water="",
                           where=", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in r.items() if k != "year"), program="licence counts (not per water)", window="", flags="", species=""))
    def posts_():
        out = []
        for page in (1, 2, 3):
            time.sleep(3)
            r = netfetch.request("GET", DE_NEWS, params={"search": "trout", "per_page": 100, "page": page, "_fields": "date,title,link,content"}, headers={**UA, "Accept": "*/*"}, timeout=(20, 120))
            if r.status_code != 200:
                break
            part = r.json()
            out += [dict(date=p["date"][:10], title=html.unescape(p["title"]["rendered"]), link=p["link"],
                         text=re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", p["content"]["rendered"])))[:900]) for p in part]
            if len(part) < 100:
                break
        return {"posts": out}
    for p in (_kept("de-news-trout", posts_, "Delaware's news posts about trout", 14) or {}).get("posts", []):
        if re.search(r"stock|trout season|trout", p["title"], re.I):
            _plans.append(dict(state="DE", source="news.delaware.gov (DNREC) trout posts", year=int(p["date"][:4]), water="", where=f"{p['date']} {p['title']}: {p['text']}"[:600],
                               program="dated release", window=p["date"], flags="", species="trout"))


@_guarded
def _ri_more():
    """RIDEM's outdoor recreation map's trout layers (2020 stocking points, stocked river segments) and its press release
    (dated stocking announcements); the RIGIS host often resets connections, so these are tried each run and kept."""
    def get_():
        r = netfetch.request("GET", RI_PRESS, headers={**UA, "Accept": "*/*"}, timeout=(20, 120))
        return {"lines": _page_lines(r.text) if r.status_code == 200 else []}
    for l in (_kept("ri-press-43420", get_, "RI's trout stocking press release", 30) or {}).get("lines", []):
        _plans.append(dict(state="RI", source="RI.gov press release (trout stocking)", year=THIS_YEAR, water="", where=l[:300], program="text", window="", flags="", species=""))
    try:
        for L, src, what in ((3, "RIDEM Outdoor Recreation Map: trout stocking points (2020)", "location"), (4, "RIDEM Outdoor Recreation Map: stocked river segments", "river")):
            for r in _arc_all(f"{RI_OUTDOOR}/{L}"):
                _plans.append(dict(state="RI", source=src, year=2020 if L == 3 else THIS_YEAR,
                                   water=str(r.get("Location") or r.get("NAME") or ""), where=", ".join(str(r.get(k)) for k in ("WBID", "WBDesc", "STK20") if r.get(k) not in (None, "")),
                                   program="stocked", window="", flags="", species="trout"))
    except netfetch.NetworkDown:
        raise
    except Exception as e:                       # noqa: BLE001 (RIGIS resets connections at times: tried again next run)
        print(f"NOTE: RIDEM's outdoor recreation map layers not read ({type(e).__name__}: {str(e)[:80]})")


def _ma():
    _west("MA")
    _ma_more()          # MassWildlife's waterbodies, joined view, installations and the kept stocked-fish view
    """MassWildlife's trout stocking report (the table behind mass.gov/trout: water and town, species, date stocked;
    the season's stockings), each water on NHD's lines of its name in its town."""
    try:
        rows = _arc_all(MA_STOCK, fields="Waterbody,Town,Species,Stocked_Date")      # its last whole read is kept
    except netfetch.NetworkDown:
        raise
    except (RuntimeError, requests.RequestException, ValueError) as e:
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
    c = _try("ma_cfr", MA_CFR, fields="STREAMNAME")
    return [_waters(c, c.STREAMNAME, "Coldwater fisheries resource: wild coldwater fish reproduce (MassWildlife)")] if len(c) else []


RI_WATERS = "https://risegis.ri.gov/hosting/rest/services/RIDEM/surface_water/FeatureServer/0"
# RIGIS's own copy of the same layer (RIDEM, "Rivers and Streams 24K", with the same Trout field) on ArcGIS Online: read
# when risegis.ri.gov doesn't answer (it was down 2026-12-18 to 12-21 and ne_ct could not be built). Same 227 Trout = Yes lines.
RI_WATERS_AGOL = "https://services2.arcgis.com/S8zZg9pg23JUEexQ/arcgis/rest/services/HYDRO_Rivers_and_Streams_24K/FeatureServer/0"
def _ri_names():
    """The rivers and brooks on RIDEM's list of trout-stocked waters (its page's table, kept in _plans); None where it wasn't read."""
    import stocklists
    g = pd.DataFrame([p_ for p_ in _plans if p_["state"] == "RI" and "designated trout waters page" in p_["source"]])
    n = {r["water"] for r in stocklists.ri_page(g.reindex(columns=stocklists.KEPT)) if not _is_lake(r["water"])} if len(g) else set()
    return n or None


def _ri():
    """RIDEM's rivers layer marks the trout-stocked ones (Trout = Yes): its stocked list (no dates; RIDEM's stocking
    pages refuse automated reading). The state's server first, RIGIS's copy on ArcGIS Online when it doesn't answer."""
    _west("RI")
    _ri_more()          # RIDEM's outdoor recreation map layers and press release
    try:
        s = fetch("ri_trout_rivers", RI_WATERS, where="Trout = 'Yes'", fields="NAME")
    except netfetch.HostDown as e:      # risegis alone not answering (the network does): its copy
        print(f"NOTE: trout source ri_trout_rivers: risegis.ri.gov did not answer ({str(e)[:80]}); reading RIGIS's copy on ArcGIS Online")
        s = fetch("ri_trout_rivers_agol", RI_WATERS_AGOL, where="Trout = 'Yes'", fields="NAME")
    except netfetch.NetworkDown:
        raise
    except (RuntimeError, requests.RequestException, KeyError, ValueError) as e:
        print(f"NOTE: trout source ri_trout_rivers: risegis.ri.gov did not answer ({str(e)[:80]}); reading RIGIS's copy on ArcGIS Online")
        s = fetch("ri_trout_rivers_agol", RI_WATERS_AGOL, where="Trout = 'Yes'", fields="NAME")
    if not len(s):
        return [], []
    # RIDEM's flag is on 22 mi of side streams with no name of their own too, and on brooks its list of the waters it stocks
    # does not have (2026-12-29): trout water, and stocked only where the list names it
    names = _ri_names()
    on = pd.Series([names is None and waternames.side_stream(n_) is None or any((f_ := waternames.fit(x, n_)) is not None and f_[0] <= 2 for x in names or ()) for n_ in s.NAME.fillna("")], index=s.index)
    off, s = s[~on], s[on]
    wa = [_waters(off, off.NAME, "Trout water, not on the list of those it stocks (RIDEM)")] if len(off) else []
    if not len(s):
        return [], wa
    _stocked(s, s.NAME, "RI", "a RIDEM trout-stocked river (RIDEM)")
    _lists.extend(dict(state="RI", source="RIDEM's trout-stocked rivers", year=THIS_YEAR, water=str(n_).strip(),
                       where=str(n_), species="trout", geometry=g_) for n_, g_ in zip(s.NAME, s.geometry))
    return [_ev(s, "RIDEM stocking", s.NAME, THIS_YEAR, True, "stocked with trout (RIDEM)")], wa


# ---- Maryland: the rest of DNR's stocking records (2026-12-10) ----
MD_SCHEDULE = "https://dnr.maryland.gov/fisheries/Documents/MD_DNR-2026MonthlyStockingSchedule.pdf"
MD_SUMMARY = "https://dnr.maryland.gov/fisheries/Documents/2026SpringTrout_put-and-take_summary.pdf"
MD_PAGE = "http://dnr.maryland.gov/fisheries/Pages/trout/stocking.aspx"
MD_GEO = "https://dnr.geodata.md.gov/dnrdata/rest/services/Fisheries"
MD_COUNTIES = ("Allegany", "Anne Arundel", "Baltimore", "Calvert", "Caroline", "Carroll", "Cecil", "Charles", "Dorchester", "Frederick", "Garrett",
               "Harford", "Howard", "Kent", "Montgomery", "Prince George's", "Queen Anne's", "St. Mary's", "Somerset", "Talbot", "Washington",
               "Wicomico", "Worcester")
MD_SPP = {"RB": "rainbow trout", "G": "golden rainbow trout", "BN": "brown trout"}


@_guarded
def _md_more():
    """Maryland DNR's other records: the spring monthly schedule PDF (per county, water, closure code, numbers by month and the
    season total), its spring put-and-take summary PDF, the stocking page's allocation list (water, number, species, county),
    the trout stocking activities layers (latest stocking per location, 2021-), the hatcheries layer, and the stocking bulletins
    collected from the Internet Archive's copies of DNR's GovDelivery pages (data/seed/md/trout_bulletins.csv)."""
    import io as io_, pypdf
    def sched_():
        time.sleep(3)
        r = netfetch.request("GET", MD_SCHEDULE, headers={**UA, "Accept": "*/*"}, timeout=(20, 180))
        if r.status_code != 200:
            raise RuntimeError(f"Maryland's monthly schedule: HTTP {r.status_code}")
        out, county = [], ""
        for pg in pypdf.PdfReader(io_.BytesIO(r.content)).pages:
            for l in (pg.extract_text(extraction_mode="layout") or "").splitlines():
                c = [x.strip() for x in re.split(r"\s{2,}", l.strip()) if x.strip()]
                m = re.match(r"^(.+?) County$", c[0]) if c else None
                if m:
                    county = m.group(1)
                    continue
                if county and len(c) >= 3 and re.fullmatch(r"\d+|[^|]{1,40}", c[1]) and all(re.fullmatch(r"[\d,]+", x) for x in c[2:]):
                    out.append(dict(county=county, water=c[0], closure=c[1], nums=[int(x.replace(",", "")) for x in c[2:]]))
        return {"rows": out}
    for r in (_kept("md-schedule-2026", sched_, "Maryland's monthly trout stocking schedule (2026)", 14) or {}).get("rows", []):
        _events.append(dict(state="MD", source="MD DNR spring monthly stocking schedule", water=r["water"], where=f"{r['county']} County; closure/regulation {r['closure']}; by month {r['nums'][:-1]}",
                            date=str(THIS_YEAR), species="trout", number=float(r["nums"][-1]), status="planned"))
    for l in _pdf_lines(MD_SUMMARY, "md-summary-2026-pdf", "Maryland's spring put-and-take summary PDF", 30):
        _plans.append(dict(state="MD", source="MD DNR spring put-and-take summary PDF", year=THIS_YEAR, water="", where=l[:300], program="text", window="", flags="", species=""))
    def page_():
        r = netfetch.request("GET", MD_PAGE, headers={**UA, "Accept": "*/*"}, timeout=(20, 120))
        if r.status_code != 200:
            raise RuntimeError(f"Maryland's trout stocking page: HTTP {r.status_code}")
        x = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>|<style.*?</style>", "", r.content.decode("utf-8", "replace"), flags=re.S))))
        i = x.find("Location Number/Species County")
        cty = "|".join(re.escape(c) for c in MD_COUNTIES)
        return {"rows": [list(m.groups()) for m in re.finditer(rf"([A-Z][\w .'\-,()&]+?) ([\d,]+) ((?:RB|G|BN)(?:/(?:RB|G|BN))*) ({cty})(?= |$)", x[i:i + 12000])] if i >= 0 else []}
    for w, n, sp, c in (_kept("md-stocking-page", page_, "Maryland's trout stocking page", 14) or {}).get("rows", []):
        _events.append(dict(state="MD", source="MD DNR trout stocking page (waters and numbers, no dates)", water=re.sub(r"^(?:Location Number/Species County|Species County)\s+", "", w.strip()), where=f"{c} County", date=str(THIS_YEAR),
                            species=", ".join(MD_SPP.get(s, s) for s in sp.split("/")), number=pd.to_numeric(n.replace(",", ""), errors="coerce"), status="planned"))
    for L, what in ((0, "points"), (1, "lines")):
        for r in _arc_all(f"{MD_GEO}/TroutStockingActivities/MapServer/{L}"):
            d = pd.to_datetime(r.get("ActivityDate"), unit="ms", errors="coerce")
            _events.append(dict(state="MD", source=f"MD DNR trout stocking activities ({what}: latest per location)", water=str(r.get("LOCATION") or ""), where="",
                                date=d.strftime("%Y-%m-%d") if pd.notna(d) else "", species=str(r.get("Species") or "").lower(),
                                number=float(r["NumOfFish"]) if r.get("NumOfFish") is not None else np.nan, status="actual"))
    for r in _arc_all(f"{MD_GEO}/FishHatcheries/MapServer/0"):
        _plans.append(dict(state="MD", source="MD DNR fish hatcheries", year=THIS_YEAR, water=str(r.get("Facility") or ""), where=str(r.get("Owner") or ""), program="hatchery",
                           window="", flags="", species=""))
    f = os.path.join(os.path.normpath(os.path.join(NATIONAL, "..", "..", "seed", "md")), "trout_bulletins.csv")
    if os.path.exists(f):
        for b in pd.read_csv(f, dtype=str).fillna("").itertuples():
            d = pd.to_datetime(b.date, format="%m/%d/%Y", errors="coerce")
            _plans.append(dict(state="MD", source="MD DNR GovDelivery stocking bulletin", year=int(d.year) if pd.notna(d) else THIS_YEAR, water="", where=f"{b.title}: {b.text}"[:700],
                               program="dated bulletin", window=b.date, flags="", species="trout"))
            county = ""
            body = b.text.split("trout.", 1)[-1] if "trout." in b.text else b.text
            for seg in re.split(rf"\b({'|'.join(re.escape(c) for c in MD_COUNTIES)}) County\b", body)[1:]:
                if seg in MD_COUNTIES:
                    county = seg
                    continue
                for w, sp in re.findall(r"([A-Z][^:]{2,90}?): ((?:(?:brown|golden|rainbow|and)\b[, ]*)+)", seg):
                    _events.append(dict(state="MD", source="MD DNR stocking bulletins (Internet Archive copies and live)", water=re.sub(r"\s*\(.*?\)", "", w).strip(),
                                        where=f"{county} County; {w.strip()}", date=d.strftime("%Y-%m-%d") if pd.notna(d) else "", species=re.sub(r"\s+", " ", sp).strip(" ,") + " trout",
                                        number=np.nan, status="actual"))



MD_API = "https://webapps02.dnr.state.md.us/DNRTroutStockingAPI/api/RecentStockings"
MD_LINES = "https://dnr.geodata.md.gov/dnrdata/rest/services/Fisheries/TroutStockingActivities/MapServer/1"
def _md():
    """Maryland DNR's trout stockings (its stocking API: each stocking this year with the date, number and species), on
    DNR's own line of the stocked location (by its location ID), else NHD's lines of the water in its county."""
    _west("MD")
    _md_more()          # MD DNR's schedule PDF, page, activities layers, hatcheries and bulletins: read by _settle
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
    ln = _try("md_trout_lines", MD_LINES, fields="FKintLocationID,LOCATION")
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
    u = _try("md_use_trout", MD_USE, where="Des_Use IN ('III', 'III-P', 'IV', 'IV-P')", fields="Stream_Name,Des_Use")
    if len(u):
        nat = u.Des_Use.fillna("").str.startswith("III").values
        wa.append(_waters(u[nat], u.Stream_Name[nat], "Natural trout water, Use III (MDE)"))
        _class_waters(u[~nat], u.Stream_Name[~nat], "Recreational trout water (stocked or holdover), Use IV (MDE)")
    w = _try("md_trout_sheds", MD_SHEDS, fields="Brook_Trou,Wild_Brown,Wild_Rainb")
    if len(w):
        y = lambda c: w[c].fillna("").astype(str).str.strip().str.upper().eq("Y")
        sp = [", ".join(n for n, v in (("brook", b), ("brown", r_), ("rainbow", rb)) if v) for b, r_, rb in
              zip(y("Brook_Trou"), y("Wild_Brown"), y("Wild_Rainb"))]
        k = np.array([bool(x) for x in sp])
        if k.any():
            wa.append(_waters(w[k], "Maryland DNR wild trout watershed",
                              [f"Wild trout watershed ({x} trout) (MD DNR)" for x, kk in zip(sp, k) if kk],
                              brook=y("Brook_Trou")[k].values))
    f = _try("md_trout_fma", MD_FMA, fields="LOCATION,TYPE")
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
    _west("NJ")
    _nj_more()          # NJ's lakes schedule and eRegulations stocking page
    wa = []
    r = _try("nj_reg_streams", f"{NJ_FW}/Freshwater_Fishing_Regulation_Streams/FeatureServer/9",
              where="CLASS LIKE 'Wild Trout%' OR CLASS = 'Trout Conservation Area' OR CLASS = 'Catch and Release Area'",
              fields="STREAM,GNIS_NAME,CLASS")
    if len(r):
        wa.append(_waters(r, r.GNIS_NAME.fillna(r.STREAM), [f"{c} (NJ Fish & Wildlife)" for c in r.CLASS],
                          brook=r.CLASS.fillna("").str.contains("Brook").values))
    q = _try("nj_swqs_trout", NJ_SWQS, where="CATEGORY LIKE '%-TP%' OR CATEGORY LIKE '%-TM%'", fields="NAMECK,CATEGORY")
    if len(q):
        tp = q.CATEGORY.fillna("").str.contains("-TP")
        wa.append(_waters(q, q.NAMECK, np.where(tp, "Trout production water: trout spawn or nurse here (NJDEP class)",
                                                "Trout maintenance water: supports trout all year (NJDEP class)")))
    s_ = _try("nj_stocked", f"{NJ_FW}/Trout_Stocked_Streams_in_New_Jersey/FeatureServer/51", fields="NAME,GNIS_NAME,STREAM_ID")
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
    _west("MT")
    y0 = THIS_YEAR - STOCK_YEARS + 1
    p = _try(f"mt_plants_{y0}", MT_PLANTS, where=f"PLANTDATE >= DATE '{y0}-01-01'",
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
    _west("CO")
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
    _west("UT")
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
    _west("NV")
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
    _west("NM")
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
    _west("AZ")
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
    _west("NH")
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
def _user_kml(key, name):
    """A Google My Map the user saved as KML (www.google.com refuses Claude's agents: never fetched). Inside
    netfetch.last_good, the error leaves the copy kept on disk in use."""
    import surveyfiles
    f = surveyfiles.user_file(key, name.lower())
    if not f:
        raise FileNotFoundError(f"{name}: a file for the user to download into {surveyfiles.INBOX}/*/{key}/")
    with open(f, encoding="utf-8") as fh:
        return fh.read()


def _ky():
    """KDFWR's fish stocking maps (a public Google My Maps a year: each stocking site with the year's number of each
    species, every species; its dated monthly trout pages refuse automated reading), the newest years: trout sites
    are stocked water with the year's counts (a site's count over the reaches its water's sites are read on)."""
    _west("KY")
    import xml.etree.ElementTree as ET
    rows = []
    for y, mid in sorted(KY_MAPS.items()):
        if y <= THIS_YEAR - STOCK_YEARS:
            continue
        key = f"ky-stocking-{y}"
        try:
            d = netfetch.fresh_copy(key, 30) or netfetch.last_good(
                key, lambda mid=mid: {"kml": _user_kml("ky_stocking", f"{mid}.kml")}, f"KDFWR's stocking map ({y})")
        except netfetch.NetworkDown:
            raise
        except (requests.RequestException, ValueError, OSError) as e:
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


# ---- the states' own trout and cold-water designations (2026-12-10, the inventory's gaps #6 and #16) ----
# A class that names wild or self-sustaining trout is designated trout water (a designation: the trout factor reads it);
# a class for stocked trout only, or a cold-water habitat class that names no trout, is a "Water class" line no score
# reads (_class_waters).
GA_USES = ("https://services1.arcgis.com/p0dLjwtOaJHU8zq2/arcgis/rest/services/"
           "GA_Uses_NHD_Streams_Beaches_2019TR_08312022/FeatureServer/0")
def _ga_uses():
    """GA EPD's designated uses on NHD lines: primary trout streams (supporting self-sustaining trout: designated trout
    water) and secondary trout streams (stocked trout with little or no reproduction: a class)."""
    u = _try("ga_epd_trout_uses", GA_USES, where="Uses_1 LIKE '%Trout%'", fields="GNIS_Name,Uses_1")
    if not len(u):
        return [], []
    pri = u.Uses_1.fillna("").str.contains("Primary Trout").values
    _class_waters(u[~pri], u.GNIS_Name.fillna("")[~pri], "Secondary trout stream: stocked trout, little or no reproduction (GA EPD)")
    return [], [_waters(u[pri], u.GNIS_Name.fillna("")[pri], "Primary trout stream: self-sustaining trout (GA EPD)")] if pri.any() else []


VA_DEQ_TROUT = "https://apps.deq.virginia.gov/arcgis/rest/services/public/EDMA/MapServer/182"
def _va_deq():
    """VA DEQ's water quality standards trout waters: Class VI natural trout waters (designated trout water) and Class V
    stockable trout waters (a class); Exceptional State Waters (Tier III) say so."""
    v = _try("va_deq_trout", VA_DEQ_TROUT, fields="GNIS_NAME,WATER_NAME,CLASS,TIER_III,SECTION_DESCRIPTION")
    if not len(v):
        return [], []
    nm = v.GNIS_NAME.where(v.GNIS_NAME.fillna("").str.strip().ne(""), v.WATER_NAME).fillna("")
    t3 = v.TIER_III.fillna("").astype(str).str.strip().str.lower().isin(["yes", "y", "1", "true"])
    six = v.CLASS.fillna("").astype(str).str.strip().eq("VI").values
    lab = lambda k: [(k + ("; Exceptional State Water (Tier III)" if t_ else "") + " (VA DEQ)") for t_ in t3]
    _class_waters(v[~six], nm[~six], [x for x, k in zip(lab("Stockable trout water, class V"), six) if not k],
                  text=v.SECTION_DESCRIPTION[~six] if "SECTION_DESCRIPTION" in v else None)
    # a creek with a section of its own in class V is none of the "all named and unnamed tributaries" of a class VI section
    # (Dodd Creek, of the West Fork Little River's)
    if (~six).any():
        _listed.append(gpd.GeoDataFrame({"list": "Natural trout water, class VI", "Name": nm[~six].values}, geometry=v[~six].buffer(25).values, crs=CRS))
    return [], [_waters(v[six], nm[six], [x for x, k in zip(lab("Natural trout water, class VI"), six) if k],
                        text=v.SECTION_DESCRIPTION[six] if "SECTION_DESCRIPTION" in v else None)] if six.any() else []


NC_TR = "https://services2.arcgis.com/kCu40SDxsCGcuUWO/arcgis/rest/services/Classification_Tr/FeatureServer/0"
NC_CLASSES = ("https://services2.arcgis.com/kCu40SDxsCGcuUWO/arcgis/rest/services/"
              "NC_WATERS_100K_PLUS_20220804_gdb/FeatureServer/1")
def _nc_tr():
    """NC DEQ's Trout Waters supplemental classification (Tr: waters for natural trout propagation and the survival of
    stocked trout): designated trout water."""
    t = _try("nc_deq_tr", NC_TR, fields="BIMS_Name,BIMS_Descr")
    # the schedule's other creeks: a side creek "not listed" there has the class of the one it flows into (data/class_scope.csv), one
    # listed without Tr does not
    o = _try("nc_deq_schedule", NC_CLASSES, where="BIMS_CLASS IS NOT NULL AND BIMS_CLASS NOT LIKE '%Tr%'", fields="AU_Name,BIMS_CLASS")
    if len(o):
        _listed.append(gpd.GeoDataFrame({"list": "class Tr (NC DEQ)", "Name": o.AU_Name.fillna("").values}, geometry=o.buffer(25).values, crs=CRS))
    return [], [_waters(t, t.BIMS_Name.fillna(""), "Trout waters, class Tr (NC DEQ)")] if len(t) else []


OR_DEQ = "https://services.arcgis.com/uUvqNMGPm7axC2dD/arcgis/rest/services/Oregon_WQ_Standards/FeatureServer/0"
def _or_deq():
    """Oregon DEQ's fish use designations: bull trout spawning and juvenile rearing, and redband or Lahontan cutthroat
    trout (classes, after the check against the maps' trout records). Its core cold water and salmon-and-trout rearing uses cover most of the map's
    streams (90,771 reaches in the or_cascades box) and are left out (ODFW's own distribution is read)."""
    o = _try("or_deq_fish_use", OR_DEQ, where="Temperature_Criteria LIKE '%Bull Trout%' OR Temperature_Criteria LIKE '%Redband%'",
              fields="GNIS_Name,Temperature_Criteria")
    if not len(o):
        return [], []
    lab = ["Bull trout spawning and juvenile rearing water (OR DEQ fish use)" if "Bull" in str(c) else
           "Redband or Lahontan cutthroat trout water (OR DEQ fish use)" for c in o.Temperature_Criteria]
    # trout found on 0.77 times as many of the bull trout reaches as on the existing designations (2026-12-10; redband and
    # Lahontan cutthroat waters are on no map, unmeasured): classes
    _class_waters(o, o.GNIS_Name.fillna(""), lab)
    return [], []


WDFW_RULES = "https://services.arcgis.com/rcya3vExsaVBGUDp/arcgis/rest/services/Trout_Rules_WDFW/FeatureServer"
def _wa_rules():
    """WDFW's trout rules (2025-26 pamphlet): its catch-and-release and selective gear waters (designated trout water,
    as other states' special-regulation streams are)."""
    wa = []
    for lyr, what in ((12, "catch and release"), (4, "selective gear rules")):
        r = _try(f"wdfw_trout_rules_{lyr}", f"{WDFW_RULES}/{lyr}", fields="Pamphlet_Name,description")
        if len(r):
            wa.append(_waters(r, r.Pamphlet_Name.fillna(""), f"Trout water, {what} (WDFW)"))
    return [], wa


CA_BP = "https://gispublic.waterboards.ca.gov/portalserver/rest/services/Hosted"
def _ca_uses():
    """California's Basin Plan beneficial uses: COLD (cold freshwater habitat) and SPWN (spawning, reproduction and
    early development): classes, which name no trout."""
    for key, svc, lab in (("ca_bp_cold", "Merged_BPMP_COLD", "Cold freshwater habitat, COLD (Basin Plan)"),
                          ("ca_bp_spwn", "Merged_BPMP_SPWN", "Spawning, reproduction and early development, SPWN (Basin Plan)")):
        c = fetch(key, f"{CA_BP}/{svc}/FeatureServer/0", fields="wb_name")
        if len(c):
            _class_waters(c, c.wb_name.fillna(""), lab)
    return [], []


WGFD_CLASS = "https://services6.arcgis.com/cWzdqIyxbijuhPLw/arcgis/rest/services/Stream_Classifications/FeatureServer/0"
WY_DEQ_USES = ("https://services6.arcgis.com/TtxLb6QYNGSSARuk/arcgis/rest/services/"
               "Designated_Uses_WY_DEQ_gdb/FeatureServer/2")
_WGFD_RIBBON = {"blue": "Blue Ribbon trout stream: 600 lb or more of trout a mile",
                "red": "Red Ribbon trout stream: 300-599 lb of trout a mile",
                "yellow": "Yellow Ribbon trout stream: 50-299 lb of trout a mile",
                "green": "Green Ribbon trout stream: 1-49 lb of trout a mile"}
def _wy_classes():
    """WGFD's stream classification (pounds of trout a mile from its surveys): the four ribbon colours are designated trout
    water; orange (cool or warm water game fish) and clear (no trout present) are classes. WY DEQ's cold-water aquatic
    life use names no trout: a class."""
    wa = []
    c = _try("wgfd_stream_class", WGFD_CLASS, fields="strWaterNa,strClass")
    if len(c):
        k = c.strClass.fillna("").str.strip().str.lower()
        rib = k.isin(list(_WGFD_RIBBON)).values
        if rib.any():
            wa.append(_waters(c[rib], c.strWaterNa.fillna("")[rib], [f"{_WGFD_RIBBON[x]} (WGFD)" for x in k[rib]]))
        o = k.eq("orange").values
        _class_waters(c[o], c.strWaterNa.fillna("")[o], "Cool or warm water game fish stream (WGFD stream class)")
        n = k.eq("clear").values
        _class_waters(c[n], c.strWaterNa.fillna("")[n], "No trout present (WGFD stream class)")
    u = _try("wy_deq_uses", WY_DEQ_USES, where="USE_AQUATIC_LIFE = 'Yes-Coldwater Aquatic Life'", fields="GNIS_Name")
    _class_waters(u, u.GNIS_Name.fillna("") if len(u) else [], "Cold-water aquatic life use (WY DEQ)")
    return [], wa


# ---- the inventory's remaining designation and species rows (2026-12-10) ----
EDNA = "https://apps.fs.usda.gov/fsgisx02/rest/services/rmrs"
EDNA_SERVICES = ("RMRSAWAE_Aquatic_eDNAtlas_East", "RMRSAWAE_Aquatic_eDNAtlas_01")
# a species' own words, small on the card; any other word of its name is a name and keeps its capital ("Atlantic salmon")
_EDNA_SMALL = {"trout", "salmon", "cutthroat", "brook", "brown", "rainbow", "bull", "lake", "golden", "pink", "chum", "coho",
               "sockeye", "coastal", "westslope", "grayling", "steelhead", "whitefish"}


def edna_layers(layers):
    """The location layers of one eDNAtlas service (its layer list) that test for a species the maps show: (code, the
    species' name, "v2" or "hr", the layer's id). Every species has its samples in up to two layers, those on NHDPlusV2
    lines ("(BRKT) NHDPlusV2 streamlines", most of them) and those only NHDPlusHR has a line for ("(BRKT) NHDPlusHR
    locations"), under a group that names it ("Brook Trout (BRKT)"); a species with one layer carries the name on the
    layer. The group's code counts where the two differ (a layer named BULL lies in the Olympic mudminnow's group). The
    Salmonidae marker names no species: left out; so are the service's two layers of every site, whose species columns
    miss samples the species' own layers have (2026-12-29: 1,319 brook trout finds of 1,588)."""
    by = {x["id"]: x for x in layers}
    def read(n):
        m = re.match(r"\s*(.*?)\s*\((\w+)\)", str(n or ""))
        return (m.group(1), m.group(2)) if m else ("", "")
    out = []
    for x in layers:
        kind = re.search(r"NHDPlus(V2|HR)\b", x["name"])
        if not kind or x.get("type", "Feature Layer") != "Feature Layer":
            continue
        name, code = read(x["name"])
        up = by.get(x.get("parentLayerId"))
        if up is not None and read(up["name"])[1]:
            name, code = read(up["name"])
        name = " ".join(w.lower() if w.lower() in _EDNA_SMALL else w for w in name.split("/")[0].split())
        if code and fishspecies.shown(name):
            out.append((code, name, kind.group(1).lower(), x["id"]))
    return out


_dna = []          # the DNA tests that did not find their species (dna_none())


def _edna():
    """The Forest Service's Aquatic eDNAtlas (RMRS): every water sample tested for a trout, char, salmon or grayling (edna_layers:
    both location layers of every species, in both services). A species' DNA found (its code 3) is a record of the
    species, its card line one a creek and year. Not found (code 2) speaks for that one species at that one place and
    says nothing of other trout: it is kept apart (dna_none(), a line on the card), never a trout record nor a survey
    that found no trout. The national service holds the eastern one's samples again: a sample (its ID tag) counts once a
    species. Its other codes (results pending) are not read. A sample taken in a lake or pond is the lake's."""
    parts = []
    for svc in EDNA_SERVICES:
        try:
            lyrs = netfetch.last_good(f"edna-layers-{svc}", lambda svc=svc: netfetch.get(
                f"{EDNA}/{svc}/MapServer", params=dict(f="json"), headers=UA, timeout=(20, 120)).json()["layers"],
                "the eDNAtlas's layer list")
        except netfetch.NetworkDown:
            raise
        except Exception as e:          # noqa: BLE001
            print(f"NOTE: eDNAtlas {svc} not read ({e})")
            continue
        for code, name, kind, i in edna_layers(lyrs):
            g = _try(f"edna_{svc[-4:].lower()}_{code.lower()}_{kind}", f"{EDNA}/{svc}/MapServer/{i}", where=f"{code} IN (2, 3)")
            g = g[pd.to_numeric(g[code], errors="coerce").isin([2, 3])] if len(g) else g
            if not len(g):
                continue
            def col(c):         # (the two kinds of layer have different columns)
                return (g[c] if c in g else pd.Series("", index=g.index)).fillna("").astype(str).str.strip()
            water = col("GNIS_NAME")
            for c in ("GNIS_NME_H", "FEAT_NAME"):
                water = water.where(water.ne(""), col(c))
            # ("Rock Camp Run tributary" is not Rock Camp Run: waternames.side_stream reads it as the unnamed stream it is)
            water = water.where(~water.str.contains(r"(?i)\bunnamed\b") | water.map(lambda w: waternames.side_stream(w) is not None), "")
            when = pd.to_datetime(pd.to_numeric(g.Date_Collected, errors="coerce"), unit="ms")
            at = g.geometry.representative_point()
            spot = at.x.round().astype(str) + " " + at.y.round().astype(str) + " " + when.astype(str)
            parts.append(gpd.GeoDataFrame(dict(
                species=name, tag=col("ID_Tag").where(col("ID_Tag").ne(""), spot), found=pd.to_numeric(g[code], errors="coerce").eq(3),
                water=water, year=when.dt.year, agency=col("Agency"),
                lake=col("FTYPE").eq("LakePond") | col("FEAT_TYPE").str.lower().isin(["waterbody", "pond", "lake"])),
                geometry=at, crs=CRS))
    if not parts:
        return [], []
    s = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=CRS)
    s = s.sort_values("found", ascending=False, kind="stable").drop_duplicates(["species", "tag"]).sort_index()
    _dna.append(s[~s.found & s.year.notna()].drop(columns=["found", "tag"]).assign(how="DNA test"))
    ev = []
    salmon = set(dict(troutspecies.GROUPS)["Salmon"])
    for name, g in s[s.found].groupby("species", sort=False):
        lab = [f"DNA test for {name}: found" + (f", {int(y)}" if pd.notna(y) else "") + " (USFS eDNAtlas" + (f"; {a}" if a else "") + ")"
               for y, a in zip(g.year, g.agency)]
        e = _ev(g, "USFS eDNAtlas", g.water, g.year, True, lab, lake=g.lake)
        (_sal_ev if troutspecies.named(name) <= salmon else ev).append(e)
    return ev, []


def dna_none():
    """The tests and surveys for one species that did not find it (_edna's code 2; _documents), and the counts by eye that
    saw no trout: species ("trout"), year, water, agency, how ("DNA test", "survey", "snorkel count"), geometry, one row a sample, streams only, in the area's CRS; possibly empty. For the card
    alone (dna_words): each speaks for one species, so it is no trout record of any kind, and no score reads it."""
    _load()
    d = [x for x in _dna if len(x)]
    out = gpd.GeoDataFrame(pd.concat(d, ignore_index=True), crs=CRS) if d else gpd.GeoDataFrame(
        dict(species=[], year=[], water=[], agency=[], how=[], lake=[]), geometry=[], crs=CRS)
    return out[~out.lake.astype(bool)].drop(columns="lake").reset_index(drop=True)


def dna_words(tests, spp_found):
    """The card's words for the tests on one creek that found none of their species ([(species, year, how)]): the newest
    of each, one line a year and kind, the newest first ("DNA test for brook trout and bull trout: not found, 2020");
    without a species the creek's records name that year or later (spp_found, 11_context.py's: "brook 2018, brown 2024";
    one named with no year counts). None where nothing is left."""
    have = {m.group(1): int(m.group(2) or 9999) for m in re.finditer(r"([a-z]+)(?: (\d{4}))?", spp_found if isinstance(spp_found, str) else "")}
    last = {}
    for sp, y, how in tests:            # ("trout": a count by eye that saw none; any kind found since answers it)
        if not any(have.get(k, 0) >= y for k in (have if sp == "trout" else troutspecies.named(sp))):
            last[sp] = max((int(y), how), last.get(sp, (0, "")))
    lines = {}
    for sp, k in last.items():
        lines.setdefault(k, []).append(sp)
    def words(v):
        v = sorted(v, key=str.lower)
        return v[0] if len(v) == 1 else ", ".join(v[:-1]) + " and " + v[-1]
    return " · ".join(f"{how[0].upper() + how[1:]} for {words(v)}: not found, {y}"
                      for (y, how), v in sorted(lines.items(), key=lambda x: (-x[0][0], x[0][1]))) or None


YCT = "https://fwp-gis.mt.gov/arcgis/rest/services/fish/yctStatus/FeatureServer"
YCT_STATUS, YCT_OTHERS = f"{YCT}/5", f"{YCT}/8"
# the assessment's genetic status, in the card's words (its other words, "Unknown" and "Not Applicable", say nothing)
_YCT_GENES = {"unaltered (< 1%)": "genetically pure (under 1 % other trout's genes)", ">1% and <=10%": "1 to 10 % other trout's genes",
              ">10% and <=25%": "10 to 25 % other trout's genes", ">25%": "over 25 % other trout's genes",
              "not tested - suspected unaltered": "genes not tested, thought pure",
              "not tested - suspected hybridized": "genes not tested, thought hybridized", "co-existence": "pure and hybridized fish together"}


def _yct():
    """The range-wide Yellowstone cutthroat trout assessment (2025; the states' fish agencies, served by Montana FWP):
    the populations on stream lines: designated trout water, with the assessment's fish a mile (its class: "50 to 150
    fish"; the unit is its database's, "fish/Mi") and genetic status. A population it marks "No Longer Present" is none
    (nine lines, read as current until 2026-12-29). The other trout it lists among these populations (brook, brown,
    rainbow, lake trout: its non-native layer) join the species filter alone, as the salmon waters do: they are the
    assessment's word on a line, no survey, and no wild brook trout designation."""
    g = _try("yct_status_2025_populations", YCT_STATUS, fields="GNIS_NAME,POPULATION,POPULATI_1,GENETICSTA")
    wa = []
    if len(g):
        g = g[~g.POPULATION.fillna("").str.contains("no longer", case=False)]
        def say(den, gen):
            den = str(den or "").strip().lower()
            parts = [f"{den} a mile" if re.fullmatch(r"(?:over )?\d+(?: to \d+)? fish", den) else "",
                     _YCT_GENES.get(str(gen or "").strip().lower(), "")]
            return ", ".join(["Yellowstone cutthroat trout population", *[x for x in parts if x]]) + " (range-wide assessment 2025)"
        wa.append(_waters(g, g.GNIS_NAME.fillna(""), [say(d, n) for d, n in zip(g.POPULATI_1, g.GENETICSTA)]))
    o = _try("yct_status_2025_others", YCT_OTHERS, fields="GNIS_NAME,NNNONNATFISH")
    if len(o):
        # (its "Other trout species (specify ...)" and "Other cutthroat species ..." name none)
        o = o[[fishspecies.shown(fishspecies.name(x)) and not str(x).lower().startswith("other") for x in o.NNNONNATFISH]]
        if len(o):
            _sal_wa.append(_waters(o, o.GNIS_NAME.fillna(""), [f"{str(x).strip().capitalize()} beside Yellowstone cutthroat trout "
                                                             "(range-wide assessment 2025)" for x in o.NNNONNATFISH]))
    return [], wa


LCT = ("https://services1.arcgis.com/754BERmVIq3RqSf8/arcgis/rest/services/"
       "Lahontan_Cutthroat_trout_populations/FeatureServer/2")
def _lct():
    """Lahontan cutthroat trout current populations on streams (the range-wide data, Trout Unlimited's copy)."""
    g = _try("lct_populations", LCT, where="Status = 'Current Population'", fields="GNIS_Name")
    return [], [_waters(g, g.GNIS_Name.fillna(""), "Lahontan cutthroat trout population")] if len(g) else []


CA_REGS = "https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/regLinkFishing/FeatureServer/2"
CA_SPAWN_AREAS = "https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/biosds647_fnu/FeatureServer/0"
def _ca_rules():
    """CDFW's mapped special fishing regulations (their rule numbers; the rule's text is in the booklet) and the
    spawning areas of Fish and Game Code 1505: classes, no score."""
    r = _try("ca_reglink_streams", CA_REGS, fields="feat_desc,reg_number")
    _class_waters(r, r.feat_desc if len(r) else [], [f"Special fishing rules: CCR title 14, {n} (CDFW)" for n in r.reg_number] if len(r) else [])
    a = _try("ca_spawning_areas", CA_SPAWN_AREAS, fields="Spawn_Area")
    _class_waters(a, a.Spawn_Area if len(a) else [], "Protected salmon and steelhead spawning area (Fish and Game Code 1505)")
    return [], []


CT_BROODSTOCK = "https://services1.arcgis.com/FjPcSmEFuDYlIdKC/arcgis/rest/services/AtlanticSalmon/FeatureServer/0"
def _ct_broodstock():
    """CT DEEP's broodstock Atlantic salmon stocked sections: a class (stocked adults, no score)."""
    g = _try("ct_broodstock_salmon", CT_BROODSTOCK, fields="Stream")
    _class_waters(g, g.Stream if len(g) else [], "Broodstock Atlantic salmon stocked water (CT DEEP)")
    return [], []


NJ_BKT_ZONE = ("https://services1.arcgis.com/QWdNfRs7lkPq4g4Q/arcgis/rest/services/Brook_Trout_Conservation_Zone/"
               "FeatureServer/5")
def _nj_zone():
    g = _try("nj_brook_zone", NJ_BKT_ZONE, fields="NAME")
    _class_waters(g, g.NAME if len(g) else [], "Brook Trout Conservation Zone: brook trout catch and release (NJ Fish & Wildlife)")
    return [], []


OR_NEW_SPAWN = ("https://services.arcgis.com/uUvqNMGPm7axC2dD/arcgis/rest/services/"
                "Newly_Identified_Resident_Trout_Habitat/FeatureServer/0")
OR_SCENIC = "https://maps.dsl.state.or.us/arcgis/rest/services/Hosted/OPRD_State_Scenic_Waterway_Course/FeatureServer/0"
def _or_more():
    """Oregon DEQ's newly identified resident trout spawning reaches (2026) and the State Scenic Waterways (OPRD):
    classes."""
    g = _try("or_new_spawning", OR_NEW_SPAWN, where="SpawnCode = '11'", fields="GNIS_Name")
    _class_waters(g, g.GNIS_Name if len(g) else [], "Resident trout spawning water (OR DEQ, 2026)")
    w = _try("or_scenic_waterways", OR_SCENIC, fields="name")
    _class_waters(w, w["name"] if len(w) else [], "State Scenic Waterway (OPRD)")
    return [], []


NC_BKT_GENETICS = userfiles.folder("NC", "brook-genetics")
def _nc_genetics():
    """North Carolina: 406 wild brook trout populations sampled for genetics, 1998-2016 (NCWRC and USGS; ScienceBase
    item 5a6795dbe4b06e28e9c56af5, whose robots.txt bars Claude's agents: the user saves its CSV in NC_BKT_GENETICS
    and it is read from there), and the HUC12 watersheds NCWRC flags as trout resource watersheds (a class)."""
    ev = []
    for p in sorted(glob.glob(f"{NC_BKT_GENETICS}/*.csv"))[:1]:
        g = pd.read_csv(p)
        # (three populations name their creek and no place: the creek of that name where it is one water's, its species alone)
        far = g[(g.Latitude.isna() | g.Longitude.isna()) & g.Location.notna()]
        g = g[g.Latitude.notna() & g.Longitude.notna()]
        if len(far):
            at, _ = _place_by_name(pd.DataFrame(dict(water=far.Location.astype(str).str.strip(), state="NC", year=far.Year, lake=0)))
            if len(at):
                _fish.append(gpd.GeoDataFrame(dict(kind="report table (placed by water name)", water=at.water, year=at.year, species="brook trout",
                                                   full=False, label="wild brook trout population sampled (genetics, NCWRC and USGS)"),
                                              geometry=at.geometry, crs=CRS))
        pts = gpd.GeoDataFrame(g, geometry=gpd.points_from_xy(g.Longitude, g.Latitude), crs=4326).to_crs(CRS)
        ev.append(_ev(pts, "NCWRC/USGS brook trout genetics", pts.Location, pts.Year, True,
                      [f"wild brook trout population sampled{f' {int(y)}' if pd.notna(y) else ''} (genetics, NCWRC and USGS)" for y in pts.Year], lake=False, brook=True))
    w = _try("nc_trout_watersheds2", "https://services2.arcgis.com/kCu40SDxsCGcuUWO/arcgis/rest/services/"
             "NCWRC_Trout_Watersheds/FeatureServer/0", fields="HU_12_NAME,Trout")
    w = w[w.Trout.fillna("").eq("Yes")] if len(w) else w
    _class_waters(w, w.HU_12_NAME if len(w) else [], "Trout resource protection watershed (NCWRC)")
    return ev, []


def _socal_refuge():
    """Southern California trout survey points and reaches (CDFW, Hemmert): where trout were found."""
    ev = []
    for lyr, what in ((0, "point"), (1, "reach")):
        g = _try(f"socal_trout_refugia_{lyr}", f"https://gis.psmfc.org/server/rest/services/CFPF/S_CA_Trout_Refugia_Analysis/MapServer/{lyr}",
                 where="Trout__Presence_or_Absence_ = 'Presence'", fields="Stream_Name,Date_of_Survey")
        if len(g):
            when = pd.to_datetime(pd.to_numeric(g.Date_of_Survey, errors="coerce"), unit="ms", errors="coerce")
            ev.append(_ev(g, "CDFW trout survey", g.Stream_Name, when.dt.year.values, True,
                          [f"CDFW trout survey {w.year if pd.notna(w) else ''}: trout present" for w in when], lake=False))
    return ev, []


def _ma_brook():
    """MassWildlife's brook trout streams (2017): stream lines where brook trout live."""
    g = _try("ma_brook_habitat", "https://services1.arcgis.com/hGdibHYSPO59RG1h/arcgis/rest/services/"
             "Brook_Trout_Habitat_MassWildlife_Pub2/FeatureServer/0", fields="saris")
    return [], [_waters(g, "", "Brook trout stream (MassWildlife, 2017)", brook=True)] if len(g) else []


def _wsr():
    """National Wild and Scenic River segments (USFS EDW, all four agencies), and the states' own scenic rivers (SC, TN):
    classes. A river's fishery is one of its outstandingly remarkable values (orv_fish)."""
    g = _try("nwsr_segments", "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_WildScenicRiverSegments_01/MapServer/1",
             fields="wsr_river_name,classification,orv_fish")
    if len(g):
        _class_waters(g, g.wsr_river_name, [f"National Wild and Scenic River: {str(c).lower()}"
                                             + (", fishery an outstanding value" if str(f).lower().startswith("y") else "")
                                             for c, f in zip(g.classification, g.orv_fish)])
    sc = _try("sc_scenic_rivers", "https://services.arcgis.com/acgZYxoN5Oj8pDLa/arcgis/rest/services/SC_Scenic_Rivers_WRR/FeatureServer/0",
              fields="NAME")
    _class_waters(sc, sc.NAME if len(sc) else [], "South Carolina State Scenic River")
    tn = _try("tn_scenic_rivers", "https://services5.arcgis.com/bPacKTm9cauMXVfn/arcgis/rest/services/"
              "Tennessee_State_Scenic_Rivers/FeatureServer/0", fields="NAME,DESIGNATION")
    _class_waters(tn, tn.NAME if len(tn) else [], [f"Tennessee State Scenic River, class {d}" for d in tn.DESIGNATION] if len(tn) else [])
    return [], []

SC_WEEKLY = "https://www.dnr.sc.gov/fish/stocking/results.html"
def _sc_places(cell):
    """The waters a day's cell names, without the note SCDNR can put under one ("Chattooga River (Delayed Harvest)<br>This
    delayed harvest area was stocked in collaboration with ..."): a line that is a sentence is no water."""
    lines = html.unescape(re.sub(r"<[^>]*>", "", re.sub(r"(?i)<br\s*/?>|</?(?:p|div|li|ul)\b[^>]*>", "\n", re.sub(r"\s+", " ", cell))))
    lines = re.sub(r"(?<=[a-z)])(?=(?:This|These|The)\s)", "\n", lines)      # the same note, its line break already lost
    note = re.compile(r"^(?:This|These|The)\s.*\b(?:was|were|is|are|will|has|have)\b|\.$", re.S)
    keep = [x for x in (re.sub(r"\s+", " ", x).strip() for x in lines.split("\n")) if x and not note.search(x)]
    parts = [q.strip() for q in re.split(r",\s*|\s+and\s+|\n", "\n".join(re.sub(r"\s+and$", ",", x) for x in keep))]
    return [q for q in parts if q and not re.search(r"(?i)state park", q)]


def _sc_name(place):
    return re.sub(r"(?i)^(?:lower|upper)\s+|\s*\(.*?\)", "", place).replace(" of the ", " ").strip()


def _sc():
    """SCDNR's weekly trout stocking summary (this week's and last week's stocked rivers and lakes by day; no counts
    per water, no archive: each build reads what it shows), on NHD's lines of the river's name in the study area's
    South Carolina part. Only the table's day and water cells are read."""
    _west("SC")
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
            for part in _sc_places(water):
                m_, d_ = day.split("/")
                rows.append(dict(date=f"{yr}-{int(m_):02d}-{int(d_):02d}", where=part, water=_sc_name(part)))
    t = _kept_weeks("sc-weekly-stocking", rows)
    if not len(t):
        return [], _sc_waters()
    # (a week kept before Dec 25, 2026 can hold a name with the cell's note run into it)
    t["where"] = [(_sc_places(w) or [w])[0] for w in t["where"]]
    t["water"] = [_sc_name(w) for w in t["where"]]
    t = t.drop_duplicates(subset=["date", "where"]).reset_index(drop=True)
    t = t.assign(geometry=None, towns=[[]] * len(t), county=[[]] * len(t), species="", number=np.nan)
    return _dated(t, "45", "SC", "SCDNR's weekly trout stocking summary (per water)", "SCDNR", "SCDNR stocking"), _sc_waters()


SC_CLASSES = "https://gis.des.sc.gov/gisserver/rest/services/water/Water_Classifications/MapServer/0"
def _sc_waters():
    """South Carolina's trout water classes (R.61-69, SCDES): Trout Natural (TN, waters that support reproducing trout),
    Trout Put-Grow-Take (TPGT) and Trout Put-Take (TPT). Many trout waters are Outstanding Resource Waters with no trout
    class (the Chattooga's main stem), which this leaves to the other sources."""
    c = _try("sc_trout_classes", SC_CLASSES, where="H2OCLASS IN ('TN', 'TPGT', 'TPT')", fields="HYDNAME,H2OCLASS")
    if not len(c):
        return []
    k = c.H2OCLASS.fillna("").astype(str).str.strip()
    _class_waters(c[k.ne("TN")], c.HYDNAME[k.ne("TN")], ["Trout put-grow-take water (SC water class)" if x == "TPGT" else
                                                         "Trout put-take water (SC water class)" for x in k[k.ne("TN")]])
    # TN: trout found on 0.18 times as many of its reaches as on the existing designations (2026-12-10): a class too
    _class_waters(c[k.eq("TN")], c.HYDNAME[k.eq("TN")], "Trout natural water: reproducing trout (SC water class)")
    return []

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
def _ga_dated(recent):
    """GA WRD's Weekly Trout Stocking Report (a PDF of this week's stockings: date, county, water with its section
    marks; replaced each week; no counts or species), kept a week a build (_kept_weeks), each water on GA DNR's stocked
    section of its name in its county (recent: its layer of recently stocked streams), else on NHD's creek of its name there."""
    rows = []
    try:
        pdf = netfetch.get(GA_WEEKLY, headers=UA, timeout=(20, 120)).content
        text = "\n".join(pg.extract_text(extraction_mode="layout") or "" for pg in __import__("pypdf").PdfReader(io.BytesIO(pdf)).pages)
        for m in re.finditer(r"^\s*(\d{1,2})/(\d{1,2})/(\d{4})\s{2,}(\S.*?)\s{2,}(\S.*?)\s*$", text, re.M):
            rows.append(dict(date=f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}", county=m.group(4).strip(),
                             where=m.group(5).strip()))
    except (netfetch.NetworkDown, requests.RequestException, ValueError, ImportError) as e:
        if isinstance(e, netfetch.NetworkDown) and not netfetch.source_out(e):
            raise
        print(f"NOTE: GA WRD's weekly stocking report not read ({netfetch._short(e)}); the weeks kept before are used")
    t = _kept_weeks("ga-weekly-stocking", rows)
    if not len(t):
        return []
    # (a water on a county line has both: "Fulton/Cobb")
    t = t.assign(water=t["where"].str.replace(r"\s*\(.*?\)", "", regex=True).str.strip(),
                 county=[[x.strip() for x in str(c_).split("/") if x.strip()] for c_ in t.county],
                 geometry=None, towns=[[]] * len(t), species="", number=np.nan)
    return _dated(t, "13", "GA:stocked", "GA WRD's weekly stocking reports (per water)", "GA WRD", "GA DNR stocking",
                  sections=_sections(recent, recent.Name) if len(recent) else None)



# ---- Georgia: the rest of GA WRD's stocking records (2026-12-10) ----
GA_FREQ = {2026: "https://georgiawildlife.com/sites/default/files/wrd/pdf/trout/2026%20Trout%20Stocking%20Frequencies%20050726.pdf",
           2025: "https://georgiawildlife.com/sites/default/files/wrd/pdf/trout/2025%20Trout%20Stocking%20Frequencies.pdf",
           2024: "https://georgiawildlife.com/sites/default/files/wrd/pdf/trout/2024%20Trout%20Stocking%20Frequencies.pdf"}
GA_HATCH = "https://services6.arcgis.com/9QlSLDqa0P1cHLhu/arcgis/rest/services/Hatchery_Points/FeatureServer/0"
GA_FWS = "https://www.fws.gov/fish-hatchery/chattahoochee-forest"
WAYBACK = "https://web.archive.org"


def _ga_frequencies():
    """GA WRD's yearly stocking-frequency lists (a PDF a year: tables of waters with their county, grouped by how often
    they are stocked): each water a stock_plans row carrying its table's frequency; a year's PDF that is gone from
    GA WRD's site is read from the Internet Archive's copy of the same address."""
    import io as io_, pypdf
    for y, url in GA_FREQ.items():
        def get_(url=url):
            for u in (url, f"{WAYBACK}/web/2id_/{url}"):
                time.sleep(3)
                r = netfetch.request("GET", u, headers=UA, timeout=(20, 180))
                if r.status_code == 200 and "pdf" in r.headers.get("content-type", ""):
                    break
            else:
                return {"rows": []}
            rows, freq = [], ""
            for pg in pypdf.PdfReader(io_.BytesIO(r.content)).pages:
                for l in (pg.extract_text(extraction_mode="layout") or "").splitlines():
                    m = re.match(r"^\s*Table\s+(\d+)\.\s*(.*)$", l)
                    if m:
                        freq = m.group(2).strip()
                        continue
                    if freq and l.strip() and not re.match(r"^\s*Water body\s+County", l) and re.match(r"^\s{0,12}\S", l) and not re.match(r"^\s*(Notes|\*)", l):
                        if not re.search(r"\s{3,}", l.strip()) and (l.strip()[0].islower() or l.strip().endswith(".")):
                            freq += " " + l.strip()               # the table heading's second line
                            continue
                        cells = [c.strip() for c in re.split(r"\s{3,}", l.strip()) if c.strip()]
                        for n in range(0, len(cells) - 1, 2):
                            rows.append(dict(water=cells[n], county=cells[n + 1], freq=freq))
            return {"rows": rows}
        d = _kept(f"ga-frequencies-{y}", get_, f"GA WRD's trout stocking frequencies ({y})", 30 if y == THIS_YEAR else 10 ** 6)
        for r in (d or {}).get("rows", []):
            _plans.append(dict(state="GA", source="GA WRD's trout stocking frequencies", year=y, water=r["water"].rstrip("*").strip(),
                               where=f"{r['county']} County", program=re.sub(r"\s+(?=[-–])", "", re.sub(r"\s+", " ", r["freq"]))[:200], window="", flags="*" * (len(r["water"]) - len(r["water"].rstrip("*"))),
                               species=""))


def _ga_archive():
    """GA WRD's weekly stocking report as the Internet Archive kept it (about 16 distinct copies, 2021-2026): each copy's
    stockings (date, county, water) added to the ones read now. Each copy is fetched once and kept."""
    import io as io_, pypdf
    try:
        cdx = netfetch.last_good("ga-weekly-cdx", lambda: netfetch.fetch(
            "GET", "http://web.archive.org/cdx/search/cdx", params={"url": GA_WEEKLY.split("//", 1)[1], "output": "json", "fl": "timestamp,statuscode",
                                                                  "collapse": "digest", "filter": "statuscode:200"}, headers=UA, timeout=90).json(),
                                 "the Internet Archive's list of GA WRD's weekly reports")
    except (requests.RequestException, RuntimeError, ValueError):
        return
    for ts, _ in cdx[1:]:
        def pdf_(ts=ts):
            time.sleep(4)
            r = netfetch.request("GET", f"{WAYBACK}/web/{ts}id_/{GA_WEEKLY}", headers=UA, timeout=(20, 120))
            if r.status_code != 200 or "pdf" not in r.headers.get("content-type", ""):
                return {"rows": []}
            text = "\n".join(pg.extract_text(extraction_mode="layout") or "" for pg in pypdf.PdfReader(io_.BytesIO(r.content)).pages)
            return {"rows": [[f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}", m.group(4).strip(), m.group(5).strip()]
                             for m in re.finditer(r"^\s*(\d{1,2})/(\d{1,2})/(\d{4})\s{2,}(\S.*?)\s{2,}(\S.*?)\s*$", text, re.M)]}
        d = _kept(f"ga-weekly-wayback-{ts}", pdf_, f"the Internet Archive's copy of GA WRD's weekly report ({ts[:8]})", 10 ** 6)
        for date, county, where in (d or {}).get("rows", []):
            _events.append(dict(state="GA", source="GA WRD's weekly stocking reports (Internet Archive copies)",
                                water=re.sub(r"\s*\(.*?\)", "", where).strip(), where=f"{county} County; {where}", date=date,
                                species="trout", number=np.nan, status="actual"))


def _ga_layers_pages():
    try:
        h = netfetch.last_good("ga-hatcheries", lambda: netfetch.fetch(
            "GET", f"{GA_HATCH}/query", params={"where": "1=1", "outFields": "Name,Type,County,Address", "f": "json"}, headers=UA, timeout=60
        ).json()["features"], "GA WRD's hatchery points")
        _plans.extend(dict(state="GA", source="GA WRD hatchery points", year=THIS_YEAR, water=f["attributes"]["Name"], where=f"{f['attributes']['County']} County",
                           program=f"{f['attributes']['Type']} hatchery", window="", flags="", species="") for f in h)
    except (requests.RequestException, RuntimeError, ValueError, KeyError):
        pass
    def get_():
        r = netfetch.request("GET", GA_FWS, headers=UA, timeout=(20, 120))
        return {"lines": _page_lines(r.text) if r.status_code == 200 else []}
    for l in (_kept("ga-fws-chattahoochee", get_, "the Chattahoochee Forest hatchery page", 30) or {}).get("lines", []):
        _plans.append(dict(state="GA", source="USFWS Chattahoochee Forest NFH page", year=THIS_YEAR, water="", where=l[:300], program="text",
                           window="", flags="", species=""))


def _ga_more():
    for fn in (_ga_frequencies, _ga_archive, _ga_layers_pages):
        try:
            fn()
        except netfetch.NetworkDown:
            raise
        except Exception as e:                           # noqa: BLE001 (one source's fault doesn't stop the others)
            print(f"NOTE: GA's {fn.__name__[4:]} not read ({type(e).__name__}: {str(e)[:100]})")


def _ga():
    _west("GA")
    s = fetch("ga_recent_stock", f"{GA}/Recently_Stocked_Streams/FeatureServer/0", fields="Name,LastStock")
    ev, wa = _ga_dated(s), []
    _ga_more()          # GA WRD's frequency lists, the archive's weekly reports, hatcheries: read by _settle      # first: a reach both read takes its dated stockings (stocked.attrs keeps the first)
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
    # (GA DNR's standardized trout samples have no sites: their points are where the forms were filled in, all at Lake Burton. Until
    # 2026-12-29 sixteen creeks' trout stood on Moccasin Creek there; surveyfiles.py reads them by the creeks' names)
    return ev, wa


# ---- Wyoming ----
WY = "https://services6.arcgis.com/cWzdqIyxbijuhPLw/arcgis/rest/services"
def _wy():
    _west("WY")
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
    _west("ID")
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
    several = r.groupby("name")["loc"].nunique()       # a name stocked in more than one place says which
    ev = []
    sites = []
    left = []
    for (w_, loc_), g_ in r.groupby(["name", "loc"]):
        lake = bool(re.search(LAKE, w_) and not re.search(RUNNING, w_))
        if lake:
            continue
        geom, why_ = _stretch_why(w_, [], [c.strip() for c in str(loc_).split(",")], "16")
        sp_ = ", ".join(sorted(set(g_.spp)))
        yrs = f"{int(g_.year.min())}" + (f"-{int(g_.year.max())}" if g_.year.max() > g_.year.min() else "")
        _lists.append(dict(state="ID", source="IDFG's stocking records", year=int(g_.year.max()), water=w_,
                           where=str(loc_) + " County", species=sp_, geometry=geom, why=why_))
        if geom is None or geom.is_empty:
            if why_ not in (OUTSIDE, NOT_HERE):
                left.append(f"{w_}, {loc_} County ({why_})")
            continue
        n_ = pd.to_numeric(g_.n.astype(str).str.replace(",", ""), errors="coerce")
        sites.append(dict(water=w_, loc=str(loc_), sp=sp_, yrs=yrs, year=int(g_.year.max()),
                          n=n_[g_.year == g_.year.max()].sum(), geometry=geom))
    if left:
        print(f"IDFG's stocking records: {len(left)} waters NOT PLACED: " + "; ".join(left))
    if not sites:
        return []
    st = gpd.GeoDataFrame(sites, crs=CRS)
    lab = [f"stocked by IDFG in {x.yrs} ({x.sp})" + (f": {x.loc} County" if several[x.water] > 1 else "") for x in st.itertuples()]
    pts = [(i_, p_) for i_, g_ in zip(st.index, st.geometry) for p_ in _along(g_)]
    if pts:
        pg = gpd.GeoDataFrame(dict(i=[i_ for i_, _ in pts]), geometry=[p_ for _, p_ in pts], crs=CRS)
        ev.append(_ev(pg, "IDFG stocking", st.water.reindex(pg.i).values, st.year.reindex(pg.i).values, True,
                      [lab[st.index.get_loc(i_)] for i_ in pg.i], extent=st.geometry.reindex(pg.i).values, somewhere=True))
    _stocked(st, st.water, "ID", [l_ + " (IDFG)" for l_ in lab], somewhere=True, fish=st.n.where(st.n > 0), fish_year=st.year,
             fish_kind="actual", fish_key=[f"ID|{_wkey(w_)}|{l_}" for w_, l_ in zip(st.water, st["loc"])])
    return ev


# ---- the agencies' per-water stocking reports (2026-12-03) ----
# The user, 2026-12-03: "have you found the specific stocking reports for the different rivers? those exist and should
# be accounted for". Beside each state's yearly list or plan, most agencies publish each water's stockings with their
# dates (and some the number and the species): Wyoming's Fish Stocking Report, Virginia's daily stocking archive,
# Maryland's stocking API, ... Each is read into one table (_dated: one row per stocking) and placed here: a water on
# the line its report gives, else the state's stocked section of its name in its own towns or county (_section_of), else
# NHD's one creek of the name there (_stretch); never every creek of the name (2026-12-28). A placed water
# is a stocked water (the latest date, the half-months of the last 12 months' dates, the latest year's count where the
# report gives counts) and its records name the species stocked; every water the report
# names is a row of the map's full lists, under the report's own name, for stocking_recall.py.
_events = []       # every stocking the per-water reports give, every species (stock_events(); the map reads trout)
_plans = []        # the agencies' stocking plans and program lists, by water (stock_plans(); _settle places them)
_notices = []      # the agencies' stocking notices (stock_notices(): kept, read by no map step)


# state water classes that are no trout designation (2026-12-10): stocked-trout-only classes (PA TSF, MD Use IV, VA
# Class V, GA secondary trout, SC put-grow-take) and cold-water habitat classes that name no trout (CA COLD, WA DNR
# temperature classes): the popup's "Water class" line, read by no score (the user's "Stocked score only": a class for
# stocked trout is no sign of wild trout)
_classes = []
# the creeks a state's schedule of classes lists with another class than the one a list of trout waters gives (list: that one's words)
_listed = []


def _class_waters(g, name, label, buffer=25, note=False, comid=None, text=None):
    """note: no class a state gives the water but something a source says of it (a rating of long ago, a restoration): said
    after the class, and only of the creek it names, not of a stream that touches its line. comid: the number of the
    NHDPlus line a note was drawn on: for the reaches on that line (nhdline.reaches_on). text: as _waters'."""
    if len(g):
        geom = g.geometry if g.geom_type.isin(["Polygon", "MultiPolygon"]).all() else g.buffer(buffer)
        _classes.append(gpd.GeoDataFrame(dict(Name=pd.Series(name, index=g.index).fillna("").astype(str).str.strip(),
                                              label=pd.Series(label, index=g.index), note=note or comid is not None,
                                              Designation_Boundary=pd.Series(text, index=g.index, dtype=object),
                                              comid=pd.to_numeric(pd.Series(comid, index=g.index, dtype=object), errors="coerce")),
                                         geometry=shapely.make_valid(geom.values), crs=CRS))


def water_classes():
    """The state water classes that are no trout designation (_classes): Name, label, note, comid, geometry; possibly empty."""
    _load()
    c = [x for x in _classes if len(x)]
    if not c:
        return gpd.GeoDataFrame(dict(Name=[], label=[], note=[], comid=[]), geometry=[], crs=CRS)
    return gpd.GeoDataFrame(pd.concat(c, ignore_index=True), crs=CRS)


def listed_otherwise():
    """The creeks a schedule lists with another class (_listed: list, Name, geometry): classscope.otherwise."""
    _load()
    return gpd.GeoDataFrame(pd.concat(_listed, ignore_index=True), crs=CRS) if _listed else None


def stock_events():
    """Every stocking the agencies' per-water reports give, of every species (the user, 2026-12-03: "still collect data
    on all fish"): state, source, water, where, date, species, number. Only trout and char stockings mark stocked water
    or become the map's records (_dated)."""
    _load()
    if not _events:
        return pd.DataFrame(columns=["state", "source", "water", "where", "date", "species", "number"])
    return pd.DataFrame(_events).drop(columns="geometry", errors="ignore")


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


def _place_words(towns, counties):
    """The towns or counties a report gives for a water, as the popup says them: "Rockbridge County", "Kent, Sherman"."""
    if towns:
        return ", ".join(towns)
    return ", ".join(c if re.search(r"(?i)\b(?:county|city)\b", c) else f"{c} County" for c in counties)


def _dated(t, state, prog, source, who, kind, planned=False, sections=None, history=False):
    """Place a per-water stocking report and record it. t: one row per stocking, columns water, date ("YYYY-MM-DD" or
    "YYYY-MM"), species (words; may be ""), number (may be NaN), and where it lies: geometry (the report's own line or
    site, by its id; may be None), towns (list), county (list), where (the report's words for the water and its
    stretch), code (its stocking category, where the report gives one). sections: the state's map of its stocked sections
    (_sections). Returns trout records (for the species filter and popup).
    A stocking counts for the water in its own place, never for every water of the name (2026-12-28: five South Rivers
    of Virginia added up, Greene County's showing Rockbridge's stockings too): the report's own line or site; else the
    state's stocked section of that water in that place (_section_of); else NHD's one creek of the name there (_stretch).
    Stockings are added up only where the water, its stretch words, its place and its line are the same. A record that
    can't be placed inside the map is named in the log, with the reason, and in the stocking list (why).
    history: every year the report has, placed the same way, for the cards' fish history alone (stock_history(), 12b_facts.py):
    a second pass, so nothing the scores, the popups or the species filter read changes with it."""
    if not len(t):
        return []
    if not history:
        _dated(t, state, prog, source, who, kind, planned, sections, history=True)
    t = t.copy()
    t["date"] = t["date"].astype(str)
    t["_pl"] = [_place_words(sorted({str(x).strip() for x in (a or []) if str(x).strip()}),
                             sorted({str(x).strip() for x in (b or []) if str(x).strip()})) for a, b in zip(t.towns, t.county)]
    if not history:
        _events.extend(dict(state=_STATE_ABBR.get(state, state), source=source, water=w_, where=wh_, date=d_, species=sp_,
                            number=n_, place=p_) for w_, wh_, d_, sp_, n_, p_ in zip(t.water, t["where"].astype(str), t["date"],
                                                                        t.species.fillna("").astype(str), t.number, t._pl))
    # what the map reads: trout and char stockings (a report that names no species stocks trout only)
    sp_ = t.species.fillna("").astype(str)
    t = t[sp_.str.strip().eq("") | sp_.map(lambda v: bool(_spp_named(v)))]
    t["year"] = pd.to_numeric(t["date"].str[:4], errors="coerce")
    t = t[t.year > THIS_YEAR - STOCK_YEARS] if not history else t[t.year.notna() & (t["date"] <= dt.date.today().isoformat())]
    t = t[t.water.fillna("").str.count(r"[A-Za-z]") >= 3]
    t = t[~t.water.map(_is_lake) & ~t["where"].fillna("").map(_is_lake)]       # the stocked score is for streams
    if not len(t):
        return []
    t["water"], t["where"] = t.water.str.strip(), t["where"].fillna("").astype(str).str.strip()
    t["code"] = t["code"].fillna("").astype(str).str.strip() if "code" in t else ""
    # a year read before its category was kept: the water's one category since; with two (Back Creek in Bath County, a
    # stocked and a delayed-harvest section), its rows can't be told apart and the newer ones stand
    known = t[t.code.ne("")].groupby(["where", "_pl"]).code.agg(lambda v: sorted(set(v)))
    if len(known):
        k_ = [known.get(x, []) if not c else [c] for x, c in zip(zip(t["where"], t._pl), t.code)]
        keep = [len(v) < 2 for v in k_]
        if not all(keep) and not history:
            print(f"{source}: {len(k_) - sum(keep)} older rows without their category left out, of waters with two since: "
                  + "; ".join(sorted({f"{w_}, {p_}" for w_, p_, y in zip(t["where"], t._pl, keep) if not y})))
        t = t.assign(code=[v[0] if v else "" for v in k_])[keep]
    import waternames as wn
    # ---- where each record lies: one row of r a water, its words, its place, its category and its own line or site
    at = [None if x is None or getattr(x, "is_empty", True) else x.wkb_hex for x in t.geometry]
    t["_rec"] = pd.factorize(pd.Series(list(zip(t.water, t["where"], t._pl, t.code, at)), index=t.index))[0]
    r = t.drop_duplicates("_rec").set_index("_rec")
    r = pd.DataFrame(dict(water=r.water, where=r["where"], place=r._pl, code=r.code, geometry=pd.Series(list(r.geometry), index=r.index, dtype=object),
                          towns=[sorted({str(x).strip() for x in (a or []) if str(x).strip()}) for a in r.towns],
                          counties=[sorted({str(x).strip() for x in (b or []) if str(x).strip()}) for b in r.county]), index=r.index)
    given = np.array([x is not None and not getattr(x, "is_empty", True) for x in r.geometry], dtype=bool)
    named = np.array([bool(a or b) for a, b in zip(r.towns, r.counties)], dtype=bool)
    areas = {}
    for p_, a_, b_ in zip(r.place, r.towns, r.counties):
        if p_ not in areas:
            areas[p_] = _place_area(a_, b_, state) if a_ or b_ else None
    r["area"] = [areas[p_] for p_ in r.place]
    r["dh"] = False
    how = pd.Series(np.where(given, "line", ""), index=r.index)
    why = pd.Series("", index=r.index)
    listed = sections is not None and len(sections) > 0
    pick = {}
    if listed and not given.all():
        q = r[~given & np.array([a is not None or not n for a, n in zip(r.area, named)], dtype=bool)]
        pick = _section_of(q.assign(counties=[a or b for a, b in zip(q.towns, q.counties)]), sections)
        users = {}
        for k, v in pick.items():
            for i_ in v:
                users.setdefault(i_, set()).add(r.place[k])
        _picked[_STATE_ABBR.get(state, state)] = [(sections.name.at[i_], sections.geometry.at[i_]) for i_ in users]
        for k, v in pick.items():
            g_ = []
            for i_ in v:
                x = sections.geometry.at[i_]
                if len(users[i_]) > 1 and r.area[k] is not None:       # a section two counties' records share: each its part
                    y = shapely.intersection(x, r.area[k])
                    x = x if y.is_empty else y
                g_.append(x)
            u = shapely.union_all(g_)
            own, nl = _own_name(u, r.water[k], r["where"][k])
            if own:
                c = _creeks(nl) if len(v) > 1 else []
                if len(c) > 1 and c[0].length < ONE_CREEK * sum(x.length for x in c[1:]):
                    why[k] = f"{len(c)} creeks of that name on the state's map there"      # the report doesn't say which
                    continue
                r.at[k, "water"] = own
            r.at[k, "geometry"] = shapely.line_merge(u) if "LineString" in u.geom_type else u
            r.at[k, "dh"] = bool(sections.dh[v].all())
            how[k] = "section"
    for k in r.index[(how == "") & (why == "")]:
        if not named[r.index.get_loc(k)]:
            if listed:                 # the state's map has the waters its report names: a name to fix, or another part of the state
                why[k] = "on no section of the state's map" if sections.attrs.get("whole") else OUTSIDE
                continue
            pl = _places(state)        # a report that names no place: the state's part of the study area
            g_, w_ = _stretch_why(r.water[k], [], pl[pl.kind == "county"].key.tolist(), state)
            w_ = NOT_HERE if w_.startswith("no creek") else w_
        elif r.area[k] is None:
            g_, w_ = None, OUTSIDE
        else:
            g_, w_ = _stretch_why(r.water[k], r.towns[k], r.counties[k], state)
        if g_ is None or g_.is_empty:
            why[k] = w_ or "no line there"
        else:
            r.at[k, "geometry"], how[k] = g_, "creek"
    off = np.array([g_ is not None and not g_.is_empty and not g_.intersects(_area_u) for g_ in r.geometry], dtype=bool)
    r["geometry"] = pd.Series([None if o_ else g_ for g_, o_ in zip(r.geometry, off)], index=r.index, dtype=object)
    how, why = how.where(~off, ""), why.where(~off, OUTSIDE)
    out_ = why.eq(OUTSIDE)
    called = lambda x: (x.where or x.water) + (f", {x.place}" if x.place else "")
    if history:
        if not planned:                              # (a schedule is a plan, not a stocking)
            t = t.join(r[["geometry", "dh"]].rename(columns={"geometry": "_g", "dh": "_dh"}).assign(_w=r.water), on="_rec")
            _hist.extend(dict(state=_STATE_ABBR.get(state, state), source=source, who=who, water=w_, where=wh_, place=p_, dh=bool(d_),
                              date=x_, species=sp_, number=n_, geometry=g_)
                         for w_, wh_, p_, d_, x_, sp_, n_, g_ in zip(t._w, t["where"], t._pl, t._dh, t["date"], t.species.fillna("").astype(str),
                                                                     t.number, t._g) if g_ is not None and not g_.is_empty)
        return []
    nowhere, bad = r[why.eq(NOT_HERE)], r[why.ne("") & ~out_ & why.ne(NOT_HERE)]
    print(f"{source}: {len(r)} stocked waters by name, stretch and place: {int(how.eq('line').sum())} on the report's own lines or sites, "
          f"{int(how.eq('section').sum())} on the state's stocked sections, {int(how.eq('creek').sum())} on the one creek of the name in "
          f"their place; {int(out_.sum())} outside this map; "
          + (f"{len(nowhere)} on no creek of their name in the part of their place on this map: " + "; ".join(map(called, nowhere.itertuples()))
             + "; " if len(nowhere) else "") + f"{len(bad)} NOT PLACED"
          + (": " + "; ".join(f"{called(x)} ({why[x.Index]})" for x in bad.itertuples()) if len(bad) else ""))
    # ---- the sites: the stockings put on one line with one stretch in words are added up ("Howard Creek" and "Howards
    # Creek", "Meadow Creek of New River" and "Meadow Creek (Summers)": one section of West Virginia's map each)
    r["line"] = [f"{k}" if g_ is None or g_.is_empty else g_.wkb_hex for k, g_ in zip(r.index, r.geometry)]
    said = [frozenset(wn.stretch(wn.split(w_)[1], wn.words(p_)) | (set(wn.split(w_)[0]) & wn.KINDS)) for w_, p_ in zip(r["where"], r.place)]
    r["site"] = pd.factorize(pd.Series(list(zip(r.line, said)), index=r.index))[0]
    r["n"] = t.groupby("_rec").size()
    several = r.groupby(["water", "where"]).place.nunique()      # a water the report has in more than one place says which
    sites, ev = [], []
    for _, q in r.groupby("site"):
        x, g_ = q.loc[q.n.idxmax()], t[t._rec.isin(q.index)]      # (its commonest name)
        sp_ = sorted({x_.strip() for v_ in g_.species.fillna("") for x_ in str(v_).split(",") if x_.strip()})
        words_ = ", ".join(w_ for w_ in (x["where"] if x["where"] and _wkey(x["where"]) != _wkey(x.water) else "",
                                         "delayed harvest" if x.dh and "delayedharvest" not in wn.words(x["where"]) else "",
                                         x.place if several[(x.water, x["where"])] > 1 else "") if w_)
        geom = x.geometry
        _lists.append(dict(state=_STATE_ABBR.get(state, state), source=source, year=int(g_.year.max()), water=x.water,
                           where=(x["where"] or x.water) + (f", {x.place}" if x.place else ""), species=", ".join(sp_), geometry=geom,
                           why=why[q.index[0]]))
        if geom is None or geom.is_empty:
            continue
        last = max(g_["date"])
        recent = g_[g_["date"] >= f"{THIS_YEAR - 1}{last[4:]}"] if len(last) >= 7 else g_
        n_ = pd.to_numeric(g_.number, errors="coerce")
        ny = n_[g_.year == g_.year.max()]
        sites.append(dict(water=x.water, where=words_, last=last, n=ny.sum() if ny.notna().any() else np.nan,
                          year=int(g_.year.max()), nst=len(g_[g_.year == g_.year.max()]),
                          sp=", ".join(sp_), hs=_halfmonths(recent["date"]), key=f"{x['where']}|{x.place}" + ("|DH" if x.dh else ""),
                          dh=bool(x.dh), somewhere=bool(how[q.index].eq("creek").all()), geometry=geom))
    if not sites:
        return []
    st = gpd.GeoDataFrame(sites, crs=CRS)
    when = lambda d: (pd.Timestamp(d).strftime("%b %-d, %Y") if len(d) >= 10 else pd.Timestamp(d + "-01").strftime("%B %Y"))
    lab = [(f"on {who}'s {x.year} stocking schedule, {x.nst} stocking{'s' if x.nst > 1 else ''}, the last on {when(x.last)}" if planned else
            f"{who} stocked it {x.nst}x in {x.year}, last {when(x.last)}") + (f" ({x.sp})" if x.sp else "")
           + (f", {int(x.n):,} fish" if x.n == x.n and x.n > 0 else "") + (f": {x.where}" if x.where else "")
           for x in st.itertuples()]
    pts = [(i_, p_) for i_, g_ in zip(st.index, st.geometry) for p_ in _along(g_)]
    if pts:
        pg = gpd.GeoDataFrame(dict(i=[i_ for i_, _ in pts]), geometry=[p_ for _, p_ in pts], crs=CRS)
        ev.append(_ev(pg, kind, st.water.reindex(pg.i).values, st.year.reindex(pg.i).values, True,
                      [lab[st.index.get_loc(i_)] for i_ in pg.i], extent=[None if g_.geom_type == "Point" else g_ for g_ in st.geometry.reindex(pg.i)],
                      somewhere=st.somewhere.reindex(pg.i).values))
    # (a delayed-harvest section's stockings are its own line's, so its note has their dates: stocked.attrs)
    _stocked(st, st.water, [str(prog).split(":")[0] + ":DH" if d_ else prog for d_ in st.dh], [f"{l_} ({who})" for l_ in lab], dh=st.dh.values, last=[x[:10] if len(x) >= 10 else x + "-15" for x in st["last"]],
             fish=st.n.where(st.n > 0), fish_year=st.year, fish_kind="actual",
             fish_key=[f"{prog}|{_wkey(w_)}|{k_}" for w_, k_ in zip(st.water, st.key)],
             hs=st.hs.where(st.hs.ne(""), None), somewhere=st.somewhere)
    return ev


_STATE_ABBR = {"30": "MT", "08": "CO", "49": "UT", "32": "NV", "35": "NM", "04": "AZ", "33": "NH", "21": "KY", "56": "WY", "51": "VA", "54": "WV", "24": "MD", "25": "MA", "34": "NJ", "36": "NY", "09": "CT", "42": "PA",
               "37": "NC", "45": "SC", "47": "TN", "13": "GA", "06": "CA", "41": "OR", "53": "WA", "16": "ID", "50": "VT"}


def _wgfd_stocking():
    """Wyoming Game and Fish's Fish Stocking Report (wgfdstock.py): every stocking since 1985 (wgfdstock.FIRST_YEAR) in
    the study area's Wyoming counties, by water, month, species, number and size, all of them kept (stock_events);
    _dated places the last STOCK_YEARS. A water on its Fishing Guide line in its county (the
    report's names are the guide's, ignoring case: "Green River (Below New Fork River)"), else on NHD's creek of its
    name in its county (until 2026-12-28 on every guide line of the name: three Cabin Creeks, two Fish Creeks). Until 2026-12-03 the map read no Wyoming stocking (the module doc called it an app only)."""
    import wgfdstock
    pl = _places("56")
    keys = set(pl[pl.kind == "county"].key)
    cty = [c_ for c_ in wgfdstock.COUNTIES if _tkey(c_) in keys]
    if not cty:
        return []
    t = wgfdstock.rows(cty, wgfdstock.FIRST_YEAR)
    if not len(t):
        return []
    guide = _try("wy_guide_lines", f"{WY}/Streams_FishingGuide_PublicView/FeatureServer/0", fields="WaterName")
    t = t.assign(date=t.month, geometry=None, towns=[[]] * len(t), county=[[c_.title()] for c_ in t.county], where=t.water,
                 water=t.water.map(_plain_name),
                 species=t.species.str.title())
    return _dated(t, "56", "WY", "WGFD's stocking report (per water)", "WGFD", "WGFD stocking",
                  sections=_sections(guide, guide.WaterName) if len(guide) else None)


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


# StreamNet's yearly counts (Fish Monitoring Time Series; public service of the Pacific States Marine Fisheries
# Commission): each trend is one agency's count of one species on one stretch of stream (layer 1) or at one place, a dam,
# weir or hatchery (layer 0), and table 5 has its years. Until 2026-12-29 the lines alone were read, their species with
# no year: the years are what makes a count a record ("ODFW redd count 2015: Chinook salmon (34 redds)"). Left out: the
# counts over several streams together (layer 2) and lakes and areas (layer 3), which are no one creek's
STREAMNET_TRENDS = "https://gis.psmfc.org/server/rest/services/StreamNet/Fish_Monitoring_Time_Series_Data/MapServer"
_SN_COUNT = {"Redd Counts": ("redd count", "redds"), "Spawner Counts": ("spawner count", "fish"), "Spawner Abundance Est.": ("estimate of spawners", "fish"),
             "Dam / Weir Counts": ("count at a dam or weir", "fish"), "Fish Counts": ("fish count", "fish"),
             "Hatchery Returns": ("count of fish back at the hatchery", "fish"), "Freshwater Harvest": ("anglers' catch", "fish")}


def _trend_years(ids):
    """{TrendID: [(year, count)]} of the counts since RECORDS_SINCE, from StreamNet's table of yearly values."""
    def get():
        out = {}
        for i in range(0, len(ids), 100):
            at = 0
            while True:
                r = _post(f"{STREAMNET_TRENDS}/5/query", f="json", outFields="TrendID,EndYear,CountValue", returnGeometry="false",
                          where=f"TrendID IN ({','.join(map(str, ids[i:i + 100]))}) AND EndYear >= {RECORDS_SINCE} AND CountValue IS NOT NULL",
                          orderByFields="OBJECTID", resultOffset=at, resultRecordCount=2000).json()
                if "features" not in r:
                    raise netfetch.FetchError(f"StreamNet's yearly counts: {r.get('error')}")
                for f in r["features"]:
                    a = f["attributes"]
                    out.setdefault(str(a["TrendID"]), []).append((int(a["EndYear"]), float(a["CountValue"])))
                at += len(r["features"])
                if len(r["features"]) < 2000 and not r.get("exceededTransferLimit"):
                    break
        return out
    return netfetch.last_good("streamnet-trend-counts", get, "StreamNet's yearly counts") if len(ids) else {}


def _trend_records(g, years):
    """The trends g (rows of layers 0 and 1) as records, from their yearly counts: each trend's latest year that counted
    a fish, on its stretch (a point every 5 miles of it at most, so that the whole stretch reads it). A salmon is the
    species filter's, a trout, char or whitefish a trout record; hatchery fish alone are no wild trout (_catch); every
    species is stored. A year that counted none says nothing here: the label tells the years counted."""
    rows = []
    for r in g.itertuples():
        y = [(a, n) for a, n in years.get(str(r.TrendID), [])]
        found = [(a, n) for a, n in y if n > 0]
        sp = fishspecies.name(r.Species)
        if not found or not sp or sp.startswith("mixed"):
            continue
        last = max(found)
        how, unit = _SN_COUNT.get(r.DataCategory, ("fish count", "fish"))
        caught = r.DataCategory == "Freshwater Harvest"
        if caught and not re.search(r"(?i)sport", str(r.Type_)):
            how = "commercial or treaty catch"
        if re.search(r"(?i)per mile", str(r.Type_)):
            unit += " a mile"
        n = f"{last[1]:,.0f}" if last[1] >= 10 or last[1] == int(last[1]) else f"{last[1]:.1f}"
        by = str(r.CompiledBy or "").strip() or "StreamNet"
        run = str(r.Run or "").strip().lower()
        fish = (f"{run} " if run in ("spring", "summer", "fall", "winter") else "") + str(r.Species).strip().lower().replace("chinook", "Chinook")
        made = str(r.Production or "").strip() == "Hatchery"
        lo, hi = min(a for a, _ in y), max(a for a, _ in y)
        lab = (f"{by} {how} {last[0]}: {'hatchery ' if made else ''}{fish} ({n} {unit})"
               + (f"; counted {lo}-{hi}" if hi > lo else "") + ("" if by == "StreamNet" else " (StreamNet)"))
        parts = [r.geometry] if r.geometry.geom_type in ("Point", "LineString") else list(getattr(r.geometry, "geoms", [r.geometry]))
        for q in parts:
            k = 1 if q.geom_type != "LineString" else max(1, int(np.ceil(q.length / 8000)))
            for j in range(k):
                pt = q if q.geom_type == "Point" else q.interpolate((j + 0.5) / k, normalized=True)
                rows.append(dict(water=re.sub(r"(?i)^unnamed.*$", "", str(r.StreamName or "").strip()), year=last[0], species=sp, by=by, catch=caught,
                                 made=made, label=lab, geometry=pt))
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=CRS) if rows else None


def _streamnet_counts():
    f = "TrendID,StreamName,Species,Run,Production,DataCategory,Type_,CompiledBy"
    g = [x for x in (fetch(f"streamnet_trends_{i}", f"{STREAMNET_TRENDS}/{i}", fields=f) for i in (0, 1)) if len(x)]
    if not g:
        return
    g = gpd.GeoDataFrame(pd.concat(g, ignore_index=True), crs=CRS)
    q = _trend_records(g, _trend_years(sorted({int(x) for x in g.TrendID})))
    if q is None:
        return
    # one record a place, kind and species: the newest count of it
    q = q.assign(at=[f"{p.x:.0f},{p.y:.0f}" for p in q.geometry]).sort_values("year", kind="stable")
    q = q.groupby(["at", "species", "made", "catch"], sort=False).tail(1).reset_index(drop=True)
    kind = [f"{w} survey" if not c else "angler catch" for w, c in zip(q.by, q["catch"])]
    _fish.append(gpd.GeoDataFrame(dict(kind=kind, water=q.water, year=q.year, species=q.species, full=False, label=q.label), geometry=q.geometry, crs=CRS))
    # steelhead counts are read as the salmon's: they are fish from the sea, and no word on the trout of the creek
    trouty = {k for g_, ks in troutspecies.GROUPS if g_ in ("Trout", "Char") for k in ks} - {"steelhead"}
    named = [troutspecies.named(x) for x in q.species]
    is_t = np.array([bool(x & trouty) for x in named], bool)
    ev = []
    for d, to in ((q[np.array([bool(x) for x in named], bool) & ~is_t], _sal_ev), (q[is_t], ev)):
        if len(d):
            k = [f"stocking (fish in a {w} count)" if m else "angler catch" if c else f"{w} survey" for w, m, c in zip(d.by, d.made & (to is ev), d["catch"])]
            to.append(_ev(d, k, d.water, d.year, True, d.label, brook=(d.species.eq("brook trout") & ~d.made).values))
    return ev, []


# ---- Pennsylvania ----
PFBC = "https://fbweb.pa.gov/arcgis/rest/services/PFBC_Map_Services"
# PFBC's Class A wild trout layer: its own map services leave it out, DCNR's Conservation Explorer serves it
# PFBC's own Class A layer (2026-12-10: newer than DCNR's copy, which the map read until then)
PA_CLASS_A = f"{PFBC}/County_Guide_SQL_MSL/MapServer/6"
PA_CH93 = "https://gis.dep.pa.gov/depgisprd/rest/services/DesignatedUseStreams_CH93/MapServer/0"
PA_CH93_EXIST = "https://gis.dep.pa.gov/depgisprd/rest/services/Surface_Existing/MapServer/0"
# DEP's 1:24,000 streams with their stream codes (WRDS), which Chapter 93 names unnamed tributaries by ("UNT 18429")
PA_STREAM_CODES = "https://gis.dep.pa.gov/depgisprd/rest/services/CleanWater/WQDS_StreamsHistoric/MapServer/0"
PA_RULES = os.path.normpath(os.path.join(NATIONAL, "..", "..", "seed", "padep", "ch93_rules.csv"))   # in git; its README
PA_WILD_CANDIDATES = ("https://www.pa.gov/content/dam/copapwp-pagov/en/fishandboat/documents/fishing/all-about-fish/"
                      "catch-pa-fish/trout/wildtroutstreamsbeingconsidered.pdf")
# Chapter 93's uses that name trout (25 Pa. Code 93.3: cold water fishes "including the family Salmonidae", trout
# stocking): designated trout water; the warm-water ones are left out
PA_TROUT_USES = r"\b(?:CWF|EV|TSF)\b"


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


PFBC_SCHEDULE = "https://fbweb.pa.gov/TroutStocking/Home/Secondpage"
PFBC_SEED = os.path.normpath(os.path.join(NATIONAL, "..", "..", "seed", "pfbc"))      # data/seed/pfbc (in git)
_pfbc_seeds = {}


def _pfbc_seed(year, county):
    """A season's stockings in a county from data/seed/pfbc/pfbc_schedule_<year>.csv (its README): the fallback when
    PFBC's schedule can be read neither live nor from netfetch's copy. None where the file has no such season."""
    if year not in _pfbc_seeds:
        f = os.path.join(PFBC_SEED, f"pfbc_schedule_{year}.csv")
        _pfbc_seeds[year] = pd.read_csv(f, dtype=str, keep_default_na=False) if os.path.exists(f) else None
    t = _pfbc_seeds[year]
    if t is None:
        return None
    t = t[t.county.str.lower() == str(county).lower()]
    return {"rows": [dict(county=r.county, water=r.water, section=r.section, week=r.week == "1", date=r.date,
                          species=[x.strip() for x in r.species.split(",") if x.strip()], meet=r.meet, hatchery=r.hatchery,
                          regulation=r.regulation, upper=r.upper, lower=r.lower, ll=[x for x in (r.upper_ll, r.lower_ll) if x])
                     for r in t.itertuples()]}


def _pfbc_parse(t, county):
    """The stockings of one county's schedule page: water, section, date ("YYYY-MM-DD"; a "week of" date as given),
    week (True for a week), species, meeting place, hatchery, regulation, the section's limits and their lat/long."""
    t = re.sub(r"<style.*?</style>|<script.*?</script>", "", t, flags=re.S)
    L = [l.strip() for l in html.unescape(re.sub(r"<[^>]+>", "\n", t)).splitlines() if l.strip()]
    head = lambda i: (re.match(r"^(.+),(\d+)$", L[i]) and i + 1 < len(L)
                      and re.match(r"^(WeekOf|Week Of|Date)\s*:\s*(\d{2})-(\d{2})-(\d{4})", L[i + 1]))
    out, i = [], 0
    while i < len(L):
        if not head(i):
            i += 1
            continue
        m, d = re.match(r"^(.+),(\d+)$", L[i]), re.match(r"^(WeekOf|Week Of|Date)\s*:\s*(\d{2})-(\d{2})-(\d{4})", L[i + 1])
        r = dict(county=county, water=m.group(1).strip(), section=m.group(2), week="eek" in d.group(1),
                 date=f"{d.group(4)}-{d.group(2)}-{d.group(3)}", species=[], ll=[])
        j = i + 2
        while j < len(L) and not head(j):
            k = L[j]
            if k == "Species Stocked:":
                j += 1
                while j < len(L) and not L[j].endswith(":"):
                    if L[j] not in ("Trout Image", "X", "Print Results"):
                        r["species"].append(L[j].lower())
                    j += 1
                continue
            for lab, key in (("Meeting Place:", "meet"), ("Hatchery:", "hatchery"), ("Regulation:", "regulation"),
                             ("Upper Limit:", "upper"), ("Lower Limit:", "lower")):
                if k == lab and j + 1 < len(L) and not L[j + 1].endswith(":"):
                    r[key] = L[j + 1]
            if k == "Lat & Long:" and j + 1 < len(L):
                r["ll"].append(L[j + 1])
            j += 1
        out.append(r)
        i = j
    return out


def _pfbc_dated(counties):
    """PFBC's trout stocking schedule (fbweb.pa.gov/TroutStocking): this year's stockings in each county, by date or
    week, read a county a request a few seconds apart, kept a week (netfetch.fresh_copy) and each year's last read kept
    for good: PFBC shows only the current season, so a year's copy is its only record once the next season replaces it.
    Where a season can be read neither live nor from that copy, the copy in data/seed/pfbc (_pfbc_seed).
    {"<water key>|<section>": {"<county>": dict(n, last, last_words, hs, year)}} for the newest year with stockings; every
    stocking of every year read goes to stock_events (_events). By county (_pfbc_of): the section numbers start anew on
    each water, so "Laurel Run, section 2" is five creeks of five counties, whose stockings were added up until
    2026-12-28; and each county a section touches lists all of its stockings (Allegheny River 5: Potter's two and
    McKean's are the same two), which were counted twice."""
    out, years = {}, {}
    for c in counties:
        for y in range(THIS_YEAR - 10, THIS_YEAR + 1):
            key = f"pfbc-schedule-{y}-{_wkey(c).replace(' ', '-')}"
            d = netfetch.fresh_copy(key, 7 if y == THIS_YEAR else 10 ** 6)
            if d is not None and not d.get("rows"):      # an empty copy says nothing (Philadelphia's, with 8 stockings,
                d = None                                 # from a minute the server answered none: 2026-12-17)
            if d is None and y == THIS_YEAR:
                def fetch_(c=c, y=y):
                    time.sleep(3)
                    r = netfetch.fetch("POST", PFBC_SCHEDULE, headers=UA, timeout=(20, 180), json={
                        "County": c, "StartDate": f"01/01/{y}", "EndDate": f"12/31/{y}", "PageNumber": "", "Water": "",
                        "Season": ""})
                    if "Stocking Search Results" not in r.text:
                        raise RuntimeError(f"PFBC's schedule for {c} County: no results page")
                    return {"rows": _pfbc_parse(r.text, c)}
                try:
                    d = netfetch.last_good(key, fetch_, f"PFBC's stocking schedule ({c} County, {y})", grows=True)
                except netfetch.NetworkDown as e:      # the seed is the copy at hand; with none, the drop stops the step
                    d = _pfbc_seed(y, c)
                    if d is None:
                        raise
                    print(f"NOTE: PFBC's stocking schedule for {c} County not read ({netfetch._short(e)}); "
                          f"the season's seed copy is used (data/seed/pfbc)")
                except (RuntimeError, requests.RequestException, ValueError) as e:
                    d = _pfbc_seed(y, c)
                    print(f"NOTE: PFBC's stocking schedule for {c} County not read ({netfetch._short(e)})"
                          + ("; the season's seed copy is used (data/seed/pfbc)" if d else ""))
            if not (d or {}).get("rows"):            # a season this machine never read, or read as empty: the seed copy, if any
                d = _pfbc_seed(y, c) or d
            for r in (d or {}).get("rows", []):
                _events.append(dict(state="PA", source="PFBC's stocking schedule", water=r["water"],
                                    where=f"section {r['section']}: {r.get('upper', '')} to {r.get('lower', '')}".strip(),
                                    date=r["date"], species=", ".join(r["species"]), number=np.nan, place=f"{c} County"))
                years.setdefault((f"{_wkey(r['water'])}|{r['section']}", _tkey(c)), {}).setdefault(int(r["date"][:4]), []).append(r)
    for (k, c), by in years.items():
        y = max(by)
        dates = sorted(r["date"] for r in by[y])
        out.setdefault(k, {})[c] = dict(n=len(dates), last=dates[-1], year=y, hs=_halfmonths(dates),
                                        last_words=pd.Timestamp(dates[-1]).strftime("%b %-d, %Y")
                                        + (" (week of)" if any(r["week"] and r["date"] == dates[-1] for r in by[y]) else ""),
                                        limits={(r.get("upper", ""), r.get("lower", "")) for r in by[y]})
    return out


def _pfbc_of(dd, water, section, county):
    """(the schedule's stockings of one section of PFBC's layer (_pfbc_dated's dict), None where the schedule has none;
    why not, where it has the water and section in other counties alone and they are not one water). The section's own
    county; else, where that county doesn't list it, the one section the others list (one county, or the same limits)."""
    by = dd.get(f"{_wkey(water)}|{section}") or {}
    d = by.get(_tkey(re.sub(r"(?i)\s+county$", "", str(county or ""))))
    if d or not by:
        return d, ""
    if len(by) == 1 or len(set().union(*(x["limits"] for x in by.values()))) == 1:
        return next(iter(by.values())), ""
    return None, f"in {len(by)} other counties: " + ", ".join(sorted(c.title() for c in by))


def _pa_wild_candidates():
    """PFBC's "Streams Being Considered for Wild Trout Designation" (a PDF list: each stream its survey found wild
    trout in, with the sample date and the site's coordinates, not yet on the wild trout lists; 528 streams, 1976-2026):
    a trout record at each site (2026-12-10: 386 of them in central_pa, on no list the map read)."""
    key = "pa-wild-trout-candidates"
    try:
        d = netfetch.fresh_copy(key, 30) or netfetch.last_good(key, lambda: {"text": "\n".join(
            pg.extract_text() or "" for pg in __import__("pypdf").PdfReader(io.BytesIO(netfetch.get(
                PA_WILD_CANDIDATES, headers=UA, timeout=(20, 180)).content)).pages)}, "PFBC's streams being considered for wild trout")
    except netfetch.NetworkDown:
        raise
    except (requests.RequestException, ValueError, ImportError) as e:
        print(f"NOTE: PFBC's streams being considered for wild trout not read ({netfetch._short(e)})")
        return []
    ROW = re.compile(r"^(.+?)\s+(\d{1,2}/\d{1,2}/\d{4})\s+(\d{2}\.\d+)\s+(-\d{2}\.\d+)\s+(\d{1,2}/\d{1,2}/\d{4})")
    STREAM = r"\b(?:Creek|Run|Branch|River|Brook|Fork|Hollow|Spring|Gap|Kill|Draft|Lick|State)\b(?:\s*\([^)]*\))?"
    rows = []
    for ln in d["text"].splitlines():
        m = ROW.match(ln.strip())
        if not m:
            continue
        head = m.group(1).split(None, 1)[1] if len(m.group(1).split()) > 1 else m.group(1)   # less the county
        water = head
        for e in [x.end() for x in re.finditer(STREAM, head)]:      # the water ends at its first stream word, unless
            w_ = head[:e].strip()                                       # that leaves a bare "East Branch", "North Fork"
            if head[e:].strip() and not re.fullmatch(r"(?:East|West|North|South|Middle|Little|Right|Left)\s+(?:Branch|Fork|Run)", w_):
                water = w_
                break
        rows.append(dict(water=water, year=int(m.group(2)[-4:]), lat=float(m.group(3)), lon=float(m.group(4)),
                         label=f"PFBC survey {m.group(2)[-4:]}: wild trout (stream being considered for wild trout designation)"))
    if not rows:
        return []
    t = pd.DataFrame(rows)
    g = gpd.GeoDataFrame(t, geometry=gpd.points_from_xy(t.lon, t.lat), crs=4326).to_crs(CRS)
    g = g[g.intersects(_area_u)]
    if not len(g):
        return []
    return [_ev(g, "PFBC survey", g.water, g.year.values, True, g.label.values, lake=False)]


def _pa_rules(c, x):
    """Chapter 93's final rules that DEP's designated-use layer doesn't hold yet (data/seed/padep/ch93_rules.csv; the
    layer was last edited in March 2024, 56 Pa.B. 4034 gave 98 streams High Quality in July 2026): c, the layer's
    features, with the rule's use where it ranks above the layer's, and a column `rule` naming the rule ("" elsewhere).
    A feature is in a rule when it is
      * on the line of a stream the rule names from source to mouth, by DEP's stream code (never one of another name), or
      * in a listed basin: DEP's existing-use layer marks what the rule was made from ("Designated Class A Wild Trout"),
        and such features joined to one on a listed stream are that stream's basin.
    Once DEP's layer holds a rule, its uses rank no higher and nothing changes."""
    c = c.assign(rule="")
    if not len(c) or not os.path.exists(PA_RULES):
        return c
    r = pd.read_csv(PA_RULES, dtype=str)
    s = _try("pa_ch93_rule_streams", PA_STREAM_CODES, where="WRDS IN (%s)" % ",".join(sorted({str(int(k)) for k in r.code})),
             fields="WRDS")
    if not len(s):
        return c
    s["code"] = s.WRDS.astype(int).astype(str).str.zfill(5)
    key = lambda n: _wkey(n).replace(" ", "")      # (the rule's Silver Mill Hollow Run is the layer's Silvermill Hollow Run)
    names = x.assign(k=x.GNIS_NAME.fillna("").map(key)) if len(x) else x
    basin = names[names.QUALIFIER.fillna("").str.contains("Designated Class A", case=False)].reset_index(drop=True) if len(x) else x
    group = _joined(basin) if len(basin) else None
    ckey = c.GNIS_NAME.fillna("").map(key)
    rank = lambda u: ("EV" in u) * 3 or ("HQ" in u) * 2 or 1
    old = c.USE_DESCRIPTION.fillna("").map(lambda u: u.split("(")[0].strip())
    words = {str(u).split("(")[0].strip(): u for q in (x, c) if len(q) for u in q.USE_DESCRIPTION.dropna()}   # "HQ-CWF(High ..."
    for (rule, day, now), g in r.groupby(["rule", "date", "now"], sort=False):
        hit = pd.Series(False, index=c.index)
        for e in g.itertuples():
            ln = s[s.code == e.code]
            if not len(ln):
                continue
            k = "" if e.stream.startswith("UNT ") else key(e.stream)
            if e.line == "whole":
                near = c.index[c.intersects(ln.union_all().buffer(60))]
                # (DEP's codes name hollows and runs that the NHD names of the layer leave blank)
                near = near[ckey[near].isin({"", k}).values]
                hit[near[_share_near(c.loc[near], ln, 60) >= 0.8]] = True
            if group is not None:
                near = basin.index[basin.intersects(ln.union_all().buffer(90))]
                near = near[basin.k[near].isin({"", k}).values]
                got = set(group[near[_share_near(basin.loc[near], ln, 90) >= 0.8]])
                if got:
                    b = basin[group.isin(got)]
                    near = c.index[c.intersects(b.union_all().buffer(5))]
                    hit[near[_share_near(c.loc[near], b, 5) >= 0.8]] = True
        up = hit & (old.map(rank) < rank(now))
        c.loc[up, "USE_DESCRIPTION"] = words.get(now, now)
        c.loc[up, "rule"] = f"{rule}, {pd.Timestamp(day):%B} {pd.Timestamp(day).day}, {pd.Timestamp(day).year}"
    print(f"Chapter 93 rules newer than DEP's layer: {int((c.rule != '').sum())} of its {len(c)} streams in the area take the rule's use")
    return c


def _share_near(g, lines, d):
    """The share of each line of g (its points every 20 m) within d meters of `lines`."""
    if not len(g):
        return np.zeros(0)
    z = lines.union_all().buffer(d)
    shapely.prepare(z)
    return np.array([shapely.contains_xy(z, *np.array([v.interpolate(t).coords[0] for t in np.linspace(0, v.length, max(3, int(v.length // 20)))]).T).mean()
                     for v in g.geometry])


def _joined(g):
    """A number for each line of g: lines that touch (within 5 m), directly or through others, share it."""
    i, j = g.sindex.query(g.buffer(5).values, predicate="intersects")
    m = coo_matrix((np.ones(len(i)), (i, j)), shape=(len(g), len(g)))
    return pd.Series(connected_components(m, directed=False)[1], index=g.index)


def _pa():
    _west("PA")
    ev, wa = [], []
    _pa_more()           # PFBC's other stocking layers, lists, forms and archive: read by _settle
    a = fetch("pa_class_a_pfbc", PA_CLASS_A, fields="WtrName,Fishery")
    if len(a):
        # Fishery: "Brown", "Brook", "Mixed Brook/Brown", "Wild Brown Trout Fishery"
        fish = a.Fishery.fillna("").str.replace(r"(?i)^wild\s+|\s*trout fishery$", "", regex=True).str.strip().str.lower()
        wa.append(_waters(a, a.WtrName, ["Class A wild trout stream" + (f" ({f_} trout)" if f_ else "") + " (PFBC)"
                                         for f_ in fish], brook=fish.str.contains("brook").values))
    # PA DEP's Chapter 93 designated uses (2026-12-10): a stream designated for cold water fishes (CWF, HQ-CWF, EV) or
    # trout stocking (TSF, HQ-TSF) is designated trout water; and its existing uses where DEP has evaluated a stream
    # (HQ or EV, with the qualifier that earned it: "Class A wild trout")
    c = _try("pa_ch93_trout", PA_CH93, where="USE_DESCRIPTION LIKE '%CWF%' OR USE_DESCRIPTION LIKE '%EV(%' OR "
              "USE_DESCRIPTION LIKE '%TSF%'", fields="GNIS_NAME,USE_DESCRIPTION")
    x = _try("pa_ch93_existing", PA_CH93_EXIST, fields="GNIS_NAME,USE_DESCRIPTION,QUALIFIER")
    if len(c):
        c = _pa_rules(c[c.USE_DESCRIPTION.fillna("").str.contains(PA_TROUT_USES)], x)
        lab = [f"Designated use {str(u).split('(')[0].strip()}: {str(u).split('(')[-1].rstrip(')').lower()} (PA DEP Chapter 93"
               + (f"; {r_}" if r_ else "") + ")" for u, r_ in zip(c.USE_DESCRIPTION, c.rule)]
        # trout stocking (TSF), and plain cold water fishes (CWF: the default use of most of Pennsylvania's streams, no
        # sign that trout live there; the overview, 2026-12-10): classes, not wild trout
        tsf = (c.USE_DESCRIPTION.fillna("").str.contains(r"\bTSF\b")
               | c.USE_DESCRIPTION.fillna("").str.match(r"^CWF\b")).values
        wa.append(_waters(c[~tsf], c.GNIS_NAME.fillna("")[~tsf], [l_ for l_, k_ in zip(lab, tsf) if not k_]))
        _class_waters(c[tsf], c.GNIS_NAME.fillna("")[tsf], [l_ for l_, k_ in zip(lab, tsf) if k_])
    if len(x):
        x = x[x.USE_DESCRIPTION.fillna("").str.contains(r"\b(?:CWF|EV)\b")]
        # plain CWF is a class, as the designated one is (the overview, 2026-12-10)
        pc = x.USE_DESCRIPTION.fillna("").str.match(r"^CWF\b").values
        _class_waters(x[pc], x.GNIS_NAME.fillna("")[pc], [f"Existing use CWF (PA DEP Chapter 93)"] * int(pc.sum()))
        x = x[~pc]
        wa.append(_waters(x, x.GNIS_NAME.fillna(""), [f"Existing use {str(u).split('(')[0].strip()}"
                                                    + (f": {str(q).strip().lower()}" if isinstance(q, str) and q.strip() else "")
                                                    + " (PA DEP Chapter 93)" for u, q in zip(x.USE_DESCRIPTION, x.QUALIFIER)],
                          brook=x.QUALIFIER.fillna("").str.contains("brook", case=False).values))
    ev += _pa_wild_candidates()
    wt = _try("pa_wilderness", f"{PFBC}/WildernessTroutStreams/MapServer/0", fields="WtrName,SecNum")
    if len(wt):
        # trout found on 0.54 times as many of their reaches as on the existing designations, and every one is wild trout
        # water the PFBC lists already (2026-12-10): a class (the popup's Water class line), no score
        _class_waters(wt, wt.WtrName, "Wilderness trout stream: wild brook trout (PFBC)")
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
        _whole["PA"] = int(yr)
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
        # PFBC's stocking schedule, by date (_pfbc_dated): each section's dates this year give its season (hs) and its
        # last stocking; every stocking of every year read is kept (stock_events)
        # (the layer writes " Union" for some reaches, and the schedule knows no such county: none of Penns, Buffalo and
        # White Deer creeks' stockings in Union County had a date until 2026-12-25)
        dd = _pfbc_dated(sorted(set(s["County"].dropna().astype(str).str.strip()) - {""}) if "County" in s else [])
        got_ = [_pfbc_of(dd, w_, k_, c_) for w_, k_, c_ in zip(s.WtrName, sec_, s["County"] if "County" in s else sec_)]
        sched = [d_ for d_, _ in got_]
        left = [f"{w_} section {k_}, {c_} County ({y_})" for w_, k_, c_, (_, y_) in zip(s.WtrName, sec_, s["County"] if "County" in s else sec_, got_) if y_]
        if dd:
            print(f"PFBC's stocking schedule: {sum(d_ is not None for d_ in sched)} of {len(s)} stocked sections have their dates"
                  + (f"; {len(left)} NOT TOLD which county's stockings are theirs: " + "; ".join(left) if left else ""))
        _stocked(s, s.WtrName, np.where(dh_, "PA:DH", "PA:stocked"),
                 [f"stocked with trout in {int(y_)}" + (f" ({w_})" if w_ else "") + (f"; {r_}" if r_ and r_ != "Stocked Trout Water" else "")
                  + (f"; on PFBC's {d_['year']} schedule {d_['n']}x, the last on {d_['last_words']}" if d_ else "")
                  + " (PFBC)" for y_, w_, r_, d_ in zip(y, what, reg, sched)], dh=dh_.values,
                 last=[d_["last"] if d_ else None for d_ in sched], hs=[d_["hs"] if d_ else None for d_ in sched],
                 fish=n_.where(n_ > 0).values, fish_year=y.values, fish_kind="planned", fish_mi=mi_.where(mi_ > 0).values,
                 fish_key=("PA|" + s.WtrName.astype(str) + "|" + sec_ + ("|" + s["County"].astype(str) if "County" in s else "")).values)
    k = fetch("pa_stocked_lakes", f"{PFBC}/PFBC_Stocked_Trout_Waters/MapServer/5", fields="WtrName,GNIS_NAME")
    if len(k):
        ev.append(_ev(k, "PFBC stocking", k.WtrName.fillna(k.GNIS_NAME), THIS_YEAR, True,
                      "on PFBC's list of trout-stocked lakes (approved trout waters)", lake=True))
    return ev, wa


# ---- Delaware ----
DE = "https://enterprise.firstmap.delaware.gov/arcgis/rest/services/Society/DE_Fishing_Access/FeatureServer/1"
def _de():
    _west("DE")
    _de_more()          # Delaware's licence counts and news posts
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


def _statewide(key, url, here, **kw):
    """A state's whole map of its stocked waters, for placing its per-water report: a water whose section lies outside the
    study area is there, not on a creek of its name inside it. `here`, its part in the study area, where it can't be read."""
    try:
        g = fetch(key, url, whole=True, **kw)
        return (g, True) if len(g) else (here, False)
    except netfetch.NetworkDown as e:
        if not netfetch.source_out(e):
            raise
    except (RuntimeError, requests.RequestException, KeyError, ValueError) as e:
        print(f"NOTE: {key} not read ({netfetch._short(e)}); the map's own part of it is used")
    return here, False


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
def _nc_dated(pmtw=None):
    """NCWRC's trout stocking schedule (its public report: each Hatchery Supported water by county, the day of each
    month April-December it is stocked; no counts or species; 2026 cut back for the Setzer hatchery's renovation), the
    dates up to today, each water on NCWRC's own stocked section of its name in its county (pmtw: its map of Hatchery
    Supported and Delayed Harvest waters: name, extent, geometry), else on NHD's creek of its name there. The report's PDF runs some words together
    ("LINVILLERIVER"): a name is matched to NHD's spelling without spaces."""
    # (ncpaws.org's robots.txt refuses Claude's agents by name: read from the file the user saves)
    fs = sorted(glob.glob(f"{userfiles.folder('NC', 'stocking-schedule')}/*.pdf"), key=os.path.getmtime)
    if not fs:
        return []
    import pypdf
    d = {"pages": [pg.extract_text(extraction_mode="layout") or "" for pg in pypdf.PdfReader(fs[-1]).pages]}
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
            water = spelled.get(re.sub(r"[^a-z]", "", plain.lower()), re.sub(r"\s+", " ", plain).title())
            for x, day in days:
                mon = min(cols, key=lambda c: abs(c[0] - x))[1]
                try:
                    dd = dt.date(int(my.group(1)), mon, day)
                except ValueError:
                    continue
                if dd <= today:
                    rows.append(dict(date=dd.isoformat(), where=(water + " " + " ".join(re.findall(r"\(.*?(?:\)|$)", re.sub(r"\s+", " ", nm).title()))).strip(), water=water,
                                     county=[mc.group(1).strip().title()]))
    if not rows:
        return []
    t = pd.DataFrame(rows).assign(geometry=None, towns=[[]] * len(rows), species="", number=np.nan)
    return _dated(t, "37", "NC:HS", "NCWRC's trout stocking schedule (per water, planned dates)", "NCWRC", "NCWRC stocking",
                  planned=True, sections=pmtw)



# ---- North Carolina: the rest of NCWRC's and the Cherokee's stocking records (2026-12-10) ----
# NC's weekly and daily schedule pages (ncpaws.org) and NC's RSReports are barred to Claude agents by robots.txt (2026-12-15):
# not read here; needs_user in the inventory.
NC_DH_PAGE = "https://www.ncwildlife.gov/delayed-harvest-schedule"
NC_WARM_LIST = "https://files.nc.gov/nc-wildlife/2026-02/WarmwaterStocking2026-formatted_2.csv"
NC_WARM_SUM = "https://files.nc.gov/nc-wildlife/2026-02/WarmwaterSummary2026-formatted.csv"
NC_WINTER = "https://www.ncwildlife.gov/{y}-winter-trout-stocking-schedule/open"
NC_PAGES = {"landing": "https://www.ncwildlife.gov/fishing/hatcheries-and-stocking-public-waters",
            "cherokee": "https://fishcherokee.com/services/stocking-information/",
            "renovation": "https://www.ncwildlife.gov/news/press-releases/2026/01/27/update-state-hatchery-renovations-and-impacts-2026-trout-stocking-schedule"}


def _nc_get(url, what, **kw):
    time.sleep(3)
    r = netfetch.request("GET", url, headers=UA, timeout=(20, 180), **kw)
    if r.status_code == 404:
        return None
    if r.status_code != 200:
        raise RuntimeError(f"{what}: HTTP {r.status_code}")
    return r


def _nc_dh():
    """NCWRC's delayed harvest schedule page: the month's table (county, stream, day of the month)."""
    def get_():
        r = _nc_get(NC_DH_PAGE, "NCWRC's delayed harvest schedule")
        x = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>|<style.*?</style>", "", r.text, flags=re.S))))
        m = re.search(r"([A-Z][a-z]+) (20\d\d) Delayed Harvest Schedule", x)
        rows = []
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", r.text, re.S):
            c = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", q))).strip() for q in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            if len(c) >= 3 and c[2].isdigit():
                rows.append(dict(county=c[0], water=c[1], day=int(c[2])))
        return {"month": m.group(1) if m else "", "year": int(m.group(2)) if m else THIS_YEAR, "rows": rows}
    d = _kept(f"nc-dh-{dt.date.today():%Y-%m}", get_, "NCWRC's delayed harvest schedule", 7) or {}
    try:
        mon = dt.datetime.strptime(str(d.get("month", ""))[:3], "%b").month
    except ValueError:
        mon = None
    for r in d.get("rows", []):
        if mon:
            try:
                when = dt.date(d["year"], mon, r["day"])
            except ValueError:
                continue
            _events.append(dict(state="NC", source="NCWRC's delayed harvest schedule", water=r["water"], where=f"{r['county']} County",
                                date=when.isoformat(), species="trout", number=np.nan, status="planned" if when >= dt.date.today() else "actual"))


def _nc_warm():
    """NCWRC's warmwater stocking list by district (county, lake or stream, species, size, number) and its summary by district."""
    import csv as csv_
    def csv_get(url, what):
        def g():
            r = _nc_get(url, what)
            return {"rows": list(csv_.DictReader(io.StringIO(r.content.decode("utf-8-sig", "replace"))))} if r else {"rows": []}
        return g
    d = _kept("nc-warm-list-2026", csv_get(NC_WARM_LIST, "NCWRC's warmwater stocking list"), "NCWRC's warmwater stocking list (2026)", 30)
    for r in (d or {}).get("rows", []):
        if r.get("LAKE OR STREAM", "").strip("() ").lower() in ("", "none"):
            continue
        _events.append(dict(state="NC", source="NCWRC's warmwater stocking list by district (2026 requests)", water=r["LAKE OR STREAM"].title(),
                            where=f"{r['COUNTY']} County, district {r['District']}: {r.get('LOCATION', '')[:120]}".strip(), date=str(THIS_YEAR),
                            species=f"{r.get('SP', '')} {r.get('SIZE', '')}".strip(), number=pd.to_numeric(str(r.get("NUMBER", "")).replace(",", ""), errors="coerce"),
                            status="planned"))
    d = _kept("nc-warm-summary-2026", csv_get(NC_WARM_SUM, "NCWRC's warmwater stocking summary"), "NCWRC's warmwater stocking summary (2026)", 30)
    for r in (d or {}).get("rows", []):
        _plans.append(dict(state="NC", source="NCWRC warmwater stocking summary", year=THIS_YEAR, water="", where=" | ".join(f"{k}: {v}" for k, v in r.items() if v)[:300],
                           program="warmwater summary by district", window="", flags="", species=""))


def _nc_winter():
    """NCWRC's winter trout stocking schedules for small impoundments (a PDF each year from 2022; the county's water and day)."""
    import io as io_, pypdf
    for y in range(2022, THIS_YEAR + 1):
        def get_(y=y):
            r = _nc_get(NC_WINTER.format(y=y), f"NCWRC's winter trout stocking schedule {y}")
            if r is None or "pdf" not in r.headers.get("content-type", ""):
                return {"rows": []}
            t = "\n".join(pg.extract_text() or "" for pg in pypdf.PdfReader(io_.BytesIO(r.content)).pages)
            return {"rows": [m.groups() for m in re.finditer(r"^\W*([A-Z][A-Za-z ]+?) County,\s*(.+?),\s*(\d{1,2}/\d{1,2})\s*$", t, re.M)]}
        d = _kept(f"nc-winter-{y}", get_, f"NCWRC's winter trout stocking schedule ({y})", 10 ** 6 if y < THIS_YEAR else 7)
        for c, w, md in (d or {}).get("rows", []):
            mo, da = map(int, md.split("/"))
            try:
                when = dt.date(y, mo, da)
            except ValueError:
                continue
            _events.append(dict(state="NC", source="NCWRC's winter trout stocking schedule (small impoundments)", water=re.sub(r"\s+", " ", w).strip(),
                                where=f"{c.strip()} County", date=when.isoformat(), species="trout", number=np.nan,
                                status="planned" if when >= dt.date.today() else "actual"))


def _nc_layers():
    """NCWRC's hatcheries and depots (an ArcGIS Online item), the Cherokee fish stocking service and the 'Primary
    Stocking Locations' service: each feature a stock_plans row (the stocking service holds no features: noted)."""
    try:
        h = netfetch.last_good("nc-hatcheries", lambda: netfetch.fetch(
            "GET", "https://services1.arcgis.com/YfqBAUM5nWR3yhGP/arcgis/rest/services/WRC_Depots_EduCenters_Hatcheries/FeatureServer/0/query",
            params={"where": "1=1", "outFields": "FacType,FacName,City", "f": "json"}, headers=UA, timeout=60).json()["features"],
                              "NCWRC's hatcheries")
        _plans.extend(dict(state="NC", source="NCWRC hatcheries, depots and education centers", year=THIS_YEAR, water=f["attributes"]["FacName"],
                           where=f"{f['attributes']['City']}", program=f["attributes"]["FacType"], window="", flags="", species="") for f in h)
        p = netfetch.last_good("nc-primary-stocking", lambda: netfetch.fetch(
            "GET", "https://services.arcgis.com/IT5YbezrAr6F9SXt/arcgis/rest/services/Primary_Stocking_Locations/FeatureServer/0/query",
            params={"where": "1=1", "outFields": "Name,Location,LAT,LON", "f": "json"}, headers=UA, timeout=60).json()["features"],
                              "the Primary Stocking Locations service")
        _plans.extend(dict(state="NC", source="Primary Stocking Locations service", year=THIS_YEAR, water=str(f["attributes"].get("Name") or ""),
                           where=str(f["attributes"].get("Location") or "").strip(), program="stocking location (point)", window="", flags="", species="")
                      for f in p)
    except (requests.RequestException, RuntimeError, ValueError, KeyError):
        pass


def _nc_pages():
    """The NCWRC landing page for hatcheries and stocking, the 2026 hatchery-renovation notice and the Cherokee
    stocking page (pounds by month): their lines kept as stock_plans rows."""
    for k, url in NC_PAGES.items():
        def get_(url=url, k=k):
            r = _nc_get(url, f"the {k} page")
            return {"lines": _page_lines(r.text) if r else []}
        d = _kept(f"nc-page-{k}", get_, f"the {k} page", 30)
        for l in (d or {}).get("lines", []):
            _plans.append(dict(state="NC", source=f"NC stocking page: {k}", year=THIS_YEAR, water="", where=l[:300], program="text",
                               window="", flags="", species=""))


def _nc_more():
    for fn in (_nc_dh, _nc_warm, _nc_winter, _nc_layers, _nc_pages):
        try:
            fn()
        except netfetch.NetworkDown:
            raise
        except Exception as e:                           # noqa: BLE001 (one source's fault doesn't stop the others)
            print(f"NOTE: NC's {fn.__name__[4:]} not read ({type(e).__name__}: {str(e)[:100]})")


def _nc():
    ev, wa = [], []
    _nc_more()          # NCWRC's weekly, daily, delayed harvest, warmwater, winter and landing records: read by _settle
    yr, svc = _ncwrc_newest("Streams")
    s = _try(f"nc_pmtw_streams_{yr}", f"{NCWRC}/{svc}/FeatureServer/0",
             fields="Displ_Name,FIRST_Reg_Name,FIRST_Reg_Descri,FIRST_WRC_CLASS,FIRST_MHTW_City")
    # first the schedule: a reach both read takes its dated stockings (stocked.attrs keeps the first)
    hs_ = s[s.FIRST_WRC_CLASS.fillna("").str.contains("Hatchery Supported|Delayed Harvest", case=False)] if len(s) else s
    ev += _nc_dated(_sections(hs_, hs_.Displ_Name.where(hs_.Displ_Name.fillna("").str.strip().ne(""), hs_.FIRST_Reg_Name),
                              hs_.FIRST_Reg_Descri, dh=hs_.FIRST_WRC_CLASS.str.contains("Delayed", case=False)) if len(hs_) else None)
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



# ---- Tennessee: the rest of TWRA's stocking records (2026-12-10) ----
TWRA_JCR = "https://www.tn.gov/twra/fishing/trout-information-stockings/_jcr_content/contentFullWidth/"
TWRA_DOC = "www.tn.gov/content/dam/tn/twra/documents/fishing/"
TWRA_TROUT_PDFS = ("trout/Trout-Stocking-Schedule-Complete", "trout/Coldwater-Trout_Stocking-Schedule", "trout/winter-trout-schedule",
                   "trout/Trout_Stocking-Report")


class _ArcRefused(netfetch.FetchError):
    """A layer that answers with an ArcGIS error (sent as HTTP 200); `rows` holds the pages read before it."""
    rows = ()


def _arc_rows(url, fields="*", **params):
    """Every feature's attributes of an ArcGIS layer or table, no area filter, paged, straight from the server."""
    out, off = [], 0
    while True:
        r = netfetch.fetch("GET", f"{url}/query", params=dict(where="1=1", outFields=fields, returnGeometry="false", f="json",
                                                              resultOffset=off, resultRecordCount=1000, **params), headers=UA, timeout=90).json()
        if "features" not in r and r.get("error"):
            e = _ArcRefused(f"{url}: {str(r['error'])[:120]}")
            e.rows = out
            raise e
        fs = [f["attributes"] for f in r.get("features", [])]
        out += fs
        if not r.get("exceededTransferLimit") or not fs:
            return out
        off += len(fs)


def _arc_all(url, fields="*", **params):
    """Every feature's attributes of an ArcGIS layer or table, no area filter (small statewide layers), paged. The last
    whole read is kept (netfetch.last_good) and used, with a dated NOTE, when the server doesn't answer: until
    2026-12-24 these layers kept no copy, so with anrmaps.vermont.gov out of reach 11_context stopped central_vt's
    build although every other source had one. A layer that answers with an error and has no copy gives the rows read
    before it (none, for a layer that can't be queried), as before."""
    try:
        return netfetch.last_good(f"arc-{netfetch.key(url, fields, params)}", lambda: _arc_rows(url, fields, **params),
                                  "/".join(url.split("/services/")[-1].split("/")[-3:]))
    except _ArcRefused as e:
        return list(e.rows)


def _tn_json(name, key, what, days):
    def get_():
        r = netfetch.request("GET", f"{TWRA_JCR}{name}.exceldriven.json", headers={**UA, "Accept": "*/*"}, timeout=(20, 120))
        if r.status_code != 200:
            raise RuntimeError(f"{what}: HTTP {r.status_code}")
        return {"rows": r.json().get("data", [])}
    return (_kept(key, get_, what, days) or {}).get("rows", [])


def _kept_days(prefix):
    """The rows of every day's kept copy of a report named for its day (netfetch: <prefix>-YYYY-MM-DD), the oldest first."""
    import gzip, json
    out = []
    for p_ in sorted(glob.glob(f"{netfetch._dir()}/{prefix}-*.json.gz")):
        try:
            with gzip.open(p_, "rt") as f:
                out += json.load(f)["data"]["rows"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return out


def _tn_when(txt):
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", str(txt))
    return dt.date(int(m.group(3)), int(m.group(1)), int(m.group(2))) if m else None


def _tn_schedule():
    """TWRA's trout stocking schedule (its page's table, 700 rows: region, county, location, type, the day, week or months
    of each stocking, species) and its stocking report (the stockings done this season: date, destination, type, species)."""
    today = dt.date.today()
    for r in _tn_json("tn_complex_datatable_1990410459", f"tn-schedule-{today:%Y-%m}", "TWRA's trout stocking schedule", 7):
        r = {k.strip().upper(): str(v).strip() for k, v in r.items()}
        when = _tn_when(r.get("STOCKING DAY")) or _tn_when(r.get("STOCKING WEEK"))
        _events.append(dict(state="TN", source="TWRA's trout stocking schedule", water=r.get("LOCATION", "").title(),
                            where=", ".join(x for x in (r.get("COUNTY", "").title() + " County", r.get("TYPE", ""),
                                                          ("months: " + r["STOCKING MONTHS"]) if r.get("STOCKING MONTHS") else "",
                                                          ("week of " + r["STOCKING WEEK"]) if r.get("STOCKING WEEK") and not when else "",
                                                          ("day: " + r["STOCKING DAY"]) if r.get("STOCKING DAY") and not when else "") if x),
                            date=when.isoformat() if when else str(THIS_YEAR), species=r.get("SPECIES", "").lower(), number=np.nan,
                            status=("planned" if (when or today) >= today else "actual")))
    try:
        rep = _tn_json("tn_complex_datatable", f"tn-report-{today:%Y-%m-%d}", "TWRA's trout stocking report", 1)
    except netfetch.NetworkDown as e:            # (named for the day: today's out of reach left out the whole state, 2026-12-29)
        if not netfetch.source_out(e):
            raise
        print(f"NOTE: TWRA's trout stocking report not read ({netfetch._short(e)}); the days kept before are used")
        rep = []
    # (it shows this season's stockings only: every day's copy kept is read, each stocking once)
    rep = list({(r.get("Stocking Date"), r.get("Destination"), r.get("County")): r for r in _kept_days("tn-report") + rep}.values())
    for r in rep:
        when = _tn_when(r.get("Stocking Date"))
        if when:
            _events.append(dict(state="TN", source="TWRA's trout stocking report", water=str(r.get("Destination", "")).title(),
                                where=f"{str(r.get('County', '')).title()} County; {r.get('Type', '')}", date=when.isoformat(),
                                species=str(r.get("Species", "")).lower() + " trout", number=np.nan, status="actual"))


def _between(water, a, b):
    """NHD's line of a named water between two points on it (a stated section's two ends), None where no one line of it has both."""
    nl = _named_lines()
    x = nl[nl.key == _wkey(water)]
    if not len(x):
        return None
    for g in shapely.get_parts(shapely.line_merge(shapely.union_all(x.geometry.values))):
        if g.distance(a) < ONE_CREEK_M and g.distance(b) < ONE_CREEK_M:
            return substring(g, *sorted((g.project(a), g.project(b))))
    return None


def _town_stocking():
    """The waters a town or city stocks itself, on no list of its state (data/seed/<its state>/town_stocking.csv: the town's page, the day it
    was read, the section's two ends and where they come from). Gatlinburg's own hatchery stocks the West Prong Little Pigeon
    River every Thursday."""
    seeds = sorted(glob.glob(os.path.join(ROOT, "data", "seed", "*", "town_stocking.csv")))
    for x in (x for f in seeds for x in pd.read_csv(f).itertuples()):
        a, b = gpd.GeoSeries(gpd.points_from_xy([x.lon0, x.lon1], [x.lat0, x.lat1]), crs=4326).to_crs(CRS)
        if not a.intersects(_area_u) and not b.intersects(_area_u):
            continue
        _plans.append(dict(state=x.state, source=f"{x.agency}'s trout stocking", year=int(x.year), water=x.water, where=f"{x.county} County; {x.where}",
                           program=x.how_often, window="", flags="", species=x.species, geometry=_between(x.water, a, b)))


def _tn_pdfs():
    """TWRA's trout schedule PDFs (gone from tn.gov: the Internet Archive's copies, text lines kept) and its warmwater
    stocking reports 2022-2025 (water body, species, number, date: parsed into stockings)."""
    import io as io_, pypdf
    def arch(path):
        def g():
            time.sleep(4)
            cdx = netfetch.request("GET", "http://web.archive.org/cdx/search/cdx", params={"url": TWRA_DOC + path + ".pdf", "output": "json", "fl": "timestamp",
                                                                                         "filter": "statuscode:200", "limit": 1, "sort": "reverse"}, headers=UA, timeout=90).json()
            if len(cdx) < 2:
                return {"text": ""}
            time.sleep(4)
            r = netfetch.request("GET", f"{WAYBACK}/web/{cdx[1][0]}id_/https://{TWRA_DOC}{path}.pdf", headers=UA, timeout=(20, 180))
            if r.status_code != 200 or "pdf" not in r.headers.get("content-type", ""):
                return {"text": ""}
            return {"ts": cdx[1][0], "text": "\n".join(pg.extract_text(extraction_mode="layout") or "" for pg in pypdf.PdfReader(io_.BytesIO(r.content)).pages)}
        return g
    for path in TWRA_TROUT_PDFS:
        d = _kept("tn-pdf-" + re.sub(r"\W", "-", path), arch(path), f"TWRA's {path.split('/')[-1]} PDF (Internet Archive)", 10 ** 6) or {}
        for l in (re.sub(r"\s{2,}", " | ", x.strip()) for x in d.get("text", "").splitlines() if x.strip()):
            _plans.append(dict(state="TN", source=f"TWRA {path.split('/')[-1]} (Internet Archive {d.get('ts', '')[:8]})", year=int(d.get("ts", "0000")[:4] or THIS_YEAR),
                               water="", where=l[:300], program="text", window="", flags="", species=""))
    for y in (2022, 2023, 2024, 2025):
        d = _kept(f"tn-warmwater-{y}", arch(f"warmwater/TWRA-TN-Warmwater-Stocking-Report-{y}"), f"TWRA's warmwater stocking report {y} (Internet Archive)", 10 ** 6) or {}
        water, ws = "", None
        for l in d.get("text", "").splitlines():
            if "WATER BODY" in l and "SPECIES" in l:
                ws = l.index("SPECIES")                      # the species column's place: the water body is to its left
                continue
            m = re.match(r"^([A-Za-z][A-Za-z /\-]+?)\s{2,}([\d,]+)\s{2,}(\d{2}/\d{2}/\d{4})\s*$", l[ws - 3:].strip() if ws else "") if ws else None
            if m:
                water = l[:ws - 3].strip() or water
                when = pd.to_datetime(m.group(3), format="%m/%d/%Y", errors="coerce")
                _events.append(dict(state="TN", source=f"TWRA's warmwater stocking report {y}", water=water.title(), where="", date=when.strftime("%Y-%m-%d") if pd.notna(when) else str(y),
                                    species=m.group(1).strip().lower(), number=pd.to_numeric(m.group(2).replace(",", ""), errors="coerce"), status="actual"))


def _tn_layers():
    """TWRA's statewide small layers: the tailwater trout lines (species, season, dam), hatcheries, the 2016 stocking sites
    (a winter's trout counts by site), the lake sturgeon and alligator gar stocking records, and the Dale Hollow hatchery page."""
    B = TWRA
    for r in _arc_all(f"{B}/Tailwater_Trout/FeatureServer/0"):
        _plans.append(dict(state="TN", source="TWRA tailwater trout", year=THIS_YEAR, water=str(r.get("Name") or ""), where=f"below {r.get('Dam')}",
                           program="tailwater trout river", window=str(r.get("Season") or ""), flags="", species=str(r.get("Species") or "")))
    for r in _arc_all(f"{B}/TWRA_Fish_Hatcheries/FeatureServer/0"):
        _plans.append(dict(state="TN", source="TWRA fish hatcheries", year=THIS_YEAR, water=str(r.get("NAME") or ""), where=f"{r.get('COUNTY')} County",
                           program=f"{r.get('FishType')} hatchery ({r.get('MANAGEMENT')})", window="", flags="", species=""))
    for r in _arc_all(f"{B}/StockedTrout2016/FeatureServer/0"):
        n = r.get("NumStocked")
        _events.append(dict(state="TN", source="TWRA stocked trout sites (March 2016)", water=str(r.get("StreamName") or r.get("Site_Name") or "").title(),
                            where=f"{str(r.get('County') or '').title()} County; {r.get('StockingProgram')} program; {r.get('Site_Name')}", date="2016",
                            species=f"{str(r.get('Species') or '').lower()} trout", number=float(n) if n not in (None, "") else np.nan, status="actual"))
    for r in _arc_all(f"{B}/Lake_Sturgeon_Stocking_Database_2024_Masterfile/FeatureServer/0"):
        d = pd.to_datetime(r.get("Stocking_Date"), unit="ms", errors="coerce")
        _events.append(dict(state="TN", source="TWRA lake sturgeon stocking database", water=str(r.get("Destination") or "").title(),
                            where=f"{r.get('Stocking_Site')}; from {r.get('Source_Hatchery')}", date=d.strftime("%Y-%m-%d") if pd.notna(d) else str(r.get("Year")),
                            species="lake sturgeon", number=float(r["NumFish"]) if r.get("NumFish") is not None else np.nan, status="actual"))
    for r in _arc_all(f"{B}/Alligator_Gar_Stocking/FeatureServer/0"):
        d = pd.to_datetime(r.get("Stocking_Date"), errors="coerce")
        _events.append(dict(state="TN", source="TWRA alligator gar stocking", water=str(r.get("Waterbody") or ""), where=str(r.get("Location") or ""),
                            date=d.strftime("%Y-%m-%d") if pd.notna(d) else str(r.get("Stocking_Year")), species="alligator gar",
                            number=float(r["Number"]) if r.get("Number") is not None else np.nan, status="actual"))
    def get_():
        r = netfetch.request("GET", "https://www.fws.gov/fish-hatchery/dale-hollow", headers=UA, timeout=(20, 120))
        return {"lines": _page_lines(r.text) if r.status_code == 200 else []}
    for l in (_kept("tn-fws-dale-hollow", get_, "the Dale Hollow hatchery page", 30) or {}).get("lines", []):
        _plans.append(dict(state="TN", source="USFWS Dale Hollow NFH page", year=THIS_YEAR, water="", where=l[:300], program="text",
                           window="", flags="", species=""))


def _tn_more():
    for fn in (_tn_schedule, _tn_pdfs, _tn_layers):
        try:
            fn()
        except netfetch.NetworkDown:
            raise
        except Exception as e:                           # noqa: BLE001 (one source's fault doesn't stop the others)
            print(f"NOTE: TN's {fn.__name__[4:]} not read ({type(e).__name__}: {str(e)[:100]})")


TN_USES = f"{ROOT}/data/tn_trout_streams.csv"
def _one_line(line, gap=300):
    """A creek's line that comes in pieces (a braid, a pond between) as one, drawn downstream: the longest piece, with those that
    begin where it ends and end where it begins, the longest first; None where that leaves out more than a tenth of it."""
    left = sorted(getattr(line, "geoms", [line]), key=lambda g: -g.length)
    whole, c = line.length, [left.pop(0).coords[:]]
    for down in (True, False):
        while True:
            tip = shapely.Point(c[-1][-1] if down else c[0][0])
            on = [g for g in left if tip.distance(shapely.Point(g.coords[0 if down else -1])) <= gap]
            if not on:
                break
            left.remove(on[0])
            c.insert(len(c) if down else 0, on[0].coords[:])
    return shapely.LineString([p for g in c for p in g]) if whole - sum(g.length for g in left) >= 0.9 * whole else None


def _mile_part(line, a, b):
    """The part of a creek's line (drawn downstream) from mile a to mile b above its mouth (b None: to its head); None where the
    line can't be measured."""
    if a == 0 and b is None:
        return line
    line = _one_line(line)
    ends = [] if line is None else gpd.GeoSeries([shapely.Point(line.coords[i]) for i in (0, -1)], crs=CRS).to_crs(4326)
    if line is None or not ends.within(box(_W, _S, _E, _N)).all():       # its mouth or head beyond the study area: no miles to count from
        return None
    at = lambda m: max(line.length - m * 1609.344, 0.0)
    if at(a) <= 0:
        return None
    return substring(line, 0.0 if b is None else at(b), at(a))


def _tn_uses():
    """Tennessee's trout streams by its water quality rule (data/tn_trout_streams.csv, tools/tn_use_classes.py): the naturally
    reproducing trout streams (NRTS) as trout water, the other trout streams (TS: stocked ones too) as a class. The rule
    names a creek, its basin and the miles above its mouth: NHD's creek of that name in the basin's subbasins, in Tennessee.
    One it can't tell apart, or whose stretch it gives by a bridge or a town, isn't drawn (told in the log)."""
    import waternames as wn
    r = pd.read_csv(TN_USES, dtype=str, keep_default_na=False)
    _county_area("TN", "x")                       # (loads the county file once)
    if _CTY_GEOM is False or not len(_named_lines()):
        return [], []
    tn = _CTY_GEOM.geometry[_CTY_GEOM.STUSPS == "TN"].union_all().buffer(200)
    nl = _named_lines()
    nl = nl[nl.intersects(tn)]
    rows, lost = [], []
    for (hu, basin), g in r.groupby(["hu8", "basin"]):
        here = nl[nl.hu8.str.match(hu)]
        names = sorted(set(here.gnis_name))
        for x in g.itertuples() if names else ():
            say = _tn_name(x.stream)
            fit = {n: 0 if _wkey(n) == _wkey(say) else 1 + f[0] if (f := wn.fit(say, n)) is not None and f[0] < 3 else None for n in names}
            fit = {n: f for n, f in fit.items() if f is not None}
            best = [n for n, f in fit.items() if f == min(fit.values())]
            into = re.match(r"(?i)at (.+?) \(?mile", x.stretch)       # "At Doe River (Mile 7.0); Mile 0.0 to Origin"
            at = list(here.geometry[here.key == _wkey(_tn_name(into[1]))]) if into else []
            line, why = _one_creek(here[here.gnis_name.isin(best)], at=at) if len(best) == 1 else (None, f"{len(best)} names" if best else NOT_HERE)
            m = re.search(r"(?i)\bmile ([\d.]+) to (?:mile )?(origin|[\d.]+)", x.stretch)
            up = re.match(r"(?i)upper ([\d.]+) miles", x.stretch)
            if line is not None:
                if m:
                    line = _mile_part(line, float(m[1].rstrip(".")), None if m[2].lower() == "origin" else float(m[2].rstrip(".")))
                elif up:
                    whole = _one_line(line)
                    line = whole and _mile_part(line, max(whole.length / 1609.344 - float(up[1]), 0.001), None)
                elif not re.search(r"(?i)^(?:tennessee portion|state ?line to origin|mile 0\.0 to n\. carolina line|mile 0\.0 to origin)", x.stretch):
                    line = None
                why = "its stretch"
                line = None if line is None else line.intersection(tn)
            if line is None or line.is_empty:
                lost.append((x.stream, x.stretch, basin, why))
            else:
                rows.append((best[0], x.use, line))
    if lost:
        print(f"Tennessee's trout streams: {len(rows)} drawn, {sum(w != NOT_HERE for *_, w in lost)} not: "
              + "; ".join(f"{s} ({t}: {w})" for s, t, _, w in lost if w != NOT_HERE))
    if not rows:
        return [], []
    g = gpd.GeoDataFrame(dict(name=[x[0] for x in rows], use=[x[1] for x in rows]), geometry=[x[2] for x in rows], crs=CRS)
    ts, nr = g[g.use == "TS"], g[g.use == "NRTS"]
    _class_waters(ts, ts["name"], "Trout stream (TDEC use class)")
    return [], [_waters(nr, nr["name"], "Naturally reproducing trout stream (TDEC use class)")] if len(nr) else []


def _tn_name(x):
    """The rule's short words in a creek's name spelled out: "W. Prong Little Pigeon R.", "Peckerwood Br"."""
    for a, b in ((r"^W\. ?", "West "), (r"^E\. ?", "East "), (r"^N\. ?", "North "), (r"^S\. ?", "South "), (r"\bFk\b\.?", "Fork"), (r"\bBr\b\.?", "Branch"),
                 (r"\bCr\b\.?", "Creek"), (r"\bR(?:\.|$)", "River"), (r"\bMtn\b\.?", "Mountain")):
        x = re.sub(a, b, x)
    return " ".join(x.split())


def _tn():
    _west("TN")
    _tn_more()          # TWRA's schedule and report tables, archived PDFs, small layers: read by _settle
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
            keep = r.assign(st=f.loc[r.index, "SITECODE"].values, most=_most(r)).sort_values("year").groupby(["st", "trout", "brook", "most"]).tail(1)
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



# ---- New York: the rest of NYSDEC's stocking records (2026-12-10) ----
NY_SOC = "https://data.ny.gov/resource"
NY_DEC = "https://dec.ny.gov"
NY_PAGES = {"spring": "/things-to-do/freshwater-fishing/stocking/spring-trout-stocking",
            "lake-ontario": "/things-to-do/freshwater-fishing/fisheries-management-research/lake-ontario",
            "hotline": "/things-to-do/freshwater-fishing/erie-western-new-york-hotline",
            "west-central-streams": "/things-to-do/freshwater-fishing/places-to-fish/west-central-ny/stocked-trout-streams-west-central-ny",
            "muskellunge": "/things-to-do/freshwater-fishing/fisheries-management-research/muskellunge-management"}
NY_SUMMARY_PDF = NY_DEC + "/sites/default/files/2024-03/troutstocksum.pdf"


def _soc_all(res, what, key, days, base=None):
    """Every row of a data.ny.gov (Socrata) table, keyless, paged by 50,000, kept."""
    def get_():
        rows, off = [], 0
        while True:
            time.sleep(2)
            r = netfetch.request("GET", f"{base or NY_SOC}/{res}.json", params={"$limit": 50000, "$offset": off, "$order": ":id"}, headers=UA, timeout=(20, 300))
            if r.status_code != 200:
                raise RuntimeError(f"{what}: HTTP {r.status_code}")
            part = r.json()
            rows += part
            if len(part) < 50000:
                return {"rows": rows}
            off += 50000
    return (_kept(key, get_, what, days) or {}).get("rows", [])


def _ny_lists():
    """NYSDEC's two data.ny.gov stocking lists: this spring's planned trout stockings (water, town, month, number,
    species, size) and the actual releases of every species 2011-2025, plus the licensed and permitted hatcheries."""
    today = dt.date.today()
    def ev(r, status, source):
        mo = pd.to_datetime(f"{r.get('date') or r.get('month') or ''} 1 {r.get('year', '')}", errors="coerce")
        n = pd.to_numeric(str(r.get("number", "")).replace(",", ""), errors="coerce")
        return dict(state="NY", source=source, water=str(r.get("waterbody", "")).strip(),
                    where=", ".join(x for x in (f"{r.get('town', '')}", f"{str(r.get('county', '')).title()} County", f"{r.get('size_inches', '')} in" if r.get("size_inches") else "") if x.strip() not in ("", "County")),
                    date=(mo.strftime("%Y-%m") if pd.notna(mo) else str(r.get("year", ""))), species=str(r.get("species_name") or r.get("species") or "").lower(),
                    number=n, status=("planned" if status == "planned" and (pd.isna(mo) or mo.date() >= today.replace(day=1)) else "actual"))
    _events.extend(ev(r, "planned", "NYSDEC spring trout stocking list (data.ny.gov)") for r in _soc_all("d9y2-n436", "NYSDEC's spring trout stocking list", "ny-soc-spring", 7))
    _events.extend(ev(r, "actual", "NYSDEC stocking lists, actual (data.ny.gov)") for r in _soc_all("e52k-ymww", "NYSDEC's actual stocking list", "ny-soc-actual", 30))
    for res, src in (("eygy-n4is", "NYS licensed private and commercial fish hatcheries"), ("fkfh-3nb9", "NYS permitted private hatcheries")):
        for r in _soc_all(res, src, f"ny-soc-{res}", 30):
            _plans.append(dict(state="NY", source=src, year=THIS_YEAR, water=str(next((v for k, v in r.items() if "name" in k.lower() or "hatchery" in k.lower()), "")),
                               where=", ".join(str(v) for k, v in r.items() if k.lower() in ("city", "county", "municipality", "state"))[:200],
                               program="hatchery", window="", flags="", species=str(next((v for k, v in r.items() if "species" in k.lower() or "fish" in k.lower()), ""))[:150]))


def _ny_pages():
    """(The Genesee sturgeon capture file on sciencebase.gov is barred to Claude agents by robots.txt: not read.) DEC's stocking pages, tables and summary PDF: page text as stock_plans rows (the muskellunge and West Central
    streams tables row by row), the spring summary PDF's lines and the brook trout ponds layer."""
    for k, path in NY_PAGES.items():
        def get_(path=path, k=k):
            time.sleep(3)
            r = netfetch.request("GET", NY_DEC + path, headers=UA, timeout=(20, 120))
            if r.status_code != 200:
                raise RuntimeError(f"DEC's {k} page: HTTP {r.status_code}")
            rows = [[re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
                    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", r.text, re.S)]
            return {"lines": _page_lines(r.text), "rows": [x for x in rows if any(x)]}
        d = _kept(f"ny-page-{k}", get_, f"DEC's {k} page", 14) or {}
        for l in d.get("lines", []):
            _plans.append(dict(state="NY", source=f"NYSDEC page: {k}", year=THIS_YEAR, water="", where=l[:300], program="text", window="", flags="", species=""))
        for x in d.get("rows", []):
            if len(x) >= 3 and k in ("muskellunge", "west-central-streams"):
                _plans.append(dict(state="NY", source=f"NYSDEC table: {k}", year=THIS_YEAR, water=x[0], where=" | ".join(x[1:])[:300],
                                   program="stocking table row", window="", flags="", species=""))
    for l in _pdf_lines(NY_SUMMARY_PDF, "ny-spring-summary-pdf", "DEC's spring trout stocking summary PDF", 14):
        _plans.append(dict(state="NY", source="NYSDEC spring trout stocking summary PDF", year=THIS_YEAR, water="", where=l[:300], program="text", window="", flags="", species=""))
    for nm, path in (("Lake Ontario stocking strategy", "/docs/fish_marine_pdf/lostockingstrategy.pdf"),
                     ("Lake Ontario Atlantic salmon plan", "/docs/fish_marine_pdf/loatlanticsalmonplan.pdf")):
        for l in _pdf_lines(NY_DEC + path, "ny-pdf-" + path.rsplit("/", 1)[-1], f"DEC's {nm} PDF", 30):
            _plans.append(dict(state="NY", source=f"NYSDEC {nm} PDF", year=THIS_YEAR, water="", where=l[:300], program="text", window="", flags="", species=""))
    for r in _arc_all("https://services1.arcgis.com/754BERmVIq3RqSf8/arcgis/rest/services/NYSDEC_BrookTroutPonds/FeatureServer/0"):
        _plans.append(dict(state="NY", source="NYSDEC brook trout ponds (2024)", year=2024, water=str(r.get("WATER") or ""), where=f"{r.get('County')} County; {r.get('ACRES') and round(r['ACRES'])} acres",
                           program=str(r.get("Brook_Tout_Pond_Type__Stocked_N") or ""), window="", flags="", species="brook trout"))



def _ny_more():
    for fn in (_ny_lists, _ny_pages):
        try:
            fn()
        except netfetch.NetworkDown:
            raise
        except Exception as e:                           # noqa: BLE001 (one source's fault doesn't stop the others)
            print(f"NOTE: NY's {fn.__name__[4:]} not read ({type(e).__name__}: {str(e)[:100]})")


def _ny():
    _ny_more()          # NYSDEC's data.ny.gov lists, pages and small layers: read by _settle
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
            t = _user_kml("odfw_stocking_sites", f"{mid}.kml")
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
    except (RuntimeError, requests.RequestException, ValueError, OSError):
        return []


ODFW_ONE_WATER_KM = 60     # a stream's NHD lines of one name lying no farther apart than this are one water
_odfw_name = waternames.in_full       # (a schedule's water as NHD names it)


def _odfw_there(geom, key, region, sites):
    """Can this creek be the one of its name on ODFW's schedule? Not where ODFW's own sites of the name in the schedule's
    region (sites: name's words, region, point; the whole state's) all lie farther off than one water reaches
    (ODFW_ONE_WATER_KM: "Salmon, Lower" at Oakridge; a site named "Blue" alone doesn't say it is Blue River's), nor where the site nearest the creek is another region's."""
    if not len(sites):
        return True
    d = sites.distance(geom)
    says = {"river", "creek", "lower", "middle", "upper"}
    same = d[(sites.region == region) & sites.key.map(lambda k: bool(k & says) and k - says == key - says)]
    if len(same) and same.min() > ODFW_ONE_WATER_KM * 1000:
        return False
    return pd.isna(region) or sites.region.at[d.idxmin()] == region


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
    g["key"] = g.name.map(_okey)
    every = g                          # the state's sites, on this map or not
    g = g[g.intersects(_area_u)].reset_index(drop=True)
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
    # lie together (ODFW_ONE_WATER_KM across) and are one creek (_one_creek), so a name two creeks share stays unplaced;
    # and only where that creek can be the schedule's (_odfw_there: 2026-12-28, Salmon Creek at Oakridge stood on
    # Washington's by Vancouver, and the John Day country's Willow Creek on one south of Mount Hood)
    land = _places("41")
    land = land[land.kind == "county"].buffer(200).union_all() if len(land) else _area_u
    for w_, gw in t[~t.water.isin(used)].groupby("water"):
        nm = _odfw_name(w_)
        if not nm or re.search(LAKE, nm) and not re.search(RUNNING, nm):
            continue
        nl = _named_lines()
        x = nl[(nl.key == _wkey(nm)) & nl.intersects(_area_u) & nl.intersects(land)]
        geom, why_ = _one_creek(x) if len(x) else (None, OUTSIDE)       # (the schedule is the whole state's)
        if geom is not None:
            b = x.total_bounds
            if ((b[2] - b[0]) ** 2 + (b[3] - b[1]) ** 2) ** 0.5 > ODFW_ONE_WATER_KM * 1000:
                geom, why_ = None, f"its lines more than {ODFW_ONE_WATER_KM} km across"
            elif not _odfw_there(geom, gw.key.iat[0], gw.region.iat[0], every):
                geom, why_ = None, OUTSIDE
        if geom is None and why_ != OUTSIDE:
            print(f"ODFW's stocking schedule: {w_} NOT PLACED ({why_})")
        _lists.append(dict(state="OR", source="ODFW's stocking schedule", year=d["year"], water=nm, where=w_,
                           species="", geometry=geom, why=why_))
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
    ev = _ev(r, "ODFW stocking", r.water, d["year"], True, words, lake=r.lake.values, extent=[None if q.geom_type == "Point" else q for q in r.geometry],
             somewhere=True)
    st = r[~r.lake]
    if len(st):
        _stocked(st, st.water, "OR", [words[i] for i in st.index], somewhere=True, fish=st.n, fish_year=d["year"], fish_kind="planned",
                 fish_key=st.fish_key, hs=st.hs, last=st["last"].dt.strftime("%Y-%m-%d"))
    return [ev]


def _or():
    _west("OR")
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
    # by the release's county too (2026-12-28: a name is one creek a county, not one a state)
    p["cty"] = p.county.fillna("").astype(str).str.strip()
    several = p.groupby("key").cty.nunique()
    for (key, cty), w in p.groupby(["key", "cty"]):
        if not key:
            continue
        area = _place_area([], [cty], "53") if cty else _area_u
        line = sw[sw.key == key] if key & kind else sw[sw.key.map(lambda x: x - kind) == key]
        line = line[line.intersects(area)] if area is not None else line[:0]
        if several[key] > 1 and len(line):       # a river two counties' releases name: each its own part
            line = line.set_geometry(shapely.intersection(line.geometry.values, area), crs=CRS)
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
        _stocked(line, name, "WA", note, somewhere=True, fish=n, fish_year=d["year"], fish_kind="actual",
                 fish_key="WA|" + "|".join(sorted(w.release_location.str.strip().unique())) + f"|{cty}", hs=hs,
                 last=f"{b:%Y-%m-%d}")
        pts = _along(line.union_all())
        if pts:
            pg = gpd.GeoDataFrame(geometry=pts, crs=CRS)
            ev.append(_ev(pg, "WDFW stocking", [name] * len(pg), d["year"], True, note, extent=[line.union_all()] * len(pg), somewhere=True))
    return ev


def _wa():
    _west("WA")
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


# ---- eastern brook trout patches (brookpatches.py: what they are, and the two editions) ----
EBTJV_2024 = "https://services.arcgis.com/kpMKjjLr8H1rZ4XO/arcgis/rest/services/2024_wild_BKTPatches/FeatureServer/0"
def _tu():
    """The patches of both editions, told apart by `edition`: "before" and "2024"; "" for the older one's where the 2024 edition
    has no data at all (it could not be read and no copy of it is kept): they stand for both."""
    was = _tu_before()[1]
    try:
        p = fetch("bkt_patches_2024", EBTJV_2024, fields="EBTJV_Code,Patch_Comp")
    except (RuntimeError, requests.RequestException, KeyError, ValueError) as e:
        if isinstance(e, netfetch.NetworkDown) and not netfetch.source_out(e):
            raise                                       # the network itself dropped, not the source
        print(f"NOTE: the {brookpatches.EDITION} brook trout patches not read ({netfetch._short(e)}); the older edition's stand for them")
        return [], [w.assign(edition="") for w in was]
    p = p[p.EBTJV_Code.astype(str).str.startswith("1.")] if len(p) else p       # (1.1 to 1.4: wild brook trout, with which other trout)
    now = [_waters(p, [brookpatches.says(c, n) for c, n in zip(p.EBTJV_Code, p.Patch_Comp)], brookpatches.EXPECTED, brook=True)] if len(p) else []
    return [], [w.assign(edition="before") for w in was] + [w.assign(edition=str(brookpatches.EDITION)) for w in now]


TU = ("https://services1.arcgis.com/754BERmVIq3RqSf8/arcgis/rest/services/"
      "Most_Recent_Brook_Trout_Portolio_Assessment_Results/FeatureServer/0")
def _tu_before():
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
                                         brookpatches.BEFORE), brook=~other)]



# ---- California's provisional stocking plan (2026-12-02) ----
# CDFW's yearly Provisional Stocking Document lists every water it plans to stock with trout and inland salmon: its
# county, the species, size, program and months. The map's California stocking came only from BIOS's plants of the
# last 12 months, which call every fish "Trout" (11_context.py); about two waters in five of the plan weren't among
# them. Read here for the species each water is stocked with (records along the water, for the species filter and the
# popup), as California's full list for the recall check, and as stocked water for the stocked score, as every other
# state's plan or schedule is (2026-12-03: 15 plan waters named on the maps, Bishop, Lone Pine and Independence Creeks
# among them, weren't marked stocked), its season the plan's months; where CDFW planted the water in the last 12 months,
# its plants stand for it (11_context.py)
# ---- the western and remaining states: statewide stocking sources kept row by row (2026-12-10) ----
def _gen_plan(state, source, water, where, program, window="", species="", year=None):
    _plans.append(dict(state=state, source=source, year=int(year or THIS_YEAR), water=str(water or "")[:160], where=str(where)[:600], program=program,
                       window=str(window or ""), flags="", species=str(species or "")[:150]))


def _gen_val(k, v):
    if v is None or v == "":
        return ""
    if isinstance(v, (int, float)) and re.search(r"(?i)date|time|edit|creat|last", k) and v > 10 ** 11:
        return pd.to_datetime(v, unit="ms", errors="coerce").strftime("%Y-%m-%d")
    return str(v).strip()


def _gen_layers(url):
    """The layers and tables of an ArcGIS service (or the one layer a layer URL names)."""
    if re.search(r"/(?:Feature|Map)Server/\d+/?$", url):
        return [url.rstrip("/")]
    def ids():
        r = netfetch.fetch("GET", url, params={"f": "json"}, headers=UA, timeout=90).json()
        if r.get("error") and "layers" not in r:
            raise netfetch.FetchError(f"{url}: {str(r['error'])[:120]}")
        return [x["id"] for x in r.get("layers", []) + r.get("tables", [])]
    return [f"{url.rstrip('/')}/{i}" for i in netfetch.last_good(f"arc-layers-{netfetch.key(url)}", ids,
                                                                "/".join(url.rstrip("/").split("/")[-2:]) + " (its layers)")]


def _gen_arcgis(state, url, source, program="layer row", year=None, cap=30000):
    """Every row of every layer/table of an ArcGIS source as stock_plans rows (name field first, other attributes as 'field=value')."""
    for lay in _gen_layers(url):
        try:
            rows = _arc_all(lay)[:cap]
        except netfetch.NetworkDown:
            raise
        except Exception as e:                           # noqa: BLE001 (a layer without Query is noted, the others go on)
            print(f"NOTE: {state} {source} {lay[-30:]} not read ({type(e).__name__}: {str(e)[:60]})")
            continue
        for r in rows:
            nm = next((r[k] for k in r if re.search(r"(?i)^(water|waterbody|name|location|site|stream|lake|facility|hatchery|wbname|gnis_name)", k) and r[k]), "")
            _gen_plan(state, source, nm, "; ".join(f"{k}={_gen_val(k, v)}" for k, v in r.items() if _gen_val(k, v) != "" and k.lower() not in ("objectid", "globalid", "fid", "shape__area", "shape__length")),
                      program, year=year)


def _gen_pdf(state, url, source, key, days=30, year=None):
    for l in _pdf_lines(url, key, source, days):
        _gen_plan(state, source, "", l, "text", year=year)


def _gen_html(state, url, source, key, days=14, year=None, table_rows=True):
    """A page's visible lines and table rows (cells joined by ' | ') as stock_plans rows."""
    def get_():
        time.sleep(3)
        r = netfetch.request("GET", url, headers={**UA, "Accept": "*/*"}, timeout=(20, 120))
        if r.status_code != 200:
            raise RuntimeError(f"{source}: HTTP {r.status_code}")
        t = r.content.decode("utf-8", "replace")
        rows = [[re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
                for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S)]
        return {"lines": _page_lines(t), "rows": [x for x in rows if any(x)]}
    d = _kept(key, get_, source, days) or {}
    for l in d.get("lines", []):
        _gen_plan(state, source, "", l, "text", year=year)
    for x in d.get("rows", []) if table_rows else []:
        _gen_plan(state, source, x[0] if x else "", " | ".join(x), "table row", year=year)


def _gen_json(state, url, source, key, days=14, year=None, path=None, params=None):
    """A JSON list (or {path: list}) as stock_plans rows, every field as 'field=value'."""
    def get_():
        time.sleep(3)
        r = netfetch.request("GET", url, params=params, headers={**UA, "Accept": "*/*"}, timeout=(20, 180))
        if r.status_code != 200:
            raise RuntimeError(f"{source}: HTTP {r.status_code}")
        j = r.json()
        return {"rows": (j.get(path, []) if path and isinstance(j, dict) else j) if isinstance(j, (list, dict)) else []}
    rows = (_kept(key, get_, source, days) or {}).get("rows", [])
    for r in rows if isinstance(rows, list) else []:
        r = r if isinstance(r, dict) else {"value": r}
        nm = next((r[k] for k in r if re.search(r"(?i)water|name|location|site|stream|lake", k) and isinstance(r[k], (str, int))), "")
        _gen_plan(state, source, nm, "; ".join(f"{k}={str(v)[:120]}" for k, v in r.items() if v not in (None, "", [], {})), "record", year=year)


# ---- the western and remaining states: every listed stocking source kept (2026-12-10) ----
def _xlsx_sheets(b):
    """{sheet name: [row dicts by column letter]} of an .xlsx, from the zip alone (no openpyxl in the venv)."""
    import zipfile, xml.etree.ElementTree as ET
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    z = zipfile.ZipFile(io.BytesIO(b))
    ss = ["".join(t.text or "" for t in si.iter(ns + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(ns + "si")] if "xl/sharedStrings.xml" in z.namelist() else []
    out = {}
    for i, s in enumerate(ET.fromstring(z.read("xl/workbook.xml")).find(ns + "sheets"), 1):
        rows = []
        for row in ET.fromstring(z.read(f"xl/worksheets/sheet{i}.xml")).iter(ns + "row"):
            cells = {}
            for c in row.findall(ns + "c"):
                v = c.find(ns + "v")
                col = re.match(r"[A-Z]+", c.get("r")).group(0)
                if v is None:
                    is_ = c.find(ns + "is")
                    cells[col] = "".join(t.text or "" for t in is_.iter(ns + "t")) if is_ is not None else ""
                else:
                    cells[col] = ss[int(v.text)] if c.get("t") == "s" else v.text
            rows.append(cells)
        out[s.get("name")] = rows
    return out


def _gen_grid_csv(state, source, text):
    """AZGFD's community-waters schedule sheet: a row of week ranges under the month names, one water per row, a letter (C catfish, T trout,
    ** not stocked) in the week it is stocked: one planned stock_event per letter."""
    import csv as csv_
    rows = list(csv_.reader(io.StringIO(text)))
    hi = next((i for i, r in enumerate(rows) if sum(bool(re.fullmatch(r"\d+-\d+", c.strip())) for c in r) >= 4), None)
    if hi is None:
        return
    months, mi = {}, next((i for i in range(hi - 1, -1, -1) if any(c.strip() in ("September", "October", "November", "December", "January", "February", "March", "April", "May", "June", "July", "August") for c in rows[i])), hi - 1)
    cur = ""
    for j in range(len(rows[hi])):
        if j < len(rows[mi]) and rows[mi][j].strip() in ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"):
            cur = rows[mi][j].strip()
        months[j] = cur
    yr = re.search(r"(20\d\d)", " ".join(" ".join(r) for r in rows[:hi])).group(1)
    area = ""
    for r in rows[hi + 1:]:
        name = (r[0] if r else "").strip()
        marks = [(j, c.strip()) for j, c in enumerate(r) if j > 0 and c.strip()]
        if name and not marks:
            area = name
            continue
        for j, c in marks:
            if j < len(rows[hi]) and rows[hi][j].strip() and re.match(r"^(C|T|\*\*)", c):
                sp = {"C": "catfish", "T": "trout"}.get(c[0], "")
                if not sp:
                    continue                            # '**' = not stocked that week
                _gen_ev(state, source, name, f"{yr}-{months.get(j, '')} {rows[hi][j].strip()}", sp, np.nan, f"{area}; week {rows[hi][j].strip()} {months.get(j, '')}; {c}", "planned")


def _gen_get(url, what, params=None, binary=False, timeout=(20, 300)):
    time.sleep(3)
    r = netfetch.request("GET", url, params=params, headers={**UA, "Accept": "*/*"}, timeout=timeout)
    if r.status_code != 200:
        raise RuntimeError(f"{what}: HTTP {r.status_code}")
    return r.content if binary else r.content.decode("utf-8", "replace")


def _gen_ev(state, source, water, date, species, number, where="", status="actual"):
    n = pd.to_numeric(str(number).replace(",", ""), errors="coerce")
    _events.append(dict(state=state, source=source, water=str(water or "").strip(), where=str(where)[:300], date=str(date or ""), species=str(species or "").lower(),
                        number=float(n) if pd.notna(n) else np.nan, status=status))


def _epoch_day(v):
    d = pd.to_datetime(v, unit="ms", errors="coerce") if v not in (None, "") else pd.NaT
    return d.strftime("%Y-%m-%d") if pd.notna(d) else ""


def _gen_big_layer(url, key, what, days, mapper):
    """A big ArcGIS table (tens of thousands of rows) paged once and kept as one file, then mapped to stock_events."""
    rows = (_kept(key, lambda: {"rows": _arc_rows(url)}, what, days) or {}).get("rows", [])
    for r in rows:
        mapper(r)


def _gen_csv_text(state, source, text, program="csv row"):
    import csv as csv_
    for r in csv_.DictReader(io.StringIO(text)):
        v = {k: x for k, x in r.items() if k and x and x.strip()}
        if v:
            _gen_plan(state, source, next(iter(v.values())), "; ".join(f"{k}={x}" for k, x in v.items()), program)


def _gen_auto(state, url, source, key):
    """Pick the way to read a statewide source from its address: ArcGIS service/layer, PDF, JSON, Google-sheet CSV, xlsx or page."""
    u = url.split("?")[0]
    if re.search(r"/(?:Feature|Map)Server(?:/\d+)?/?$", u):
        _gen_arcgis(state, u, source)
    elif u.lower().endswith(".pdf") or "FileHandler.ashx" in u and "inline" in url:
        _gen_pdf(state, url, source, key)
    elif "export?format=csv" in url:
        text = (_kept(key, lambda: {"t": _gen_get(url, source)}, source, 7) or {}).get("t", "")
        _gen_grid_csv(state, source, text) if state == "AZ" else _gen_csv_text(state, source, text)
    elif "wp-json" in url or u.endswith(".json"):
        _gen_json(state, url, source, key)
    else:
        _gen_html(state, url, source, key)


# source address -> label, by state; the readers are run from the state's own function
_WEST = {
    "CA": [("https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/CDFW_Hatcheries/FeatureServer/0", "CDFW fish hatcheries"),
           ("https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/biosds2897_fmu/FeatureServer/0", "CDFW planting locations by week (ds2897)"),
           ("https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/biosds778_fpu/FeatureServer/0", "CDFW recently stocked waters (ds778)")],
    "CO": [("https://ndismaps.nrel.colostate.edu/arcgis/rest/services/CPW/StockingRestrictions_Map/MapServer", "CPW stocking restrictions (cutthroat and salmonid drainages)"),
           ("https://ndismaps.nrel.colostate.edu/arcgis/rest/services/FishingAtlas2025/NonDisplay2025/MapServer/0", "CPW fishing atlas information points 2025")],
    "WA": [("https://wdfw.wa.gov/fishing/reports/stocking/trout-plants", "WDFW catchable trout plant reports page"),
           ("https://geodataservices.wdfw.wa.gov/arcgis/rest/services/FP_FishMaps/HatcheryLikeFacilities/MapServer", "WDFW hatchery-like facilities"),
           ("https://www.fpc.org/hatchery/Hatchery_Queries.html", "FPC hatchery web query page"),],
    "OR": [("https://nrimp.dfw.state.or.us/arcgis/rest/services/Hatchery/Hatchery_and_Hatchery_Facilities/FeatureServer/0", "ODFW hatchery and hatchery facilities"),
           ("https://services1.arcgis.com/CD5mKowwN6nIaqd8/arcgis/rest/services/project_aquaculture_or_hatchery_facilities_2014/FeatureServer", "Oregon aquaculture and hatchery facilities (2014)"),
           ("https://services1.arcgis.com/CD5mKowwN6nIaqd8/arcgis/rest/services/Lakes_360_Project/FeatureServer", "OSU Lakes 360 Project (ODFW mountain lake stocking)"),
           ("https://dfw.state.or.us/fish/hatchery/docs/2025%20Fish%20Propagation%20Annual%20Report.pdf", "ODFW fish propagation annual report 2025"),
           ("https://myodfw.com/recreation-report/fishing-report", "ODFW fishing report page")],
    "ID": [("https://gisportal-idfg.idaho.gov/hosting/rest/services/Fisheries/Fish_Hatcheries/FeatureServer/0", "IDFG fish hatcheries"),
           ("https://idfg.idaho.gov/ifwis/fishingplanner/stocking", "IDFG fishing planner stocking page"),
           ("https://idfg.idaho.gov/article/statewide-trout-stocking-highlights-november-2026", "IDFG statewide trout stocking highlights (November 2026)")],
    "MT": [("https://myfwp.mt.gov/fishMT/plants/plantreport", "FishMT plant report page"),
           ("https://fwp.mt.gov/binaries/content/assets/fwp/fish/misc/mountainlakes2026.pdf", "Montana mountain lakes guide (stocking)"),
           ("https://fwp.mt.gov/conservation/fisheries-management/westslope-cutthroat", "Montana westslope cutthroat conservation page")],
    "WY": [("https://services6.arcgis.com/cWzdqIyxbijuhPLw/arcgis/rest/services/Hatchery_Locations/FeatureServer/0", "WGFD hatchery locations"),
           ("https://wgfd.wyo.gov/fishing-boating/fishing-news", "WGFD fishing news page")],
    "UT": [("https://services.arcgis.com/ZzrwjTRez6FJiOq4/arcgis/rest/services/Redear_Sunfish_Stocking_2026/FeatureServer/0", "UDWR redear sunfish stocking 2026 (hydrologic units)"),
           ("https://dwrmapserv.utah.gov/dwrarcgis/rest/services/PrivateStocking/PP_Upper_Colorado_River_Basin/FeatureServer", "UDWR private stocking: Upper Colorado basin")],
    "NV": [("https://services.arcgis.com/RyxlXSfFi87rAosq/arcgis/rest/services/Nevada_Department_of_Wildlife_Fish_Hatchery_Locations/FeatureServer", "NDOW fish hatchery locations"),
           ("https://www.ndow.org/get-outside/fishing/fishing-stocking-reports/database/?region=all&show_all=true", "NDOW fishing and stocking reports database page"),],
    "NM": [("https://wildlife.dgf.nm.gov/fishing/weekly-report/", "NMDGF weekly fishing and stocking report page"),
           ("https://wildlife.dgf.nm.gov/wp-json/wp/v2/wpdmpro?search=stocking%20report&per_page=100", "NMDGF stocking report downloads list"),
           ("https://wildlife.dgf.nm.gov/fishing/weekly-report/fish-stocking-archive/", "NMDGF fish stocking archive page")],
    "AZ": [("https://docs.google.com/spreadsheets/d/1xJYPRrX2Gb7ACr6HxPB7mlsCw9K8NvClLfBIw7qjTcA/export?format=csv&gid=1486391694", "AZGFD stocking schedule sheet"),
           ("https://services2.arcgis.com/os1CphwIyxBDDUGn/arcgis/rest/services/SC_stocking/FeatureServer/0", "approved sportfish stocking locations (SC_stocking layer)"),
           ("https://content.govdelivery.com/accounts/AZGFD/bulletins/3fc5fd7", "AZGFD fishing report bulletin (November 2025)")],
    "NH": [("https://services8.arcgis.com/hg1B9Egwk1I5p300/arcgis/rest/services/FishStocking_view/FeatureServer", "NH Fish and Game stocking (cards, streams, lakes, kids ponds, fish data)")],
    "KY": [("https://fw.ky.gov/Fish/Pages/Fish_Stocking.aspx", "KDFWR fish stocking page"),
           ("https://fw.ky.gov/Fish/Pages/Catfish-Stocking-Schedule.aspx", "KDFWR catfish stocking schedule"),
           ("https://fw.ky.gov/Fish/Pages/trout_archive.aspx", "KDFWR yearly trout stocking archive"),
           ("https://services.arcgis.com/QVENGdaPbd4LUkLV/arcgis/rest/services/Wolf_Creek_National_Fish_Hatchery_Stocking_Locations_2024/FeatureServer", "Wolf Creek NFH stocking locations 2024")],
    "SC": [("https://hatcheries.dnr.sc.gov/walhalla/stocking.html", "SCDNR Walhalla hatchery stocking page"),
           ("https://www.dnr.sc.gov/fish/stocking/results.html", "SCDNR trout stocking summary")],
    "VT": [("https://anrweb.vt.gov/FWD/FW/FishStockingSchedule.aspx", "Vermont fish stocking schedule page"),
           ("https://anrmaps.vermont.gov/arcgis/rest/services/map_services/MAP_ANR_ANRATLASFISHWILDLIFE_WM_NOCACHE/MapServer/52", "Vermont fish stocking locations (2021, ANR atlas)")],
    "VA": [("https://services.dwr.virginia.gov/arcgis/rest/services/HUB_Layers/DWR_Fish_Hatcheries/FeatureServer/0", "VA DWR fish hatcheries"),
           ("https://services.dwr.virginia.gov/arcgis/rest/services/HUB_Layers/DWR_Stocked_Trout_Reaches/FeatureServer/0", "VA DWR stocked trout reaches"),
           ("https://services.dwr.virginia.gov/arcgis/rest/services/Projects/TroutApp/FeatureServer", "VA DWR trout app layers"),
           ("https://servicesdev.dwr.virginia.gov/arcgis/rest/services/VAFWIS_2025/Managed_Trout_Streams/FeatureServer", "VA DWR managed trout streams (VAFWIS 2025)"),
           ("https://dwr.virginia.gov/wp-content/uploads/media/2024-Warmwater-Stocking-Summary.pdf", "VA DWR 2024 warmwater stocking summary"),
           ("https://dwr.virginia.gov/wp-content/uploads/media/DWR-Annual-Report-2024.pdf", "VA DWR annual report 2024")],
    "GA": [("https://www.fws.gov/page/2023-state-aquatic-species-distribution", "USFWS 2023 state aquatic species distribution (hatchery releases)")],
}


_WEST_MORE = {
    "VA": [("https://servicesdev.dwr.virginia.gov/arcgis/rest/services/HUB_Layers/DWR_Stocked_Trout_Lakes/FeatureServer", "VA DWR stocked trout lakes (HUB layers)"),
           ("https://services.dwr.virginia.gov/arcgis/rest/services/Public/DGIFHatcheries/FeatureServer", "VDGIF hatcheries (public service)"),
           ("https://servicesdev.dwr.virginia.gov/arcgis/rest/services/Public/DGIF_WMA_Features/FeatureServer", "VA DWR WMA features (hatcheries, piers, lakes)"),
           ("https://services.dwr.virginia.gov/arcgis/rest/services/Public/StockedTroutWaters/FeatureServer", "VDGIF stocked trout reaches and points (public service)"),
           ("https://servicesdev.dwr.virginia.gov/arcgis/rest/services/VAFWIS_2025/VAFWIS_Visitor/FeatureServer/1", "VAFWIS visitor service: stocked trout reaches")],
    "MA": [("https://services1.arcgis.com/7iJyYTjCtKsZS1LR/arcgis/rest/services/Planning_Waterbody_Centroids/FeatureServer", "MassWildlife trout stocking planning: waterbody centroids")],
    "MD": [("https://dnr.geodata.md.gov/dnrdata/rest/services/Biota/FisheriesManagementAreas/FeatureServer", "MD DNR fisheries management areas (stocked locations, managed areas)"),
           ("https://dnr.maryland.gov/fisheries/pages/hatcheries/accomplishments.aspx", "MD DNR hatchery accomplishments page")],
    "NJ": [(f"https://mapsdep.nj.gov/arcgis/rest/services/Features/Environmental_admin/MapServer/{n}", f"NJ DEP trout layer {n} (mapsdep.nj.gov)") for n in (33, 34, 35, 36, 37, 38)],
    "PA": [("https://fbweb.pa.gov/arcgis/rest/services/PFBC_Map_Services/BestFishingWaters_Statewide_OnlineShared/MapServer", "PFBC best fishing waters (statewide)"),
           ("https://fbweb.pa.gov/arcgis/rest/services/PFBC_Map_Services/TroutStocked2024/MapServer", "PFBC trout stocked sections 2024"),
           ("https://services9.arcgis.com/6EuFgO4fLTqfNOhu/arcgis/rest/services/Stocked_Trout_Water_Bodies_(Points)/FeatureServer", "PFBC stocked trout water bodies (points)"),
           ("https://services9.arcgis.com/6EuFgO4fLTqfNOhu/arcgis/rest/services/Stocked_Trout_Waters_(Flowing_Waters)/FeatureServer", "PFBC stocked trout waters (flowing)"),
           ("https://services9.arcgis.com/6EuFgO4fLTqfNOhu/arcgis/rest/services/Stocked_Waters_/FeatureServer", "PFBC stocked waters (2023)"),
           ("https://www.pa.gov/agencies/fishandboat/fishing/stocking/notice-of-stocking", "PFBC notice of stocking page")],
    "TN": [("https://services3.arcgis.com/PWXNAH2YKmZY7lBq/arcgis/rest/services/Sheet1_XYTableToPoint/FeatureServer", "TWRA lake sturgeon stockings (sheet)")],
    "DE": [("https://documents.dnrec.delaware.gov/fw/Fisheries/2026-Tentative-Trout-Stocking-Schedule.pdf", "DNREC 2026 tentative trout stocking schedule"),
           ("https://dnrec.delaware.gov/fish-wildlife/fishing/research/fish-stocking/", "DNREC fish stocking program page")],
    "RI": [("https://dem.ri.gov/troutwaters", "RIDEM designated trout waters page")],
    "OR": [("https://services3.arcgis.com/Iz3chmSt4P7oOoZy/arcgis/rest/services/Salmon_Recovery2015_BaseFeatures/FeatureServer", "Columbia basin anadromous fish hatcheries and salmon recovery base features")],
    "CA": [("https://wildlife.ca.gov/Fishing/Hatcheries/Planting-Stocking-Data", "CDFW fish planting and stocking data page")],
    "GA": [("https://georgiawildlife.com/fishing/walleye", "Georgia walleye fishing and stocking information")],
}
for _k, _v in _WEST_MORE.items():
    _WEST.setdefault(_k, []).extend(_v)
# the states' plans for warmwater fish, no trout in them (2026-12-30): a reader of their own (_warm_plans), so that a plan nobody can fetch
# takes no trout list with it (a build off the net had lost all of _WEST's Virginia)
_WARM_PLANS = {
    "VA": [*((f"https://dwr.virginia.gov/wp-content/uploads/media/Virginia-{f}.pdf", f"VA DWR warmwater plan: {n}") for f, n in (
               ("Walleye-Saugeye-Management-Plan-2022-2027", "walleye and saugeye 2022-2027"), ("Muskellunge-Management-Plan-2020-2025", "muskellunge 2020-2025"),
               ("Channel-Catfish-Management-Plan", "channel catfish"), ("Striped-Bass-Management-Plan-Reservoirs", "striped bass in reservoirs")))],
    "WV": [("https://wvdnr.gov/wp-content/uploads/2025/06/WVDNR_Esocid-Management-Plan.pdf", "WVDNR warmwater plan: muskellunge and pike"),
           ("https://wvdnr.gov/wp-content/uploads/2025/06/WVDNR_Walleye-Management-Plan_Updated-2020.pdf", "WVDNR warmwater plan: walleye")],
}


@_guarded
def _warm_plans(state):
    """The state's plans for warmwater fish (_WARM_PLANS): what they stock and where, kept for the check of the lists."""
    _west_more(state, _WARM_PLANS)


@_guarded
def _west(state):
    """The state's other statewide stocking sources (_WEST) and its big dated lists (_west_events), kept."""
    _west_more(state)
    _west_events(state)


def _west_more(state, of=_WEST):
    """Run the state's statewide sources of _WEST, each one isolated (a fault is noted and the others go on)."""
    for n, (url, source) in enumerate(of.get(state, [])):
        try:
            _gen_auto(state, url, source, f"{'west' if of is _WEST else 'warm'}-{state.lower()}-{n}-" + re.sub(r"\W+", "", url[-40:]).lower())
        except netfetch.NetworkDown:
            raise
        except Exception as e:                           # noqa: BLE001
            print(f"NOTE: {state} {source} not read ({type(e).__name__}: {str(e)[:100]})")


def _west_events(state):
    """The big dated stocking lists of a state's agency, all species and years, as stock_events (paged once, kept)."""
    S = "Montana FWP stocking (FISH_PLANTS)"
    if state == "MT":
        def f1(r):
            _gen_ev("MT", S, r.get("WATERBODY"), _epoch_day(r.get("PLANTDATE")), r.get("SPECIES"), r.get("NUMFISH"), f"{r.get('HATCHERY') or ''}; strain {r.get('STRAIN') or ''}; size {r.get('FISHSIZE') or ''} in; {r.get('PMETHOD') or ''}; {r.get('REASON') or ''}")
        def f2(r):
            _gen_ev("MT", "Montana FWP stocking 6-year plan", r.get("WATERBODY"), str(r.get("YEAR") or ""), r.get("SPECIES"), r.get("NUMFISH"), f"{r.get('HATCHERY') or ''}; strain {r.get('STRAIN') or ''}; size {r.get('FISHSIZE') or ''} in; {r.get('PMETHOD') or ''}", "planned")
        B = "https://services3.arcgis.com/Cdxz8r11hT0MGzg1/arcgis/rest/services/"
        _gen_big_layer(B + "FISH_PLANTS/FeatureServer/0", "west-mt-fish-plants", "Montana's fish plants", 30, f1)
        _gen_big_layer(B + "FISH_PLANTS_6YR_PLAN/FeatureServer/0", "west-mt-6yr-plan", "Montana's 6-year stocking plan", 30, f2)
    elif state == "UT":
        def f(r):
            _gen_ev("UT", "UDWR fish stocking events 1979-2024", r.get("WTRNAM"), _epoch_day(r.get("STKDT")) or str(r.get("STKYR") or ""), r.get("COMMMON_NAME") or r.get("STRAIN"), r.get("FSQTY"),
                    f"region {r.get('REGION') or ''}; strain {r.get('STRAIN') or ''}; size {r.get('FSLEN') or ''} in; {r.get('WaterType') or ''}")
        _gen_big_layer("https://services.arcgis.com/ZzrwjTRez6FJiOq4/arcgis/rest/services/UDWR_Fish_Stocking_Events_1979_2024_VIEW/FeatureServer/2", "west-ut-events", "Utah's stocking events 1979-2024", 60, f)
    elif state == "ID":
        def get_():
            rows, off = [], 0
            while True:
                time.sleep(2)
                r = netfetch.request("GET", "https://idfg.idaho.gov/ifwis/fishingplanner/api/2.0/stocking/", params={"limit": 1000, "offset": off, "sort": "stocked", "order": "desc"},
                                     headers={**UA, "Accept": "*/*"}, timeout=(20, 180))
                if r.status_code != 200:
                    raise RuntimeError(f"Idaho stocking API: HTTP {r.status_code}")
                j = r.json()
                part = j.get("rows", [])
                rows += part
                if not part or len(rows) >= int(j.get("total", 0)):
                    return {"rows": rows}
                off += len(part)
        for r in (_kept("west-id-stocking-all", get_, "Idaho's stocking list", 14) or {}).get("rows", []):
            d = pd.to_datetime(r.get("stocked"), format="%m/%d/%Y", errors="coerce")
            _gen_ev("ID", "IDFG fishing planner stocking (all records)", r.get("name"), d.strftime("%Y-%m-%d") if pd.notna(d) else "", r.get("spp"), r.get("n"),
                    f"{r.get('loc') or ''}; {r.get('trib') or ''}; {r.get('len') or ''}", "planned" if pd.notna(d) and d.date() > dt.date.today() else "actual")
    elif state == "CA":
        _ca_more()
    elif state == "WA":
        _wa_more()
    elif state == "NM":
        _nm_reports()


def _ca_more():
    """CDFW's xlsx of anadromous production releases (date, region, hatchery, species, stock, release region, numbers) and its translocation events."""
    def get_():
        return {"sheets": _xlsx_sheets(_gen_get("https://nrm.dfg.ca.gov/FileHandler.ashx?DocumentID=203214", "CDFW's anadromous releases xlsx", binary=True))}
    for name, rows in (_kept("west-ca-anadromous-xlsx", get_, "CDFW's anadromous releases xlsx", 30) or {}).get("sheets", {}).items():
        if not rows:
            continue
        head = {c: str(v) for c, v in rows[0].items()}
        for r in rows[1:]:
            v = {head.get(c, c): x for c, x in r.items() if x not in ("", None)}
            num = next((x for k, x in v.items() if re.search(r"(?i)number|count|quantity|fish|released", k) and re.fullmatch(r"[\d.,]+", str(x))), "")
            d = pd.to_datetime(float(v["Date"]), unit="D", origin="1899-12-30", errors="coerce") if re.fullmatch(r"[\d.]+", str(v.get("Date", ""))) else pd.NaT
            _gen_ev("CA", "CDFW anadromous production releases (xlsx)", v.get("Hatchery", ""), d.strftime("%Y-%m-%d") if pd.notna(d) else str(v.get("Date", "")), v.get("Species"), num,
                    "; ".join(f"{k}={x}" for k, x in v.items() if k not in ("Date", "Hatchery", "Species"))[:280])
    def tr(r):
        _gen_ev("CA", "CDFW translocation events", r.get("Removal_Water"), _epoch_day(r.get("Translocation_Date")) or str(r.get("Event_Year") or ""), r.get("Species_Translocated"), r.get("Total_Translocated"),
                f"{r.get('Removal_County') or ''}; adults {r.get('Adults_Translocated') or ''}; juveniles {r.get('Juveniles_Translocated') or ''}")
    for r in _arc_all("https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/Translocations_WFL1/FeatureServer/1"):
        tr(r)


def _soc_to_file(res, path, base="https://data.wa.gov/resource", days=30):
    """A whole Socrata table paged by 50,000 into one gz csv (a table too big to hold as records); read again after `days`.
    Its own csv, whose pages all carry every column: its json leaves a column out of a page that has no value in it, and
    the pages then stood side by side one column off (Washington's hatchery returns from row 50,001 on, 2026-12-25)."""
    import csv, gzip
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < days * 86400:
        return
    tmp, off, head, n = path + ".part", 0, None, 0
    with gzip.open(tmp, "wt", newline="", encoding="utf-8") as f:
        while head is None or n == 50000:
            time.sleep(2)
            r = netfetch.request("GET", f"{base}/{res}.csv", params={"$limit": 50000, "$offset": off, "$order": ":id"}, headers={**UA, "Accept": "*/*"}, timeout=(20, 300))
            if r.status_code != 200:
                raise RuntimeError(f"{res}: HTTP {r.status_code}")
            rows = list(csv.reader(io.StringIO(r.content.decode("utf-8-sig"), newline="")))
            if not rows or head not in (None, rows[0]):
                raise RuntimeError(f"{res}: page at row {off} has other columns than the first")
            csv.writer(f).writerows(rows if head is None else rows[1:])
            head, n = rows[0], len(rows) - 1
            off += n
    if off:
        os.replace(tmp, path)
    else:
        os.remove(tmp)


def _wa_more():
    """data.wa.gov's other two WDFW tables: Cowlitz hatchery adult plants (uxv7-rc56) as stock_events; the RMIS release records (cfma-aqzr) kept whole."""
    for r in _soc_all("uxv7-rc56", "WDFW Cowlitz adult plants", "west-wa-uxv7", 14, "https://data.wa.gov/resource"):
        d = next((str(v) for k, v in r.items() if re.search(r"(?i)date", k) and v), "")
        _gen_ev("WA", "WDFW Tacoma Power Cowlitz hatchery adult plants", next((v for k, v in r.items() if re.search(r"(?i)(plant|release).*(site|location|water)|water|site", k) and v), ""),
                d[:10], next((v for k, v in r.items() if re.search(r"(?i)species", k) and v), ""), next((v for k, v in r.items() if re.search(r"(?i)^(number|count|quantity|total)|number", k) and v), ""),
                "; ".join(f"{k}={v}" for k, v in r.items() if v and not re.search(r"(?i):@", k))[:280])
    rows = _soc_all("cfma-aqzr", "RMIS release records (WDFW)", "west-wa-cfma", 30, "https://data.wa.gov/resource")
    if rows:
        p = os.path.join(NATIONAL, "wa_rmis_releases.csv.gz")
        pd.DataFrame(rows).to_csv(p + ".part", index=False, compression="gzip")
        os.replace(p + ".part", p)       # in its place, never into it: on the laptop the file is a read-only link (2026-12-29)
    for res, nm in (("dpqw-kc2b", "creel_summary_counts"), ("9q4e-xhag", "hatchery_adult_salmon_returns"), ("65me-p2av", "salmonid_population_indicators")):
        _soc_to_file(res, os.path.join(NATIONAL, f"wa_{nm}_all.csv.gz"))


def _nm_reports():
    """NMDGF's weekly stocking report PDFs (WordPress download manager list: each record's id gives the file)."""
    def lst_():
        j = netfetch.request("GET", "https://wildlife.dgf.nm.gov/wp-json/wp/v2/wpdmpro", params={"search": "stocking report", "per_page": 100, "_fields": "id,slug,date,title"},
                             headers={**UA, "Accept": "*/*"}, timeout=(20, 120)).json()
        return {"rows": [dict(id=x["id"], slug=x["slug"], date=x["date"][:10], title=html.unescape(x["title"]["rendered"])) for x in j]}
    for x in (_kept("west-nm-report-list", lst_, "NMDGF's stocking report list", 7) or {}).get("rows", []):
        for l in _pdf_lines(f"https://wildlife.dgf.nm.gov/download/{x['slug']}/?wpdmdl={x['id']}", f"west-nm-pdf-{x['id']}", f"NMDGF {x['title']}", 10 ** 6):
            _gen_plan("NM", f"NMDGF {x['title']} ({x['date']})", "", l, "weekly stocking report PDF line", window=x["date"], year=int(x["date"][:4]))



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
    _west("CA")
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
    _stocked(st, st.water, "CA:plan", [f"{l_} (CDFW)" for l_ in st.label], somewhere=True, hs=st.hs.where(st.hs.ne(""), None))
    pts = [(i_, p_) for i_, g_ in zip(st.index, st.geometry) for p_ in _along(g_)]
    if not pts:
        return [], []
    pg = gpd.GeoDataFrame(dict(i=[i_ for i_, _ in pts]), geometry=[p_ for _, p_ in pts], crs=CRS)
    return [_ev(pg, "CDFW stocking plan", st.water.reindex(pg.i).values, d["year"], True,
                st.label.reindex(pg.i).values, extent=st.geometry.reindex(pg.i).values, somewhere=True)], []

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
    species to fish() (full), and, as CT DEEP's, the trout records: per site its latest year with trout, its latest with
    brook trout, its latest with stocked trout only (a stocking record: _catch), and its latest of 2 species or more with
    none ("no trout")."""
    s = s.assign(who=pd.Series(who, index=s.index).values)
    _fish.append(gpd.GeoDataFrame(dict(kind=[f"{w} survey" for w in s.who], water=s.water.values, year=s.year.values,
                                       species=s.species.values, full=True,
                                       label=[f"{w} fish sample {int(y)}" for w, y in zip(s.who, s.year)]),
                                  geometry=s.geometry.values, crs=CRS))
    # a site's samples of one year are one record, with every species any of them found (2026-12-25: Armstrong Creek was
    # sampled three times in 1999; which of the three was named changed from build to build, and with it the creek's
    # wild brook trout)
    s = s.assign(site=[f"{g.x:.0f},{g.y:.0f}" for g in s.geometry]).reset_index(drop=True)
    by = s.groupby(["site", "who", "year"], sort=True)
    s = s.loc[by.head(1).index].set_index(["site", "who", "year"]).sort_index().assign(
        species=by.species.agg(lambda v: ", ".join(sorted({x for t_ in v for x in _fish_names(t_)})))).reset_index()
    s["trout"], s["only"], s["wild"] = zip(*map(_catch, s.species)) if len(s) else ([], [], [])
    s["n"] = [len(_fish_names(v)) for v in s.species]
    s = s[s.trout | (s.n >= 2)].sort_values(["year", "who"], kind="stable")
    # its latest with trout, its latest with brook trout among them where that one is older, its latest with none
    keep = s.groupby(["site", "trout", "wild", "only"]).tail(1)
    tr = [", ".join(_origin_first(x) for x in _fish_names(v) if fishspecies.is_trout(x)) for v in keep.species]
    lab = [(_stocked_words(w, y, t_) if o_ else f"{w} fish sample {int(y)}: " + (t_ if f_ else f"no trout ({k} other species)"))
           for w, y, t_, f_, k, o_ in zip(keep.who, keep.year, tr, keep.trout, keep.n, keep.only)]
    return _ev(keep, _survey_kinds(keep.who, keep.only), keep.water, keep.year.values, keep.trout.values, lab,
               brook=keep.wild.values)


def _trout_names(species):
    """The trout and char (and grayling) a sample names, as its text has them; not the salmon and whitefish."""
    g = dict(troutspecies.GROUPS)
    of = {*g["Trout"], *g["Char"], "grayling"}
    return [x for x in _fish_names(species) if set(troutspecies.named(x)) & of or re.fullmatch(r"(?i)(?:(?:wild|stocked|hatchery) )?trout(?: species)?", x)]


def _finds(s, who, how, kind=None):
    """The finds of trout in samples that did not take every fish (s: water, year, species, geometry): a count of trout alone, a
    snorkel count, spawning beds, a museum's fish, a list of what a program caught. A trout in one is trout found, as in any survey; no
    trout in one says nothing. Per site its latest year with trout, with brook trout and with stocked trout only, as _community.
    how: the survey in words ("electrofishing", "creel survey": then anglers caught it, and it is no survey); kind: the name its stored
    samples go by, where the card's is another. Until 2026-12-29 these
    were stored for the species line alone: North Bitch Creek (Jackson) had cutthroat in 2015, and its card's record was a survey of
    2005 with none."""
    s = s[pd.to_numeric(s.year, errors="coerce").notna().to_numpy()]
    s = s.assign(tr=[_trout_names(v) for v in s.species], who=who, site=[f"{g.x:.0f},{g.y:.0f}" for g in s.geometry])
    s = s[s.species.map(names_trout).astype(bool)].reset_index(drop=True)          # (steelhead alone are fish from the sea)
    if not len(s):
        return _ev(s, "survey", "", [], [], [], brook=[]).assign(aimed=True)
    by = s.groupby(["site", "year"], sort=True)
    s = s.loc[by.head(1).index].set_index(["site", "year"]).sort_index().assign(
        tr=by.tr.agg(lambda v: sorted({x for t in v for x in t}))).reset_index()
    s["_t"], s["only"], s["wild"] = zip(*(_catch(", ".join(t)) for t in s.tr))
    s = s.sort_values("year", kind="stable").groupby(["site", "only", "wild"]).tail(1).sort_index()
    catch = how == "creel survey"
    fish = [", ".join(_origin_first(x) for x in t) for t in s.tr]
    lab = [_stocked_words(who, y, t, how) if o else f"anglers' catch {int(y)}: {t} ({who} creel survey)" if catch else f"{who} {how} {int(y)}: {t}"
           for y, t, o in zip(s.year, fish, s.only)]
    kinds = [k if o or not catch else "angler catch" for k, o in zip(_survey_kinds([kind or who] * len(s), s.only), s.only)]
    return _ev(gpd.GeoDataFrame(s, geometry="geometry", crs=CRS), kinds, s.water, s.year.values, True, lab, brook=s.wild.values & (not catch)).assign(aimed=True)


ON_CREEK = "agency survey, place on the creek not given"      # its creek is known and its place on it isn't (_creek_surveys): on the card with
                                                             # its year and in the species line, in no score (11_context.py, as NOT_EXACT)
# the stored records of trout (fish()) that are no find of trout in a survey, by their kind, in the words of trout_finds_left.csv; a survey
# file's says its own (surveyfiles.why)
NOT_FINDS = {
    "GBIF record (coarse)": "GBIF's copy, its place good to about 0.7 mi: which creek is a guess",
    "GBIF record (square)": "GBIF's copy, its place cut off to a square 0.6 mi wide: which creek is a guess",
    "GBIF record": "GBIF's copy of a museum's or agency's list, which names no survey: on the species line, not scored",
    "iNaturalist (GBIF)": "a sighting only GBIF's copy has, not iNaturalist's own list: on the species line, not scored",
    "report table (placed by water name)": "a report that names the creek and no place on it: on the species line, not scored",
    "USGS fish survey (placed by creek name)": "a sample that names the creek and no place on it: on the species line, not scored",
    "UW stream species record": "a sample the University of Wyoming's later copy of the same dataset does not have",
    "TWRA brook trout restoration": "brook trout put there, not found there",
    "CDFW lake survey": "a lake's",
    ON_CREEK: "a survey of the creek that gives no place on it: on the card with its year, not scored",
    "list of trout waters (document)": "a document's list of trout waters, no survey",
}


def why_no_find(kind):
    """Why a stored record of trout of this kind is no trout record; None where nothing says (11_context.py warns of it)."""
    import surveyfiles
    return NOT_FINDS.get(kind) or surveyfiles.why(kind)


def names_trout(species):
    """Whether a stored sample names a trout or char of the creek: steelhead alone are fish from the sea (the species filter's)."""
    return any(set(troutspecies.named(x)) != {"steelhead"} for x in _trout_names(species))


def gbif_surveys(gb):
    """GBIF's records (gbiffish.records) of a data set that is a survey's own list, its places exact (data/survey_record_is.csv, "gbif:"
    and the data set's name): (every record, theirs of the kind a survey file's have; their finds of trout, for told_once)."""
    import surveyfiles
    gb = gb[~_told_by_maris(gb)].reset_index(drop=True)
    kind, out = gb.kind.to_numpy(object).copy(), []
    name = gb.label.str.replace(r"\s\d{4}$", "", regex=True)
    for x in sorted(set(name[gb.kind.eq("GBIF record")])):
        r, on = surveyfiles.record_is("gbif:" + x), (name.eq(x) & gb.kind.eq("GBIF record")).to_numpy()
        if r["is"] == "find":
            kind[on] = f"{r['who']} survey record"
            out.append(_finds(gb[on & ~gb.water.map(lake_name).astype(bool).to_numpy()], r["who"], r["how"]))
    return gb.assign(kind=kind), [f for f in out if len(f)]


def told_once(ev):
    """The trout records without the finds (_finds, _counted: aimed) another record tells of: the same year within REPRINT_M (near: farther on the
    same creek, for a sample known by its square), and without a survey's "none" another survey tells too. The programs' own
    data and the documents give the numbers; of two that don't, the first read stays."""
    plain = lambda e: e.drop(columns=[c for c in ("aimed", "near") if c in e])
    keep = [plain(e) for e in ev]
    for i, e in enumerate(ev):
        if "aimed" in e and len(e):
            others = [o for j, o in enumerate(keep) if len(o) and (j < i or j > i and "aimed" not in ev[j])]
            k = _not_told_again(e.drop(columns="aimed"), others)
            keep[i] = plain(k if k.trout.all() else _not_told_again(k, others, found=False))
    return keep


_ORIGIN = r"(?i)\b(?:stocked|hatchery)\b"


def _fish_names(species):
    """The species of a sample's text (", " between them), a fish's origin kept with it: "Brown Trout, Stocked" is one."""
    return [x.strip() for x in re.split(r",\s+(?!(?:wild|stocked|hatchery)\b\s*(?:,|$))", str(species or ""), flags=re.I) if x.strip()]


def _origin_first(x):
    """"Brown Trout, Stocked" as the card says it: "stocked brown trout"."""
    return re.sub(r"(?i)^(.*?), (wild|stocked|hatchery)$", lambda m: f"{m.group(2).lower()} {m.group(1).lower()}", x)


def _catch(species):
    """What a sample's trout are evidence of: (trout caught, every trout caught a stocked one, wild brook trout among them).
    Where the source tells stocked fish from wild (Connecticut's "Brown Trout, Stocked"), a sample of stocked trout alone
    says that the water is stocked and nothing of wild trout (2026-12-29: 282 of CT DEEP's 1,047 trout samples in ne_ct's
    box; until then each gave its creek "trout found"). A hybrid ("brook trout x brown trout") is no brook trout."""
    tr = [x for x in _fish_names(species) if fishspecies.is_trout(x)]
    own = [x for x in tr if not re.search(_ORIGIN, x)]
    return bool(tr), bool(tr) and not own, any(fishspecies.name(x) == "brook trout" for x in own)


def _stocked_words(who, year, what, how="sample"):
    """The card's words for a sample of stocked trout alone (the user's wording, 2026-12-29)."""
    what_ = re.sub(_ORIGIN + r"\s*", "", what)
    return f"stocked trout caught in {int(year)}: {what_} ({who} {how})"


def _survey_kinds(who, only):
    """The kinds of survey records: "<agency> survey", or the stocking record a sample of stocked trout alone is."""
    return [f"stocking (fish in a {w} survey)" if o else f"{w} survey" for w, o in zip(who, only)]


# USGS's compilation of brook trout counts in southern Appalachia, 1958-2021 (ScienceBase 6439af5dd34ee8d4ade231f8,
# doi:10.5066/P9DQID6G, public domain): 7,939 samples by ten agencies and universities (Shenandoah National Park, VA
# DWR, NCWRC, TWRA, GA DNR, the Smokies...), YOY and adults per pass, zero catches kept (the sources audit's studies
# list, 2026-12-03). A sample that caught brook trout is a trout record (wild brook trout: the counts are of wild fish).
# A zero catch says only that no brook trout were caught, not that no trout were (the samples count brook trout
# alone), so it is no "no trout" record. Georgia DNR's and the NCWRC's samples (1,090) give no coordinates but their NHDPlus
# line's number (COMID): each counts for its line, where the stream's name agrees (nhdline.py; until 2026-12-29 they were
# dropped)
USGS_BKT_ITEM = "https://www.sciencebase.gov/catalog/item/6439af5dd34ee8d4ade231f8"


BKT_KIND = "USGS brook trout survey"


def _usgs_bkt():
    import surveyfiles
    p = surveyfiles.user_file("usgs_se_brook_trout", ".csv")     # www.sciencebase.gov refuses Claude's agents
    if not p:
        print(f"NOTE: USGS's southern Appalachian brook trout counts are a file for the user to download "
              f"({USGS_BKT_ITEM}) into {surveyfiles.INBOX}/us/usgs_se_brook_trout/; left out")
        return [], []
    t = pd.read_csv(p, na_values=["NA"])
    n = t.filter(regex=r"^pass\d_(?:YOY|Adult)$").sum(axis=1, min_count=1)
    t = t.assign(n=n, year=pd.to_datetime(t.SampleDate, errors="coerce", format="%m/%d/%Y").dt.year,
                 StreamName=t.StreamName.fillna("").astype(str).str.strip())
    t = t[t.n.notna() & (t.year >= RECORDS_SINCE)]
    at = t[t.Latitude.between(_S, _N) & t.Longitude.between(_W, _E)]
    at = gpd.GeoDataFrame(at.assign(comid=np.nan), geometry=gpd.points_from_xy(at.Longitude, at.Latitude), crs=4326).to_crs(CRS)
    # a sample with its line's number and no coordinates: on that line (nhdline.py)
    on = t[(t.Latitude.isna() | t.Longitude.isna()) & t.COMID.notna()]
    on = gpd.GeoDataFrame(on.assign(comid=on.COMID), geometry=nhdline.place(on.COMID, on.StreamName), crs=CRS)
    g = gpd.GeoDataFrame(pd.concat([at, on[on.geometry.notna()]], ignore_index=True), crs=CRS)
    g = g[g.intersects(_area_u)].reset_index(drop=True)
    if not len(g):
        return [], []
    # a brook trout count of zero speaks for brook trout alone: a line on the card (dna_none)
    zero = g[g.n == 0]
    _dna.append(gpd.GeoDataFrame(dict(species="brook trout", year=zero.year, water=zero.StreamName, agency=zero.Source, lake=False,
                                      how="survey", comid=zero.comid), geometry=zero.geometry, crs=CRS))
    g = g[g.n > 0]
    # each site's latest year, by its largest count (more than one sample a year: not whichever the sort left last)
    g = g.sort_values(["year", "n"], kind="stable").groupby([g.geometry.x.round(1), g.geometry.y.round(1)]).tail(1)
    lab = [f"{s_} brook trout sample {int(y)}{', on this creek' if pd.notna(c) else ''}: brook trout ({int(k)})"
           for s_, y, k, c in zip(g.Source, g.year, g.n, g.comid)]
    return [_ev(g, BKT_KIND, g.StreamName, g.year.values, True, lab, lake=False, brook=True).assign(comid=g.comid)], []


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


# Shenandoah National Park's Aquatic Macroinvertebrate and Fisheries Monitoring (NPS DataStore 2317445, the 2026-03-09
# export, public domain): the park's electrofishing visits since 1982 at about 250 sites, every species found (game fish
# measured one by one, the others counted), "No Fish" visits kept. The CSV tables of its Access database: R_SiteVisits
# (visit, date, site), W_FI_Gamefish and W_FI_Non_Gamefish (species per visit), R_zdd_Sites (UTM 17N, NAD83: the
# lat/lon columns are rounded to 0.01 degree), W_FI_zdd_FISH_Species (codes). Its VA_DGIF_CWSS tables are the same visits
# as DGIF's cold water stream survey holds them (1,544 of 1,549 shared), so they aren't read twice. A park visit takes
# every fish: a community sample (_community; a visit with no trout among two or more species is a "no trout" record
# under the scores' rule: recent, and no later survey found trout)
SHEN_FISH_REF, SHEN_FISH_EXTENT = 2317445, (-78.85, 38.15, -77.95, 39.05)
SHEN_FISH_URL = "https://irma.nps.gov/DataStore/DownloadFile/756546"


def _shen_fish():
    """The CSV zip of the reference page, from irma.nps.gov's DataStore (a public API used within its terms,
    netfetch.API_TERMS), or the user's copy of it."""
    if not _meets(SHEN_FISH_EXTENT):
        return [], []
    import zipfile, surveyfiles
    p = surveyfiles.user_file("shen_fish", ".zip") or f"{NATIONAL}/shen_fish/shen_fish_csv.zip"
    if p.startswith(NATIONAL):
        os.makedirs(os.path.dirname(p), exist_ok=True)

        def refresh():
            r = netfetch.fetch("GET", SHEN_FISH_URL, headers=UA, timeout=(30, 900))
            with open(p + ".tmp", "wb") as o:
                o.write(r.content)
            os.replace(p + ".tmp", p)
        try:
            if not os.path.exists(p) or time.time() - os.path.getmtime(p) > 180 * 86400:
                netfetch.keep_old(p, refresh, "Shenandoah NP's fisheries monitoring")
        except Exception as e:      # noqa: BLE001
            print(f"NOTE: Shenandoah NP's fisheries monitoring not read ({netfetch._short(e)}); left out")
            return [], []
    try:
        z = zipfile.ZipFile(p)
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
    import surveyfiles
    ps = [surveyfiles.user_file("usgs_shen_valley", "reachinfo.csv"), surveyfiles.user_file("usgs_shen_valley", "fishcatch.csv")]
    if not all(ps):                                               # www.sciencebase.gov refuses Claude's agents
        print(f"NOTE: USGS's Shenandoah Valley fish communities are two files for the user to download "
              f"({USGS_SHEN_VALLEY}) into {surveyfiles.INBOX}/VA/usgs_shen_valley/; left out")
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
            rows.append(dict(water=best, year=x.year, species=spp.get(x.SiteID, ""), geometry=pt, line=line, huc12=x.huc12))
    if not rows:
        return [], []
    g = gpd.GeoDataFrame(pd.DataFrame(rows), geometry="geometry", crs=CRS)
    g = g[g.intersects(_area_u) & (g.year >= RECORDS_SINCE)]
    # (one with trout is told on its creek, inside the watershed it names: _on_creeks)
    on = g.species.map(names_trout).astype(bool)
    ev = _on_creeks([_creek_row(f"{r.water}, {r.huc12}", r.line, r.water, int(r.year), [r.species], "USGS", "fish sample") for r in g[on].itertuples()])
    g = g[~on]
    if len(g):
        _fish.append(gpd.GeoDataFrame(dict(kind="USGS fish survey (placed by creek name)", water=g.water.values,
                                           year=g.year.values, species=g.species.values, full=False,
                                           label=[f"USGS Shenandoah Valley fish sample {int(y)}" for y in g.year]),
                                      geometry=g.geometry.values, crs=CRS))
    return ev, []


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


# Report tables name a water and no place. A row is put on the NHD creek, river or lake of that name inside the map
# where the name is one water's (all the features of the name join into one cluster within PLACE_JOIN_M): a name that
# is more than one water inside the map (Mill Creek, Rock Creek), or no water, keeps the row stored and unplaced, with
# its reason in survey_unplaced.csv; and only rows of a state the map reaches into are tried. A placed row is presence
# only (no "no trout" record), put at the middle of the longest line of its water (the middle of a lake's outline).
PLACE_JOIN_M = 300
UNPLACED = f"{SHARED}/survey_unplaced.csv"       # the report rows no NHD water of one name could take, with why
_KIND_WORDS = re.compile(r"\b(creek|ck|cr|river|riv|r|brook|run|fork|branch|stream|lake|pond|reservoir|slough|"
                         r"canyon|wash)\b\.?")


def _wname(s):
    s = re.sub(r"\(.*?\)", " ", str(s).lower().replace("'", ""))
    s = re.sub(r"\b(n|s|e|w)\.?\s*(?:fk|fork)\b", lambda m: {"n": "north", "s": "south", "e": "east", "w": "west"}[m.group(1)] + " fork", s)
    s = _KIND_WORDS.sub(" ", s)
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


_NAMES = None


def _names():
    """{normalised name: GeoDataFrame of the map's NHD flowlines and waterbodies of that name} (once per run)."""
    global _NAMES
    if _NAMES is None:
        parts = []
        for hu4 in sorted({h for v in REGIONS.values() for h in v["hu4"]}):
            p = f"{NATIONAL}/NHD_H_{hu4}_HU4_GPKG.gpkg"
            if not os.path.exists(p):
                continue
            for layer, kind in (("NHDFlowline", "line"), ("NHDWaterbody", "lake")):
                g = gpd.read_file(p, layer=layer, bbox=(_W, _S, _E, _N), columns=["gnis_name"])
                g = g[g.gnis_name.notna()].to_crs(CRS)
                if len(g):
                    parts.append(g.assign(kind=kind, key=g.gnis_name.map(_wname)))
        allg = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["key", "geometry", "kind"])
        _NAMES = {k: gpd.GeoDataFrame(v, geometry="geometry", crs=CRS) for k, v in allg.groupby("key") if k} if len(allg) else {}
    return _NAMES


_NAMED_LAKES = None


def _named_lakes():
    """NHD's lakes that have a name, inside the map (_names)."""
    global _NAMED_LAKES
    if _NAMED_LAKES is None:
        k = [v[v.kind.eq("lake")] for v in _names().values()]
        k = [v for v in k if len(v)]
        _NAMED_LAKES = gpd.GeoDataFrame(geometry=shapely.make_valid(pd.concat(k).geometry.values), crs=CRS) if k else gpd.GeoDataFrame(geometry=[], crs=CRS)
    return _NAMED_LAKES


def _out_of_lakes(line):
    """A creek's line without what lies in a named lake: a point there stands on no creek of the map."""
    lk = _named_lakes()
    return shapely.difference(line, shapely.union_all(lk.geometry.values[lk.sindex.query(line, predicate="intersects")])) if len(lk) else line


_LAKE_NAMES = None


def _lakes_of(fits, area, said=True):
    """The lakes of a name inside an area: NHD's, else the map's own drawn lakes (05d_lakes.py) that only OpenStreetMap or an
    agency names (Ashe Park Pond, Lake Dense, 2026-12-29). Only where NHD has no lake of the name there, so that no lake a
    list has found already becomes one of two. fits(key) says whether a normalised name (_wname) is the one asked for. said: the
    row says which county or town it means; one that doesn't is not put on a lake only OpenStreetMap names (Virginia's Swan
    Lake with its bowfin is Richmond's, not the pond of that name in the hills), an agency's name being its state's own."""
    global _LAKE_NAMES
    if _LAKE_NAMES is None:
        p, parts = f"{SHARED_DERIVED}/lakes.gpkg", []
        lk = gpd.read_file(p).to_crs(CRS) if os.path.exists(p) else gpd.GeoDataFrame(geometry=[], crs=CRS)
        for c in ("name", "agency_name"):
            if c in lk:
                n = lk[c].astype("string").str.strip()
                n = n.where(~n.str.fullmatch(r"(?i)<?(null|none|n/a)>?|").fillna(True))      # (an agency's empty cell is no name)
                osm = lk["name_src"].isin(["OpenStreetMap", "survey"]) if c == "name" and "name_src" in lk else False
                parts.append(gpd.GeoDataFrame(dict(gnis_name=n, kind="lake", osm=osm, key=[_wname(x) if isinstance(x, str) else "" for x in n]), geometry=lk.geometry, crs=CRS))
        t = pd.concat(parts, ignore_index=True) if parts else gpd.GeoDataFrame(dict(gnis_name=[], kind=[], osm=[], key=[]), geometry=[], crs=CRS)
        t = t[t.key.ne("").to_numpy()].sort_values("osm", kind="stable")
        _LAKE_NAMES = {k: v.drop_duplicates("geometry") for k, v in t.groupby("key")}
    for of in (_names(), _LAKE_NAMES):
        k = [v for n, v in of.items() if fits(n)]
        k = pd.concat(k, ignore_index=True) if k else []
        k = k[(k.kind.eq("lake") & k.intersects(area)).to_numpy()] if len(k) else []
        k = k[~k.osm.to_numpy(bool)] if len(k) and "osm" in k and not said else k
        if len(k):
            return k
    return []


_CTY_GEOM = None
_STATE_GEOM = {}


def _county_area(state, county):
    """The land of the counties a report row names ("Plumas", "Lewis/Cowlitz", "Shasta/Tehama") in a state, as one
    geometry in CRS; None when the row names none we can find (a free-text field, no county file kept)."""
    global _CTY_GEOM
    import derive
    if _CTY_GEOM is None:
        if not os.path.exists(derive.COUNTIES_ZIP) or not os.path.exists(derive.STATES_ZIP):
            _CTY_GEOM = False
        else:
            c = gpd.read_file(f"zip://{derive.COUNTIES_ZIP}", columns=["NAME", "STATEFP"])
            st = gpd.read_file(f"zip://{derive.STATES_ZIP}", columns=["STATEFP", "STUSPS"], ignore_geometry=True)
            _CTY_GEOM = c.merge(st, on="STATEFP").to_crs(CRS)
    if _CTY_GEOM is False or not isinstance(county, str) or not isinstance(state, str):
        return None
    want = {re.sub(r"(?i)\s+county$", "", x).strip().lower() for x in re.split(r"[/;,]", county) if x.strip()}
    of_state = _CTY_GEOM[_CTY_GEOM.STUSPS == state.strip()]
    hit = of_state[of_state.NAME.str.lower().isin(want)]
    if want and not len(hit):
        return _former_county(state.strip(), want)
    return hit.union_all() if want and len(hit) == len(want & set(of_state.NAME.str.lower())) and want <= set(of_state.NAME.str.lower()) else None


_FORMER = {}
def _former_counties(state):
    """{county: its towns' keys (_tkey)} by the USGS names file, for a state whose counties the census file no longer has: Connecticut's
    are planning regions there since 2022, and every report still writes "New London" County. {} where the file isn't kept."""
    if state not in _FORMER:
        f = sorted(glob.glob(f"{NATIONAL}/gnis/{state}_Features_*.txt"))
        q = pd.read_csv(f[-1], sep="|", dtype=str, encoding="utf-8-sig", usecols=["FEATURE_NAME", "FEATURE_CLASS", "STATE_ALPHA", "COUNTY_NAME"]) if f else None
        _FORMER[state] = {} if q is None else q[q.FEATURE_CLASS.eq("Civil") & q.STATE_ALPHA.eq(state) & q.COUNTY_NAME.notna() & q.FEATURE_NAME.str.match(r"(?:Town|City) of ")
                                                ].groupby(lambda i: q.COUNTY_NAME[i].lower()).FEATURE_NAME.agg(lambda v: {_tkey(x) for x in v}).to_dict()
    return _FORMER[state]


def _former_county(state, want):
    """The land of counties the census file no longer has, from their towns in the study area; None where it isn't known."""
    of = _former_counties(state)
    if not want or not want <= set(of):
        return None
    try:
        pl = _places(_CTY_GEOM.STATEFP[_CTY_GEOM.STUSPS == state].iloc[0])
    except netfetch.NetworkDown as e:          # (the towns' lines alone: the surveys that need no county stay)
        if not netfetch.source_out(e):
            raise
        if not any(m["source"] == "tiger_towns" for m in _missing):
            print(f"NOTE: SOURCE NOT READ: the towns' lines ({netfetch.reason(e)}); waters named with a former county of {state} are left out")
            _missing.append(dict(state=state, source="tiger_towns", reason=netfetch.reason(e)))
        return shapely.Polygon()
    towns = pl[pl.kind.eq("town") & pl.key.isin(set().union(*(of[c] for c in want)))]
    return towns.union_all() if len(towns) else shapely.Polygon()        # (a county, and none of it on this map)


def _state_area(state):
    """The land of a state (its counties'), in CRS; None where the county file isn't kept, or no state of ours."""
    _county_area(state, "x")                      # (loads the county file once)
    if _CTY_GEOM is False or state not in set(_CTY_GEOM.STUSPS):
        return None
    if state not in _STATE_GEOM:
        _STATE_GEOM[state] = _CTY_GEOM.geometry[_CTY_GEOM.STUSPS == state].union_all()
    return _STATE_GEOM[state]


def _state_counties(state):
    """The names of a state's counties (TIGER/Line, lower case, without "County"); empty where the file isn't kept."""
    _county_area(state, "x")                      # (loads the county file once)
    if _CTY_GEOM is False or _CTY_GEOM is None:
        return set()
    return set(_CTY_GEOM[_CTY_GEOM.STUSPS == state].NAME.str.lower())


def _water_kind(w):
    """What a report's name says its water is, by its last kind word: "lake", "line" (a stream), or None. "McCloud River" is
    not McCloud Lake (_wname drops the kind words); "Bass Lake Creek" is a creek (fish_recall, s_sierra, 2026-12-18)."""
    last = re.findall(r"(?i)\b(lake|pond|reservoir|res|river|creek|ck|cr|branch|br|fork|run|brook|stream|kill|canal)\b", re.sub(r"\(.*?\)", " ", str(w)))
    return None if not last else "lake" if last[-1].lower() in ("lake", "pond", "reservoir", "res") else "line"


NO_WATER_HERE = "no NHD water of that name in its county or state in the map"
_STREAMS = {"ck": "creek", "cr": "creek", "r": "river", "riv": "river", "br": "branch", "fk": "fork", "bk": "brook"}
def _stream_kinds(w):
    """The words a stream's name says its kind with ({"creek"}; "Hood River, Middle Fork": river and fork): Grays River is not Grays Creek."""
    return {_STREAMS.get(x, x) for x in re.findall(r"\b(river|riv|r|creek|ck|cr|branch|br|fork|fk|run|brook|bk|kill)\b", re.sub(r"\(.*?\)", " ", str(w)).lower())}


_REGISTER = {}
def _one_in_state(w, state):
    """Whether a state has one stream of a name, by the federal register of names (gnisnames.py); False where that isn't read."""
    if state not in _REGISTER:
        try:
            import gnisnames
            from collections import Counter
            g = gnisnames.register([state])
            g = g[g.cls.eq("Stream") & ~g.name.map(gnisnames.historical)]
            _REGISTER[state] = Counter((_wname(n), tuple(sorted(_stream_kinds(n)))) for n in g.name)
        except (OSError, KeyError, ValueError, StopIteration, netfetch.NetworkDown) as e:
            print(f"NOTE: {state}'s register of names not read ({type(e).__name__}): its creeks known by name alone stay on the species line")
            _REGISTER[state] = {}
    return _REGISTER[state].get((_wname(w), tuple(sorted(_stream_kinds(w)))), 0) == 1


def _place_by_name(rows, known=None, sites=None):
    """rows (surveyfiles.pdf_unplaced's table: water, state, county where the source gives one, year, species, lake) -> (placed
    GeoDataFrame, the rows with a geometry; the unplaced rows with a 'why').
    A name is looked up in the row's own county, else in its own state's part of the map: a creek name is many creeks'
    (2026-12-29: one county had been kept a name for a whole table, and the state not asked at all: Shasta County's Bear
    Creek salmon stood on the San Bernardinos' Bear Creek, Washington's Grays River on Oregon's Grays Creek). A row that
    names no county is not placed where the source itself knows waters of that name in several counties of the state.
    known: every row of the source (water, state, county) for that test; rows when left out.
    sites: {(source_id, water): the exact places the same document gives on that water}: of several waters of the name, the one they lie
    on is meant (the Teton River's Moose Creek, not the one in Berry Creek's country: the document has seven sites on it)."""
    names, sites = _names(), sites or {}
    text = lambda d, c: (d[c] if c in d else pd.Series("", index=d.index)).fillna("").astype(str).str.strip()
    keys = pd.DataFrame(dict(state=text(rows, "state"), county=text(rows, "county"), water=text(rows, "water")), index=rows.index)
    keys["doc"] = [d if (d, w) in sites else "" for d, w in zip(text(rows, "source_id"), keys.water)]
    k_ = rows if known is None else known
    of = {}
    for st, c, w in set(zip(text(k_, "state"), text(k_, "county"), text(k_, "water"))):
        said = {x.strip().lower() for x in re.split(r"[/;,]", c)}
        ours = {x for x in said for s in re.split(r"[/,; ]+", st) if s and (x in _state_counties(s) or x in _former_counties(s))}     # ("Great Smoky Mountains NP" is no county)
        of.setdefault((st, _wname(w), _water_kind(w)), set()).update(ours)
    pts, why, its_line = {}, {}, {}
    for key in sorted(set(keys.itertuples(index=False, name=None))):
        st, cty, w, doc = key
        k, want = _wname(w), _water_kind(w)
        states = [x for x in re.split(r"[/,; ]+", st) if x]
        areas = [a for a in (_county_area(x, cty) for x in states) if a is not None] if cty else []
        said = bool(areas)
        if not areas:
            if len(of.get((st, k, want), ())) > 1:
                why[key] = "no county said, and the source knows the name in several counties"
                continue
            areas = [a for a in map(_state_area, states) if a is not None]
        if not areas:
            why[key] = "its state isn't known"
            continue
        area = shapely.union_all(areas)
        if area.is_empty:
            why[key] = NO_WATER_HERE
            continue
        g = names.get(k)
        g = g if g is None or not want else g[g.kind == want]
        if g is not None and len(g) and want == "line" and (its := _stream_kinds(w)):
            g = g[g.gnis_name.map(_stream_kinds).map(lambda x: not x or x == its)]
        if k and want == "lake":
            g = _lakes_of(k.__eq__, area, said)
        if not k or g is None or not len(g):
            why[key] = NO_WATER_HERE
            continue
        u = shapely.union_all(g.geometry.buffer(PLACE_JOIN_M / 2).values)
        parts = [x for x in (u.geoms if u.geom_type == "MultiPolygon" else [u]) if x.intersects(area)]     # (whole waters: a river on the state line has pieces on both sides)
        if len(parts) > 1 and doc:
            its = [x for x in parts if any(x.distance(p) <= ONE_CREEK_M for p in sites[doc, w])]
            parts = its if len(its) == 1 else parts
        if len(parts) != 1:
            why[key] = f"the name is {len(parts)} separate waters in its county or state in the map" if parts else NO_WATER_HERE
            continue
        g = g[g.intersects(parts[0])]
        g = g.assign(geometry=g.intersection(area))         # (the place itself inside the county)
        line = g[g.kind == "line"]
        line = line[line.length > 0]
        if len(line):
            dry = line.geometry.map(_out_of_lakes)          # (the Smith River's longest line is its bed under Philpott Lake: 0.8 mi from any drawn creek)
            dry = dry if dry.length.max() > 0 else line.geometry
            big = dry.loc[dry.length.idxmax()]
            big = max((x for x in big.geoms if x.length), key=lambda x: x.length) if hasattr(big, "geoms") else big
            pts[key] = big.interpolate(0.5, normalized=True)
            if said or (len(states) == 1 and _one_in_state(w, states[0])):
                its_line[key] = shapely.union_all(line.geometry.values)
        elif g.area.max() > 0:
            pts[key] = g.geometry.loc[g.area.idxmax()].representative_point()
        else:
            why[key] = NO_WATER_HERE
    at = pd.Series([pts.get(x) for x in keys.itertuples(index=False, name=None)], index=rows.index, dtype=object)
    ok = at.notna()
    # (line: the creek itself, where the row's county or the register of names says that it is this one and no other of its name)
    line_ = pd.Series([its_line.get(x) for x in keys[ok].itertuples(index=False, name=None)], index=rows.index[ok], dtype=object)
    placed = gpd.GeoDataFrame(rows[ok].assign(water=keys.water[ok], line=line_).reset_index(drop=True), geometry=list(at[ok]), crs=CRS)
    bad = rows[~ok].assign(why=[why[x] for x in keys[~ok].itertuples(index=False, name=None)])
    return placed, bad


RATINGS = f"{ROOT}/data/stream_ratings.csv"
RATED = {"I": "expected to hold native or wild trout", "II": "trout should last the year", "III": "trout in spring and early summer, by stocking",
         "IV": "no trout for much of the year"}
def _rated():
    """An agency's rating of its trout streams of long ago (data/stream_ratings.csv, tools/fish_documents.py: West Virginia's of
    1975-80): each stream's whole line in its counties, as the card's water class with the rating's years; a stretch
    rated apart is named in the words. Too old for a designation: no score reads it."""
    import waternames as wn
    from config import AREA_STATES
    r = pd.read_csv(RATINGS, dtype=str, keep_default_na=False)
    r = r[r.state.isin(set(AREA_STATES))]
    found, lost = {}, []
    for i, (st, w, cty) in zip(r.index, zip(r.state, r.water, r.county)):
        _county_area(st, "x")                     # (loads the county file once)
        if _CTY_GEOM is False:
            print("NOTE: no county file kept: the old stream ratings are left out")
            break
        area = _place_area([], cty.split("/"), _CTY_GEOM.STATEFP[_CTY_GEOM.STUSPS == st].iloc[0])
        if area is None:
            continue
        nl = _named_lines()
        nl = nl[nl.intersects(area)]
        names = sorted(set(nl.gnis_name))
        fit = {n: 0 if _wkey(n) == _wkey(w) else 1 + f[0] if (f := wn.fit(w, n)) is not None and f[0] < 3
               else 9 if n.startswith(w + " ") else None for n in names}       # ("North Fork South Branch", the Potomac River's)
        fit = {n: f for n, f in fit.items() if f is not None}
        best = [n for n, f in fit.items() if f == min(fit.values())]
        line, why = _one_creek(nl[nl.gnis_name.isin(best)].assign(geometry=lambda d: d.intersection(area)), longest=ONE_CREEK) if len(best) == 1 else (None, f"{len(best)} names")
        if line is None or line.is_empty:
            lost.append(f"{w} ({cty}: {why})")
        else:
            found[i] = (best[0], line)
    rows = []
    r = r.loc[list(found)].assign(name=lambda d: [found[i][0] for i in d.index])
    for (_, n, _, who, yrs), g in r.groupby(["state", "name", "county", "agency", "years"], sort=False):
        whole, parts = g[g.part.eq("")], g[g.part.ne("")]
        say = [f"class {c}, {RATED[c]}" for c in whole.rated_class] + [f"class {c} ({p})" for c, p in zip(parts.rated_class, parts.part)]
        rows.append((n, f"{'; '.join(say)}, in {who}'s trout stream rating of {yrs}", found[g.index[0]][1]))
    if lost:
        print(f"rated streams with no line here: {'; '.join(lost)}")
    if rows:
        g = gpd.GeoDataFrame(dict(name=[x[0] for x in rows], label=[x[1][0].upper() + x[1][1:] for x in rows]), geometry=[x[2] for x in rows], crs=CRS)
        _class_waters(g, g["name"], g.label, note=True)
    return [], []


ID_SPAWN = "https://www.arcgis.com/sharing/rest/content/items/6c437c1c843c4e85ab2ebc86427eabcf/data"
def _id_spawning():
    """Idaho DEQ's map of salmonid spawning streams (2014, its package of 2025): for each species the streams it may
    spawn in, by NHDPlus line, with the week spawning starts and the week the last fry leave the gravel. A potential
    worked out from habitat, not a survey: the card's water class. The package is a 7z file of a geodatabase; its table
    is kept beside it (data/raw/_national/id_spawning.csv.gz), read again once a year."""
    import nhdline, tempfile
    p = f"{NATIONAL}/id_spawning.csv.gz"
    def refresh():
        import nhdplus, pyogrio
        with tempfile.TemporaryDirectory() as tmp:
            r = netfetch.fetch("GET", ID_SPAWN, headers=UA, timeout=(30, 900))
            with open(f"{tmp}/a.7z", "wb") as o:
                o.write(r.content)
            nhdplus.unpack(f"{tmp}/a.7z", ["*.gdb/*"], tmp)
            db = next(d for d, _, f in os.walk(tmp) if d.endswith(".gdb"))
            cols = ["SpeciesName", "COMID", "SpawnStartDate", "EmergenceEndDate"]
            t = pd.concat([pyogrio.read_dataframe(db, layer=n, columns=cols, read_geometry=False)
                           for n, _ in pyogrio.list_layers(db) if set(cols) <= set(pyogrio.read_info(db, layer=n)["fields"])], ignore_index=True)
        t[~t.SpawnStartDate.str.contains("No Spawning")].drop_duplicates().to_csv(p + ".tmp", index=False, compression="gzip")
        os.replace(p + ".tmp", p)
    try:
        if not os.path.exists(p) or time.time() - os.path.getmtime(p) > 365 * 86400:
            netfetch.keep_old(p, refresh, "Idaho DEQ's salmonid spawning streams")
        t = pd.read_csv(p, compression="gzip")
    except netfetch.NetworkDown:
        raise
    except Exception as e:      # noqa: BLE001
        print(f"NOTE: Idaho DEQ's salmonid spawning streams not read ({netfetch._short(e)}); left out")
        _missing.append(dict(state="ID", source="id_spawning", reason=netfetch.reason(e)))
        return [], []
    v2 = nhdline.lines()
    if v2 is None:
        return [], []
    q = v2[["comid", "gnis_name", "geometry"]].merge(t, left_on="comid", right_on="COMID")
    week = lambda s: re.match(r"([A-Z][a-z]{2}) (\d\d)-(\d\d)", str(s))          # "May 01-07 (Week 1)"
    q = q[[bool(week(a) and week(b)) for a, b in zip(q.SpawnStartDate, q.EmergenceEndDate)]]
    if len(q):
        lab = []
        for n, a, b in zip(q.SpeciesName, q.SpawnStartDate, q.EmergenceEndDate):
            a, b = week(a), week(b)
            n = str(n).strip().replace("Spring/Summer", "Spring and summer").replace("Cutthroat", "cutthroat trout").replace("Redband", "Redband trout")
            n = re.sub(r"(Chinook|Coho)(?! salmon)", r"\1 salmon", n)
            lab.append(f"{n} may spawn here from about {a[1]} {int(a[2])}, last fry out of the gravel by about {b[1]} {int(b[3])} (Idaho DEQ, 2014)")
        _class_waters(q, q.gnis_name, lab, comid=q.comid)
    return [], []


NOT_EXACT = "angler catch, place not exact"     # a catch known by its water and its town or county: on the card with its year, in no score
                                                # (11_context.py: no trout found; 2026-12-29)
CATCH_NEAR_M = 5000        # a catch with only its water's name stands for this much of it (as far as any record of trout goes)
def _catch_place(water, town, county, state):
    """Where a catch known by its water's name and its town was made: (the creek's stretch in the town, or a point in the
    lake; whether the town has it). Where the town has no such water (anglers give the nearest town, or their own), the
    county's one water of that name, if the whole county is on the map and the creek is short (CATCH_NEAR_M each way).
    None where neither says which water it is, or where on a long river."""
    lake = bool(re.search(LAKE, water)) and not re.search(RUNNING, water)
    name = re.sub(r"\s*\(.*?\)", "", water)
    for area, by_town in ((_place_area([town], None, state), True), (_place_area([], county, state), False)):
        if area is None or not by_town and area.difference(_area_u).area > 0.02 * area.area:
            continue
        if lake:
            g = _lakes_of(_wname(name).__eq__, area)
            if len(g) and shapely.union_all(g.buffer(PLACE_JOIN_M / 2).values).geom_type == "Polygon":
                return g.geometry.iloc[0].representative_point(), by_town
        else:
            x = _named_lines()
            x = x[(x.key == _wkey(name)) & x.intersects(area)]
            line, _ = _one_creek(x.assign(geometry=x.intersection(area)), longest=ONE_CREEK)
            if line is not None and not line.is_empty and (by_town or line.length <= 2 * CATCH_NEAR_M):
                return line, by_town
    return None


def _catches(t, fips, program):
    """The catches of a state's angler program (t: species, year, water, town, county, inches): each a sighting, no survey,
    placed on the water's stretch in its town, else its county (_catch_place). One record a species and stretch, its
    latest catch; every one is stored (fish())."""
    t = t[t.year.between(RECORDS_SINCE, THIS_YEAR)]
    mode = lambda v: v.mode().iat[0] if len(v.mode()) else ""
    t = t.assign(county=t.county.where(t.town.eq(""), t.groupby("town").county.transform(mode)),
                 lake=t.water.str.contains(LAKE) & ~t.water.str.contains(RUNNING))
    at = {k: _catch_place(*k, fips) for k in dict.fromkeys(zip(t.water, t.town, t.county))}
    lost = {k[0] for k, v in at.items() if v is None}
    print(f"{program}: {sum(v is not None for v in at.values())} waters and towns placed; {len(lost)} waters off this map or not told apart")
    t = t[np.array([at[k] is not None for k in zip(t.water, t.town, t.county)], bool)]       # (none read: an empty list would pick columns)
    ev, rows = [], []
    for (w, town, cty, sp), g in t.groupby(["water", "town", "county", "species"]):
        geom, by_town = at[w, town, cty]
        last = g.sort_values("year", kind="stable").iloc[-1]
        if geom.geom_type != "Point":
            geom = max(getattr(geom, "geoms", [geom]), key=lambda x: x.length).interpolate(0.5, normalized=True)
        where = f", somewhere on this water in {town}" if by_town else ", somewhere on this water" + (f" (town given: {town})" if town else "")
        rows.append(dict(water=w, year=int(last.year), sp=sp, lake=bool(last.lake), geometry=geom, label=(
            f"{sp[0].upper() + sp[1:]} caught {int(last.year)}" + (f" ({last.inches:g} in)" if last.inches > 0 else "") + where
            + (f"; {len(g)} such catches since {g.year.min()}" if len(g) > 1 else "") + f" ({program})")))
    if not rows:
        return ev
    q = gpd.GeoDataFrame(rows, crs=CRS)
    salmon = np.array([set(troutspecies.named(s)) <= {"atlantic"} for s in q.sp])
    for d, to in ((q[~salmon], ev), (q[salmon], _sal_ev)):
        if len(d):
            to.append(_ev(d, NOT_EXACT, d.water, d.year, True, d.label, lake=d.lake))
    _fish.append(gpd.GeoDataFrame(dict(kind=NOT_EXACT, water=q.water, year=q.year, species=q.sp.map(fishspecies.name), full=False,
                                       label=q.label), geometry=q.geometry, crs=CRS))
    return ev


def _vt_catches():
    """Vermont's Master Angler program (vtcatches.py): the notable catches since 2010, by water and town."""
    import vtcatches
    lost = lambda sp, e: _missing.append(dict(state="VT", source=f"vt_master_angler ({sp})", reason=netfetch.reason(e)))
    return _catches(vtcatches.rows(lost), "50", "Vermont's Master Angler program"), []


GA_SLAM = "https://services6.arcgis.com/9QlSLDqa0P1cHLhu/arcgis/rest/services/Trout_Slam__view/FeatureServer/1"
def _ga_catches():
    """Georgia DNR's Trout Slam: a brook, a brown and a rainbow trout caught in one year, each with its water and county (no
    town). The anglers' names in the table are not asked for. A tributary ("Jones Creek Trib") has no name to go by."""
    rows = _arc_all(GA_SLAM, "species,county,waterbody,slam_year")
    t = pd.DataFrame(rows, columns=["species", "county", "waterbody", "slam_year"]).fillna("")
    t = t[~t.waterbody.str.contains(r"(?i)\btrib|^other$|^$") & t.species.isin(["brook", "brown", "rainbow"])]
    t = pd.DataFrame(dict(species=t.species + " trout", year=pd.to_numeric(t.slam_year, errors="coerce"), water=t.waterbody.str.strip(), town="",
                          county=t.county.str.replace(r"\s+County$", "", regex=True), inches=float("nan")))
    return _catches(t[t.year.ge(2020)], "13", "Georgia DNR's Trout Slam"), []      # (the program is of the 2020s: a year before it is a slip)


BLM_OR = "https://gis.blm.gov/orarcgis/rest/services/Water/BLM_OR_Fish_Distribution/MapServer"
def _blm_or():
    """BLM's fish distribution lines of Oregon and Washington: the streams where a biologist saw the fish (presence verified,
    field surveyed), by species: designated trout water, as ODFW's lines are. The lines marked by opinion or model are not
    taken, nor a verified absence (one species, no date). The layer dates its entries, not the visits: no survey. Nor does it name
    its streams: a line speaks for the reaches it runs along, not for a creek it meets (along)."""
    names = lambda c: ("coastal cutthroat trout" if c.startswith("ONCLCL") else "cutthroat trout" if c.startswith("ONCL") else "steelhead" if c == "ONMYS"
                       else "rainbow or redband trout" if c.startswith("ONMY") else {"SACO": "bull trout", "SAFO": "brook trout", "SATR": "brown trout"}.get(c))
    wa = []
    for layer in (4, 7):          # resident fish; fish not native there
        g = _try(f"blm_or_{layer}", f"{BLM_OR}/{layer}", where="PRESENCE_CD = 'PV' AND FISH_METHOD = 'Field Surveyed'", fields="SPECIES_CD")
        if not len(g):
            continue
        g = g.assign(fish=g.SPECIES_CD.fillna("").map(names))
        g = g[g.fish.notna()]
        if len(g):
            wa.append(_waters(g, "", g.fish.str[0].str.upper() + g.fish.str[1:] + " water, the fish seen in a field survey (BLM)",
                              brook=g.fish.eq("brook trout").values))
    return [], wa


TWRA_BROOK = "https://services3.arcgis.com/PWXNAH2YKmZY7lBq/arcgis/rest/services/survey123_7cd2df92fab84761ac85f68266585a7e/FeatureServer/0"
def _twra_restored():
    """TWRA's brook trout restorations: where, when and how much of a creek was cleared of other trout or given brook trout
    again, and the barrier below it: words on the card of that creek within the stretch restored. The fish moved in are
    brook trout of that year for the species filter; no survey, and no wild brook trout water by this alone."""
    g = _try("twra_brook_restored", TWRA_BROOK, fields="stream_name,restoration_type,year,stream_length_restored_km,barrier_type,"
             "restoration_technique,species_removed")
    if not len(g):
        return [], []
    text = lambda v: "" if str(v).strip() in ("", "None", "nan", "N/A") else str(v).replace("_", " ").lower()
    g = g.assign(yr=_ms(g.year).dt.year, km=pd.to_numeric(g.stream_length_restored_km, errors="coerce").fillna(0),
                 name=g.stream_name.fillna("").str.strip().str.replace(r"^N\. ", "North ", regex=True).str.replace(r"^E\. ", "East ", regex=True)
                 .str.replace(r"^R\. ", "Right ", regex=True))
    g = g[g.yr.le(THIS_YEAR) & pd.to_numeric(g.year, errors="coerce").abs().gt(86400e3) & g["name"].ne("")]      # (a year typed as "1": Jan 1970)
    if not len(g):
        return [], []
    lab = []
    for r in g.itertuples():
        gone, bar = text(r.species_removed).replace(",", " and "), text(r.barrier_type)
        lab.append(f"Brook trout {'strengthened' if text(r.restoration_type) == 'enhancement' else 'restored'} here in {r.yr}"
                   + (f" along {r.km * 0.6214:.1f} mi" if r.km > 0 else "") + (f", {gone} taken out" if gone else "")
                   + (f", above {'a culvert' if bar == 'culvert' else 'an artificial barrier' if bar == 'artificial' else 'a natural barrier'}" if bar in ("culvert", "artificial", "natural") else "")
                   + " (TWRA)")
    for km, x in g.assign(lab=lab).groupby(g.km.clip(0.3, 5)):
        _class_waters(x, x["name"], x.lab, buffer=km * 1000, note=True)
    put = g[g.restoration_technique.fillna("").str.contains("(?i)stocking|translocation") & (g.yr >= RECORDS_SINCE)]
    if len(put):
        _fish.append(gpd.GeoDataFrame(dict(kind="TWRA brook trout restoration", water=put["name"], year=put.yr, species="brook trout", full=False,
                                           label=[f"TWRA brook trout restoration {y}" for y in put.yr]), geometry=put.geometry, crs=CRS))
    return [], []


REPRINT_M = 100


def _reprinted(g, have):
    """Which samples of a report table (g: year, species; CRS) are a survey sample already read (have: _fish's frames):
    one within REPRINT_M, the same year, naming every species the maps show that the table's names, and half of all of
    them (the sources spell some non-trout names differently). NC DEQ's basin IBI table reprints the Water Quality
    Portal's samples: no species counted twice per program, place and year. A species only the table names joins the
    sample it matched (in place), so nothing stored is lost."""
    out = np.zeros(len(g), bool)
    names = lambda v: {fishspecies.name(re.sub(_ORIGIN + r"\s*", "", x)) for x in str(v).split(", ") if x} - {None, ""}
    shown = lambda v: {x for x in v if fishspecies.shown(x)}
    for h in have:
        if not len(h):
            continue
        survey = h.kind.str.endswith(" survey").to_numpy()
        i_, j_ = h.sindex.query(g.geometry.values, predicate="dwithin", distance=REPRINT_M)
        for i, j in zip(i_, j_):
            if out[i] or not survey[j] or pd.isna(g.year.iat[i]) or h.year.iat[j] != g.year.iat[i]:
                continue
            a, b = names(g.species.iat[i]), names(h.species.iat[j])
            if shown(a) <= b and 2 * len(a & b) >= len(a):
                out[i] = True
                if a - b:
                    h.loc[h.index[j], "species"] = ", ".join(sorted(a | b))
    return out


def _not_told_again(e, others, found=True):
    """The trout records e without those a record of others tells of: the same year within REPRINT_M, trout found by both, or (found False)
    by neither. One with wild brook trout only where the other's line names them; fish in hand never by a test for their DNA, which the
    score takes for less; and a survey known by its creek alone (near: CATCH_NEAR_M, or ON_CREEK) only by records that name every trout it
    found (the Teton River's brown trout of 2025 were in the list of kinds, not in the count told in its stead; Moose Creek's cutthroat of
    2005 gave way to five sites with brook trout alone)."""
    out, dna = np.zeros(len(e), bool), e.kind.isin(DNA_KINDS).to_numpy()
    near = e["near"].to_numpy(float) if "near" in e else np.full(len(e), float(REPRINT_M))        # (_counted: how well the place is known)
    some, by = (e.kind.eq(ON_CREEK).to_numpy() | (near >= CATCH_NEAR_M)) & bool(found), {}
    for d in others:
        i_, j_ = d.sindex.query(e.geometry.values, predicate="dwithin", distance=near)
        # (a place known by its creek: a record of that creek alone, and of the same arm of it: the South Fork Horseshoe's survey of 2000
        # had been dropped as the North Fork's, names that same_water takes for one)
        if (near > REPRINT_M).any():
            far = shapely.distance(e.geometry.values[i_], d.geometry.values[j_]) > REPRINT_M
            one = ~far | np.array([f_ and waternames.one_creek(a_, b_) for f_, a_, b_ in zip(far, e.water.to_numpy()[i_], d.water.to_numpy()[j_])], bool)
            i_, j_ = i_[one], j_[one]
        same = (e.year.to_numpy()[i_] == d.year.to_numpy()[j_]) & (e.trout.to_numpy()[i_] == found) & (d.trout.to_numpy()[j_] == found) & (
            d.label.str.contains("brook trout", case=False).to_numpy(bool)[j_] | ~e.wild_brook.to_numpy()[i_]) & ~d.kind.str.contains("stocking").to_numpy()[j_] & (
            dna[i_] | ~d.kind.isin(DNA_KINDS).to_numpy()[j_])
        out[i_[same & ~some[i_]]] = True
        for i, j in zip(i_[same & some[i_]], j_[same & some[i_]]):
            by[i] = by.get(i, set()) | set(troutspecies.named(d.label.iat[j]))
    for i, k in by.items():
        out[i] = set(troutspecies.named(e.label.iat[i])) <= k
    return e[~out].reset_index(drop=True)


DOC_DNA = "DNA test (document)"
DNA_KINDS = ("USFS eDNAtlas", DOC_DNA)          # (trout's DNA in the water: a find, but not beside a survey of fish that found none)
DOC_LIST = "list of trout waters (document)"
DOC_NONE = " survey, none found"        # (after the surveyor's name: a document's survey with no trout; the card says it with its
                                        # year, and the score reads it where no trout are on record: scoring.none_factor)
DOC_SEEN = "fish seen (document)"        # (a sighting: found, but no survey; 11_context.py puts it on its creek as an iNaturalist one)


def _documents(unplaced, tables=()):
    """The surveys taken out of documents and files (fishdocs.py: data/fish_surveys_documents.csv), by the rules every
    survey here follows. At a place: a survey that found trout is a trout record (its site's latest year, and its latest
    with wild brook trout, as _community; every year is stored), one that took every fish and found none a no-trout
    record; stocked fish it caught are stocking, no wild trout; a species' DNA found is a record of it, no survey of
    fish (as the eDNAtlas's); a single species not found is the card's line for that species alone (dna_none); salmon
    are the species filter's. Without a place: the species at the water where its name is one water's (_place_by_name),
    else a line in survey_unplaced.csv. From RECORDS_SINCE on."""
    import fishdocs
    from config import AREA_STATES
    whole = t = fishdocs.read()
    t = t.assign(source_id=t.source_id.str.split("/").str[0])        # (a survey two documents of one filing tell of is one survey)
    t = t[t.state.isin(set(AREA_STATES)) & (t.year >= RECORDS_SINCE)]
    if not len(t):
        return []
    t = t.assign(surveyor=t.surveyor.map(fishdocs.short), year=t.year.astype(int), dna=t.method.map(fishdocs.is_dna), list=t.method.map(fishdocs.is_list), any=t.species.str.lower().isin(fishdocs.ANY),
                 sp=[troutspecies.ordered(troutspecies.named(x)) for x in t.species], name=t.species.map(fishspecies.name))
    here = t[t.lat.notna()]
    here = gpd.GeoDataFrame(here, geometry=gpd.points_from_xy(here.lon, here.lat), crs=4326).to_crs(CRS)
    here = here[here.intersects(_area_u)].reset_index(drop=True)
    ev = []
    groups = dict(troutspecies.GROUPS)
    trouty = {*groups["Trout"], *groups["Char"], "grayling"}
    def add(g, kind, trout, label, brook=False, to=ev):
        to.append(_ev(g, kind, g.water, g.year, trout, label, brook=brook))
    def words(g):       # "rainbow trout (78), brown trout (120 a mile)"
        out = []
        for r in g.itertuples():
            n = f"{r.fish_per_mile:,.0f} a mile" if r.fish_per_mile > 0 else f"{r.count_:,.0f}" if r.count_ > 0 else ""
            out.append(r.species + (f" ({n})" if n else ""))
        return ", ".join(dict.fromkeys(out))
    named = lambda how, y: how if str(y) in how else f"{how} {y}"          # ("electrofishing in 2008 and 2009")
    here = here.rename(columns={"count": "count_"})
    place = ["source_id", "water", "lat", "lon"]
    yes = here[here.found.eq("yes")]
    # every species found, stored (fish()); a survey already read from its program's own data is not stored twice
    others = list(_fish)            # (the programs' own data: two surveyors' rows in this table are two surveys)
    # (tables: the kinds of the reports' species tables in data/survey_pdf: a survey they hold too is stored once, and
    # told in this table's words, which carry its method and numbers)
    programs = [h for h in others if not h.kind.isin(tables).any()]
    for (dna, lst, who, _), g in yes.groupby(["dna", "list", "surveyor", "source_id"], sort=False):
        first = g.drop_duplicates([*place, "year"])
        sp = g.groupby([*place, "year"]).name.agg(lambda v: ", ".join(sorted({x for x in v if isinstance(x, str)})))       # (no name: a crayfish)
        f = gpd.GeoDataFrame(dict(kind=DOC_DNA if dna else DOC_LIST if lst else f"{who} survey", water=first.water, year=first.year,
                                  species=sp.reindex(pd.MultiIndex.from_frame(first[[*place, "year"]])).values, full=False,
                                  label=[f"{who} {'DNA test' if dna else 'list' if lst else 'survey'} {y}" for y in first.year]),
                             geometry=first.geometry, crs=CRS)
        again = np.zeros(len(f), bool) if dna or lst else _reprinted(f, others)
        told = again & _reprinted(f, programs) if again.any() and len(programs) < len(others) else again
        if told.any():
            its = here.dna.eq(dna) & here.list.eq(lst) & here.surveyor.eq(who)
            here = here[~(its & here.set_index([*place, "year"]).index.isin(pd.MultiIndex.from_frame(first[told][[*place, "year"]])))]
        if (~again).any():
            _fish.append(f[~again].reset_index(drop=True))
    yes, no = here[here.found.eq("yes")], here[here.found.eq("no")]
    kind_unsaid = yes.species.str.lower().eq("trout species")          # trout seen, which kind not told
    # steelhead in a trap or counted as adults are fish on their way to or from the sea, no word on the trout of the creek (as
    # StreamNet's counts, _streamnet_counts): the species filter's, with the salmon
    at_sea = yes.sp.map(set).eq({"steelhead"}) & yes.method.map(fishdocs.is_passing).astype(bool)
    trout = yes[(np.array([bool(set(x) & trouty) for x in yes.sp], bool) | kind_unsaid) & ~at_sea]
    salmon = yes[(np.array([bool(x) and not set(x) & trouty for x in yes.sp], bool) & ~kind_unsaid) | at_sea]
    for d, to in ((trout, ev), (salmon, _sal_ev)):
        x = d[d.dna].drop_duplicates([*place, "year", "species"])
        if len(x):
            add(x, DOC_DNA, True, [f"DNA test for {n}: found, {y} ({w})" for n, y, w in zip(x.species, x.year, x.surveyor)], to=to)
        x = d[d.list & ~d.dna].drop_duplicates([*place, "year", "species", "surveyor"])
        for (*_, y, w), g in x.groupby([*place, "year", "surveyor"], sort=False):      # (no year of trout found, no survey: the card's line)
            name, more = fishdocs.says(g.method.iat[0], g.species)
            to.append(_ev(g.iloc[:1], DOC_LIST, g.water.iloc[:1], np.nan, True,
                          f"{_who_says(w, name)}, {y}: {words(g)}" + "".join(f"; {k}" for k in more), brook="brook trout" in set(g.name)))
        x = d[~d.dna & ~d.list]
        # one survey is one surveyor's at one place in one year: where it used several methods the best evidence speaks
        # (fishdocs.rank: by name alone a count in one pool had hidden the electrofishing estimate, 24 of California's
        # dam surveys) and the others are named, their numbers left out: they count other things
        rows = []
        for (*_, y, st, w), g in x.groupby([*place, "year", "wild_or_stocked", "surveyor"], sort=True):
            # (a method's words can hold one species' own numbers, "13 young of the year": rows of one method go by its name)
            by_name = {}
            for m, o in g.groupby("method", sort=True):
                by_name.setdefault(fishdocs.says(m, ())[0], []).append((fishdocs.rank(m), m, o))
            how = sorted(((min(k[0] for k in v), pd.concat([k[2] for k in v]).sort_index(), n, [k[1] for k in v]) for n, v in by_name.items()),
                         key=lambda k: (k[0], -len(k[1])))
            best, name = how[0][1], how[0][2]
            told = [fishdocs.says(m, best.species)[1] for m in how[0][3]]
            more = [k for k in told[0] if all(k in x_ for x_ in told[1:])]
            also = []
            for _, o, n, _ in how[1:]:
                only = [s_ for s_ in dict.fromkeys(o.species) if s_ not in set(best.species) and s_.lower() != "trout species"]
                also.append(("a " if n.startswith("snorkel count") else "") + n + (f" ({', '.join(only)})" if only else ""))
            seen = all(map(fishdocs.is_sighting, g.method))          # (seen from the bank, "most likely Brook Trout": no wild brook trout sizing from it)
            rows.append((g.index[0], y, st == "stocked", "brook trout" in set(g.name) and st != "stocked" and not seen, w, seen,
                         (_stocked_words(w, y, words(best), name) if st == "stocked" else f"{w} {named(name, y)}: {words(best)}")
                         + "".join(f"; {k}" for k in more) + (f"; also {', '.join(dict.fromkeys(also))}" if also else "")))
        if rows:
            r = pd.DataFrame(rows, columns=["i", "yr", "stk", "brook", "who", "seen", "label"])
            q = x.loc[r.i, [*place, "year", "geometry"]].reset_index(drop=True)
            r = r.assign(site=q.groupby(place).ngroup(), most=_most(r))
            r = r.sort_values("yr", kind="stable").groupby(["site", "who", "stk", "brook", "most", "seen"]).tail(1).sort_index()
            q = q.loc[r.index]
            add(q, [f"stocking (fish in a {w} survey)" if s_ else DOC_SEEN if n_ else f"{w} survey" for w, s_, n_ in zip(r.who, r.stk, r.seen)], True, list(r.label), brook=r.brook.values, to=to)
    # a survey of every fish that found no trout at its site: only where no row of it found one
    none = no[no["any"] & ~no.dna]
    got = trout[~trout.dna].set_index([*place, "year"]).index
    none = none[~none.set_index([*place, "year"]).index.isin(got)]
    # (a count by eye or a trap that saw none did not take every fish: the card's line alone)
    all_ = none.method.map(fishdocs.every_fish).astype(bool)
    by_eye = none[~all_ & ~none.set_index([*place, "year"]).index.isin(none[all_].set_index([*place, "year"]).index)].drop_duplicates([*place, "year"])
    if len(by_eye):
        _dna.append(gpd.GeoDataFrame(dict(species="trout", year=by_eye.year.values, water=by_eye.water.values, agency=by_eye.surveyor.values,
                                          how=[fishdocs.says(m, ())[0] for m in by_eye.method], lake=by_eye.water.map(lake_name).values),
                                     geometry=by_eye.geometry.values, crs=CRS))
    none = none[all_].drop_duplicates([*place, "year"])
    if len(none):
        none = none.sort_values("year", kind="stable").groupby(place).tail(1).sort_index()
        add(none, [f"{w}{DOC_NONE}" for w in none.surveyor], False,
            [f"{w} {named(n, y)}: no {s_.split()[-1].lower()} found" + "".join(f"; {k}" for k in more)
             for w, (n, more), y, s_ in zip(none.surveyor, [fishdocs.says(h, ()) for h in none.method], none.year, none.species)])
    one = no[~no["any"] & no.sp.map(bool)]
    if len(one):
        _dna.append(gpd.GeoDataFrame(dict(species=one.species.values, year=one.year.values, water=one.water.values,
                                          agency=one.surveyor.values, how=np.where(one.dna, "DNA test", "survey"),
                                          lake=(one.water.str.contains(LAKE) & ~one.water.str.contains(RUNNING)).values),
                                     geometry=one.geometry.values, crs=CRS))
    # no place in the document
    far = t[t.lat.isna() & t.found.eq("yes") & t.name.notna()]
    if len(far):
        rows = far.groupby(["source_id", "surveyor", "state", "county", "water", "year"], as_index=False).agg(
            species=("name", lambda v: ", ".join(sorted(set(v)))), landmarks=("landmarks", lambda v: "; ".join(sorted(set(v)))),
            method=("method", lambda v: v.iat[0].split(" (")[0] or "survey"))
        rows["lake"] = (rows.water.str.contains(LAKE) & ~rows.water.str.contains(RUNNING)).astype(int)
        g, bad = _place_by_name(rows, whole, here.groupby(["source_id", "water"]).geometry.agg(list).to_dict() if len(here) else None)
        if len(g):
            g, more = _documents_on_creeks(g, far.rename(columns={"count": "count_"}), words, named)
            ev += more
        if len(g):
            _fish.append(gpd.GeoDataFrame(dict(kind="report table (placed by water name)", water=g.water, year=g.year,
                                               species=g.species, full=False,
                                               label=[f"{w} {m} {y}" for w, m, y in zip(g.surveyor, g.method, g.year)]),
                                          geometry=g.geometry, crs=CRS))
        if len(bad):
            unplaced.append(bad.rename(columns={"source_id": "source"}))
    return ev


def _who_says(who, name):
    """A list's maker and its name, each word once: "... Fish & Wildlife's account by stream", not "... account by stream account by stream"."""
    return who if who.endswith(name) else f"{who} {name}"


def _documents_on_creeks(g, far, words, named):
    """(the rows of g left for the species line; the trout records) of the documents' surveys that name a creek and no place on it (g:
    _place_by_name's, one row a survey; far: the documents' rows; words, named: _documents'). A survey is told as _on_creeks has it, by
    its best method; a list of waters is the card's line (DOC_LIST), as one with a place is. Fish only seen, or their DNA, stay."""
    import fishdocs
    key = ["source_id", "surveyor", "state", "county", "water", "year"]
    by = dict(list(far.groupby(key)))
    rows, ev, left = [], [], np.ones(len(g), bool)
    for n, r in enumerate(g.itertuples()):
        f = by[tuple(getattr(r, k) for k in key)]
        if getattr(r, "line", None) is None or r.lake or lake_name(r.water):
            continue
        lst, f = f[f.list & ~f.dna], f[~f.list & ~f.dna]
        f = f[~f.method.map(fishdocs.is_sighting).astype(bool)]
        f = f[~(f.sp.map(set).eq({"steelhead"}) & f.method.map(fishdocs.is_passing).astype(bool))]
        stream = f"{r.water}, {r.county}, {r.state}"
        if len(f):
            best = f[f.method.map(fishdocs.rank).eq(f.method.map(fishdocs.rank).min())]
            name = fishdocs.says(best.method.iat[0], ())[0]
            tr = best[best.species.map(names_trout).astype(bool)]
            tr = tr if len(tr) else f[f.species.map(names_trout).astype(bool)]
            sp = [f"stocked {x}" if o == "stocked" and fishspecies.is_trout(x) and not re.search(_ORIGIN, x) else x for x, o in zip(f.species, f.wild_or_stocked)]
            rows.append(_creek_row(stream, r.line, r.water, int(r.year), sp, r.surveyor, name, trout=words(tr)))
            left[n] = False
        lst = lst[lst.species.map(names_trout).astype(bool)]
        if len(lst):
            name, more = fishdocs.says(lst.method.iat[0], lst.species)
            at = _on_creeks_points(r.line)
            q = gpd.GeoDataFrame(dict(water=r.water), index=range(len(at)), geometry=at, crs=CRS)
            ev.append(_ev(q, DOC_LIST, q.water, np.nan, True, f"{_who_says(r.surveyor, name)}, {int(r.year)}: {words(lst)}" + "".join(f"; {k}" for k in more), lake=False))
    return g[left], _on_creeks(rows) + ev


# ---- samples that give each trout's number and the kinds of fish beside them (2026-12-29): MARIS, the states' surveys to 2014 with their
# places and creeks (marisfish.py), and the Chesapeake Bay's compilation, Pennsylvania's unassessed waters of 2010-2018 among them (cbayfish.py)
NAME_M = 1700            # a sample known by its creek and a square 0.6 mi wide: another record of that creek and year this near tells the same
OTHER = "other trout"    # (a trout the source does not name: cbayfish.py)


def _in_square(water, lat, lon):
    """(point, the creek's name on the map) of a sample that names its creek and the 0.01-degree square it was taken in (gbiffish.CUT_OFF:
    north and west of lat, lon): the creek's point nearest the square's middle, where one creek of that name runs through it; (None, "")
    otherwise, and for another creek's nameless tributary."""
    if not waternames.water_words(water) or waternames.side_stream(water) is not None:
        return None, ""
    sq = gpd.GeoSeries([box(lon - 0.01, lat, lon, lat + 0.01)], crs=4326).to_crs(CRS).iloc[0]
    nl = _named_lines()
    x = nl.iloc[nl.sindex.query(sq.buffer(ONE_CREEK_M), predicate="intersects")]
    same = x.gnis_name.map(lambda n: waternames.water_words(n) == waternames.water_words(water))        # (its own name before one nearly like it)
    x = x[same] if same.any() else x[x.gnis_name.map(lambda n: waternames.same_water(n, water))]
    c, _ = _one_creek(x)
    if c is None:
        return None, ""
    here = c.intersection(sq.buffer(ONE_CREEK_M))
    return shapely.ops.nearest_points(here, sq.centroid)[0], x.gnis_name.mode().iat[0]


def _add(v):
    """The fish of one place's samples of a year together ({name: number, None where one gives none})."""
    out = {}
    for d in v:
        for k, n in d.items():
            out[k] = None if n is None or k in out and out[k] is None else n + (out.get(k) or 0)
    return out


def _counted(s):
    """The records of community samples whose trout are numbered (s: who, water, year, fish ({name: number or None}: _add), kinds (how many
    kinds of fish), full (it took every fish), seen (fish seen from the bank), told (fish names every kind, not the trout alone), geometry):
    every named kind to fish(); per place its latest year with trout, with brook trout, with half or more of them brook trout and with
    stocked trout alone, and its latest of two kinds or more with no trout; as _community, with the numbers on the card."""
    if not len(s):
        return []
    s = s.assign(site=[f"{g.x:.0f},{g.y:.0f}" for g in s.geometry])
    by = s.groupby(["site", "who", "year", "seen"], sort=True)
    s = s.loc[by.head(1).index].set_index(["site", "who", "year", "seen"]).sort_index().assign(
        fish=by.fish.agg(_add), kinds=by.kinds.max(), full=by.full.any()).reset_index()
    s = gpd.GeoDataFrame(s, geometry="geometry", crs=CRS)
    trout = lambda n: n == OTHER or bool(_trout_names(n))
    s["tr"] = [{k: n for k, n in sorted(d.items(), key=lambda q: (q[0] == OTHER, -(q[1] or 0), q[0])) if trout(k)} for d in s.fish]
    names = [", ".join(sorted({"trout species" if k == OTHER else k for k in d})) for d in s.fish]
    f = gpd.GeoDataFrame(dict(kind=[DOC_SEEN if x else f"{w} survey" for w, x in zip(s.who, s.seen)], water=s.water.to_numpy(), year=s.year.to_numpy(), species=names,
                              full=(s.full & s.told).to_numpy(), label=[f"{w} fish sample {y}" for w, y in zip(s.who, s.year)],
                              near=s.near.to_numpy(float)), geometry=s.geometry.to_numpy(), crs=CRS)         # (near: how well its place is known; finds.left_out)
    f = f[f.species.ne("")].reset_index(drop=True)
    _fish.append(f[~_reprinted(f, list(_fish))].reset_index(drop=True))
    s["trout"], s["only"], s["wild"] = zip(*(_catch(", ".join(d)) for d in s.tr))
    say = lambda d: ", ".join(k + (f" ({n:,})" if n else "") for k, n in d.items())
    s["label"] = [(f"{w} staff saw fish {y}: {say(d)}" if see else _stocked_words(w, y, say(d)) if o else f"{w} fish sample {y}: "
                   + (f"trout{f' ({d[OTHER]:,})' if d[OTHER] else ''}; which kind it does not say" if list(d) == [OTHER] else say(d)))
                  if d else f"{w} fish sample {y}: no trout ({k} other species)" for w, y, d, o, k, see in zip(s.who, s.year, s.tr, s.only, s.kinds, s.seen)]
    s["most"] = [_brook_creek(b, x) for b, x in zip(s.wild, s.label)]
    s = s.sort_values(["year", "who"], kind="stable")
    yes = s[s.trout].groupby(["site", "seen", "only", "wild", "most"]).tail(1)
    none = s[~s.trout & s.full & ~s.seen & s.kinds.ge(2) & ~s.fish.map(lambda d: any(map(fishspecies.is_trout, d)))].groupby("site").tail(1)
    kinds = np.where(yes.seen, DOC_SEEN, _survey_kinds(yes.who, yes.only)) if len(yes) else []
    out = [_ev(yes, kinds, yes.water, yes.year.to_numpy(), True, yes.label, lake=False, brook=(yes.wild & ~yes.seen).to_numpy()).assign(aimed=True, near=yes.near.to_numpy())] if len(yes) else []
    if len(none):
        out.append(_ev(none, [f"{w} survey" for w in none.who], none.water, none.year.to_numpy(), False, none.label, lake=False).assign(aimed=True, near=REPRINT_M))
    return out


def _on_map(t):
    """Samples with lat, lon as points in the study area, since RECORDS_SINCE."""
    t = t[t.year >= RECORDS_SINCE]
    g = gpd.GeoDataFrame(t, geometry=gpd.points_from_xy(t.lon, t.lat), crs=4326).to_crs(CRS)
    return g[g.intersects(_area_u)].reset_index(drop=True)


def _cbay():
    """The Chesapeake Bay compilation's samples with trout. Its samples without are no survey that found none (full=False): held against
    the agencies' own lists of the same place and day, 11 of 65 of the Susquehanna commission's had a trout or two it had left out."""
    import cbayfish
    t = cbayfish.samples((_W, _S, _E, _N))
    t = t[t.fish.map(len) > 0]
    return _counted(_on_map(t).assign(full=False, seen=False, told=False, near=float(REPRINT_M))) if len(t) else [], []


_maris_squares = set()       # (latitude, longitude as printed, year) of the MARIS samples that stand on their creek: GBIF's copy of them says less


def _maris():
    """MARIS's samples at their exact place, else on the creek they name where one runs through their square (_in_square); one that names
    none there is left to GBIF's copy. Only a sample with its exact place says that a creek had no trout."""
    import marisfish
    t = marisfish.samples((_W, _S, _E, _N))
    _maris_squares.clear()
    if not len(t):
        return [], []
    t = t.assign(kinds=t.fish.map(len), told=True, near=float(REPRINT_M))
    exact, by_name = t[t.lat.notna()], t[t.lat.isna()]
    at = {k: _in_square(*k) for k in sorted(set(zip(by_name.water, by_name.sq_lat, by_name.sq_lon)))}
    pts = [at[k] for k in zip(by_name.water, by_name.sq_lat, by_name.sq_lon)]
    g = gpd.GeoDataFrame(by_name.assign(water=[n for _, n in pts], full=False, near=float(NAME_M)), geometry=[p for p, _ in pts], crs=CRS)
    lost = g.geometry.isna()
    trout_ = by_name.fish.map(lambda d: any(map(_trout_names, d))) & (by_name.year >= RECORDS_SINCE)
    if (lost & trout_).any():
        q = by_name[lost & trout_]
        side = int(q.water.map(lambda w: waternames.side_stream(w) is not None).sum())
        print(f"MARIS: {len(q)} samples of trout stand on no creek: their square holds none of the name they give, or two ({side} name a nameless "
              f"tributary); e.g. {', '.join(sorted(set(q.water))[:6])}")
    g = g[~lost & (g.year >= RECORDS_SINCE)]
    s = pd.concat([_on_map(exact), g[g.intersects(_area_u)]], ignore_index=True)
    _maris_squares.update(zip(s.sq_lat.round(2), s.sq_lon.round(2), s.year.astype(int)))
    return _counted(gpd.GeoDataFrame(s, geometry="geometry", crs=CRS)), []


def _told_by_maris(gb):
    """Which of GBIF's records (gbiffish.records) are MARIS samples that _maris put on their creek: the same square and year."""
    if not _maris_squares or not len(gb):
        return np.zeros(len(gb), bool)
    p = gb.geometry.to_crs(4326)
    corner = zip((p.y - 0.005).round(2), (p.x + 0.005).round(2), gb.year.astype(int))         # (the record stands at its square's middle)
    return gb.label.str.startswith("MARIS").to_numpy() & gb.kind.str.endswith("(square)").to_numpy() & np.array([k in _maris_squares for k in corner], bool)


IDFG_STREAMS = "https://gisportal-idfg.idaho.gov/hosting/rest/services/Hydrography/Hydrography_Public/MapServer/1"
_LLID = r"\bLLID (\d{13})\b"


def _llid_lines(ids):
    """{LLID (the Northwest's stream number): that stream's whole line}, by Idaho Fish and Game's stream layer."""
    ids = sorted(set(ids))
    if not ids or not has("id_trout"):
        return {}
    import hashlib
    g = _try("id_llid_" + hashlib.sha1(",".join(ids).encode()).hexdigest()[:10], IDFG_STREAMS, whole=True, fields="LLID",
             where="LLID IN ({})".format(",".join(f"'{i}'" for i in ids)))
    return {} if not len(g) else {k: shapely.line_merge(shapely.union_all(v.geometry.values)) for k, v in g.groupby("LLID")}


def _reach_of_line(line):
    """How far apart the two farthest places of a line are, as record_hits measures (straight)."""
    hull = np.unique(shapely.get_coordinates(line.convex_hull), axis=0)
    return float(max(np.hypot(*(hull - q).T).max() for q in hull))


def _on_creeks_points(line, short=False, named=True):
    """The points that stand for a creek known by its name (its line): one where it is short, else as many as reach all of it by its
    name; along a creek the map has no name for, one for each of its reaches. None in a lake the creek runs through, where the map draws no
    creek (the Lamoille's in Arrowhead Mountain Lake), unless it is all lake."""
    dry = _out_of_lakes(line)
    line = dry if dry.length > 0 else line
    if not named:
        at = _along(line, NO_NAME_EVERY_M)
    elif short:
        one = line if line.geom_type == "LineString" else max(line.geoms, key=lambda x: x.length)
        at = [one.interpolate(0.5, normalized=True)]
    else:
        at = []
        for q in _along(line, CATCH_NEAR_M / 2):
            if all(q.distance(o) >= CATCH_NEAR_M / 2 for o in at):
                at.append(q)
    return [q for q in at if q.within(_area_u)]


def _on_creeks(rows):
    """The trout records of surveys that say which creek and not where on it; every row's fish go to _fish. rows: dicts of stream (one a
    creek), line (its whole line, or the part of it the survey names: a county's), whole (_creek_row), water, year, species (names, for _fish), trout (the words
    of its trout, "" for none), wild, only (_catch), who, how, named (whether the map has a name for it; False: read by the
    reaches it lies along).
    A survey speaks for its creek within 5 km (CATCH_NEAR_M; 11_context.py's record_hits). Where no two places of the line are farther
    apart than that, it speaks for all of it wherever it was made: a find like any other. On a longer creek the card tells it with its
    year, "place on this creek not given", and no score reads it (ON_CREEK). Until 2026-12-30 these stood at one point a creek, for the
    species line alone: Badger Creek, with cutthroat and rainbow in a survey of 2022, said that no survey of it is on record."""
    fish, ev, told = [], [], {}
    for r in sorted(rows, key=lambda r: (r["who"], str(r["stream"]), -r["year"])):
        line = shapely.line_merge(r["line"]) if r["line"].geom_type != "LineString" else r["line"]
        # (a line cut at the map's edge may go on for miles)
        short = _reach_of_line(line) <= CATCH_NEAR_M and (r["whole"] or line.distance(_area_u.boundary) > PLACE_JOIN_M)
        at = _on_creeks_points(line, short, r["named"])
        if not at:
            continue
        said = f"{r['who']} {r['how']}" + ("" if str(r["year"]) in r["how"] else f" {r['year']}")
        g = gpd.GeoDataFrame(dict(water=r["water"], year=r["year"]), index=range(len(at)), geometry=at, crs=CRS)
        # (label: who alone, measuredwords.py says it; near: how far its creek may tell of it, finds.left_out; somewhere: finds.somewhere)
        fish.append(g.assign(kind=(r["kind"] or f"{r['who']} survey") if short else ON_CREEK, species=r["species"], full=False, label=f"{r['who']} survey {r['year']}",
                             near=float(CATCH_NEAR_M) if short else np.nan, somewhere=True))
        # (its salmon and whitefish are the species line's, as any survey's: the latest year of each)
        sea = {x for x in r["species"].split(", ") if set(troutspecies.named(x)) & troutspecies.SHOWN and not names_trout(x)} - told.setdefault((r["who"], str(r["stream"]), "sea"), set())
        if sea:
            told[r["who"], str(r["stream"]), "sea"] |= sea
            _sal_ev.append(_ev(g, f"{r['who']} survey" if short else ON_CREEK, g.water, r["year"], True, f"{said}: {', '.join(sorted(sea))}", lake=False, somewhere=True))
        # (the latest year of each kind of trout: an older survey that adds none is not told)
        new = {fishspecies.name(re.sub(r"\s*\([^)]*\)", "", x)) for x in r["trout"].split(", ") if x} - told.setdefault((r["who"], str(r["stream"])), set())
        if not r["trout"] or not new or r["only"] and not short:       # (stocked trout somewhere on a long river: the species line's)
            continue
        told[r["who"], str(r["stream"])] |= new
        if r["only"]:
            e = _ev(g, f"stocking (fish in a {r['who']} survey)", g.water, r["year"], True, _stocked_words(r["who"], r["year"], r["trout"], r["how"]),
                    lake=False, extent=[line] * len(g), somewhere=True)
        else:
            e = _ev(g, f"{r['who']} survey" if short else ON_CREEK, g.water, r["year"], True,
                    f"{said}: {r['trout']}" + ("" if short else ", place on this creek not given"), lake=False, brook=r["wild"] and short, somewhere=True)
        ev.append(e.assign(aimed=True, near=float(CATCH_NEAR_M)))
    if fish:
        _fish.append(pd.concat(fish, ignore_index=True))
    return ev


def _creek_surveys(t, who, how, kind):
    """The rows of a report table (t: water, year, species, lake, location_text) that say which stream they are of by its LLID, and not
    where on it: Idaho Fish and Game's "Species Observed in Surveys", each species with the year a survey last saw it. (the trout
    records, _on_creeks'; the rows left for _place_by_name: those with no LLID, a lake's, or one whose line isn't read)."""
    ll = t.location_text.astype(str).str.extract(_LLID)[0] if "location_text" in t else pd.Series(np.nan, index=t.index)
    ll = ll.where(~pd.to_numeric(t.lake, errors="coerce").fillna(0).astype(bool)) if "lake" in t else ll
    lines = _llid_lines(ll.dropna())
    mine, nl, rows = ll.isin(list(lines)), _named_lines(), []
    for (i, y), g in t[mine].groupby([ll[mine], pd.to_numeric(t.year[mine], errors="coerce")]):
        line, w = lines[i], str(g.water.iloc[0]).strip()
        if y < RECORDS_SINCE or not line.intersects(_area_u):
            continue
        # (the map's own name of it: NHD's, where that lies along half the line or more)
        on = nl.iloc[nl.sindex.query(line, predicate="dwithin", distance=60)] if len(nl) else nl
        on = on.assign(m=shapely.length(shapely.intersection(on.geometry.values, line.buffer(60)))).groupby("gnis_name").m.sum() if len(on) else pd.Series(dtype=float)
        nhd = on.idxmax() if len(on) and on.max() >= 0.5 * line.length else None
        rows.append(_creek_row(i, line, nhd or ("Unnamed tributary" if re.match(r"(?i)un-?named", w) else w), int(y), g.species, who, how, named=nhd is not None, kind=kind, whole=True))
    return _on_creeks([r for r in rows if r["species"]]), t[~mine]


def _creek_row(stream, line, water, year, species, who, how, named=True, trout=None, kind=None, whole=False):
    """One survey's row for _on_creeks; species: the names its source gives, trout: the words of its trout where the source has more to say,
    kind: the name its stored fish go by where that isn't "<who> survey" (_survey_files' tables), whole: whether the line is known to its ends
    (False: read from the map's own part of NHD)."""
    sp = [x for v in species for x in map(fishspecies.with_origin, _fish_names(v)) if x]
    _, only, wild = _catch(", ".join(sp))
    tr = sorted(set(_trout_names(", ".join(sp)))) if names_trout(", ".join(sp)) else []
    return dict(stream=stream, line=line, water=water, year=year, species=", ".join(sorted(set(sp))), who=who, how=how, named=named, kind=kind, whole=whole,
                trout=(trout if trout is not None else ", ".join(_origin_first(x) for x in tr)) if tr else "", only=only, wild=wild)


NO_NAME_EVERY_M = 400          # places along a creek NHD has no name for, so that each of its reaches lies by one


def _survey_files():
    """Every agency survey of data/survey_sources.json and the report tables of data/survey_pdf (surveyfiles.py) whose
    extent meets the map: all species stored (fish()); a full community sample is also a trout record, found or none
    (_community); a lake's samples are stored and read as lake presence only."""
    import surveyfiles
    ev = []
    bounds = (_W, _S, _E, _N)

    def put(s, who, key, full, title, table=False):
        if not len(s):
            return
        g = gpd.GeoDataFrame(s.assign(water=s.water.fillna("").astype(str).str.strip()),
                             geometry=gpd.points_from_xy(s.lon, s.lat), crs=4326).to_crs(CRS)
        g = g[g.intersects(_area_u) & (g.year.isna() | (g.year >= RECORDS_SINCE))]
        if "absent" in g:       # a list of sites that found no trout (Maryland's NoTrout layer): trout-none records
            nz = g[g.absent.fillna(False).astype(bool) & g.year.notna()].reset_index(drop=True)
            if len(nz):
                ev.append(_ev(nz, f"{who} survey", nz.water, nz.year.values, False,
                              [f"{title} {int(y)}: no trout found" for y in nz.year], lake=nz.lake.astype(bool)))      # (a lake's is no creek's)
            g = g[~g.absent.fillna(False).astype(bool)]
        g = g[g.species.ne("")]
        if table and len(g):        # a report's table can reprint samples already read from the program's own data
            g = g[~_reprinted(g, _fish)]
        if not len(g):
            return
        comm = g[full & ~g.lake.astype(bool) & g.year.notna()].reset_index(drop=True)
        if len(comm):
            ev.append(_community(comm, pd.Series(who, index=comm.index)))
        rest = g[~(full & ~g.lake.astype(bool) & g.year.notna())]
        is_ = surveyfiles.record_is(key)
        if len(rest) and is_["is"] != "no":        # (a lake's are the lake's; a record with no year tells no find: stored)
            f = _finds(rest[~rest.lake.astype(bool)], is_["who"] or who, is_["how"], who)
            if len(f):
                ev.append(f)
        if len(rest):
            _fish.append(gpd.GeoDataFrame(dict(
                kind=f"{who} survey record", water=rest.water.values, year=rest.year.values, species=rest.species.values,
                full=False, label=[f"{title} {int(y)}" if pd.notna(y) else title for y in rest.year]),
                geometry=rest.geometry.values, crs=CRS))

    named = {}          # the rows that name a water and no place: (rows, whose)
    for sp in surveyfiles.specs():
        if not surveyfiles.meets(sp.get("extent") or (-180, -90, 180, 90), bounds):
            continue
        put(surveyfiles.samples(sp, bounds), sp.get("agency") or sp["key"], sp["key"], bool(sp.get("full_community")),
            sp.get("agency") or sp["key"])
        u_ = surveyfiles.unplaced(sp, bounds)
        if len(u_):
            named[sp["key"]] = (u_, sp.get("agency") or sp["key"])
    n_ = len(ev)
    tables = surveyfiles.pdf_samples(bounds)
    for key, t_ in tables.items():
        for full, g in t_.groupby("full"):
            put(g, key.replace("_", " "), key, bool(full), key.replace("_", " "), table=True)
    # the tables that name a water and no place: put on the NHD water of that name where the name is one water's
    from config import AREA_STATES
    unplaced = []
    docs = _documents(unplaced, {f"{k.replace('_', ' ')} survey" for k in tables})
    # a survey both a report's species table and the documents' table hold (the Smokies' three-pass sites): the documents'
    # row speaks, with its method and numbers
    ev[n_:] = [_not_told_again(e, docs) for e in ev[n_:]]
    ev += [_not_told_again(d, ev, found=False) for d in docs]           # (one with no trout stays the program's own, which the score reads)
    named |= {k: (v, k.replace("_", " ")) for k, v in surveyfiles.pdf_unplaced().items()}
    for key, (t_, who) in named.items():
        inmap = t_[t_.state.fillna("").astype(str).map(lambda s: bool(set(re.split(r"[/,; ]+", s)) & set(AREA_STATES)))]
        if not len(inmap):
            continue
        is_ = surveyfiles.record_is(key)
        if is_["is"] == "find":                # (rows that say which stream by its number, IDFG's planner)
            of_, inmap = _creek_surveys(inmap, is_["who"] or who, is_["how"], f"{who} survey record")
            ev += of_
        t2 = inmap.assign(water=inmap.water.astype(str).str.strip())
        t2 = t2[t2.water.ne("") & ~t2.water.str.lower().isin(["statewide", "basin", "various"])]
        t2 = t2.assign(county=t2.county.fillna("").astype(str).str.strip() if "county" in t2 else "")
        placed, bad = _place_by_name(t2.groupby(["water", "state", "county", t2.year.fillna(0), "lake"], as_index=False)
                                     .agg(species=("species", lambda v: ", ".join(sorted({x for x in map(fishspecies.name, v) if x}))),
                                          said=("species", lambda v: ", ".join(sorted({x for x in map(fishspecies.with_origin, v) if x})))), t_)
        if len(placed):
            placed = placed.assign(year=placed.year.where(placed.year > 0), lake=placed.lake.fillna(0).astype(bool))
            g = placed[placed.species.ne("") & (placed.year.isna() | (placed.year >= RECORDS_SINCE))]
            if is_["is"] == "find":             # (a survey of a creek the name leaves no doubt of: _on_creeks)
                on = g.line.notna() & ~g.lake & g.year.notna()
                ev += _on_creeks([_creek_row(f"{r.water}, {r.county}, {r.state}", r.line, r.water, int(r.year), [r.said], is_["who"] or who, is_["how"], kind=f"{who} survey record")
                                  for r in g[on].itertuples()])
                g = g[~on]
            if len(g):
                _fish.append(gpd.GeoDataFrame(dict(
                    kind="report table (placed by water name)", water=g.water.values, year=g.year.values,
                    species=g.species.values, full=False,
                    label=[f"{who} {int(y)}" if pd.notna(y) else who for y in g.year]),
                    geometry=g.geometry.values, crs=CRS))
        if len(bad):
            unplaced.append(bad.assign(source=key))
    if unplaced:
        os.makedirs(os.path.dirname(UNPLACED), exist_ok=True)
        pd.concat(unplaced).to_csv(UNPLACED, index=False)
    return ev, []


_BY_SOURCE = (("cdfw_trout", _ca_plan), ("ct_trout", _ct), ("vt_trout", _vt), ("va_trout", _va), ("ga_trout", _ga), ("wy_trout", _wy),
              ("id_trout", _id), ("pa_trout", _pa), ("de_trout", _de), ("ebci_trout", _ebci), ("nc_trout", _nc),
              ("tn_trout", _tn), ("grsm_trout", _grsm), ("ny_trout", _ny), ("or_trout", _or), ("wa_trout", _wa), ("wv_trout", _wv), ("ma_trout", _ma), ("ri_trout", _ri), ("md_trout", _md),
              ("sc_trout", _sc), ("nj_trout", _nj), ("ga_trout", _ga_uses), ("va_trout", _va_deq), ("nc_trout", _nc_tr),
              ("or_trout", _or_deq), ("wa_trout", _wa_rules), ("cdfw_trout", _ca_uses), ("wy_trout", _wy_classes), ("wy_trout", _yct), ("id_trout", _yct), ("cdfw_trout", _lct), ("nv_trout", _lct),
              ("cdfw_trout", _ca_rules), ("ct_trout", _ct_broodstock), ("nj_trout", _nj_zone), ("or_trout", _or_more), ("edna", _edna), ("nc_trout", _nc_genetics), ("cdfw_trout", _socal_refuge), ("ma_trout", _ma_brook), ("wsr", _wsr), ("mt_trout", _mt), ("co_trout", _co), ("ut_trout", _ut), ("nv_trout", _nv),
              ("wv_trout", _rated), ("id_trout", _id_spawning), ("vt_trout", _vt_catches),
              ("ga_trout", _ga_catches), ("or_trout", _blm_or), ("wa_trout", _blm_or), ("tn_trout", _twra_restored), ("tn_trout", _tn_uses),
              ("nm_trout", _nm), ("az_trout", _az), ("nh_trout", _nh), ("ky_trout", _ky),
              ("tu_brook_trout", _tu))       # state designations first: a reach's label is the first that covers it
_done = None
def _load():
    global _done
    if _done is None:
        ev, wa = [], []
        del _stk[:], _sal_ev[:], _sal_wa[:], _lists[:], _events[:], _hist[:], _classes[:], _listed[:], _plans[:], _notices[:], _fish[:], _missing[:], _dna[:]
        for src, fn in _BY_SOURCE + (("streamnet", _streamnet), ("streamnet", _streamnet_counts), ("wqp_fish", _wqp), ("nfhp_fish", _nfhp),
                                      ("usgs_bkt", _usgs_bkt), ("edi_fish", _edi), ("cdfw_lakes", _cdfw_lakes),
                                      ("shen_fish", _shen_fish), ("usgs_shen_valley", _usgs_shen_valley),
                                      ("vfwd_historic", _vfwd_historic), ("survey_files", _survey_files), ("cbay_fish", _cbay), ("maris", _maris)):
            if src in ("wqp_fish", "nfhp_fish", "usgs_bkt", "edi_fish", "shen_fish", "usgs_shen_valley", "vfwd_historic",
                       "survey_files", "cbay_fish", "maris") or (has(src) if src not in ("streamnet", "cdfw_lakes")
                                                                             else any(has(x) for x in _SN_STATES) if src == "streamnet"
                                                                             else has("cdfw_trout")):
                before, k0, s0, w0, f0 = netfetch.stale_names(), len(_stk), len(_sal_ev), len(_sal_wa), len(_fish)
                marks = [len(x) for x in (_lists, _events, _classes, _listed, _plans, _notices)]
                try:
                    e, w = fn() or ([], [])
                except (netfetch.FetchError, requests.RequestException, netfetch.NetworkDown) as ex:
                    if isinstance(ex, netfetch.NetworkDown) and not netfetch.source_out(ex):
                        raise                          # the network itself dropped: every source would be left out
                    # a source that doesn't answer, with no earlier copy of it (netfetch.keep_old keeps the last good one):
                    # left out, not the whole map held (ne_ct 2026-12-18: risegis.ri.gov down three days). The map says
                    # so (missing_sources.json: 11_context.py, stocking_recall.py, the publish gate)
                    why = netfetch.reason(ex)
                    print(f"NOTE: SOURCE NOT READ: {src} ({fn.__name__.strip('_')}): {why}; left out of this build")
                    for x_, n_ in zip((_stk, _sal_ev, _sal_wa, _fish), (k0, s0, w0, f0)):
                        del x_[n_:]
                    for x_, n_ in zip((_lists, _events, _classes, _listed, _plans, _notices), marks):
                        del x_[n_:]
                    st_ = fn.__name__.strip("_").split("_")[0].upper()
                    _missing.append(dict(state=st_ if len(st_) == 2 else "", source=src, reason=why))
                    continue
                # this source's downloads read from an earlier copy (the register of names is no survey: its age is no survey's)
                old = {x for x in netfetch.stale_names() - before if not x.startswith("the register of names")}
                ev += [netfetch.tag(x, "label", *old) for x in e]
                wa += [netfetch.tag(x, "Designation", *old) for x in w]
                _stk[k0:] = [netfetch.tag(x, "note", *old) for x in _stk[k0:]]
                _sal_ev[s0:] = [netfetch.tag(x, "label", *old) for x in _sal_ev[s0:]]
                _sal_wa[w0:] = [netfetch.tag(x, "Designation", *old) for x in _sal_wa[w0:]]
                _fish[f0:] = [netfetch.tag(x, "label", *old) for x in _fish[f0:]]
        _town_stocking()
        ev += _settle(ev, wa)
        _done = (told_once(ev), wa)
    return _done


_whole = {}             # by state: the year whose whole list a state's reader has placed itself (_settle: a water that list lacks is not stocked now)
LIST_PROG = {"GA": "GA:stocked", "VA": "VA:stocked", "PA": "PA:stocked", "NC": "NC:HS", "TN": "TN:seasonal"}      # (stocked.PROGRAMS; else the state)
_WILD_WORDS = r"(?i)\bwild\b|class a\b|natural|native|coldwater|reproduc|not stocked|no stocking|not on the list"


def _gnis_counties(state, water, lake=False):
    """The counties of a state's only stream (or lake) of a name, by the USGS names file: [] where it has none or several
    (_gnis_named: how many)."""
    got = _gnis_named(state, water, lake)
    return [got[0][1]] if len(got) == 1 else []


def _gnis_named(state, water, lake=False):
    if lake:
        if (state, "lake") not in _gnis_streams:
            f = sorted(glob.glob(f"{NATIONAL}/gnis/{state}_Features_*.txt"))
            q = pd.read_csv(f[-1], sep="|", dtype=str, encoding="utf-8-sig", usecols=["FEATURE_ID", "FEATURE_NAME", "FEATURE_CLASS", "STATE_ALPHA", "COUNTY_NAME"]) if f else None
            d = {}
            if q is not None:
                q = q[q.FEATURE_CLASS.isin(["Lake", "Reservoir"]) & q.STATE_ALPHA.eq(state) & q.COUNTY_NAME.notna()]
                for n_, i_, c_ in zip(q.FEATURE_NAME, q.FEATURE_ID, q.COUNTY_NAME):
                    d.setdefault(" ".join(sorted(_wname(n_).split())), []).append((i_, c_))
            _gnis_streams[(state, "lake")] = d
        return _gnis_streams[(state, "lake")].get(" ".join(sorted(_wname(water).split())), [])
    if state not in _gnis_streams:
        f = sorted(glob.glob(f"{NATIONAL}/gnis/{state}_Features_*.txt"))
        q = pd.read_csv(f[-1], sep="|", dtype=str, encoding="utf-8-sig", usecols=["FEATURE_ID", "FEATURE_NAME", "FEATURE_CLASS", "STATE_ALPHA", "COUNTY_NAME"]) if f else None
        d = {}
        if q is not None:
            q = q[q.FEATURE_CLASS.eq("Stream") & q.STATE_ALPHA.eq(state) & q.COUNTY_NAME.notna()]
            for n_, i_, c_ in zip(q.FEATURE_NAME, q.FEATURE_ID, q.COUNTY_NAME):
                d.setdefault(_wkey(n_), []).append((i_, c_))
        _gnis_streams[state] = d
    if not set(waternames.water_words(water)) - {"north", "south", "east", "west", "middle", "left", "right", "upper", "lower", "fork", "big", "little", "prong"}:
        return []                                # ("North Fork": a part of some river, no stream's own name)
    return _gnis_streams[state].get(_wkey(water), [])
_gnis_streams = {}


def _ground(st, towns, counties, fips):
    """_place_area, with the counties from the national county file where the Census Bureau's service can't be read (its towns then
    aren't known: None, and said among the missing sources)."""
    if not (towns or counties) or not fips:
        return None
    try:
        return _place_area(towns, counties, fips)
    except netfetch.NetworkDown as e:
        if not netfetch.source_out(e):
            raise
        if not any(m["source"] == "tiger_towns" and m["state"] == st for m in _missing):
            print(f"NOTE: SOURCE NOT READ: the towns' lines of {st} ({netfetch.reason(e)}); its lists are placed by county")
            _missing.append(dict(state=st, source="tiger_towns", reason=netfetch.reason(e)))
    g = [x for x in (_county_area(st, c) for c in counties) if x is not None and not x.is_empty]
    x = shapely.union_all(g).buffer(200) if g else None
    return x if x is not None and x.intersects(_area_u) else None


def _settle(ev, wa, today=None):
    """Every water on every stocking list kept (stocklists.py: _events and _plans), settled: shown already, placed now, or told
    why not. Until 2026-12-29 each state's _more() only kept its lists. A water is one name in one place (its county or town).
      the place   the list's own; where it gives none, the place the state's other lists give that water, else the county of the
                  state's only stream of the name (USGS names). Never a like name elsewhere
      shown       a stocking record of that water in that place, of the list's year or later
      the line    the list's own line; else the state's stocked section of the name there, else its designated trout part (not
                  its wild trout water), else NHD's one creek of the name there, said to be somewhere on it. A list that names a
                  stretch no map we hold draws, in a place wider than a town, isn't placed
      the year    the list's; no date is made up. A water that the state's newest whole list no longer has, or that no list
                  has had for a season, keeps its last year as a record and is no stocked water now
    Returns the new trout records; each listed water is a row of stock_lists() with its `why`."""
    import stocklists, waternames as wn
    today = today or dt.date.today().isoformat()
    t, none = stocklists.rows(pd.DataFrame(_events), pd.DataFrame(_plans), today)
    for x in none[none.why.eq(stocklists.UNKNOWN)].itertuples():
        print(f"STOCKING LIST NOT READ: {x.state}, {x.source} ({x.n} rows): {x.why} (stocklists.RULES)")
    _list_notes[:] = none.to_dict("records")
    if not len(t):
        return []
    fips = {**{v: k for k, v in _STATE_ABBR.items()}, "DE": "10", "RI": "44"}
    t["key"] = [" ".join(wn.split(w_)[0]) for w_ in t.water]
    t = t[t.key.ne("")].reset_index(drop=True)
    t["place"] = [_place_words(a, b) for a, b in zip(t.towns, t.counties)]
    lake = lambda w_: _is_lake(w_) or bool(lake_name(w_)) or bool(re.search(r"(?i)\b(?:lakes?|lks?|ponds?|pits?|quarry|reservoir|res(?:-\d)?|dam)\s*(?:\(.*\))?$", w_))
    t["lake"] = [lake(w_) or bool(l_ is True) for w_, l_ in zip(t.water, t.lake if "lake" in t else [False] * len(t))]
    has = t[t.place.ne("")].groupby(["state", "key"]).size()
    whole = t[t.full.astype(bool)].groupby("state").year.max().to_dict()           # the newest whole season's list
    whole = {st_: max(whole.get(st_, 0), _whole.get(st_, 0)) for st_ in {*whole, *_whole}}
    now = lambda st, y: y >= whole.get(st, THIS_YEAR - 1)
    # what the map has: its stocking records, and its stocked waters
    rec = [e_[["water", "year", "lake", "geometry"]][e_.kind.astype(str).str.contains("stocking", case=False).to_numpy()] for e_ in ev if len(e_)]
    rec = gpd.GeoDataFrame(pd.concat(rec, ignore_index=True), crs=CRS) if any(len(x) for x in rec) else gpd.GeoDataFrame(dict(water=[], year=[], lake=[]), geometry=[], crs=CRS)
    fish = ["fish", "fish_year", "fish_kind", "fish_mi", "fish_key"]
    stk = [x.reindex(columns=["Name", "prog", *fish, "somewhere", "geometry"]) for x in _stk if len(x)]
    stk = gpd.GeoDataFrame(pd.concat(stk, ignore_index=True), geometry="geometry", crs=CRS) if stk else \
        gpd.GeoDataFrame({c_: [] for c_ in ["Name", "prog", *fish, "somewhere"]}, geometry=[], crs=CRS)
    stk["somewhere"] = [v is True or v == 1 for v in stk.somewhere]
    counted = set(stk.prog[pd.to_numeric(stk.fish, errors="coerce").gt(0)].astype(str).str.split(":").str[0])      # the states whose fish are counted
    des = [x[["Name", "Designation", "geometry"]][(~x.broad.astype(bool) & ~x.Designation.astype(str).str.contains(_WILD_WORDS)).to_numpy()] for x in wa if len(x) and "broad" in x]
    des = gpd.GeoDataFrame(pd.concat(des, ignore_index=True), crs=CRS) if des else gpd.GeoDataFrame(dict(Name=[], Designation=[]), geometry=[], crs=CRS)
    # the waters a state says it does not stock (Virginia's wild and special-regulation reaches, West Virginia's, Rhode Island's side brooks)
    no = [(x.Name, x[c_].astype(str), x.geometry) for k_, c_ in ((wa, "Designation"), (_classes, "label")) for x in k_ if len(x)]
    no = [gpd.GeoDataFrame(dict(Name=n_), geometry=g_, crs=CRS)[l_.str.contains(r"(?i)not stocked|no stocking|not on the list").to_numpy()] for n_, l_, g_ in no]
    no = gpd.GeoDataFrame(pd.concat(no, ignore_index=True), crs=CRS) if no else gpd.GeoDataFrame(dict(Name=[]), geometry=[], crs=CRS)
    memo = {}
    def of_name(tab, col, frame, w_):
        """Which rows of a table are the water of this name (waternames.fit: one name, or one that goes on)."""
        if (tab, w_) not in memo:
            if tab not in memo:
                memo[tab] = {n: set(wn.water_words(n)) for n in frame[col].dropna().astype(str).unique()}
            mine = {x[:2] for x in wn.water_words(w_)}
            ok = {n for n, ws in memo[tab].items() if mine & {x[:2] for x in ws} and (f_ := wn.fit(w_, n)) is not None and f_[0] <= 2}
            memo[(tab, w_)] = frame[frame[col].isin(ok)]
        return memo[(tab, w_)]
    areas, out, sites, count = {}, [], [], {}
    nl = _named_lines()
    for (st, key, place), g_ in t.groupby(["state", "key", "place"], sort=True):
        if not place and has.get((st, key), 0):
            continue                    # (another list says which county's it is)
        x = g_.sort_values(["year", "full"]).iloc[-1]
        w_, y_ = re.sub(r"\s*\(.*?(?:\)|$)", "", x.water).strip(), int(x.year)
        towns, cs = list(x.towns), list(x.counties)
        by_name = False
        if not place:
            cs = _gnis_counties(st, w_, True) if x.lake else _gnis_counties(st, w_)
            by_name = bool(cs) and not x.lake              # (the county of its mouth)
        ak = (st, tuple(towns), tuple(cs))
        if ak not in areas:
            areas[ak] = _ground(st, towns, cs, fips.get(st))
        a = areas[ak]
        line, how, why = None, "", ""
        own = []
        if "geometry" in g_:                # the list's own line, else the one a year before gives the same section
            has_ = g_[[q is not None and q == q and not getattr(q, "is_empty", True) for q in g_.geometry]]
            has_ = has_[has_.year.eq(y_) | has_["where"].isin(set(g_["where"][g_.year.eq(y_)]))]
            own = list(has_.geometry[has_.year.eq(has_.year.max())])
        if not towns and not cs and not own:
            n_ = len(_gnis_named(st, w_, True) if x.lake else _gnis_named(st, w_))
            why = f"the list names no county or town, and the state has {n_ or 'no'} {'lakes' if x.lake else 'streams'} of that name"
        elif a is None and not own:
            why = OUTSIDE
        elif own and not shapely.union_all(own).intersects(_area_u):
            why = OUTSIDE
        if not why:
            zone = a.buffer(500) if a is not None else shapely.union_all(own).buffer(500)
            r_ = of_name("rec", "water", rec, w_)
            r_ = r_[(r_.lake.astype(bool) == bool(x.lake)).to_numpy()]
            r_ = r_[r_.intersects(zone).to_numpy()]
            told = len(r_) and pd.to_numeric(r_.year, errors="coerce").max() >= y_
            if told and own and not x.lake:      # (a list's own line says more than a site or a name somewhere on that creek)
                q = stk[(stk.prog.astype(str).str.split(":").str[0].eq(st) & ~stk.somewhere.astype(bool) & stk.geom_type.ne("Point")).to_numpy()]
                q = q[q.intersects(shapely.union_all(own)).to_numpy()]
                u_ = shapely.union_all(own)
                told = u_.length == 0 or u_.intersection(q.buffer(30).union_all() if len(q) else shapely.Point()).length >= 0.5 * u_.length
            if told:
                how, line = "shown", shapely.MultiPoint([p_.representative_point() for p_ in r_.geometry])
            elif x.lake:
                k = _lakes_of(lambda n_: sorted(n_.split()) == sorted(_wname(w_).split()), zone)        # ("Vogel Lake" is Lake Vogel)
                if own:
                    line, how = shapely.union_all(own), "own"
                elif not len(k):
                    why = "no lake of that name in the part of its place on this map"
                elif len(k) > 1 and k.area.max() < ONE_CREEK * (k.area.sum() - k.area.max()) and k.union_all().convex_hull.length > 5000:
                    why = f"{len(k)} lakes of that name there"
                else:
                    line, how = k.geometry[k.area.idxmax()].representative_point(), "lake"
            else:
                # (its name, else the one name there that is the same water written otherwise: "Hiawassee River", NHD's Hiwassee)
                there = nl[nl.key.eq(_wkey(w_)) & nl.intersects(zone)]
                if not len(there):
                    there = of_name("nhd", "gnis_name", nl, w_)
                    there = there[there.intersects(zone).to_numpy()]
                    # (of several, its own name written another way before one nearly like it: the list's "Middlebury River-North Branch" is
                    # the North Branch Middlebury River, and the South Branch beside it had left both out, 13 miles stocked in 2026)
                    own_ = {n_: f_[0] for n_ in there.gnis_name.unique() if (f_ := wn.fit(w_, n_)) is not None}
                    there = there[there.gnis_name.map(own_).eq(0)] if len(own_) > 1 else there
                    there = there if there.gnis_name.nunique() == 1 else there[:0]
                on = lambda polys: shapely.intersection(there.geometry.values, shapely.union_all(polys)) if len(there) and len(polys) else []
                s_ = of_name("stk", "Name", stk, w_)
                s_ = s_[(s_.prog.astype(str).str.split(":").str[0].eq(st) & s_.intersects(zone)).to_numpy()]
                d_ = of_name("des", "Name", des, w_)
                d_ = d_[d_.intersects(zone).to_numpy()]
                lines = lambda geoms: shapely.union_all([q for q in geoms if q is not None and q.length > 0]) if len(geoms) else None
                part = lambda q: None if q is None or q.is_empty else shapely.intersection(q, a) if a is not None else q
                # (the words in brackets, and those that go on after the name: "North River – Upper & Gorge", "Hiwassee River Tailwater")
                more = [q for q in wn.split(x["where"])[0] if q not in wn.split(w_)[0]]
                stretch = wn.stretch(wn.split(x["where"])[1] + more, wn.words(" ".join(towns + cs))) - wn.KINDS - {"mgt", "tma", "bf"}
                for how_, geoms in (("own", own), ("section", [q for q in on(s_[s_.geom_type.ne("Point").to_numpy()].geometry.values)]),
                                    ("designated", [q for q in on(d_.geometry.values)])):
                    q = part(lines(geoms))
                    if q is not None and not q.is_empty and (q.length > 0 or how_ == "own"):
                        line, how = q, how_
                        break
                if line is not None and how == "designated" and stretch and not towns:
                    line, how, why = None, "", f"the list names a stretch ({' '.join(sorted(stretch))}) that no map we hold draws"
                if line is None and not why:
                    if stretch and not towns:
                        why = f"the list names a stretch ({' '.join(sorted(stretch))}) that no map we hold draws"
                    else:
                        # (two creeks of the name there: the one its older records' sites or the state's stocked water lie on)
                        known = of_name("rec", "water", rec, w_)
                        known = [*known.geometry[(known.intersects(zone) & ~known.lake.astype(bool)).to_numpy()], *s_.geometry]
                        line, why = _stretch_why(there.gnis_name.iloc[0] if len(there) else w_, towns, cs, fips[st], area=a, at=known)
                        how = "creek" if line is not None else ""
                # (the whole stream, not the pieces that touch the county of its mouth: 28 of the Greenbrier's 154 miles are Summers
                # County's; and one that runs on beyond this map is more than its part here)
                all_ = nl[nl.gnis_id.isin(there.gnis_id.dropna())] if by_name and len(there) else there
                if line is not None and by_name and len(all_) and (all_.intersection(a).length.sum() < 0.8 * all_.length.sum()
                                                                   or all_.distance(_area_u.boundary).min() < 1000):
                    line, how, why = None, "", "the list names no county, and the stream runs through several"
                if line is not None and how in ("section", "designated", "creek"):
                    n_ = of_name("no", "Name", no, w_)
                    n_ = n_[n_.intersects(line).to_numpy()]
                    if len(n_):
                        line = shapely.difference(line, n_.union_all())
                        if line.length < 100:
                            line, how, why = None, "", "the state says it does not stock that creek there"
        off = line is not None and how != "shown" and not line.intersects(_area_u)
        if off:
            line, how, why = None, "", OUTSIDE
        count[(st, how or ("outside" if why == OUTSIDE else "none"))] = count.get((st, how or ("outside" if why == OUTSIDE else "none")), 0) + 1
        out.append(dict(state=st, source=x.source, year=y_, water=x.water, where=(x["where"] or x.water) + (f", {place}" if place else ""), species=x.species,
                        geometry=line, why=why, how=how))
        if how == "shown" or line is None:
            continue
        cur = bool(now(st, y_))
        said = {"creek": f"; somewhere on this creek in {place or _place_words([], cs)}", "designated": f"; somewhere on its trout water in {place or _place_words([], cs)}",
                "section": "", "own": "", "lake": ""}[how]
        # (a list's year, never a date; the species as the list writes them)
        sp_ = list(dict.fromkeys(str(q).strip() for q in g_.species[g_.year.eq(y_)] if q and _spp_named(q) and str(q).strip().lower() != "trout"))
        sp_ = f" ({', '.join(sp_)})" if sp_ else ""
        lab = f"stocked with trout by {y_}'s list{sp_}: {x.source}" + (f" ({x.stocks})" if x.stocks else "") + said + ("" if cur else f"; not on the {whole.get(st, THIS_YEAR)} list")
        # how many: what the state's own row of that water there says (one count, shared over all the reaches it is read on), else the
        # list's own total of the year, in a state whose stocked waters carry counts
        n_ = dict.fromkeys(fish)
        if cur and not x.lake and st in counted and how != "lake":
            s_ = of_name("stk", "Name", stk, w_)
            s_ = s_[(s_.prog.astype(str).str.split(":").str[0].eq(st) & pd.to_numeric(s_.fish, errors="coerce").gt(0)
                     & s_.intersects(line.buffer(500))).to_numpy()]
            m_ = g_[g_.year.eq(y_) & ~g_.source.str.contains("(?i)fingerling")]
            m_ = pd.to_numeric(m_.number, errors="coerce").groupby(m_.source).sum().max() if len(m_) else 0
            if len(s_):
                n_ = s_.sort_values("fish_year").iloc[-1][fish].to_dict()
            elif m_ > 0:
                n_ = dict(fish=float(m_), fish_year=y_, fish_kind="actual", fish_mi=None, fish_key=f"{st} list|{key}|{place}")
        sites.append(dict(**n_, state=st, water=(_own_name(line, w_, x["where"])[0] or w_) if not x.lake and line.geom_type not in ("Point", "MultiPoint") else w_, year=y_, lab=lab, lake=bool(x.lake), cur=cur,
                          dh=str(x.code) == "DH", somewhere=how in ("creek", "designated"), geometry=line))
    _lists.extend(out)
    # a water whose last dated stocking is a season or more old, and that the newest lists don't have, is not stocked now
    listed = {(st, k) for st, k, y_ in zip(t.state, t.key, t.year) if now(st, y_)}
    gone = []
    for i, k_ in enumerate(_stk):
        if not len(k_) or k_["last"].isna().all():
            continue
        st = k_.prog.astype(str).str.split(":").str[0]
        yr = pd.to_numeric(k_["last"].astype(str).str[:4], errors="coerce")
        old = np.array([bool(y_ == y_ and not now(s_, y_) and (s_, " ".join(wn.split(n_)[0])) not in listed) for s_, n_, y_ in zip(st, k_.Name, yr)], dtype=bool)
        if old.any():
            gone += [f"{n_} ({int(y_)})" for n_, y_ in zip(k_.Name[old], yr[old])]
            _stk[i] = k_[~old]
    n = lambda *h: sum(v for (_, h_), v in count.items() if h_ in h)
    bad = [x_ for x_ in out if x_["geometry"] is None and x_["why"] != OUTSIDE]
    print(f"the kept stocking lists: {len(out)} waters by name and place: {n('shown')} shown already, {n('own', 'section', 'designated', 'creek', 'lake')} placed "
          f"({n('own')} on the list's own lines, {n('section')} on the state's stocked sections, {n('designated')} on its trout water, {n('creek')} on the one creek of the name, "
          f"{n('lake')} lakes), {n('outside')} outside this map, {len(bad)} NOT PLACED" + (": " + "; ".join(f"{x_['state']} {x_['where']} ({x_['why']})" for x_ in bad) if bad else ""))
    if gone:
        print(f"stocked in the past and on no newer list, so not stocked now: " + "; ".join(sorted(set(gone))))
    if not sites:
        return []
    s = gpd.GeoDataFrame(sites, crs=CRS)
    pts = [(i_, p_) for i_, g_ in zip(s.index, s.geometry) for p_ in ([g_.representative_point()] if s.lake[i_] and g_.geom_type not in ("Point",) else _along(shapely.line_merge(g_) if g_.geom_type == "MultiLineString" else g_))]
    e_ = []
    for st in sorted(set(s.state)):
        q = [(i_, p_) for i_, p_ in pts if s.state[i_] == st]
        if q:
            i_ = [k_ for k_, _ in q]
            pg = gpd.GeoDataFrame(dict(i=i_), geometry=[p_ for _, p_ in q], crs=CRS)
            e_.append(_ev(pg, f"{st} list stocking", s.water.reindex(i_).values, s.year.reindex(i_).values, True, s.lab.reindex(i_).values, lake=s.lake.reindex(i_).values,
                          extent=[None if q.geom_type in ("Point", "MultiPoint") else q for q in s.geometry.reindex(i_)], somewhere=s.somewhere.reindex(i_).values))
    c = s[(s.cur & ~s.lake).to_numpy() & ~s.geom_type.isin(["Point", "MultiPoint"]).to_numpy()]
    if len(c):
        n0 = len(_lists)
        _stocked(c, c.water, [f"{st}:DH" if d_ else LIST_PROG.get(st, st) for st, d_ in zip(c.state, c.dh)], c.lab, dh=c.dh.values, somewhere=c.somewhere.values,
                 **{c_: c[c_] for c_ in fish})
        del _lists[n0:]                 # (its rows are the lists' own, above)
    return e_


_list_notes = []        # the lists that add no stocked water, each with the reason (stock_list_notes())
def stock_list_notes():
    """The kept stocking lists that add no stocked trout water, each with the reason: state, source, n (rows), why."""
    _load()
    return pd.DataFrame(_list_notes, columns=["state", "source", "n", "why"])


def missing_sources():
    """The sources this build could not read and had no earlier copy of (state, source, reason): state is the source's
    two-letter state where it has one. Empty when every source answered (written by 11_context.py as
    context/missing_sources.json, read by stocking_recall.py and the publish gate, scripts/build_stamp.py)."""
    _load()
    return pd.DataFrame(_missing, columns=["state", "source", "reason"])


def stock_history():
    """Every stocking of the states' dated reports, all the years they keep, on the water it was put in (_dated's history
    pass): state, source, who, water, where (the report's words), place, dh, date, species, number, geometry. For the
    cards' fish history (12b_facts.py); no score, filter or popup line reads it."""
    _load()
    return _history_frame()


def _history_frame():
    cols = ["state", "source", "who", "water", "where", "place", "dh", "date", "species", "number"]
    if not _hist:
        return gpd.GeoDataFrame({c: [] for c in cols}, geometry=[], crs=CRS)
    return gpd.GeoDataFrame(pd.DataFrame(_hist), geometry="geometry", crs=CRS)


def stock_plans():
    """The agencies' stocking plans and program lists (the user, 2026-12-03: store everything): state, source, year,
    water, where, program (a category or program), window (when its stockings fall), flags, species. Kept beside
    stock_events (11_context.py: stock_plans.csv); _settle puts their waters on the map."""
    _load()
    cols = ["state", "source", "year", "water", "where", "program", "window", "flags", "species"]
    return pd.DataFrame(_plans, columns=cols) if _plans else pd.DataFrame(columns=cols)


def stock_notices():
    """The agencies' stocking notices (Virginia DWR's alerts: cancellations, changed dates, urban stockings): state,
    source, date, title, link, text. Kept; no map step reads them."""
    _load()
    cols = ["state", "source", "date", "title", "link", "text"]
    return pd.DataFrame(_notices, columns=cols) if _notices else pd.DataFrame(columns=cols)


def stock_lists():
    """Each state's full stocking list as the map's sources read it, one row per listed stretch of a stream: state,
    source, year, water, where (the stretch's words or towns), species (the list's codes), geometry (the stretch
    placed on the water's NHD lines, None where it wasn't: _stretch). The reference audit/scripts/stocking_recall.py
    checks the map's stocked reaches and species against."""
    _load()
    if not _lists:
        return gpd.GeoDataFrame(dict(state=[], source=[], year=[], water=[], where=[], species=[]), geometry=[], crs=CRS)
    return gpd.GeoDataFrame(pd.DataFrame(_lists), geometry="geometry", crs=CRS)


_NOTICE_WORDS = r"(?i)cancel|postpon|delay|rescheduled|moved to|will not be stocked|no stocking|clos(?:ed|ure)|suspend"
NOTICE_DAYS = 60            # a notice older than this at build time isn't attached


def _plan_key(n):
    """A water's name as the plans and notices spell it, for matching: the stretch words in brackets dropped."""
    return _wkey(re.sub(r"\s*[\[(].*?[\])]", "", str(n)))


def _attach_plan_notice(out):
    """Two columns for stocked records: nxt, the water's upcoming planned stockings from the plans and schedules read
    (events marked planned, or dated today or later; up to 3, as JSON [[date, "what"], ...]), and ntc, a recent notice
    that names the water beside a word of cancellation, delay or closure (the agency's alerts, today Virginia DWR's:
    up to 2, JSON [[date, title, sentence, link], ...]). Matched by state (the record's programme) and the water's
    name, and by the county (or Vermont's town) where the plan or the notice's sentence names one: Virginia's plan
    for "Mill Creek [Rockbridge County]" is no other county's Mill Creek (2026-12-28). The page shows a planned date only
    while it is still ahead of the viewer, and a notice for NOTICE_DAYS."""
    import json
    fips = {v: k for k, v in _STATE_ABBR.items()}
    areas = {}
    def there(st, place, geom):
        """Does a record lie in the place these words name? True where they name none that is known."""
        if (st, place) not in areas:
            cs = {c.strip().lower() for c in re.findall(r"((?:[A-Z][\w.'-]*\s+){1,3})Count(?:y|ies)\b", place)}
            cs |= {c.strip().lower() for c in re.findall(r"City of ([A-Z][\w ]+?)\s*$", place)}       # Virginia's independent cities
            names = _state_counties(st) if cs else set()
            # ("In Bath County": the longest ending of the words that is a county of the state)
            cs = {next((" ".join(c.split()[i:]) for i in range(len(c.split())) if " ".join(c.split()[i:]) in names), "") for c in cs} - {""}
            if cs:
                areas[(st, place)] = _place_area([], sorted(cs), fips[st]) or "outside"
            else:
                areas[(st, place)] = _place_area([place], [], fips[st]) if place and st in fips and len(place) < 40 else None
        a = areas[(st, place)]
        return a is None or (a != "outside" and geom.intersects(a))
    today = dt.date.today().isoformat()
    plan = {}
    for e in _events:
        d = str(e.get("date", ""))
        stt = e.get("status")
        if len(d) < 10 or d < today or (isinstance(stt, str) and stt != "planned"):
            continue
        k = (e.get("state"), _plan_key(e.get("water", "")))
        if k[1]:
            plan.setdefault(k, set()).add((d, str(e.get("source", "")).replace("Virginia DWR's ", "DWR's ").replace("Vermont's ", ""),
                                           str(e.get("place") or e.get("where") or "")))
    since = (dt.date.today() - dt.timedelta(days=NOTICE_DAYS)).isoformat()
    notes = [n for n in _notices if str(n.get("date", "")) >= since]
    nxt, ntc = [], []
    for name, prog, geom in zip(out["Name"], out["prog"], out.geometry):
        st = str(prog).split(":")[0]
        key = _plan_key(name)
        got = sorted({(d, w) for d, w, p_ in plan.get((st, key), ()) if there(st, p_, geom)})[:3]
        nxt.append(json.dumps([[d, w] for d, w in got]) if got else None)
        hits = []
        if key and len(key) >= 5:
            pat = re.compile(r"(?<![a-z])" + re.escape(key).replace(r"\ ", r"\s+") + r"(?![a-z])", re.I)
            for n in sorted(notes, key=lambda n: n["date"], reverse=True):
                if n.get("state") != st:
                    continue
                # (DWR's alert pages carry the title only today: the title is the first sentence)
                for sent in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", f"{n.get('title', '')}. {n.get('text', '')}")):
                    if pat.search(re.sub(r"[^A-Za-z ]", "", sent)) and re.search(_NOTICE_WORDS, sent) \
                            and there(st, sent if "Count" in sent else "", geom):
                        # the link only on the agency's own domain: the host the notice feed was read from (n["host"],
                        # taken from the source's URL), over https
                        lk = n.get("link", "")
                        u_ = urlparse(lk)
                        hits.append([n["date"], n["title"], sent.strip(" .")[:240],
                                     lk if u_.scheme == "https" and u_.hostname and u_.hostname == n.get("host") else ""])
                        break
        ntc.append(json.dumps(hits[:2]) if hits else None)
    return out.assign(nxt=nxt, ntc=ntc)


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
    out = out[~out.geometry.is_empty & out.geometry.notna()].reset_index(drop=True)
    return _attach_plan_notice(out) if len(out) else out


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


def waters(editions=False):
    """One GeoDataFrame of trout-water polygons (possibly empty), in the columns 11_context.py uses. editions: with the brook trout
    patches of the 2024 edition too, and `edition`, which tells them from the older ones' ("before"; "": every other water)."""
    wa = [w for w in _load()[1] if len(w)]
    if not wa:
        return _no_waters()
    out = gpd.GeoDataFrame(pd.concat(wa, ignore_index=True), crs=CRS)
    out = out[~out.geometry.is_empty & out.geometry.notna()].reset_index(drop=True)
    ed = out.pop("edition").fillna("") if "edition" in out else pd.Series("", index=out.index)
    return out.assign(edition=ed) if editions else out[ed.ne(str(brookpatches.EDITION))].reset_index(drop=True)


if __name__ == "__main__":
    ev, wa = evidence(), waters()
    for e in ev:
        print(e.kind.iat[0], len(e), "| trout found", int(e.trout.sum()), "| none", int((~e.trout).sum()), "| at lakes", int(e.lake.sum()))
        print("   e.g.", e.label.iat[0], "|", e.water.iat[0])
    print("trout waters", len(wa), wa.Designation.str.replace(r":.*| \(.*", "", regex=True).value_counts().head(8).to_dict() if len(wa) else {})
