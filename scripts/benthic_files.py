"""Published sample datasets that benthic.py reads besides its six services: files of stream insect samples (a site, a
day, the taxa) from agencies, parks, surveys and studies. Each is one entry in DATASETS: where its files are (a
direct address, or a ScienceBase item and file name), which states it matters to, and a reader that gives its samples.

A file on ScienceBase or another host that refuses Claude's agents is not downloaded (REFUSING below).

A reader gets the dataset's files (a dict of name -> path) and yields (lon, lat, day, taxa, full): taxa is a list of
(family, genus, pupa) as benthic.py reads them ((None, None, False) for a name no group counts), full whether the
sample is a whole-community one (a kick net, a Surber, a composite of the riffles), not a drift net, an artificial
substrate or a qualitative pick. benthic.read_samples keeps those inside the padded boxes and joins copies of one sample
across datasets as it does for its services.

Other files are downloaded once to STORE/_files/<dataset>/, kept DAYS days with the last good copy kept (netfetch), one
request at a time, PACE seconds apart. No query goes to a service here: every address is one file.
"""
import datetime as dt
import userfiles       # the folder of files the user fetched by hand (USER_FETCHED)
import io
import json
import os
import shutil
import time
import urllib.parse
import zipfile

import numpy as np
import pandas as pd

import netfetch

UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
# hosts whose robots.txt refuses Claude's agents by name (checked 2026-12-15): never requested by these scripts (the
# data-coverage playbook's rule). Their files are the user's to download, into HAND/<state>/<row id>/.
REFUSING = ("www.sciencebase.gov", "archive.epa.gov", "ipt.vtatlasoflife.org", "www.ncwater.org", "aas.gaepd.org",
            "gomaspublic.gaepd.org", "www.troutnut.com", "coastalanglermag.com", "gardenandgun.com")
HAND = userfiles.ROOT


def by_hand(row_id, names, p):
    """A refusing host's file, to path p: only the user's own download (no copy a script fetched is used);
    raises when there is none."""
    state, key = row_id.split("-", 1)
    for n in names:
        q = os.path.join(userfiles.folder(state, key), n)
        if os.path.exists(q):
            shutil.copy(q, p)
            return
    raise netfetch.FetchError(f"its host refuses Claude's agents by name: for the user to download into "
                              f"{os.path.join(HAND, state, key)}/")


class Dataset:
    def __init__(self, key, name, ids, states, files, read):
        self.key, self.name, self.ids, self.states, self.files, self.read = key, name, ids, states, files, read


DATASETS = []


def dataset(key, name, ids, states, files):
    """Register a reader: files is {local name: address, or ("sb", item id, file name)}; states the states whose maps it
    matters to (() = any)."""
    def add(f):
        DATASETS.append(Dataset(key, name, ids.split(), tuple(states.split()), files, f))
        return f
    return add


def names():
    return dict({d.key: d.name for d in DATASETS}, gbif="GBIF's insect specimens")


def get(ds, store, days, pace):
    """The dataset's files on disk: {name: path} (downloaded when missing or older than `days` days; the last good copy
    kept when a download fails)."""
    out, d = {}, os.path.join(store, "_files", ds.key)
    os.makedirs(d, exist_ok=True)
    for name, src in ds.files.items():
        p = os.path.join(d, name)
        out[name] = p
        if isinstance(src, tuple) or urllib.parse.urlparse(src).netloc in REFUSING:
            by_hand(ds.ids[0], [name, src[2] if isinstance(src, tuple) else os.path.basename(src)], p)
            continue
        if os.path.exists(p) and time.time() - os.path.getmtime(p) < days * 86400 and os.environ.get("REFRESH") != "1":
            continue

        def refresh(p=p, src=src):
            url = src
            q = netfetch.fetch("GET", url, tries=3, timeout=900, headers=UA, ok=lambda r: r.ok and len(r.content) > 0 and
                               not r.content[:100].lstrip().lower().startswith((b"<!doctype html", b"<html")))
            open(p + ".tmp", "wb").write(q.content)
            os.replace(p + ".tmp", p)
            time.sleep(pace)
        netfetch.keep_old(p, refresh, f"{ds.name}: {name}")
    return out


