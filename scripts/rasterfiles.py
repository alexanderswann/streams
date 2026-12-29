"""Raster files read at points: the values of any grid a source publishes as files, taken where the reaches are, without
a service that answers for points (2026-12-28; stored.py's image services, tiles and map pictures have readers of
their own). Registry rows of data/stored_layers.csv with how=raster (11g_stored.py):

  url     the file's address, or a pattern of several:
            {01..12}  {1991..2020}  {tmean,tmax}   every number or word in turn (the same braces twice: the same one in both)
            {w} {s} {e} {n}   the map's box in degrees; {w@3338} ... its bounds in that projection (EPSG number)
          Read as:
            .tif, .vrt, or anything marked #.tif   by range requests, only the blocks under the points (GDAL /vsicurl/)
            .zip or #.zip   the members `layer` names, each fetched by range from the archive (the whole archive only where
                            the server gives no ranges); a member over BIG is read in place, front to back
            anything else, or marked #whole   fetched whole (a WCS GetCoverage answer, a netCDF, a host that asks for few
                            requests)
  layer   for a zip: a pattern (regular expression) of the member names wanted; blank = every raster in it. For a file
          with several variables (netCDF): the variable's name after "::"
  where   "mosaic": the files are neighbouring tiles of one raster, one value a point; blank: each file is a grid of its own
  fields  for a file of many bands: "mean" (over all of them: days of a year) or "all" (each its own column); blank =
          the first band, and the note says so where there are more. "nodata=0" (after a ";"): a fill value the file
          itself doesn't name. "mostly=0": a value that may well stand on nearly every point (no change, in a grid of
          changes), looked at by hand

A class raster's names (<raster>.vat.dbf beside it in the archive) come along as "codes".

Values are taken from the cell a point lies in. A cell outside the data is NaN, never 0: the file's own NoData, the
one the row names, and the numbers no grid measures (FILLS) where the file names none; a point off the raster too. One
value on nearly every point is said in the note (one_value): it is how a fill that nobody named shows. A host that refuses
Claude's agents by name is not read (netfetch.check_refused; GDAL's requests don't pass netfetch.py by themselves).
"""
import os, re, io, struct, zlib, zipfile, tempfile, itertools, contextlib
import numpy as np
import netfetch

BIG = 400_000_000        # a zip member bigger than this (unpacked) isn't written out: read in place through GDAL
WINDOW = 40_000_000      # cells read at once: points close together in one window, else block by block
RASTER = re.compile(r"(?i)\.(tif|tiff|nc|asc|txt|img|vrt|grd|bil|flt|adf)$")
FILLS = (-9999.0, -99999.0, -32768.0, -2147483648.0, 1e20)     # (and anything past +-1e30) taken as no data in a file that names none
SAME = 0.95              # one value on this share of the points that have one is said in the note
GDAL = dict(GDAL_HTTP_USERAGENT="stream-analysis/0.1 (personal GIS project)", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
            GDAL_HTTP_TIMEOUT="300", AWS_NO_SIGN_REQUEST="YES")     # (a VRT may name its tiles as /vsis3/ of an open bucket)


# ---- the addresses ----
def expand(url, bbox=None):
    """[(url, name)] of a pattern: every combination of its braces, `name` the words that filled them ("" for none)."""
    if bbox is not None:
        w, s, e, n = bbox

        def edge(m):
            side, epsg = m.group(1), m.group(2)
            b = (w, s, e, n)
            if epsg:
                from rasterio.warp import transform_bounds
                b = transform_bounds(4326, int(epsg), *b, densify_pts=41)
                return f"{b['wsen'.index(side)]:.1f}"
            return f"{b['wsen'.index(side)]:.5f}"
        url = re.sub(r"\{([wsen])(?:@(\d+))?\}", edge, url)
    sets = {}
    for m in re.finditer(r"\{([^{}]+)\}", url):
        t = m.group(1)
        r = re.fullmatch(r"(\d+)\.\.(\d+)", t)
        if r:
            wide = len(r.group(1)) if r.group(1).startswith("0") else 0
            sets[t] = [str(i).zfill(wide) for i in range(int(r.group(1)), int(r.group(2)) + 1)]
        elif "," in t:
            sets[t] = [x.strip() for x in t.split(",")]
    out = []
    for pick in itertools.product(*sets.values()):
        u = url
        for t, v in zip(sets, pick):
            u = u.replace("{" + t + "}", v)
        out.append((u, "_".join(pick)))
    return out


def _path(url):
    """(the address without its mark, its ending in small letters)."""
    u, _, mark = url.partition("#")
    end = mark.lower() or os.path.splitext(u.split("?")[0])[1].lower()
    return u, end if end.startswith(".") else "." + end if end else ""


