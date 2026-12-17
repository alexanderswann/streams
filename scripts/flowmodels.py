"""Flow models published by USGS StreamStats (2026-12-10, the agency-data inventory's gap #12, models family).

  equations(state)    every regression equation the National Streamflow Statistics service (streamstats.usgs.gov/
                      nssservices) publishes for a state: peak-flow, low-flow, annual, general, base-flow and bankfull
                      groups, one line per region x statistic with the equation text, its standard errors and the limits
                      of each basin characteristic. Two requests a group: the region list (GET) and one estimate (POST,
                      mid-range values), whose answer carries the equation text. No robots.txt (404); USGS, public domain.
  evaluate(state, v2) the equations whose only characteristic is the drainage area (DRNAREA), evaluated at each NHDPlus
                      V2 line's drainage (totdasqkm) inside the state, where the drainage lies inside the equation's
                      limits. States have several regression regions and the region polygons are not published by the
                      service, so every region's value is kept (n_regions says how many). The other characteristics
                      (slope, precipitation, rock depth ...) are not in the pipeline: those equations are stored only.
  owrd_streamcodes / chesco_streams / cdfw_flow_criteria / ca_gaging_plan / nhdplus_hr / nextgen: the other readers of
                      this module (see each); fetch() runs the ones whose state the area reaches. The two national
                      packages (hundreds of MB to GB) only with FLOWMODELS_BIG=1.
(Nothing is read from www.sciencebase.gov: its robots.txt disallows all agents.)
  fetch(area4326, v2) 02b's hook: every state the area reaches -> _shared/models/nss_equations.csv and
                      nss_estimates.csv.gz. These are ESTIMATES from regional regressions (an ungauged-basin guide, wide
                      standard errors), not measurements: no score, flag or popup uses them.
"""
import io, os, re, zipfile
import userfiles       # the folder of files the user fetched by hand (USER_FETCHED)
import numpy as np, pandas as pd, geopandas as gpd, shapely
from shapely.geometry import box as sbox
from xml.etree import ElementTree as ET
import netfetch
from config import CRS, AREA_STATES

NSS = "https://streamstats.usgs.gov/nssservices"
SQMI_KM2 = 2.589988
FUNCS = {"LOG10": "np.log10", "LOG": "np.log", "LN": "np.log", "EXP": "np.exp", "SQRT": "np.sqrt", "ABS": "np.abs",
         "POW": "np.power", "MIN": "np.minimum", "MAX": "np.maximum"}


def _get(path, **kw):
    return netfetch.fetch("GET", f"{NSS}/{path}", headers=netfetch.UA, timeout=120, **kw).json()


def _mid(lim):
    lo, hi = lim.get("min"), lim.get("max")
    if lo is None and hi is None:
        return 1.0
    return float(lo if hi is None else hi if lo is None else (lo + hi) / 2)


def _group(state, gid):
    """[(region, parameters, results)] of one statistic group: the region list, then one estimate at mid-range values."""
    sc = _get("scenarios", params={"regions": state, "statisticgroups": gid})
    out = []
    for g in sc:
        lims = {}
        for rr in g.get("regressionRegions", []):
            for p in rr["parameters"]:
                p["value"] = _mid(p.get("limits") or {})
                lims[(rr["id"], p["code"])] = p.get("limits") or {}
        body = [g]
        est = netfetch.fetch("POST", f"{NSS}/scenarios/estimate", params={"regions": state, "statisticgroups": gid},
                             json=body, headers=netfetch.UA, timeout=120).json()
        for rr in est[0].get("regressionRegions", []):
            out.append(dict(region=rr["id"], region_name=rr["name"],
                            params=[dict(code=p["code"], limits=lims.get((rr["id"], p["code"]), {})) for p in rr["parameters"]], results=rr.get("results", [])))
    return out