# ---------------------------------------------------------------------------------------------------------------------
def _name(v):
    """A taxon name from a cell: a string, or None (a blank cell reads as NaN, which counts as a name)."""
    if not isinstance(v, str) or v.strip().upper() in ("", "NA", "N/A", ".", "NULL", "NONE"):
        return None
    return v.strip().capitalize()


def _count(v):
    """A count from a cell (0 when blank or not a number)."""
    try:
        return float(v) if v == v and v not in (None, "", "NA") else 0.0
    except (TypeError, ValueError):
        return 0.0


def _day(s, fmt=None):
    """A date from a cell ('YYYY-MM-DD...' or `fmt`; None when it isn't one)."""
    try:
        return dt.datetime.strptime(str(s).strip()[:10] if fmt is None else str(s).strip(), fmt or "%Y-%m-%d")
    except ValueError:
        return None


def _long(t, site, day, taxon, full=True, xy=None):
    """Samples from a table with a row a taxon: [(lon, lat, day, rows, full)] by site and day; `taxon` gives a row's
    (family, genus, pupa); `xy` maps a site to (lon, lat) (else the table's own 'lon', 'lat' columns)."""
    for (s, d), g in t.groupby([site, day], sort=False):
        if d is None or (isinstance(d, float) and np.isnan(d)):
            continue
        lon, lat = (xy.get(s, (None, None)) if xy is not None else (g.lon.iloc[0], g.lat.iloc[0]))
        yield lon, lat, d, [taxon(r) for r in g.itertuples()], full


def _split_taxon(B):
    return lambda r: B._split(r.taxon) + (False,)


# EPA's National Rivers and Streams Assessment 2023-24: a visit a sample, FAMILY and GENUS in capitals ------------------
@dataset("nrsa2324", "EPA's National Rivers and Streams Assessment 2023-24", "US-7ad18d1c US-c987f382", "",
         {"benthiccount.csv": "https://www.epa.gov/system/files/other-files/2026-09/nrsa2324_benthiccount.csv",
          "siteinfo.csv": "https://www.epa.gov/system/files/other-files/2026-06/nrsa2324_siteinfo.csv"})
def nrsa2324(f):
    c = pd.read_csv(f["benthiccount.csv"], low_memory=False, dtype=str,
                    usecols=["UID", "DATE_COL", "FAMILY", "GENUS", "SAMPLE_TYPE"])
    s = pd.read_csv(f["siteinfo.csv"], low_memory=False, dtype=str, usecols=["UID", "LAT_DD83", "LON_DD83"]).drop_duplicates("UID")
    xy = {u: (float(x), float(y)) for u, x, y in zip(s.UID, s.LON_DD83, s.LAT_DD83) if x and y}
    c["d"] = [_day(v, "%m/%d/%Y") for v in c.DATE_COL]
    yield from _long(c, "UID", "d", lambda r: (_name(r.FAMILY), _name(r.GENUS), False), xy=xy)


# USGS Southeast Regional Stream Quality Assessment 2014 (ScienceBase 5aff1b0be4b0da30c1bfd4e8) -------------------------
@dataset("sesqa", "USGS Southeast Regional Stream Quality Assessment 2014", "US-7d3232be", "VA WV NC TN SC GA",
         {"inv.csv": ("sb", "5aff1b0be4b0da30c1bfd4e8", "SESQA_Invertebrates.csv"),
          "sites.csv": ("sb", "5aff1b0be4b0da30c1bfd4e8", "SESQA_SiteInfo.csv")})
def sesqa(f):
    c = pd.read_csv(f["inv.csv"], encoding="utf-8-sig", low_memory=False, dtype=str,
                    usecols=["SiteNumber", "CollectionDate", "SampleTypeCode", "Family", "Genus"])
    s = pd.read_csv(f["sites.csv"], encoding="utf-8-sig", dtype=str)
    xy = {u: (float(x), float(y)) for u, x, y in zip(s.SiteNumber, s.Station_Longitude_decimaldegrees,
                                                      s.Station_Latitude_decimaldegrees)}
    c["d"] = [_day(v) for v in c.CollectionDate]
    yield from _long(c, "SiteNumber", "d", lambda r: (_name(r.Family), _name(r.Genus), False), xy=xy)


# Connecticut DEEP riffle kick samples 2011-2015 (GitHub, ctdeepwatermonitoring): a row a taxon, with the site's point --------
@dataset("ct_deep", "Connecticut DEEP stream macroinvertebrate samples 2011-2015", "CT-d9f14451", "CT MA RI",
         {"taxa.csv": "https://raw.githubusercontent.com/ctdeepwatermonitoring/LowGradientBugPrj/master/data/"
                      "highGradientTaxaData_2011_2015.csv"})
