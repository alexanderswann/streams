"""Every place USGS and the states' crews measured on the maps with what the build holds of its stretch: places.csv.gz, which train.py grows its
trees from. Read from the built maps (output/<map>/) and 02b's flow folders, by handflow.py's own rules.
    <the project's Python> places.py <project> <places.csv.gz> <map> [<map> ...]
To add an area: build it, run this with every map, then train.py, and commit places.csv.gz and scripts/learned_low.npz. A map
without it works as it is: its places are then ones the trees never saw."""
import glob, os, subprocess, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.realpath(__file__))
KEEP = ("site", "name", "kind", "lat", "lon", "ka", "est", "n", "path", "ours", "ln_ka", "x", "y")


def one(project, area, out):
    sys.path.insert(0, f"{HERE}/../../scripts")
    import geopandas as gpd, pyogrio
    import handflow as H, learnedlow as L
    from config import CRS as crs
    flow, made = f"{project}/data/raw/{area}/_shared/flow", f"{project}/output/{area}"
    s = gpd.read_file(f"{made}/streams_drawn.gpkg", columns=["sid"]).to_crs(crs).drop_duplicates("sid")
    s = s.merge(pd.read_csv(f"{made}/stream_reaches_ranked.csv", low_memory=False).drop_duplicates("sid"), on="sid").reset_index(drop=True)
    # (06_map.py joins these from the boxes' tables; the ranked table doesn't keep them all)
    box = [pd.read_csv(f, low_memory=False) for f in glob.glob(f"{made}/*/flow_streams.csv")]
    box += [pyogrio.read_dataframe(f, read_geometry=False) for f in glob.glob(f"{made}/*/streams_scored.gpkg")]
    for c in ("comid", "flow_src", "water_class", "below_dam", "below_div", "area_km2"):
        if c not in s:
            s[c] = pd.concat([z[["sid", c]] for z in box if c in z]).drop_duplicates("sid").set_index("sid")[c].reindex(s.sid).to_numpy()
    assert s.comid.notna().mean() > 0.5, f"{area}: most stretches have no NHDPlus segment in {made}/*/flow_streams.csv"
    if "flow_from" not in s:
        s["flow_from"] = None
    v2 = gpd.read_file(f"{flow}/nhdplus_v2.gpkg").to_crs(crs)
    path = pd.read_csv(f"{flow}/nhdplus_v2_paths.csv").drop_duplicates("comid").set_index("comid").levelpathi
    p = H.places(flow, v2, crs, H.states(np.array([H.creek(n) for n in s["name"]], object), s.geometry.values, s.area_full_km2.fillna(s.area_km2).to_numpy(float),
                                     pd.to_numeric(s.q_ann_cfs).to_numpy(float), crs))
    q = H.on_reaches(p, H.features(s, path, p[p.kind.eq("gauge")]), s.geometry.values)
    x = L.features(s, flow)[q.row.to_numpy(int)]
    ok = (q.use & ~q.aside).to_numpy(bool)
    t = pd.DataFrame(x, columns=L.NAMES).round(4)
    t.insert(0, "map", area)
    t = pd.concat([t, q[list(KEEP)].reset_index(drop=True).rename(columns={"lat": "at_lat", "lon": "at_lon"})], axis=1)[ok]
    t.to_csv(out, index=False)
    print(f"{area}: {len(t):,} places")


if __name__ == "__main__":
    if sys.argv[1] == "one":
        one(*sys.argv[2:5])
    else:
        project, out, areas = sys.argv[1], sys.argv[2], sys.argv[3:]
        parts = []
        for a in areas:                 # (config.py reads the map once a run: one run a map)
            subprocess.run([sys.executable, __file__, "one", project, a, f"{out}.{a}"], check=True, env=dict(os.environ, AREA=a, PYTHONDONTWRITEBYTECODE="1"))
            parts.append(pd.read_csv(f"{out}.{a}", dtype={"site": str}, low_memory=False))
            os.remove(f"{out}.{a}")
        pd.concat(parts, ignore_index=True).to_csv(out, index=False, compression=dict(method="gzip", mtime=1))
