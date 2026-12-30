"""Stream-insect samples round an area, for the trout calendar's hatches (troutcal.py FLY_*, map_calendar.js fly()):
which hatch groups live near each reach, and, where the samples hold pupae, when they are about to come off. The
user, 2026-12-02: "Yes, add them" (the Bug Lab's and USGS's insect samples, to time and place the western hatches,
where iNaturalist is thin); 2026-12-10: "yes, start part B on all 20 gaps" (the agencies' own samples the data
inventory found unread). Each source is read for the area's boxes padded by PAD deg, so a reach near the map's edge
sees the samples beyond it:
  - the National Aquatic Monitoring Center (Utah State University and BLM, "the Bug Lab"): its MAPIT map's public
    ArcGIS feature service (NAMC_Web_Map_Data_250203A, the copy the map reads since 2025: SiteInfo, one point a
    sample, and organism_table, each taxon's family, genus, life stage and count), which holds the samples it
    processed (BLM's AIM, the Forest Service's AREMP and PIBO, EPA's) and the surveys it took in, USGS's NAWQA
    samples among them (USGS's own BioData site was retired); its stream benthic and drift samples;
  - the Water Quality Portal's benthic macroinvertebrate samples (the states' and the National Park Service's
    bioassessments and EPA's National Rivers and Streams Assessment, sent to EPA's WQX);
  - Pennsylvania DEP's own samples (its Macro_Taxa map service: GDC.Macro_Data, one point a sample, and
    GDC.Macro_Taxa, each taxon's count; the Portal holds only an old part of them), where the area reaches into PA;
  - Vermont DEC's biomonitoring samples (the Darwin Core archive the Vermont Center for Ecostudies publishes for
    it, CC BY-NC 4.0: read under the user's academic, non-commercial rule and credited), where the area reaches
    into VT;
  - the Chesapeake Bay Program's nontidal benthic samples (its DataHub API: ICPRB's compilation of VA DEQ's, WV
    DEP's, PA DEP's, SRBC's, NY DEC's, the Park Service's and others' samples in the bay's watershed), where the area
    reaches into its states;
  - California's CEDEN benthic results (the State Water Board's copy on data.ca.gov, with life stages; the Portal's
    copy of CEDEN stops in 2019), where the area reaches into CA.
Every request to a source waits PACE s after the one before (one read a box, kept DAYS days: no bulk reads of the
shared services). The raw downloads are large (tens of MB an area), so they go to STORE on the external drive (the
user's rule for large downloads), each kept DAYS days, the last good copy kept when a download fails (netfetch); with
the drive gone nothing is downloaded or written elsewhere, and 11b_calendar.py reads the last summary it saved.

A sample is a site and a day: the copies of one sample that two sources hold, and one source's replicates of a visit
(within SAME_M of each other, the same day), are one. A whole-community sample ("full": a kick net, a Surber, a
reach-wide composite) tells where a group lives and where it doesn't; a drift net, an artificial substrate or a
qualitative pick only where it does. A sample whose taxa name a family but not which of its genera (a family-level
identification, as WV DEP's 2002-2014 index samples) can't tell that a group of one genus of that family is missing
(x): a visit can't where any of one source's replicates can't (the genus may be in that one), and can where another
source's copy names the genera.
  sites(area, bounds, reaches, taxa, km, save, states) -> the sample sites within km of the area's reaches, a row each
         (two where a place has both whole-community and other samples): [lon, lat, drainage km2 of the reach it lies on
         (None when none within SNAP_M), groups found (a bit each, in taxa's order), samples, full samples (all of the
         row's, or 0), 0 or, where some full samples can't tell groups missing, [[those groups' bits, samples], ...], 0 or,
         where the row has more than one sample, how many hold each group found (in the bits' order), and the creek it
         lies on (its place in names; only a name that one creek has round there: _creeks())], names, per group the
         samples by half-month holding its pupae (FLY timing where enough), how many groups were looked for, and the
         samples each source gave
"""
import io, os, re, json, time, zipfile, datetime as dt
import numpy as np, pandas as pd, geopandas as gpd
import benthic_files
import netfetch

STORE = os.environ.get("BENTHIC_STORE", "/Volumes/Extreme/Claude/Fishing/downloads/benthic")
DAYS = 30                   # a download is kept this many days, as the calendar's other downloads
PAD, CELL = 0.3, 1.0        # deg: the area's boxes padded by PAD, read in CELL x CELL cells
SNAP_M = 300.0              # a site takes the drainage of the drawn reach within this of it
SAME_M = 150.0              # the same day's samples this near each other are one sample (two sources' copies)
PACE = 1.0                  # s between one source's requests
FIRST_YEAR = 1990
NAMC = "https://services1.arcgis.com/WTeo28TIuKuIFAJu/arcgis/rest/services/NAMC_Web_Map_Data_250203A/FeatureServer"
WQP = "https://www.waterqualitydata.us/data"
PADEP = "https://gis.dep.pa.gov/depgisprd/rest/services/StoryMaps/Macro_Taxa/MapServer"
VTDEC = "https://ipt.vtatlasoflife.org/archive.do?r=vt_dec_aquatic"
CBP = "https://datahub.chesapeakebay.net"
CBP_PROJECT = 10            # the DataHub's NTBEN (Nontidal Benthic Monitoring) project
CBP_YEARS = 10              # years a DataHub request may span
CBP_CHUNK = 8               # counties a DataHub request for taxa
CBP_ATTRS = 60              # counties a DataHub request may name at most (its limit: "The maximum number of
                            # attributes per parameter is 60")
