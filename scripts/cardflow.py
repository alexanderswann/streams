"""The flow figures a creek's card shows where the map's flows are natural flows (TNC's model; config's tnc_flows).

The model is for natural flow, so 05b_flow.py leaves out the water from above a lake or dam holding half a creek's
drainage or more (`held` there): its dry_cfs is then the flow of the ground below the dam alone. That is right for the
score, which NHD's class holds up, and stays as it is (flow_streams.csv, scoring.py). It is no figure for the card: the
Yuba below Englebright Dam read 1.3 cfs in a typical summer where its gauge measures 850 (2026-12-29; 971 mi on the
four California maps), and the mean flow, read off the small line such a reach matched, 205 for 2,320. So 06_map.py asks
here what to show, for the popups, the drops, the tables and every filter that reads the mean flow (nothing here goes
into a class or a score of wild trout). Best evidence first; flow_from says which:

  gauge   the reach's own gauge (05b's gauge_site: flowlib.gauge_record), its measured flow: the median over the summers
          since FIRST_YEAR of the lowest July-October monthly mean, the second-lowest of them (as the model's figures
          are made) and the mean of its whole years. Only where the drawn creek runs from the one to the other with no
          dam or diversion on it between them: that rule was made for "does it flow in summer", which holds over a small
          dam; a figure doesn't (the gauge below Milton Dam measures what the dam lets by, not the Middle Yuba above it),
          nor on another creek that joins above the gauge
  dam     half the drainage or more lies behind a dam: its name where it is known, and no figure. The natural flow of the
          whole drainage was tried on the gauges below dams, which the model never saw: x2.4 off in the middle and 40 %
          within x2, where the map's other low flows come to x1.7 and 57 %; NHDPlus's mean flow on the ones it wasn't
          fitted to x2.5 and 31 %, mostly too high (it doesn't see the canals), against x1.4 and 77 %. Neither is as good
          as the rest of the map, so neither is shown
  lake    the water left out comes from above lakes with no dam: nothing holds it back, and the model's own flow for the
          whole drainage is the estimate, as on any other creek (Convict Creek below Lake Genevieve 1.9 -> 4.8 cfs); no
          figure where the model has no line of that drainage
  None    05b's estimate and streamspecs' mean flow stand

A dam: the National Inventory's (25 ft and up) and the barrier inventories' dams and diversions, not the removed or breached ones.
A lake is dammed with one of them on its shore, or where 05d_lakes.py found it regulated. How much of a line's drainage
lies behind lakes, and behind dammed ones, is carried down NHDPlus's lines; where NHDPlus doesn't see the lake the
routing held the water at, the lake at the head of the drawn creek says it.
"""
import os
import numpy as np, pandas as pd, geopandas as gpd, shapely

HELD = 0.5                  # 05b_flow.py's `held`, and the share a reservoir still controls (flowlib.below_dam_comids)
FIRST_YEAR, MIN_YEARS = 2011, 5              # as flowlib.gauge_summers: the summers the gauge's share is counted on
SUMMER_DAYS, YEAR_DAYS = 110, 350            # days of record a summer (gauge_summers) and a whole year need
WHOLE_SHARE = 0.75          # a gauge's mean flow needs this share of its summers' years whole: many below dams keep no
                            # record of the days over their scale, so their whole years are the dry ones (the McCloud
                            # below its dam: 8 of 14), ...
FLAT_PEAK = 1.1             # ... and its highest day at least this many times a usual year's highest: a weir that only
                            # sees the low flow tops out alike each year (Marble Fork Kaweah's, 12 cfs in all of them)
JOIN_M = 25.0               # a reach's end this near another's start runs into it (scoring.SIDE_JOIN_M)
ON_CREEK_M = 100.0          # a dam this near the creek's line is on it, and one this near a lake's shore holds it (05d)
AT_DAM_M = 30.0             # ... and lies between a gauge and a reach only this far from both
OUTLET_M = 200.0            # a creek starting this near a lake's shore leaves it (tailwaters.OUTLET_M)
WALK = 400                  # reaches followed along a creek
COLS = ["flow_from", "low_cfs", "low_cfs_dry", "mean_cfs", "mean_from", "flow_dam", "flow_years_at"]
TEXT = {"flow_from", "mean_from", "flow_dam", "flow_years_at"}


