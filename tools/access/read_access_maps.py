"""The open, closed and one-bank sections and the parking of an agency's own access maps (PDF or picture), as pieces of
the creek the map draws: scripts/access_maps.geojson, which 11h_public.py reads. Run by hand when an agency posts a new map
(the date is kept: 11h_public.py shows it), with a Python that has pymupdf, numpy, shapely and PIL:
    python read_access_maps.py <folder with the files> <streams.pkl: (wkb list, records with n, a)> <out.geojson>
A section is found by its colour in the picture of the page: its pixels, placed by the PDF's own coordinates (geopdf.py)
or, for a plain picture, by fitting the coloured creek to the drawn one (an affine, then nearest points until it settles),
are projected onto the creek line; each run of them is a piece. A gap under GAP_M (a label, a bridge) is not an end."""
import json, os, pickle, re, sys
import numpy as np, shapely
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geopdf

GAP_M, CLOSED_GAP_M, DPI = 45, 130, 200
KX, KY = 111320.0, 110950.0
# state, water (the creek's name on the map), file, its web address, the map's date, what its colours mean
# ((r, g, b), tolerance, kind, the map's own words), boxes of the picture to leave out (legends, titles: shares of the
# page), how it is placed, the parking signs read off it (pixels of the page at DPI, or "glyph": a symbol font's)
MAPS = [
    dict(st="VA", water="Buffalo Creek", km2=(60, 200), file="Buffalo-Creek-Special-Regulation-Area.pdf",
         url="https://dwr.virginia.gov/wp-content/uploads/media/Buffalo-Creek-Special-Regulation-Area.pdf", date="2017-01-23",
         colours=[((0, 0, 255), 40, "open", "Special Regulation Area"), ((255, 0, 0), 60, "closed", "Posted Area")],
         out=[(0.72, 0.69, 1, 1), (0, 0, 0.12, 0.14), (0, 0.84, 0.42, 1)], park="glyph"),
    dict(st="VA", water="South River", km2=(60, 360), file="Upper-South-River-Special-Regulation-Area.pdf",
         url="https://dwr.virginia.gov/wp-content/uploads/media/Upper-South-River-Special-Regulation-Area.pdf", date="2017-05-12",
         colours=[((0, 0, 0), 60, "open", "Special Regulation Area"), ((232, 70, 40), 45, "closed", "Closed - No Public Access")],
         out=[(0.72, 0.69, 1, 1), (0, 0, 0.13, 0.17), (0, 0.8, 0.48, 1), (0.17, 0, 0.82, 0.08)], park=[(1038, 587), (774, 859), (1134, 918), (610, 1175), (1838, 727)]),
    dict(st="VA", water="Mossy Creek", km2=(20, 45), file="Mossy-Creek-Public-Access-Fly-Fishing.jpg",
         url="https://dwr.virginia.gov/wp-content/uploads/media/Mossy-Creek-Public-Access-Fly-Fishing.jpg", date="2026-07-13",
         colours=[((35, 108, 205), 42, "open", "Both Banks"), ((246, 172, 50), 45, "right", "Downstream Right Bank Only"),
                  ((222, 33, 48), 32, "closed", "Fishing Prohibited")],
         out=[(0.45, 0.82, 1, 1), (0, 0, 1, 0.105), (0.81, 0.74, 1, 0.83), (0, 0.88, 0.47, 1)],
         # the section's two ends (DWR's own line of it) and its parking lot (DWR's page of the creek), as first guesses
         fit=[((143, 698), (-79.062865, 38.343896)), ((404, 497), (-79.048619, 38.352967)), ((935, 200), (-79.021477, 38.364555))],
         park=[(404, 497)]),
    dict(st="VA", water="Jackson River", km2=(850, 1200), file="jackson2013.pdf",
         url="https://dwr.virginia.gov/wp-content/uploads/2013-jackson-river-tailwater-map.pdf", date="2013-05-29",
         colours=[((225, 232, 40), 45, "claimed",
                   "Areas Subject to Potential Asserted Private Ownership of Bottomland and/or Fishing Rights")],
         out=[(0.61, 0.69, 1, 1), (0, 0, 0.72, 0.18)], park=None),
]


def picture(path):
    """The page as an RGB array, and its pixel -> (lon, lat) (None for a plain picture)"""
    if not path.lower().endswith(".pdf"):
        return np.asarray(Image.open(path).convert("RGB")).astype(int), None
    import pymupdf
    doc = pymupdf.open(path)
    pm = doc[0].get_pixmap(dpi=DPI)
    a = np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.width, pm.n)[:, :, :3].astype(int)
    ll = geopdf._viewport(doc)
    return a, lambda p: ll(np.asarray(p, float) * 72 / DPI)


def pixels(a, colour, tol, out):
    m = np.abs(a - np.array(colour)).max(axis=2) <= tol
    h, w = m.shape
    for x0, y0, x1, y1 in out:
        m[int(y0 * h):int(np.ceil(y1 * h)), int(x0 * w):int(np.ceil(x1 * w))] = False
    y, x = np.nonzero(m)
    return np.c_[x + 0.5, y + 0.5]


def creek(P, G, water, km2):
    """The main line of a creek (its reaches of that drainage, joined downstream), in metres about its own latitude"""
    k = [i for i, r in enumerate(P) if r["n"] == water and km2[0] <= (r["a"] or 0) <= km2[1]]
    return k


