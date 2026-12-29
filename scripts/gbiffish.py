"""GBIF's records of every freshwater fish on a map: the state agencies' surveys GBIF serves (MARIS: Pennsylvania Fish &
Boat, Georgia DNR, New Jersey DEP, Wyoming Game & Fish, Maryland DNR), Vermont Fish & Wildlife's "Fishes of Vermont"
atlas, the museums' collections and iNaturalist's research-grade sightings (the sources audit, 2026-12-02: GBIF was read
for the salmon family alone and reached the lakes only; Fishes of Vermont holds Otter Creek's browns, pike and bass).

records(bounds, area_u): one row per dataset, place and year, with the species found there (common names, ", "),
every species stored (11_context.py's fish_evidence; the user, 2026-12-03: "still collect data on all fish if we want to
change in the future"); 06_map.py shows the species fishspecies.shown() names, in the trout tiers: presence only, never
a sign of absence, never a score. iNaturalist's records here are "iNaturalist (GBIF)": the ones of the species
11_context.py reads from iNaturalist itself are shown from there.
  - The taxa: the freshwater fish families (FAMILIES) and, of the families mostly at sea (sculpins, gobies, herrings,
    drums), their freshwater genera (GENERA): a box on the coast (LA's) holds hundreds of thousands of kelp-forest
    records of the marine ones. Each name is matched to GBIF's backbone and used only where it matches at its rank.
  - Kept: present (not absent), since troutspecies.RECORDS_SINCE, a location good to UNCERT_M (or not stated), not a
    fossil, a living or material sample or a machine's (acoustic tags), not obscured, named to its species. Datasets of
    tagged fish (telemetry) are left out by their titles.
  - coarse: a record whose point is rounded to 0.01 degree (about 0.7 mi) or good to no better than COARSE_M, which says
    the stream only to within that: spread.py reports it nearby, never on a reach.
  - square: a record whose dataset cuts its coordinates off at 0.01 degree (CUT_OFF: MARIS, USGS's NAS). Its point here is
    the middle of the square it stands for; where one creek alone runs through the square the record is that creek's.
  - water: the record's water body, or its locality where that names one ("Inman Pond").
Downloads: GBIF's occurrence search, 300 a page, per taxon and box, kept with netfetch's last good copy (DAYS days).
A family that can't be read is left out alone (until 2026-12-25 one that timed out left out every fish: the sunfishes',
on Dec 17, all of GBIF's trout on n_georgia and se_pa); `missing` names it where the maps show any of its species."""
import os, re, json, time
import numpy as np, pandas as pd, geopandas as gpd
from config import SHARED, CRS
import netfetch
from troutspecies import RECORDS_SINCE

API = "https://api.gbif.org/v1"
BACKBONE = "d7dddbf4-2cf0-4f39-9b2a-bb099caae36c"      # GBIF's backbone taxonomy
UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
DAYS = 30
UNCERT_M = 1500
DEEP = 9000             # records one query pages through: GBIF answers slowly far down a long list, so a box with more
                        # is cut in four (its own limit is 100,000)
COARSE_M = 500          # the uncertainty past which a record no longer says which creek: what 11_context.py takes of the
                        # salmon records and of iNaturalist's own (kenai_test 2026-12-25: a pink salmon good to 875 m)
FAMILIES = ("Salmonidae", "Centrarchidae", "Esocidae", "Umbridae", "Percidae", "Cyprinidae", "Leuciscidae",
            "Xenocyprididae", "Tincidae", "Gobionidae", "Acheilognathidae", "Catostomidae", "Ictaluridae", "Fundulidae",
            "Poeciliidae", "Petromyzontidae", "Anguillidae", "Moronidae", "Acipenseridae", "Lotidae", "Lepisosteidae",
            "Amiidae", "Gasterosteidae", "Percopsidae", "Aphredoderidae", "Elassomatidae", "Cyprinodontidae",
            "Hiodontidae", "Polyodontidae", "Cichlidae", "Goodeidae", "Amblyopsidae", "Characidae")
