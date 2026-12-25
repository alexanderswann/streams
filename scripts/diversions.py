"""Diversions worked out from water rights (2026-12-10, the agency-data inventory's gap #12).

Until now the diversion rule (flowlib.DIVERSIONS, scoring.py's rule (4)) ran on a hand list of seven LA diversions, each
with the USGS gauge below it. The flow model sees natural flow only: below a canal intake a creek can read year-round
while it runs dry most summers. This module finds the diversions from the states' water-rights records instead, on every
map whose states publish them, and keeps the rule's own test: only a gauge below a diversion that shows the creek dry
in most summers changes a score (05b_flow.py's div_water, scoring.py (4)); a take without a gauge below changes nothing.

  fetch(area4326)   the consumptive surface-water points of diversion inside the area, with their rate (cfs):
    - Oregon: OWRD's water-rights points of diversion (gis.wrd.state.or.us), stream and spring sources, uses that take
      water away (irrigation but not supplemental irrigation, domestic, livestock, municipal, agriculture, industry,
      mining). Instream (I), power (6), fish culture and wildlife (7, W), recreation (5) and storage or multiple
      purposes (M) are left out. The rate is rate_cfs, which the right's other points carry as 0.
    - California: the State Water Board's CalWATRS water rights (the published file on publish.data.ca.gov, CC BY 4.0), active points of diversion
      of active rights. A right's purposes come as one list for all its points, so a right counts only when it names a
      consumptive purpose and none of power, fish culture or instream flow (a mixed right can't be split, and the map
      lowers only what is near-certain). Rates in gpd, gpm, acre-feet a year or cfs are turned into cfs; a rate over
      MAX_CFS is a unit or entry error and is dropped. A point linked to several rights counts once, at its largest rate.
    - Pennsylvania (the Susquehanna basin): SRBC's approved surface-water withdrawals (gis.srbc.gov), active, their
      30-day average or else peak withdrawal, in million gallons a day (the unit of SRBC's dockets); power plants
      (NAICS 2211), whose cooling water mostly goes back, are left out.
    - Idaho, Washington and South Carolina (IDWR, Ecology, DES) and CalWATRS' annual reports: add12.py, with the same
      decision rules (consumptive uses only, no power, fish, storage or instream use in the right).
    Other states (Wyoming for Jackson; the East's other states) publish no such service yet: none there.
  find(v2, low, pods, gauges)   the diversions: where the takes above a NHDPlus line add up to DIV_SHARE or more of its
    natural late-summer low flow (the flow model's median over the years, `low`), and a gauge on the creek below
    (flowlib.creek_gauges: USGS or another operator's, with its summers) lies on the way down before the creek's
    drainage has doubled. In flowlib.DIVERSIONS' form {name: ((lon, lat), creek, gauge site)}.
"""
import json, re, datetime as dt
import numpy as np, pandas as pd, geopandas as gpd, shapely
import netfetch
from config import CRS, AREA_STATES

OWRD = "https://gis.wrd.state.or.us/server/rest/services/dynamic/Water_Rights_Query_Including_Muni_WGS84/MapServer/0/query"
CALWATRS_ZIP = ("https://publish.data.ca.gov/dataset/21d7fd1d-9f9b-4ab5-81cb-a88a767deb84/resource/"
                "1cc571c2-f761-4101-931e-c570578c5a21/download/calwatrs-geospatial.zip")
SRBC = "https://gis.srbc.gov/arcgis/rest/services/Mapping/wrp_staging/MapServer/0/query"
MAX_CFS = 10000.0          # a single point's rate above this is a unit or entry error
POD_M = 150.0              # a point of diversion this near a NHDPlus line diverts from it
LINE_MIN_KM2 = 1.0         # ... a line draining at least this
DIV_MIN_KM2 = 10.0         # a diversion is placed on a line draining this much (flowlib.below_diversion_comids' floor)
DIV_SHARE = 0.5            # the takes above a line at least this share of its natural late-summer low: a diversion
LOW_MIN_CFS = 0.1          # (a line whose natural low is under this is dry anyway: flowlib.FLOWING_CFS)
WALK_GROWTH = 2.0          # the gauge below a diversion: on the way down before the drainage has doubled
OR_USES = {"1", "2", "3", "4", "8", "9", "0"}     # OWRD use_category: agriculture, domestic, irrigation, industry,
                                                   # livestock, municipal, mining
CA_NOT = re.compile(r"power|fish culture|fish and wildlife|instream|aquaculture", re.I)
CA_USE = re.compile(r"irrigation|domestic|municipal|industrial|stockwatering|stock|frost|heat control|mining|milling|"
                    r"dust|fire protection|snow making|other", re.I)
