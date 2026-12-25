"""Flows for Alaska areas (2026-12-02, the Kenai map), where the lower-48 sources stop.

NHDPlus V2 has nothing in Alaska (0 flowlines from the USGS service at Soldotna), and NHDPlus HR's modelled mean flow
(EROM) is not usable there: on the Kenai it gives the Kenai River 1,065 cfs at its mouth with no gauge adjustment, where
the gauge at Soldotna reads about 6,000. NHDPlus HR's network and drainage areas are sound, so 02b_download_flow.py
builds the same nhdplus_v2.gpkg table (same columns: every step downstream reads it unchanged) from:

  flowlines()    NHDPlus HR's flowlines and their value-added attributes (drainage area, hydrologic sequence, level
                 paths), one HU8 download for each HU8 the area's boxes meet; comid = NHDPlusID
  fill_flows()   monthly and mean annual flows from the area's own USGS gauges: each month's long-term mean flow per
                 km2 of drainage is fitted against the share of the drainage under glacier ice (NHD's ice masses), and
                 each reach takes the fit times the ratio the nearest gauges stand above or below it (the gauge on its
                 own river first)
  level_paths()  NHDPlus HR's main paths, in flowlib.level_paths()'s form
"""
import os, zipfile
import numpy as np, pandas as pd, geopandas as gpd, shapely, pyogrio
from shapely.geometry import box
from config import REGIONS, CRS, SHARED, NATIONAL
import netfetch

FLOW = f"{SHARED}/flow"
UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
HU8 = "https://hydro.nationalmap.gov/arcgis/rest/services/wbd/MapServer/4/query"      # layer 4: 8-digit HU
S3 = "https://prd-tnm.s3.amazonaws.com/StagedProducts/Hydrography/NHDPlusHR/VPU/Current/GPKG"
FTYPE = {460: "StreamRiver", 558: "ArtificialPath", 334: "Connector", 336: "CanalDitch", 420: "UndergroundConduit",
         428: "Pipeline", 566: "Coastline"}
ICE_MASS = 378                      # NHDWaterbody's FType for glaciers and permanent snow (the fallback ice, ice_share)
RGI = "https://www.glims.org/geoserver/wfs"
RGI_LAYER = "GLIMS:RGI2000-v7.0-G-01_alaska_epsg3857"     # RGI 7.0 glacier outlines, Alaska (first-order region 01)
KM2_PER_SQMI = 2.589988
MIN_GAUGE_YEARS = 5
ALONG_RIVER = (0.5, 2.0)            # a gauge on the reach's own level path speaks for it within this drainage ratio
NEAR_GAUGES = 3                     # elsewhere: the nearest gauges' ratios to the fit, inverse distance squared


def _area():
    return gpd.GeoSeries([box(*v["bbox"]).buffer(2000) for v in REGIONS.values()], crs=CRS)


def hu8s():
    """The 8-digit units the area's boxes meet (USGS WBD)."""
    def ask():
        codes = set()
        for g in _area().to_crs(4326):
            w, s, e, n = g.bounds
            r = netfetch.fetch("GET", HU8, timeout=120, headers=UA, ok=lambda r: r.ok and "features" in r.json(),
                               params=dict(geometry=f"{w:.4f},{s:.4f},{e:.4f},{n:.4f}", geometryType="esriGeometryEnvelope",
                                           inSR=4326, spatialRel="esriSpatialRelIntersects", outFields="huc8",
                                           returnGeometry="false", f="json"))
            codes |= {f["attributes"]["huc8"] for f in r.json()["features"]}
        return sorted(codes)
    return netfetch.last_good(f"ak-hu8-{netfetch.key([list(v['bbox']) for v in REGIONS.values()])}", ask, "WBD HU8 units")


_units = None


def unit_files():
    """NHDPlus HR GeoPackages of those units, downloaded to _national when missing. A unit with no NHDPlus HR product
    (the service answers 403 or 404) is left out with a NOTE, once a run (the answer is kept for the run)."""
    global _units
    if _units is None:
        _units = _unit_files()
    return list(_units)


