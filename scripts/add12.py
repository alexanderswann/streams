"""More water-rights, release and station sources for gap #12 (2026-12-10; the inventory's family "add12").

Extends diversions.py (points of diversion), opgauges.py (stations and releases) with sources of states and operators
they did not read yet. Everything here is read whole for the area's box (or, for a service that cannot filter, in one
download), kept as a raw table under data/raw/<area>/_shared/flow/ and credited in credits.py; what changes a score is
unchanged: only a gauge below a diversion that shows the creek dry in most summers (diversions.find).

  Water rights (diversions.fetch calls RIGHTS; each reader returns diversions' table src, ref, lon, lat, cfs, use,
  stream [+ season] of the points that take water away, and writes the whole layer to water_rights_<ST>_raw.csv.gz
  with its decision (counted, why); owners' names and addresses are never kept):
    - Idaho: IDWR's WaterRightPods (active licensed/decreed rights, cfs), with the standard irrigation season of
      IDWR's SeasonOfUse polygons.
    - Washington: Ecology's WaterDiversionsNHD (surface points of diversion of water-right documents, cfs; the NHD
      reach code and measure of each point are kept).
    - South Carolina: DES's surface-water withdrawal permits and registrations (monthly volume in million gallons).
  after(table, area)    the CalWATRS rows with their right's annual reports (reported monthly diversion volumes) and
      water-right terms (face value, maximum rate), kept raw in calwatrs_reports.csv.gz / calwatrs_rights.csv.gz,
      and `summer_cfs` (the median over reported years of July-October's mean diversion) beside the right's rate.
  Basin commissions (stored only, 02b calls commission_tables): DRBC's approved dockets and SRBC's consumptive-use
      mitigation projects (low-flow releases with their trigger gauges).
  Stations: rise_stations() Reclamation's RISE API (reservoir and river daily series at Reclamation's dams and stations
      inside the area; opgauges.records adds them beside CWMS and CDEC) and cdec_sensors() the CDEC sensors the gauge
      records do not use (full natural flow 8 daily / 65 monthly, canal diversion 110, scheduled release 7, total release
      85), kept as cdec_sensors.csv.gz. Both sites' robots.txt close them to crawlers; read on the user's word
      (2026-12-15), one paced request at a time.
"""
import os, re, io, json, time, datetime as dt
import numpy as np, pandas as pd, geopandas as gpd, shapely
import netfetch
from config import CRS, SHARED, AREA_STATES

FLOW = f"{SHARED}/flow"
FIRST_YEAR = 2011                   # the summers the gauge records start with (opgauges.FIRST_YEAR)
CACHE_DAYS = 7
PACE_S = 1.5                        # pause before each request to CDEC and RISE (the user, 2026-12-15: read them, politely)
MGD_CFS = 1.547229                  # million gallons a day -> cfs
AF_CFS_DAY = 1.98347                # acre-feet in one cfs-day

IDWR_PODS = "https://gis.idwr.idaho.gov/hosting/rest/services/Allocation/WaterRightPods/FeatureServer/0/query"
IDWR_SEASON = "https://gis.idwr.idaho.gov/hosting/rest/services/Irrigation/SeasonOfUse/FeatureServer/0/query"
IDWR_HYD = "https://gis.idwr.idaho.gov/hosting/rest/services/Reference/UsbrHydrometStations/MapServer/0/query"
RISE = "https://data.usbr.gov"
CDEC = "https://cdec.water.ca.gov/dynamicapp/req"
CAGAGES = ("https://gispublic.waterboards.ca.gov/portalserver/rest/services/Hosted/"
           "California_Stream_Gages_(View1)/FeatureServer/0/query")
WA_DIV = "https://gis.ecology.wa.gov/serverext/rest/services/Authoritative/WR/MapServer/1/query"
WA_DEV = ("https://gis.ecology.wa.gov/serverext/rest/services/WR/Water_Resources_Map_Service/MapServer/1/query")
SC_DES = "https://gis.des.sc.gov/gisserver/rest/services/water/Water_Permits/MapServer/{}/query"
CA_AR = "https://services.arcgis.com/Wvy1i2QPQwOxNumH/arcgis/rest/services/annual_reports/FeatureServer/0/query"
CA_PWR = "https://services.arcgis.com/Wvy1i2QPQwOxNumH/arcgis/rest/services/public_water_right/FeatureServer/0/query"
DRBC = "https://services1.arcgis.com/HERT3Lrqxe0YUfxz/arcgis/rest/services/All_Docket/FeatureServer/0/query"
SRBC_MIT = "https://gis.srbc.gov/arcgis/rest/services/Mapping/CU_Mitigation/MapServer/0/query"

# ---- the decision rules (CHOICES.md, 2026-12-10): a right counts when it names a use that takes water away and no
# use that gives it back or leaves it in the creek (power, fish, wildlife, recreation, storage, instream flow): a
# mixed right can't be split, and the map lowers only what is near-certain.
ID_NOT = re.compile(r"POWER|HYDRO|FISH|AQUACULT|WILDLIFE|RECREATION|AESTHETIC|STORAGE|INSTREAM|MINIMUM|STREAM FLOW|"
                    r"ADMINISTRATIVE|GEOTHERMAL|HEATING|MITIGATION", re.I)
ID_USE = re.compile(r"IRRIGATION|DOMESTIC|STOCKWATER|MUNICIPAL|COMMERCIAL|INDUSTRIAL|MINING|MANUFACT|AGRICULT|"
                    r"FIRE PROTECTION|DUST", re.I)
