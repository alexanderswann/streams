"""Vector tiles for the area maps (tiles.py): a Mapbox Vector Tile encoder and a PMTiles v3 writer, with nothing
beyond numpy and shapely. (GDAL's PMTiles driver, through pyogrio, writes one layer per file and has no per-feature zoom
range; it reads these files back in the checks.)
  ts = TileSet(maxzoom=13)
  ts.add_layer("streams", geoms_lonlat, props, minzoom=array_or_int, simplify=2.0, ids=array)
  ts.write_pmtiles(path)                          # gzip-compressed MVT, one file, read by HTTP range requests
  write_pmtiles(path, {(z, x, y): bytes}, tile_type=0)   # any gzip bytes keyed by tile (the popups' details)
Tiles are 512 px in MapLibre's sense, extent 4096: zoom z is MapLibre's zoom z (the zoom of 256 px tiles, and of the maps' links, is z + 1). Each
tile's piece of a feature is clipped (with a buffer) from its piece in the parent tile, then simplified (Douglas-Peucker,
`simplify` tile units; none at the layer's last zoom), quantized and encoded as MVT commands. Polygons: exterior rings
clockwise in tile space (y down), holes the other way. Identical tiles are stored once."""
import gzip, json, math, struct
import numpy as np
import shapely

EXTENT = 4096
R = 6378137.0
HALF = math.pi * R                                    # half the world's width in web mercator metres


# ---------------------------------------------------------------- protobuf bits
def varint(v):
    out = bytearray()
    while v > 0x7F:
        out.append((v & 0x7F) | 0x80); v >>= 7
    out.append(v)
    return bytes(out)


def varints(a):
    """numpy uint64 array -> the concatenated varints (bytes) and each value's byte length."""
    a = np.asarray(a, dtype=np.uint64)
    if a.size == 0:
        return b"", np.zeros(0, np.int64)
    nb = np.ones(a.size, np.int64)
    for k in range(1, 10):
        nb += a >= (np.uint64(1) << np.uint64(7 * k))
    total = int(nb.sum())
    out = np.empty(total, np.uint8)
    start = np.concatenate([[0], np.cumsum(nb)[:-1]])
    for k in range(int(nb.max())):
        m = nb > k
        byte = ((a[m] >> np.uint64(7 * k)) & np.uint64(0x7F)).astype(np.uint8)
        byte |= np.where(nb[m] > k + 1, 0x80, 0).astype(np.uint8)
        out[start[m] + k] = byte
    return out.tobytes(), nb


def field(num, wt, payload):
    return varint((num << 3) | wt) + payload


def ldelim(num, b):
    return varint((num << 3) | 2) + varint(len(b)) + b


def zz(a):
    a = np.asarray(a, np.int64)
    return ((a << 1) ^ (a >> 63)).astype(np.uint64)


def value_bytes(v):
    if isinstance(v, bool):
        return field(7, 0, varint(int(v)))
    if isinstance(v, (int, np.integer)):
        v = int(v)
        return field(5, 0, varint(v)) if v >= 0 else field(6, 0, varint((v << 1) ^ (v >> 63)))
    if isinstance(v, (float, np.floating)):
        v = float(v)
        if v == int(v) and abs(v) < 2 ** 53:
            return value_bytes(int(v))
        return field(3, 1, struct.pack("<d", v))
    return ldelim(1, str(v).encode())


# ---------------------------------------------------------------- projection
def to_merc(geoms):
    def f(c):
        x = c[:, 0] * (HALF / 180.0)
        lat = np.clip(c[:, 1], -85.05112878, 85.05112878)
        y = np.log(np.tan(np.pi / 4 + np.radians(lat) / 2)) * R
        return np.column_stack([x, y])
    return shapely.transform(geoms, f)


def tile_size(z):
    return 2 * HALF / (1 << z)


