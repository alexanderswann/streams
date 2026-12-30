"""Names, stream type and fish history for the cards and the search (the user, 2026-12-28), into output/<map>/facts.js,
which the page loads when a creek's card or the search first needs it (map_facts.js):

  names    the river sections and creeks the states' fish agencies name themselves (streamnames.py)
  type     spring creek, limestone, freestone, tailwater or not known, with the numbers that say so (streamtype.py, springs.py)
  history  the fish surveys and the stockings by year and species, with their sources (fishhistory.py)

All three stand outside the scores: this step runs after the map is made, reads what the map's own steps wrote and
writes the one file. No score, colour, filter or tile reads it, and without it the page is as it was.
Run after 06_map.py (the reaches' numbers are its tiles'); facts.js says which map it was made for (its reaches' count),
and the page passes over one made for another."""
import json, os, re
import numpy as np, pandas as pd, geopandas as gpd, shapely
from shapely.geometry import shape
from config import AREA_STATES, CRS, MAP_OUT
import fishhistory, measured, springs, streamnames, streamtype, tiles

OUT = f"{MAP_OUT}/facts.js"
AT_M = 60.0            # a map reach's row: the nearest line of its name and score this near its middle (the page's lines are
                       # smoothed and drawn on lidar: 4 m off the table's in the middle, 42 m at most, Lexington)
LINKS = {"Virginia DWR": "https://dwr.virginia.gov/fishing/trout/", "West Virginia DNR": "https://wvdnr.gov/fishing/fish-stocking/",
         "Shenandoah National Park": "https://www.nps.gov/shen/learn/nature/fish.htm",
         "USGS brook trout counts": "https://doi.org/10.5066/P9DQID6G",
         "Virginia DEQ": "https://geohub-vadeq.hub.arcgis.com/", "West Virginia DEP": "https://tagis.dep.wv.gov/"}


def packed(ids):
    """reach numbers as steps: 5,6,7,40 -> "5,1,1,33" """
    a = np.asarray(sorted(ids), int)
    return ",".join(map(str, np.diff(a, prepend=0)))


def reaches():
    """the map's reaches in its tiles' order, the reach a reservoir covers marked (lk)"""
    F = tiles.load_js(f"{MAP_OUT}/map3d_data.js")["streams"]["features"]
    P = [f["properties"] for f in F]
    g = gpd.GeoDataFrame({"name": [p.get("n") for p in P], "x": [p.get("x") for p in P], "y": [p.get("y") for p in P], "fs": [p.get("fs") for p in P],
                          "a": [p.get("a") for p in P], "k": [p.get("k") for p in P], "lk": [bool(p.get("lk")) for p in P],
                          "mz": [tiles.stream_minzoom(p) for p in P]},
                         geometry=[shape(f["geometry"]) for f in F], crs=4326).to_crs(CRS)
    g["id"] = np.arange(len(g))
    g["base"] = g["name"].fillna("").astype(str).str.replace(" (side channel)", "", regex=False)
    g["creek"] = streamnames._creeks_of(g)
    return g


