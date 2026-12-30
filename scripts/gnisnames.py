"""The names of streams by today's federal register of names (the Board on Geographic Names' GNIS), on NHD's lines.

NHD takes no new names since about August 2023, and carries some that the Board has replaced since. The register itself is
renewed every other month: one file a state, free (USGS, public domain). For the lines of a box (nhd_flowlines.gpkg, whose
`gnis_name` every later step reads):

  a newer name     where NHD's line carries the number (gnis_id) of a stream of the register whose name has changed, the line
                   takes the register's name of today. Not where the register calls the stream historical, nor where the number
                   is no stream's any more.
  a missing name   a stream of the register whose number no NHD line carries, and whose mouth lies at the lower end of unnamed
                   lines: the lines up from there to the point nearest its source take the name, when they come near the source
                   and are about as long as the way from mouth to source asks (place()). Never by the name alone.

Left as they are, and listed: a mouth far from any line, lines that carry another name, a source off the lines, and lines that two
streams of the register claim. A name with a word that the Board has struck from its register is never added (offensive()).

The Interior Department's 2022 replacement of names and what followed: https://www.usgs.gov/us-board-on-geographic-names.
"""
import io, os, re, shutil, time, zipfile
from collections import defaultdict
import numpy as np, pandas as pd, shapely
import netfetch
from config import NATIONAL

DIR = f"{NATIONAL}/gnis"
URL = "https://prd-tnm.s3.amazonaws.com/StagedProducts/GeographicNames/DomesticNames/DomesticNames_{}_Text.zip"
ALL_NAMES = "https://prd-tnm.s3.amazonaws.com/StagedProducts/GeographicNames/Topical/AllNames_National_Text.zip"      # every name a place ever had (24 MB)
UA = {"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}
DAYS = 30                  # the register's files are renewed every month or two
MOUTH_M = 100.0            # how far a mouth of the register may lie from the lower end of our line (330 ft; the register gives whole seconds)
SOURCE_M, SOURCE_SHARE = 100.0, 0.2       # how far off the lines the source may lie: this, or this share of mouth to source if more
LONGEST = 3.0              # the lines' length against the straight way from mouth to source, at the most
WATER = (460, 558, 334, 420, 428)      # NHD's streams, their lines through rivers and lakes, the links between lines, and pipes
_STRUCK = re.compile(r"squaw|\bsq_|\bnegro|nigger|chinam[ae]n|\bjaps?\b|\bdago\b|redskin|pickanin|dark(?:y|ey|ie)\b|half[- ]?breed|\bcoon ?dick|"
                     r"dead ?(?:injun|indian)|\binjun|\bsambo\b|\bwetback|\bkike\b", re.I)


def offensive(name):
    """Whether a name has a word the Board on Geographic Names has struck from names (or that is a slur beside them)."""
    return isinstance(name, str) and bool(_STRUCK.search(name))


def state_file(st):
    """The path of a state's file of the register (_file)."""
    return _file(f"DomesticNames_{st}_Text.zip", URL.format(st), f"the register of names, {st}")


def _file(name, url, what):
    """The path of a file of the register, renewed when the copy is older than DAYS (the older one stays when the server
    doesn't answer)."""
    p = f"{DIR}/{name}"
    if os.path.exists(p) and time.time() - os.path.getmtime(p) < DAYS * 86400:
        return p
    def fetch():
        os.makedirs(DIR, exist_ok=True)
        r = netfetch.fetch("GET", url, headers=UA, timeout=300)
        zipfile.ZipFile(io.BytesIO(r.content)).namelist()       # a whole file, not a page that says sorry
        with open(f"{p}.{os.getpid()}.tmp", "wb") as f:
            f.write(r.content)
        os.replace(f"{p}.{os.getpid()}.tmp", p)
    netfetch.keep_old(p, fetch, what)
    return p


def register(states):
    """The streams of the register in `states`: id, name, cls, lat, lon (mouth), slat, slon (source; NaN where it gives none).
    Rows of other classes come along with their class (a number that is a valley's now is no stream's)."""
    out = []
    for st in states:
        z = zipfile.ZipFile(state_file(st))
        t = pd.read_csv(io.StringIO(z.read(next(n for n in z.namelist() if n.lower().endswith(".txt"))).decode("utf-8-sig")), sep="|",
                        dtype=str, usecols=["feature_id", "feature_name", "feature_class", "prim_lat_dec", "prim_long_dec",
                                            "source_lat_dec", "source_long_dec"])
        out.append(t)
    t = pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["feature_id"])
    t = t.rename(columns=dict(feature_id="id", feature_name="name", feature_class="cls", prim_lat_dec="lat", prim_long_dec="lon",
                              source_lat_dec="slat", source_long_dec="slon"))
    t["id"] = pd.to_numeric(t.id, errors="coerce")
    for c in ("lat", "lon", "slat", "slon"):
        t[c] = pd.to_numeric(t[c], errors="coerce").replace(0.0, np.nan)       # 0: not known
    return t.dropna(subset=["id"]).astype({"id": int}).drop_duplicates("id").reset_index(drop=True)