# ---------------------------------------------------------------- geometry per tile
def encode_geoms(geoms, kind, tx, ty, z, buf):
    """geoms (web mercator, clipped and simplified), one tile per entry (tx, ty arrays): quantize and encode as MVT
    geometry. Returns each entry's geometry bytes, or None where nothing is left to draw."""
    n = len(geoms)
    ts = tile_size(z)
    x0 = -HALF + tx * ts
    y1 = HALF - ty * ts
    parts, pidx = shapely.get_parts(geoms, return_index=True)
    want = {1: 0, 2: 1, 3: 3}[kind]                   # Point, LineString, Polygon
    keep = shapely.get_type_id(parts) == want
    parts, pidx = parts[keep], pidx[keep]
    if kind == 3:
        rings, ridx = shapely.get_rings(parts, return_index=True)
        is_ext = np.r_[True, ridx[1:] != ridx[:-1]]     # a polygon's first ring is its exterior
        pidx = pidx[ridx]
        parts = rings
    coords, cidx = shapely.get_coordinates(parts, return_index=True)
    # tile units
    X = np.rint((coords[:, 0] - x0[pidx[cidx]]) * (EXTENT / ts)).astype(np.int64)
    Y = np.rint((y1[pidx[cidx]] - coords[:, 1]) * (EXTENT / ts)).astype(np.int64)
    if kind == 1:                                     # a point less than half a unit from the right or bottom edge
        X = np.where(X == EXTENT, EXTENT - 1, X)      # rounds to EXTENT, outside the tile MapLibre draws it in
        Y = np.where(Y == EXTENT, EXTENT - 1, Y)
    if kind == 3:
        # drop the closing point of each ring
        last = np.r_[cidx[1:] != cidx[:-1], True]
        X, Y, cidx = X[~last], Y[~last], cidx[~last]
    if kind != 1:
        # drop repeated points within a part
        dup = np.r_[False, (X[1:] == X[:-1]) & (Y[1:] == Y[:-1]) & (cidx[1:] == cidx[:-1])]
        X, Y, cidx = X[~dup], Y[~dup], cidx[~dup]
    if kind == 2:
        # a line shorter than a tile unit (a reach of 1 m) is kept as a one-unit stub, drawn as a dot as the page drew it
        c1 = np.bincount(cidx, minlength=len(parts)) == 1
        if c1.any():
            at = np.flatnonzero(c1[cidx])
            X = np.insert(X, at + 1, X[at] + 1); Y = np.insert(Y, at + 1, Y[at]); cidx = np.insert(cidx, at + 1, cidx[at])
    # points per part, and parts too short to draw
    cnt = np.bincount(cidx, minlength=len(parts))
    minpts = {1: 1, 2: 2, 3: 3}[kind]
    good = cnt >= minpts
    if kind == 3:
        # ring orientation: shoelace in tile space (y down); exterior > 0 (clockwise on screen)
        xs, ys = X.astype(np.float64), Y.astype(np.float64)
        starts = np.r_[0, np.cumsum(cnt)[:-1]]
        last_of = np.r_[cidx[1:] != cidx[:-1], True] if len(cidx) else np.zeros(0, bool)
        nxt = np.arange(1, len(X) + 1)
        nxt[last_of] = starts[cidx[last_of]]
        if len(X):
            nxt = np.minimum(nxt, len(X) - 1)
        area2 = np.bincount(cidx, weights=xs * ys[nxt] - xs[nxt] * ys, minlength=len(parts)) if len(X) else np.zeros(len(parts))
        good &= area2 != 0
        # a polygon whose exterior is gone loses its holes too (rings of one polygon are consecutive, exterior first)
        grp = np.cumsum(is_ext) - 1
        ext_good = good[is_ext]
        good &= ext_good[grp]
        flip = np.where(is_ext, area2 < 0, area2 > 0)
    keep_pts = good[cidx]
    X, Y, cidx = X[keep_pts], Y[keep_pts], cidx[keep_pts]
    if not len(X):
        return [None] * n
    # reverse the points of rings with the wrong orientation
    if kind == 3 and flip[good].any():
        order = np.arange(len(X))
        cstart = np.r_[0, np.flatnonzero(cidx[1:] != cidx[:-1]) + 1]
        cend = np.r_[cstart[1:], len(X)]
        for s, e in zip(cstart, cend):
            if flip[cidx[s]]:
                order[s:e] = order[s:e][::-1]
        X, Y = X[order], Y[order]
    # deltas: the cursor runs on through a feature's parts, from (0, 0) at its start
    ent = pidx[cidx]                                  # the entry (feature-tile) of each point
    dX = np.diff(X, prepend=0); dY = np.diff(Y, prepend=0)
    fstart = np.r_[True, ent[1:] != ent[:-1]]
    dX[fstart] = X[fstart]; dY[fstart] = Y[fstart]
    pstart = np.r_[True, cidx[1:] != cidx[:-1]]
    pend = np.r_[cidx[1:] != cidx[:-1], True]
    # the command stream: each point's dx dy, with MoveTo / LineTo / ClosePath between (sent: its entry)
    npts_part = np.bincount(cidx, minlength=len(parts))
    if kind == 1:
        # one MoveTo(count) per entry, then all its points
        ecount = np.bincount(ent, minlength=n)
        seq = np.empty(len(X) * 2 + fstart.sum(), np.uint64)
        sent = np.empty(len(seq), np.int64)
        pos = np.arange(len(X)) * 2 + np.cumsum(fstart)
        seq[pos] = zz(dX); seq[pos + 1] = zz(dY)
        sent[pos] = ent; sent[pos + 1] = ent
        cpos = pos[fstart] - 1
        seq[cpos] = (1 | (ecount[ent[fstart]] << 3)).astype(np.uint64)
        sent[cpos] = ent[fstart]
    else:
        # MoveTo(1) before a part's first point, LineTo(n-1) before its second, ClosePath after a ring
        # positions: each point takes 2; +1 before part start (MoveTo); +1 before second point (LineTo); +1 after ring end
        second = np.r_[False, pstart[:-1]] & ~pstart
        before = pstart.astype(np.int64) + second.astype(np.int64)
        after = (pend & (kind == 3)).astype(np.int64)
        pos = np.arange(len(X)) * 2 + np.cumsum(before) + np.r_[0, np.cumsum(after)[:-1]]
        L = len(X) * 2 + before.sum() + after.sum()
        seq = np.empty(L, np.uint64); sent = np.empty(L, np.int64)
        seq[pos] = zz(dX); seq[pos + 1] = zz(dY); sent[pos] = ent; sent[pos + 1] = ent
        mpos = pos[pstart] - 1
        seq[mpos] = np.uint64(9); sent[mpos] = ent[pstart]
        lpos = pos[second] - 1
        nl = npts_part[cidx[second]] - 1
        seq[lpos] = (2 | (nl << 3)).astype(np.uint64); sent[lpos] = ent[second]
        if kind == 3:
            cpos = pos[pend] + 2
            seq[cpos] = np.uint64(15); sent[cpos] = ent[pend]
    data, nb = varints(seq)
    boff = np.r_[0, np.cumsum(nb)]
    res = [None] * n
    es = np.r_[0, np.flatnonzero(sent[1:] != sent[:-1]) + 1]
    ee = np.r_[es[1:], len(sent)]
    for s, e in zip(es, ee):
        res[sent[s]] = data[boff[s]:boff[e]]
    return res