def gauge_flows(daily):
    """Per site of `daily` (site_no, date, cfs): low, low_dry (the median and the second-lowest of its summers' lowest
    July-October monthly means), years ("2011-2024"), mean (of its whole years; NaN where they are too few
    to stand for all of them, or the gauge doesn't see the high water)."""
    d = daily[(daily.date.dt.year >= FIRST_YEAR) & daily.cfs.notna()]
    d = pd.DataFrame({"site": d.site_no.to_numpy(), "y": d.date.dt.year.to_numpy(), "m": d.date.dt.month.to_numpy(),
                      "cfs": d.cfs.to_numpy(float)})
    mo = d[d.m.between(7, 10)].groupby(["site", "y", "m"]).cfs.agg(["mean", "size"])
    su = mo.groupby(level=["site", "y"]).agg(low=("mean", "min"), days=("size", "sum")).reset_index()
    yr = d.groupby(["site", "y"]).cfs.agg(["mean", "size", "max"]).reset_index()
    yr = yr[yr["size"] >= YEAR_DAYS].groupby("site").agg(mean=("mean", "mean"), n=("y", "size"), top=("max", "max"),
                                                         usual=("max", "median"))
    out = {}
    for site, g in su[su.days >= SUMMER_DAYS].groupby("site"):
        if len(g) >= MIN_YEARS:
            y = yr.loc[site] if site in yr.index else None
            whole = (y is not None and y.n >= max(MIN_YEARS, WHOLE_SHARE * len(g))
                     and (y.top >= FLAT_PEAK * y.usual))
            out[site] = dict(low=float(g.low.median()), low_dry=float(np.sort(g.low)[1]), years=f"{g.y.min()}–{g.y.max()}",
                             mean=float(y["mean"]) if whole else np.nan)
    return pd.DataFrame.from_dict(out, orient="index", columns=["low", "low_dry", "years", "mean"])


def lake_shares(v2, lakes):
    """Per NHDPlus line (comid): lake, dam (the share of its drainage above `lakes`, and above the dammed ones), and
    lake_name, dam_name (the one of each holding the most); above_dam: the dammed share of the water coming into the
    line, without a dam on the line itself. A lake holds the drainage of the biggest line lying mostly in it, as
    flowlib.below_dam_comids reads it; several side by side count together."""
    ins = gpd.sjoin(v2[["totdasqkm", "hydroseq", "geometry"]], lakes[["geometry"]], predicate="intersects")
    long_ = shapely.length(shapely.intersection(ins.geometry.values, lakes.geometry.loc[ins.index_right].values))
    ins = ins[long_ >= 0.5 * shapely.length(ins.geometry.values)]
    top = ins.sort_values("totdasqkm").drop_duplicates("index_right", keep="last")
    q = v2.drop_duplicates("hydroseq").sort_values("hydroseq", ascending=False)       # from the heads down
    out = pd.DataFrame({"comid": q.comid.to_numpy()})
    for kind, at in (("lake", top), ("dam", top[lakes.dammed.loc[top.index_right].to_numpy(bool)])):
        names = {}
        for h, i in zip(at.hydroseq, at.index_right):
            names.setdefault(h, lakes.gnis_name.at[i])
        held, big, share, name, came = {}, {}, [], [], []
        for h, dn, km2 in zip(q.hydroseq, q.dnhydroseq, q.totdasqkm):
            a, n = min(held.get(h, 0.0), km2), big.get(h, (0.0, None))
            came.append(a / max(km2, 0.01))
            if h in names:
                a, n = km2, (km2, names[h])
            share.append(a / max(km2, 0.01))
            name.append(n[1])
            held[dn] = held.get(dn, 0.0) + a
            if n[0] > big.get(dn, (0.0, None))[0]:
                big[dn] = n
        out[kind], out[f"{kind}_name"], out[f"above_{kind}"] = share, name, came
    return out.drop_duplicates("comid").set_index("comid")