CEDEN = "https://data.ca.gov/api/3/action/datastore_search_sql"
CEDEN_ID = "3dfee140-47d5-4e29-99ae-16b9b12a404f"   # "CEDEN Benthic Data" in the data.ca.gov datastore
CEDEN_PAGE = 30000          # rows a CEDEN query (the datastore gives 32,000 at most)
UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
HALF = 24
EPOCH = dt.datetime(1970, 1, 1)     # ArcGIS dates are ms from it (UTC; a sample before 1970 is negative)
# the states each state or regional source covers (config.AREA_STATES says which an area reaches into)
STATES = dict(padep=("PA",), vtdec=("VT",), cbp=("VA", "WV", "MD", "PA", "NY", "DE", "DC"), ceden=("CA",))
SOURCES = dict(N="the Bug Lab", W="the Water Quality Portal", P="PA DEP", V="Vermont DEC", C="the Chesapeake Bay Program",
               K="CEDEN")
SOURCES.update(benthic_files.names())
# Vermont DEC's sampling protocols (the code before "|" in samplingProtocol): whole-community stream samples (kick nets,
# Surber, quarter square meter, sweeps), presence-only ones (artificial substrates, qualitative picks); the rest are
# lakes' and vernal pools' (dredges, cores, littoral samples, pool traps) and left out
VT_FULL = {"KN", "KQS", "KN5", "SSF", "QSM", "SW"}
VT_PART = {"ASL", "ASH", "ASB", "QP"}
# a water named as a lake or a pond with no stream word in its name is a lake's (sources with no water type: VT DEC)
LAKE_NAME = re.compile(r"\b(?:pond|lake|reservoir|bog)\b", re.I)
STREAM_NAME = re.compile(r"\b(?:brook|stream|river|creek|run|branch|kill|outlet|inlet|trib\w*)\b", re.I)
# CEDEN's benthic collection methods: the drift and artificial-substrate ones show presence only (the table holds
# algae, sediment, terrestrial-insect and habitat rows too, left out)
CEDEN_PART = ("BMI_Drift_Net", "BMI_ArtificialSubstrate")
# the genera of the families a hatch group counts by family, for the sources that give one name a taxon (a genus or a
# species, rarely a family): the Bug Lab's, Vermont DEC's and CEDEN's rows carry their family themselves. Checked
# against every genus those three place in these families (2026-12-10; Arthroplea left out: its own family now)
GENERA = {
    "Baetidae": "Acentrella Acerpenna Americabaetis Anafroptilum Apobaetis Baetis Baetodes Barbaetis Camelobaetidius "
                "Centroptilum Cloeodes Cloeon Diphetor Fallceon Heterocloeon Iswaeon Labiobaetis Neocloeon "
                "Paracloeodes Plauditus Procloeon Pseudocentroptiloides Pseudocloeon Callibaetis",
    "Heptageniidae": "Afghanurus Anepeorus Cinygma Cinygmula Ecdyonurus Electrogena Epeorus Heptagenia Ironodes "
                     "Ironopsis Kageronia Leucrocuta Maccaffertium Macdunnoa Nixe Raptoheptagenia Rhithrogena "
                     "Stenacron Stenonema",
    "Leptophlebiidae": "Choroterpes Farrodes Habrophlebia Habrophlebiodes Leptophlebia Neochoroterpes Neoleptophlebia "
                       "Paraleptophlebia Thraulodes Traverella",
    "Capniidae": "Allocapnia Bolshecapnia Capnia Capnura Eucapnopsis Eurekapnia Isocapnia Mesocapnia Nemocapnia "
                 "Paracapnia Utacapnia",
    "Taeniopterygidae": "Bolotoperla Doddsia Oemopteryx Strophopteryx Taenionema Taeniopteryx",
    "Brachycentridae": "Adicrophleps Amiocentrus Brachycentrus Eobrachycentrus Micrasema Oligoplectrum",
    "Glossosomatidae": "Agapetus Anagapetus Culoptila Glossosoma Matrioptila Protoptila",
    "Hydropsychidae": "Aphropsyche Arctopsyche Ceratopsyche Cheumatopsyche Diplectrona Homoplectra Hydropsyche "
                      "Leptonema Macronema Macrostemum Parapsyche Potamyia Smicridea",
    "Chloroperlidae": "Alloperla Bisancora Chloroperla Haploperla Kathroperla Neaviperla Paraperla Plumiperla Rasvena "
                      "Suwallia Sweltsa Triznaka Utaperla",
    "Perlidae": "Acroneuria Agnetina Anacroneuria Attaneuria Beloneuria Calineuria Claassenia Doroneuria Eccoptura "
                "Hansonoperla Hesperoperla Neoperla Paragnetina Perlesta Perlinella",
    "Pteronarcyidae": "Pteronarcella Pteronarcys",
    "Potamanthidae": "Anthopotamus Potamanthus",
}
FAMILY_OF = {g: f for f, gs in GENERA.items() for g in gs.split()}
# the family of each genus a hatch group counts by itself (FLY_GROUPS' "g:" taxa): a sample naming that family but
# none of its genera can't tell the genus missing
GENUS_FAMILY = {"Ephemerella": "Ephemerellidae", "Drunella": "Ephemerellidae", "Ephemera": "Ephemeridae",
                "Hexagenia": "Ephemeridae", "Isonychia": "Isonychiidae", "Tricorythodes": "Leptohyphidae",
                "Ephoron": "Polymitarcyidae", "Callibaetis": "Baetidae", "Chimarra": "Philopotamidae",
                "Rhyacophila": "Rhyacophilidae", "Pycnopsyche": "Limnephilidae", "Dicosmoecus": "Limnephilidae",
                "Nectopsyche": "Leptoceridae", "Isoperla": "Perlodidae", "Skwala": "Perlodidae",
                "Siphlonurus": "Siphlonuridae", "Eurylophella": "Ephemerellidae", "Timpanoga": "Ephemerellidae"}
