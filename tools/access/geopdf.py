"""An agency's GeoPDF map as lines and symbols in longitude and latitude (Esri's PDF export: the page's viewport carries
its corners, /GPTS and /LPTS). read(path) gives every drawn path: its colours, its width and its points; symbols(path)
the text glyphs (a symbol font's parking signs or stars) with their centres. Needs pymupdf (not in the project's
.venv: run it with a Python that has it); what it reads is kept in scripts/access_maps.geojson, so no build needs it."""
import re
import numpy as np

nums = lambda s: [float(x) for x in re.findall(r"-?\d*\.?\d+", s)]


def _viewport(doc):
    """page point (x right, y down) -> (lon, lat): the biggest viewport with a /GEO measure, by a least-squares affine."""
    page = doc[0]
    h = page.rect.height
    txt = doc.xref_object(page.xref, compressed=True)
    best = None
    for part in txt.split("/Viewport")[1:]:
        m, r = re.search(r"/BBox\s*\[([^\]]*)\]", part), re.search(r"/Measure (\d+) 0 R", part)
        if not m or not r:
            continue
        bb, ref = nums(m.group(1)), int(r.group(1))
        o = doc.xref_object(ref, compressed=True)
        gp, lp = re.search(r"/GPTS\s*\[([^\]]*)\]", o), re.search(r"/LPTS\s*\[([^\]]*)\]", o)
        if not gp:
            continue
        g = np.array(nums(gp.group(1))).reshape(-1, 2)
        if abs(g[:, 0]).max() > 90 or g[:, 1].max() > 0:          # the state inset's or a logo's data frame: no place
            continue
        size = abs((bb[2] - bb[0]) * (bb[3] - bb[1]))
        if best is None or size > best[0]:
            best = (size, bb, g, np.array(nums(lp.group(1))).reshape(-1, 2))
    if best is None:
        raise ValueError("no georeferenced viewport")
    _, (x0, y0, x1, y1), g, l = best
    xy = np.c_[x0 + l[:, 0] * (x1 - x0), h - (y0 + l[:, 1] * (y1 - y0)), np.ones(len(l))]
    C, *_ = np.linalg.lstsq(xy, g[:, ::-1], rcond=None)
    return lambda p: np.c_[np.asarray(p, float).reshape(-1, 2), np.ones(len(np.asarray(p).reshape(-1, 2)))] @ C


def read(path):
    import pymupdf
    doc = pymupdf.open(path)
    ll = _viewport(doc)
    out = []
    for d in doc[0].get_drawings():
        runs, cur = [], []
        for it in d["items"]:
            if it[0] == "l":
                a, b = it[1], it[2]
                pts = [(a.x, a.y), (b.x, b.y)]
            elif it[0] == "c":
                p = np.array([(q.x, q.y) for q in it[1:5]])
                t = np.linspace(0, 1, 7)[:, None]
                pts = [tuple(v) for v in (1 - t) ** 3 * p[0] + 3 * (1 - t) ** 2 * t * p[1] + 3 * (1 - t) * t ** 2 * p[2] + t ** 3 * p[3]]
            elif it[0] == "re":
                r = it[1]
                pts = [(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1), (r.x0, r.y0)]
            else:
                continue
            if cur and np.hypot(cur[-1][0] - pts[0][0], cur[-1][1] - pts[0][1]) < 0.05:
                cur += pts[1:]
            else:
                if cur:
                    runs.append(cur)
                cur = list(pts)
        if cur:
            runs.append(cur)
        out.append(dict(stroke=d.get("color"), fill=d.get("fill"), width=d.get("width") or 0, dash=d.get("dashes"),
                        runs=[ll(r) for r in runs], page=[np.array(r) for r in runs], layer=d.get("layer")))
    return out


def symbols(path):
    """[(font, character, lon, lat, size)] of the page's glyphs"""
    import pymupdf
    doc = pymupdf.open(path)
    ll = _viewport(doc)
    out = []
    for b in doc[0].get_text("rawdict")["blocks"]:
        for ln in b.get("lines", []):
            for s in ln["spans"]:
                for c in s["chars"]:
                    x0, y0, x1, y1 = c["bbox"]
                    lon, lat = ll([((x0 + x1) / 2, (y0 + y1) / 2)])[0]
                    out.append((s["font"], c["c"], lon, lat, s["size"]))
    return out