class Creek:
    """The drawn reaches as a network: each one's way down, and up its biggest arm."""

    def __init__(self, geoms, km2):
        self.g, self.km2 = np.asarray(geoms, dtype=object), np.asarray(km2, float)
        self.start, self.end = shapely.get_point(self.g, 0), shapely.get_point(self.g, -1)
        self.starts, self.ends = shapely.STRtree(self.start), shapely.STRtree(self.end)

    def _next(self, i, up):
        tree, at = (self.ends, self.start[i]) if up else (self.starts, self.end[i])
        c = [j for j in tree.query(at, predicate="dwithin", distance=JOIN_M) if j != i]
        return max(c, key=lambda j: self.km2[j]) if c else None

    def walk(self, i, up=False):
        """The reaches from i down (or up its biggest arm), i first."""
        seen = {i}
        while i is not None and len(seen) <= WALK:
            yield i
            i = self._next(i, up)
            if i in seen:
                return
            seen.add(i)

    def between(self, a, b):
        """The reaches from a down to b, or from b down to a, in their order; None where neither runs into the other."""
        for x, y in ((a, b), (b, a)):
            way = []
            for i in self.walk(x):
                way.append(i)
                if i == y:
                    return way
        return None

    def head(self, i):
        """The top of the creek up from reach i along its biggest arm."""
        for i in self.walk(i, up=True):
            pass
        return self.start[i]


def with_gauge(creek, mid, site, size, gauges, dams):
    """Bool per reach: the figure of its gauge (site: site_no or None, size: its drainage; gauges: {site_no: point}) is
    the reach's own water: the drawn creek joins them and no point of `dams` lies on it between them. A reach far from
    the gauge's size is a side channel, which 05b_flow.py gives its river's gauge: not here (figures())."""
    ok = np.zeros(len(mid), bool)
    tree = shapely.STRtree(dams)
    like = (creek.km2 >= np.asarray(size, float) / 1.5) & (creek.km2 <= np.asarray(size, float) * 1.5)
    at = pd.Series(np.flatnonzero(like)).groupby(pd.Series(site[like], dtype=object)).apply(np.array)
    for s_, rows in at.items():
        if s_ not in gauges:
            continue
        p = gauges[s_]
        own = rows[np.argmin(shapely.distance(creek.g[rows], p))]
        for i in rows:
            way = creek.between(int(i), int(own))
            if way is None:
                continue
            ln = shapely.LineString(np.concatenate([shapely.get_coordinates(creek.g[j]) for j in way]))
            lo, hi = sorted((ln.project(p), ln.project(mid[i])))
            hit = [ln.project(dams[k]) for k in tree.query(ln, predicate="dwithin", distance=ON_CREEK_M)]
            ok[i] = not any(lo + AT_DAM_M < h < hi - AT_DAM_M for h in hit)
    return ok