def runs(meas, step, gap=GAP_M):
    """sorted measures along the line -> [(from, to)] with gaps under `gap` closed"""
    s = np.sort(meas)
    if not len(s):
        return []
    cut = np.nonzero(np.diff(s) > gap)[0]
    return [(s[a], s[b]) for a, b in zip(np.r_[0, cut + 1], np.r_[cut, len(s) - 1]) if s[b] - s[a] >= step]


def main(folder, streams, out):
    wkb, P = pickle.load(open(streams, "rb"))
    G = shapely.from_wkb(wkb)
    feats = []
    for m in MAPS:
        a, ll = picture(os.path.join(folder, m["file"]))
        H, W = a.shape[:2]
        k = [i for i, r in enumerate(P) if r["n"] == m["water"] and m["km2"][0] <= (r["a"] or 0) <= m["km2"][1]]
        px = {(kind, words): pixels(a, c, tol, m["out"]) for c, tol, kind, words in m["colours"]}
        lat0 = np.mean([shapely.centroid(G[i]).y for i in k]) if ll is None else ll([(W / 2, H / 2)])[0][1]
        s = np.array([KX * np.cos(np.radians(lat0)), KY])
        if ll is None:
            src = np.array([p for p, _ in m["fit"]], float); dst = np.array([q for _, q in m["fit"]]) * s
            C = np.linalg.lstsq(np.c_[src, np.ones(len(src))], dst, rcond=None)[0]
        else:
            q = np.array([(0, 0), (W, 0), (0, H)], float)
            C = np.linalg.lstsq(np.c_[q, np.ones(3)], ll(q) * s, rcond=None)[0]
        # the creek's reaches near the page, joined
        page = shapely.Polygon(np.c_[np.array([(0, 0), (W, 0), (W, H), (0, H)], float), np.ones(4)] @ C)
        ln = [shapely.transform(G[i], lambda c: c * s) for i in k]
        ln = [x for x in ln if shapely.intersects(x, page)]
        line = shapely.line_merge(shapely.union_all(ln))
        if line.geom_type != "LineString":
            line = max(shapely.get_parts(line), key=lambda x: x.length)
        allpx = np.concatenate(list(px.values()))
        if ll is None:                     # settle the picture on the creek: nearest points, again and again
            for it in range(40):
                xy = np.c_[allpx, np.ones(len(allpx))] @ C
                near = shapely.get_coordinates(shapely.line_interpolate_point(line, shapely.line_locate_point(line, shapely.points(xy))))
                d = np.hypot(*(xy - near).T)
                ok = d < max(25, 200 - 12 * it)
                # a similarity (turn, scale, shift), so the fit can't bend: x' = a x + b y + c, y' = b x - a y + d (y down)
                A = np.zeros((2 * ok.sum(), 4)); u = allpx[ok]
                A[0::2] = np.c_[u[:, 0], u[:, 1], np.ones(ok.sum()), np.zeros(ok.sum())]
                A[1::2] = np.c_[-u[:, 1], u[:, 0], np.zeros(ok.sum()), np.ones(ok.sum())]
                p_ = np.linalg.lstsq(A, near[ok].ravel(), rcond=None)[0]
                C = np.array([[p_[0], p_[1]], [p_[1], -p_[0]], [p_[2], p_[3]]])
        for (kind, words), q in px.items():
            if not len(q):
                print("  nothing of", words); continue
            xy = np.c_[q, np.ones(len(q))] @ C
            d = shapely.distance(line, shapely.points(xy))
            lim = 90 if kind == "claimed" else 60
            on = d <= lim
            me = shapely.line_locate_point(line, shapely.points(xy[on]))
            R = runs(me, 40, GAP_M if kind in ("open", "right") else CLOSED_GAP_M)     # a closed piece: rather too long than too short
            print(f"{m['water']}: {words}: {len(q)} px, {on.mean():.0%} within {lim} m (median {np.median(d[on]) if on.any() else -1:.0f} m);",
                  [f"{b - a_:.0f} m" for a_, b in R], "of", round(line.length), "m")
            for a_, b in R:
                g = shapely.transform(shapely.ops.substring(line, a_, b), lambda c: c / s)
                feats.append(dict(type="Feature", properties=dict(st=m["st"], water=m["water"], kind=kind, words=words, date=m["date"],
                                  url=m["url"]), geometry=json.loads(shapely.to_geojson(shapely.set_precision(g, 1e-6)))))
        P_ = []
        if m["park"] == "glyph":
            P_ = [(x, y) for f, c, x, y, z in geopdf.symbols(os.path.join(folder, m["file"])) if "Civic" in f and c == "Æ"]
            P_ = [p for p in P_ if shapely.distance(line, shapely.Point(np.array(p) * s)) < 400]
        elif isinstance(m["park"], list):
            P_ = [tuple((np.r_[p, 1] @ C) / s) for p in m["park"]]
        for x, y in P_:
            print("   parking", round(x, 5), round(y, 5), round(shapely.distance(line, shapely.Point(np.array((x, y)) * s))), "m from the creek")
            feats.append(dict(type="Feature", properties=dict(st=m["st"], water=m["water"], kind="parking", words="Parking", date=m["date"],
                              url=m["url"]), geometry=dict(type="Point", coordinates=[round(x, 6), round(y, 6)])))
    json.dump(dict(type="FeatureCollection", features=feats), open(out, "w"), indent=0)
    print(len(feats), "->", out)


if __name__ == "__main__":
    import shapely.ops
    main(*sys.argv[1:4])