def equations(state):
    """The state's equations as a DataFrame (empty when the service has none)."""
    def go():
        rows = []
        for g in _get("statisticgroups", params={"regions": state}):
            try:
                regs = _group(state, g["id"])
            except Exception as e:                      # noqa: BLE001 (a group whose estimate the service refuses)
                netfetch.note(f"StreamStats {state} {g['name']}: no equations ({str(e)[:80]})")
                continue
            for r in regs:
                lim = {p["code"]: [p["limits"].get("min"), p["limits"].get("max")] for p in r["params"]}
                for s in r["results"]:
                    se = {e["code"]: e["value"] for e in s.get("errors", [])}
                    rows.append(dict(state=state, group=g["code"], group_name=g["name"], region=r["region"],
                                     region_name=r["region_name"], stat=s["code"], stat_name=s["name"],
                                     unit=(s.get("unit") or {}).get("abbr"), equation=s.get("equation"),
                                     se_pct=se.get("SE"), asep_pct=se.get("ASEp"), n_regions=0, limits=lim))
        return rows
    rows = netfetch.last_good(f"nss-equations-{state}", go, f"StreamStats {state} regression equations")
    t = pd.DataFrame(rows)
    if len(t):
        t["n_regions"] = t.groupby(["group"]).region.transform("nunique")
        t["limits"] = t.limits.map(lambda d: d if isinstance(d, dict) else {})
    return t


def _compile(eq):
    e = eq.replace("^", "**")
    for k, v in FUNCS.items():
        e = re.sub(rf"\b{k}\s*\(", v + "(", e, flags=re.I)
    return e


def evaluate(state, v2, eqs=None):
    """Estimates for the V2 lines of `state` (v2 with comid, totdasqkm, state): the equations with DRNAREA only."""
    eqs = equations(state) if eqs is None else eqs
    if not len(eqs):
        return pd.DataFrame()
    da = (v2.totdasqkm.to_numpy() / SQMI_KM2)
    out = []
    for r in eqs.itertuples():
        if not r.equation or set(r.limits) != {"DRNAREA"}:
            continue
        lo, hi = r.limits["DRNAREA"]
        ok = (da > 0) & (da >= (lo if lo is not None else 0)) & (da <= (hi if hi is not None else np.inf))
        if not ok.any():
            continue
        try:
            q = eval(_compile(r.equation), {"np": np, "__builtins__": {}}, {"DRNAREA": da[ok]})    # noqa: S307
        except Exception:                                # noqa: BLE001 (an equation form not understood: left stored)
            continue
        out.append(pd.DataFrame(dict(comid=v2.comid.to_numpy()[ok], state=state, group=r.group, region=r.region,
                                     stat=r.stat, unit=r.unit, value=np.round(np.asarray(q, float), 4),
                                     se_pct=r.se_pct, n_regions=r.n_regions)))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def fetch(area4326, v2, out_dir, states=None):
    """02b's hook: write nss_equations.csv and nss_estimates.csv.gz (flagged as estimates) into out_dir for the states the
    area reaches. v2: the area's NHDPlus V2 lines (comid, totdasqkm, geometry in the project CRS)."""
    import derive
    os.makedirs(out_dir, exist_ok=True)
    states = tuple(states or AREA_STATES)
    st = derive._state_outlines().to_crs(v2.crs)
    mid = v2.copy()
    mid["geometry"] = v2.geometry.centroid
    mid = gpd.sjoin(mid[["comid", "totdasqkm", "geometry"]], st[st.STUSPS.isin(states)], how="inner", predicate="within")
    eq_all, est_all = [], []
    for s in states:
        try:
            e = equations(s)
        except Exception:                                # noqa: BLE001 (not fetched, no earlier copy: noted by netfetch)
            continue
        if not len(e):
            continue
        eq_all.append(e.assign(limits=e.limits.map(lambda d: ";".join(f"{k}={v[0]}..{v[1]}" for k, v in d.items()))))
        est = evaluate(s, mid[mid.STUSPS == s], e.assign(limits=e.limits))
        est_all.append(est)
        print(f"StreamStats {s}: {len(e)} equations ({e.group.nunique()} groups), {len(est)} estimates on "
              f"{est.comid.nunique() if len(est) else 0} lines", flush=True)
    # the other readers of this module, by state (one that can't be reached and has no earlier copy is left out)
    a = area4326
    for st_code, read in (("PA", lambda: chesco_streams(a, v2, out_dir)), ("OR", lambda: owrd_streamcodes(a, v2, out_dir)),
                          ("WY", lambda: wy_seo(a, out_dir)), ("CA", lambda: cdfw_flow_criteria(a, out_dir)),
                          ("CA", lambda: ca_gaging_plan(out_dir)), (None, lambda: nextgen(v2, out_dir))):
        if st_code is None or st_code in states:
            try:
                read()
            except Exception as e:                       # noqa: BLE001
                netfetch.note(f"models family: a source was left out ({str(e)[:100]})")
    if os.environ.get("FLOWMODELS_BIG") == "1":
        for h in _hu4(a):
            nhdplus_hr(h[:4], v2, out_dir)
    if eq_all:
        pd.concat(eq_all).assign(estimate=True).to_csv(f"{out_dir}/nss_equations.csv", index=False)
        pd.concat(est_all).assign(estimate=True).to_csv(f"{out_dir}/nss_estimates.csv.gz", index=False)


