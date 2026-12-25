"""The Water Quality Portal's fish community samples on every map (the states' and EPA's electrofishing samples: NC
DEQ's fish community program, GA EPD, NJDEP's fish IBI, Idaho DEQ's BURP, TDEC, CT DEEP, EPA's National Rivers and
Streams Assessment and the National Park Service; the sources audit, 2026-12-02, species-sources-by-state.md), for
troutdata.fish() (every species, the species filter and the popup) and the trout records (a sample with trout, and a
community sample of every fish with none: the "a survey found none" rule, as CT DEEP's and TWRA's).

The Portal's biological results, assemblage Fish/Nekton, since troutspecies.RECORDS_SINCE, by CELL x CELL degree cell
(benthic.py's cells), kept DAYS days with the last good copy (netfetch.keep_old). Left out:
  - fish tissue (BiologicalIntentName "Tissue", media subdivision "Tissue": contaminant samples of a few species);
  - results with no taxon, and sites that aren't a stream or river (lakes, estuaries, wells) or lie off the map.
A sample is a site and a day. Every program here samples every fish it meets (community / IBI electrofishing), so a
sample is full (its missing trout say "none found"); Idaho DEQ's one-row-a-fish results come together the same way.

The Portal names taxa by their scientific names; common_name() gives the English name GBIF's checklist knows for it
(read once a name, kept in <SHARED>/cache/fish_common_names.json), the scientific name where it has none."""
import os, re, json, time, datetime as dt
import numpy as np, pandas as pd, geopandas as gpd
from config import SHARED, CRS
import netfetch, benthic
from troutspecies import RECORDS_SINCE

WQP = benthic.WQP
UA = benthic.UA
DAYS = 30
CACHE = f"{SHARED}/cache"
NAMES = f"{CACHE}/fish_common_names.json"
GBIF = "https://api.gbif.org/v1"
RUNNING = r"(?i)stream|river|creek|canal|spring"


def fetch(c):
    """The Portal's fish results and their sites in cell c (W, S, E, N), as two CSV paths (kept DAYS days)."""
    os.makedirs(CACHE, exist_ok=True)
    ps = [f"{CACHE}/wqpfish_{k}_{benthic._tag(c)}.csv" for k in ("result", "station")]
    if all(os.path.exists(p) and time.time() - os.path.getmtime(p) < DAYS * 86400 and os.environ.get("REFRESH") != "1"
           for p in ps):
        return ps

    def refresh():
        for kind, p in zip(("Result", "Station"), ps):
            q = netfetch.fetch("GET", f"{WQP}/{kind}/search", tries=3, timeout=900, headers=UA,
                               params=dict(bBox=f"{c[0]:.3f},{c[1]:.3f},{c[2]:.3f},{c[3]:.3f}", assemblage="Fish/Nekton",
                                           mimeType="csv", zip="no", startDateLo=f"01-01-{RECORDS_SINCE}",
                                           **({"dataProfile": "biological"} if kind == "Result" else {})))
            open(p + ".tmp", "wb").write(q.content)
        for p in ps:
            os.replace(p + ".tmp", p)
    netfetch.keep_old(ps, refresh, f"the Water Quality Portal's fish samples ({benthic._tag(c)})")
    return ps


_names = None


FISH_CLASSES = {"Actinopterygii", "Petromyzonti", "Cephalaspidomorphi", "Elasmobranchii", "Sarcopterygii", "Myxini"}


def common_name(sci):
    """_common_name(sci), but the maps' own name where that one doesn't say the species troutspecies.py knows the
    scientific name as: most of GBIF's sources call Salvelinus namaycush the "grey trout", so no lake trout of theirs
    was shown (87 records on three maps, 71 of them Jackson's; 2026-12-25)."""
    import troutspecies
    n, k = _common_name(sci), troutspecies.named(str(sci or "").lower())
    if n and len(k) == 1 and k <= set(troutspecies.NAMES) and troutspecies.named(n) != k:
        return troutspecies.NAMES[next(iter(k))].lower()
    return n


def _common_name(sci):
    """The English name of a scientific name ("Micropterus dolomieu" -> "smallmouth bass"): the one most of GBIF's
    sources give (ITIS's where they tie), lower case; the
    scientific name itself where GBIF knows none (or can't be read: tried again next build); "" for a taxon that isn't
    a fish (a midge or a crayfish in a fish sample)."""
    global _names
    if _names is None:
        try:
            _names = json.load(open(NAMES))
        except (OSError, ValueError):
            _names = {}
    sci = re.sub(r"\s+", " ", str(sci or "")).strip()
    if not sci or sci in _names:
        v = _names.get(sci)
        return v if v == "" else (v or sci.lower())
    try:
        m = netfetch.fetch("GET", f"{GBIF}/species/match", tries=2, timeout=60, headers=UA,
                           params=dict(name=sci, kingdom="Animalia")).json()
        name = None
        if m.get("class") and m["class"] not in FISH_CLASSES:
            name = ""
        elif m.get("usageKey") and m.get("rank") in ("SPECIES", "SUBSPECIES"):
            v = netfetch.fetch("GET", f"{GBIF}/species/{m['usageKey']}/vernacularNames", tries=2, timeout=60,
                               headers=UA, params=dict(limit=100)).json().get("results", [])
            en = [x for x in v if x.get("language") in ("eng", "en")]
            n_ = pd.Series([x["vernacularName"].strip().lower() for x in en]).value_counts()
            itis = [x["vernacularName"].strip().lower() for x in en if "ITIS" in str(x.get("source", "")) or
                    "Integrated Taxonomic" in str(x.get("source", ""))]
            if len(n_):    # the name most of the sources give ("common carp", not ITIS's "European carp"); ITIS's
                name = max(n_.index, key=lambda x: (n_[x], x in itis))      # first where they tie
        _names[sci] = name
        tmp = NAMES + ".tmp"
        json.dump(_names, open(tmp, "w"), indent=0, sort_keys=True)
        os.replace(tmp, NAMES)
        time.sleep(0.3)
    except Exception as e:          # noqa: BLE001 (GBIF out: the scientific name this build)
        netfetch.note(f"GBIF's common name of {sci} not read ({netfetch._short(e)})")
        return sci.lower()
    return name if name == "" else (name or sci.lower())