COUNTED = set(GENERA) | set(GENUS_FAMILY.values())     # the families whose genera the groups read


def store_ok():
    """STORE, made if its drive is there; None when the drive is gone (unplugged): then nothing is written."""
    if os.path.isdir(STORE):
        return STORE
    parent = os.path.dirname(STORE)
    while parent and not os.path.isdir(parent):
        parent = os.path.dirname(parent)
    if parent in ("", "/", "/Volumes"):
        return None
    os.makedirs(STORE, exist_ok=True)
    return STORE


def padded(bounds):
    """The area's lon/lat bounds padded by PAD."""
    return bounds[0] - PAD, bounds[1] - PAD, bounds[2] + PAD, bounds[3] + PAD


def cells(bounds):
    """The CELL x CELL cells (W, S, E, N, deg) covering the padded bounds, on a whole-degree grid."""
    W, S, E, N = padded(bounds)
    xs, ys = np.arange(np.floor(W / CELL) * CELL, E, CELL), np.arange(np.floor(S / CELL) * CELL, N, CELL)
    return [(max(x, W), max(y, S), min(x + CELL, E), min(y + CELL, N)) for x in xs for y in ys]


def _fresh(p):
    return os.path.exists(p) and time.time() - os.path.getmtime(p) < DAYS * 86400 and os.environ.get("REFRESH") != "1"


def _tag(c):
    return "_".join(f"{v:.2f}" for v in c)


def _save(p, obj):
    tmp = p + ".tmp"
    json.dump(obj, open(tmp, "w"), separators=(",", ":"))
    os.replace(tmp, p)


def _arcgis(url, layer, params, page, what):
    """All rows of one ArcGIS layer query, page by page (`page` rows at most a page), PACE s apart."""
    out, off = [], 0
    while True:
        q = netfetch.fetch("POST", f"{url}/{layer}/query", tries=3, timeout=300, headers=UA,
                           data=dict(params, f="json", returnGeometry="false", resultOffset=off,
                                     resultRecordCount=page))
        time.sleep(PACE)
        js = q.json()
        if "error" in js:
            raise netfetch.FetchError(f"{what}: {js['error']}")
        rows = [f["attributes"] for f in js.get("features", [])]
        out += rows
        if not js.get("exceededTransferLimit") or not rows:
            return out
        off += len(rows)


def _envelope(c):
    return dict(geometry=f"{c[0]},{c[1]},{c[2]},{c[3]}", inSR=4326, geometryType="esriGeometryEnvelope",
                spatialRel="esriSpatialRelIntersects")


def fetch_namc(d, c):
    """The Bug Lab's stream samples in cell c and their taxa, to d/namc2_<cell>.json (kept DAYS days; the last good
    copy kept)."""
    p = f"{d}/namc2_{_tag(c)}.json"
    if _fresh(p):
        return p

    def refresh():
        smp = _arcgis(NAMC, 0, dict(where="1=1", outFields="SampleID,SampleDate,Latitude,Longitude,Organization,"
                                    "SampleType,Ecosystem", **_envelope(c)), 2000, "NAMC")
        smp = [s for s in smp if s.get("SampleType") in ("Benthic", "Drift")
               and str(s.get("Ecosystem", "")).startswith("Stream")]
        org, ids = [], [s["SampleID"] for s in smp]
        for i in range(0, len(ids), 100):
            org += _arcgis(NAMC, 2, dict(where=f"SampleID IN ({','.join(str(x) for x in ids[i:i + 100])})",
                                         outFields="SampleID,Family,Genus,LifeStage"), 2000, "NAMC")
        _save(p, dict(samples=smp, organisms=org, fetched=dt.datetime.now().isoformat(timespec="seconds")))
    netfetch.keep_old(p, refresh, f"the Bug Lab's insect samples ({_tag(c)})")
    return p