def figures(s, line, shares, natural, mean, lakes, dams, gauges, flows):
    """COLS for the reaches s (metric CRS; sid, area_km2, area_edge_km2, area_full_km2, water_class, gauge_site as text,
    gauge_area_km2, q_ann_cfs: the mean flow as streamspecs has it; cut_sid and side_sid where it has them). mean_cfs is
    the mean flow to show, NaN for none, wherever flow_from is set; mean_from "gauge" where it is measured, "dam" where
    a known dam sets it (none shown), else None.
      line     each reach's NHDPlus line by its whole drainage (flowlib.match_points), NaN where none
      shares   lake_shares()
      natural  per reach, the flow model's low flow on that line for the reach's whole drainage: low, low_dry
      mean     per reach, NHDPlus's mean flow there
      lakes    the lakes that hold water back (gnis_name, dammed, geometry); dams: points; gauges: {site_no: point}
      flows    gauge_flows()"""
    n = len(s)
    full = s.area_full_km2.fillna(s.area_km2).to_numpy(float)
    left_out = (full - s.area_edge_km2.fillna(s.area_km2).to_numpy(float)) / np.where(full > 0, full, np.nan)
    held = left_out >= HELD
    sh = shares.reindex(pd.Series(line).fillna(-1).astype("int64")).reset_index(drop=True)
    in_lake, in_dam = sh["lake"].fillna(0).to_numpy(float), sh["dam"].fillna(0).to_numpy(float)
    # (a reach that got its water whole is no reach below the dam of a lake its line runs into: it lies above it)
    dam = np.where(held, in_dam, sh["above_dam"].fillna(0).to_numpy(float)) >= HELD
    known = in_lake >= HELD * np.nan_to_num(left_out)            # NHDPlus's lakes account for the water left out
    # held water NHDPlus sees: behind dams where most of the lakes' part is
    dam |= held & known & (in_dam > 0) & (in_dam >= HELD * in_lake)
    lake = held & known & ~dam
    name = np.where(dam, sh.dam_name, np.where(lake, sh.lake_name, None)).astype(object)
    creek = Creek(s.geometry.values, full)
    shore = shapely.STRtree(lakes.geometry.values)
    for i in np.flatnonzero(held & ~known & ~dam):               # ... and that it doesn't: the lake at the creek's head
        k = shore.query_nearest(creek.head(i), max_distance=OUTLET_M, all_matches=False)
        natural_ = len(k) and not lakes.dammed.iloc[k[0]]
        dam[i], lake[i] = not natural_, natural_
        name[i] = lakes.gnis_name.iloc[k[0]] if len(k) else None

    out = pd.DataFrame({c: pd.Series([None] * n, dtype=object) if c in TEXT else np.full(n, np.nan) for c in COLS})
    out["flow_dam"] = name
    out.loc[dam, "flow_from"], out.loc[lake, "flow_from"] = "dam", "lake"
    out.loc[dam & pd.notna(name), "mean_from"] = "dam"
    out.loc[lake, "low_cfs"], out.loc[lake, "low_cfs_dry"] = natural.low.to_numpy()[lake], natural.low_dry.to_numpy()[lake]
    out.loc[lake, "mean_cfs"] = np.asarray(mean, float)[lake]
    site = np.array([x if isinstance(x, str) and x in flows.index else None for x in s.gauge_site], dtype=object)
    mid = shapely.line_interpolate_point(s.geometry.values, 0.5, normalized=True)
    g = with_gauge(creek, mid, site, s.gauge_area_km2, gauges, dams)
    m = flows.reindex(site[g])
    out.loc[g, "flow_from"] = "gauge"
    out.loc[g, "low_cfs"], out.loc[g, "low_cfs_dry"], out.loc[g, "flow_years_at"] = (
        m.low.to_numpy(), m.low_dry.to_numpy(), m.years.to_numpy())
    own = m["mean"].notna().to_numpy()                           # else NHDPlus's mean stands, but not below a dam
    out.loc[g, "mean_cfs"] = np.where(own, m["mean"], np.where(dam | lake, out.mean_cfs, s.q_ann_cfs)[g])
    out.loc[np.flatnonzero(g)[own], "mean_from"] = "gauge"
    # 05b_flow.py's two copies: a creek's first piece below a lake reads the rest of its line, and a side channel the
    # river beside it, whose mean flow isn't the side channel's own (as streamspecs has it; none below a dam)
    row, res = pd.Series(np.arange(n), index=s.sid.to_numpy()), s.water_class.eq("reservoir").to_numpy()
    for col in ("cut_sid", "side_sid"):
        if col not in s:
            continue
        of = s[col].map(row).to_numpy(float)
        k = np.flatnonzero(~np.isnan(of))
        if col == "side_sid":
            k = k[~res[k] & ~res[of[k].astype(int)]]
        for _ in range(3 if col == "cut_sid" else 1):            # (a line cut twice: A -> B -> C)
            out.loc[k, COLS] = out.loc[of[k].astype(int), COLS].to_numpy()
        if col == "side_sid":
            behind = dam[of[k].astype(int)]
            out.loc[k, "mean_cfs"] = np.where(behind, np.nan, s.q_ann_cfs.to_numpy(float)[k])
            out.loc[k, "mean_from"] = np.where(behind & out.flow_dam[k].notna(), "dam", None)
    for c in ("low_cfs", "low_cfs_dry", "mean_cfs"):
        out[c] = pd.to_numeric(out[c]).round(2)
    out.index = s.index
    return out


