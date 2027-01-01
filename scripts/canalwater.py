"""Water that a canal brings into a creek below the place where the creek was measured. There that place says too little: West Fork Granite
Creek (Jackson) read "measured here, low flow about 9.3 cfs" by a gauge half a mile above the mouth of a canal from the Snake that brought
80 to 180 cfs from June to October (2026-12-31). One rule for both steps that let a place speak for a stretch:
  06_map.py     the card's low flow: no figure, not "measured", and why (on_cards())
  todaylive.py  today's score: the gauge isn't the stretch's own, and the words of wading count the canal's record
The canals are NHD's (336, canals and ditches), by where they end; a canal that takes water out says nothing here."""
import glob, os
import numpy as np, pandas as pd

AT_M = 300.0                # a place this far from its stretch at most is on it
MOUTH_M = 40.0              # a canal ends in a creek this near its line
PAST_M = 50.0               # ... and this far below the place at least
SAME_M = 100.0              # two places this near are one
GROWN = 1.5                 # followed down the creek until it drains this many times what it does at the place
HEAD_M, SOURCE = 100.0, 0.5 # a canal without a record counts where it starts this near a stream that drains this share of the creek or more: a
                            # field's drain, 146 yards long, says nothing of Flat Creek at 142 sq mi or Otter Creek at 846 (2026-12-31)
CARRIES = 1.0               # ... one with a record where it carried this much (cfs) in its usual half-month at the most
DAYS = 15                   # days on record a half-month of the canal's needs
SUMMER = slice(12, 20)      # the half-months from July to October


def canals(shared):
    """NHD's canals and ditches in all the area's boxes, as lines in EPSG:5070; None: no file to read them from."""
    import geopandas as gpd, pyogrio
    files = sorted(glob.glob(f"{os.path.dirname(shared)}/*/nhd_flowlines.gpkg"))
    if not files:
        print("NOTE: no nhd_flowlines.gpkg beside the map's data: canals that bring water in below a measured place aren't looked for")
        return None
    got = []
    for f in files:
        i = pyogrio.read_info(f)
        num = i["dtypes"][list(i["fields"]).index("ftype")] != "object"
        got.append(gpd.read_file(f, columns=["ftype"], where="ftype = 336" if num else "ftype in ('336', 'CanalDitch')").to_crs(5070))
    return [q for g in pd.concat(got).geometry.drop_duplicates() for q in (g.geoms if g.geom_type.startswith("Multi") else [g])]


def _flat(xy):
    import geopandas as gpd
    return gpd.GeoSeries(gpd.points_from_xy(*np.asarray(xy, float).T), crs=4326).to_crs(5070).values


def _lines(lines):
    """the stretches as lines in EPSG:5070, all at once."""
    import shapely
    n = [len(c) for c in lines]
    xy = _flat([c[:2] for q in lines for c in q])
    return shapely.linestrings(np.column_stack([shapely.get_x(xy), shapely.get_y(xy)]), indices=np.repeat(np.arange(len(n)), n))


def heads(C, mouth):
    """where the water of the canal with this last line comes in: the upper ends of all lines that run into it."""
    import shapely
    into = {}
    for q in C:
        into.setdefault(tuple(np.round(q.coords[-1][:2])), []).append(q)
    run, seen, out = [mouth], set(), []
    while run:
        q = run.pop()
        a = tuple(np.round(q.coords[0][:2]))
        if a in seen:
            continue
        seen.add(a)
        run += into.get(a, [])
        if a not in into:
            out.append(shapely.Point(q.coords[0]))
    return out