def ct_deep(f):
    import benthic as B
    t = pd.read_csv(f["taxa.csv"], encoding="latin-1", low_memory=False, dtype=str)
    t = t.rename(columns={"YLat": "lat", "XLong": "lon", "TAXON_NAME": "taxon", "LIFE STAGE": "stage"})
    t["lat"], t["lon"] = pd.to_numeric(t.lat, errors="coerce"), pd.to_numeric(t.lon, errors="coerce")
    t["taxon"] = t.taxon.str.strip()
    t["d"] = [_day(v, "%m/%d/%Y") for v in t.Sample_Date]
    yield from _long(t[t.taxon.notna()], "STA_SEQ", "d", lambda r: B._split(r.taxon) + (r.stage == "P",))


# USGS post-Carr Fire bioassessment at Whiskeytown, CA, 2020 (ScienceBase 6089dbcbd34ef6cfc4a88f58) ----------------------
_WHIS = "6089dbcbd34ef6cfc4a88f58"


def _dms(v):
    d, m, s = (float(x) for x in str(v).strip().lstrip("-").split("-"))
    return d + m / 60 + s / 3600


@dataset("whis", "USGS bioassessment at Whiskeytown, CA, 2020", "CA-1638cfe2", "CA",
         {"inv.csv": ("sb", _WHIS, "WHIS 2020_Benthic Invertebrate Data.csv"),
          "sites.csv": ("sb", _WHIS, "WHIS 2020_Site Information.csv")})
def whis(f):
    s = pd.read_csv(f["sites.csv"], encoding="latin-1", dtype=str)
    xy = {str(u).strip(): (-_dms(x), _dms(y)) for u, x, y in
          zip(s["Site Code"], s["Longitude (DD-MM-SS; NAD83)"], s["Latitude (DD-MM-SS; NAD83)"])
          if isinstance(x, str)}
    c = pd.read_csv(f["inv.csv"], encoding="latin-1", dtype=str)
    c["d"] = [_day(v, "%m/%d/%Y") for v in c.Date]
    yield from _long(c, "Site Code", "d", lambda r: (_name(r.Family), _name(r.Genus), False), xy=xy)

# Roanoke, VA benthic counts 2020-23 (ScienceBase 67fe65fed4be02350c2605d7): a column a taxon -----------------------------
@dataset("roanoke", "USGS and Virginia DEQ benthic counts in Roanoke, VA, 2020-2023", "VA-e8127b52", "VA",
         {"counts.csv": ("sb", "67fe65fed4be02350c2605d7", "dataset.2_benthic_macroinvertebrate_counts.csv"),
          "stations.csv": ("sb", "67fe65fed4be02350c2605d7", "dataset.1_station_information.csv")})
def roanoke(f):
    import benthic as B
    c = pd.read_csv(f["counts.csv"], dtype={"Station.ID": str})
    s = pd.read_csv(f["stations.csv"], dtype={"Station.ID": str})
    xy = {u: (x, y) for u, x, y in zip(s["Station.ID"], s.Longitude, s.Latitude)}
    cols = [k for k in c.columns if k not in ("Station.ID", "Collection.Date", "Agency")]
    for r in c.itertuples(index=False):
        d = _day(r[1], "%m/%d/%Y")
        row = dict(zip(c.columns, r))
        taxa = [B._split(k.replace(".", " ")) + (False,) for k in cols if (row[k] or 0) > 0]
        lon, lat = xy.get(row["Station.ID"], (None, None))
        if d and lon is not None:
            yield lon, lat, d, taxa, True


# USGS Chester County, PA benthic network 1998-2021 (ScienceBase 64304ffad34ee8d4add5bb61) ------------------------------
@dataset("chester", "USGS Chester County, PA biological network 1998-2021", "PA-41c89d27", "PA",
         {"macro.txt": ("sb", "64304ffad34ee8d4add5bb61", "1998_2021_Benthic_Macro_Data.txt")})