def types(g, sp):
    """per reach the type, sure or likely, why and its numbers, from the ranked table's reach its middle lies on"""
    r = pd.read_csv(f"{MAP_OUT}/stream_reaches_ranked.csv", low_memory=False)
    d = gpd.read_file(f"{MAP_OUT}/streams_drawn.gpkg", columns=["sid"]).to_crs(CRS).merge(r, on="sid")
    none = pd.Series(np.nan, index=d.index)
    col = lambda c: d[c] if c in d else none
    area = d.area_full_km2.fillna(d.area_km2)
    below = col("below_dam")
    t = gpd.GeoDataFrame(dict(
        area=area, seen=d.area_edge_km2 / area.clip(lower=1e-6), grad=d.gradient_pct, carb=col("carb_ws"),
        on=col("rock").map({"carb": 1, "mix": 0.5, "sed": 0, "xtl": 0, "vol": 0, "unc": 0}), rock=col("rock"),
        # the late-summer low its card tells (06_map.py leaves it in the table: measured where it was, handflow.py), else the model's
        dry=pd.to_numeric(col("low_cfs"), errors="coerce").fillna(d.dry_cfs).fillna(0),
        # (the reservoir whose water it is, as far down as the score goes by it, and whether that is still cold: tailwaters.temper())
        tail=col("tailwater").fillna(col("below_res").where(pd.to_numeric(col("tail_c"), errors="coerce").notna())), cold=col("tailwater").notna(), dam=below.where(below.notna() & ~below.fillna("").astype(str).str.startswith("in:")), len_m=d.length),
        geometry=d.geometry.values, crs=CRS)
    m, usual = measured.on_reaches(t.geometry.values, d["name"].tolist(), area.to_numpy(float), t["tail"])
    t["swing"], t["alk"], t["tail_f"] = m.swing.to_numpy(), m.alk.to_numpy(), pd.to_numeric(col("tail_c"), errors="coerce") * 9 / 5 + 32
    # (told only where a thermometer below the dam speaks: a reservoir's depth or the state's class says cold, not how cold)
    t["tail_f"] = t["tail_f"].where(col("tail_why").fillna("").astype(str).str.startswith(("a thermometer", "readings by hand")))
    o = streamtype.classify(t, sp).join(t[["carb", "tail", "dam", "dry", "tail_f"]])
    # the number a measured type stands on: the swing between summer and winter water (F), the alkalinity (mg/L) or the river's
    # summer water (F)
    o["num"] = np.select([o.why == "steady", o.why.isin(["hard", "soft", "softwater"]), o.why.isin(["dam", "warm"])],
                         [o.swing * (usual or np.nan), o.alk, o.tail_f], np.nan)
    print(f"stream types: {int(m.alk.notna().sum())} reaches with measured alkalinity, {int(m.swing.notna().sum())} with summer and winter "
          f"water (usual swing {f'{usual:.0f} F' if usual else 'not known: too few sites'}); measurements decide on {int(o.num.notna().sum()):,}")
    mid = gpd.points_from_xy(g.x, g.y, crs=4326).to_crs(CRS)
    i, j = shapely.STRtree(t.geometry.values).query(mid, predicate="dwithin", distance=AT_M)
    m = shapely.distance(np.asarray(mid)[i], t.geometry.values[j])
    ok = (g.base.to_numpy()[i] == d["name"].fillna("").astype(str).str.replace(" (side channel)", "", regex=False).to_numpy()[j]) \
        & ~(np.abs(g.fs.to_numpy(float)[i] - d.fish_score.to_numpy(float)[j]) > 1.01)
    q = pd.DataFrame(dict(i=i[ok], j=j[ok], m=m[ok])).sort_values(["i", "m"]).drop_duplicates("i")
    at = np.full(len(g), -1)
    at[q.i.to_numpy()] = q.j.to_numpy()
    print(f"stream types: {int((at < 0).sum())} of {len(g):,} reaches without their row in stream_reaches_ranked.csv")
    out = o.reindex(np.where(at < 0, len(o), at)).reset_index(drop=True)
    out.loc[at < 0, ["type", "why"]] = ["?", "norock"]
    out.loc[g.lk.to_numpy(), "type"] = " "                        # (water under a lake is no creek)
    return out


def letters(v, top):
    """a number a reach, 0 to top, as one character each (code 40 + the number, passing over the backslash; from 85 on code
    192 + what is over it; "~" none), so the file packs small"""
    v = np.asarray(v, float)
    n = np.clip(np.nan_to_num(np.round(v)), 0, top).astype(int)
    one = [chr(40 + k + (40 + k >= 92)) if k < 85 else chr(192 + k - 85) for k in range(top + 1)]
    return "".join("~" if x != x else one[k] for x, k in zip(v, n))