def _vsi(url):
    from urllib.parse import quote
    return f"/vsicurl?url={quote(url, safe='')}" if "?" in url else f"/vsicurl/{url}"


# ---- zip archives by range ----
class _Ranges(io.RawIOBase):
    """A remote file read by range requests, as a file object (zipfile reads the archive's table of contents with it)."""

    def __init__(self, url, ua):
        self.url, self.ua, self.at = url, ua, 0
        r = netfetch.fetch("GET", url, headers={**ua, "Range": "bytes=0-0"}, timeout=120, ok=lambda r: r.status_code in (200, 206), stream=True)
        r.close()
        m = re.search(r"/(\d+)$", r.headers.get("Content-Range", ""))
        self.size = int(m.group(1)) if r.status_code == 206 and m else None

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, to, whence=0):
        self.at = to if whence == 0 else self.at + to if whence == 1 else self.size + to
        return self.at

    def part(self, a, n):
        """The bytes a .. a + n (fewer at the end of the file)."""
        b = min(a + n, self.size)
        if b <= a:
            return b""
        r = netfetch.fetch("GET", self.url, headers={**self.ua, "Range": f"bytes={a}-{b - 1}"}, timeout=600,
                           ok=lambda r: r.status_code == 206 and len(r.content) == b - a)
        return r.content

    def readinto(self, buf):
        got = self.part(self.at, len(buf))
        buf[:len(got)] = got
        self.at += len(got)
        return len(got)


def member(f, i):
    """One member's bytes, by one range request: its local header (its length is only known there) and its data."""
    raw = f.part(i.header_offset, 30 + len(i.filename.encode()) + 4096 + i.compress_size)
    if raw[:4] != b"PK\x03\x04":
        raise netfetch.FetchError(f"{i.filename}: not where the archive's table of contents says")
    at = 30 + sum(struct.unpack("<HH", raw[26:30]))
    data = raw[at:at + i.compress_size]
    if len(data) < i.compress_size:
        data += f.part(i.header_offset + len(raw), i.compress_size - len(data))
    out = data if i.compress_type == zipfile.ZIP_STORED else zlib.decompressobj(-15).decompress(data)
    if len(out) != i.file_size or zlib.crc32(out) != i.CRC:
        raise netfetch.FetchError(f"{i.filename}: came damaged")
    return out


@contextlib.contextmanager
def _held(data, end):
    """Bytes as a file on disk for GDAL (its netCDF driver takes no other)."""
    fd, p = tempfile.mkstemp(suffix=end)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        yield p
    finally:
        os.remove(p)


def _names(z, want):
    rx = re.compile(want) if want else None
    return sorted((i for i in z.infolist() if not i.is_dir() and "__MACOSX" not in i.filename
                   and (rx.search(i.filename) if rx else RASTER.search(i.filename))), key=lambda i: i.filename)


CODES = 20_000           # rows of a class raster's own table of names that are kept


def _legend(data):
    """The records of a raster's value attribute table (.vat.dbf)."""
    import pyogrio
    with _held(data, ".dbf") as p:
        return pyogrio.read_dataframe(p, read_geometry=False).head(CODES).to_dict("records")


def files(row, bbox, ua, codes):
    """(name, a context manager giving the path GDAL opens, the variable) of every raster of the row, one at a time; the
    names of its classes are added to `codes`."""
    want, _, var = row.get("layer", "").strip().partition("::")
    got = expand(row["url"].strip(), bbox)
    for url, filled in got:
        u, end = _path(url)
        netfetch.check_refused(u)
        stem = re.sub(r"[^\w.-]", "_", os.path.basename(u.split("?")[0]))
        if end == ".zip":
            f = _Ranges(u, ua)
            if f.size is None:                              # no ranges: the archive itself, once
                data = netfetch.fetch("GET", u, headers=ua, timeout=1800).content
                z, take = zipfile.ZipFile(io.BytesIO(data)), None
            else:
                z = zipfile.ZipFile(io.BufferedReader(f, 1 << 18))
                take = f
            members = _names(z, want)
            if not members:
                raise netfetch.FetchError(f"{stem}: no member named {want or 'as a raster'}")
            for i in members:
                nm = os.path.splitext(os.path.basename(i.filename))[0]
                vat = next((x for x in z.infolist() if x.filename.lower() == f"{i.filename.lower()}.vat.dbf"), None)
                if vat is not None and not codes:
                    codes += _legend(member(take, vat) if take is not None else z.read(vat))
                if take is not None and i.file_size > BIG:
                    yield nm, contextlib.nullcontext(f"/vsizip/{{{_vsi(u)}}}/{i.filename}"), var
                else:
                    ext = os.path.splitext(i.filename)[1].lower()
                    yield nm, _held(member(take, i) if take is not None else z.read(i), ext if ext != ".txt" else ".asc"), var
        elif end in (".tif", ".tiff", ".vrt"):
            yield filled or os.path.splitext(stem)[0], contextlib.nullcontext(_vsi(u)), var
        else:
            r = netfetch.fetch("GET", u, headers=ua, timeout=1800, ok=lambda r: r.ok and not r.content[:200].lstrip().startswith((b"<?xml", b"<html", b"<!DOC")))
            kind = ".nc" if r.content[:3] == b"CDF" or r.content[1:4] == b"HDF" else ".tif"
            yield filled or stem, _held(r.content, kind), var


