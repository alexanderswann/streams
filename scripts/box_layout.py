"""Range boxes laid over an area's outline (2026-11-30, for Lexington's two-hour map).

    ../.venv/bin/python box_layout.py <outline file> <epsg> [rows km ...]

An outline too big for one box is covered by boxes that meet edge to edge in rows (as the other maps' boxes do), none
over MAX_KM2 (the largest box built so far). Each box reaches MARGIN_M past the outline, so a reach that crosses the
outline isn't cut at a box edge just past it (areaclip keeps it by its middle). Then each row line, row end and cut
between two boxes in a row is moved (row lines by up to ROW_SHIFT_M, keeping rows MIN_ROW_M high; the rest by up to
SHIFT_M), one at a time, in sweeps until nothing moves, to the place that scores best:
  - a lake of 8 ha or more (NHD HR LakePond / Reservoir) cut by an edge: 10 + 10 per km2 (a lake across two boxes is
    drained two ways by 03_hydrology; one cut at an outer edge drains out through it),
  - (at an outer edge, only lakes and streams that reach into the outline count)
  - a named NHD stream crossing an outer edge more than once: 2 per extra crossing (it leaves and comes back, and
    starts again from nothing); an inner edge more than once: 0.5 (03b stitches it, but each crossing is a seam),
  - the boxes' area, 1 per 100 km2 (each km2 is downloaded and routed).
Reads the NHD HU4 GeoPackages in data/raw/_national (the units the boxes meet must be there). Prints the boxes as
config.py takes them, with their scores; lakes and streams still cut are listed.
"""
import glob, math, os, sys
import geopandas as gpd, numpy as np, pandas as pd, pyogrio, shapely
from shapely.geometry import box

MAX_KM2 = 3800
MARGIN_M = 3000
SHIFT_M = 5000          # row ends and cuts in a row
ROW_SHIFT_M = 12000     # row lines
MIN_ROW_M = 20000
STEP_M = 1000
NATIONAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw", "_national")


def nhd(layer, bb, cols, where=None):
    parts = []
    for f in sorted(glob.glob(f"{NATIONAL}/NHD_H_*_HU4_GPKG.gpkg")):
        lyr = next(l for l in pyogrio.list_layers(f)[:, 0] if l.lower() == layer)
        w = gpd.read_file(f, layer=lyr, bbox=bb, columns=cols, where=where)
        w.columns = [c.lower() if c != "geometry" else c for c in w.columns]
        if len(w):     # each HU4 in NAD83 lon/lat: some are stored with a height datum (0413: NAD83 + NAVD88), and
            parts.append(w.to_crs(4269))     # frames of two CRS can't be joined (central_pa, 2026-12-02)
    return pd.concat(parts, ignore_index=True)