WA_USE = {"IR", "ST", "DG", "DS", "DM", "FR", "CI", "MU", "MI", "DY", "DC"}   # irrigation, stock, domestic (single, group,
                                      # multiple, commercial), frost protection, commercial/industrial, municipal, mining, dairy
WA_NOT = {"PO", "HP", "HE", "HW", "FS", "FP", "WL", "RE", "IF", "EN", "RW", "NR"}   # power, hydro, fish, wildlife, recreation,
                                      # instream flow, environmental, nonconsumptive (Ecology's own purpose codes)
WA_DOC_NOT = {"AP"}                   # an application is not a right
SC_USE = {"Water Supply", "Golf Course", "Industrial", "Mining"}         # Power Hydro / Thermal / Nuclear give it back
SC_NOT_SOURCE = re.compile(r"lake|reservoir|pond|intracoastal|canal|ocean|sound", re.I)   # storage, not a creek
MAX_CFS = 10000.0


def _arc(url, where, fields, bbox=None, page=2000):
    from diversions import _arcgis
    return _arcgis(url, where, fields, bbox, page)


def _write(df, name):
    os.makedirs(FLOW, exist_ok=True)
    df.to_csv(f"{FLOW}/{name}", index=False)


def _split(t, key, col):
    """One right's rate listed at each of its points counts once: spread evenly over the points in the table."""
    n = t.groupby(key)[key].transform("size")
    return t[col] / n


# ---------------------------------------------------------------- Idaho
def idaho(bbox):
    flds = ["WaterRightNumber", "BasinNumber", "SequenceNumber", "SplitSuffix", "VersionNumber", "Status", "Basis",
            "PriorityDate", "OverallMaxDiversionRate", "Source", "SourceQualifier", "TributaryOf", "TributaryOfQualifier",
            "WaterDistrictNumber", "DiversionName", "DataSource", "DiversionType", "RightID", "PointOfDiversionID", "WRReport",
            "SpatialDataID", "TrustOrNonTrust", "Uses", "OverallMaxDiversionVolume"]       # (no Owner)
    rows = netfetch.last_good(f"idwr-pods-{netfetch.key(*bbox)}", lambda: _arc(IDWR_PODS, "1=1", flds, bbox),
                              "IDWR points of diversion")
    t = pd.DataFrame([dict(a, lon=x, lat=y) for a, (x, y) in rows if x is not None])
    if not len(t):
        return pd.DataFrame(columns=["src", "ref", "lon", "lat", "cfs", "use", "stream"])
    t["WaterRightNumber"] = t.WaterRightNumber.str.strip()
    t["PriorityDate"] = pd.to_datetime(t.PriorityDate, unit="ms", errors="coerce").dt.date
    surf = ~t.Source.fillna("").str.contains("GROUND|WELL", case=False)
    use = t.Uses.fillna("")
    q = pd.to_numeric(t.OverallMaxDiversionRate, errors="coerce")
    t["counted"] = surf & use.str.contains(ID_USE) & ~use.str.contains(ID_NOT) & (q > 0) & (q <= MAX_CFS)
    t["why"] = np.where(~surf, "ground water", np.where(use.str.contains(ID_NOT), "non-consumptive or storage use",
                np.where(~use.str.contains(ID_USE), "no consumptive use", np.where(~(q > 0), "no rate", ""))))
    # the right's whole rate is listed at each of its points: spread over its counted points
    c = t[t.counted].copy()
    c["cfs"] = _split(c.assign(k=c.RightID), "k", "OverallMaxDiversionRate") if len(c) else []
    # the standard irrigation season of the place (IDWR's SeasonOfUse polygons), for rights that irrigate
    season = pd.Series("", index=c.index)
    if len(c):
        try:
            season = _idaho_season(c, bbox)
        except RuntimeError:
            pass
    c["season"] = season.where(c.Uses.str.contains("IRRIGATION", case=False), "")
    t["season"] = c.season.reindex(t.index).fillna("")
    _write(t.assign(cfs=c.cfs.reindex(t.index)), "water_rights_ID_raw.csv.gz")
    return pd.DataFrame(dict(src="IDWR", ref=c.WaterRightNumber + "#" + c.PointOfDiversionID.astype(str), lon=c.lon,
                             lat=c.lat, cfs=c.cfs.astype(float), use=c.Uses.str[:60], stream=c.Source.fillna("").str.title(),
                             season=c.season)).reset_index(drop=True)


def _idaho_season(c, bbox):
    """Each counted point's standard irrigation season 'm/d-m/d' from the SeasonOfUse polygons (geometry, 4326)."""
    from diversions import _get
    js = netfetch.last_good("idwr-season-poly", lambda: _get(IDWR_SEASON, params=dict(
        where="1=1", outFields="SEASON", returnGeometry="true", outSR=4326, f="geojson")).json(), "IDWR season of use")
    g = gpd.GeoDataFrame.from_features(js["features"], crs=4326)
    p = gpd.GeoDataFrame(index=c.index, geometry=gpd.points_from_xy(c.lon, c.lat), crs=4326)
    j = gpd.sjoin(p, g[["SEASON", "geometry"]], how="left", predicate="within")
    s = j.SEASON.groupby(level=0).first()
    return s.reindex(c.index).fillna("").str.replace(" ", "")