def fetch_wqp(d, c):
    """The Water Quality Portal's benthic macroinvertebrate rows and their sites in cell c, to d/wqp_{result,
    station}_<cell>.csv (kept DAYS days; the last good copies kept)."""
    ps = [f"{d}/wqp_{k}_{_tag(c)}.csv" for k in ("result", "station")]
    if all(_fresh(p) for p in ps):
        return ps

    def refresh():
        for kind, p in zip(("Result", "Station"), ps):
            q = netfetch.fetch("GET", f"{WQP}/{kind}/search", tries=3, timeout=900, headers=UA,
                               params=dict(bBox=f"{c[0]:.3f},{c[1]:.3f},{c[2]:.3f},{c[3]:.3f}",
                                           assemblage="Benthic Macroinvertebrates", mimeType="csv", zip="no",
                                           startDateLo=f"01-01-{FIRST_YEAR}",
                                           **({"dataProfile": "biological"} if kind == "Result" else {})))
            time.sleep(PACE)
            open(p + ".tmp", "wb").write(q.content)
        for p in ps:
            os.replace(p + ".tmp", p)
    netfetch.keep_old(ps, refresh, f"the Water Quality Portal's insect samples ({_tag(c)})")
    return ps


def fetch_padep(d, c):
    """PA DEP's samples in cell c (GDC.Macro_Data) and their taxa (GDC.Macro_Taxa, by the samples' STATIONID), to
    d/padep_<cell>.json (kept DAYS days; the last good copy kept)."""
    p = f"{d}/padep_{_tag(c)}.json"
    if _fresh(p):
        return p

    def refresh():
        smp = _arcgis(PADEP, 0, dict(where="1=1", outFields="STATIONID,LAT,LONG_,YEAR_,MONTH_,DAY_,METHOD",
                                     **_envelope(c)), 1000, "PA DEP")
        tax, ids = [], sorted({s["STATIONID"] for s in smp if s.get("STATIONID")})
        for i in range(0, len(ids), 100):
            q = ",".join("'" + x.replace("'", "''") + "'" for x in ids[i:i + 100])
            tax += [[t["STATIONID"], t["STR_ID_LEVEL"]] for t in
                    _arcgis(PADEP, 1, dict(where=f"STATIONID IN ({q})", outFields="STATIONID,STR_ID_LEVEL"), 1000,
                            "PA DEP")]
        _save(p, dict(samples=smp, taxa=tax, fetched=dt.datetime.now().isoformat(timespec="seconds")))
    netfetch.keep_old(p, refresh, f"PA DEP's insect samples ({_tag(c)})")
    return p


def fetch_vtdec(d0):
    """Vermont DEC's biomonitoring archive (all of the state, one zip), at d0/vt_dec_aquatic.zip. Its host
    (ipt.vtatlasoflife.org) refuses Claude's agents by name, so it is not downloaded: only the user's own copy
    (from VTDEC's address) is read."""
    p = f"{d0}/vt_dec_aquatic.zip"
    benthic_files.by_hand("VT-bbd9ed69", ["vt_dec_aquatic.zip", "dwca-vt_dec_aquatic.zip"], p)
    return p


def fetch_cbp(d, d0, bounds):
    """The Chesapeake Bay Program's nontidal benthic taxa in the counties whose stations lie in the padded bounds,
    CBP_YEARS years and CBP_CHUNK counties a request, to d/cbp_taxa.json (the DataHub's counties and stations, for
    all its watershed, in d0/cbp_stations.json; each kept DAYS days, the last good copy kept). None where no station
    lies in the bounds."""
    ps = f"{d0}/cbp_stations.json"
    if not _fresh(ps):
        def stations():
            ids = netfetch.fetch("GET", f"{CBP}/UIQueryBuilder/GeographyAttributes/LivingResources/NonTidalBenthic/FIPS",
                                 tries=3, timeout=120, headers=dict(UA, **{"X-Requested-With": "XMLHttpRequest"})).json()
            time.sleep(PACE)
            fips = {x["geoDescription"][:5]: x["geoId"] for x in ids}
            st, g = [], sorted(fips.values())
            for i in range(0, len(g), CBP_ATTRS):
                st += netfetch.fetch("GET", f"{CBP}/api/LivingResources/NonTidalBenthic/Station/FIPS/"
                                     f"{','.join(str(v) for v in g[i:i + CBP_ATTRS])}", tries=3, timeout=600,
                                     headers=UA).json()
                time.sleep(PACE)
            _save(ps, dict(fips=fips, stations=[[s["longitude"], s["latitude"], s["fips"]] for s in st],
                           fetched=dt.datetime.now().isoformat(timespec="seconds")))
        netfetch.keep_old(ps, stations, "the Chesapeake Bay Program's insect sample stations")
    js = json.load(open(ps))
    W, S, E, N = padded(bounds)
    ids = sorted({js["fips"][f] for x, y, f in js["stations"]
                  if x is not None and y is not None and W <= x <= E and S <= y <= N and f in js["fips"]})
    if not ids:
        return None
    p = f"{d}/cbp_taxa.json"
    if _fresh(p) and json.load(open(p)).get("ids") == ids:
        return p

    def refresh():
        rows, y1 = [], dt.date.today().year
        for y in range(FIRST_YEAR, y1 + 1, CBP_YEARS):
            for i in range(0, len(ids), CBP_CHUNK):
                q = netfetch.fetch("GET", f"{CBP}/api/LivingResources/NonTidalBenthic/Taxonomic/01-01-{y}/"
                                   f"12-31-{min(y + CBP_YEARS - 1, y1)}/{CBP_PROJECT}/FIPS/"
                                   f"{','.join(str(v) for v in ids[i:i + CBP_CHUNK])}", tries=3, timeout=900,
                                   headers=UA)
                time.sleep(PACE)
                rows += [[r["longitude"], r["latitude"], r["SampleDate"], r["scientificName"], r["dataProvider"]]
                         for r in q.json()]
        _save(p, dict(ids=ids, rows=rows, fetched=dt.datetime.now().isoformat(timespec="seconds")))
    netfetch.keep_old(p, refresh, "the Chesapeake Bay Program's insect samples")
    return p