class Scorer:
    """Outer edges count only lakes and named streams that reach into the outline: one cut outside it changes nothing
    the map shows."""
    def __init__(self, o, epsg):
        bb = tuple(gpd.GeoSeries([o.buffer(MARGIN_M + 3 * SHIFT_M)], crs=epsg).to_crs(4269).total_bounds)
        lk = nhd("nhdwaterbody", bb, ["gnis_name", "ftype", "areasqkm"])
        lk = lk[lk.ftype.isin([390, 436]) & (lk.areasqkm >= 0.08)].to_crs(epsg)
        self.lakes = lk.reset_index(drop=True)
        self.lake_in = np.asarray(shapely.intersects(self.lakes.geometry.values, o), bool)
        self.lake_tree = shapely.STRtree(self.lakes.geometry.values)
        st = nhd("nhdflowline", bb, ["gnis_name"], "gnis_name IS NOT NULL AND gnis_name <> ''").to_crs(epsg)
        st["geometry"] = st.geometry.force_2d()
        self.streams = st.reset_index(drop=True)
        named_in = set(self.streams.gnis_name[shapely.intersects(self.streams.geometry.values, o)])
        self.st_in = self.streams.gnis_name.isin(named_in).to_numpy()
        self.st_tree = shapely.STRtree(self.streams.geometry.values)
        self.cache = {}

    def edge(self, seg, outer):
        """Score of one edge segment ((x0, y0, x1, y1), outer)."""
        k = (seg, outer)
        if k in self.cache:
            return self.cache[k]
        ln = shapely.LineString([seg[:2], seg[2:]])
        hit = self.lake_tree.query(ln, predicate="intersects")
        if outer:
            hit = [i for i in hit if self.lake_in[i]]
        lakes = [(self.lakes.gnis_name[i] or "unnamed", self.lakes.areasqkm[i]) for i in hit]
        sc = sum(10 + 10 * a for _, a in lakes)
        hit = self.st_tree.query(ln, predicate="intersects")
        if outer:
            hit = [i for i in hit if self.st_in[i]]
        cross = {}
        for i in hit:
            x = shapely.intersection(self.streams.geometry.values[i], ln)
            n = len(shapely.get_parts(x)) if not x.is_empty else 0
            cross[self.streams.gnis_name[i]] = cross.get(self.streams.gnis_name[i], 0) + n
        extra = {n: c - 1 for n, c in cross.items() if c > 1}
        sc += (2 if outer else 0.5) * sum(extra.values())
        self.cache[k] = (sc, lakes, extra)
        return self.cache[k]


def segments(boxes):
    """Every edge piece of the boxes, split where another box's corner lies on it, as ((x0, y0, x1, y1), outer): outer
    where no box lies on its other side."""
    xs = sorted({b[0] for b in boxes} | {b[2] for b in boxes})
    ys = sorted({b[1] for b in boxes} | {b[3] for b in boxes})

    def covered(x, y):
        return any(b[0] < x < b[2] and b[1] < y < b[3] for b in boxes)

    segs = set()
    for b in boxes:
        x0, y0, x1, y1 = b
        for y in (y0, y1):
            cut = [x0] + [x for x in xs if x0 < x < x1] + [x1]
            segs |= {(a, y, c, y) for a, c in zip(cut, cut[1:])}
        for x in (x0, x1):
            cut = [y0] + [y for y in ys if y0 < y < y1] + [y1]
            segs |= {(x, a, x, c) for a, c in zip(cut, cut[1:])}
    out = []
    for s in segs:
        mx, my = (s[0] + s[2]) / 2, (s[1] + s[3]) / 2
        if s[1] == s[3]:
            both = covered(mx, my + 1) and covered(mx, my - 1)
        else:
            both = covered(mx + 1, my) and covered(mx - 1, my)
        out.append((s, not both))
    return out


def rows_to_boxes(o, ys, ends, cuts):
    """Boxes from row lines ys, each row's (left, right) shift outward and each row's cut shifts."""
    ob = o.buffer(MARGIN_M)
    boxes, meta = [], []
    for r in range(len(ys) - 1):
        y0, y1 = ys[r], ys[r + 1]
        part = ob.intersection(box(-1e7, y0, 1e7, y1))
        if part.is_empty:
            continue
        x0 = math.floor(part.bounds[0] / 1000) * 1000 - ends[r][0]
        x1 = math.ceil(part.bounds[2] / 1000) * 1000 + ends[r][1]
        n = math.ceil((x1 - x0) * (y1 - y0) / (MAX_KM2 * 1e6))
        w = (x1 - x0) / n
        xs = [x0] + [x0 + round(i * w / 1000) * 1000 + cuts[r][i - 1] for i in range(1, n)] + [x1]
        for i in range(n):
            boxes.append((int(xs[i]), int(y0), int(xs[i + 1]), int(y1)))
        meta.append(n)
    return boxes


def total(sc, boxes):
    if any((b[2] - b[0]) * (b[3] - b[1]) > MAX_KM2 * 1e6 or b[2] <= b[0] for b in boxes):
        return 1e9
    e = sum(sc.edge(s, outer)[0] for s, outer in segments(boxes))
    return e + sum((b[2] - b[0]) * (b[3] - b[1]) for b in boxes) / 1e8