# ---------------------------------------------------------------- Washington
def washington(bbox):
    flds = ["Permanent_Identifier", "ReachCode", "Measure", "EventType", "WR_REPORT_STATUS", "WR_Doc_NR", "WR_DOC_ID",
            "WR_Doc_Typ", "Quality_CD", "Fill_CD", "doc_cfs_qt", "doc_gpm_qt", "doc_acre_f", "acres_irr_", "purpose_li",
            "Source_FeatureID", "wr_doc_cer", "D_Point_ID"]            # (no names, no addresses)
    rows = netfetch.last_good(f"wa-divnhd-{netfetch.key(*bbox)}", lambda: _arc(WA_DIV, "1=1", flds, bbox),
                              "Ecology water diversions")
    t = pd.DataFrame([dict(a, lon=x, lat=y) for a, (x, y) in rows if x is not None])
    if not len(t):
        return pd.DataFrame(columns=["src", "ref", "lon", "lat", "cfs", "use", "stream"])
    cfs = pd.to_numeric(t.doc_cfs_qt, errors="coerce").fillna(0)
    gpm = pd.to_numeric(t.doc_gpm_qt, errors="coerce").fillna(0) / 448.831
    q = cfs.where(cfs > 0, gpm)
    pur = t.purpose_li.fillna("").str.split()
    has_use = pur.map(lambda p: bool(WA_USE & set(p)))
    has_not = pur.map(lambda p: bool(WA_NOT & set(p)))
    ok_doc = ~t.WR_Doc_Typ.fillna("").str.strip().isin(WA_DOC_NOT)
    t["counted"] = ok_doc & has_use & ~has_not & (q > 0) & (q <= MAX_CFS)
    t["why"] = np.where(~ok_doc, "application", np.where(has_not, "non-consumptive use",
               np.where(~has_use, "no consumptive use", np.where(~(q > 0), "no rate", ""))))
    t["rate_cfs"] = q
    c = t[t.counted].copy()
    c["cfs"] = _split(c, "WR_Doc_NR", "rate_cfs") if len(c) else []      # one document's rate spread over its points
    _write(t.assign(cfs=c.cfs.reindex(t.index)), "water_rights_WA_raw.csv.gz")
    try:
        _wa_devices(bbox, t)
    except RuntimeError as e:
        print(f"Ecology device points: none ({str(e)[:100]})")
    c = c[c.cfs > 0]
    return pd.DataFrame(dict(src="Ecology", ref=c.WR_Doc_NR.str.strip() + "#" + c.Permanent_Identifier.str[1:9], lon=c.lon,
                             lat=c.lat, cfs=c.cfs.astype(float), use=c.purpose_li.fillna("").str[:60],
                             stream="")).reset_index(drop=True)


def _wa_devices(bbox, nhd):
    """The Water Resources Explorer's device points (diversions, pumps, dams, wells; types and ids, no rates), kept as
    water_devices_WA.csv.gz, marked when the same point (D_Point_ID) is one of WaterDiversionsNHD's (whose documents
    carry the rates)."""
    rows = netfetch.last_good(f"wa-devices-{netfetch.key(*bbox)}", lambda: _arc(WA_DEV, "1=1", [
        "D_Point_ID", "D_Point_Type_CD", "Location_CD", "Assoc_FL", "Position_With_CD", "Update_TD", "Created_TD"], bbox),
        "Ecology device points")
    d = pd.DataFrame([dict(a, lon=x, lat=y) for a, (x, y) in rows if x is not None])
    if len(d):
        d["in_diversions_nhd"] = d.D_Point_ID.isin(set(pd.to_numeric(nhd.D_Point_ID, errors="coerce").dropna()))
        _write(d, "water_devices_WA.csv.gz")
        print("Ecology device points:", len(d), d.D_Point_Type_CD.value_counts().to_dict(), "| also in WaterDiversionsNHD:",
              int(d.in_diversions_nhd.sum()), "of", nhd.D_Point_ID.nunique(), "NHD diversion points")


# ---------------------------------------------------------------- South Carolina
def south_carolina(bbox):
    flds = ["PrmtPrmtNum", "PrmtRefPrmtCatgDescr", "PrmtRefPrmtStatDescr", "SiteName", "SiteCnty", "FeatrLatitude",
            "FeatrLongitude", "PrmtDtlsIntakeUse", "FeatrintakeIntakeName", "FeatrintakeWbSrc", "FeatrintakeBasin",
            "FeatrintakeVolMth", "FeatrintakeIntakeType", "FeatrintakeIntakeStatus", "CalcFlowMeasure", "CalcTypeUse"]
    out = []
    for lyr, kind in ((22, "permit"), (24, "registration")):
        rows = netfetch.last_good(f"sc-des-{lyr}-{netfetch.key(*bbox)}", lambda l=lyr: _arc(
            SC_DES.format(l), "1=1", flds, bbox, page=4000), f"SC DES withdrawals {lyr}")
        out += [dict(a, kind=kind, lon=x, lat=y) for a, (x, y) in rows if x is not None]
    t = pd.DataFrame(out)
    if not len(t):
        return pd.DataFrame(columns=["src", "ref", "lon", "lat", "cfs", "use", "stream"])
    # the monthly volume in million gallons a month (DES's permit unit) -> a mean cfs over 30.44 days
    mg = pd.to_numeric(t.FeatrintakeVolMth, errors="coerce")
    t["cfs"] = mg * MGD_CFS / 30.44
    use = t.PrmtDtlsIntakeUse.fillna("")
    src_lake = t.FeatrintakeWbSrc.fillna("").str.contains(SC_NOT_SOURCE)
    t["counted"] = use.isin(SC_USE) & ~src_lake & (t.cfs > 0) & (t.cfs <= MAX_CFS)
    t["why"] = np.where(~use.isin(SC_USE), "power (returns the water)", np.where(src_lake, "intake on a lake or canal",
               np.where(~(t.cfs > 0), "no volume stated", "")))
    _write(t, "water_rights_SC_raw.csv.gz")
    c = t[t.counted]
    return pd.DataFrame(dict(src="SCDES", ref=c.PrmtPrmtNum.astype(str) + "#" + c.FeatrintakeIntakeName.fillna("").astype(str),
                             lon=c.lon, lat=c.lat, cfs=c.cfs.astype(float), use=use[c.index], stream=c.FeatrintakeWbSrc.fillna("")
                             )).reset_index(drop=True)


