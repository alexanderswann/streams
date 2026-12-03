"""Stream-insect samples round an area, for the trout calendar's hatches (troutcal.py FLY_*, map_calendar.js fly()):
which hatch groups live near each reach, and, where the samples hold pupae, when they are about to come off. The
user, 2026-12-02: "Yes, add them" (the Bug Lab's and USGS's insect samples, to time and place the western hatches,
where iNaturalist is thin). Two public sources, each read in a grid of FLY cells round the area (CELL deg; the area's
boxes padded by PAD deg, so a reach near the map's edge sees the samples beyond it):
  - the National Aquatic Monitoring Center (Utah State University and BLM, "the Bug Lab"): its MAPIT map's public
    ArcGIS feature service (NAMCWebMapData: SiteInfo, one point a sample, and organism_table, each taxon's family,
    genus, life stage and count), which holds the samples it processed (BLM's AIM, the Forest Service's, EPA's) and
    the surveys it took in, USGS's NAWQA samples among them (USGS's own BioData site was retired);
  - the Water Quality Portal's benthic macroinvertebrate samples (the states' and the National Park Service's
    bioassessments and EPA's National Rivers and Streams Assessment, sent to EPA's WQX).
The raw downloads are large (tens of MB an area), so they go to STORE on the external drive (the user's rule for
large downloads), each kept DAYS days, the last good copy kept when a download fails (netfetch); with the drive gone
nothing is downloaded or written elsewhere, and 11b_calendar.py reads the last summary it saved (sites()).
  sites(area, bounds, reaches, taxa, km, save) -> the sample sites within km of the area's reaches: [lon, lat,
                                       drainage km2 of the reach it lies on (None when none within SNAP_M), groups
                                       found (a bit each, in taxa's order), samples] and, per group, the samples by
                                       half-month holding its pupae (FLY timing where enough)
"""
import os, json, time, datetime as dt
import numpy as np, pandas as pd, geopandas as gpd
import netfetch

STORE = os.environ.get("BENTHIC_STORE", "/Volumes/Extreme/Claude/Fishing/downloads/benthic")
DAYS = 30                   # a download is kept this many days, as the calendar's other downloads
PAD, CELL = 0.3, 1.0        # deg: the area's boxes padded by PAD, read in CELL x CELL cells
SNAP_M = 300.0              # a site takes the drainage of the drawn reach within this of it
FIRST_YEAR = 1990
NAMC = "https://services1.arcgis.com/WTeo28TIuKuIFAJu/arcgis/rest/services/NAMCWebMapData/FeatureServer"
WQP = "https://www.waterqualitydata.us/data"
UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
HALF = 24
# the genera of the families a hatch group counts by family, for the Water Quality Portal's names (a genus or a
# species, rarely a family): the Bug Lab's rows carry their family themselves
GENERA = {
    "Baetidae": "Acentrella Acerpenna Americabaetis Apobaetis Baetis Baetodes Camelobaetidius Centroptilum Cloeodes "
                "Cloeon Diphetor Fallceon Heterocloeon Iswaeon Labiobaetis Neocloeon Paracloeodes Plauditus Procloeon "
                "Pseudocentroptiloides Pseudocloeon Callibaetis",
    "Heptageniidae": "Anepeorus Cinygma Cinygmula Ecdyonurus Electrogena Epeorus Heptagenia Ironodes Ironopsis "
                     "Kageronia Leucrocuta Maccaffertium Macdunnoa Nixe Raptoheptagenia Rhithrogena Stenacron "
                     "Stenonema",
    "Leptophlebiidae": "Choroterpes Farrodes Habrophlebia Habrophlebiodes Leptophlebia Neochoroterpes Paraleptophlebia "
                       "Thraulodes Traverella",
    "Capniidae": "Allocapnia Bolshecapnia Capnia Capnura Eucapnopsis Isocapnia Mesocapnia Nemocapnia Paracapnia "
                 "Utacapnia",
    "Taeniopterygidae": "Bolotoperla Doddsia Oemopteryx Strophopteryx Taenionema Taeniopteryx",
    "Brachycentridae": "Amiocentrus Brachycentrus Eobrachycentrus Micrasema",
    "Glossosomatidae": "Agapetus Anagapetus Culoptila Glossosoma Matrioptila Protoptila",
    "Hydropsychidae": "Arctopsyche Ceratopsyche Cheumatopsyche Diplectrona Homoplectra Hydropsyche Leptonema "
                      "Macrostemum Parapsyche Potamyia Smicridea",
    "Chloroperlidae": "Alloperla Bisancora Haploperla Kathroperla Neaviperla Paraperla Plumiperla Rasvena Suwallia "
                      "Sweltsa Triznaka Utaperla",
    "Perlidae": "Acroneuria Agnetina Anacroneuria Attaneuria Beloneuria Calineuria Claassenia Doroneuria Eccoptura "
                "Hansonoperla Hesperoperla Neoperla Paragnetina Perlesta Perlinella",
    "Pteronarcyidae": "Pteronarcella Pteronarcys",
}
FAMILY_OF = {g: f for f, gs in GENERA.items() for g in gs.split()}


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