def chester(f):
    import benthic as B
    t = pd.read_csv(f["macro.txt"], sep="\t", dtype=str, encoding="latin-1")
    t = t.rename(columns={"Latitude_decimal_degrees": "lat", "Longitude_decimal_degrees": "lon", "Organism": "taxon"})
    t["lat"], t["lon"] = pd.to_numeric(t.lat, errors="coerce"), pd.to_numeric(t.lon, errors="coerce")
    t["d"] = [_day(v, "%m/%d/%Y") for v in t.Date]
    yield from _long(t, "USGS_Station_Number", "d", _split_taxon(B))

NPS = "https://irma.nps.gov/DataStore/DownloadFile/"


# NPS Mid-Atlantic Network benthic monitoring: 2016-2025 (DataStore 2316465) and the legacy 2009-2018 (2294848) ---------
@dataset("midn", "National Park Service Mid-Atlantic Network benthic monitoring 2016-2025", "US-ba70bab0", "PA VA",
         {"counts.csv": NPS + "750077", "loc.csv": NPS + "750076"})
def midn(f):
    c = pd.read_csv(f["counts.csv"], encoding="utf-8-sig", low_memory=False, dtype=str,
                    usecols=["Site_ID", "Event_date", "FAMILY", "GENUS", "Pupae_count"])
    s = pd.read_csv(f["loc.csv"], encoding="utf-8-sig", dtype=str)
    xy = {u: (float(x), float(y)) for u, x, y in zip(s.Site_ID, s.X_coordinate, s.Y_coordinate)}
    c["d"] = [_day(v) for v in c.Event_date]
    yield from _long(c, "Site_ID", "d",
                     lambda r: (_name(r.FAMILY), _name(r.GENUS), _count(r.Pupae_count) > 0), xy=xy)


@dataset("midn_legacy", "National Park Service Mid-Atlantic Network benthic monitoring 2009-2018", "US-f35679d9", "PA VA",
         {"data.zip": NPS + "677431"})
def midn_legacy(f):
    z = zipfile.ZipFile(f["data.zip"])
    def one(key):
        n = next(x for x in z.namelist() if x.endswith(".csv") and key in x)
        return pd.read_csv(io.BytesIO(z.read(n)), encoding="utf-8-sig", low_memory=False, dtype=str)
    c, s = one("Macroinvertebrate_Counts"), one("Site_Locations")
    xy = {u: (float(x), float(y)) for u, x, y in zip(s.Loc_Name, s.Long_NAD83_2011, s.Lat_NAD83_2011)}
    c["d"] = [_day(v, "%m/%d/%Y") for v in c.Start_Date]
    yield from _long(c, "Loc_Name", "d",
                     lambda r: (_name(r.FAMILY), _name(r.GENUS), _count(r.PUPAE_COUNT) > 0), xy=xy)


# Shenandoah NP's own monitoring since 1986 (DataStore 2317445, the 2026-03-09 export whose fish troutdata.py reads): 1,264 visits to 125 sites on the
# park's creeks, five a site on average. A visit's box samples, its D-net sample and their composite are one sample of the whole community; insects netted
# in the air (replicate 5) or reared (6) are not of the water that day. Taxa by the park's codes; its pupae were counted from 2014 ----------------------
@dataset("shen", "Shenandoah National Park aquatic insect monitoring 1986-2025", "US-cccbab3c", "VA", {"shen.zip": NPS + "756546"})
def shen(f):
    import benthic as B
    from pyproj import Transformer
    z = zipfile.ZipFile(f["shen.zip"])
    tab = lambda n, cols: pd.read_csv(z.open(next(x for x in z.namelist() if x.endswith(f"__{n}.txt"))), encoding="latin-1", low_memory=False, dtype=str, usecols=cols)
    c, v = tab("W_AISampling_data", ["SiteVisit_ID", "REPLICATE", "TAXON_CODE"]), tab("R_SiteVisits", ["SiteVisit_ID", "sDate", "SITEID"])
    names, s = tab("W_AIzdd_Taxa", ["TAXON_CODE", "Taxa_Name"]), tab("R_zdd_Sites", ["SiteID", "UTMX_E", "UTMY_N"]).dropna()
    p = tab("W_AI_Taxadata", ["SiteVisit_ID", "TAXON_NAME", "PUPAE"])
    xy = dict(zip(s.SiteID, zip(*Transformer.from_crs(26917, 4326, always_xy=True).transform(s.UTMX_E.astype(float).values, s.UTMY_N.astype(float).values))))
    name, at = dict(zip(names.TAXON_CODE, names.Taxa_Name)), {a: (b, _day(str(d).split(" ")[0], "%m/%d/%Y")) for a, b, d in zip(v.SiteVisit_ID, v.SITEID, v.sDate)}
    pupae = {}
    for a, n in p[p.PUPAE.map(_count) > 0][["SiteVisit_ID", "TAXON_NAME"]].itertuples(index=False):
        pupae.setdefault(a, set()).add(B._split(n))
    c = c[~c.REPLICATE.isin(["5", "6"])]
    for a, g in c.groupby("SiteVisit_ID", sort=False):
        site, day = at.get(a, (None, None))
        if site in xy and day is not None:
            taxa = {B._split(n) for n in g.TAXON_CODE.map(name).dropna()}
            yield *xy[site], day, [(*t, False) for t in sorted(taxa, key=str)] + [(*t, True) for t in sorted(pupae.get(a, ()), key=str)], True


