"""Flow records published as files, not as map services (2026-12-15, the agency-data inventory's gap #12): the rows the
ArcGIS layer reader (arcgislayers.py) can't take. Read whole, stored beside the layers, joined to the streams; no score
or map change.

  BPA modified and no-regulation flows (rows 48: Bonneville Power Administration, "historical streamflow data")
      2020 level modified flows, monthly, one workbook per control point and data type (monthly zip, 6 MB), and the
      daily no-regulation-no-irrigation (NRNI) flows of 2010 level, 1928-2008 (one CSV, 27 MB), with the control-point
      list (lat, lon, USGS gauge). For maps in the Columbia basin's states: the control points inside the outline ->
      bpa_control_points.gpkg (+ _reaches.csv), bpa_monthly_flows.csv.gz (point, type, water_year, month, cfs) and
      bpa_nrni_daily.csv.gz (date, one column per point). The daily modified-flow zip (258 MB) is not fetched.

  records(area_key, outline4326, states, shared, v2)   called by arcgislayers.records
"""
import io, os, re, zipfile, datetime as dt
import xml.etree.ElementTree as ET
import pandas as pd, geopandas as gpd, shapely
import netfetch

BPA = "https://www.bpa.gov/-/media/Aep/power/historical-streamflow-reports/"
BPA_LIST = "historic-streamflow-control-point-list-rmjoc-sep-14.xlsx"
BPA_MONTHLY = "historic-streamflow-all-monthly-data.zip"
BPA_NRNI = "historic-streamflow-nrni-flows-1929-2008-corrected-04-2017.csv"
BPA_STATES = ("OR", "WA", "ID", "WY", "MT")
NS = {"m": "http:" "//schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http:" "//schemas.openxmlformats.org/officeDocument/2006/relationships"}
MONTHS = ("Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep")


def xlsx(data):
    """{sheet name: [rows of cell values]} of an .xlsx file's bytes (the venv has no openpyxl)."""
    z = zipfile.ZipFile(io.BytesIO(data))
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        ss = ["".join(t.text or "" for t in si.iter("{%s}t" % NS["m"]))
              for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS)]
    target = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    out = {}
    for s in ET.fromstring(z.read("xl/workbook.xml")).find("m:sheets", NS):
        t = target[s.get("{%s}id" % NS["r"])]
        rows = []
        for row in ET.fromstring(z.read(t.lstrip("/") if t.startswith("/") else "xl/" + t)).iter("{%s}row" % NS["m"]):
            cells = {}
            for c in row.findall("m:c", NS):
                col = 0
                for ch in re.match(r"[A-Z]+", c.get("r")).group():
                    col = col * 26 + ord(ch) - 64
                v, kind = c.find("m:v", NS), c.get("t")
                if kind == "inlineStr":
                    cells[col - 1] = "".join(x.text or "" for x in c.iter("{%s}t" % NS["m"]))
                elif v is not None:
                    cells[col - 1] = ss[int(v.text)] if kind == "s" else v.text if kind in ("str", "b", "e") else float(v.text)
            rows.append([cells.get(i) for i in range(max(cells) + 1)] if cells else [])
        out[s.get("name")] = rows
    return out


def _file(url, path):
    """The file at url, kept at path (an earlier copy stays when the download fails; netfetch.keep_old)."""
    def get():
        r = netfetch.fetch("GET", url, headers=netfetch.UA, timeout=600)
        with open(path + ".tmp", "wb") as f:
            f.write(r.content)
        os.replace(path + ".tmp", path)
    if not os.path.exists(path):
        netfetch.keep_old(path, get, os.path.basename(path))
    with open(path, "rb") as f:
        return f.read()


def bpa(outline, out, raw, v2):
    from arcgislayers import join
    rows = next(iter(xlsx(_file(BPA + BPA_LIST, f"{raw}/{BPA_LIST}")).values()))
    head = next(i for i, r in enumerate(rows) if r and r[0] == "Modified Flows ID")
    pts = []
    for r in rows[head + 1:]:
        r = r + [None] * (12 - len(r))
        if isinstance(r[3], float) and isinstance(r[4], float):
            pts.append(dict(point=str(r[0]).strip(), name=r[1], basin=r[2], lat=r[3], lon=r[4],
                            usgs_gauge=str(int(r[5])) if isinstance(r[5], float) else r[5], basin_area_sqmi=r[6]))
    t = pd.DataFrame(pts, columns=None if pts else ["point", "lon", "lat"])
    t = t[shapely.contains(outline, shapely.points(t.lon.to_numpy(float), t.lat.to_numpy(float)))].reset_index(drop=True)
    if not len(t):
        return 0, "no control point inside the outline"
    g = gpd.GeoDataFrame(t, geometry=gpd.points_from_xy(t.lon, t.lat), crs=4326)
    g.insert(0, "arc_id", range(len(g)))
    g.to_file(f"{out}/bpa_control_points.gpkg", driver="GPKG")
    if v2 is not None:
        join(g, v2).to_csv(f"{out}/bpa_control_points_reaches.csv", index=False)
    want = set(t.point)
    z = zipfile.ZipFile(io.BytesIO(_file(BPA + BPA_MONTHLY, f"{raw}/{BPA_MONTHLY}")))
    monthly = []
    for name in z.namelist():
        m = re.match(r"monthly/monthly_(\w+)/(\w+?)(\d[A-Z]+)_monthly\.xlsx$", name)
        if not m or m.group(2) not in want:
            continue
        for row in next(iter(xlsx(z.read(name)).values())):
            if row and isinstance(row[0], float) and 1900 < row[0] < 2100:
                monthly += [(m.group(2), m.group(3), int(row[0]), mon, v)
                            for mon, v in zip(MONTHS, row[1:13]) if isinstance(v, float)]
    pd.DataFrame(monthly, columns=["point", "type", "water_year", "month", "cfs"]).to_csv(
        f"{out}/bpa_monthly_flows.csv.gz", index=False)
    d = pd.read_csv(io.BytesIO(_file(BPA + BPA_NRNI, f"{raw}/{BPA_NRNI}")), header=None, low_memory=False)
    ids = d.iloc[0].astype(str)
    cols = {i: c for i, c in ids.items() if i > 1 and re.sub(r"\d[A-Z]+$|_Q[DMN]$", "", c) in want}
    body = d[pd.to_numeric(d[0], errors="coerce").notna()]
    daily = body[[1, *cols]].rename(columns={1: "date", **cols})
    daily.to_csv(f"{out}/bpa_nrni_daily.csv.gz", index=False)
    return len(t), (f"{len(t)} control points ({', '.join(t.point)}), {len(monthly)} point-months, "
                    f"{len(daily)} days x {len(cols)} NRNI columns")


def records(area, outline, states, shared, v2=None):
    out, raw = f"{shared}/layers", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                                "data", "raw", "_national", "flowfiles")
    os.makedirs(out, exist_ok=True)
    os.makedirs(raw, exist_ok=True)
    log = {}
    jobs = []
    if any(s in BPA_STATES for s in states):
        jobs.append(("bpa", lambda: bpa(outline, out, raw, v2)))
    for name, job in jobs:
        try:
            log[name] = job()
        except Exception as e:          # noqa: BLE001 (no copy to fall back on, or a file changed its layout)
            log[name] = (0, f"failed: {str(e)[:150]}")
        print(f"flow files ({area}) {name}: {log[name][1]}")
    return log