# ---- the other sources of the models family (hydrography joins and apps whose data can be read) ----
OWRD_CODES = "https://gis.wrd.state.or.us/server/rest/services/hydro/Hydro_NHD_Streamcode_WGS84/MapServer/0"
CDFW_IFP = "https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/IFP_Web_Map_WFL1/FeatureServer/0"
SB19 = "https://www.waterboards.ca.gov/waterrights/water_issues/programs/stream_gaging_plan/docs/sb19-data.xlsx"
HR_BUCKET = "https://prd-tnm.s3.amazonaws.com/StagedProducts/Hydrography/NHDPlusHR/VPU/Current/GPKG"
PERSON = re.compile(r"owner|applicant|claimant|e-?mail|phone|user ?id|userid|creator|editor", re.I)


def _lines_to_v2(lines, v2, tol_m=30.0, share=0.5):
    """Pairs (line index, comid): the V2 lines with at least `share` of their length within tol_m of the line."""
    if not len(lines) or not len(v2):
        return pd.DataFrame(columns=["i", "comid"])
    lines = lines.to_crs(v2.crs)
    buf = gpd.GeoDataFrame({"i": np.arange(len(lines))}, geometry=lines.geometry.buffer(tol_m).values, crs=v2.crs)
    j = gpd.sjoin(v2[["comid", "geometry"]], buf, predicate="intersects")
    if j.empty:
        return pd.DataFrame(columns=["i", "comid"])
    b = buf.geometry.reindex(j.index_right).values
    inside = shapely.length(shapely.intersection(j.geometry.values, np.asarray(b)))
    keep = inside >= share * shapely.length(j.geometry.values)
    return j[keep][["index_right", "comid"]].rename(columns={"index_right": "i"}).reset_index(drop=True)


def _segments_to_v2(lines, v2, tol_m=30.0, share=0.5):
    """Pairs (line index, comid) for a source cut into segments shorter than V2's lines: each segment goes to the V2
    line that holds the most of it within tol_m, when that is at least `share` of the segment."""
    lines = lines.to_crs(v2.crs)
    seg = gpd.GeoDataFrame({"i": np.arange(len(lines))}, geometry=lines.geometry.values, crs=v2.crs)
    buf = gpd.GeoDataFrame({"comid": v2.comid.to_numpy()}, geometry=v2.geometry.buffer(tol_m).values, crs=v2.crs)
    j = gpd.sjoin(seg, buf, predicate="intersects")
    if j.empty:
        return pd.DataFrame(columns=["i", "comid"])
    inside = shapely.length(shapely.intersection(j.geometry.values, np.asarray(buf.geometry.reindex(j.index_right).values)))
    j["part"] = inside / np.maximum(shapely.length(j.geometry.values), 1e-6)
    j = j[j.part >= share].sort_values(["part", "comid"], ascending=[False, True]).drop_duplicates("i")
    return j[["i", "comid"]].reset_index(drop=True)