def layout(o, epsg, row_km):
    sc = Scorer(o, epsg)
    x0, y0, x1, y1 = o.bounds
    h = row_km * 1000
    bottom = math.floor((y0 - MARGIN_M) / 1000) * 1000
    nrow = math.ceil((y1 + MARGIN_M - bottom) / h)
    ys = [bottom + i * h for i in range(nrow)] + [math.ceil((y1 + MARGIN_M) / 1000) * 1000]
    if ys[-1] - ys[-2] < MIN_ROW_M:          # a thin top row joins the one below it
        del ys[-2]
        nrow -= 1
    ends = [[0, 0] for _ in range(nrow)]
    cuts = [[0] * 12 for _ in range(nrow)]
    best = total(sc, rows_to_boxes(o, ys, ends, cuts))
    steps = range(-SHIFT_M, SHIFT_M + 1, STEP_M)
    for sweep in range(4):
        moved = False
        # row lines (inner ones move both ways; the outer two only outward)
        for k in range(len(ys)):
            opts = [d for d in range(-ROW_SHIFT_M, ROW_SHIFT_M + 1, STEP_M) if (k not in (0, len(ys) - 1)) or (d <= 0 if k == 0 else d >= 0)]
            base = ys[k]
            cand = []
            for d in opts:
                ys[k] = base + d
                if k and ys[k] - ys[k - 1] < MIN_ROW_M or k < len(ys) - 1 and ys[k + 1] - ys[k] < MIN_ROW_M:
                    continue
                cand.append((total(sc, rows_to_boxes(o, ys, ends, cuts)), abs(d), d))
            t, _, d = min(cand) if cand else (best, 0, 0)
            ys[k] = base + d
            if t < best - 1e-9:
                best, moved = t, True
        for r in range(nrow):
            for j in range(2):
                base = ends[r][j]
                cand = []
                for d in range(0, SHIFT_M + 1, STEP_M):
                    ends[r][j] = d
                    cand.append((total(sc, rows_to_boxes(o, ys, ends, cuts)), d))
                t, d = min(cand)
                ends[r][j] = d
                if t < best - 1e-9:
                    best, moved = t, True
            for i in range(12):
                base = cuts[r][i]
                cand = []
                for d in steps:
                    cuts[r][i] = d
                    cand.append((total(sc, rows_to_boxes(o, ys, ends, cuts)), abs(d), d))
                t, _, d = min(cand)
                cuts[r][i] = d
                if t < best - 1e-9:
                    best, moved = t, True
        print(f"  rows of {row_km} km, sweep {sweep + 1}: score {best:,.1f}")
        if not moved:
            break
    boxes = rows_to_boxes(o, ys, ends, cuts)
    return boxes, sc, best


def report(boxes, sc):
    km2 = sum((b[2] - b[0]) * (b[3] - b[1]) for b in boxes) / 1e6
    print(f"{len(boxes)} boxes, {km2:,.0f} km2")
    for b in boxes:
        print(f"  bbox=({b[0]}, {b[1]}, {b[2]}, {b[3]}),   # {(b[2] - b[0]) * (b[3] - b[1]) / 1e6:,.0f} km2")
    for s, outer in sorted(segments(boxes)):
        v, lakes, extra = sc.edge(s, outer)
        if lakes or extra:
            print(f"  {'outer' if outer else 'inner'} edge {s}: lakes cut {lakes or '-'}; named streams crossing "
                  f"more than once {extra or '-'}")


if __name__ == "__main__":
    src, epsg = sys.argv[1], int(sys.argv[2])
    rows = [int(v) for v in sys.argv[3:]] or [32]
    o = gpd.read_file(src).to_crs(epsg).geometry.union_all()
    res = []
    for r in rows:
        boxes, sc, best = layout(o, epsg, r)
        res.append((best, r, boxes, sc))
    best, r, boxes, sc = min(res, key=lambda t: t[0])
    print(f"best: rows of {r} km, score {best:,.1f}")
    report(boxes, sc)