def other_names(ids):
    """{number: the other names the register holds for it}: older names, among them those the Board has replaced, and other
    spellings. For the map's search alone, never to be shown (offensive())."""
    want, out = set(ids), defaultdict(list)
    z = zipfile.ZipFile(_file("AllNames_National_Text.zip", ALL_NAMES, "the register's older names"))
    with z.open(next(n for n in z.namelist() if n.lower().endswith(".txt"))) as f:
        for t in pd.read_csv(f, sep="|", dtype=str, encoding="utf-8-sig", quoting=3, chunksize=500_000,
                             usecols=["feature_id", "feature_name", "feature_name_official"]):
            t = t[t.feature_name_official.eq("Variant") & t.feature_name.notna()]
            i = pd.to_numeric(t.feature_id, errors="coerce")
            for k, n in zip(i[i.isin(want)], t.feature_name[i.isin(want)]):
                out[int(k)].append(n)
    return dict(out)


def historical(name):
    return "(historical)" in str(name)


def newer(ids, names, reg):
    """The names of today for lines with register numbers `ids` and NHD's `names`: {number: (NHD's name, today's)}, only
    where they differ."""
    today = reg[reg.cls.eq("Stream")].set_index("id").name
    out = {}
    for i, n in zip(ids, names):
        if i in today.index and isinstance(n, str) and i not in out:
            t = today.at[i]
            if t != n and not historical(t) and not offensive(t):
                out[int(i)] = (n, t)
    return out


def _one(geoms):
    """Each line as one piece (the longest of one in several)."""
    return np.array([max(g.geoms, key=lambda q: q.length) if g.geom_type == "MultiLineString" else g for g in geoms], dtype=object)


def place(geoms, ftypes, named, streams):
    """Which of the unnamed lines each stream of the register runs on.
    geoms: NHD's lines (metres, drawn downstream); ftypes; named: whether a line carries a name; streams: a table of id, name,
    mouth, source (points in the lines' metres; source None where unknown).
    Returns ({id: [line numbers]}, {id: why not})."""
    geoms = _one(geoms)
    ok = np.isin(np.asarray(ftypes), WATER) & ~np.asarray(named, dtype=bool)
    ends = lambda k: shapely.get_coordinates(shapely.get_point(geoms, k)).round(1)
    a, b = ends(0), ends(-1)
    into = defaultdict(list)                  # the lines that end at a point
    for i in range(len(geoms)):
        into[tuple(b[i])].append(i)
    tree = shapely.STRtree(geoms)
    found, why = {}, {}
    for r in streams.itertuples():
        near = tree.query(r.mouth, predicate="dwithin", distance=MOUTH_M)
        if not len(near):
            why[r.id] = "its mouth lies far from any line"
            continue
        if r.source is None or shapely.is_empty(r.source):
            why[r.id] = "the register gives no source"
            continue
        straight = r.mouth.distance(r.source)
        slack = max(SOURCE_M, SOURCE_SHARE * straight)
        best = None
        for m in near:
            if not ok[m] or shapely.Point(b[m]).distance(r.mouth) > MOUTH_M:
                continue
            # up from the mouth, over unnamed lines alone: each line's way back down to the mouth, and its length
            below, length, stack = {m: None}, {m: geoms[m].length}, [m]
            while stack:
                i = stack.pop()
                if length[i] > LONGEST * straight + SOURCE_M:
                    continue
                for j in into[tuple(a[i])]:
                    if ok[j] and j not in below:
                        below[j], length[j] = i, length[i] + geoms[j].length
                        stack.append(j)
            for i in below:
                d = geoms[i].distance(r.source)
                if best is None or d < best[0] - 0.5:
                    way, k = [], i
                    while k is not None:
                        way.append(k)
                        k = below[k]
                    # the way's length up to the point nearest the source; the last line only where the stream runs on a good part of it
                    part = geoms[i].length - geoms[i].project(r.source)
                    if len(way) > 1 and part < 0.2 * geoms[i].length:
                        way, part = way[1:], geoms[below[i]].length
                    best = (d, sum(geoms[k].length for k in way[1:]) + part, way)
        if best is None:
            why[r.id] = "the lines at its mouth carry another name" if any(not ok[m] for m in near) else "no line ends at its mouth"
        elif best[0] > slack:
            why[r.id] = "the lines up from its mouth do not reach its source"
        elif not max(straight - MOUTH_M - slack, straight / 2, MOUTH_M) <= best[1] <= LONGEST * straight + SOURCE_M:
            why[r.id] = "the lines from its mouth to its source are too long or too short"
        else:
            found[r.id] = best[2]
    claims = defaultdict(set)
    for q, way in found.items():
        for k in way:
            claims[k].add(q)
    for q in {q for c in claims.values() if len(c) > 1 for q in c}:
        found.pop(q, None)
        why[q] = "two streams of the register claim its lines"
    return found, why