def cells(bounds):
    """The CELL x CELL cells (W, S, E, N, deg) covering the padded bounds, on a whole-degree grid."""
    W, S, E, N = bounds[0] - PAD, bounds[1] - PAD, bounds[2] + PAD, bounds[3] + PAD
    xs, ys = np.arange(np.floor(W / CELL) * CELL, E, CELL), np.arange(np.floor(S / CELL) * CELL, N, CELL)
    return [(max(x, W), max(y, S), min(x + CELL, E), min(y + CELL, N)) for x in xs for y in ys]


def _fresh(p):
    return os.path.exists(p) and time.time() - os.path.getmtime(p) < DAYS * 86400 and os.environ.get("REFRESH") != "1"


def _tag(c):
    return "_".join(f"{v:.2f}" for v in c)


def _namc_query(layer, params):
    """All rows of one NAMC layer query, page by page (the service gives 2000 at most a page)."""
    out, off = [], 0
    while True:
        q = netfetch.fetch("GET", f"{NAMC}/{layer}/query", tries=3, timeout=300, headers=UA,
                           params=dict(params, f="json", returnGeometry="false", resultOffset=off,
                                       resultRecordCount=2000))
        js = q.json()
        if "error" in js:
            raise netfetch.FetchError(f"NAMC: {js['error']}")
        rows = [f["attributes"] for f in js.get("features", [])]
        out += rows
        if not js.get("exceededTransferLimit") or not rows:
            return out
        off += len(rows)


def fetch_namc(d, c):
    """The Bug Lab's samples in cell c and their taxa, to d/namc_<cell>.json (kept DAYS days; the last good copy kept)."""
    p = f"{d}/namc_{_tag(c)}.json"
    if _fresh(p):
        return p

    def refresh():
        smp = _namc_query(0, dict(where="1=1", geometry=f"{c[0]},{c[1]},{c[2]},{c[3]}", inSR=4326,
                                  geometryType="esriGeometryEnvelope", spatialRel="esriSpatialRelIntersects",
                                  outFields="SampleID,SampleDate,Latitude,Longitude,Organization,SampleType,Ecosystem"))
        smp = [s for s in smp if s.get("SampleType") == "Benthic" and str(s.get("Ecosystem", "")).startswith("Stream")]
        org, ids = [], [s["SampleID"] for s in smp]
        for i in range(0, len(ids), 100):
            org += _namc_query(2, dict(where=f"SampleID IN ({','.join(str(x) for x in ids[i:i + 100])})",
                                       outFields="SampleID,Family,Genus,LifeStage,SplitCount"))
        tmp = p + ".tmp"
        json.dump(dict(samples=smp, organisms=org, fetched=dt.datetime.now().isoformat(timespec="seconds")),
                  open(tmp, "w"))
        os.replace(tmp, p)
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
            open(p + ".tmp", "wb").write(q.content)
        for p in ps:
            os.replace(p + ".tmp", p)
    netfetch.keep_old(ps, refresh, f"the Water Quality Portal's insect samples ({_tag(c)})")
    return ps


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


def _half(d):
    return (d.month - 1) * 2 + (d.day > 15)