RIGHTS = (("ID", idaho), ("WA", washington), ("SC", south_carolina))


# ---------------------------------------------------------------- CalWATRS annual reports and right terms
CA_UNIT_AF = {"acre-feet": 1.0, "acre-feet.": 1.0, "af": 1.0, "gallons": 1 / 325851.4, "million gallons": 3.06889}
CA_MONTHS = (("jul", 31), ("aug", 31), ("sep", 30), ("oct", 31))
CA_RATE_CFS = {"cubic feet per second": 1.0, "cfs": 1.0, "gallons per day": 1 / 646316.9, "gallons per minute": 1 / 448.831,
               "acre-feet per year": 1 / 724.0, "million gallons per day": MGD_CFS}


def _in_chunks(ids, n=150):
    ids = sorted({str(i) for i in ids if i and str(i) != "nan"})
    return [ids[k:k + n] for k in range(0, len(ids), n)]


def _ca_query(url, field, ids, fields, extra=""):
    out = []
    for ch in _in_chunks(ids):
        where = f"{field} IN ({','.join(repr(i) for i in ch)})" + extra
        rows = netfetch.last_good(f"ca-{netfetch.key(url, where)}", lambda w=where: _arc_attr(url, w, fields),
                                  "CalWATRS reports")
        out += rows
    return out


def _arc_attr(url, where, fields, page=1000):
    """Attribute rows (no geometry) of an ArcGIS table query, paged."""
    out, off = [], 0
    while True:
        p = dict(where=where, outFields=",".join(fields), returnGeometry="false", f="json", resultOffset=off,
                 resultRecordCount=page)
        # (POST: a list of ids makes a query string some servers refuse as too long, HTTP 404)
        js = netfetch.fetch("POST", url, headers=netfetch.UA, timeout=180, data=p,
                            ok=lambda r: r.ok and "error" not in r.json()).json()
        f = js.get("features") or []
        out += [x["attributes"] for x in f]
        if not js.get("exceededTransferLimit") and len(f) < page:
            return out
        off += len(f)


def after(t, area4326=None):
    """diversions.fetch's last step: the CalWATRS points get `summer_cfs` from the rights' annual reports; the reports
    and the rights' own terms are kept whole (calwatrs_reports.csv.gz, calwatrs_rights.csv.gz). Other rows unchanged."""
    if not len(t) or "right" not in t.columns or not (t.src == "CalWATRS").any():
        return t
    ids = [i for i in t.right[t.src == "CalWATRS"].dropna().unique() if str(i).strip()]
    if not ids:                       # (2026-12-24: the id column wasn't read, and four maps got tables with no rows)
        print("NOTE: CalWATRS rights carry no application number: their annual reports are not read; earlier tables stay")
        return t.assign(summer_cfs=np.nan)
    mon = [f"wr_{m}diversionvolume__c" for m, _ in CA_MONTHS]
    use = [f"wr_{m}usevolume__c" for m, _ in CA_MONTHS]
    fl = ["wr_waterrightid__c", "wr_year__c", "wr_annualreportingtype__c", "wr_monthlydiversionunit__c",
          "wr_monthlydataunit__c", "wr_max_flow_rate__c", "wr_monthlyflowrateunit__c", "wr_numberofpod__c",
          "wr_annualdiversionvolumeunit__c", "wr_annualusevolumetotal__c", "wr_annualusevolumetotalunit__c"] + mon + use + [
          f"wr_{m}diversionvolume__c" for m in ("jan", "feb", "mar", "apr", "may", "jun", "nov", "dec")]
    try:
        rep = pd.DataFrame(_ca_query(CA_AR, "wr_waterrightid__c", ids, fl, " AND wr_year__c >= 2017"))
        rts = pd.DataFrame(_ca_query(CA_PWR, "water_right_id", ids, [
            "water_right_id", "water_right_status", "wr_county__c", "wr_source__c", "wr_tributaryto__c",
            "wr_waterrighttype__c", "wr_subtype__c", "wr_prioritydate__c", "wr_facevalue__c", "wr_facevalueunit__c",
            "wr_authorizeduses__c", "wr_maxdirectiondiversion__c", "wr_unitfordiversion__c", "wr_maxdiversiontostorage__c",
            "wr_diversionstorunit__c", "wr_maxtakenfromsource__c", "wr_diversionvolunit__c", "wr_maxflowrate__c",
            "wr_flowrateunit__c", "wr_instreamflowcheck__c", "data_management_status"]))
    except RuntimeError as e:
        print(f"CalWATRS reports: none ({str(e)[:100]})")
        return t.assign(summer_cfs=np.nan)
    try:
        _dam_tables(ids)
    except RuntimeError as e:
        print(f"demand datasets: none ({str(e)[:100]})")
    _write(rep, "calwatrs_reports.csv.gz")                        # (the primary owner is not asked for)
    _write(rts, "calwatrs_rights.csv.gz")
    if not len(rep):
        return t.assign(summer_cfs=np.nan)
    unit = rep.wr_monthlydiversionunit__c.fillna("Acre-feet").str.strip().str.lower().map(CA_UNIT_AF).fillna(1.0)
    cf = 0.0
    tot, days = 0.0, 0
    for m, d in CA_MONTHS:
        v = pd.to_numeric(rep[f"wr_{m}diversionvolume__c"], errors="coerce")
        tot = tot + v.fillna(0)
        days += d
    rep["summer_cfs"] = tot * unit / (days * AF_CFS_DAY)
    rep.loc[tot.eq(0) & rep[mon].isna().all(axis=1), "summer_cfs"] = np.nan
    per = rep.dropna(subset=["summer_cfs"]).groupby("wr_waterrightid__c").summer_cfs.median()
    print(f"CalWATRS annual reports: {len(rep)} reports for {rep.wr_waterrightid__c.nunique()} of {len(ids)} rights, "
          f"{len(per)} with reported July-October diversions")
    return t.assign(summer_cfs=t.right.map(per))


