"""Flood, drought and climate-projection datasets read and stored (2026-12-10, the agency-data inventory's gap #12).

Stored along the reaches, not scored: no flow rule, score or map layer reads them. One generic reader driven by a data
table, scripts/stored_sets.csv (row, state, slug, name, by, url, format, id_field, group_by, net_url, size_bytes, status,
blocker, terms). Two formats:

  zip_csv_comid   a zip of CSV files, one row per NHDPlus COMID x (group_by) x ensemble member, read for the area's COMIDs
                  only. The dataset's own river network (net_url, a small zip) is read first: when it shares no COMID with
                  the area's NHDPlus lines nothing else is downloaded. Then the data zip is downloaded once (one request,
                  to a scratch file that is deleted afterwards), each CSV streamed in chunks, filtered to the area's
                  COMIDs and summarised over the ensemble members per COMID x group x CSV file (the file name = the
                  method): n, and the median, 10th and 90th percentile of every numeric column. Written to
                  <area>/_shared/flood/<slug>.csv.gz (comid, method, <group>, n_models, <col>_p50/_p10/_p90 ...). The
                  members' own rows are not kept (100 members x 7 methods x 3 periods x every reach is several GB).
  catalogue       not read here: the table's status and blocker say why (duplicate of another row, an ArcGIS layer for
                  the arcgis family, behind a Turnstile or robots.txt, outside every map, too big for the Mac).

Every run writes <area>/_shared/flood/catalogue.csv with the table's rows for the area's states, their status, and for
the read ones the counts. A table already stored is not fetched again (REFRESH=1 forces it). Nothing here runs without
the network except from the stored copy; a failed download leaves the earlier table (netfetch.keep_old).

  python3 storedsets.py <area> --v2 nhdplus_v2.gpkg --states PA,NJ --out dir [--rows 3214]
runs it standalone (tests); 02b_download_flow.py calls records() for the area being built.
"""
import os, csv, sys, io, time, zipfile, argparse, datetime as dt
import numpy as np, pandas as pd, geopandas as gpd
import netfetch

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "stored_sets.csv")
CHUNK = 1_000_000          # CSV rows read at a time
CRAWL_S = 10               # s between two requests to a host whose robots.txt has a Crawl-delay (Zenodo: 10)
CAT_COLS = ["row", "slug", "state", "name", "format", "status", "n_comids", "n_rows", "n_files", "size_bytes", "asof",
            "blocker", "terms"]


def table():
    with open(TABLE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(ln for ln in f if not ln.startswith("#")))


def rows_for(states, rows=None):
    want = {str(r) for r in rows} if rows else None
    return [r for r in table() if set(r["state"].split("|")) & set(states) and (want is None or r["row"] in want)]


def _download(url, path):
    """One streamed GET of the published file into `path` (written whole or not at all)."""
    tmp = path + ".part"
    r = netfetch.get(url, headers=netfetch.UA, timeout=120, stream=True)
    if not r.ok:
        raise netfetch.FetchError(f"HTTP {r.status_code} from {url[:80]}")
    with open(tmp, "wb") as f:
        for b in r.iter_content(1 << 22):
            f.write(b)
    os.replace(tmp, path)


def network_comids(net_url, cache):
    """The COMIDs (the dataset's own LinkID/COMID field) of the dataset's river-network zip: a small download, kept."""
    os.makedirs(cache, exist_ok=True)
    p = os.path.join(cache, os.path.basename(net_url.split("?")[0]))
    if not os.path.exists(p):
        netfetch.keep_old(p, lambda: _download(net_url, p), "dataset river network")
    with zipfile.ZipFile(p) as z:
        shp = next(n for n in z.namelist() if n.endswith(".dbf"))
        with z.open(shp) as f:
            import tempfile
            with tempfile.TemporaryDirectory() as d:
                q = os.path.join(d, "n.dbf")
                open(q, "wb").write(f.read())
                df = pd.DataFrame(gpd.read_file(q, ignore_geometry=True))
    col = next((c for c in df.columns if c.lower() in ("linkid", "comid")), None)
    if col is None:
        raise RuntimeError(f"no LinkID/COMID column in the network ({list(df.columns)[:8]})")
    return set(pd.to_numeric(df[col], errors="coerce").dropna().astype("int64"))


def summarise(chunks, id_field, group_by):
    """Rows (already filtered to the area's COMIDs) -> per COMID x group: n members, p50/p10/p90 of each numeric column."""
    df = pd.concat(chunks, ignore_index=True)
    keys = [id_field] + ([group_by] if group_by else [])
    num = [c for c in df.columns if c not in keys and c != "model" and pd.api.types.is_numeric_dtype(df[c])]
    g = df.groupby(keys)
    out = g[num].median().add_suffix("_p50")
    out = out.join(g[num].quantile(0.1).add_suffix("_p10")).join(g[num].quantile(0.9).add_suffix("_p90"))
    out.insert(0, "n_models", g.size())
    out = out.reset_index().rename(columns={id_field: "comid"})
    return out.round(5)


