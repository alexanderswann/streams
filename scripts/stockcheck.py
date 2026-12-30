"""The build's two checks of stocked water, per state (2026-12-29: nine lists named waters no map showed, and Virginia's 318 miles of
stocked lines showed as 872; neither was counted anywhere).
  waters   of the waters the state's newest lists name, that lie on a creek the map draws, how many have a stocked reach there
  miles    the miles marked as stocked on the state's own lines and sections, against the miles of drawn creek those lines run along
           (lines_mi: all their miles, drawn or not). Reaches only "somewhere on
           this creek" (a site, a name) are counted apart, for no line says how many they should be
11_context.py writes them (context/stock_check.csv) and the publish gate (build_stamp.py) refuses a map with one out of range."""
import geopandas as gpd, numpy as np, pandas as pd, shapely

WATERS_MIN = 0.9            # of a state's listed waters on drawn creeks, marked
MILES = (0.75, 1.3)         # the miles marked on lines, as a share of the miles of drawn creek the state's lines run along
FEW = 5                     # fewer waters, or miles, than this are told but fail nothing
NEAR = 55.0                 # m: as far beside a listed line as a reach may lie on it (stocked.STOCK_M beside a line's 25 m)
SITE = 3000.0               # m: a site speaks for its creek this far (stocked.STOCK_PT_M)
COLS = ["state", "listed", "marked", "missed", "lines_mi", "drawn_mi", "marked_mi", "partly_mi", "somewhere_mi", "until_mi", "ok", "why"]


def check(reaches, stock_w, lists, same_water, few=FEW):
    """A row a state (COLS). reaches: the map's reaches with name, in_lake, stock_prog, stock_where, stock_until and trout_stocked;
    stock_w: troutdata.stocked_waters(); lists: troutdata.stock_lists()."""
    r = reaches.reset_index(drop=True)
    lake = r["in_lake"].fillna(False).astype(bool) if "in_lake" in r else pd.Series(False, index=r.index)
    r = r[~lake.to_numpy()].reset_index(drop=True)
    r["mi"] = r.length / 1609.344
    st = r.stock_prog.astype("string").str.split(":").str[0]
    where = r.stock_where.where(st.notna())
    until = r.stock_until if "stock_until" in r else pd.Series(None, index=r.index, dtype=object)      # (stocked until a year: marked, with its year)
    col = lambda c: lists[c] if c in lists else pd.Series("", index=lists.index)
    q = lists[(lists.geometry.notna() & col("why").fillna("").eq("")).to_numpy()]
    q = q[~col("how").reindex(q.index).fillna("").astype(str).eq("lake")]
    yr = pd.to_numeric(q.year, errors="coerce")
    q = q[(yr.eq(yr.groupby(q.state).transform("max")) | yr.isna()).to_numpy()]        # (no year: the stocked waters a state's reader placed)
    states = sorted({*q.state.dropna(), *stock_w.prog.astype(str).str.split(":").str[0], *st.dropna()}) if len(stock_w) or len(q) else sorted(st.dropna().unique())
    named = r["name"].astype("string").fillna("")
    out = []
    for s_ in states:
        seen, missed = {}, []
        for x in q[q.state.eq(s_)].itertuples():
            g, pts = x.geometry, x.geometry.geom_type in ("Point", "MultiPoint")
            at = np.sort(r.sindex.query(g, predicate="dwithin", distance=SITE if pts else NEAR))
            if not pts and len(at):                 # (its line runs along the reach: one that ends at a border or a mouth only touches it)
                along = shapely.length(shapely.intersection(r.geometry.values[at], g.buffer(NEAR)))
                at = at[along >= 0.5 * shapely.length(r.geometry.values[at])]
            own = [i for i in at if same_water(named[i], x.water)]
            at = own or ([] if pts else list(at))      # (a line along a creek the map names otherwise is that creek: stocked.marked)
            if at:                                  # (a water the map draws no creek for is no miss of the marks)
                k = (x.water, x.where)
                seen[k] = seen.get(k, False) or bool(st[at].notna().any() or until[at].notna().any())
        missed = [w for (w, _), ok in seen.items() if not ok]
        lines = stock_w[(stock_w.prog.astype(str).str.split(":").str[0].eq(s_) & ~stock_w.point.astype(bool)).to_numpy()]
        lines = lines[~lines["somewhere"].fillna(False).astype(bool).to_numpy()] if "somewhere" in lines else lines
        lines_mi = drawn_mi = 0.0
        if len(lines):
            zone = shapely.union_all(lines.geometry.values)
            lines_mi = zone.area / 50 / 1609.344     # (a line buffered 25 m on both sides)
            at = np.unique(r.sindex.query(zone, predicate="intersects"))
            names = lines.Name.astype(str).unique()
            own = np.array([not named[i] or any(same_water(named[i], n) for n in names) for i in at], dtype=bool)
            near = shapely.intersection(r.geometry.values[at], shapely.buffer(zone, 30))
            drawn_mi = float(shapely.length(near)[own & (shapely.length(near) >= 0.25 * shapely.length(r.geometry.values[at]))].sum()) / 1609.344
        mine = st.eq(s_).fillna(False)
        here, part, some = (float(r.mi[mine & where.eq(w)].sum()) for w in ("here", "part", "creek"))
        n, m = len(seen), len(seen) - len(missed)
        why = []
        if n >= few and m < WATERS_MIN * n:
            why.append(f"waters: {n - m} of {n} listed waters on creeks the map draws have no stocked reach ({', '.join(sorted(set(missed))[:8])})")
        if max(drawn_mi, here + part) >= few:
            if here + part > MILES[1] * max(drawn_mi, 0.1):
                why.append(f"miles: {here + part:.0f} mi marked where the state's lines run along {drawn_mi:.0f} mi of drawn creek")
            if here + part < MILES[0] * drawn_mi:
                why.append(f"miles: {here + part:.0f} mi marked of {drawn_mi:.0f} mi of the state's lines on drawn creeks")
        out.append(dict(state=s_, listed=n, marked=m, missed="; ".join(sorted(set(missed))), lines_mi=round(lines_mi, 1), drawn_mi=round(drawn_mi, 1), marked_mi=round(here + part, 1),
                        partly_mi=round(part, 1), somewhere_mi=round(some, 1), until_mi=0.0, ok=not why, why="; ".join(why)))
    if "stock_until" in r and r.stock_until.notna().any():
        out.append(dict(state="(until)", listed=0, marked=0, missed="", lines_mi=0, drawn_mi=0, marked_mi=0, partly_mi=0, somewhere_mi=0,
                        until_mi=round(float(r.mi[r.stock_until.notna()].sum()), 1), ok=True, why=""))
    return pd.DataFrame(out, columns=COLS)