def _arcgis_geojson(url, bbox, where="1=1", page=2000):
    """Every feature of an ArcGIS layer inside bbox (lon/lat), paged at the layer's own maxRecordCount."""
    feats, off = [], 0
    while True:
        p = dict(where=where, outFields="*", returnGeometry="true", outSR=4326, f="geojson", resultOffset=off,
                 resultRecordCount=page, geometry=",".join(f"{v:.5f}" for v in bbox), geometryType="esriGeometryEnvelope",
                 inSR=4326, spatialRel="esriSpatialRelIntersects")
        js = netfetch.fetch("GET", f"{url}/query", headers=netfetch.UA, timeout=180, params=p,
                            ok=lambda r: r.ok and "error" not in r.json()).json()
        f = js.get("features") or []
        feats += f
        if not js.get("exceededTransferLimit") and len(f) < page:
            return feats
        off += len(f)


def _drop_people(df):
    return df.drop(columns=[c for c in df.columns if PERSON.search(str(c))])


def owrd_streamcodes(area4326, v2, out_dir):
    """Oregon: OWRD stream codes conflated to NHD (29,366 routed lines statewide; the area's box only), as the Water
    Resources Department gives them (streamcode, source, tributary_to ...; the staff user id column dropped), with the
    V2 lines each follows -> owrd_streamcodes.csv (one row per code line x V2 comid)."""
    feats = netfetch.last_good(f"owrd-streamcodes-{netfetch.key(*area4326.bounds)}",
                               lambda: _arcgis_geojson(OWRD_CODES, area4326.bounds), "OWRD stream codes")
    if not feats:
        return None
    g = _drop_people(gpd.GeoDataFrame.from_features(feats, crs=4326))
    g = g[g.intersects(area4326)].reset_index(drop=True)
    gm = g.to_crs(CRS)
    pairs = _lines_to_v2(gm, v2)
    t = g.drop(columns="geometry").assign(i=np.arange(len(g))).merge(pairs, on="i", how="left").drop(columns="i")
    t.to_csv(f"{out_dir}/owrd_streamcodes.csv", index=False)
    return t


def cdfw_flow_criteria(area4326, out_dir):
    """California: the HUC12 watersheds with a CDFW Instream Flow Program study (the Watershed Criteria Map's layer,
    207 statewide): study names, document links (the reports are PDFs, not read here) -> cdfw_flow_criteria.csv."""
    feats = netfetch.last_good(f"cdfw-ifp-{netfetch.key(*area4326.bounds)}",
                               lambda: _arcgis_geojson(CDFW_IFP, area4326.bounds), "CDFW instream flow study HUC12s")
    if not feats:
        return None
    g = gpd.GeoDataFrame.from_features(feats, crs=4326)
    g = g[g.intersects(area4326)]
    t = g.drop(columns="geometry")
    t.to_csv(f"{out_dir}/cdfw_flow_criteria.csv", index=False)
    _cdfw_reports(t, out_dir)
    return t


def _cdfw_reports(t, out_dir):
    """The linked reports (PDF on nrm.dfg.ca.gov) of the area's HUC12s, one request each: the text of every page ->
    cdfw_flow_report_pages.csv.gz (url, title, page, text); the flow tables are in that text."""
    from pypdf import PdfReader
    links = {}
    for c in [c for c in t.columns if c.startswith("DocumentHyperlink")]:
        for v in t[c].dropna():
            for url, title in re.findall(r'href="([^"]+)"[^>]*>([^<]*)<', str(v)):
                if "nrm.dfg.ca.gov/FileHandler" in url:
                    links[url.strip()] = title.strip()
    rows = []
    for url, title in links.items():
        def one(u=url):
            r = netfetch.fetch("GET", u, headers=netfetch.UA, timeout=300)
            return [p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content)).pages]
        try:
            pages = netfetch.last_good(f"cdfw-report-{netfetch.key(url)}", one, f"CDFW report {title[:60]}")
        except Exception as e:                           # noqa: BLE001
            netfetch.note(f"CDFW report not read ({url}): {str(e)[:80]}")
            continue
        rows += [dict(url=url, title=title, page=i + 1, text=x) for i, x in enumerate(pages)]
    pd.DataFrame(rows, columns=["url", "title", "page", "text"]).to_csv(f"{out_dir}/cdfw_flow_report_pages.csv.gz",
                                                                        index=False)