GENERA = ("Cottus", "Neogobius", "Proterorhinus", "Dorosoma", "Alosa", "Aplodinotus", "Labidesthes")
SKIP_BASIS = ("FOSSIL_SPECIMEN", "LIVING_SPECIMEN", "MATERIAL_SAMPLE", "MATERIAL_CITATION", "MACHINE_OBSERVATION")
SKIP_DATASET = re.compile(r"(?i)telemetry|acoustic|tagg?ed|tag detections|receiver")
WATER = re.compile(r"(?i)\b(?:creek|brook|river|run|branch|fork|kill|stream|pond|lake|reservoir|spring|prong|hollow)\b")
FIELDS = ("datasetKey", "species", "year", "decimalLatitude", "decimalLongitude", "coordinateUncertaintyInMeters",
          "basisOfRecord", "occurrenceStatus", "locality", "waterBody", "informationWithheld")


ROUND_TOL = 1.8e-5      # degrees (6 ft): the noise a rounded number carries when it was kept in single precision (GBIF serves
                        # MARIS's 34.14, -84.66 as 34.139999, -84.660004: up to 8e-6 at 150 W) and then cut to 5 decimals


def rounded(lat, lon):
    """Whether each point is rounded to 0.01 degree (MARIS's: about 0.7 mi): a place no better than that. With the noise
    of single precision (ROUND_TOL): asked to the last digit, 26,520 of N Georgia's 27,954 rounded records read as exact
    places and their trout as recorded on the creek within 150 m of a corner of the grid (2026-12-25)."""
    off = lambda v: np.abs(v * 100 - np.round(v * 100)) / 100
    return (off(np.asarray(lat, float)) < ROUND_TOL) & (off(np.asarray(lon, float)) < ROUND_TOL)


# Datasets whose 0.01-degree points are CUT OFF, not rounded: the record stands for the square north-west of the printed point
# (latitude to +0.01, longitude to -0.01), not for the water around it. Measured per dataset over every map's saved copies
# (audit/scripts/gbif_cutoff.py, 2026-12-29: the share of a dataset's grid squares with a drawn creek over 0.8 sq mi in
# them, for the square on each side of the printed point): MARIS 90 % north-west against 62-79 % on the others and
# centred (1,272 squares, the same on each of its four maps), USGS's NAS 93 % against 63-82 % (850). Of the others only
# INSDC's sequences have squares enough to look at (31) and tell nothing: read as rounded, as any new dataset is until measured
CUT_OFF = re.compile(r"(?i)^(?:Multistate Aquatic Resources Information System|USGS Nonindigenous Aquatic Species)")


def placed(lat, lon, dataset):
    """(lat, lon, how) of records by their dataset's title: how "square" for a point its dataset cut off at 0.01 degree
    (CUT_OFF), its lat, lon then the middle of the square it stands for; "coarse" for another point on the 0.01-degree
    grid (rounded()); "" for a place as given."""
    lat, lon = np.array(lat, float), np.array(lon, float)
    grid = rounded(lat, lon)
    cut = grid & np.array([bool(CUT_OFF.match(str(d))) for d in dataset], bool)
    mid = lambda v: np.where(cut, np.round(v, 2) + np.sign(v) * 0.005, v)
    return mid(lat), mid(lon), np.where(cut, "square", np.where(grid, "coarse", ""))


def _get(path, **params):
    return netfetch.fetch("GET", f"{API}/{path}", tries=3, timeout=120, headers=UA, params=params).json()


