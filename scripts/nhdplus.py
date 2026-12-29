"""NHDPlus V2.1 flowlines and their value-added attributes from EPA's bulk files (2026-12-15).

The USGS WFS the pipeline read them from (api.water.usgs.gov/geoserver/wmadata/ows) answers HTTP 410, "permanently
removed". EPA and USGS publish the same dataset as 7z files per Vector Processing Unit (VPU) in EPA's Office of Water
data-commons bucket, listed at https://www.epa.gov/waterdata/get-nhdplus-national-hydrography-dataset-plus-data (the
bucket has no robots.txt; US government data). NHDPlus HR is no substitute: it has other ids, and the Natural Flows
model and every cached table here are keyed to V2's COMIDs.

A VPU is downloaded once, the first time a box touching it needs a table (about 80-250 MB), and kept as one
GeoPackage with the columns the pipeline reads, data/raw/_national/nhdplusv21_<VPU>.gpkg. The boxes' VPUs come from
NHDPlus's own boundary polygons (its global data, 87 MB once), and each file's newest version from the bucket's
listing, so a new area needs nothing added here.

  flowlines(boxes)    the flowlines of 02b_download_flow.py's nhdplus_v2.gpkg, in lon/lat
  paths(boxes)        the columns of flowlib.level_paths()'s nhdplus_v2_paths.csv
`boxes` are (west, south, east, north) in degrees; a line is taken when its bounds reach a box, as the WFS's bbox did.
"""
import os, re, glob, shutil, subprocess, tempfile
import numpy as np, pandas as pd, geopandas as gpd, pyogrio
from shapely.geometry import box
import netfetch
from config import NATIONAL

BUCKET = "https://dmap-data-commons-ow.s3.amazonaws.com/"
PREFIX = "NHDPlusV21/Data/"
MONTHS = (7, 8, 9, 10)                        # the EROM months kept (02b's dry season)
MIN_FREE_GB = 25

FLOW_COLS = ["comid", "gnis_name", "lengthkm", "ftype", "fcode", "streamorde", "streamcalc", "hydroseq", "divergence",
             "dnminorhyd", "dnhydroseq", "totdasqkm", "qe_ma"] + [f"{q}_{m:02d}" for m in MONTHS for q in ("qa", "qe")]
PATH_COLS = ["comid", "hydroseq", "levelpathi", "uplevelpat", "uphydroseq", "dnlevelpat", "dnhydroseq"]
INTS = ["comid", "streamorde", "streamcalc", "divergence", "fcode"]
_KEYS = []


def keys():
    """{file key: size} for every NHDPlus V2.1 file in EPA's bucket (listed once per process)."""
    if not _KEYS:
        found, token = {}, None
        while True:
            params = {"list-type": "2", "prefix": PREFIX}
            if token:
                params["continuation-token"] = token
            r = netfetch.fetch("GET", BUCKET, params=params, headers=netfetch.UA, timeout=120)
            found.update((k, int(s)) for k, s in re.findall(r"<Key>([^<]*)</Key>.*?<Size>(\d+)</Size>", r.text))
            m = re.search(r"<NextContinuationToken>([^<]+)", r.text)
            if not m:
                break
            token = m.group(1)
        _KEYS.append(found)
    return _KEYS[0]


def newest(pattern):
    """The key matching `pattern` (its one group: the file's version number) with the highest version."""
    hits = [(int(m.group(1)), k) for k in keys() for m in [re.search(pattern, k)] if m]
    if not hits:
        raise RuntimeError(f"no NHDPlus file matches {pattern!r} under {BUCKET}{PREFIX}")
    return max(hits)[1]


def unpack(path, patterns, into):
    """Unpack a 7z archive's members matching `patterns` into `into`."""
    tar = shutil.which("bsdtar") or (shutil.which("tar") if os.uname().sysname == "Darwin" else None)
    seven = shutil.which("7zz") or shutil.which("7z")
    if tar:
        cmd = [tar, "-xf", path, "-C", into] + [a for p in patterns for a in ("--include", p)]
    elif seven:
        cmd = [seven, "x", "-y", f"-o{into}", path] + ["-ir!" + os.path.basename(p) for p in patterns]
    else:
        raise RuntimeError(f"{os.path.basename(path)} is a 7z file: install bsdtar (libarchive-tools) or 7zip")
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)


def extract(key, patterns, into):
    """Download the archive `key` and unpack its members matching `patterns` into `into`."""
    if shutil.disk_usage(into).free < MIN_FREE_GB * 1e9:
        raise RuntimeError(f"less than {MIN_FREE_GB} GB free: NHDPlus files not downloaded")
    path, size = f"{into}/{os.path.basename(key)}", keys()[key]
    print(f"NHDPlus: downloading {os.path.basename(key)} ({size / 1e6:.0f} MB)", flush=True)
    for k in range(3):
        try:
            netfetch.urlretrieve(BUCKET + key, path)
            if os.path.getsize(path) != size:
                raise OSError(f"{os.path.basename(key)}: {os.path.getsize(path)} of {size} bytes")
            break
        except OSError:
            if k == 2:
                raise
            netfetch.wait(10 * (k + 1), BUCKET)
    unpack(path, patterns, into)
    os.remove(path)


def member(folder, name):
    """The one unpacked file called `name`, whatever its capitals."""
    hits = [p for p in glob.glob(f"{folder}/**/*", recursive=True) if os.path.basename(p).lower() == name.lower()]
    if len(hits) != 1:
        raise RuntimeError(f"NHDPlus: {len(hits)} files called {name} in the archive")
    return hits[0]


def table(path):
    """A .dbf or .shp with lower-case column names."""
    d = pyogrio.read_dataframe(path)
    d.columns = [c if c == "geometry" else c.lower() for c in d.columns]
    return d