def _unit_files():
    out = []
    for h in hu8s():
        name = f"NHDPLUS_H_{h}_HU8_GPKG"
        gp, z = f"{NATIONAL}/{name}.gpkg", f"{NATIONAL}/{name}.zip"
        if not os.path.exists(gp):
            if not os.path.exists(z):
                # only a unit USGS has not published is left out (S3 answers 403 or 404 for no such file); a download
                # that fails for any other reason stops the step, which the driver runs once more (netretry.sh): until
                # 2026-12-25 an outage left a whole unit's creeks without flows, with a NOTE in the log only
                r = netfetch.fetch("GET", f"{S3}/{name}.zip", timeout=1800, headers=UA,
                                   ok=lambda r: r.ok or r.status_code in (403, 404))
                if not r.ok:
                    print(f"NOTE no NHDPlus HR for unit {h} (HTTP {r.status_code}): its creeks get no flow figures", flush=True)
                    continue
                with open(z + ".tmp", "wb") as f:
                    f.write(r.content)
                os.replace(z + ".tmp", z)
            with zipfile.ZipFile(z) as zf:
                member = next(n for n in zf.namelist() if n.lower().endswith(".gpkg"))
                with zf.open(member) as src, open(gp + ".tmp", "wb") as dst:
                    while chunk := src.read(1 << 22):
                        dst.write(chunk)
            os.replace(gp + ".tmp", gp)
        out.append(gp)
    if not out:
        raise SystemExit("no NHDPlus HR unit for any of the area's HU8s: no flows can be worked out")
    return out


def _vaa(gp, cols):
    v = pyogrio.read_dataframe(gp, layer="NHDPlusFlowlineVAA", columns=["NHDPlusID"] + cols, read_geometry=False)
    v["NHDPlusID"] = v.NHDPlusID.round().astype("int64")
    return v


def in_boxes(t):
    """The rows of a flowline table in the area's boxes (and 2 km around them)."""
    return t[t.intersects(_area().union_all())].reset_index(drop=True)


def flowlines():
    """NHDPlus HR's flowlines of the whole units the boxes meet, with nhdplus_v2.gpkg's columns; the flow columns are
    filled later. The whole units, not just the boxes: the gauges that scale the flows stand anywhere on their rivers (a
    one-box test area held 2 of them). 02b cuts the table to the boxes (in_boxes) once the flows are filled."""
    parts = []
    for gp in unit_files():
        f = gpd.read_file(gp, layer="NHDFlowline", columns=["NHDPlusID", "GNIS_Name", "LengthKM", "FCode", "FType"])
        f["NHDPlusID"] = f.NHDPlusID.round().astype("int64")
        v = _vaa(gp, ["TotDASqKm", "StreamOrde", "StreamCalc", "HydroSeq", "DnHydroSeq", "Divergence", "DnMinorHyd"])
        parts.append(f.merge(v, on="NHDPlusID").to_crs(CRS))
    t = pd.concat(parts, ignore_index=True).drop_duplicates("NHDPlusID")
    t = t.rename(columns={"NHDPlusID": "comid", "GNIS_Name": "gnis_name", "LengthKM": "lengthkm", "FCode": "fcode",
                          "TotDASqKm": "totdasqkm", "StreamOrde": "streamorde", "StreamCalc": "streamcalc",
                          "HydroSeq": "hydroseq", "DnHydroSeq": "dnhydroseq", "Divergence": "divergence",
                          "DnMinorHyd": "dnminorhyd"})
    t["ftype"] = t.pop("FType").map(FTYPE).fillna("Other")
    t = gpd.GeoDataFrame(t, geometry="geometry", crs=CRS)
    t["geometry"] = t.geometry.force_2d()
    t["gnis_name"] = t.gnis_name.astype("object").str.strip().replace("", None)
    for c in ("qe_ma", "qa_ma", *(f"{k}_{m:02d}" for k in ("qe", "qa") for m in (7, 8, 9, 10))):
        t[c] = np.nan
    return t.reset_index(drop=True)


def level_paths():
    """comid, hydroseq, dnhydroseq, uphydroseq, levelpathi, uplevelpat, dnlevelpat, as flowlib.level_paths() gives them."""
    parts = [_vaa(gp, ["HydroSeq", "DnHydroSeq", "UpHydroSeq", "LevelPathI", "UpLevelPat", "DnLevelPat"])
             for gp in unit_files()]
    t = pd.concat(parts, ignore_index=True).drop_duplicates("NHDPlusID")
    return t.rename(columns={"NHDPlusID": "comid", "HydroSeq": "hydroseq", "DnHydroSeq": "dnhydroseq",
                             "UpHydroSeq": "uphydroseq", "LevelPathI": "levelpathi", "UpLevelPat": "uplevelpat",
                             "DnLevelPat": "dnlevelpat"})