# the Water Boards' published download files (publish.data.ca.gov; its robots.txt closes /api/ only, the files are
# under /dataset/.../download/): CalWATRS' geospatial table and the cleaned demand datasets. A file is read once a
# month, cut to the columns below (no owner's name is kept: the file itself is deleted) into data/raw/_national/.
CA_DL = "https://publish.data.ca.gov/dataset"
CA_GEO = f"{CA_DL}/21d7fd1d-9f9b-4ab5-81cb-a88a767deb84/resource/1cc571c2-f761-4101-931e-c570578c5a21/download/calwatrs-geospatial.zip"
CA_GEO_COLS = ("GR_OBJECT_ID", "GR_FEATURE_TYPE", "GR_STATUS", "GR_APPLICATION_NUMBER", "GR_WATERCOURSE_NAME",
               "WR_APP_CLAIM_STATUS", "WR_APP_CLAIM_BENEFICIALPURPOSESOFUSE", "POLY_LATITUDE", "POLY_LONGITUDE",
               "POLY_MAXFLOWRATE", "POLY_MAXFLOWRATEUNIT", "POLY_SOURCE")
_DAM = f"{CA_DL}/65296e4a-2417-466b-af8c-577f1936ba75/resource"
# name: (download file, its right-id column, the columns kept)
CA_DAM = {
    "dam_rights": (f"{_DAM}/e8235902-adc3-48ce-ab96-fcf230a09208/download/ewrims_flat_file.csv", "APPLICATION_NUMBER", (
        "APPLICATION_NUMBER", "POD_ID", "LATITUDE", "LONGITUDE", "SOURCE_NAME", "WATER_RIGHT_TYPE", "WATER_RIGHT_STATUS",
        "MAX_DD_APPL", "MAX_DD_UNITS", "MAX_DD_ANN", "MAX_STORAGE", "DIRECT_DIVERSION_RATE", "POD_TYPE", "PRIORITY_DATE",
        "FACE_VALUE_AMOUNT", "FACE_VALUE_UNITS", "WATERSHED", "TRIB_DESC")),
    "dam_pods": (f"{_DAM}/0cf80c6f-3675-43be-b555-8d80ea469d69/download/ewrims_flat_file_pod.csv", "APPL_ID", (
        "APPL_ID", "POD_ID", "POD_STATUS", "POD_TYPE", "LATITUDE", "LONGITUDE", "SOURCE_NAME", "TRIB_DESC", "WATERSHED",
        "HUC_12_NUMBER", "WATER_RIGHT_STATUS")),
    "dam_seasons": (f"{_DAM}/fcf8b0d1-8775-4dfb-8a43-7a25f625c4e6/download/ewrims_flat_file_use_season-.csv",
                    "APPLICATION_NUMBER", (
        "APPLICATION_NUMBER", "USE_STATUS", "USE_CODE", "DIRECT_SEASON_START_MONTH_1", "DIRECT_DIV_SEASON_END_MONTH_1",
        "DIRECT_SEASON_START_MONTH_2", "DIRECT_DIV_SEASON_END_MONTH_2", "STORAGE_SEASON_START_MONTH_1",
        "STORAGE_SEASON_END_MONTH_1")),
    "dam_use": (f"{_DAM}/e0e46a85-3d46-4c15-ae3e-9cf873a49bb4/download/water_use_report.csv", "APPL_ID", (
        "APPL_ID", "YEAR", "MONTH", "AMOUNT", "DIVERSION_TYPE")),
}


def _published(name, url, cols):
    """The path of `name`'s stripped copy (only `cols`, gzip CSV) of a published file, fetched again after 30 days;
    the earlier copy stays when the download fails."""
    d = os.path.join(SHARED, "..", "..", "_national", "ca_water_rights")
    os.makedirs(d, exist_ok=True)
    out = f"{d}/{name}.csv.gz"
    if os.path.exists(out) and os.environ.get("REFRESH") != "1" and time.time() - os.path.getmtime(out) < 30 * 86400:
        return out

    def one():
        raw = f"{out}.download"
        try:
            netfetch.urlretrieve(url, raw)
            comp = "zip" if url.endswith(".zip") else None
            with pd.read_csv(raw, usecols=lambda c: c in cols, dtype=str, chunksize=200000, compression=comp,
                             encoding_errors="replace") as chunks:
                first = True
                for c in chunks:
                    c.to_csv(f"{out}.tmp", index=False, header=first, mode="w" if first else "a", compression="gzip")
                    first = False
            os.replace(f"{out}.tmp", out)
        finally:
            if os.path.exists(raw):
                os.remove(raw)                                     # (the file as published names owners)
    try:
        netfetch.keep_old(out, one, f"California water rights file {name}")
    except OSError as e:
        raise netfetch.FetchError(str(e)[:150])
    if not os.path.exists(out):
        raise netfetch.FetchError(f"{name}: no copy")
    return out