def points(dams, barriers, crs):
    """The dams and diversions of the National Inventory and of 11g_barriers.py's table, as points in crs."""
    p = [d.to_crs(crs).geometry for d in (dams,) if d is not None and len(d)]
    if barriers is not None and len(barriers):
        b = barriers[barriers.kind.isin(["dam", "diversion"]) & ~barriers.status.isin(["removed", "breached", "planned"])]
        p.append(b.to_crs(crs).geometry)
    p = pd.concat(p, ignore_index=True) if p else gpd.GeoSeries([], crs=crs)
    return p[p.notna() & ~p.is_empty].reset_index(drop=True)


def dammed(lakes, layer, nid, all_dams):
    """Bool per lake: a dam of the National Inventory within tailwaters.DAM_NEAR_M of it (its points lie loosely), any
    dam within ON_CREEK_M, or a lake of 05d_lakes.py's layer found regulated."""
    from tailwaters import DAM_NEAR_M
    out = np.zeros(len(lakes), bool)
    for p, d in ((nid, DAM_NEAR_M), (all_dams, ON_CREEK_M)):
        if len(p):
            out[np.unique(lakes.sindex.query(p.values, predicate="dwithin", distance=d)[1])] = True
    if layer is not None and "regulated" in layer:
        reg = layer[layer.regulated.fillna(False).astype(bool)]
        out[np.unique(lakes.sindex.query(reg.geometry.values, predicate="intersects")[1])] = True
    return out


def on_cards(s, gauge_site, map_out, natural):
    """s (06_map.py's reaches, as drawn, with q_ann_cfs) with what its cards, tables and filters show: COLS, low_cfs and
    low_cfs_dry being 05b's dry_cfs and dry_cfs_drought where flow_from is None, and q_ann_cfs the mean flow. gauge_site:
    {sid: site_no}; natural: the map's flows are natural flows (tnc_flows): elsewhere the flow model has the dams in it
    and counts the whole drainage, and nothing changes. A piece drawn through a break ("<sid>+N") goes by its reach."""
    s = s.copy()
    for c in COLS:
        s[c] = pd.Series([None] * len(s), index=s.index, dtype=object) if c in TEXT else np.nan
    if natural:
        whose = s.sid.astype(str).str.split("+").str[0]
        reach = s[~s.sid.astype(str).str.contains("+", regex=False)]
        reach = reach.assign(gauge_site=pd.Series(reach.sid.map(gauge_site), dtype=object))
        got = read(reach, map_out).set_axis(reach.sid.to_numpy()).loc[whose].set_axis(s.index)
        got = got[~s.water_class.eq("reservoir")]
        s.loc[got.index, COLS] = got
        k = s.flow_from.notna()
        s.loc[k, "q_ann_cfs"] = s.mean_cfs[k]
        mi = (s.to_crs(5070).length / 1609.344).groupby(s.flow_from).sum()
        print("cards' flows: " + ", ".join(f"{mi.get(a, 0):,.0f} mi {b}" for a, b in (
            ("gauge", "measured by a gauge"), ("dam", "below a dam, no figure"), ("lake", "below lakes with no dam, the "
             "whole drainage's estimate"))) + "; the rest as 05b_flow.py has them")
    for c, d in (("low_cfs", "dry_cfs"), ("low_cfs_dry", "dry_cfs_drought")):
        s[c] = pd.to_numeric(s[c]).where(s.flow_from.notna(), pd.to_numeric(s[d]) if d in s else np.nan)
    return s.drop(columns="mean_cfs")