def _xlsx(blob):
    """{sheet name: rows} of an .xlsx, from its XML (no openpyxl in the project's venv)."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
          "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
    z = zipfile.ZipFile(io.BytesIO(blob))
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
            ss.append("".join(t.text or "" for t in si.iter(f"{{{ns['m']}}}t")))
    rel = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    out = {}
    for sh in ET.fromstring(z.read("xl/workbook.xml")).find("m:sheets", ns):
        path = "xl/" + rel[sh.get(f"{{{ns['r']}}}id")].lstrip("/").replace("xl/", "")
        rows = []
        for row in ET.fromstring(z.read(path)).iter(f"{{{ns['m']}}}row"):
            vals = {}
            for c in row.findall("m:c", ns):
                col = re.match(r"[A-Z]+", c.get("r")).group()
                v = c.find("m:v", ns)
                if c.get("t") == "inlineStr":
                    x = "".join(t.text or "" for t in c.iter(f"{{{ns['m']}}}t"))
                elif v is None:
                    continue
                else:
                    x = ss[int(v.text)] if c.get("t") == "s" else v.text
                vals[col] = x
            rows.append(vals)
        out[sh.get("name")] = rows
    return out


def ca_gaging_plan(out_dir):
    """California: the State Water Board's Stream Gaging Plan (SB 19) data workbook behind the GageGap tool (gauge
    priorities and gaps for the 4,469 California HUC12s) -> one CSV per sheet, ca_sb19_<sheet>.csv, all cells kept."""
    def get():
        return netfetch.fetch("GET", SB19, headers=netfetch.UA, timeout=300).content
    blob = netfetch.last_good("ca-sb19-data-b64", lambda: __import__("base64").b64encode(get()).decode(), "SB 19 gaging plan data")
    sheets = _xlsx(__import__("base64").b64decode(blob))
    for name, rows in sheets.items():
        cols = sorted({k for r in rows for k in r}, key=lambda c: (len(c), c))
        pd.DataFrame([[r.get(c) for c in cols] for r in rows], columns=cols).to_csv(
            f"{out_dir}/ca_sb19_{re.sub('[^A-Za-z0-9]+', '_', name)}.csv", index=False)
    return {k: len(v) for k, v in sheets.items()}


def nhdplus_hr_erom(gpkg, v2, out_dir):
    """NHDPlus HR's mean-annual flow (NHDPlusEROMMA: QAMA, QEMA in cfs, velocity ...) of each 1:24k line of one HU4/HU8
    GeoPackage, each HR line joined to the V2 line that holds most of it (at least half within 30 m) ->
    nhdplus_hr_erom.csv.gz (appended per package). The HU4 packages are 0.6 to 1.4 GB: the hook downloads them only with
    FLOWMODELS_BIG=1."""
    import pyogrio
    e = pyogrio.read_dataframe(gpkg, layer="NHDPlusEROMMA", read_geometry=False)
    src = pyogrio.read_info(gpkg, layer="NHDFlowline")["crs"]
    box = tuple(gpd.GeoSeries([sbox(*v2.total_bounds)], crs=v2.crs).to_crs(src).total_bounds)
    cols = {c.lower(): c for c in pyogrio.read_info(gpkg, layer="NHDFlowline")["fields"]}    # (case differs by package)
    f = pyogrio.read_dataframe(gpkg, layer="NHDFlowline", bbox=box,
                               columns=[cols[c] for c in ("nhdplusid", "gnis_name", "ftype", "fcode")])
    f.columns = [c if c == "geometry" else c.lower() for c in f.columns]
    e.columns = [c.lower() for c in e.columns]
    f = f.merge(e, on="nhdplusid", how="left")
    f["geometry"] = f.geometry.force_2d()
    f = f.to_crs(v2.crs)
    pairs = _segments_to_v2(f, v2)
    t = f.drop(columns="geometry").assign(i=np.arange(len(f))).merge(pairs, on="i", how="left").drop(columns="i")
    path = f"{out_dir}/nhdplus_hr_erom.csv.gz"
    if os.path.exists(path):
        t = pd.concat([pd.read_csv(path), t]).drop_duplicates(["nhdplusid", "comid"])
    t.to_csv(path, index=False)
    return t


def _download(url, what, tmp_dir):
    path = f"{tmp_dir}/{what}"
    netfetch.urlretrieve(url, path + ".tmp", read=300, limit=3600)
    os.replace(path + ".tmp", path)
    return path


def _hu4(area4326):
    """The HU4 units the area's box meets (derive.hu4, the WBD service)."""
    import derive
    return derive.hu4(tuple(gpd.GeoSeries([area4326], crs=4326).to_crs(CRS).total_bounds), CRS)