CA_UNIT = {"cubic feet per second": 1.0, "gallons per day": 1 / 646316.9, "gallons per minute": 1 / 448.831,
           "acre-feet per year": 1 / 724.0, "million gallons per day": 1.547229,     # (CalWATRS' unit names)
           "cfs": 1.0, "gpd": 1 / 646316.9, "gpm": 1 / 448.831, "afy": 1 / 724.0, "mgd": 1.547229}
MGD_CFS = 1.547229


def _txt(*vals):
    """The first of vals that holds text, stripped; "" when none does. A blank cell read through pandas is a float NaN
    (or None), never a string, so `v or ""` isn't enough (NaN is truthy and has no .strip())."""
    for v in vals:
        if v is None or (isinstance(v, float) and v != v):
            continue
        v = str(v).strip()
        if v and v.lower() != "nan":
            return v
    return ""


def _get(url, **kw):
    return netfetch.fetch("GET", url, headers=netfetch.UA, timeout=180, **kw)


def _arcgis(url, where, fields, bbox=None, page=2000):
    """Every feature of an ArcGIS query, paged: [(attributes, (lon, lat))]."""
    out, off = [], 0
    while True:
        p = dict(where=where, outFields=",".join(fields), returnGeometry="true", outSR=4326, f="json",
                 resultOffset=off, resultRecordCount=page)
        if bbox:
            p.update(geometry=",".join(f"{v:.5f}" for v in bbox), geometryType="esriGeometryEnvelope", inSR=4326,
                     spatialRel="esriSpatialRelIntersects")
        # (an ArcGIS server answers a passing fault as HTTP 200 with an "error": tried again like any failed request)
        js = netfetch.fetch("GET", url, headers=netfetch.UA, timeout=180, params=p,
                            ok=lambda r: r.ok and "error" not in r.json()).json()
        f = js.get("features") or []
        out += [(x["attributes"], ((x.get("geometry") or {}).get("x"), (x.get("geometry") or {}).get("y"))) for x in f]
        if not js.get("exceededTransferLimit") and len(f) < page:
            return out
        off += len(f)


def _oregon(bbox):
    rows = netfetch.last_good(f"owrd-pods-{netfetch.key(*bbox)}", lambda: _arcgis(
        OWRD, "wr_type='SW' AND source_type IN ('ST','SP')",
        ["snp_id", "pod_location_id", "use_code", "use_category", "rate_cfs", "supplemental", "stream_name", "source"], bbox),
        "OWRD points of diversion")
    out = []
    for a, (x, y) in rows:
        cat, code = _txt(a.get("use_category")), _txt(a.get("use_code"))
        if cat not in OR_USES or code == "IS" or _txt(a.get("supplemental")).upper() in ("Y", "S", "TRUE"):
            continue
        q = pd.to_numeric(a.get("rate_cfs"), errors="coerce")
        if x is None or pd.isna(q) or q <= 0:
            continue
        out.append(dict(src="OWRD", ref=a.get("pod_location_id"), right=a.get("snp_id"), lon=x, lat=y, cfs=float(q), use=code,
                        stream=_txt(a.get("stream_name"), a.get("source"))))
    t = pd.DataFrame(out, columns=["src", "ref", "right", "lon", "lat", "cfs", "use", "stream"])
    # a right's use is often listed at each of its points with the right's whole rate (Portland's Bull Run intakes:
    # 636.5 cfs at two points; 2026-12-10): one right's use counts once, at the point listed first (which point
    # takes it is not in the record). Its different uses each have their own rate and add up.
    t = t.drop_duplicates(["right", "use", "cfs"])
    return t.drop(columns="right")