def taxon_keys():
    """GBIF backbone keys of FAMILIES and GENERA: only a name matched exactly at its rank (a loose match can land on a
    kingdom); kept with the last good copy."""
    def fetch():
        out = {}
        for rank, names in (("FAMILY", FAMILIES), ("GENUS", GENERA)):
            for n in names:
                m = _get("species/match", name=n, rank=rank, kingdom="Animalia", strict="true")
                if m.get("rank") == rank and m.get("canonicalName") == n and m.get("usageKey"):
                    out[n] = m["usageKey"]
                else:      # a homonym (a mollusc's or a worm's synonym of the same name) stops the match: the
                    # backbone's accepted taxon of that name and rank, outside the invertebrates' phyla
                    for x in _get("species/search", q=n, rank=rank, datasetKey=BACKBONE, limit=20).get("results", []):
                        if (x.get("canonicalName") == n and x.get("taxonomicStatus") == "ACCEPTED"
                                and x.get("kingdom") == "Animalia" and x.get("phylum") in (None, "Chordata")):
                            out[n] = x["key"]
                            break
                time.sleep(0.2)
        return out
    return netfetch.last_good("gbif-fish-taxa", fetch, "GBIF's fish families")


def _search(key, box):
    """Every record of taxon `key` in box (W, S, E, N), page by page; a box over GBIF's paging limit is cut in four."""
    W, S, E, N = box
    q = dict(taxonKey=key, decimalLatitude=f"{S:.4f},{N:.4f}", decimalLongitude=f"{W:.4f},{E:.4f}",
             year=f"{RECORDS_SINCE},2100", hasCoordinate="true", hasGeospatialIssue="false")
    n = _get("occurrence/search", limit=0, **q)["count"]
    if n > DEEP and (E - W) > 0.05:
        mx, my = (W + E) / 2, (S + N) / 2
        return sum((_search(key, b) for b in ((W, S, mx, my), (mx, S, E, my), (W, my, mx, N), (mx, my, E, N))), [])
    out, off = [], 0
    while off < min(n, 99900):
        r = _get("occurrence/search", limit=300, offset=off, **q)
        out += [{k: x.get(k) for k in FIELDS} for x in r.get("results", [])]
        if r.get("endOfRecords") or not r.get("results"):
            break
        off += 300
        time.sleep(0.2)
    return out


def _dataset_titles(keys):
    def fetch():
        return {k: _get(f"dataset/{k}").get("title", "") for k in keys}
    have = netfetch.fresh_copy("gbif-fish-datasets", 3650) or {}
    if set(keys) - set(have):
        have = {**have, **netfetch.last_good("gbif-fish-datasets", lambda: {**have, **fetch()}, "GBIF's dataset titles")}
    return have


missing = []            # what records() could not read and had no earlier copy of, as troutdata.missing_sources() lists it
SHOWN = ("Salmonidae",)     # the families the maps show species of (fishspecies.shown): the publish gate asks after these


def _left_out(name, e):
    """One family (or all: name None) is left out. A network that dropped altogether stops the step, as in troutdata."""
    if isinstance(e, netfetch.NetworkDown) and not netfetch.source_out(e):
        raise e
    why = netfetch.reason(e)
    print(f"NOTE: SOURCE NOT READ: GBIF's {name or 'fish'} records: {why}; left out of this build")
    if name is None or name in SHOWN:
        missing.append(dict(state="", source=f"gbif_fish ({name or 'all'})", reason=why))