def main():
    for p in (OUT, OUT + ".gz"):
        if os.path.exists(p):
            os.remove(p)
    g = reaches()
    n = len(g)
    lon, lat = g.x.to_numpy(float), g.y.to_numpy(float)
    bounds = tuple(g.to_crs(4326).total_bounds)
    ctx = f"{MAP_OUT}/context"
    src = []
    def who(name):
        if name not in src:
            src.append(name)
        return src.index(name)
    stock = fishhistory.load_stock(ctx)
    if stock is not None:
        stock = stock.to_crs(CRS)

    # ---- names
    rows, notes = streamnames.read(g[["id", "name", "fs", "a", "k", "geometry"]], AREA_STATES, stock)
    for x in notes:
        print("  no name:", " · ".join(map(str, x)))
    names = []
    geo = g.to_crs(4326).geometry
    for r in rows:
        ids = r["ids"]
        b = shapely.total_bounds(geo.iloc[ids].values)
        u = shapely.union_all(g.geometry.iloc[ids].values)               # its label: the middle of its longest run of water
        c = u.centroid
        m = ids[int(np.argmin(g.geometry.iloc[ids].distance(c)))]
        names.append(dict(n=r["name"], k=r["kind"][0], r=r["river"], v=r["also"] or None, a=r["start"], b=r["end"], m=r["mi"], l=r["line_mi"], c=r["place"], e=r["cls"] or None, s=who(r["who"]), t=r["state"],
                          u=r["url"], p=[round(lon[m], 5), round(lat[m], 5)], j=m, z=int(g.mz[m]), h=[[i, round(a / 1609.344, 1), round(b / 1609.344, 1)] for i, (a, b) in r["partly"].items()] or None, q=[round(float(x), 4) for x in b], i=packed(ids)))
    kinds = pd.Series([f"{r['state']} {r['kind']}" for r in rows], dtype=object).value_counts().to_dict()
    print(f"names: {kinds or 'none (no agency read for ' + ', '.join(AREA_STATES) + ')'}")

    # ---- types
    sp = springs.read(AREA_STATES, CRS, g.total_bounds)
    t = types(g, sp)
    mi = g.length / streamtype.MI
    print("stream types, miles:", {k: round(v) for k, v in mi.groupby(t.type.to_numpy()).sum().items()}, f"; {len(sp):,} springs in the states' inventories, {int((sp.q > 0).sum()) if len(sp) else 0} measured")
    typ = np.where(t.sure.fillna(True).astype(bool), t.type, t.type.str.lower())
    whys = {"dam": "d", "below": "b", "norock": "n", "springs": "s", "lime": "l", "outside": "o", "between": "m", "slow": "w", "free": "f",
            "warm": "h", "steady": "y", "hard": "a", "soft": "e", "softwater": "r"}
    fed = (t.share >= streamtype.SPR_FED) & (t.cfs >= 0.1)
    spr = {int(i): [round(float(t.cfs[i]), 1), int(t.n[i]), round(float(t["dry"][i]), 1 if t["dry"][i] >= 0.95 else 2)]
           + ([round(float(t.lo[i]), 1), round(float(t.hi[i]), 1)] if t.again[i] else []) for i in np.flatnonzero(fed.to_numpy())}
    dams, dam = [], {}
    for i, a, b in zip(range(n), t["tail"], t["dam"]):
        d = a if isinstance(a, str) else b if isinstance(b, str) else None
        if d:
            if d not in dams:
                dams.append(d)
            dam[i] = dams.index(d)
    by = pd.Series(dam).groupby(pd.Series(dam)).groups if dam else {}
    num = {int(i): int(round(float(v))) for i, v in t.num.items() if v == v}
    T = dict(t="".join(typ), w="".join(whys.get(x, "n") for x in t.why), l=letters(t.carb * 100, 100), g=letters(np.sqrt(np.clip(t.grad, 0, 64)) * 10, 80),
             s=spr, m=num, d=dams, di=[packed(by[k]) for k in range(len(dams))], sw=sorted(set(sp.who)) if len(sp) else [])

    # ---- history
    h = fishhistory.build(g, ctx, stock, bounds)
    print(*h["notes"], sep="\n")
    spp = []
    def codes(s):
        for x in s:
            if x not in spp:
                spp.append(x)
        return [spp.index(x) for x in s]
    H = [dict(i=packed(c["ids"]), v=[[x, y, [[yr or 0, [who(w) for w in ws], codes(s)] + ([k] if k is not None else []) for yr, ws, s, k in z]] for x, y, z in c["sites"]],
              s=c["lines"]) for c in h["creeks"]]
    S = [dict(i=packed(x["ids"]), w=x["where"], c=x["place"], d=int(x["dh"]), s=who(x["who"]),
              y=[[y, a, m, codes(s)] + ([f] if f else []) for y, (a, m, s, f) in sorted(x["years"].items(), reverse=True)]) for x in h["lines"]]
    first = {}
    for x in h["lines"]:
        first[x["who"]] = min(first.get(x["who"], "9999"), x["since"])
    D = dict(v=1, n=n, src=[[s, LINKS.get(s)] for s in src], names=names, type=T, sp=spp, creeks=H, stock=S,
             since={who(k): v for k, v in first.items()})
    js = "window.STREAM_FACTS=" + json.dumps(D, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + ";\n"
    with open(OUT + ".tmp", "w", encoding="utf-8") as f:
        f.write(js.replace("</", "<\\/"))
    os.replace(OUT + ".tmp", OUT)
    print(f"facts.js: {len(js.encode()):,} bytes: {len(names)} names, {n:,} types, {len(H):,} creeks with a history, {len(S)} stocked lines")


if __name__ == "__main__":
    main()