def _calwatrs_rows(bbox):
    """The active points of diversion inside bbox from CalWATRS' published geospatial zip (one statewide download of
    13 MB, kept as FLOW/calwatrs-geospatial.zip: data.ca.gov's robots.txt disallows its /api/ and /datastore/ paths, so
    the API isn't used; the download path is open)."""
    import os, zipfile
    from flowlib import FLOW
    w, s, e, n = bbox
    path = f"{FLOW}/calwatrs-geospatial.zip"

    def get():                         # fetched whole, then written beside and moved in: a failed fetch leaves the last copy
        body = netfetch.fetch("GET", CALWATRS_ZIP, headers=netfetch.UA, timeout=600).content
        with open(path + ".tmp", "wb") as fh:
            fh.write(body)
        os.replace(path + ".tmp", path)
    netfetch.keep_old(path, get, "CalWATRS geospatial zip")
    cols = ["GR_OBJECT_ID", "GR_FEATURE_TYPE", "GR_STATUS", "WR_APP_CLAIM_STATUS", "POLY_LATITUDE", "POLY_LONGITUDE",
            "POLY_MAXFLOWRATE", "POLY_MAXFLOWRATEUNIT", "WR_APP_CLAIM_BENEFICIALPURPOSESOFUSE", "GR_WATERCOURSE_NAME",
            "POLY_SOURCE", "GR_APPLICATION_NUMBER"]     # (the right's id: add12.after asks for its reports by it)
    with zipfile.ZipFile(path) as z:
        name = next(n_ for n_ in z.namelist() if n_.lower().endswith(".csv") and "dictionary" not in n_.lower())
        t = pd.read_csv(z.open(name), usecols=lambda c: c in cols, low_memory=False)
    t = t[t.GR_FEATURE_TYPE.eq("Point of Diversion") & t.GR_STATUS.eq("Active") & t.WR_APP_CLAIM_STATUS.eq("Active")]
    x, y = pd.to_numeric(t.POLY_LONGITUDE, errors="coerce"), pd.to_numeric(t.POLY_LATITUDE, errors="coerce")
    return t[(x >= w) & (x <= e) & (y >= s) & (y <= n)].to_dict("records")


def _california(bbox):
    rows = _calwatrs_rows(bbox)
    out = []
    for r in rows:
        pur = _txt(r.get("WR_APP_CLAIM_BENEFICIALPURPOSESOFUSE"))
        if not CA_USE.search(pur) or CA_NOT.search(pur):
            continue
        u = _txt(r.get("POLY_MAXFLOWRATEUNIT")).lower()
        f = CA_UNIT.get(u)
        q = pd.to_numeric(r.get("POLY_MAXFLOWRATE"), errors="coerce")
        x, y = pd.to_numeric(r.get("POLY_LONGITUDE"), errors="coerce"), pd.to_numeric(r.get("POLY_LATITUDE"), errors="coerce")
        if f is None or pd.isna(q) or q <= 0 or pd.isna(x) or pd.isna(y) or q * f > MAX_CFS:
            continue
        out.append(dict(src="CalWATRS", ref=r.get("GR_OBJECT_ID"), lon=float(x), lat=float(y), cfs=float(q * f),
                        right=_txt(r.get("GR_APPLICATION_NUMBER")), use=pur[:60], stream=_txt(r.get("GR_WATERCOURSE_NAME"), r.get("POLY_SOURCE"))))
    t = pd.DataFrame(out, columns=["src", "ref", "right", "lon", "lat", "cfs", "use", "stream"])
    return t.sort_values("cfs").drop_duplicates("ref", keep="last")      # a point once, at its largest rate


def _srbc(bbox):
    rows = netfetch.last_good("srbc-withdrawals", lambda: _arcgis(
        SRBC, "SourceType='Surface Water' AND ApprovalStatus='Active'",
        ["ApprovalNumber", "SourceName", "SW_Use_30_days", "SW_Use_Withdraw_Limit_Peak", "NAICSCode", "MapLongitude",
         "MapLatitude"], None, page=5000), "SRBC withdrawals")
    w, s, e, n = bbox
    out = []
    for a, _ in rows:
        x, y = a.get("MapLongitude"), a.get("MapLatitude")
        if x is None or y is None or not (w <= x <= e and s <= y <= n) or _txt(a.get("NAICSCode")).startswith("2211"):
            continue
        q = a.get("SW_Use_30_days") or a.get("SW_Use_Withdraw_Limit_Peak") or 0
        if q <= 0 or q * MGD_CFS > MAX_CFS:
            continue
        out.append(dict(src="SRBC", ref=a.get("ApprovalNumber"), lon=x, lat=y, cfs=float(q) * MGD_CFS, use="withdrawal",
                        stream=_txt(a.get("SourceName"))))
    return pd.DataFrame(out, columns=["src", "ref", "lon", "lat", "cfs", "use", "stream"])


def fetch(area4326):
    """The consumptive surface-water points of diversion inside the area (a 4326 outline), from the sources of the
    states it lies in: DataFrame src, ref, lon, lat, cfs, use, stream. A source that can't be reached and has no last
    good copy is left out (NOTE in the log)."""
    bbox = area4326.bounds
    parts = []
    import add12                    # Idaho, Washington, South Carolina (add12.py, 2026-12-10)
    for st, f in (("OR", _oregon), ("CA", _california), ("PA", _srbc)) + tuple(add12.RIGHTS):
        if st in AREA_STATES:
            try:
                parts.append(f(bbox))
            except RuntimeError as e:          # netfetch.FetchError / NetworkDown with no last good copy
                print(f"water rights ({st}): none ({str(e)[:120]})")
    t = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["src", "ref", "lon", "lat", "cfs", "use", "stream"])
    if len(t):
        t = t[shapely.contains(area4326, shapely.points(t.lon.to_numpy(float), t.lat.to_numpy(float)))]
    return add12.after(t.reset_index(drop=True), area4326)      # CalWATRS rights' annual reports (summer_cfs)