# The Salmonfly Project's counts on the Upper Snake (September 12-26, 2023) and the Teton (September 20-29): six samples a site of ten kinds anglers
# know, typed from table 1 of its two reports with the sites' positions (data/insect_site_samples.csv, a row a site: the kinds found; the day is the
# middle of the round). Only what was found is said: a kind they didn't look for isn't missing. The Teton's Big Eddy has Bates Bridge's position in the
# report and is left out -------------------------------------------------------------------------------------------------
@dataset("sfp", "the Salmonfly Project", "WY-09b5bf31", "WY ID", {})
def sfp(f):
    t = pd.read_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "insect_site_samples.csv"))
    for r in t.itertuples():
        yield r.lon, r.lat, _day(r.day), [(*(x or None for x in v.split(":")), False) for v in r.found.split()], False


# Great Smoky Mountains NP 2023 vital-signs samples (DataStore 2302772): sample code = station + year, no day ----------
@dataset("grsm", "Great Smoky Mountains National Park macroinvertebrate monitoring 2023", "US-9d0c108d", "NC TN",
         {"grsm.xlsx": NPS + "700545"})
def grsm(f):
    import benthic as B, xlsxtable
    x = xlsxtable.tables(f["grsm.xlsx"], text=True)         # the venv has no openpyxl for pandas' read_excel
    loc, sp = x["Location Data"], x["Specimen Data"].dropna(subset=["NPS Sample Code"])
    xy = {str(n)[:6]: (float(lo), float(la)) for n, lo, la in zip(loc.STATION_NAME, loc.LON, loc.LAT)}
    # sampled 14 June to 2 August 2023; the file gives no day a sample, so each is dated the middle of that window
    for code, g in sp.groupby("NPS Sample Code"):
        lon, lat = xy.get(code[:6], (None, None))
        taxa = []
        for fam, name in zip(g.Family, g["Final Scientific Name"]):
            gf, gg = B._split(name)
            taxa.append((_name(fam) or gf, gg, False))
        if lon is not None:
            yield lon, lat, dt.datetime(int(code[-4:]), 7, 8), taxa, True


# NPS Klamath Network stream monitoring 2011-2022 (DataStore 2308836) ---------------------------------------------------
@dataset("klmn", "National Park Service Klamath Network stream monitoring 2011-2022", "CA-668298bf", "CA OR",
         {"inv.csv": NPS + "717496", "reaches.csv": NPS + "717499"})
def klmn(f):
    import benthic as B
    c = pd.read_csv(f["inv.csv"], low_memory=False, dtype=str,
                    usecols=["Reach_Code", "Start_Date", "Procedure", "Family", "Taxon", "Life_stage"])
    s = pd.read_csv(f["reaches.csv"], dtype=str)
    xy = {u: (float(x), float(y)) for u, x, y in zip(s.Reach_Code, s.X_Coord_DD, s.Y_Coord_DD) if x == x and y == y}
    c["d"] = [_day(v) for v in c.Start_Date]
    for (reach, d), g in c.groupby(["Reach_Code", "d"], sort=False):
        lon, lat = xy.get(reach, (None, None))
        taxa = []
        for fam, name, stage in zip(g.Family, g.Taxon, g.Life_stage):
            gf, gg = B._split(name)
            taxa.append((_name(fam) or gf, gg, str(stage).strip().lower().startswith("pup")))
        if d is not None and lon is not None:
            yield lon, lat, d, taxa, bool((g.Procedure == "KICK").any())