def led_in(shared, lines, km2, lake, places):
    """{stretch: {by: the numbers of the places above the canal, and with a record cfs: the canals' usual flow by half-month (nan: not
    known), years: (first, last); own: True where it is only the creek's water, taken out above the place and brought back}}: the stretches below such a mouth, from the one the canal ends in down to the next measured place, a
    lake or GROWN times the drainage.
    lines: each stretch's points (lon, lat), the upper end first; km2, lake: its drainage, whether it is a lake's water;
    places: [(stretch, lon, lat)], where the creeks were measured. A mouth counts where the canal has a record, or takes its water from a
    stream of some size (heads())."""
    import shapely
    C = canals(shared) if places else None
    if not C:
        return {}
    top = {tuple(np.round(q.coords[0][:2])) for q in C}
    mouth = [q for q in C if tuple(np.round(q.coords[-1][:2])) not in top]
    if not mouth:
        return {}
    tree, kept = shapely.STRtree([shapely.Point(q.coords[-1]) for q in mouth]), {}
    def line(i):
        if i not in kept:
            kept[i] = shapely.LineString([(q.x, q.y) for q in _flat([c[:2] for c in lines[i]])])
        return kept[i]
    key, start, out = lambda c: (round(c[0], 5), round(c[1], 5)), {}, {}
    for i, c in enumerate(lines):
        q = start.get(key(c[0]))
        if q is None or km2[i] > km2[q]:
            start[key(c[0])] = i
    reach, ka = shapely.STRtree(_lines(lines)), np.asarray(km2, float)
    def runs_to(j, i):                      # is this stretch on the creek, or a feeder of it, above that one?
        for _ in range(400):
            j = start.get(key(lines[j][-1]))
            if j is None or j == i:
                return j == i
        return False
    def brings(k, i, walked, spot):         # 0 no more than a field's drain, or the creek's water taken below the place; 1 its water taken above it; 2 another's
        rec = record(shared, C, [mouth[k]])
        if rec:
            return 2 * (np.nanmax(rec["cfs"]) >= CARRIES)
        at = [(j, h) for h in heads(C, mouth[k]) for j in reach.query(h, predicate="dwithin", distance=HEAD_M) if ka[j] >= SOURCE * ka[i]]
        return max([(1 if runs_to(j, walked[0]) else 2) if j not in walked else int(j == walked[0] and line(j).project(h) < spot) for j, h in at], default=0)
    on = {}
    for n, ((i, _, _), at) in enumerate(zip(places, _flat([p[1:] for p in places]))):
        on.setdefault(i, []).append((line(i).project(at), n, line(i).distance(at) <= AT_M))
    for i0, spots in on.items():
        for spot, n, sure in spots:
            if not sure:                    # (a place mapped far off its creek ends another's walk, but starts none)
                continue
            i, past, seen, canal = i0, spot, [], None
            while i is not None and i not in seen and km2[i] <= GROWN * km2[i0] and not lake[i]:
                seen.append(i)
                if any(o > past + SAME_M for o, _, _ in on.get(i, [])):            # measured again further down
                    break
                if canal is None:
                    hit = {k: brings(k, i, seen, spot) for k in tree.query(line(i).buffer(MOUTH_M), predicate="intersects") if line(i).project(tree.geometries[k]) > past + PAST_M}
                    canal = [mouth[k] for k, v in hit.items() if v] or None
                    own = max(hit.values(), default=0) == 1
                if canal is not None:
                    was = out.get(i, {})
                    out[i] = {**record(shared, C, canal), "by": {n} | was.get("by", set()), "own": own and was.get("own", True)}
                i, past = start.get(key(lines[i][-1])), past - line(i).length          # (the way from the place goes on across the stretches)
    return out