def units(boxes, national=NATIONAL):
    """The VPUs ('01', '03W', '18' ...) whose NHDPlus boundary touches a box (and 1 km or so around it)."""
    path = f"{national}/nhdplusv21_units.gpkg"
    if not os.path.exists(path):
        os.makedirs(national, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=national) as tmp:
            extract(newest(r"/NHDPlusV21_NHDPlusGlobalData_(\d+)\.7z$"), ["*BoundaryUnit.*"], tmp)
            d = table(member(tmp, "BoundaryUnit.shp"))
            d = d[d.unittype.str.upper() == "VPU"][["unitid", "geometry"]]
            d.to_file(f"{tmp}/units.gpkg", driver="GPKG")
            os.replace(f"{tmp}/units.gpkg", path)
    d = gpd.read_file(path)
    area = gpd.GeoSeries([box(*b).buffer(0.01) for b in boxes], crs=d.crs)
    return sorted(set(d[d.intersects(area.union_all())].unitid))


def build(vpu, national=NATIONAL):
    """The VPU's GeoPackage (made once): its network flowlines with their VAA and EROM columns."""
    path = f"{national}/nhdplusv21_{vpu}.gpkg"
    if os.path.exists(path):
        return path
    os.makedirs(national, exist_ok=True)
    name = r"/NHDPlusV21_[A-Z]{2}_" + vpu + r"_%s_(\d+)\.7z$"
    with tempfile.TemporaryDirectory(dir=national) as tmp:
        extract(newest(name % "NHDSnapshot"), ["*NHDFlowline.[dps]*"], tmp)
        extract(newest(name % "NHDPlusAttributes"), ["*PlusFlowlineVAA.*"], tmp)
        extract(newest(name % "EROMExtension"), ["*EROM_MA0001.*"] + [f"*EROM_{m:02d}0001.*" for m in MONTHS], tmp)
        lines = table(member(tmp, "NHDFlowline.shp"))[["comid", "gnis_name", "lengthkm", "ftype", "fcode", "geometry"]]
        vaa = table(member(tmp, "PlusFlowlineVAA.dbf"))
        vaa = vaa[["comid", "streamorde", "streamcalc", "divergence", "dnminorhyd", "totdasqkm"]
                  + [c for c in PATH_COLS if c != "comid"]]
        # the network: the flowlines with value-added attributes (the WFS's nhdflowline_network)
        d = lines.merge(vaa.drop_duplicates("comid"), on="comid")
        # EROM: Q0001A is the runoff estimate (qa), Q0001E the gauge-adjusted one (qe)
        for file, cols in [("EROM_MA0001.DBF", {"q0001e": "qe_ma"})] + [
                (f"EROM_{m:02d}0001.DBF", {"q0001a": f"qa_{m:02d}", "q0001e": f"qe_{m:02d}"}) for m in MONTHS]:
            e = table(member(tmp, file))[["comid"] + list(cols)].rename(columns=cols)
            d = d.merge(e.drop_duplicates("comid"), on="comid", how="left")
        d["gnis_name"] = d.gnis_name.fillna("").str.strip().replace("", None)
        for c in INTS:
            d[c] = d[c].astype(np.int64)
        for c in ["hydroseq", "dnhydroseq", "uphydroseq", "levelpathi", "uplevelpat", "dnlevelpat", "dnminorhyd"]:
            d[c] = d[c].astype(float)
        d = gpd.GeoDataFrame(d, geometry=d.geometry.force_2d(), crs=lines.crs)
        d.to_file(f"{tmp}/vpu.gpkg", driver="GPKG", layer="flowlines")
        os.replace(f"{tmp}/vpu.gpkg", path)
    print(f"NHDPlus: VPU {vpu}, {len(d)} flowlines -> {path}", flush=True)
    return path


def _f32(a, way):
    """a as float32, rounded down (way -1) or up (way 1)."""
    a = np.asarray(a, float)
    f = a.astype(np.float32)
    return np.where((f - a) * way < 0, np.nextafter(f, np.float32(way * np.inf)), f)


def _read(boxes, national=NATIONAL):
    """The network flowlines touching each box, box by box, each line once (as the WFS queries joined up)."""
    files = [build(v, national) for v in units(boxes, national)]
    if not files:
        raise RuntimeError("no NHDPlus V2 unit covers these boxes")
    parts = []
    for w, s, e, n in boxes:
        for f in files:
            # by the line's own bounds, as the WFS did (a line whose bounds reach the box is in it); the file's
            # filter goes by the line itself, so it reads half a degree further out
            d = gpd.read_file(f, bbox=(w - 0.5, s - 0.5, e + 0.5, n + 0.5))
            x = d.bounds
            # both bounds as single-precision floats rounded outward, as the WFS's index held them (about a metre)
            parts.append(d[(_f32(x.minx, -1) <= _f32(e, 1)) & (_f32(x.maxx, 1) >= _f32(w, -1))
                           & (_f32(x.miny, -1) <= _f32(n, 1)) & (_f32(x.maxy, 1) >= _f32(s, -1))])
    d = pd.concat(parts, ignore_index=True).drop_duplicates("comid").reset_index(drop=True)
    return gpd.GeoDataFrame(d, geometry="geometry", crs=parts[0].crs)


def flowlines(boxes, national=NATIONAL):
    d = _read(boxes, national)[FLOW_COLS + ["geometry"]]
    # NAD83 lon/lat, taken as WGS 84 (a metre or two): the WFS answered the same coordinates for EPSG:4326
    return d.set_crs(4326, allow_override=True)


def paths(boxes, national=NATIONAL):
    return pd.DataFrame(_read(boxes, national)[PATH_COLS])