# ---- values ----
def _mean(a):
    """Over the first axis, of the values there are; NaN where there is none."""
    n = np.isfinite(a).sum(axis=0)
    return np.where(n > 0, np.nansum(a, axis=0) / np.maximum(n, 1), np.nan)


def options(fields):
    """("mean", "all" or "", the NoData value named or None, the value said to be common or None) of a row's `fields`."""
    said = [x.strip().lower() for x in str(fields).split(";") if x.strip()]
    num = lambda k: next((float(x.split("=")[1]) for x in said if x.startswith(k)), None)
    return next((x for x in said if x in ("mean", "all")), ""), num("nodata="), num("mostly=")


def one_value(cols, usual=None, share=SAME):
    """What a fill value nobody named looks like: "0 on 98% of the points" where one number stands on nearly all of them."""
    for c in cols:
        v = np.asarray(c, dtype=float)
        v = v[np.isfinite(v)]
        if len(v) >= 20:
            x, n = np.unique(v, return_counts=True)
            if n.max() >= share * len(v) and x[n.argmax()] != usual:
                return f"one value, {x[n.argmax()]:g}, on {n.max():,} of {len(v):,} points"
    return ""


def _bands(src, mode):
    return [1] if mode not in ("mean", "all") else list(range(1, src.count + 1))


def _stack(path, var, src):
    """A reader of windows of a netCDF variable (days x rows x columns) for all of its days at once, or None where the file is
    no such stack. GDAL unpacks a whole compressed chunk for each band: 1,024 days of SNAP's rain on snow for every single
    day (2026-12-28: minutes for 50 days, and 12,781 to read; the netCDF library reads them all in 23 s)."""
    try:
        import netCDF4
        d = netCDF4.Dataset(path)
        v = d[var]
    except (ImportError, OSError, IndexError):
        return None
    if v.shape != (src.count, src.height, src.width):
        return None
    v.set_auto_scale(False)
    y = d.variables.get(v.dimensions[1])
    up = y is not None and len(y) > 1 and float(y[0]) < float(y[-1])         # stored from the south up: GDAL turns it over

    def read(win):
        r0, c0, h, w = int(win.row_off), int(win.col_off), int(win.height), int(win.width)
        rows = slice(src.height - r0 - h, src.height - r0) if up else slice(r0, r0 + h)
        a = np.ma.masked_invalid(v[:, rows, c0:c0 + w])
        return a[:, ::-1] if up else a
    return read