def rgi_outlines():
    """The RGI 7.0 glacier outlines (Randolph Glacier Inventory, GLIMS; 2000-era outlines) over the units the area's
    boxes meet, in the area's CRS, from GLIMS's WFS by the units' box: one download kept in _national (the inventory
    doesn't change between builds). None when it can't be had and there is no copy (ice_share then falls back to NHD's
    ice masses)."""
    w, s_, e, n = pd.concat([gpd.read_file(gp, layer="WBDHU8").to_crs(4326) for gp in unit_files()]).total_bounds
    w, s_, e, n = (round(v, 1) for v in (w - 0.1, s_ - 0.1, e + 0.1, n + 0.1))
    path = f"{NATIONAL}/rgi7_alaska_{w}_{s_}_{e}_{n}.geojson"
    if not os.path.exists(path):
        try:
            r = netfetch.fetch("GET", RGI, timeout=900, headers=UA, ok=lambda r: r.ok and r.json().get("type") == "FeatureCollection",
                               params=dict(service="WFS", version="2.0.0", request="GetFeature", typeNames=RGI_LAYER,
                                           outputFormat="application/json", srsName="EPSG:4326",
                                           bbox=f"{s_},{w},{n},{e},urn:ogc:def:crs:EPSG::4326"))
        except Exception as e_:                                 # noqa: BLE001
            if isinstance(e_, netfetch.NetworkDown) and not netfetch.source_out(e_):
                raise                           # the network itself dropped: the step is run again (netretry.sh)
            netfetch.note(f"no RGI glacier outlines ({netfetch._short(e_)}): the flows' ice share comes from NHD's ice masses")
            return None
        with open(path + ".tmp", "wb") as f:
            f.write(r.content)
        os.replace(path + ".tmp", path)
    g = gpd.read_file(path)
    return g.to_crs(CRS) if len(g) else None


def _ice_by_catchment(gp, polys):
    """{NHDPlusID: km2 of the catchment under the ice polygons}, by a spatial index on the polygons (one merged shape
    of 2,000 glaciers cut against every catchment took hours)."""
    polys = shapely.make_valid(shapely.force_2d(np.asarray(polys)))
    polys = polys[~shapely.is_empty(polys)]
    if not len(polys):
        return {}
    c = gpd.read_file(gp, layer="NHDPlusCatchment", columns=["NHDPlusID"]).to_crs(CRS)
    cg = shapely.make_valid(shapely.force_2d(c.geometry.values))
    ci, gi = shapely.STRtree(polys).query(cg, predicate="intersects")
    a = shapely.area(shapely.intersection(cg[ci], polys[gi])) / 1e6
    return pd.Series(a).groupby(c.NHDPlusID.round().astype("int64").to_numpy()[ci]).sum().to_dict()


def ice_share(v2):
    """The share of each flowline's drainage under glacier ice, carried down the network from NHDPlus HR's catchments
    (_share_down). The ice: RGI 7.0's glacier outlines (rgi_outlines()), else NHD's ice masses. On the Kenai the two
    hold nearly the same ice (1,240 against 1,253 sq mi in the four units' catchments); RGI is the glacier inventory kept
    current, and with it the gauges' left-out error was a little lower (2026-12-16, 26 gauges, July and August: mean
    absolute log error 0.415 against 0.429 with NHD's ice, both with _share_down)."""
    ice_by = {}
    rgi = rgi_outlines()
    for gp in unit_files():
        if rgi is not None:
            polys = shapely.get_parts(rgi.geometry.values)
        else:
            w = gpd.read_file(gp, layer="NHDWaterbody", columns=["FType"]) \
                if "NHDWaterbody" in pyogrio.list_layers(gp)[:, 0] else gpd.GeoDataFrame(columns=["FType", "geometry"], crs=CRS)
            polys = w[w.FType == ICE_MASS].to_crs(CRS).geometry.values
        for k, a in _ice_by_catchment(gp, polys).items():
            ice_by[k] = ice_by.get(k, 0.0) + a
    print(f"ice share from {'RGI 7.0 glacier outlines' if rgi is not None else 'NHD ice masses'}: "
          f"{sum(ice_by.values()) / KM2_PER_SQMI:,.0f} sq mi of ice in {len(ice_by)} catchments", flush=True)
    return _share_down(v2, ice_by)