def fetch_ceden(d, bounds):
    """CEDEN's benthic macroinvertebrate rows in the padded bounds (one row a sample's taxon and life stage), to
    d/ceden.json (kept DAYS days; the last good copy kept)."""
    p = f"{d}/ceden.json"
    if _fresh(p):
        return p
    W, S, E, N = padded(bounds)

    def refresh():
        rows = []
        cols = '"Longitude","Latitude","SampleDate","CollectionMethodName","Family","Genus","LifeStageName"'
        while True:
            sql = (f'SELECT DISTINCT {cols} FROM "{CEDEN_ID}" WHERE "Latitude" BETWEEN {S:.4f} AND {N:.4f} AND '
                   f'"Longitude" BETWEEN {W:.4f} AND {E:.4f} AND "SampleDate" >= \'{FIRST_YEAR}-01-01\' AND '
                   f'("CollectionMethodName" LIKE \'BMI%\' OR "CollectionMethodName" = \'MI_Reach-WideBenthos\') '
                   f'ORDER BY {cols} LIMIT {CEDEN_PAGE} OFFSET {len(rows)}')
            q = netfetch.fetch("GET", CEDEN, tries=3, timeout=600, headers=UA, params=dict(sql=sql))
            time.sleep(PACE)
            js = q.json()
            if not js.get("success"):
                raise netfetch.FetchError(f"CEDEN: {str(js.get('error'))[:200]}")
            got = js["result"]["records"]
            rows += [[r["Longitude"], r["Latitude"], str(r["SampleDate"])[:10], r["CollectionMethodName"], r["Family"],
                      r["Genus"], r["LifeStageName"]] for r in got]
            if len(got) < CEDEN_PAGE:
                break
        _save(p, dict(rows=rows, fetched=dt.datetime.now().isoformat(timespec="seconds")))
    netfetch.keep_old(p, refresh, "CEDEN's insect samples")
    return p


def _groups(taxa):
    """{family or genus: [group indexes]} from FLY_GROUPS' sx (families; 'g:Genus' for a genus)."""
    fam, gen = {}, {}
    for i, sx in enumerate(taxa):
        for t in sx:
            (gen if t.startswith("g:") else fam).setdefault(t[2:] if t.startswith("g:") else t, []).append(i)
    return fam, gen


def _mask(family, genus, fam, gen, skip_fam):
    """The groups' bits a taxon gives: its genus's own group (Callibaetis, Rhyacophila...) and its family's
    (Baetidae...) unless the genus is one a group of its own takes from that family (skip_fam)."""
    m = 0
    for i in gen.get(genus, []):
        m |= 1 << i
    if family and not (genus in skip_fam):
        for i in fam.get(family, []):
            m |= 1 << i
    return m


def _split(name):
    """(family, genus) from one taxon name (a genus or a species: its genus, the first of "A/B"; a family, or a
    subfamily named for a family the groups count, as Hydropsychinae: (the family, None)); (None, None) for anything
    else (an order, another subfamily, a tribe)."""
    w = str(name or "").split()
    n = w[0].split("/")[0].strip("*?()[],.") if w else ""
    if n.endswith("idae"):
        return n, None
    if n.endswith("inae") and n[:-4] + "idae" in COUNTED:
        return n[:-4] + "idae", None
    if len(n) > 2 and n[0].isupper() and n[1:].islower() and not n.endswith(("inae", "ini")):
        return FAMILY_OF.get(n) or GENUS_FAMILY.get(n), n
    return None, None


def _half(d):
    return (d.month - 1) * 2 + (d.day > 15)


class _Taxa:
    """A sample's groups from its taxa [(family, genus, pupa)]: found, with pupae, and the groups of one genus whose
    family it names without saying which genus (it can't tell those missing)."""
    def __init__(self, taxa):
        self.fam, self.gen = _groups(taxa)
        self.skip = {g for g in self.gen if FAMILY_OF.get(g) in self.fam}       # e.g. Callibaetis: not a BWO
        self.gfam = {}
        for g, ix in self.gen.items():
            f = FAMILY_OF.get(g) or GENUS_FAMILY.get(g)
            for i in ix:
                self.gfam[f] = self.gfam.get(f, 0) | 1 << i

    def masks(self, rows):
        m = pu = x = 0
        for f, g, p in rows:
            b = _mask(f, g, self.fam, self.gen, self.skip)
            m |= b
            if p:
                pu |= b
            if f and not g:
                x |= self.gfam.get(f, 0)
        return m, pu, x & ~m