def find(v2, low, pods, gauges):
    """{name: ((lon, lat), creek, gauge site)} (flowlib.DIVERSIONS' form) and a table of the diversions found (for the
    log). v2: NHDPlus V2 lines (comid, hydroseq, dnhydroseq, totdasqkm, gnis_name, ftype); low: the flow model's
    late-summer low per comid (cfs, the median over the years); pods: fetch()'s table; gauges: flowlib.creek_gauges
    (site_no, comid, area_km2, div_recent)."""
    if pods is None or not len(pods) or gauges is None or not len(gauges):
        return {}, pd.DataFrame()
    ln = v2[v2.ftype.isin(["StreamRiver", "ArtificialPath"]) & (v2.totdasqkm >= LINE_MIN_KM2)].to_crs(CRS)
    ln = ln.drop_duplicates("comid").reset_index(drop=True)
    p = gpd.GeoSeries(gpd.points_from_xy(pods.lon, pods.lat), crs=4326).to_crs(CRS)
    j, d = ln.sindex.nearest(p.values, return_distance=True, max_distance=POD_M)
    take = pd.Series(pods.cfs.to_numpy(float)[j[0]], index=ln.comid.to_numpy()[j[1]]).groupby(level=0).sum()
    # the takes added up down the network (an upstream line has the higher hydroseq): what the rights above take
    seq = v2.drop_duplicates("comid").set_index("comid")
    seq = seq[seq.index.isin(ln.comid)]
    order = seq.sort_values("hydroseq", ascending=False)
    by_seq = dict(zip(seq.hydroseq, seq.index))
    cum = take.reindex(order.index).fillna(0.0)
    for c, dn in zip(order.index, order.dnhydroseq):
        nx = by_seq.get(dn)
        if nx is not None:
            cum[nx] += cum[c]
    nat = pd.Series(low, dtype=float).reindex(cum.index)
    share = cum / nat.where(nat >= LOW_MIN_CFS)
    hit = set(share[(share >= DIV_SHARE) & (seq.totdasqkm.reindex(share.index) >= DIV_MIN_KM2)].index)
    # the first such line on each path (no line just above it is one): where the takes reach half the creek
    ups = {}
    for up, dn in seq.dnhydroseq.map(by_seq).dropna().items():
        ups.setdefault(int(dn), set()).add(up)
    firsts = [c for c in hit if not (ups.get(c, set()) & hit)]
    g_by_comid = {}
    for g in gauges.itertuples():
        if pd.notna(g.comid) and getattr(g, "div_recent", True):
            g_by_comid.setdefault(int(g.comid), []).append(g)
    out, rows, used = {}, [], set()
    for c in sorted(firsts, key=lambda c: -seq.hydroseq[c]):
        a0, row, gauge = max(seq.totdasqkm[c], 0.01), seq.loc[c], None
        cc = c
        while True:
            if int(cc) in g_by_comid:
                gauge = g_by_comid[int(cc)][0]
                break
            nx = by_seq.get(row.dnhydroseq)
            if nx is None or seq.totdasqkm[nx] > WALK_GROWTH * a0:
                break
            cc, row = nx, seq.loc[nx]
        if gauge is None or gauge.site_no in used:
            continue
        used.add(gauge.site_no)
        geom = ln.geometry[ln.comid == c].iat[0]
        pt = gpd.GeoSeries([shapely.line_interpolate_point(geom, 0.5, normalized=True)], crs=CRS).to_crs(4326).iat[0]
        creek = seq.gnis_name[c] if isinstance(seq.gnis_name[c], str) else None
        nm = f"the diversions on {creek}" if creek else f"the diversions above gauge {gauge.site_no}"
        if nm in out:
            nm = f"{nm} ({gauge.site_no})"
        out[nm] = ((round(pt.x, 5), round(pt.y, 5)), creek, gauge.site_no)
        rows.append(dict(name=nm, comid=int(c), creek=creek, take_cfs=round(float(cum[c]), 2),
                         natural_low_cfs=round(float(nat[c]), 2), share=round(float(share[c]), 2),
                         gauge=gauge.site_no, gauge_name=gauge.station_nm,
                         gauge_flowing=round(float(getattr(gauge, "div_share", np.nan)), 2)))
    return out, pd.DataFrame(rows)