# EPA EMAP Mid-Atlantic streams 1993-96 (counts file carries its coordinates; a header of notes before the CSV) --------
@dataset("emap", "EPA EMAP Mid-Atlantic streams 1993-1996", "US-bb0231e3", "PA VA WV MD DE NJ NY",
         {"bencnt.txt": "https://archive.epa.gov/emap/archive-emap/web/txt/bencnt-4.txt"})
def emap(f):
    text = open(f["bencnt.txt"], encoding="latin-1").read()
    t = pd.read_csv(io.StringIO(text[text.index('"ABUND"'):]), dtype=str)
    t.columns = [c.strip() for c in t.columns]
    t["lat"], t["lon"] = pd.to_numeric(t.LAT_DD, errors="coerce"), pd.to_numeric(t.LON_DD, errors="coerce")
    t["d"] = [_day(v, "%m/%d/%Y") for v in t.DATE_COL]
    yield from _long(t, "STRM_ID", "d", lambda r: (_name(r.FAMILY), _name(r.GENUS), False))

# California streams BMI counts 1994-2016, compiled from SWAMP/CEDEN/SMC (KNB doi:10.5063/F10K26VR) ---------------------
@dataset("knb_ca", "California benthic invertebrate counts 1994-2016 (KNB, Simons et al.)", "CA-0ffb2dc1", "CA",
         {"counts.csv": "https://knb.ecoinformatics.org/knb/d1/mn/v2/object/"
                        "urn%3Auuid%3A0403d8fc-2ae0-4c92-bfb8-e3563d809270"})
def knb_ca(f):
    import benthic as B
    t = pd.read_csv(f["counts.csv"], low_memory=False, dtype=str,
                    usecols=["StationCode", "SampleDate", "FinalID", "CollectionMethodCode", "Latitude", "Longitude"])
    t["lat"], t["lon"] = pd.to_numeric(t.Latitude, errors="coerce"), pd.to_numeric(t.Longitude, errors="coerce")
    t["d"] = [_day(v, "%m/%d/%y") for v in t.SampleDate]
    for (station, d), g in t.groupby(["StationCode", "d"], sort=False):
        full = bool((~g.CollectionMethodCode.fillna("").isin(B.CEDEN_PART)).any())
        yield g.lon.iloc[0], g.lat.iloc[0], d, [B._split(n) + (False,) for n in g.FinalID], full

# GBIF: the museum, collection and survey specimens of mayflies, stoneflies, caddisflies and hellgrammites (Ephemeroptera,
# Plecoptera, Trichoptera, Megaloptera) with coordinates, inside the area's padded boxes. Preserved specimens and material
# samples only (the observers' records, iNaturalist's, give the hatch calendar its timing already). A specimen is presence
# only (a sample of one taxon, never whole-community): it can say a group lives near, never that it doesn't. One request
# a page of 300 records, PACE s apart, cached with the area's boxes for DAYS days. A tile with over GBIF_TILE records is cut
# in four: GBIF answers slower the deeper one pages (2026-12-29: the Smokies' one-degree tile holds 16,318, its later pages
# ran past every time limit, and the Smokies and western NC lost the source). A finished tile is kept, so a break costs one
# tile, not the box. GBIF dataset keys of the collections the inventory lists need no filter here.
GBIF = "https://api.gbif.org/v1/occurrence/search"
GBIF_ORDERS = (1225, 787, 1003, 1451)           # Ephemeroptera, Plecoptera, Trichoptera, Megaloptera
GBIF_BASIS = ("PRESERVED_SPECIMEN", "MATERIAL_SAMPLE", "MATERIAL_CITATION")
GBIF_TILE = 3000                                # records a tile may hold before it is cut in four


def _gbif_page(W, S, E, N, off, pace):
    q = [("taxonKey", k) for k in GBIF_ORDERS] + [("basisOfRecord", b) for b in GBIF_BASIS] + [
        ("hasCoordinate", "true"), ("hasGeospatialIssue", "false"), ("decimalLatitude", f"{S:.4f},{N:.4f}"),
        ("decimalLongitude", f"{W:.4f},{E:.4f}"), ("limit", 300), ("offset", off)]
    r = netfetch.fetch("GET", GBIF + "?" + urllib.parse.urlencode(q), tries=3, timeout=120, headers=UA)
    time.sleep(pace)
    return r.json()