def nhdplus_hr(hu4, v2, out_dir):
    """Download one HU4's current NHDPlus HR GeoPackage (0.6 to 1.4 GB zipped), read it with nhdplus_hr_erom, delete it."""
    ls = netfetch.fetch("GET", "https://prd-tnm.s3.amazonaws.com/", headers=netfetch.UA, timeout=120, params={
        "prefix": f"StagedProducts/Hydrography/NHDPlusHR/VPU/Current/GPKG/NHDPLUS_H_{hu4}_"}).text
    key = sorted(re.findall(r"<Key>([^<]+_GPKG\.zip)</Key>", ls))[-1]
    zp = _download(f"https://prd-tnm.s3.amazonaws.com/{key}", f"hr_{hu4}.zip", out_dir)
    with zipfile.ZipFile(zp) as z:
        name = next(n for n in z.namelist() if n.endswith(".gpkg"))
        z.extract(name, out_dir)
    try:
        return nhdplus_hr_erom(f"{out_dir}/{name}", v2, out_dir)
    finally:
        os.remove(f"{out_dir}/{name}")
        os.remove(zp)


NEXTGEN_INBOX = f"{userfiles.ROOT}/us/nextgen-hydrofabric/conus_nextgen.gpkg"


def nextgen(v2, out_dir, gpkg=NEXTGEN_INBOX):
    """NextGen hydrofabric v2.2 (Lynker/NOAA-OWP, CC BY-NC-SA 4.0: stored for research, never drawn): the flowpath
    attributes (top and bottom width, channel slope, roughness ...) of the flowpaths that carry the area's NHDPlus V2
    COMIDs (network.hf_id) -> nextgen_flowpaths.csv.gz. The publisher's bucket refuses the data files (403,
    2026-12-15), so this reads a copy the user fetched; without one it does nothing."""
    import sqlite3
    if not os.path.exists(gpkg):
        return None
    db = sqlite3.connect(f"file:{gpkg}?mode=ro", uri=True)
    db.execute("ATTACH ':memory:' AS m")
    db.execute("CREATE TABLE m.c (comid INTEGER PRIMARY KEY)")
    db.executemany("INSERT OR IGNORE INTO m.c VALUES (?)", [(int(c),) for c in v2.comid])
    net = pd.read_sql("SELECT DISTINCT n.id, CAST(n.hf_id AS INTEGER) AS comid FROM network n "
                      "JOIN m.c c ON c.comid = CAST(n.hf_id AS INTEGER)", db)
    db.execute("CREATE TABLE m.i (id TEXT PRIMARY KEY)")
    db.executemany("INSERT OR IGNORE INTO m.i VALUES (?)", [(i,) for i in net.id.dropna()])
    att = pd.read_sql('SELECT a.* FROM "flowpath-attributes" a JOIN m.i i ON i.id = a.id', db)
    db.close()
    t = net.merge(att, on="id")
    t.to_csv(f"{out_dir}/nextgen_flowpaths.csv.gz", index=False)
    return t


CHESCO = "https://services.arcgis.com/G4S1dGvn7PIgYd6Y/arcgis/rest/services/Named_Streams_Aug2025/FeatureServer/2"