def _rows(path, keep):
    """The rows of a stripped copy that keep(chunk) selects."""
    with pd.read_csv(path, dtype=str, chunksize=200000) as chunks:
        parts = [c[keep(c)] for c in chunks]
    return pd.concat(parts, ignore_index=True)


def calwatrs_points(bbox):
    """diversions._california's rows: the active points of diversion of active rights in the box, from CalWATRS'
    published geospatial file."""
    w, s, e, n = bbox

    def keep(c):
        x, y = pd.to_numeric(c.POLY_LONGITUDE, errors="coerce"), pd.to_numeric(c.POLY_LATITUDE, errors="coerce")
        return (c.GR_FEATURE_TYPE.eq("Point of Diversion") & c.GR_STATUS.eq("Active") & c.WR_APP_CLAIM_STATUS.eq("Active")
                & x.between(w, e) & y.between(s, n))
    return _rows(_published("geospatial", CA_GEO, CA_GEO_COLS), keep).fillna("").to_dict("records")


def _dam_tables(ids):
    """The demand datasets' rows of these rights, one table each (calwatrs_dam_<name>.csv.gz); monthly use from 2017."""
    ids = {str(i) for i in ids if i and str(i) != "nan"}
    for name, (url, key, cols) in CA_DAM.items():
        def keep(c, key=key, name=name):
            k = c[key].isin(ids)
            if name == "dam_use":
                k &= pd.to_numeric(c.YEAR, errors="coerce") >= 2017
            return k
        t = _rows(_published(name, url, cols), keep)
        _write(t, f"calwatrs_{name}.csv.gz")
        print(f"demand datasets {name}: {len(t)} rows")


# ---------------------------------------------------------------- DRBC dockets and SRBC mitigation projects (stored)
def commission_tables(area4326):
    """DRBC's approved dockets and SRBC's consumptive-use mitigation projects inside the area, kept raw (no
    applicant names): drbc_dockets.csv.gz, srbc_mitigation.csv.gz. Returns the two tables."""
    out = {}
    w, s, e, n = area4326.bounds
    bbox = (w, s, e, n)
    if {"PA", "NJ", "NY", "DE"} & set(AREA_STATES):
        flds = ["ProjID", "DocketNo", "SystemName", "RenewalTyp", "Municipali", "County", "State", "GWPA", "SPW",
                "NJCritWat", "ProjClass", "ProjType", "WaterSup", "ApprType_A", "ProjStatus", "ProjApprDa", "ProjExpire",
                "ProjExpDat", "AACat", "DocPath", "pdfName", "decLat", "decLon", "Last_Updat"]      # (no Applicant)
        try:
            rows = netfetch.last_good(f"drbc-dockets-{netfetch.key(*bbox)}", lambda: _arc_pts(DRBC, flds, bbox, "decLon", "decLat"),
                                      "DRBC dockets")
            d = pd.DataFrame(rows)
            if len(d):
                d = d[shapely.contains(area4326, shapely.points(d.decLon.to_numpy(float), d.decLat.to_numpy(float)))]
            _write(d, "drbc_dockets.csv.gz")
            out["drbc"] = d
            print("DRBC dockets inside the area:", len(d), "| surface-water withdrawals (SWWD):",
                  int(d.ProjType.fillna("").str.contains("SWWD").sum()) if len(d) else 0)
        except RuntimeError as e:
            print(f"DRBC dockets: none ({str(e)[:100]})")
    if "PA" in AREA_STATES or "NY" in AREA_STATES or "MD" in AREA_STATES:
        flds = ["NAME", "TYPE", "STORVOL", "RELEASE", "APP_AMT", "DOCKET", "LINK", "CU_SOURCE", "TRIG_GAGE", "SUBBASIN",
                "GAGE_TYPE", "TRACKING", "REVIEW"] + [f"{m}_TRIG" for m in (
                "JAN FEB MAR APR MAY JUN115 JUN1530 JUL AUG SEP115 SEP1530 OCT NOV DEC".split())]
        try:
            rows = netfetch.last_good("srbc-mitigation", lambda: _arc_pts(SRBC_MIT, flds, None, None, None, page=1500),
                                      "SRBC mitigation projects")
            d = pd.DataFrame(rows)
            if len(d):
                d = d[shapely.contains(area4326, shapely.points(d.lon.to_numpy(float), d.lat.to_numpy(float)))]
            _write(d, "srbc_mitigation.csv.gz")
            out["srbc"] = d
            print("SRBC mitigation projects inside the area:", len(d))
        except RuntimeError as e:
            print(f"SRBC mitigation: none ({str(e)[:100]})")
    return out


