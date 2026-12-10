"""The National Fish Habitat Partnership's 2010 community fish data (USGS ScienceBase, open): 19,974 whole-community
electrofishing samples, 1990-2008, from the states (VT Fish & Wildlife, NY DEC...), USGS NAWQA (the only public copy of
its fish samples since BioData went offline), EPA's EMAP and REMAP, the Little Tennessee Watershed Association and
others, every species with its count (the sources audit, 2026-12-02).

samples(bounds, area_u): one row per sample inside the map: source, water ("" : the data names no stream), year,
species (common names, wqpfish.common_name), geometry. SKIP: sources whose samples the map reads whole elsewhere (CT
DEP's: CT DEEP's layer; NC DENR's: the Water Quality Portal). The file is read once (kept under NATIONAL)."""
import os
import pandas as pd, geopandas as gpd, pyogrio
from config import NATIONAL, CRS
import netfetch

URL = ("https://www.sciencebase.gov/catalog/file/get/521519e0e4b06d85e095c50f?"
       "f=__disk__b1%2F2b%2F26%2Fb12b26b88556fe4380748d8bd606caa1fefc6d12")
PATH = f"{NATIONAL}/nfhp/NFHAP2010_Community_Fish_Data.gdb.zip"
UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
SKIP = ("CT DEP", "NCDENR")
NAMES = {"VT FWD": "VT Fish & Wildlife", "NY State DEC": "NY DEC", "NAWQA": "USGS NAWQA", "LTWA":
         "Little Tennessee Watershed Association", "western emap random": "EPA EMAP", "Mid-Atlantic": "EPA EMAP",
         "REMAP10 Cascade": "EPA REMAP"}


def _file():
    if os.path.exists(PATH):
        return PATH
    os.makedirs(os.path.dirname(PATH), exist_ok=True)

    def refresh():
        r = netfetch.fetch("GET", URL, tries=3, timeout=600, headers=UA)
        open(PATH + ".tmp", "wb").write(r.content)
        os.replace(PATH + ".tmp", PATH)
    netfetch.keep_old(PATH, refresh, "NFHP's 2010 community fish data")
    return PATH


def samples(bounds, area_u):
    """See the module doc; empty where the file can't be read (a NOTE)."""
    import fishspecies, wqpfish
    try:
        p = "zip://" + _file()
        d = pyogrio.read_dataframe(p, layer="Sample_Descriptions")
        f = pyogrio.read_dataframe(p, layer="Sampled_Fish", read_geometry=False)
    except Exception as e:          # noqa: BLE001
        print(f"NOTE: NFHP's 2010 community fish data not read ({netfetch._short(e)}); left out")
        return gpd.GeoDataFrame(dict(source=[], water=[], year=[], species=[]), geometry=[], crs=CRS)
    W, S, E, N = bounds
    d = d[d.LONG.between(W, E) & d.LAT.between(S, N) & ~d.SOURCE.isin(SKIP)]
    f = f[f.NFHAP_ID.isin(d.NFHAP_ID) & f.SCIENTIFIC.notna()]
    cn = {s: fishspecies.name(wqpfish.common_name(s)) for s in sorted(set(f.SCIENTIFIC.str.strip()))}
    sp = f.assign(cn=f.SCIENTIFIC.str.strip().map(cn)).dropna(subset=["cn"])
    sp = sp[sp.cn != ""].groupby("NFHAP_ID").cn.agg(lambda v: ", ".join(sorted(set(v))))
    d = d.assign(species=d.NFHAP_ID.map(sp).fillna(""), year=pd.to_datetime(d.SAMP_DATE, errors="coerce").dt.year,
                 source=d.SOURCE.map(lambda s: NAMES.get(s, s)))
    g = gpd.GeoDataFrame(d[["source", "year", "species"]].assign(water=""),
                         geometry=gpd.points_from_xy(d.LONG, d.LAT), crs=4326).to_crs(CRS)
    return g[g.intersects(area_u) & g.year.notna()].reset_index(drop=True)
