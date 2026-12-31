"""The streams Vermont's Water Quality Standards call warm water fish habitat (Appendix A of its Environmental Protection Rule Chapter 29A; inventory row
VT-642a83bb; every other stream is cold water habitat by the same rule) against the map's water temperature and fish score there:
    AREA=central_vt python audit/scripts/warm_waters.py <project>
The list, written out by hand from the rule as EPA posts it (read 2026-12-30): data/vt_warm_waters.csv (streams only; its lakes, ponds and wetlands are left out). A limit
in the text (a dam, an outfall, a road) is a line of longitude or latitude there, good to about half a mile. "all waters west of Route 22A" is
Dead Creek and East Creek, the two of a size to be fished. season: some are warm water habitat from June to September only.
The label is a legal class, not a measurement: it shows where to look, and moves no score by itself.
"""
import os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
LIST = f"{HERE}/../../data/vt_warm_waters.csv"


def listed(names, lon, lat, table):
    """Per reach the row of the list it falls under (-1: none): its name, inside the row's limits. A row of season "none" is none."""
    out = np.full(len(names), -1)
    names, lon, lat = np.asarray(names, object), np.asarray(lon, float), np.asarray(lat, float)
    for i, r in enumerate(table.itertuples()):
        if r.season == "none":
            continue
        k = names == r.name
        for v, lim, up in ((lon, r.west, True), (lat, r.south, True), (lon, r.east, False), (lat, r.north, False)):
            if np.isfinite(lim):
                k &= (v >= lim) if up else (v <= lim)
        out[k] = i
    return out


def main(project):
    import geopandas as gpd
    area = os.environ["AREA"]
    s = gpd.read_file(f"{project}/output/{area}/streams_drawn.gpkg", columns=["sid"]).to_crs(5070).drop_duplicates("sid")
    s = s.merge(pd.read_csv(f"{project}/output/{area}/stream_reaches_ranked.csv", low_memory=False)[["sid", "name", "water_aug", "fish_score", "trout_water"]].drop_duplicates("sid"), on="sid")
    c = s.geometry.representative_point().to_crs(4326)
    t = pd.read_csv(LIST)
    s = s.assign(row=listed(s.name, c.x, c.y, t), mi=s.length / 1609.344, f=s.water_aug * 1.8 + 32)
    w = s[s.row >= 0]
    if not len(w):
        print(f"{area}: none of the list's streams is on this map")
        return
    mid = lambda g, v: float(np.average(g[v].fillna(g[v].median()), weights=g.mi))
    print(f"{area}: {w.mi.sum():.0f} mi of {w.name.nunique()} streams are the state's warm water habitat: {mid(w, 'f'):.1f} F and a fish score of {mid(w, 'fish_score'):.0f} on the map "
          f"(all other reaches: {mid(s[s.row < 0], 'f'):.1f} F, {mid(s[s.row < 0], 'fish_score'):.0f}); {w.mi[w.fish_score >= 60].sum():.0f} mi score 60 or more, {w.mi[w.trout_water.notna()].sum():.0f} mi have a trout record")
    for n, g in sorted(w.groupby("name"), key=lambda x: -mid(x[1], "fish_score")):
        print(f"  {n}: {g.mi.sum():.1f} mi, {mid(g, 'f'):.1f} F, score {mid(g, 'fish_score'):.0f} ({g.fish_score.max():.0f} at best); {t.limits[g.row.iloc[0]]}")


if __name__ == "__main__":
    main(sys.argv[1])