# ---- one box's lines ----
PAD_M = 10_000             # NHD's lines are read this far past the box: a creek's mouth may lie in one box and its source in the next


def hu4_gpkg(hu):
    """The path of NHD's GeoPackage of a HU4 unit, fetched once (several hundred MB) and kept for every area."""
    z = f"{NATIONAL}/NHD_H_{hu}_HU4_GPKG.zip"
    out = f"{NATIONAL}/NHD_H_{hu}_HU4_GPKG.gpkg"
    if os.path.exists(out) and not os.path.exists(z):
        return out
    if not os.path.exists(z):
        url = f"https://prd-tnm.s3.amazonaws.com/StagedProducts/Hydrography/NHD/HU4/GPKG/NHD_H_{hu}_HU4_GPKG.zip"
        with netfetch.get(url, stream=True, timeout=600) as r:
            r.raise_for_status()
            with open(z, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
    with zipfile.ZipFile(z) as zf:
        name = next(n for n in zf.namelist() if n.endswith(".gpkg"))
        out = f"{NATIONAL}/{os.path.basename(name)}"
        if not os.path.exists(out):
            with zf.open(name) as a, open(out, "wb") as b:
                shutil.copyfileobj(a, b, 1 << 24)
    return out


def nhd_lines(region):
    """NHD's stream lines in and around a box, with their register numbers, from the HU4 packages 02_download_vectors.py read the
    box's lines from; the geometry is the box file's own (the same file and the same turn into the map's grid)."""
    import geopandas as gpd
    import pyogrio
    from config import CRS, REGIONS
    x0, y0, x1, y1 = REGIONS[region]["bbox"]
    box = tuple(gpd.GeoSeries([shapely.box(x0 - PAD_M, y0 - PAD_M, x1 + PAD_M, y1 + PAD_M).segmentize(1000)], crs=CRS).to_crs(4326).total_bounds)
    parts = []
    for hu in REGIONS[region]["hu4"]:
        d = pyogrio.read_dataframe(hu4_gpkg(hu), layer="NHDFlowline", bbox=box, columns=["permanent_identifier", "gnis_id", "gnis_name", "ftype"])
        parts.append(d.to_crs(CRS))
    fl = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=CRS).drop_duplicates("permanent_identifier").reset_index(drop=True)
    fl["geometry"] = fl.geometry.force_2d()
    fl["gid"] = pd.to_numeric(fl.gnis_id, errors="coerce").fillna(0).astype(int)
    return fl


def same_line(lines, asked):
    """For each of the lines `asked`, which of `lines` it is (-1: none): the middle point and the ends within half a metre (a file made
    on another machine differs by its map library's last digits)."""
    from scipy.spatial import cKDTree
    pts = lambda g: np.hstack([shapely.get_coordinates(shapely.line_interpolate_point(_one(g), k, normalized=True)) for k in (0.0, 0.5, 1.0)])
    if not len(lines) or not len(asked):
        return np.full(len(asked), -1)
    d, i = cKDTree(pts(lines)).query(pts(asked), distance_upper_bound=0.5)
    return np.where(np.isfinite(d), i, -1)


