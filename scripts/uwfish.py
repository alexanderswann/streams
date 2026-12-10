"""The University of Wyoming's Stream Species Dataset (v1.1.3, USGS ScienceBase, CC0): 40,490 fish sampling events in
Wyoming, Montana, eastern Idaho and the states around, 1800-2022, built from Wyoming Game & Fish's RiverStation survey
database, Montana FWP's, the Forest Service's and others', with a 0/1 column for each of 116 species (the sources audit,
2026-12-02: Wyoming's only open per-site record of every fish). A 1 is a species recorded in the sample; a 0 is "not
recorded", not an absence (the dataset's own words), so these are presence records: never a sign of no trout.

samples(bounds, area_u): one row per sampling event inside the map since troutspecies.RECORDS_SINCE: water (its GNIS
name or water body), year, species (common names, from the metadata's column definitions), geometry. The CSV and the
metadata are read once (ScienceBase's item; kept under NATIONAL, refreshed every DAYS days with the last good copy)."""
import os, re, time, xml.etree.ElementTree as ET
import pandas as pd, geopandas as gpd
from config import NATIONAL, CRS
import netfetch
from troutspecies import RECORDS_SINCE

ITEM = "https://www.sciencebase.gov/catalog/item/6644dcf4d34e1955f5a42a13"
DIR = f"{NATIONAL}/uw_stream_species"
DAYS = 365
UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
META = ("SampleNum", "GNIS_NAME", "Latitude", "Longitude", "Month", "Year", "Gear", "Database", "Party", "HUC6",
        "HUC12", "COMID", "FTYPE", "WATERBODY")


def _files():
    """Paths of the dataset's CSV and metadata XML, downloaded when missing or older than DAYS (ScienceBase's item
    names its files; the last good copies are kept)."""
    os.makedirs(DIR, exist_ok=True)
    ps = [f"{DIR}/streamspecies.csv", f"{DIR}/streamspecies.xml"]
    if all(os.path.exists(p) and time.time() - os.path.getmtime(p) < DAYS * 86400 for p in ps):
        return ps

    def refresh():
        files = netfetch.fetch("GET", ITEM, tries=3, timeout=120, headers=UA, params=dict(format="json")).json()["files"]
        want = {".csv": ps[0], ".xml": ps[1]}
        for f in files:
            ext = os.path.splitext(f["name"])[1].lower()
            if ext in want:
                r = netfetch.fetch("GET", f["url"], tries=3, timeout=900, headers=UA)
                open(want[ext] + ".tmp", "wb").write(r.content)
        for p in ps:
            os.replace(p + ".tmp", p)
    netfetch.keep_old(ps, refresh, "the University of Wyoming's stream species dataset")
    return ps


def _names(xml):
    """{column: common name} from the metadata's attribute definitions ("EB": "brook trout")."""
    out = {}
    for a in ET.parse(xml).getroot().iter("attr"):
        lab, d = (a.findtext("attrlabl") or "").strip(), (a.findtext("attrdef") or "").strip()
        m = re.match(r"(?i)presence \(1\) or absence \(0\) of\s+(.*)$", d) if lab and lab not in META else None
        if m:
            # "Yellowstone Cutthroat Trout Oncorhynchus clarkii bouveri", "Splake (hybrid)\tSalvelinus namaycush x
            # fontinalis", "CUT\tUnspecified Cutthroat Trout Oncorhynchus clarkii": the common name, without the
            # column's code, "(hybrid)" or the scientific name at the end
            parts = [x.strip() for x in m.group(1).split("\t") if x.strip()]
            s = parts[1] if len(parts) > 1 and re.fullmatch(r"[A-Z0-9]+", parts[0]) else parts[0] if parts else ""
            s = re.sub(r"\s+[A-Z][a-z]+ (?:x )?[a-z]+(?: (?:x )?[a-z]+)*\s*$", "", s)
            s = re.sub(r"(?i)\s*\([^)]*\)|^(?:unspecified|undifferentiated)\s+", "", s).strip()
            # (a mixed group, "... or hybrid Oncorhynchus", and a column with its code alone, "LSCH", left out)
            if s and not re.match(r"(?i)or\b|.*\bhybrid\b", s) and not re.fullmatch(r"[A-Z0-9]+", s):
                out[lab] = s.lower()
    return out


def samples(bounds, area_u):
    """See the module doc; empty where the dataset can't be read (a NOTE)."""
    import fishspecies
    try:
        csv, xml = _files()
        names = _names(xml)
        t = pd.read_csv(csv, low_memory=False)
    except Exception as e:          # noqa: BLE001
        print(f"NOTE: the University of Wyoming's stream species dataset not read ({netfetch._short(e)}); left out")
        return gpd.GeoDataFrame(dict(water=[], year=[], species=[]), geometry=[], crs=CRS)
    W, S, E, N = bounds
    t = t[(t.Longitude.between(W, E)) & (t.Latitude.between(S, N))
          & (pd.to_numeric(t.Year, errors="coerce") >= RECORDS_SINCE)]
    cols = [c for c in t.columns if c in names]
    sp = [", ".join(sorted({n for n in (fishspecies.name(names[c]) for c in cols if r[c] == 1) if n}))
          for _, r in t[cols].iterrows()]
    ok = lambda v: v.notna() & ~v.astype(str).str.strip().isin(["", "0", "nan"])
    water = t.GNIS_NAME.where(ok(t.GNIS_NAME), t["WATERBODY"].where(ok(t["WATERBODY"]), "") if "WATERBODY" in t else "")
    g = gpd.GeoDataFrame(dict(water=water.fillna("").astype(str).values, year=t.Year.astype(int).values, species=sp),
                         geometry=gpd.points_from_xy(t.Longitude, t.Latitude), crs=4326).to_crs(CRS)
    g = g[g.intersects(area_u) & (g.species != "")]
    return g.reset_index(drop=True)