def join_lines(f, tx, ty, pieces, alike, ok):
    """add_layer(merge): the pieces (their feature f and tile tx, ty) of one tile and one `alike` as one piece, its
    lines joined where two of them (and no third) meet. The first feature stands for the others: their props are the
    same. Drawn, they look as they did, but for the round ends that lay double at every joint."""
    f, tx, ty, pieces, alike = f[ok], tx[ok], ty[ok], pieces[ok], alike[ok]
    _, first, grp = np.unique(np.stack([tx, ty, alike]), axis=1, return_index=True, return_inverse=True)
    parts, src = shapely.get_parts(pieces, return_index=True)
    line = shapely.get_type_id(parts) == 1                      # (a clip can leave a point on the tile's edge)
    g = np.ravel(grp)[src[line]]
    o = np.argsort(g, kind="stable")
    has = np.unique(g)
    out = shapely.line_merge(shapely.multilinestrings(parts[line][o], indices=np.searchsorted(has, g[o])))
    first = first[has]
    return f[first], tx[first], ty[first], out


# ---------------------------------------------------------------- tile set
class TileSet:
    def __init__(self, maxzoom=13, minzoom=5):
        self.maxzoom, self.minzoom = maxzoom, minzoom
        self.tiles = {}                                # (z, x, y) -> list of layer bytes
        self.layers_meta = []
        self.bounds = [180, 90, -180, -90]

    def add_layer(self, name, geoms, props, minzoom=5, maxzoom=None, simplify=2.0, ids=None, buf=64, drop_props=None, merge=False):
        """geoms: lon/lat shapely array; props: list of dicts (None, "" and lists/dicts are left out); minzoom, maxzoom:
        int or per-feature array (maxzoom: the set's last zoom when None); ids: the features' MVT ids; buf: the clip
        buffer in tile units; drop_props: {zoom: keys} left out of the tiles below that zoom; merge (lines, no ids): a
        tile's lines with the same props become one feature, end to end where they meet, before they are simplified.
        Returns the number of feature pieces written."""
        mxz = np.broadcast_to(np.asarray(self.maxzoom if maxzoom is None else maxzoom), len(geoms))
        geoms = np.asarray(geoms, dtype=object)
        mz = np.broadcast_to(np.asarray(minzoom), len(geoms))
        ok = ~shapely.is_missing(geoms) & ~shapely.is_empty(geoms) & (mz <= mxz)
        idx_all = np.flatnonzero(ok)
        maxzoom = int(np.max(mxz[ok]))
        b = shapely.total_bounds(geoms[ok])
        self.bounds = [min(self.bounds[0], b[0]), min(self.bounds[1], b[1]), max(self.bounds[2], b[2]), max(self.bounds[3], b[3])]
        merc = to_merc(geoms[ok])
        tid = shapely.get_type_id(merc)
        kind = 1 if np.isin(tid, [0, 4]).all() else 2 if np.isin(tid, [1, 2, 5]).all() else 3
        # the fields and their types (the metadata's vector_layers: GDAL reads the tiles' schema from it)
        kinds = {}
        for p in props:
            for k, v in p.items():
                if v is None or v == "" or isinstance(v, (list, dict)):
                    continue
                t = "Boolean" if isinstance(v, (bool, np.bool_)) else "Number" if isinstance(v, (int, float, np.integer, np.floating)) else "String"
                kinds[k] = t if kinds.get(k, t) == t else "String"
        self.layers_meta.append({"id": name, "fields": dict(sorted(kinds.items())), "minzoom": int(np.min(mz[ok])),
                                 "maxzoom": maxzoom})
        nfeat = 0
        if merge:                                       # the features' props as one number: equal props, equal number
            assert ids is None, "merged features have no ids"
            seen = {}
            alike = [seen.setdefault(json.dumps(p, sort_keys=True, default=str), len(seen)) for p in props]
        if kind == 3:
            merc = shapely.make_valid(merc)
        prev = {}                                       # (feature, tx, ty) -> its unsimplified piece at the zoom above
        for z in range(max(self.minzoom, int(np.min(mz[ok]))), maxzoom + 1):
            sel = np.flatnonzero((mz[idx_all] <= z) & (mxz[idx_all] >= z))   # positions in merc / idx_all
            if not len(sel):
                continue
            ts = tile_size(z)
            bpad = buf * ts / EXTENT
            n = 1 << z
            bb = shapely.bounds(merc[sel])
            tx0 = np.clip(np.floor((bb[:, 0] - bpad + HALF) / ts), 0, n - 1).astype(np.int64)
            tx1 = np.clip(np.floor((bb[:, 2] + bpad + HALF) / ts), 0, n - 1).astype(np.int64)
            ty0 = np.clip(np.floor((HALF - bb[:, 3] - bpad) / ts), 0, n - 1).astype(np.int64)
            ty1 = np.clip(np.floor((HALF - bb[:, 1] + bpad) / ts), 0, n - 1).astype(np.int64)
            if kind == 1:
                # a point goes in the tile it lies in, found without the clip buffer: MapLibre draws a point only inside
                # its tile (0 <= x, y < EXTENT), so one within the buffer of a tile's left or top edge, put in the
                # neighbour, was drawn nowhere at that zoom and at every zoom past the last (the user, 2026-12-01: "when
                # i zoom in the icon disappears", a possible pool on the North Branch Middlebury River)
                tx0 = np.clip(np.floor((bb[:, 0] + HALF) / ts), 0, n - 1).astype(np.int64)
                ty0 = np.clip(np.floor((HALF - bb[:, 3]) / ts), 0, n - 1).astype(np.int64)
                tx1, ty1 = tx0, ty0
            nx, ny = tx1 - tx0 + 1, ty1 - ty0 + 1
            cnt = nx * ny
            f_rep = np.repeat(sel, cnt)                 # position in merc
            k = np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt)
            rep_i = np.repeat(np.arange(len(sel)), cnt)
            TX = tx0[rep_i] + k % nx[rep_i]
            TY = ty0[rep_i] + k // nx[rep_i]
            if kind == 1:
                pieces = merc[f_rep]
            else:
                # each tile's piece clipped from its parent tile's piece (exact: the child's buffered box lies inside
                # the parent's), or from the whole feature where it starts at this zoom
                src = np.empty(len(f_rep), dtype=object)
                keep = np.ones(len(f_rep), bool)
                for j in range(len(f_rep)):
                    q = prev.get((int(f_rep[j]), int(TX[j]) >> 1, int(TY[j]) >> 1), 0)
                    if q is None:
                        keep[j] = False
                    src[j] = merc[f_rep[j]] if q is None or isinstance(q, int) else q
                x0 = -HALF + TX * ts; y1 = HALF - TY * ts
                pieces = np.full(len(f_rep), None, dtype=object)
                kk = np.flatnonzero(keep)
                CH = 100000
                for s0 in range(0, len(kk), CH):
                    c = kk[s0:s0 + CH]
                    pieces[c] = shapely.intersection(src[c], shapely.box(x0[c] - bpad, y1[c] - ts - bpad, x0[c] + ts + bpad, y1[c] + bpad))
                empty = shapely.is_empty(pieces) | shapely.is_missing(pieces)
                if z < maxzoom:
                    prev = {(int(f_rep[j]), int(TX[j]), int(TY[j])): (None if empty[j] else pieces[j]) for j in range(len(f_rep))}
                if merge and kind == 2:
                    f_rep, TX, TY, pieces = join_lines(f_rep, TX, TY, pieces, np.asarray(alike)[idx_all[f_rep]], ~empty)
                if simplify and z < self.maxzoom:           # full detail at the set's last zoom (deeper zooms reuse it)
                    pieces = shapely.simplify(pieces, simplify * ts / EXTENT, preserve_topology=(kind == 3))
            enc = []
            CH = 200000
            for s0 in range(0, len(f_rep), CH):
                enc += encode_geoms(pieces[s0:s0 + CH], kind, TX[s0:s0 + CH], TY[s0:s0 + CH], z, buf)
            drop = set()
            for dz, keys in (drop_props or {}).items():
                if z < dz:
                    drop |= set(keys)
            # group by tile
            order = np.lexsort((f_rep, TY, TX))
            cur, feats = None, []
            def flush():
                if cur is not None and feats:
                    self.tiles.setdefault(cur, []).append(layer_bytes(name, feats, drop))
            for o in order:
                key = (z, int(TX[o]), int(TY[o]))
                if key != cur:
                    flush(); cur, feats = key, []
                gb = enc[o]
                if gb is None:
                    continue
                fi = idx_all[f_rep[o]]
                feats.append((None if ids is None else int(ids[fi]), props[fi], kind, gb))
                nfeat += 1
            flush()
        return nfeat

    def write_pmtiles(self, path, name="streams", extra_meta=None):
        blobs = {k: gzip.compress(b"".join(v), 9, mtime=0) for k, v in self.tiles.items()}
        meta = {"name": name, "format": "pbf", "vector_layers": self.layers_meta, **(extra_meta or {})}
        return write_pmtiles(path, blobs, tile_type=1, tile_compression=2, meta=meta, bounds=self.bounds,
                             minzoom=min(k[0] for k in blobs), maxzoom=max(k[0] for k in blobs))