def _share_down(v2, ice_by):
    """Each flowline's share of its drainage under ice, carried down the network the way NHDPlus HR counts TotDASqKm:
    a flowline takes its own catchment's ice plus the rest of its drainage at the share of the lines flowing into it
    (weighted by their drainage), so both arms of a braid carry the share of the river they split from. Why (2026-12-16):
    adding the ice down the main path only (hydroseq) left a braid's side arm with its own catchment's ice, and a
    gauge matched by drainage can sit on that arm: Twentymile River's gauge read 0.5 % ice on its side arm (363.7 km2)
    against 26 % on the main channel beside it (360.6 km2)."""
    v = pd.concat([_vaa(gp, ["FromNode", "ToNode", "AreaSqKm"]) for gp in unit_files()]).drop_duplicates("NHDPlusID") \
        .set_index("NHDPlusID")
    t = pd.DataFrame(dict(seq=v2.hydroseq.to_numpy(float), da=np.maximum(v2.totdasqkm.to_numpy(float), 0.01),
                          ice=v2.comid.map(ice_by).fillna(0.0).to_numpy(float),
                          own=v2.comid.map(v.AreaSqKm).fillna(0.0).to_numpy(float),
                          fr=v2.comid.map(v.FromNode).to_numpy(float), to=v2.comid.map(v.ToNode).to_numpy(float)))
    into = {}                                     # node -> the rows of the lines that end there
    for i, n in enumerate(t.to.to_numpy()):
        if np.isfinite(n):
            into.setdefault(n, []).append(i)
    share = np.zeros(len(t))
    da, ice, own, fr = t.da.to_numpy(), t.ice.to_numpy(), t.own.to_numpy(), t.fr.to_numpy()
    for i in np.argsort(-t.seq.to_numpy(), kind="stable"):      # upstream lines have the larger hydrologic sequence
        ups = into.get(fr[i], [])
        s_up = float(np.average(share[ups], weights=da[ups])) if ups else 0.0
        share[i] = (ice[i] + max(da[i] - own[i], 0.0) * s_up) / da[i]
    return np.clip(share, 0.0, 1.0)


def _fit(x, y, w):
    """y = a + b x by weighted least squares, with b >= 0 and a > 0 (more ice never means less summer water here)."""
    W = np.sqrt(w)
    a, b = np.linalg.lstsq(np.c_[np.ones_like(x), x] * W[:, None], y * W, rcond=None)[0]
    if b < 0 or not np.isfinite(b):
        a, b = np.average(y, weights=w), 0.0
    if a <= 0:
        a, b = float(np.min(y[y > 0])) if (y > 0).any() else 1e-4, max(b, 0.0)
    return float(a), float(b)