def _date(s):
    """A date from 'YYYY-MM-DD...' (None when it isn't one)."""
    try:
        return dt.datetime.strptime(str(s)[:10], "%Y-%m-%d")
    except ValueError:
        return None


def read_samples(area, bounds, taxa, states=(), d=None, d0=None):
    """Every source's samples round the area: [(lon, lat, date, found, pupae, x, full, source)] (see the module's
    docstring); a source that can't be read is left out with a note."""
    T, out = _Taxa(taxa), []

    def keep(rows, src, lon, lat, day, full):
        # a sample with no taxa rows (not yet sorted, or a visit whose taxa went to its replicates) says nothing
        if not rows or lon is None or lat is None or day is None:
            return
        m, pu, x = T.masks(rows)
        out.append((float(lon), float(lat), day, m, pu, x, bool(full), src))

    def each(what, f):
        try:
            f()
        except Exception as e:             # noqa: BLE001 (no answer and no earlier copy: it goes without)
            print(f"NOTE: {what} not read ({netfetch._short(e)}); left out")

    for c in cells(bounds):
        def namc():
            js = json.load(open(fetch_namc(d, c)))
            per = {}
            for o in js["organisms"]:
                per.setdefault(o["SampleID"], []).append((o.get("Family"), o.get("Genus"), o.get("LifeStage") == "Pupae"))
            for s in js["samples"]:
                if s.get("SampleDate") is not None:
                    keep(per.get(s["SampleID"], []), "N", s.get("Longitude"), s.get("Latitude"),
                         EPOCH + dt.timedelta(milliseconds=s["SampleDate"]), s.get("SampleType") == "Benthic")

        def wqp():
            pr, ps = fetch_wqp(d, c)
            r = pd.read_csv(pr, low_memory=False, usecols=lambda k: k in (
                "ActivityStartDate", "MonitoringLocationIdentifier", "SubjectTaxonomicName"))
            st = pd.read_csv(ps, low_memory=False, usecols=lambda k: k in (
                "MonitoringLocationIdentifier", "LatitudeMeasure", "LongitudeMeasure", "MonitoringLocationTypeName"))
            st = st[st.MonitoringLocationTypeName.fillna("").str.contains("Stream|River", case=False)]
            ll = dict(zip(st.MonitoringLocationIdentifier, zip(st.LongitudeMeasure, st.LatitudeMeasure)))
            r = r[r.MonitoringLocationIdentifier.isin(ll)]
            # a sample: a site and a day (the Portal's rows are one taxon each; some send one activity a taxon)
            for (loc, day), g in r.groupby(["MonitoringLocationIdentifier", "ActivityStartDate"]):
                keep([_split(n) + (False,) for n in g.SubjectTaxonomicName], "W", *ll[loc], _date(day), True)

        def padep():
            js = json.load(open(fetch_padep(d, c)))
            per = {}
            for sid, n in js["taxa"]:
                per.setdefault(sid, []).append(_split(n) + (False,))
            for s in js["samples"]:
                try:
                    day = dt.datetime(int(s["YEAR_"]), int(s["MONTH_"]), int(s["DAY_"]))
                except (TypeError, ValueError):
                    continue
                keep(per.get(s["STATIONID"], []), "P", s.get("LONG_"), s.get("LAT"), day, True)

        each(f"the Bug Lab's samples ({_tag(c)})", namc)
        each(f"the Water Quality Portal's samples ({_tag(c)})", wqp)
        if set(states) & set(STATES["padep"]):
            each(f"PA DEP's samples ({_tag(c)})", padep)
    W, S, E, N = padded(bounds)

    def vtdec():
        z = zipfile.ZipFile(fetch_vtdec(d0))
        ev = pd.read_csv(io.BytesIO(z.read("event.txt")), sep="\t", dtype=str, quoting=3)
        ev["lon"], ev["lat"] = pd.to_numeric(ev.decimalLongitude, errors="coerce"), pd.to_numeric(ev.decimalLatitude,
                                                                                                    errors="coerce")
        code, wb = ev.samplingProtocol.fillna("").str.split("|").str[0], ev.waterBody.fillna("")
        ev = ev[code.isin(VT_FULL | VT_PART) & ~(wb.str.contains(LAKE_NAME) & ~wb.str.contains(STREAM_NAME))
                & ev.lon.between(W, E) & ev.lat.between(S, N)].assign(full=code.isin(VT_FULL))
        oc = pd.read_csv(io.BytesIO(z.read("occurrence.txt")), sep="\t", dtype=str, quoting=3,
                         usecols=["eventID", "family", "genus"])
        oc = oc[oc.eventID.isin(set(ev.eventID))]
        def name(v):            # a blank cell reads as NaN (not None), which would count as a name
            return v if isinstance(v, str) and v.strip() else None
        per = {k: [(name(f), name(gn), False) for f, gn in zip(g.family, g.genus)] for k, g in oc.groupby("eventID")}
        for e in ev.itertuples():
            keep(per.get(e.eventID, []), "V", e.lon, e.lat, _date(e.eventDate), e.full)

    def cbp():
        p = fetch_cbp(d, d0, bounds)
        if p is None:
            return
        per = {}
        for x, y, day, n, _ in json.load(open(p))["rows"]:
            per.setdefault((x, y, str(day)[:10]), []).append(_split(n) + (False,))
        for (x, y, day), rows in per.items():
            keep(rows, "C", x, y, _date(day), True)

    def ceden():
        per = {}
        for x, y, day, how, f, g, ls in json.load(open(fetch_ceden(d, bounds)))["rows"]:
            k = (x, y, day)
            a = per.setdefault(k, [[], False])
            a[0].append((f or None, g or None, ls == "Pupa"))
            a[1] = a[1] or how not in CEDEN_PART             # full where any of its rows is a whole-community one
        for (x, y, day), (rows, full) in per.items():
            keep(rows, "K", x, y, _date(day), full)

    if set(states) & set(STATES["vtdec"]):
        each("Vermont DEC's samples", vtdec)
    if set(states) & set(STATES["cbp"]):
        each("the Chesapeake Bay Program's samples", cbp)
    if set(states) & set(STATES["ceden"]):
        each("CEDEN's samples", ceden)
    benthic_files.read((W, S, E, N), states, STORE, DAYS, PACE, keep, each)
    return out