def records(bounds, area_u):
    """See the module doc. Without the families GBIF doesn't answer for (`missing`, a NOTE each)."""
    import fishspecies, wqpfish
    W, S, E, N = bounds
    rows, missing[:] = [], []
    try:
        keys = taxon_keys()
    except Exception as e:          # noqa: BLE001
        _left_out(None, e)
        keys = {}
    for name, key in sorted(keys.items(), key=lambda k: (k[0] not in SHOWN, k[0])):      # (the shown ones first)
        tag = f"gbif-fish-{key}-{netfetch.key(round(W, 3), round(S, 3), round(E, 3), round(N, 3))}"
        try:
            rows += netfetch.fresh_copy(tag, DAYS) or netfetch.last_good(tag, lambda: _search(key, bounds), f"GBIF's {name} records")
        except Exception as e:      # noqa: BLE001
            _left_out(name, e)
    if not rows and not missing:        # (w_nc, 2026-12-18: one family's time-out had dropped them all, and nothing said so)
        why = "every family was read and GBIF has no record of any in this map's box"
        print(f"NOTE: SOURCE NOT READ: GBIF's fish records: {why}")
        missing.append(dict(state="", source="gbif_fish (all)", reason=why))
    t = pd.DataFrame(rows, columns=list(FIELDS))
    u = pd.to_numeric(t.coordinateUncertaintyInMeters, errors="coerce")
    t = t[t.species.notna() & ~t.occurrenceStatus.fillna("").isin(["ABSENT", "NOT_DETECTED"])     # (PRESENT, DETECTED)
          & (pd.to_numeric(t.year, errors="coerce") >= RECORDS_SINCE) & (u.isna() | (u <= UNCERT_M))
          & ~t.basisOfRecord.isin(SKIP_BASIS)
          & ~t.informationWithheld.fillna("").str.contains("obscured|withheld|uncertainty increased", case=False)]
    if not len(t):
        return gpd.GeoDataFrame(dict(kind=[], water=[], year=[], species=[], full=[], label=[]), geometry=[], crs=CRS)
    try:
        titles = _dataset_titles(sorted(set(t.datasetKey)))
    except Exception as e:          # noqa: BLE001  whose records they are isn't known: tagged fish can't be told apart
        _left_out(None, e)
        t, titles = t.iloc[:0], {}
    t = t.assign(title=t.datasetKey.map(titles).fillna(""))
    t = t[~t.title.str.contains(SKIP_DATASET)]
    lat, lon = t.decimalLatitude.astype(float), t.decimalLongitude.astype(float)
    la_, lo_, how = placed(lat, lon, t.title)
    t = t.assign(lat=la_, lon=lo_, coarse=np.where((how != "square") & (u.reindex(t.index).fillna(0) > COARSE_M).values, "coarse", how))
    w = t.waterBody.fillna("").astype(str)
    loc = t.locality.fillna("").astype(str).str.replace(r"\s*[,;(].*$", "", regex=True)\
        .str.replace(r"(?i)\s+(?:near|nr\.?|at|above|below|abv\.?|blw\.?|in|from|off|upstream|downstream|@)\s.*$", "",
                     regex=True).str.strip()
    t["water"] = np.where(w.str.len() > 0, w, np.where(loc.str.contains(WATER) & (loc.str.len() < 60), loc, ""))
    t["cn"] = [fishspecies.name(wqpfish.common_name(s)) for s in t.species]
    t = t[t.cn.notna() & (t.cn != "")]
    names = ((r"(?i)^(?:MARIS|Multistate Aquatic Resources Information System).*", "MARIS (state agency surveys)"),
             (r"(?i)^USGS Nonindigenous Aquatic Species.*", "USGS nonindigenous species list"))
    def short(s):
        for pat, name in names:
            if re.match(pat, s):
                return name
        return re.sub(r"\s*\(.*?\)\s*$", "", s)[:60]
    out = []
    for (title, la, lo, yr, coarse), g in t.groupby(["title", t.lat.round(5), t.lon.round(5), "year", "coarse"], sort=False):
        out.append(dict(kind=f"GBIF record ({coarse})" if coarse else
                        ("iNaturalist (GBIF)" if title.startswith("iNaturalist") else "GBIF record"),
                        water=g.water.iat[0], year=int(yr), species=", ".join(sorted(set(g.cn))), full=False,
                        label=f"{short(title) or 'GBIF record'} {int(yr)}", lon=lo, lat=la))
    if not out:                     # (records there, none of a species or data set that is kept)
        return gpd.GeoDataFrame(dict(kind=[], water=[], year=[], species=[], full=[], label=[]), geometry=[], crs=CRS)
    o = pd.DataFrame(out)
    g = gpd.GeoDataFrame(o.drop(columns=["lon", "lat"]), geometry=gpd.points_from_xy(o.lon, o.lat), crs=4326).to_crs(CRS)
    return g[g.intersects(area_u)].reset_index(drop=True)