def layer_bytes(name, feats, drop):
    keys, kidx, vals, vidx = [], {}, [], {}
    fb = []
    for fid, p, kind, gb in feats:
        tags = []
        for k, v in p.items():
            if v is None or v == "" or k in drop or isinstance(v, (list, dict)):
                continue
            if k not in kidx:
                kidx[k] = len(keys); keys.append(k)
            vk = (type(v).__name__ if not isinstance(v, (bool, np.bool_)) else "b", v)
            if vk not in vidx:
                vidx[vk] = len(vals); vals.append(value_bytes(v))
            tags += (kidx[k], vidx[vk])
        f = b""
        if fid is not None:
            f += field(1, 0, varint(fid))
        tb, _ = varints(np.array(tags, np.uint64))
        f += ldelim(2, tb) + field(3, 0, varint(kind)) + ldelim(4, gb)
        fb.append(ldelim(2, f))
    body = field(15, 0, varint(2)) + ldelim(1, name.encode()) + b"".join(fb) + \
        b"".join(ldelim(3, k.encode()) for k in keys) + b"".join(ldelim(4, v) for v in vals) + field(5, 0, varint(EXTENT))
    return ldelim(3, body)


# ---------------------------------------------------------------- PMTiles v3
def zxy_to_tileid(z, x, y):
    acc = ((1 << (2 * z)) - 1) // 3
    n = 1 << z
    d = 0
    s = n >> 1
    while s > 0:
        rx = 1 if x & s else 0
        ry = 1 if y & s else 0
        d += s * s * ((3 * rx) ^ ry)
        if ry == 0:
            if rx == 1:
                x = n - 1 - x; y = n - 1 - y
            x, y = y, x
        s >>= 1
    return acc + d