def _arc_pts(url, flds, bbox, xcol, ycol, page=2000):
    """Rows (attributes + lon, lat from the geometry unless the attributes hold them) of an ArcGIS layer."""
    from diversions import _arcgis
    got = _arcgis(url.replace("/query", "") + "/query", "1=1", flds, bbox, page)
    rows = []
    for a, (x, y) in got:
        r = dict(a)
        r.setdefault("lon", x)
        r.setdefault("lat", y)
        if xcol and r.get(xcol) is not None:
            r["lon"], r["lat"] = r[xcol], r[ycol]
        if r["lon"] is not None:
            rows.append(r)
    return rows


# ---------------------------------------------------------------- Reclamation RISE (stations and releases)
RISE_PARAMS = {"Streamflow": "q", "Release": "q", "Lake/Reservoir Storage": "af", "Lake/Reservoir Inflow (computed)": "in",
               "Calculated Unregulated Flow": "unreg", "Lake/Reservoir Elevation": "ft"}


def _rise(path, **p):
    time.sleep(PACE_S)                                       # (one request at a time, and not fast)
    return netfetch.fetch("GET", f"{RISE}{path}", headers=netfetch.UA, timeout=120, params=p or None,
                          ok=lambda r: r.ok and r.headers.get("content-type", "").startswith("application/")).json()


def _rise_locations():
    """Every RISE location (839, 9 pages of 100): [{id, name, type, lon, lat}] (point locations)."""
    def get():
        out, page = [], 1
        while True:
            js = _rise("/rise/api/location", itemsPerPage=100, page=page)
            for d in js["data"]:
                a = d["attributes"]
                c = a.get("locationCoordinates") or {}
                if c.get("type") == "Point":
                    out.append(dict(id=a["_id"], name=a["locationName"], type=a.get("locationTypeName") or "",
                                    lon=c["coordinates"][0], lat=c["coordinates"][1]))
            if not (js.get("links") or {}).get("next"):
                return out
            page += 1
    return netfetch.last_good("rise-locations", get, "Reclamation RISE locations")


def _rise_items(loc):
    """The daily series of one RISE location worth keeping: [{item, param, unit, begin, end}]."""
    def get():
        out = []
        L = _rise(f"/rise/api/location/{loc}")["data"]
        for rec in L["relationships"]["catalogRecords"]["data"]:
            for it in _rise(rec["id"])["data"]["relationships"]["catalogItems"]["data"]:
                a = _rise(it["id"])["data"]["attributes"]
                if a.get("parameterName") in RISE_PARAMS and a.get("parameterTimestep") == "daily":
                    out.append(dict(item=a["_id"], param=a["parameterName"], unit=a.get("parameterUnit"),
                                    begin=(a.get("temporalStartDate") or "")[:10], end=(a.get("temporalEndDate") or "")[:10]))
        return out
    return netfetch.last_good(f"rise-items-{loc}", get, "Reclamation RISE series")


def _rise_daily(item):
    """The daily record of one item since FIRST_YEAR: DataFrame date, value (kept as op_rise/<item>.csv)."""
    d = f"{FLOW}/op_rise"
    os.makedirs(d, exist_ok=True)
    f = f"{d}/{item}.csv"
    if not (os.path.exists(f) and os.environ.get("REFRESH") != "1" and time.time() - os.path.getmtime(f) < CACHE_DAYS * 86400):
        def one():
            js = _rise("/rise/api/result", itemId=item, **{"dateTime[after]": f"{FIRST_YEAR}-01-01"}, itemsPerPage=10000)
            t = pd.DataFrame([(x["attributes"]["dateTime"], x["attributes"]["result"]) for x in js["data"]],
                             columns=["t", "value"])
            t["date"] = pd.to_datetime(t.t.str[:10])
            t = t[t.value.notna()].groupby("date", as_index=False).value.mean()
            t.to_csv(f + ".tmp", index=False)
            os.replace(f + ".tmp", f)
        try:
            netfetch.keep_old(f, one, "Reclamation RISE series")
        except RuntimeError:
            if not os.path.exists(f):
                return pd.DataFrame(columns=["date", "value"])
    return pd.read_csv(f, parse_dates=["date"])


def rise_stations(area4326):
    """Reclamation's stations inside the area with a daily Streamflow/Release series: (rows, daily) in opgauges.records'
    shape (rows: site, source, operator, name, kind, area_km2, comid, live, lat, lon; daily: DataFrames date, cfs with
    .site), and every series kept whole in rise_series.csv.gz (flows in cfs, storage in acre-feet, elevation in ft)."""
    try:
        locs = _rise_locations()
    except RuntimeError:
        return [], []
    inside = shapely.contains(area4326, shapely.points([l["lon"] for l in locs], [l["lat"] for l in locs])) if locs else []
    rows, daily, allser = [], [], []
    for l, k in zip(locs, inside):
        if not k:
            continue
        try:
            its = _rise_items(l["id"])
        except RuntimeError:
            continue
        code = re.search(r"\(([A-Z0-9]{2,6})\)\s*$", l["name"])
        code = code.group(1) if code else str(l["id"])
        for it in its:
            ser = _rise_daily(it["item"])
            if len(ser):
                allser.append(ser.assign(location=l["name"], rise_location=l["id"], item=it["item"], param=it["param"],
                                         unit=it["unit"]))
            if RISE_PARAMS[it["param"]] == "q" and len(ser):
                nm = re.sub(r"\s*\([A-Z0-9]{2,6}\)\s*$", "", l["name"])
                dam = "Lake" in l["type"] or "Reservoir" in l["type"]
                rows.append(dict(site=f"RISE {code}", source="rise", operator="USBR",
                                 name=f"{nm} (release)" if dam else nm, kind="release" if dam else "river", area_km2=np.nan,
                                 comid=np.nan, live=json.dumps({"k": "rise", "i": it["item"]}), lat=l["lat"], lon=l["lon"]))
                daily.append(ser.rename(columns={"value": "cfs"}).assign(site=rows[-1]["site"]))
    if allser:
        _write(pd.concat(allser, ignore_index=True), "rise_series.csv.gz")
    print(f"Reclamation RISE: {len(rows)} flow stations inside the area, {len(allser)} series kept")
    return rows, daily