def chesco_streams(area4326, v2, out_dir):
    """Chester County (PA) GIS: the county's extended hydrography network (watercourse segments with name, WRDS code,
    watershed, stream order), the area's box only, joined to the V2 lines each follows -> chesco_streams.csv.gz."""
    feats = netfetch.last_good(f"chesco-streams-{netfetch.key(*area4326.bounds)}",
                               lambda: _arcgis_geojson(CHESCO, area4326.bounds), "Chester County streams")
    if not feats:
        return None
    g = _drop_people(gpd.GeoDataFrame.from_features(feats, crs=4326))
    g = g[g.intersects(area4326)].reset_index(drop=True)
    pairs = _segments_to_v2(g, v2)
    t = g.drop(columns="geometry").assign(i=np.arange(len(g))).merge(pairs, on="i", how="left").drop(columns="i")
    t.to_csv(f"{out_dir}/chesco_streams.csv.gz", index=False)
    return t


WYSEO = "https://seoflow.wyo.gov"


def wy_seo(area4326, out_dir):
    """Wyoming State Engineer's Office stream and ditch stations (its public AQUARIUS WebPortal, seoflow.wyo.gov;
    robots.txt empty, no terms of its own): the discharge data sets of the stations inside the area (one request for
    the whole list, then one export a data set, the points since 2011 July to October, averaged to Mountain-time days)
    -> wy_seo_sites.csv and wy_seo_daily.csv.gz (site, date, cfs)."""
    def listing():
        return netfetch.fetch("POST", f"{WYSEO}/Data/Data_List", headers=netfetch.UA, timeout=180, data={
            "sort": "", "page": 1, "pageSize": 3000, "group": "", "filter": "", "interval": "Latest",
            "parameters[0]": 57}).json()["Data"]
    t = pd.DataFrame(netfetch.last_good("wyseo-discharge-datasets", listing, "Wyoming SEO stations"))
    if not len(t):
        return None
    g = gpd.GeoDataFrame(t, geometry=gpd.points_from_xy(t.LocX, t.LocY), crs=4326)
    g = g[g.intersects(area4326) & (g.EndOfRecord.fillna("") >= "2011")]
    g = g[~g.DatasetIdentifier.str.contains("Historical")]
    daily = []
    for r in g.itertuples():
        def one(ds=r.DatasetIdentifier):
            x = netfetch.fetch("GET", f"{WYSEO}/Export/DataSet", headers=netfetch.UA, timeout=300, params={
                "DataSet": ds, "DateRange": "Custom", "StartTime": "2011-01-01", "EndTime": "2030-01-01",
                "ExportFormat": "csv"})
            z = zipfile.ZipFile(io.BytesIO(x.content))
            d = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), skiprows=1)
            d.columns = ["utc", "cfs"]
            day = pd.to_datetime(d.utc) - pd.Timedelta(hours=7)
            d = d[day.dt.month.isin((7, 8, 9, 10))]
            m = d.cfs.groupby(day[d.index].dt.strftime("%Y-%m-%d")).mean().dropna().round(3)
            return [[k, v] for k, v in m.items()]
        try:
            rows = netfetch.last_good(f"wyseo-{netfetch.key(r.DatasetIdentifier)}", one, f"Wyoming SEO {r.Location}")
        except Exception as e:                           # noqa: BLE001 (one data set the portal won't export)
            netfetch.note(f"Wyoming SEO {r.DatasetIdentifier}: not exported ({str(e)[:80]})")
            continue
        daily.append(pd.DataFrame(rows, columns=["date", "cfs"]).assign(site=r.DatasetIdentifier))
    g.drop(columns=["geometry", "Background", "Sequence"], errors="ignore").to_csv(f"{out_dir}/wy_seo_sites.csv", index=False)
    d = pd.concat(daily, ignore_index=True) if daily else pd.DataFrame(columns=["date", "cfs", "site"])
    d.to_csv(f"{out_dir}/wy_seo_daily.csv.gz", index=False)
    return g, d
