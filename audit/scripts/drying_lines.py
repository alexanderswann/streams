"""USGS's chance that a lidar stream line is dry on one day or more of a year (3DHP probability of flow, inventory row US-e7365c23; its only
work unit on our maps is the Upper Juniata, on central_pa) against our flow class, and both against the places somebody measured:
    AREA=central_pa python audit/scripts/drying_lines.py <project> <the lines, a map file with chance and up_km>
The lines: tools/flow_lines.py. 2026-12-29: 1,097 mi of our creeks on them. Year-round by our class are 97 % of the miles they give
under one chance in ten of a dry day a year, 86 % of those up to a half, 32 % above. Under 1 sq mi nearly every line has the same 79 %, so
they tell no small creek from another. All 45 places measured in July-October lie on lines called likely wet: 44 are year-round by us.
A line is a reach's where the reach's middle lies within NEAR_M of it; of two, the one that drains more.
"""
import os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, f"{HERE}/../../scripts"]
from state_flows import reaches
TABLE = f"{HERE}/../../data/state_flows.csv.gz"
NEAR_M = 20
DRY = 0.1                   # cfs: a visit that found less found it as good as dry


def at(points, w, near=NEAR_M):
    """Per point the row of the line there with the most stream above it, -1: none."""
    import shapely
    i, j = shapely.STRtree(w.geometry.values).query(np.asarray(points), predicate="dwithin", distance=near)
    d = pd.DataFrame(dict(i=i, j=j, up=w.up_km.to_numpy(float)[j])).sort_values("up", ascending=False).drop_duplicates("i").set_index("i")
    return d.j.reindex(range(len(points))).fillna(-1).astype(int).to_numpy()


def main(project, lines, states=TABLE):
    import geopandas as gpd
    import handflow as H
    from config import AREA, CRS as crs
    w = gpd.read_file(lines).to_crs(crs)
    w = w[w.chance.notna()].reset_index(drop=True)
    s = reaches(project, AREA, crs)
    s["mi"] = s.length / 1609.344
    k = at(s.geometry.interpolate(.5, normalized=True).values, w)
    m = s[k >= 0].assign(chance=w.chance.to_numpy()[k[k >= 0]])
    m["ka"] = m.area_full_km2.fillna(m.area_km2) / 2.58999
    print(f"{AREA}: {len(m):,} of our reaches ({m.mi.sum():,.0f} mi) on one of USGS's {len(w):,} lines")
    m["theirs"] = pd.cut(m.chance, [-1, .1, .5, .9, 1.01], right=False, labels=["under 10 %", "10-50 %", "50-90 %", "90 % or more"])
    print("  miles by our class and USGS's chance of a dry day a year:\n" + m.pivot_table(index="flow", columns="theirs", values="mi", aggfunc="sum", fill_value=0, observed=False).round(0).astype(int).to_string())
    m["size"] = pd.cut(m.ka, [0, .1, .25, .5, 1, 2, 5, 1e4], labels=["under 0.1", "0.1-0.25", "0.25-0.5", "0.5-1", "1-2", "2-5", "5 or more"])
    t = m.groupby("size", observed=True).agg(reaches=("sid", "size"), chance=("chance", "median"), year_round=("flow", lambda x: round(np.mean(x == "perennial"), 2)))
    print("  by drainage, sq mi: USGS's middle chance and our share of year-round\n" + t.round(2).to_string())
    flow = f"{project}/data/raw/{AREA}/_shared/flow"
    t = None
    if states:
        t = pd.read_csv(states, dtype={"place": str})
        t = t[t["map"].eq(AREA)]
    # every day a place was measured, July to October: did it run?
    d = pd.concat([pd.read_csv(f"{flow}/{n}", dtype={"site_no": str})[["site_no", "date", "cfs"]] for n in (H.HAND, H.SHORT)] +
                  ([t.rename(columns={"place": "site_no"})[["site_no", "date", "cfs"]]] if states else []), ignore_index=True)
    d = d[pd.to_datetime(d.date).dt.month.between(*H.MONTHS)]
    x = pd.read_csv(f"{flow}/{H.SITES}", dtype={"site_no": str})[["site_no", "name", "lat", "lon", "area_km2"]]
    if states:
        y = t.drop_duplicates("place")
        x = pd.concat([x, pd.DataFrame(dict(site_no=y.place, name=y["name"], lat=y.lat, lon=y.lon, area_km2=pd.to_numeric(y.drainage_sqmi) * 2.58999))], ignore_index=True)
    x = gpd.GeoDataFrame(x, geometry=gpd.points_from_xy(x.lon, x.lat), crs=4326).to_crs(crs)
    x = x.merge(d.groupby("site_no").cfs.agg(days="size", least="min").reset_index(), on="site_no")
    j = at(x.geometry.values, w, 60)
    x["chance"] = np.where(j >= 0, w.chance.to_numpy(float)[np.maximum(j, 0)], np.nan)
    x["km_up"] = np.where(j >= 0, w.up_km.to_numpy(float)[np.maximum(j, 0)], np.nan)
    near = s.sindex.nearest(x.geometry.values, max_distance=100, return_all=False)
    x["ours"] = None
    x.loc[x.index[near[0]], "ours"] = s.flow.to_numpy(object)[near[1]]
    v = x[x.chance.notna() & x.ours.notna()]
    print(f"  measured in July-October on both: {len(v)} places")
    for name, q in (("USGS says likely dry a day a year (50 % or more)", v[v.chance >= .5]), ("USGS says likely not", v[v.chance < .5])):
        print(f"    {name}: {len(q)} places, {int((q.least < DRY).sum())} ever found under {DRY} cfs, ours year-round at {int((q.ours == 'perennial').sum())}, {int(((q.ours == 'perennial') & (q.least < DRY)).sum())} of those found so")
    v.drop(columns="geometry").to_csv(f"{os.path.dirname(os.path.abspath(lines))}/drying_places.csv", index=False)


if __name__ == "__main__":
    main(*sys.argv[1:3])
