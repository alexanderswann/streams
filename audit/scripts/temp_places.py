"""The water temperature estimate (watertemp.py's fit, SUMMERS off) at places it wasn't fitted to, and beside a rival's:
    AREA=central_vt python audit/scripts/temp_places.py [<sheds-temp-model.csv> <Catchments.shp> ...]
Blind places: the single readings of data/stream_temp_more.csv.gz (Vermont's stream project, inventory row VT-7b90b337; GLOBE, US-2a67f935).
Fitted places: each hidden in turn, the fit made again from the others.
The rival: EcoSHEDS's Northeast Stream Temperature Model v1.4.0 (US-ccd7b9cd; one figure a catchment, streams under 77 sq mi; its files
sheds-temp-model-v1.4.0.csv and spatial_NN.zip from ecosheds.s3.amazonaws.com). It may have learned from the fitted places itself.
2026-12-30: central_vt, 49 blind places: typical miss 2.4 F, on average 0.5 F too warm (its worst is a "tributary" put on the Lamoille itself).
lexington_va, 215 fitted places in the rival's Region 03: ours, hidden, 1.8 F typically off (rms 2.83), the rival 2.2 F (3.42) and 1.9 F too cool;
ours nearer at 133. Everything in F, July and August's mean.
"""
import os, sys, warnings

os.environ["WATER_SUMMERS"] = "off"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, f"{HERE}/../../scripts"]
import numpy as np, pandas as pd
F = 9 / 5
MOST_KM2 = 200.0            # the rival's own limit


def said(miss):
    """miss: measured less estimated, F."""
    m = np.asarray(miss, float)
    return f"typical miss {np.median(np.abs(m)):.1f} F, rms {np.sqrt(np.mean(m ** 2)):.2f}, estimated {abs(m.mean()):.1f} F too {'cool' if m.mean() > 0 else 'warm'} on average"


def estimate(W, rec, d):
    c = W._cols_of(d)
    return rec["intercept"] + sum(rec["coef"][t] * np.nan_to_num(c[t], nan=np.nanmedian(c[t])) for t in rec["terms"])


def hidden(W, d, terms):
    """Each site's estimate from a fit of the others (the terms as they are)."""
    c = W._cols_of(d)
    x, y, w = np.c_[np.ones(len(d)), np.column_stack([c[t] for t in terms])], d.w.to_numpy(float), d.wt.to_numpy(float)
    out = np.empty(len(d))
    for i in range(len(d)):
        k = np.arange(len(d)) != i
        out[i] = x[i] @ W.wls(x[k], y[k], w[k])
    return out


def catchments(csv, shapes, box):
    """The rival's catchments in the box (lon, lat) with its July and August mean, C."""
    import geopandas as gpd
    from shapely.geometry import box as rect
    m = pd.read_csv(csv, usecols=["featureid", "mean_jul_temp", "mean_aug_temp"])
    m["rival"] = (m.mean_jul_temp + m.mean_aug_temp) / 2
    out = []
    for f in shapes:
        crs = gpd.read_file(f, rows=1).crs
        g = gpd.read_file(f, bbox=tuple(gpd.GeoSeries([rect(*box)], crs=4326).to_crs(crs).total_bounds))
        g.columns = [c.lower() if c != "geometry" else c for c in g.columns]
        out.append(g[["featureid", "geometry"]].assign(featureid=g.featureid.astype("int64")).merge(m[["featureid", "rival"]], on="featureid").to_crs(5070))
    return pd.concat(out, ignore_index=True)


def beside(places, cat):
    """places (w: measured, ours; C) with the rival's figure where they lie in one of its catchments and drain what it covers."""
    import geopandas as gpd
    p = gpd.GeoDataFrame(places.drop(columns="geometry", errors="ignore"), geometry=gpd.points_from_xy(places.lon, places.lat), crs=4326).to_crs(5070)
    j = gpd.sjoin(p, cat[["rival", "geometry"]], predicate="within")
    j = j[~j.index.duplicated()]
    return j[j.da_km2 <= MOST_KM2]


def main(args):
    import tempsites as T, watertemp as W
    ready = lambda: W._inputs(W.measured_sites()).dropna(subset=["w", "air", "elev"])
    d = ready()
    rec, used, _ = W._fit_sites(d)
    T.READINGS = {**T.READINGS, "added_reading": T.added_readings}
    new = ready()
    new = new[new.source.eq("added_reading") & ~new.index.isin(d.index)]
    used = used.assign(ours=hidden(W, used, rec["terms"]))
    print(f"{W.AREA}: {len(used):,} fitted places, each hidden in turn: {said((used.w - used.ours) * F)}")
    if len(new):
        new = new.assign(ours=estimate(W, rec, new))
        print(f"  {len(new)} places it never saw: {said((new.w - new.ours) * F)}")
        t = new.assign(measured=(new.w * F + 32).round(1), estimated=(new.ours * F + 32).round(1), miss=((new.w - new.ours) * F).round(1), sq_mi=(new.da_km2 / 2.59).round(1))
        t = t.reindex(t.miss.abs().sort_values(ascending=False).index)
        for r in t.head(8).itertuples():
            print(f"    {r.name}: measured {r.measured:.1f} F ({r.n} readings), estimated {r.estimated:.1f}, {r.sq_mi:.1f} sq mi")
        os.makedirs(f"{HERE}/../tables", exist_ok=True)
        t[["name", "lat", "lon", "sq_mi", "n", "measured", "estimated", "miss"]].to_csv(f"{HERE}/../tables/temp_places_{W.AREA}.csv", index=False)
    if len(args) > 1:
        cat = catchments(args[0], args[1:], (d.lon.min() - .1, d.lat.min() - .1, d.lon.max() + .1, d.lat.max() + .1))
        for name, q in (("fitted places (ours hidden; the rival may know them)", used), ("places neither saw", new)):
            j = beside(q, cat) if len(q) else q
            if len(j) < 5:
                print(f"  beside the rival, {name}: {len(j)} in its catchments, too few")
                continue
            a, b = (j.w - j.ours) * F, (j.w - j.rival) * F
            print(f"  beside the rival, {name}: {len(j)}\n    ours: {said(a)}\n    theirs: {said(b)}\n    ours nearer at {int((a.abs() < b.abs()).sum())}")


if __name__ == "__main__":
    main(sys.argv[1:])