def values(src, pts, mode="", nodata=None, stack=None):
    """An open raster's values at (lon, lat) points: an array points x columns (1, or a column a band with mode "all").
    `stack`: _stack()'s reader of all bands, for a netCDF of days."""
    import rasterio
    from rasterio.windows import Window
    from rasterio.warp import transform
    P = np.asarray(pts, dtype=float).reshape(-1, 2)
    left, bottom, right, top = src.bounds
    crs = src.crs
    if crs is None:                                          # a plain ASCII grid: in degrees when its edges can only be that
        if not (-181 <= left < right <= 361 and -91 <= bottom < top <= 91):
            raise ValueError("the raster names no projection")
        crs = rasterio.crs.CRS.from_epsg(4326)
    x, y = transform(4326, crs, P[:, 0], P[:, 1]) if crs != rasterio.crs.CRS.from_epsg(4326) else (P[:, 0], P[:, 1])
    x = np.asarray(x, dtype=float)
    if crs.is_geographic and right > 180:                    # longitudes counted on past 180 (PRISM's Alaska: 172 to 237)
        x = np.where(x < left, x + 360, x)
    c, r = ~src.transform * (np.asarray(x), np.asarray(y))
    c, r = np.floor(c), np.floor(r)
    ok = np.isfinite(c) & np.isfinite(r) & (c >= 0) & (r >= 0) & (c < src.width) & (r < src.height)
    bands = _bands(src, mode)
    out = np.full((len(P), len(bands) if mode == "all" else 1), np.nan)
    if not ok.any():
        return out
    idx = np.flatnonzero(ok)
    c, r = np.where(ok, c, 0).astype(int), np.where(ok, r, 0).astype(int)

    scale, offset = (np.array(x)[[b - 1 for b in bands]][:, None] for x in (src.scales, src.offsets))     # (asked once: a list
                                                                                 # made anew each time, of 12,781 days)
    def take(win, which):
        """The values of the points `which`, all inside the window."""
        a = stack(win) if stack else src.read(bands, window=win, masked=True)
        v = np.ma.filled(a[:, r[which] - win.row_off, c[which] - win.col_off].astype("float64"), np.nan)      # bands x points
        for x in ([nodata] if nodata is not None else []) + (list(FILLS) if src.nodata is None else []):
            v[v == x] = np.nan
        v[np.abs(v) > 1e30] = np.nan
        v = v * scale + offset
        if mode == "all":
            out[which] = v.T
        else:
            out[which, 0] = _mean(v)

    r0, r1, c0, c1 = r[idx].min(), r[idx].max() + 1, c[idx].min(), c[idx].max() + 1
    if (r1 - r0) * (c1 - c0) * len(bands) <= WINDOW:
        take(Window(c0, r0, c1 - c0, r1 - r0), idx)
        return out
    bh, bw = src.block_shapes[0]
    bh = max(bh, min(256, src.height)) if bw >= src.width else bh                 # (strips: a few hundred lines at a time)
    if bw >= src.width:                                                           # ... and only the columns wanted
        for k in np.unique(r[idx] // bh):
            w = idx[r[idx] // bh == k]
            a0, a1 = c[w].min(), c[w].max() + 1
            take(Window(a0, k * bh, a1 - a0, min(bh, src.height - k * bh)), w)
        return out
    block = (r[idx] // bh) * (src.width // bw + 1) + c[idx] // bw                   # front to back, as the file lies
    for k in np.unique(block):
        w = idx[block == k]
        rb, cb = r[w[0]] // bh, c[w[0]] // bw
        take(Window(cb * bw, rb * bh, min(bw, src.width - cb * bw), min(bh, src.height - rb * bh)), w)
    return out


def sample(row, pts, bbox, ua):
    """{"names": [column], "values": [[a value or None a point] a column], "note": what was left out} of a how=raster row."""
    import rasterio
    mosaic, (mode, nodata, usual) = row.get("where", "").strip().lower() == "mosaic", options(row.get("fields", ""))
    names, cols, seen, more, fails, codes = [], [], 0, 0, [], []
    total = np.full((len(pts), 1), np.nan)
    it = files(row, bbox, ua, codes)
    with rasterio.Env(**GDAL):
        while True:
            nm = "?"
            try:
                nm, held, var = next(it)
            except StopIteration:
                break
            seen += 1
            try:
                with held as p:
                    q = f'NETCDF:"{p}":{var}' if var else p
                    with rasterio.open(q) as src:
                        if src.count == 0 and src.subdatasets:
                            raise ValueError(f"several variables, none named: {', '.join(s.rsplit(':', 1)[-1] for s in src.subdatasets[:6])}")
                        v = values(src, pts, mode, nodata, _stack(p, var, src) if var and mode in ("mean", "all") and src.count > 1 else None)
                        more = max(more, src.count if mode not in ("mean", "all") else 0)
            except Exception as e:                       # noqa: BLE001 (one damaged file is named, the rest are read)
                fails.append(f"{nm}: {type(e).__name__} {str(e)[:80]}")
                if len(fails) >= 5 and len(fails) == seen:
                    raise netfetch.FetchError(f"the first {seen} rasters could not be read: {fails[0]}") from e
                continue
            if mosaic:
                total = np.where(np.isfinite(total), total, v[:, :1])
            else:
                for k in range(v.shape[1]):
                    names.append(nm + (f"_b{k + 1:02d}" if v.shape[1] > 1 else ""))
                    cols.append(v[:, k])
    if mosaic:
        names, cols = ["value"], [total[:, 0]]
    if seen and len(fails) == seen:
        raise netfetch.FetchError(f"no raster of it could be read: {fails[0]}")
    note = (f"{len(fails)} of {seen} rasters not read ({'; '.join(fails[:3])}); " if fails else "") + \
           (f"only the first band of {more}; " if more > 1 else "")
    note += one_value(cols if len(cols) == 1 else [_mean(np.array(cols, dtype=float))], usual) if cols else ""
    dup = {}
    for k, n in enumerate(names):                        # (two members of one name in different folders)
        dup[n] = dup.get(n, 0) + 1
        if dup[n] > 1:
            names[k] = f"{n}_{dup[n]}"
    return dict(names=names, files=seen, note=note.strip("; "), codes=[{k: v if v is None or isinstance(v, str) else float(v) if
                                                                        isinstance(v, (float, np.floating)) else int(v) if isinstance(v, (int, np.integer))
                                                                        else str(v) for k, v in c.items()} for c in codes],
                values=[[None if not np.isfinite(x) else float(f"{x:.6g}") for x in c] for c in cols])