def gbif(W, S, E, N, store, days, pace):
    """[(lon, lat, day, family, genus, pupa, dataset, uncertainty m)] inside the box (W, S, E, N), from the cache or GBIF."""
    d = os.path.join(store, "_files", "gbif")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "box_" + "_".join(f"{v:.3f}" for v in (W, S, E, N)) + ".json")
    if os.path.exists(p) and time.time() - os.path.getmtime(p) < days * 86400 and os.environ.get("REFRESH") != "1":
        return json.load(open(p))

    def refresh():
        rows, kept = [], os.path.join(d, "tiles")
        os.makedirs(kept, exist_ok=True)
        # one-degree tiles: a larger box's count alone can run past GBIF's time limit
        xs = [W + i for i in range(int(np.ceil(E - W)))] or [W]
        ys = [S + i for i in range(int(np.ceil(N - S)))] or [S]
        for x0 in xs:
            for y0 in ys:
                x1, y1 = min(x0 + 1, E), min(y0 + 1, N)
                tiles = [(x0, y0, x1, y1)]
                while tiles:
                    w0, s0, e0, n0 = tiles.pop()
                    t = os.path.join(kept, "_".join(f"{v:.4f}" for v in (w0, s0, e0, n0)) + ".json")
                    if os.path.exists(t) and time.time() - os.path.getmtime(t) < days * 86400 and os.environ.get(
                            "REFRESH") != "1":
                        rows += json.load(open(t))
                        continue
                    first = _gbif_page(w0, s0, e0, n0, 0, pace)
                    if first["count"] > GBIF_TILE and n0 - s0 > 0.01:
                        xm, ym = (w0 + e0) / 2, (s0 + n0) / 2
                        tiles += [(w0, s0, xm, ym), (xm, s0, e0, ym), (w0, ym, xm, n0), (xm, ym, e0, n0)]
                        continue
                    off, page, here = 0, first, []
                    while True:
                        for o in page["results"]:
                            here.append([o.get("decimalLongitude"), o.get("decimalLatitude"),
                                         (o.get("eventDate") or "")[:10], o.get("family"), o.get("genus"),
                                         str(o.get("lifeStage") or "").lower().startswith("pup"), o.get("datasetKey"),
                                         o.get("coordinateUncertaintyInMeters")])
                        off += 300
                        if page.get("endOfRecords") or off >= first["count"]:
                            break
                        page = _gbif_page(w0, s0, e0, n0, off, pace)
                    json.dump(here, open(t + ".tmp", "w"), separators=(",", ":"))
                    os.replace(t + ".tmp", t)
                    rows += here
        # a record on a tile's edge comes from both tiles: once
        seen, out = set(), []
        for r in rows:
            k = (r[0], r[1], r[2], r[3], r[4], r[6])
            if k not in seen:
                seen.add(k)
                out.append(r)
        tmp = p + ".tmp"
        json.dump(out, open(tmp, "w"), separators=(",", ":"))
        os.replace(tmp, p)
    netfetch.keep_old(p, refresh, "GBIF's insect specimen records")
    return json.load(open(p))


def read(bounds, states, store, days, pace, keep, each):
    """Call keep(rows, key, lon, lat, day, full) for every sample of every dataset inside the padded bounds `bounds` =
    (W, S, E, N) whose states match; each(what, fn) runs one dataset's read so a failure leaves only it out."""
    W, S, E, N = bounds
    for ds in DATASETS:
        if ds.states and not set(states) & set(ds.states):
            continue

        def one(ds=ds):
            for lon, lat, day, rows, full in ds.read(get(ds, store, days, pace)):
                if lon is not None and lat is not None and W <= lon <= E and S <= lat <= N:
                    keep(rows, ds.key, lon, lat, day, full)
        each(f"{ds.name}", one)

    def specimens():
        for lon, lat, day, fam, gen, pupa, _, unc in gbif(W, S, E, N, store, days, pace):
            d = _day(day)
            # a record whose own uncertainty is over 2 km is a county or a locality's centre, not a place on a creek
            if d is not None and lon is not None and lat is not None and not (unc and unc > 2000):
                keep([(_name(fam), _name(gen), bool(pupa))], "gbif", lon, lat, d, False)
    each("GBIF's insect specimens", specimens)