def todays(fl, reg, crs, box):
    """(the lines' names of today, a table of what was done: id, name, what (newer name / name added / left), why, nhd's name,
    mi, lat, lon). fl: nhd_lines(); reg: register(); box: the box's extent (what is left is told only for mouths in it)."""
    import geopandas as gpd
    name = np.array([n if isinstance(n, str) else None for n in fl.gnis_name], dtype=object)
    length, rows = fl.geometry.length.to_numpy(), []
    at = reg.set_index("id")
    for i, (old, new) in newer(fl.gid, name, reg).items():
        on = (fl.gid == i).to_numpy()
        name[on] = new
        rows.append((i, new, "newer name", "", old, length[on].sum() / 1609.344, at.lat.get(i), at.lon.get(i)))
    s = reg[reg.cls.eq("Stream") & ~reg.id.isin(set(fl.gid)) & reg.lat.notna() & reg.lon.notna()]
    x0, y0, x1, y1 = np.asarray(box) + np.array([-1, -1, 1, 1]) * PAD_M
    m = gpd.GeoSeries(gpd.points_from_xy(s.lon, s.lat), crs=4326, index=s.index).to_crs(crs)
    u = gpd.GeoSeries(gpd.points_from_xy(s.slon, s.slat), crs=4326, index=s.index).to_crs(crs)
    here = m.x.between(x0, x1) & m.y.between(y0, y1)
    s = s.assign(mouth=m, source=[p if ok else None for p, ok in zip(u, s.slon.notna() & s.slat.notna())])[here]
    never = s.name.map(lambda n: historical(n) or offensive(n))
    rows += [(r.id, r.name_, "left", "historical" if historical(r.name_) else "a word struck from the register", "", 0.0, r.lat, r.lon)
             for r in s[never].rename(columns={"name": "name_"}).itertuples()]
    s = s[~never]
    found, why = place(fl.geometry.values, fl.ftype.values, fl.gnis_name.notna().values, s)
    for r in s.rename(columns={"name": "name_"}).itertuples():
        way = found.get(r.id)
        if way:
            name[way] = r.name_
        rows.append((r.id, r.name_, "name added" if way else "left", why.get(r.id, ""), "", length[way].sum() / 1609.344 if way else 0.0, r.lat, r.lon))
    out = pd.DataFrame(rows, columns=["id", "name", "what", "why", "nhd_name", "mi", "lat", "lon"])
    p = gpd.GeoSeries(gpd.points_from_xy(out.lon, out.lat), crs=4326).to_crs(crs)
    return name, out[out.what.ne("left").to_numpy() | shapely.contains_xy(shapely.box(*box), p.x, p.y)].reset_index(drop=True)


def update(region, states):
    """Write today's names into the box's nhd_flowlines.gpkg, when any differs from those in it (the file keeps its date otherwise:
    crossbox.py works its links out again for a newer file); and the list of what was done to gnis_names.csv beside it."""
    import geopandas as gpd
    from config import CRS, REGIONS, raw_dir
    path = f"{raw_dir(region)}/nhd_flowlines.gpkg"
    fl = nhd_lines(region)
    name, did = todays(fl, register(states), CRS, REGIONS[region]["bbox"])
    box = gpd.read_file(path)
    at = same_line(fl.geometry.values, box.geometry.values)
    old = np.array([n if isinstance(n, str) else None for n in box.gnis_name], dtype=object)
    now = old.copy()
    now[at >= 0] = name[at[at >= 0]]
    known = (at >= 0).mean() if len(at) else 1.0
    changed = int((now != old).sum())
    if changed:
        box["gnis_name"] = now
        box.to_file(path + ".tmp.gpkg", driver="GPKG")
        os.replace(path + ".tmp.gpkg", path)
    did.to_csv(f"{raw_dir(region)}/gnis_names.csv", index=False)
    return did, changed, known


def former(regions):
    """{today's name: NHD's} for the streams of the boxes whose name is a newer one: the trout records and the states' lists still
    name them the old way (waternames.same_water)."""
    from config import raw_dir
    out = {}
    for r in regions:
        p = f"{raw_dir(r)}/gnis_names.csv"
        if os.path.exists(p):
            t = pd.read_csv(p)
            t = t[t.what.eq("newer name")]
            out.update(zip(t.name, t.nhd_name))
    return out