def fill_flows(v2, gauges, daily):
    """Fill v2's qe_* / qa_* columns from the gauges. gauges: gauge_sites.gpkg (site_no, drain_area_va in sq mi,
    geometry); daily: date, cfs, site_no."""
    v2 = v2.reset_index(drop=True)
    share = ice_share(v2)
    paths = level_paths().set_index("comid")
    lp = v2.comid.map(paths.levelpathi).to_numpy()
    g = gauges.to_crs(CRS).reset_index(drop=True)
    g["km2"] = pd.to_numeric(g.drain_area_va, errors="coerce") * KM2_PER_SQMI
    named = v2[v2.ftype.isin(["StreamRiver", "ArtificialPath"])]
    tree = shapely.STRtree(named.geometry.values)
    rows = []
    for r in g.itertuples():
        near = tree.query(r.geometry, predicate="dwithin", distance=300)
        if not len(near) or not r.km2 > 0:
            continue
        c = named.iloc[near]
        off = np.abs(np.log(np.maximum(c.totdasqkm.to_numpy(float), 0.01) / r.km2))
        i = int(c.index[int(off.argmin())])
        if off.min() <= np.log(1.5):                # the line whose drainage matches the gauge's
            rows.append((r.site_no, i, r.km2, r.geometry.x, r.geometry.y))
    m = pd.DataFrame(rows, columns=["site_no", "row", "km2", "x", "y"])
    d = daily.assign(site_no=daily.site_no.astype(str), year=daily.date.dt.year, month=daily.date.dt.month)
    mm = d.groupby(["site_no", "year", "month"]).cfs.agg(["mean", "size"])
    mm = mm[mm["size"] >= 25]["mean"].groupby(level=["site_no", "month"]).agg(["mean", "size"])
    mm = mm[mm["size"] >= MIN_GAUGE_YEARS]
    m["site_no"] = m.site_no.astype(str)
    m = m[m.site_no.isin(mm.index.get_level_values(0))].reset_index(drop=True)
    if len(m) < 3:
        raise SystemExit("under 3 gauges with 5+ years on the area's network: no flows can be worked out")
    q = np.full((len(v2), 12), np.nan)
    xy = np.c_[v2.geometry.representative_point().x, v2.geometry.representative_point().y]
    errs = []
    for month in range(1, 13):
        have = np.array([(s, month) in mm.index for s in m.site_no])
        s = m[have].reset_index(drop=True)
        if len(s) < 3:
            continue
        u = np.array([mm.loc[(k, month), "mean"] for k in s.site_no]) / s.km2.to_numpy()       # cfs per km2
        w = np.minimum([mm.loc[(k, month), "size"] for k in s.site_no], 30).astype(float)
        x = share[s.row.to_numpy(int)]
        a, b = _fit(x, u, w)
        ratio = np.maximum(u, 1e-5) / (a + b * x)
        # how well a gauge is told by the others (printed for the log: summer months matter most)
        if month in (7, 8, 9):
            for k in range(len(s)):
                keep = np.arange(len(s)) != k
                a_, b_ = _fit(x[keep], u[keep], w[keep])
                d2 = ((s.x[keep].to_numpy() - s.x[k]) ** 2 + (s.y[keep].to_numpy() - s.y[k]) ** 2)
                near = np.argsort(d2)[:NEAR_GAUGES]
                rk = np.exp(np.average(np.log(np.maximum(u[keep][near], 1e-5) / (a_ + b_ * x[keep][near])),
                                       weights=1 / np.maximum(d2[near], 1e6)))
                errs.append(abs(np.log(max((a_ + b_ * x[k]) * rk, 1e-5) / max(u[k], 1e-5))))
        d2 = ((xy[:, None, 0] - s.x.to_numpy()[None, :]) ** 2 + (xy[:, None, 1] - s.y.to_numpy()[None, :]) ** 2)
        near = np.argsort(d2, axis=1)[:, :NEAR_GAUGES]
        wt = 1 / np.maximum(np.take_along_axis(d2, near, 1), 1e6)
        r_reach = np.exp((np.log(ratio)[near] * wt).sum(1) / wt.sum(1))
        # a gauge on the reach's own river, with a drainage close enough, speaks for it
        for k in range(len(s)):
            row = int(s.row[k])
            area_ratio = v2.totdasqkm.to_numpy(float) / s.km2[k]
            own = (lp == lp[row]) & (area_ratio >= ALONG_RIVER[0]) & (area_ratio <= ALONG_RIVER[1])
            r_reach[own] = ratio[k]
        q[:, month - 1] = (a + b * share) * r_reach * np.maximum(v2.totdasqkm.to_numpy(float), 0.0)
        print(f"flow fit month {month:2d}: {a:.3f} + {b:.3f} x ice share cfs per km2, {len(s)} gauges", flush=True)
    if errs:
        e = np.array(errs)
        print(f"flows left-out check (Jul-Sep, {len(e)} gauge-months): median error {100 * (np.exp(np.median(e)) - 1):.0f}%, "
              f"3 in 4 within {100 * (np.exp(np.percentile(e, 75)) - 1):.0f}%", flush=True)
    v2["ice_share"] = np.round(share, 4)          # for watertemp.py's ice term (water off a glacier runs cold)
    ann = np.nanmean(q, axis=1)
    v2["qe_ma"] = v2["qa_ma"] = np.round(ann, 4)
    for month in (7, 8, 9, 10):
        v2[f"qe_{month:02d}"] = v2[f"qa_{month:02d}"] = np.round(q[:, month - 1], 4)
    print(f"flows from {m.site_no.nunique()} gauges on {len(v2)} NHDPlus HR flowlines; ice share over 10% on "
          f"{int((share > 0.1).sum())}", flush=True)
    return v2
