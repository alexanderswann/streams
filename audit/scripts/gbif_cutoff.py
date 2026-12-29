"""Which of GBIF's datasets print their coordinates cut off at 0.01 degree and which rounded (gbiffish.CUT_OFF, 2026-12-29).

A survey is on a creek. So of the four squares of 0.01 degree around a printed grid point, and the one centred on it, the
one the record really stands for holds a creek most often. Per dataset, over the maps' saved copies of GBIF's fish records
(data/raw/<area>/_shared/netcache/gbif-fish-*, read only) and their drawn reaches over MIN_KM2: the share of its distinct grid
points whose square holds one, for each reading. Cut off (towards zero, as a number printed to two places without
rounding): NW stands clearly above the others. Rounded: the centred square does. Under some 100 points it says little.

    .venv/bin/python audit/scripts/gbif_cutoff.py [area ...]"""
import glob, gzip, json, os, sys
import numpy as np, pandas as pd, geopandas as gpd, shapely
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, f"{ROOT}/scripts")

MIN_KM2 = 2.0
SQUARES = dict(NW=(-.01, 0), NE=(0, 0), SW=(-.01, -.01), SE=(0, -.01), centred=(-.005, -.005))     # the square's lower left corner


def shares(points, lines):
    """points: dataset, lat, lon (on the 0.01-degree grid); lines: shapely lines in degrees. One row a dataset: the share of
    its distinct points whose square holds a line, per reading, and their number n."""
    g = points.drop_duplicates(["dataset", "lat", "lon"]).copy()
    tree = shapely.STRtree(lines)
    for q, (x, y) in SQUARES.items():
        hit = np.zeros(len(g), bool)
        hit[np.unique(tree.query(shapely.box(g.lon + x, g.lat + y, g.lon + x + .01, g.lat + y + .01), predicate="intersects")[0])] = True
        g[q] = hit
    return g


def main(areas):
    import gbiffish
    titles, got = {}, []
    for a in areas or sorted(os.listdir(f"{ROOT}/output")):
        scored = glob.glob(f"{ROOT}/output/{a}/*/streams_scored.gpkg")
        rows = []
        for f in glob.glob(f"{ROOT}/data/raw/{a}/_shared/netcache/gbif*.json.gz") if scored else []:
            d = json.load(gzip.open(f))["data"]
            if "dataset" in os.path.basename(f):
                titles.update(d)
            elif isinstance(d, list) and d and "decimalLatitude" in d[0]:
                rows += [(x["datasetKey"], x["decimalLatitude"], x["decimalLongitude"]) for x in d if x.get("decimalLatitude") is not None]
        t = pd.DataFrame(rows, columns=["dataset", "lat", "lon"])
        t = t[gbiffish.rounded(t.lat, t.lon)] if len(t) else t
        if not len(t):
            continue
        s = [gpd.read_file(p).to_crs(4326) for p in scored]
        hull = shapely.buffer(shapely.union_all([shapely.convex_hull(shapely.union_all(x.geometry.values)) for x in s]), -0.012)
        t = t.assign(lat=t.lat.round(2), lon=t.lon.round(2))
        t = t[shapely.contains(hull, shapely.points(t.lon, t.lat))]
        s = pd.concat(s)
        got.append(shares(t, s.geometry.values[(s.area_km2 >= MIN_KM2).to_numpy()]).assign(area=a))
    if not got:
        print("no saved GBIF record on the 0.01-degree grid")
        return
    g = pd.concat(got)
    g["dataset"] = g.dataset.map(titles).fillna(g.dataset)
    for by in (["dataset"], ["dataset", "area"]):
        r = g.groupby(by)[list(SQUARES)].mean().mul(100).round(1).assign(n=g.groupby(by).size()).sort_values("n", ascending=False)
        r["read as"] = ["cut off" if gbiffish.CUT_OFF.match(k if isinstance(k, str) else k[0]) else "rounded" for k in r.index]
        print(r.to_string(), "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