def read_zip_csv(r, comids, out_dir, scratch):
    """One zip_csv_comid row: returns (status, n_comids, n_rows, n_files)."""
    out = os.path.join(out_dir, r["slug"] + ".csv.gz")
    if os.path.exists(out) and os.environ.get("REFRESH") != "1":
        d = pd.read_csv(out, usecols=["comid", "n_models"])
        return "read (stored)", d.comid.nunique(), int(d.n_models.sum()), pd.read_csv(out, usecols=["method"]).method.nunique()
    net = network_comids(r["net_url"], os.path.join(scratch, "net"))
    mine = comids & net
    if not mine:
        return "outside (no COMID of the area is in the dataset's river network)", 0, 0, 0
    time.sleep(CRAWL_S)
    z_path = os.path.join(scratch, os.path.basename(r["url"].split("?")[0]))
    print(f"{r['slug']}: {len(mine)} of the area's COMIDs are in the dataset; downloading {int(r['size_bytes']) / 1e9:.1f} GB once")
    netfetch.keep_old(z_path, lambda: _download(r["url"], z_path), r["name"][:60])
    parts, n_rows, n_files = [], 0, 0
    try:
        with zipfile.ZipFile(z_path) as z:
            for m in z.infolist():
                if not m.filename.endswith(".csv"):
                    continue
                kept = []
                with z.open(m) as f:
                    for ch in pd.read_csv(f, chunksize=CHUNK):
                        kept.append(ch[ch[r["id_field"]].isin(mine)])
                if not kept:
                    continue
                s = summarise(kept, r["id_field"], r["group_by"])
                s.insert(1, "method", os.path.splitext(os.path.basename(m.filename))[0].split("_")[-1])
                n_rows += sum(len(k) for k in kept)
                n_files += 1
                parts.append(s)
        res = pd.concat(parts, ignore_index=True)
        os.makedirs(out_dir, exist_ok=True)
        res.to_csv(out + ".tmp", index=False, compression="gzip")
        os.replace(out + ".tmp", out)
    finally:
        for p in (z_path, z_path + ".part"):
            if os.path.exists(p):
                os.remove(p)
    return "read", res.comid.nunique(), n_rows, n_files


def read(area, states, comids, out_dir, scratch, rows=None):
    os.makedirs(out_dir, exist_ok=True)
    cat = []
    for r in rows_for(states, rows):
        line = dict(row=r["row"], slug=r["slug"], state=r["state"], name=r["name"][:120], format=r["format"],
                    status=r["status"], n_comids=0, n_rows=0, n_files=0, size_bytes=r["size_bytes"],
                    asof=f"{dt.date.today():%Y-%m-%d}", blocker=r["blocker"], terms=r["terms"][:200])
        if r["format"] == "zip_csv_comid":
            try:
                line["status"], line["n_comids"], line["n_rows"], line["n_files"] = read_zip_csv(r, comids, out_dir, scratch)
            except (RuntimeError, OSError) as e:        # netfetch.FetchError / NetworkDown with no earlier copy
                line["status"] = f"failed: {str(e)[:120]}"
                print(f"stored set {r['slug']}: none ({line['status']})")
        cat.append(line)
    cat = pd.DataFrame(cat, columns=CAT_COLS)
    cat.to_csv(os.path.join(out_dir, "catalogue.csv"), index=False)
    print(f"stored flood sets ({area}): " + ", ".join(f"{r.row} {r.status}" for r in cat.itertuples()))
    return cat


def records():
    """02b_download_flow.py: the table's rows for this area's states (config's AREA, AREA_STATES, SHARED), read for the
    COMIDs of the NHDPlus V2 lines 02b has just made."""
    from config import AREA, AREA_STATES, SHARED
    p = f"{SHARED}/flow/nhdplus_v2.gpkg"
    comids = set(pd.DataFrame(gpd.read_file(p, columns=["comid"], ignore_geometry=True)).comid.astype("int64")) \
        if os.path.exists(p) else set()
    return read(AREA, AREA_STATES, comids, f"{SHARED}/flood", f"{SHARED}/flood/_dl")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("area")
    ap.add_argument("--v2", required=True)
    ap.add_argument("--states", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rows", default="")
    a = ap.parse_args()
    cm = set(pd.DataFrame(gpd.read_file(a.v2, columns=["comid"], ignore_geometry=True)).comid.astype("int64"))
    read(a.area, a.states.split(","), cm, a.out, os.path.join(a.out, "_dl"), a.rows.split(",") if a.rows else None)