DROP_M = 80.0               # a drop's reach is the nearest one this near (05b_flow.py's own reading for drops)


def on_drops(kp, s):
    """The drops kp with their reach's flow_from, flow_dam and low_cfs (on_cards()); no reach near: 05b's dry_cfs."""
    kp = kp.copy()
    x = s[s.flow_from.notna()]
    near = gpd.sjoin_nearest(kp[["geometry"]].to_crs(5070), s[["flow_from", "flow_dam", "low_cfs", "geometry"]].to_crs(5070),
                             max_distance=DROP_M) if len(x) and len(kp) else None
    for c in ("flow_from", "flow_dam", "low_cfs"):
        kp[c] = near[~near.index.duplicated()][c].reindex(kp.index) if near is not None else None
    kp["flow_from"] = kp.flow_from.astype(object).where(kp.flow_from.notna(), None)
    kp["low_cfs"] = pd.to_numeric(kp.low_cfs).where(kp.flow_from.notna(), pd.to_numeric(kp.dry_cfs) if "dry_cfs" in kp else np.nan)
    return kp


def read(s, map_out):
    """figures() for the area's reaches s (any CRS), from the files the earlier steps left; map_out: the map's folder."""
    import flowlib, streamspecs, opgauges
    from config import CRS
    F = flowlib.FLOW
    s = s.to_crs(CRS)
    v2 = gpd.read_file(f"{F}/nhdplus_v2.gpkg")
    full = s.area_full_km2.fillna(s.area_km2).to_numpy(float)
    line = flowlib.match_points(s.geometry.interpolate(0.5, normalized=True), full, v2).to_numpy(float)
    # the model's low flow on that line, as 05b_flow.py works out its own (by year the lowest July-October monthly mean)
    nf = pd.read_csv(f"{F}/natural_flows.csv")
    nf = nf[(nf.variable == "estimated") & (nf.statistic == "mean")]
    low = nf.groupby(["comid", "year"]).value.min().unstack()
    low = low.dropna(axis=1, thresh=int(0.9 * len(low)))
    km2 = v2.drop_duplicates("comid").set_index("comid").totdasqkm
    k = pd.Series(line).fillna(-1).astype("int64")
    q = low.reindex(k).to_numpy() * np.minimum(full / k.map(km2).to_numpy(float), streamspecs.RATIO_MAX)[:, None]
    natural = pd.DataFrame(q).agg(["median"], axis=1).set_axis(["low"], axis=1).assign(low_dry=np.sort(q, axis=1)[:, 1])
    lakes = flowlib.reservoirs().reset_index(drop=True)
    f_ = lambda n: gpd.read_file(f"{map_out}/context/{n}.gpkg") if os.path.exists(f"{map_out}/context/{n}.gpkg") else None
    nid, bar = f_("nid_dams"), f_("barriers")
    if bar is None:
        print("NOTE: no context/barriers.gpkg (11g_barriers.py): the cards' flows know only the National Inventory's dams")
    dams = points(nid, bar, CRS)
    lakes["dammed"] = dammed(lakes, flowlib.lakes_layer(), points(nid, None, CRS), dams)
    daily = pd.read_csv(f"{F}/gauges_daily.csv.gz", dtype={"site_no": str}, parse_dates=["date"])
    op = opgauges.load_daily()
    if len(op):
        daily = pd.concat([daily, op], ignore_index=True)
    cg = flowlib.creek_gauges(v2)
    daily = daily[daily.site_no.isin(set(s.gauge_site.dropna()))]
    return figures(s, line, lake_shares(v2, lakes), natural, streamspecs.mean_flow(line, full, streamspecs.nhdplus_flows(F)),
                   lakes, dams.values, dict(zip(cg.site_no, cg.geometry.values)), gauge_flows(daily))