def _one_sample(t, crs):
    """A sample id for each row: the same day's rows within SAME_M of each other (union-find) are one sample."""
    from scipy.spatial import cKDTree
    xy = gpd.GeoSeries(gpd.points_from_xy(t.lon, t.lat), crs=4326).to_crs(crs)
    day = (t.d - pd.Timestamp("1900-01-01")).dt.days.to_numpy(np.float64)
    pts = np.c_[xy.x.to_numpy(), xy.y.to_numpy(), day * 1e7]                # days 1e7 m apart: never joined
    par = np.arange(len(t))

    def root(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    for i, j in cKDTree(pts).query_pairs(SAME_M, output_type="ndarray"):
        a, b = root(i), root(j)
        if a != b:
            par[max(a, b)] = min(a, b)
    return np.array([root(i) for i in range(len(t))])


JOIN_M = 1000.0             # two pieces of one creek (an unnamed link, a box's edge between them) lie this near
PARTED = 20.0               # km2: a creek this big may be parted by a reservoir its name isn't drawn through


def _creeks(reaches, at, km):
    """{row: name} for at's reaches, {row: drainage of the sample site on it, km2 (None: not known)}: the creek's name where
    no other creek of that name with water of the site's size (a tenth of its drainage or more, as map_calendar.js reads
    the samples) lies within km of it; None for an unnamed reach and for such a name ("Mill Creek"), where a sample on the
    one creek says nothing certain about the other. One creek: its reaches within JOIN_M of each other, and the pieces a
    reservoir parts (the upper one of PARTED km2 or more, most of the lower one draining as much as it, or more)."""
    out = {i: None for i in at}
    if "name" not in reaches:
        return out
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from shapely import STRtree
    nm = reaches.name.where(reaches.name.notna(), "").astype(str).str.strip()
    want = {nm[i] for i in at if nm[i]}
    for name, ix in nm[nm.isin(want)].groupby(nm).groups.items():
        g, a = reaches.geometry.loc[ix].values, reaches.area_km2.loc[ix].fillna(0).to_numpy(float)
        t = STRtree(g)
        i, j = t.query(g, predicate="dwithin", distance=JOIN_M)
        n, lab = connected_components(coo_matrix((np.ones(len(i)), (i, j)), shape=(len(g), len(g))), directed=False)
        top = np.array([a[lab == k].max() for k in range(n)])
        near = np.zeros((n, n), bool)
        if n > 1:
            i, j = t.query(g, predicate="dwithin", distance=km * 1000.0)
            near[lab[i], lab[j]] = True
            mid = np.array([np.median(a[lab == k]) for k in range(n)])
            one = near & ((mid[:, None] >= 0.9 * top[None, :]) & (top >= PARTED)[None, :])      # row: the lower piece
            n, same = connected_components(coo_matrix(one | one.T), directed=False)
            near = np.array([[near[np.ix_(same == p, same == q)].any() for q in range(n)] for p in range(n)])
            top, lab = np.array([top[same == k].max() for k in range(n)]), same[lab]
        for r, k in zip(ix, lab):
            if r in out:
                other = near[k] & (np.arange(n) != k)
                if not (other & (top >= (at[r] or 0.0) / 10)).any():
                    out[r] = name
    return out


def sites(area, bounds, reaches, taxa, km, save, states=()):
    """The area's sample sites and pupae (see the module's docstring). bounds: the area's boxes in lon/lat; reaches:
    the drawn reaches (geometry in the area's CRS, area_km2, name); taxa: FLY_GROUPS' sx lists, in order; km: how far from a
    reach a site counts; save: the summary's path (the last one is read when the drive is gone); states: the states
    the area reaches into (config.AREA_STATES: which state sources to read). {sites: [...], pupae: {group index: [24]},
    n: samples, src: {source: samples}}."""
    d0 = store_ok()
    if d0 is None:
        print(f"NOTE: the external drive ({STORE}) is not there: the insect samples are the last summary's")
        return json.load(open(save)) if os.path.exists(save) else None
    d, d0 = f"{d0}/{area}", f"{d0}/_shared"
    os.makedirs(d, exist_ok=True)
    os.makedirs(d0, exist_ok=True)
    rows = read_samples(area, bounds, taxa, states, d, d0)
    if not rows:
        return None
    t = pd.DataFrame(rows, columns=["lon", "lat", "d", "m", "pu", "x", "full", "src"])
    t = t[np.isfinite(t.lon) & np.isfinite(t.lat) & (t.d.dt.year >= FIRST_YEAR)].reset_index(drop=True)
    # the samples within km of a reach (the cells reach further, round the boxes' corners)
    pt = gpd.GeoDataFrame(geometry=gpd.points_from_xy(t.lon, t.lat), crs=4326, index=t.index).to_crs(reaches.crs)
    near = gpd.sjoin_nearest(pt, reaches[["geometry"]], how="inner", max_distance=km * 1000.0)
    t = t.loc[sorted(set(near.index))].reset_index(drop=True)
    if not len(t):
        return None
    src = t.src.value_counts().to_dict()
    # one sample from its copies and replicates: found and pupae from any; full where any is; a group it can't tell
    # missing (x, from its full ones): within a source where any replicate can't (OR), across sources only where no
    # copy can (AND), and never a group found
    t["s"] = _one_sample(t, reaches.crs)

    def orr(v):
        return int(np.bitwise_or.reduce(v.astype(np.int64).to_numpy()))

    def andd(v):
        return int(np.bitwise_and.reduce(v.astype(np.int64).to_numpy()))
    g = t.groupby("s")
    one = pd.DataFrame(dict(lon=g.lon.first(), lat=g.lat.first(), d=g.d.first(), m=g.m.agg(orr), pu=g.pu.agg(orr),
                            full=g.full.any()))
    fx = t[t.full].groupby(["s", "src"]).x.agg(orr).groupby(level="s").agg(andd)
    one["x"] = fx.reindex(one.index).fillna(0).astype(np.int64) & ~one.m.astype(np.int64)
    # one row a site (the same point to 1e-3 deg, about 100 m) and kind (whole-community samples, others)
    one["k"] = one.lon.round(3).astype(str) + "," + one.lat.round(3).astype(str) + "," + one.full.astype(int).astype(str)
    g = one.groupby("k")

    def xs(v):
        c = v[v != 0].value_counts()
        return [[int(k), int(n)] for k, n in c.items()]

    def held(v):                    # how many of the samples hold each group found, in the bits' order
        a = v.to_numpy(np.int64)
        return [int(((a >> i) & 1).sum()) for i in range(len(taxa)) if ((a >> i) & 1).any()] if len(a) > 1 else []
    site = pd.DataFrame(dict(lon=g.lon.first(), lat=g.lat.first(), m=g.m.agg(orr), n=g.size(), f=g.full.sum()))
    site["x"] = pd.Series({k: xs(v) for k, v in g.x})
    site["c"] = pd.Series({k: held(v) for k, v in g.m})
    # each site's drainage and creek: the drawn reach within SNAP_M of it
    pts = gpd.GeoSeries(gpd.points_from_xy(site.lon, site.lat), crs=4326).to_crs(reaches.crs)
    j = gpd.sjoin_nearest(gpd.GeoDataFrame(geometry=pts.values, crs=reaches.crs, index=site.index),
                          reaches[["area_km2", "geometry"]], how="left", max_distance=SNAP_M)
    j = j[~j.index.duplicated()].reindex(site.index)
    site["a"] = j.area_km2
    creek = _creeks(reaches, {int(v): reaches.area_km2.loc[int(v)] for v in j.index_right.dropna()}, km)
    on = [None if pd.isna(v) else creek[int(v)] for v in j.index_right]
    names = sorted({v for v in on if v})
    at = {v: i for i, v in enumerate(names)}

    def row(r, w):
        w = at.get(w)
        v = [r.x or 0, r.c or 0] + ([] if w is None else [w])
        while v and w is None and v[-1] == 0:
            v.pop()
        return [round(float(r.lon), 4), round(float(r.lat), 4), None if pd.isna(r.a) else round(float(r.a), 1), int(r.m),
                int(r.n), int(r.f)] + v
    pupae, pu = {}, one.pu.to_numpy(np.int64)
    for i in range(len(taxa)):
        hit = one.d[((pu >> i) & 1) == 1]
        if len(hit):
            pupae[i] = np.bincount([_half(x) for x in hit], minlength=HALF).tolist()
    out = dict(sites=[row(r, w) for r, w in zip(site.itertuples(), on)], names=names, groups=len(taxa), pupae=pupae, n=int(len(one)), src={SOURCES[k]: int(v) for k, v in src.items()},
               fetched=dt.date.today().isoformat())
    _save(save, out)
    return out