def record(shared, C, mouths):
    """what the canals that end at a creek carried when they were measured: of each the USGS record nearest its mouth along it (or the canal
    that feeds it), the median of the days on record by half-month. {} where one has no record."""
    import geopandas as gpd
    path, cfs, years = f"{shared}/flow/hand_sites.csv", np.zeros(24), []
    if not os.path.exists(path):
        return {}
    st = pd.read_csv(path, dtype={"site_no": str})
    st = st[[os.path.exists(f"{shared}/flow/daily_{s}.csv") for s in st.site_no]]
    xy = gpd.GeoSeries(gpd.points_from_xy(st.lon, st.lat), crs=4326).to_crs(5070).values
    for c in mouths:
        run, best = c, None
        for _ in range(6):                                                  # up the canal, line by line
            d = [run.distance(q) for q in xy]
            near = [k for k in np.argsort(d) if d[k] <= 60]
            if near:
                best = max(near, key=lambda k: run.project(xy[k]))
                break
            up = [q for q in C if q.coords[-1][:2] == run.coords[0][:2]]
            if not up:
                break
            run = up[0]
        v = pd.read_csv(f"{shared}/flow/daily_{st.site_no.iat[best]}.csv").dropna() if best is not None else []
        if not len(v):
            return {}
        t = pd.to_datetime(v.date)
        q = v.cfs.groupby(((t.dt.month - 1) * 2 + (t.dt.day > 15)).values).agg(["median", "size"])
        cfs += q["median"].where(q["size"] >= DAYS).reindex(range(24)).values
        years += [t.dt.year.min(), t.dt.year.max()]
    return dict(cfs=cfs, years=(int(min(years)), int(max(years))))


def words(rec):
    """The card's words in place of a low flow."""
    v = np.asarray(rec["cfs"], float)[SUMMER] if "cfs" in rec else np.array([np.nan])
    q = float(np.nanmedian(v)) if np.isfinite(v).any() else 0
    if q < 1:
        return "a canal brings more water into this creek, and no gauge says how much, so no low flow is given"
    q, (a, b) = float(f"{q:.1g}") if q < 100 else round(q, -1), rec["years"]
    return (f"a canal brings more water into this creek (about {q:.0f} cfs from July to October when it was measured, "
            f"{a if a == b else f'{a} to {b}'}), and no gauge says how much today, so no low flow is given")


BACK = "; a canal takes water out above that place and brings it back below it, so more can run here"


def on_cards(s, shared, places, goes_by):
    """s (06_map.py's reaches, after handflow.on_cards()) with no low flow, nor a yearly mean, on the stretches below such a canal: flow_from
    "canal", canal_note the words. places: handflow's, [(row, lon, lat)]; goes_by: per row the number of the place its figure goes by, -1
    none. A figure by a place below the canal's mouth stands, a stretch below a dam keeps the dam's words, and where a canal only brings the
    creek's own water back the figure stays and the card says so (BACK: Flat Creek near Jackson)."""
    import shapely
    s = s.copy()
    s["canal_note"] = pd.Series([None] * len(s), index=s.index, dtype=object)
    lines = [shapely.get_coordinates(g) for g in s.to_crs(4326).geometry.values]
    led = led_in(shared, lines, pd.to_numeric(s.area_full_km2.fillna(s.area_km2)).to_numpy(float), s.water_class.eq("reservoir").to_numpy(bool), places)
    back = [i for i in led if led[i]["own"] and goes_by[i] in led[i]["by"] and isinstance(s.low_note.iat[i], str)]
    if back:
        s.loc[s.index[back], "low_note"] = [s.low_note.iat[i] + BACK for i in back]
    row = [i for i in led if not led[i]["own"] and s.flow_from.iat[i] != "dam" and (goes_by[i] < 0 or goes_by[i] in led[i]["by"])]
    on = s.index[row]
    if len(row):
        for c in ("flow_from", "low_from", "low_note", "mean_from", "flow_years_at"):
            s[c] = s[c].astype(object)
        s.loc[on, ["low_cfs", "low_cfs_dry", "q_ann_cfs"]] = np.nan
        s.loc[on, ["low_from", "low_note", "flow_years_at"]] = None
        s.loc[on, ["flow_from", "mean_from"]] = "canal"
        s.loc[on, "canal_note"] = [words(led[i]) for i in row]
    print(f"below a canal that brings water in under the measured place, so no flow figure: {len(row)} reaches, "
          f"{s.loc[on].to_crs(5070).length.sum() / 1609.344:.1f} mi" + "".join(f"; {n}" for n in s.loc[on, "sid"])
          + f". Told that it brings the creek's own water back: {len(back)}")
    return s