# ---------------------------------------------------------------- CDEC: the sensors the gauge records do not use
CDEC_SENSORS = {8: ("D", "full natural flow (daily)"), 65: ("M", "full natural flow (monthly)"), 110: ("D", "canal diversion"),
                85: ("D", "total (river) release"), 7: ("E", "scheduled release")}


def cdec_sensors(area4326):
    """Every CDEC station the State Water Board's gauge inventory lists inside the area (any status or kind), asked for
    sensors 8, 65, 110, 85 and 7 since FIRST_YEAR (monthly 65 since 1990): rows with data are kept whole as
    cdec_sensors.csv.gz (station, sensor, type, duration, date, value, units, flag). The gauge records and the flow
    rules do not read them."""
    w, s, e, n = area4326.bounds
    from diversions import _get
    js = netfetch.last_good(f"cagages-all-{netfetch.key(w, s, e, n)}", lambda: _get(CAGAGES, params=dict(
        where="datasource='CDEC'", geometry=f"{w},{s},{e},{n}", geometryType="esriGeometryEnvelope", inSR=4326,
        spatialRel="esriSpatialRelIntersects", outSR=4326, outFields="siteid,sitename,operator,streamtype,gage_status",
        f="json", resultRecordCount=2000)).json()["features"], "California Stream Gages inventory (all CDEC)")
    ids = sorted({f["attributes"]["siteid"].strip().upper() for f in js if f.get("geometry") and shapely.contains(
        area4326, shapely.Point(f["geometry"]["x"], f["geometry"]["y"]))})
    if not ids:
        return pd.DataFrame()
    parts = []
    for sens, (dur, what) in CDEC_SENSORS.items():
        start = "1990-01-01" if dur == "M" else f"{FIRST_YEAR}-01-01"
        for k in range(0, len(ids), 30):
            b = ids[k:k + 30]
            try:
                time.sleep(PACE_S)
                r = netfetch.last_good(f"cdec-s{sens}-{netfetch.key(b)}", lambda b=b, sens=sens, dur=dur, start=start: _get(
                    f"{CDEC}/CSVDataServlet", params=dict(Stations=",".join(b), SensorNums=sens, dur_code=dur, Start=start,
                                                          End=dt.date.today().isoformat())).text, f"CDEC sensor {sens}")
            except RuntimeError:
                continue
            if r.strip():
                parts.append(pd.read_csv(io.StringIO(r), dtype=str))
    if not parts:
        return pd.DataFrame()
    t = pd.concat(parts, ignore_index=True)
    t["value"] = pd.to_numeric(t.VALUE, errors="coerce")
    t = t[t.value.notna() & (t.value > -9000)]
    t = t.rename(columns={"STATION_ID": "station", "SENSOR_NUMBER": "sensor", "SENSOR_TYPE": "type", "DURATION": "duration",
                          "DATE TIME": "date", "UNITS": "units", "DATA_FLAG": "flag"})[
        ["station", "sensor", "type", "duration", "date", "value", "units", "flag"]]
    _write(t, "cdec_sensors.csv.gz")
    print("CDEC sensors kept:", t.groupby(["sensor", "type"]).station.nunique().to_dict(), "| rows", len(t))
    return t


def hydromet_stations(area4326):
    """IDWR's list of Reclamation's Hydromet stations inside the area (code, name), kept as hydromet_stations.csv.gz.
    The list only: the readings are on usbr.gov/pn-bin, which its robots.txt closes."""
    if "ID" not in AREA_STATES:
        return
    bbox = area4326.bounds
    from diversions import _get                        # (this layer refuses paging: one request holds it all)
    rows = netfetch.last_good(f"idwr-hydromet-{netfetch.key(*bbox)}", lambda: _get(IDWR_HYD, params=dict(
        where="1=1", geometry=",".join(f"{v:.5f}" for v in bbox), geometryType="esriGeometryEnvelope", inSR=4326,
        spatialRel="esriSpatialRelIntersects", outSR=4326, outFields="STA_CODE,NAME,ELEV,State,STA_URL",
        returnGeometry="true", f="json")).json()["features"], "IDWR Hydromet stations")
    d = pd.DataFrame([dict(f["attributes"], lon=f["geometry"]["x"], lat=f["geometry"]["y"]) for f in rows
                      if f.get("geometry")])
    if len(d):
        d = d[shapely.contains(area4326, shapely.points(d.lon.to_numpy(float), d.lat.to_numpy(float)))]
    _write(d, "hydromet_stations.csv.gz")
    print("IDWR Hydromet stations inside the area:", len(d))


def store(area4326):
    """02b_download_flow.py's one call: the tables that only get stored (commissions' dockets and mitigation releases,
    IDWR's Hydromet station list, CDEC's other sensors); each fails alone."""
    for f in (commission_tables, hydromet_stations, cdec_sensors if "CA" in AREA_STATES else None):
        if f is None:
            continue
        try:
            f(area4326)
        except RuntimeError as e:
            print(f"{f.__name__}: none ({str(e)[:100]})")