def samples(bounds, area_u):
    """Every fish community sample in the bounds (W, S, E, N deg) on running water inside area_u (a shapely geometry in
    CRS): a GeoDataFrame of org, water, year, day, species (common names, ", "), trout (fishspecies' trout family found),
    geometry (CRS). Empty where the Portal has none or can't be read (a NOTE)."""
    import fishspecies
    rows = []
    for c in benthic.cells(bounds):
        try:
            pr, ps = fetch(c)
            r = pd.read_csv(pr, low_memory=False, dtype=str, usecols=lambda k: k in (
                "OrganizationIdentifier", "ActivityStartDate", "MonitoringLocationIdentifier", "SubjectTaxonomicName",
                "BiologicalIntentName", "ActivityMediaSubdivisionName", "ActivityTypeCode"))
            st = pd.read_csv(ps, low_memory=False, dtype=str, usecols=lambda k: k in (
                "MonitoringLocationIdentifier", "MonitoringLocationName", "MonitoringLocationTypeName",
                "LatitudeMeasure", "LongitudeMeasure"))
        except Exception as e:      # noqa: BLE001
            print(f"NOTE: the Water Quality Portal's fish samples ({benthic._tag(c)}) not read ({netfetch._short(e)}); left out")
            continue
        if not len(r) or "SubjectTaxonomicName" not in r:
            continue
        for col in ("BiologicalIntentName", "ActivityMediaSubdivisionName", "ActivityTypeCode"):
            if col not in r:
                r[col] = ""
        tissue = (r.BiologicalIntentName.fillna("").str.contains("Tissue", case=False)
                  | r.ActivityMediaSubdivisionName.fillna("").str.contains("Tissue", case=False)
                  | r.ActivityTypeCode.fillna("").str.contains("Tissue", case=False))
        r = r[~tissue & r.SubjectTaxonomicName.notna()]
        st = st[st.MonitoringLocationTypeName.fillna("").str.contains(RUNNING)]
        r = r.merge(st, on="MonitoringLocationIdentifier", how="inner")
        rows.append(r)
    if not rows:
        return gpd.GeoDataFrame(dict(org=[], water=[], year=[], species=[], trout=[]), geometry=[], crs=CRS)
    r = pd.concat(rows, ignore_index=True).drop_duplicates()
    r["d"] = pd.to_datetime(r.ActivityStartDate, errors="coerce")
    r = r.dropna(subset=["d"])
    r["lon"], r["lat"] = pd.to_numeric(r.LongitudeMeasure, errors="coerce"), pd.to_numeric(r.LatitudeMeasure, errors="coerce")
    r = r.dropna(subset=["lon", "lat"])
    # (a retired name points to the current one: "Cottus gracilis***retired***use Cottus cognatus")
    sci = r.SubjectTaxonomicName.str.replace(r"^.*\*\*\*retired\*\*\*\s*use\s+", "", regex=True).str.strip()
    # a taxon named to its species (two words, not "sp." / "spp."), or a hybrid; a genus alone names no species
    sp_ok = sci.str.match(r"^[A-Z][a-z]+ (?!sp\.?$|spp\.?$|sp\. |spp\. )[a-z]")
    names = {n: common_name(n) for n in sorted(set(sci[sp_ok]))}
    r["cn"] = [fishspecies.name(names[s]) if ok and names[s] else None for s, ok in zip(sci, sp_ok)]
    out = []
    for (loc, day), g in r.groupby(["MonitoringLocationIdentifier", "d"]):
        sp = sorted({x for x in g.cn if isinstance(x, str) and x})
        out.append(dict(org=g.OrganizationIdentifier.iat[0], water=str(g.MonitoringLocationName.iat[0] or ""),
                        year=day.year, day=day.strftime("%Y-%m-%d"), species=", ".join(sp),
                        trout=any(fishspecies.is_trout(x) for x in sp), lon=g.lon.iat[0], lat=g.lat.iat[0]))
    if not out:                     # (samples there, none a dated one on running water: tissue, lakes, no coordinates)
        return gpd.GeoDataFrame(dict(org=[], water=[], year=[], species=[], trout=[]), geometry=[], crs=CRS)
    t = pd.DataFrame(out)
    g = gpd.GeoDataFrame(t.drop(columns=["lon", "lat"]), geometry=gpd.points_from_xy(t.lon, t.lat), crs=4326).to_crs(CRS)
    return g[g.intersects(area_u)].reset_index(drop=True)