def serialize_dir(entries):
    out = [varint(len(entries))]
    last = 0
    for tid, off, ln, rl in entries:
        out.append(varint(tid - last)); last = tid
    out += [varint(e[3]) for e in entries]
    out += [varint(e[2]) for e in entries]
    for i, (tid, off, ln, rl) in enumerate(entries):
        if i > 0 and off == entries[i - 1][1] + entries[i - 1][2]:
            out.append(varint(0))
        else:
            out.append(varint(off + 1))
    return gzip.compress(b"".join(out), 9, mtime=0)


def write_pmtiles(path, blobs, tile_type=1, tile_compression=2, meta=None, bounds=(-180, -85, 180, 85), minzoom=0,
                  maxzoom=14, center=None):
    """blobs: {(z, x, y): bytes (already compressed as tile_compression says)}. Identical tiles are stored once."""
    items = sorted(((zxy_to_tileid(*k), v) for k, v in blobs.items()), key=lambda t: t[0])
    data, entries, seen = [], [], {}
    off = 0
    for tid, b in items:
        if b in seen:
            o, ln = seen[b]
            if entries and entries[-1][1] == o and entries[-1][0] + entries[-1][3] == tid:
                entries[-1][3] += 1                    # a run of the same tile
            else:
                entries.append([tid, o, ln, 1])
            continue
        seen[b] = (off, len(b))
        entries.append([tid, off, len(b), 1])
        data.append(b); off += len(b)
    tile_data = b"".join(data)
    # root directory, or leaves when it is too big for the first 16 KiB
    root = serialize_dir(entries)
    leaves = b""
    if len(root) > 16384 - 127:
        leaf_size = 4096
        while True:
            root_e, lv, lo = [], [], 0
            for i in range(0, len(entries), leaf_size):
                chunk = entries[i:i + leaf_size]
                lb = serialize_dir(chunk)
                root_e.append([chunk[0][0], lo, len(lb), 0])
                lv.append(lb); lo += len(lb)
            root = serialize_dir(root_e)
            if len(root) <= 16384 - 127:
                leaves = b"".join(lv); break
            leaf_size *= 2
    mb = gzip.compress(json.dumps(meta or {}, separators=(",", ":")).encode(), 9, mtime=0)
    root_off = 127
    meta_off = root_off + len(root)
    leaf_off = meta_off + len(mb)
    data_off = leaf_off + len(leaves)
    if center is None:
        center = ((bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2, minzoom)
    e7 = lambda v: int(round(v * 1e7))
    hdr = b"PMTiles" + bytes([3]) + struct.pack("<QQQQQQQQQQQ", root_off, len(root), meta_off, len(mb), leaf_off,
                                                 len(leaves), data_off, len(tile_data), len(blobs), len(entries),
                                                 len(data))
    hdr += struct.pack("<BBBBBB", 1, 2, tile_compression, tile_type, minzoom, maxzoom)
    hdr += struct.pack("<iiii", e7(bounds[0]), e7(bounds[1]), e7(bounds[2]), e7(bounds[3]))
    hdr += struct.pack("<Bii", int(center[2]), e7(center[0]), e7(center[1]))
    assert len(hdr) == 127, len(hdr)
    with open(path, "wb") as f:
        f.write(hdr + root + mb + leaves + tile_data)
    zs = {}
    for (z, _, _), b in blobs.items():
        zs.setdefault(z, []).append(len(b))
    return {"bytes": 127 + len(root) + len(mb) + len(leaves) + len(tile_data), "tiles": len(blobs),
            "unique": len(data), "root": len(root), "leaves": len(leaves),
            "zb": {z: round(sum(v) / len(v)) for z, v in sorted(zs.items())}}     # mean tile bytes by zoom


def lonlat_tile(lon, lat, z):
    n = 1 << z
    x = int((lon + 180) / 360 * n)
    y = int((1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n)
    return z, min(max(x, 0), n - 1), min(max(y, 0), n - 1)


# ---------------------------------------------------------------- reading (the checks)
def _vi(buf, i):
    r = s = 0
    while True:
        c = buf[i]; i += 1; r |= (c & 0x7F) << s; s += 7
        if c < 0x80:
            return r, i


def tileid_to_zxy(t):
    acc, z = 0, 0
    while t >= acc + (1 << (2 * z)):
        acc += 1 << (2 * z); z += 1
    d, n, x, y, s = t - acc, 1 << z, 0, 0, 1
    while s < n:
        rx = 1 & (d // 2); ry = 1 & (d ^ rx)
        if ry == 0:
            if rx == 1:
                x = s - 1 - x; y = s - 1 - y
            x, y = y, x
        x += s * rx; y += s * ry; d //= 4; s *= 2
    return z, x, y


def read_pmtiles(path):
    """{(z, x, y): tile bytes as stored (gzip)}, and the metadata, of a PMTiles v3 file."""
    b = open(path, "rb").read()
    assert b[:7] == b"PMTiles" and b[7] == 3, "not a PMTiles v3 file"
    h = struct.unpack("<QQQQQQQQQQQ", b[8:96])

    def dirs(off, ln):
        d = gzip.decompress(b[off:off + ln]); i = 0
        n, i = _vi(d, i)
        ids, last = [], 0
        for _ in range(n):
            v, i = _vi(d, i); last += v; ids.append(last)
        rl, lens, offs = [], [], []
        for _ in range(n):
            v, i = _vi(d, i); rl.append(v)
        for _ in range(n):
            v, i = _vi(d, i); lens.append(v)
        for k in range(n):
            v, i = _vi(d, i); offs.append(offs[-1] + lens[k - 1] if v == 0 else v - 1)
        return list(zip(ids, offs, lens, rl))
    out = {}
    for t, o, ln, r in dirs(h[0], h[1]):
        for e in (dirs(h[4] + o, ln) if r == 0 else [(t, o, ln, r)]):
            for k in range(e[3]):
                out[tileid_to_zxy(e[0] + k)] = b[h[6] + e[1]:h[6] + e[1] + e[2]]
    return out, json.loads(gzip.decompress(b[h[2]:h[2] + h[3]]))