def sites(area, bounds, reaches, taxa, km, save):
    """The area's sample sites and pupae (see the module's docstring). bounds: the area's boxes in lon/lat; reaches:
    the drawn reaches (geometry in the area's CRS, area_km2); taxa: FLY_GROUPS' sx lists, in order; km: how far from a
    reach a site counts; save: the summary's path (the last one is read when the drive is gone). {sites: [...],
    pupae: {group index: [24]}, n: samples}."""
    d = store_ok()
    if d is None:
        print(f"NOTE: the external drive ({STORE}) is not there: the insect samples are the last summary's")
        return json.load(open(save)) if os.path.exists(save) else None
    d = f"{d}/{area}"
    os.makedirs(d, exist_ok=True)
    fam, gen = _groups(taxa)
    skip_fam = {g for g in gen if FAMILY_OF.get(g) in fam}         # e.g. Callibaetis: not a BWO
    rows = []                                                      # (lon, lat, date, mask, pupae mask, source)
    for c in cells(bounds):
        try:
            js = json.load(open(fetch_namc(d, c)))
            when = {s["SampleID"]: s for s in js["samples"] if s.get("SampleDate")}
            per = {}
            for o in js["organisms"]:
                s = when.get(o["SampleID"])
                if s is None:
                    continue
                m = _mask(o.get("Family"), o.get("Genus"), fam, gen, skip_fam)
                if m:
                    a, b = per.get(o["SampleID"], (0, 0))
                    per[o["SampleID"]] = (a | m, b | (m if o.get("LifeStage") == "Pupae" else 0))
            for sid, s in when.items():
                a, b = per.get(sid, (0, 0))
                rows.append((s["Longitude"], s["Latitude"], dt.datetime.utcfromtimestamp(s["SampleDate"] / 1000), a, b,
                             "N"))
        except Exception as e:                 # noqa: BLE001 (no answer and no earlier copy: this cell goes without)
            print(f"NOTE: the Bug Lab's samples ({_tag(c)}) not read ({netfetch._short(e)}); left out")
        try:
            pr, ps = fetch_wqp(d, c)
            r = pd.read_csv(pr, low_memory=False, usecols=lambda k: k in (
                "ActivityIdentifier", "ActivityStartDate", "MonitoringLocationIdentifier", "SubjectTaxonomicName"))
            st = pd.read_csv(ps, low_memory=False, usecols=lambda k: k in (
                "MonitoringLocationIdentifier", "LatitudeMeasure", "LongitudeMeasure", "MonitoringLocationTypeName"))
            st = st[st.MonitoringLocationTypeName.fillna("").str.contains("Stream|River", case=False)]
            ll = dict(zip(st.MonitoringLocationIdentifier, zip(st.LongitudeMeasure, st.LatitudeMeasure)))
            r = r[r.MonitoringLocationIdentifier.isin(ll)]
            name = r.SubjectTaxonomicName.fillna("").astype(str).str.split().str[0].str.strip("*")
            r = r.assign(m=[_mask(FAMILY_OF.get(n, n), n, fam, gen, skip_fam) for n in name],
                         d=pd.to_datetime(r.ActivityStartDate, errors="coerce"))
            # a sample: a site and a day (the Portal's rows are one taxon each; some send one activity a taxon)
            for (loc, day), g in r.dropna(subset=["d"]).groupby(["MonitoringLocationIdentifier", "d"]):
                m = 0
                for v in g.m:
                    m |= int(v)
                rows.append((*ll[loc], day.to_pydatetime(), m, 0, "W"))
        except Exception as e:                 # noqa: BLE001
            print(f"NOTE: the Water Quality Portal's samples ({_tag(c)}) not read ({netfetch._short(e)}); left out")
    if not rows:
        return None
    t = pd.DataFrame(rows, columns=["lon", "lat", "d", "m", "pu", "src"]).dropna(subset=["lon", "lat"])
    t = t[t.d.dt.year >= FIRST_YEAR]
    # the samples within km of a reach (the cells reach further, round the boxes' corners)
    pt = gpd.GeoDataFrame(geometry=gpd.points_from_xy(t.lon, t.lat), crs=4326, index=t.index).to_crs(reaches.crs)
    near = gpd.sjoin_nearest(pt, reaches[["geometry"]], how="inner", max_distance=km * 1000.0)
    t = t.loc[sorted(set(near.index))]
    if not len(t):
        return None
    # one row a site (the same point to 1e-3 deg, about 100 m: the two sources' copies of a sample come together)
    t["k"] = t.lon.round(3).astype(str) + "," + t.lat.round(3).astype(str)
    g = t.groupby("k")
    site = pd.DataFrame(dict(lon=g.lon.first(), lat=g.lat.first(), m=g.m.agg(lambda v: int(np.bitwise_or.reduce(
        v.astype(np.int64).to_numpy()))), n=g.d.nunique(), y0=g.d.min().dt.year, y1=g.d.max().dt.year))
    # each site's drainage: the drawn reach within SNAP_M of it
    pts = gpd.GeoSeries(gpd.points_from_xy(site.lon, site.lat), crs=4326).to_crs(reaches.crs)
    j = gpd.sjoin_nearest(gpd.GeoDataFrame(geometry=pts.values, crs=reaches.crs, index=site.index),
                          reaches[["area_km2", "geometry"]], how="left", max_distance=SNAP_M)
    j = j[~j.index.duplicated()]
    site["a"] = j.area_km2.reindex(site.index)
    pupae, pu = {}, t.pu.to_numpy(np.int64)
    for i in range(len(taxa)):
        hit = t.d[((pu >> i) & 1) == 1]
        if len(hit):
            pupae[i] = np.bincount([_half(x) for x in hit], minlength=HALF).tolist()
    out = dict(sites=[[round(float(r.lon), 4), round(float(r.lat), 4), None if pd.isna(r.a) else round(float(r.a), 1),
                       int(r.m), int(r.n)] for r in site.itertuples()],
               pupae=pupae, n=int(t.d.size), fetched=dt.date.today().isoformat())
    tmp = save + ".tmp"
    json.dump(out, open(tmp, "w"), separators=(",", ":"))
    os.replace(tmp, save)
    return out
