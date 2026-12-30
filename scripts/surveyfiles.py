"""Every other agency fish survey the inventory lists, read from one table of sources (the user, 2026-12-10: "everything
means every thing, every source"; docs/data-coverage-playbook.md "No skips"): data/survey_sources.json describes each
machine-readable source (an ArcGIS layer, a CSV or zipped CSV, a spreadsheet, a Socrata or JSON endpoint) and
data/survey_pdf/*.csv holds the species tables read out of PDF and web reports. All species are returned and stored
(troutdata.fish()); the maps show what troutspecies.SHOWN names.

A source's spec: key, agency, title, url, licence; type "arcgis" | "csv" | "zip_csv" | "xlsx" | "socrata" |
"json_api"; layer_url/where or file_url/member/sheet/encoding; how a row names its species (species_field, species_codes,
or wide species_columns with zero_means_absent); the columns that make one sample (sample_fields), the date or year, the
water's name, the place (geometry for ArcGIS, else lat_field/lon_field); whether the record is a lake's
(lake_field/lake_value, or all_lake); full_community (every sample records every fish caught: such a sample is also a
trout record, found or none); extent (lon/lat box; a source is read only where it meets the map).
A row without coordinates is not lost where the source says its place another way: llid_field (the Northwest's stream
number holds the stream's mouth); state, with county_field where there is one (its water is looked up by name on the map:
unplaced()). Where more than one row in twenty has no place and no other way, a NOTE says so.
Also: rev (a number: the spec was corrected, its earlier copies aren't read), count_fields (a row counts when any is over
0), water_drop (a pattern taken off the water's name), place_layers (a table's places: ArcGIS layers with the same
join_field; the ones named in lake_layers are lakes; order_field: what a table without object ids is paged by), place ([lon, lat] of a source whose every row is one water's),
expand ({"proj": {code: [lat, lon]}, "year": [first]}: file_url's blanks, one file per value),
site_layer ({url, key}: a file's places, an ArcGIS layer's, joined to its join_field), species_columns_after (a table with
a column a species: those after this one, up to species_columns_before), member (a file inside a zip, a spreadsheet's too),
issuer (a certificate its server leaves out: _trust()).

samples(spec, bounds) -> DataFrame (water, year, species "a, b", lat, lon, lake): one row per sample."""
import datetime as dt, glob, gzip, io, json, os, re, time, zipfile
import userfiles       # the folder of files the user fetched by hand (USER_FETCHED)
import pandas as pd
from config import NATIONAL, ROOT
import netfetch, fishspecies

UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
DAYS = 90
SPECS = f"{ROOT}/data/survey_sources.json"
PDF_DIR = f"{ROOT}/data/survey_pdf"


# Sources Claude's tools may not fetch (a host that refuses Claude's agents by name, 2026-12-15: ScienceBase and others,
# data/survey_sources.json "needs_user"; netfetch's robots check reads this project's own agent, so it would not stop
# them): read only from a file the user saved in ~/fishing-inbox/user-fetched/<state>/<source>/
INBOX = userfiles.ROOT


def user_file(source, ext=None):
    """The newest file the user saved for `source` (with the extension, or one that ends the name), else None."""
    found = [os.path.join(d, f) for d in glob.glob(f"{INBOX}/*/{source}") if os.path.isdir(d)
             for f in os.listdir(d) if not f.startswith(".") and (ext is None or f.lower().endswith(ext))]
    return max(found, key=os.path.getmtime) if found else None


_bases = None


def user_copy(url):
    """The file the user saved from ScienceBase for its address (user-fetched/sciencebase/<item>/, tools/sciencebase/get.py: files.csv there
    gives every file's address and what came of it), else None. www.sciencebase.gov refuses Claude's agents."""
    global _bases
    if _bases is None:
        _bases = {}
        for p in glob.glob(f"{INBOX}/sciencebase/files.csv"):
            t = pd.read_csv(p, dtype=str, keep_default_na=False)
            _bases = {r["url"]: os.path.join(os.path.dirname(p), r["item"], r["file"]) for r in t.to_dict("records") if r["url"]}
    p = _bases.get(url)
    return p if p and os.path.isfile(p) else None


def specs():
    if not os.path.exists(SPECS):
        return []
    with open(SPECS) as f:
        return json.load(f)


RECORD_IS = f"{ROOT}/data/survey_record_is.csv"
NOT_SAID = "its source has not said yet what its records are (data/survey_record_is.csv)"
_is = None


def record_is(key):
    """What a source's or report table's records are, where its samples did not take every fish (data/survey_record_is.csv: key, is,
    who, how, why): is "find" (its people caught, counted or saw the fish there that year: a trout in it is a find of trout), "catch"
    (anglers did) or "no" (a map, a list, a goal, fish passing a dam: why says it in the words of trout_finds_left.csv). A source
    that is not in the table is "no": it is stored, no card reads it, and 11_context.py warns of it (tests/test_finds_kept.py asks for
    its row)."""
    global _is
    if _is is None:
        _is = pd.read_csv(RECORD_IS, dtype=str, keep_default_na=False)
        _is = {r["key"]: r for r in _is.to_dict("records")}
    return _is.get(key) or next((r for k, r in _is.items() if k.endswith("*") and key.startswith(k[:-1])), None) \
        or {"key": key, "is": "no", "who": "", "how": "", "why": NOT_SAID}


def why(kind):
    """Why the records of a kind ("ODFW survey record") are no finds of trout, by the sources and tables of that name; None where
    one of them gives finds, or nothing says: such a record left off the cards has no reason."""
    who = re.sub(r" survey record$", "", str(kind))
    if who == kind:
        return None
    ours = [s for s in specs() if (s.get("agency") or s["key"]) == who]
    if ours and all(s.get("all_lake") for s in ours):
        return "a lake's"
    keys = [s["key"] for s in ours if not s.get("full_community")] or [who.replace(" ", "_")]
    said = [record_is(k) for k in keys]
    return next((r["why"] for r in said if not r["why"].startswith("habitat")), said[0]["why"]) if all(r["is"] == "no" and r["why"] != NOT_SAID for r in said) else None


def _text(v):
    """A cell as text, "" where it is empty: str(nan or "") is "nan", and 3,440 of or_cascades' spread fish records said
    "ODFW survey record 2017, nan" (2026-12-25)."""
    return "" if v is None or (pd.api.types.is_scalar(v) and pd.isna(v)) or str(v).strip().lower() in ("", "nan", "null", "none") \
        else str(v)


def meets(extent, bounds):
    w, s, e, n = extent
    W, S, E, N = bounds
    return not (E < w or W > e or N < s or S > n)


def _cached(key, ext, fetch, what):
    d = f"{NATIONAL}/survey_files"
    os.makedirs(d, exist_ok=True)
    p = f"{d}/{key}.{ext}"
    kept = gzip.compress if ext.endswith(".gz") else bytes
    if os.path.exists(p) and os.environ.get("REFRESH") != "1" and time.time() - os.path.getmtime(p) < DAYS * 86400:
        return p

    def refresh():
        b = kept(fetch())
        with open(p + ".tmp", "wb") as o:
            o.write(b)
        os.replace(p + ".tmp", p)
    netfetch.keep_old(p, refresh, what)
    return p


def _get(url, **kw):
    return netfetch.fetch("GET", url, headers=UA, timeout=(30, 600), tries=3, **kw).content


def _trust(s):
    """What to check a server's certificate with, where the server leaves out the one that signed it (issuer: that one's file in
    data/certs/): the usual roots with it beside them. The chain still has to end at one of the roots (2026-12-29: the New York State
    Museum's; a browser fetches the missing one itself, Python does not)."""
    if not s.get("issuer"):
        return {}
    import certifi
    p = f"{NATIONAL}/survey_files/{s['issuer']}.roots.pem"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(certifi.where()) as a, open(f"{ROOT}/data/certs/{s['issuer']}") as b, open(p + ".tmp", "w") as o:
        o.write(a.read() + "\n" + b.read())
    os.replace(p + ".tmp", p)
    return {"verify": p}


def _name(s):
    """The name a source's copies are kept under."""
    return s["key"] + (f"-r{s['rev']}" if s.get("rev") else "")


def _ask(url, **q):
    """An ArcGIS layer's answer to one query; its own error (sent as a good answer) is a failure, never "nothing there"
    (2026-12-25: three sources whose address held words were kept as empty)."""
    r = netfetch.fetch("POST", f"{url}/query", data=q, headers=UA, timeout=(30, 300)).json()
    if "error" in r:
        raise netfetch.FetchError(f"{url}: {str(r['error'])[:160]}")
    return r


def _arcgis(s, bounds, url=None, also=""):
    """The layer's rows in the map's box (by envelope, ids then features), with lon/lat of each feature's point; bounds
    None: every row, wherever it is."""
    url = (url or s["layer_url"]).rstrip("/")
    if bounds is None:
        key, box = f"{_name(s)}{also}-all", {}
    else:
        W, S, E, N = bounds
        key = f"{_name(s)}{also}-{netfetch.key(round(W, 3), round(S, 3), round(E, 3), round(N, 3))}"
        box = dict(geometry=f"{W},{S},{E},{N}", geometryType="esriGeometryEnvelope", inSR=4326,
                   spatialRel="esriSpatialRelIntersects")

    def paged():
        out, more = [], True
        while more:
            r = _ask(url, where=s.get("where") or "1=1", outFields="*", returnGeometry="false", f="json",
                     orderByFields=s["order_field"], resultOffset=len(out), resultRecordCount=1000)
            out += [f["attributes"] for f in r["features"]]
            more = netfetch.more(r, len(r["features"]), 1000) and bool(r["features"])
        return json.dumps(out).encode()

    def fetch():
        if s.get("order_field") and bounds is None:     # (a table without object ids is paged in the order of this field)
            return paged()
        ids = _ask(url, where=s.get("where") or "1=1", returnIdsOnly="true", f="json", **box).get("objectIds") or []
        out = []
        for i in range(0, len(ids), 200):
            # (a table has no shapes to write as GeoJSON on some servers: Esri's own JSON holds the same rows)
            form = "json" if bounds is None else "geojson"
            r = _ask(url, objectIds=",".join(map(str, ids[i:i + 200])), outFields="*", outSR=4326, f=form)
            if len(r.get("features", [])) < len(ids[i:i + 200]):
                raise netfetch.FetchError(f"{url}: {len(r.get('features', []))} of {len(ids[i:i + 200])} rows asked for by id")
            if form == "json":
                out += [f["attributes"] for f in r["features"]]
                continue
            for ft in r.get("features", []):
                p = dict(ft.get("properties") or {})
                g = ft.get("geometry") or {}
                c = g.get("coordinates")
                while isinstance(c, list) and c and isinstance(c[0], list):
                    c = c[len(c) // 2]
                if isinstance(c, list) and len(c) >= 2:
                    p["_lon"], p["_lat"] = c[0], c[1]
                out.append(p)
        return json.dumps(out).encode()
    p = _cached(key, "json", fetch, f"survey source {s['key']}")
    with open(p) as f:
        return pd.DataFrame(json.load(f))


def _read_file(s, spec, key):
    """A CSV, zipped CSV, spreadsheet, shapefile or file geodatabase of a spec (the main file, or its site_table)."""
    t = spec["type"] if "type" in spec else "csv"
    url = spec["file_url"]
    ext = {"csv": "csv", "zip_csv": "zip", "xlsx": "xlsx", "shapefile": "zip", "zip_gdb": "zip"}[t]
    p = spec["_local"] if spec.get("_local") else _cached(key, ext, lambda: _get(url, **_trust(spec)), f"survey source {key}")
    enc = spec.get("encoding") or "utf-8"
    top = int(spec.get("title_rows") or 0)                          # (the lines before the header)
    skip = [*range(top), *range(top + 1, top + 1 + int(spec.get("skip_rows") or 0))]         # (and those after it that aren't data)
    if t == "csv":
        return pd.read_csv(p, encoding=enc, low_memory=False, skiprows=skip)
    if t == "xlsx":
        import xlsxtable
        if spec.get("member"):              # a spreadsheet inside a zip file
            with zipfile.ZipFile(p) as z:
                p = z.read(next(n for n in z.namelist() if n.endswith(spec["member"])))
        return xlsxtable.table(p, spec.get("sheet") or 0, skip)     # the venv has no openpyxl for pandas' read_excel
    if t in ("shapefile", "zip_gdb"):
        import geopandas as gpd
        g = gpd.read_file(f"zip://{p}" + (f"!{spec['member']}" if spec.get("member") else ""))
        g = (g.set_crs(spec["crs"], allow_override=True) if spec.get("crs") else g).to_crs(4326)      # (crs: where the file's own leaves out the datum)
        c = g.geometry.representative_point()
        return pd.DataFrame(g.drop(columns="geometry")).assign(_lon=c.x.values, _lat=c.y.values)
    with zipfile.ZipFile(p) as z:
        name = next(n for n in z.namelist() if n.endswith(spec["member"]))
        return pd.read_csv(z.open(name), encoding=enc, low_memory=False, skiprows=skip)


SOCRATA_PAGE = 50_000


def _socrata(s):
    """Every row of a Socrata table that its `where` asks for, page by page (2026-12-25: without a limit the server sends
    1,000, and `where` was never sent: 1,000 of Washington's 119,632 creel records were kept as the whole)."""
    def fetch():
        out, page = [], None
        while page is None or len(page) == SOCRATA_PAGE:
            page = json.loads(_get(s["file_url"], params={"$limit": SOCRATA_PAGE, "$offset": len(out), "$order": ":id",
                                                          "$where": s.get("where") or "1=1"}))
            if not isinstance(page, list):
                raise netfetch.FetchError(f"{s['file_url']}: {str(page)[:160]}")
            out += page
        return json.dumps(out).encode()
    p = _cached(_name(s) + "-all", "json.gz", fetch, f"survey source {s['key']}")
    with gzip.open(p) as f:
        return pd.DataFrame(json.load(f))


def _placed_table(s, bounds):
    """A table without shapes, its rows put where the layers of the same service (place_layers) hold the same key."""
    t, k = _arcgis(s, None), s["join_field"]
    at = [_arcgis(dict(s, where="1=1"), bounds, u, f"-place{i}").assign(_lake=u in (s.get("lake_layers") or []))
          for i, u in enumerate(s["place_layers"])]
    at = pd.concat([a for a in at if len(a)] or [pd.DataFrame(columns=[k, "_lon", "_lat", "_lake"])], ignore_index=True)
    return t.merge(at[[k, "_lon", "_lat", "_lake"]].drop_duplicates(k), on=k)


def _expanded(s):
    """A source asked for one place and one year at a time: file_url's blanks filled in from `expand`, the files joined."""
    (blank, places), (first,) = next((k, v) for k, v in s["expand"].items() if k != "year"), s["expand"]["year"]
    parts = []
    for code, (lat, lon) in places.items():
        for y in range(first, dt.date.today().year + 1):
            def fetch(u=s["file_url"].format(year=y, **{blank: code})):
                b = _get(u)
                if b.lstrip()[:1] == b"<":
                    raise netfetch.FetchError(f"{u}: a web page, not the table")
                return b
            p = _cached(f"{_name(s)}-{code}-{y}", "csv", fetch, f"survey source {s['key']} {code} {y}")
            t = pd.read_csv(p, encoding=s.get("encoding") or "utf-8", low_memory=False)
            parts.append(t.assign(_lat=lat, _lon=lon))
    return pd.concat(parts, ignore_index=True)


def _table(s, bounds):
    t = s["type"]
    if s.get("place_layers"):
        return _placed_table(s, bounds)
    if s.get("place"):
        return _arcgis(s, None).assign(_lon=s["place"][0], _lat=s["place"][1])
    if t == "arcgis" and s.get("no_place"):     # (its points are no sites: why, in the spec; its waters are looked up by name, unplaced())
        return _arcgis(s, None).drop(columns=["_lon", "_lat"], errors="ignore")
    if t == "arcgis":
        return _arcgis(s, bounds)
    if s.get("expand"):
        return _expanded(s)
    if t == "socrata":
        return _socrata(s)
    if t == "nas":              # (USGS's records of fish outside their native waters)
        import nasfish
        with open(_cached(_name(s), "json", lambda: _get(s["file_url"]), f"survey source {s['key']}")) as f:
            return nasfish.rows(json.load(f)["results"])
    if t == "json_api":
        p = _cached(s["key"], "json", lambda: _get(s["file_url"]), f"survey source {s['key']}")
        with open(p) as f:
            d = json.load(f)
        return pd.json_normalize(d if isinstance(d, list) else d.get("features") or d.get("data") or d.get("results"))
    d = _read_file(s, s, s["key"])
    if s.get("species_columns_after"):          # a column a species, named by the species
        c = list(d)
        c = c[c.index(s["species_columns_after"]) + 1:c.index(s["species_columns_before"]) if s.get("species_columns_before") else None]
        s["species_columns"] = {x: x.replace("_", " ") for x in c}
    if s.get("site_layer"):                     # the places are an ArcGIS layer's, by its own column for the site
        k = s["site_layer"]["key"]
        at = _arcgis(dict(s, where="1=1"), bounds, s["site_layer"]["url"], "-sites")
        at = at if len(at) else pd.DataFrame(columns=[k, "_lon", "_lat"])
        return d.assign(_k=d[s["join_field"]].astype(str)).merge(at[[k, "_lon", "_lat"]].drop_duplicates(k).assign(_k=lambda x: x[k].astype(str)),
                                                                 on="_k", how="inner")
    st = s.get("site_table")
    if st and st.get("file_url") and st.get("lat_field") and st.get("lon_field"):   # the places are in a second file
        loc = user_file(s["key"], "_sites.csv") or user_copy(st["file_url"]) if s.get("_local") else None
        if s.get("_local") and not loc:
            return d
        sites = _read_file(s, dict(st, type=st.get("type") or "csv", _local=loc), s["key"] + "_sites")
        k = st["key"]
        sites = sites.rename(columns={st["lat_field"]: "_lat", st["lon_field"]: "_lon"})
        if st.get("water_field"):
            sites = sites.rename(columns={st["water_field"]: "_site_water"})
        sites = sites[[c for c in (k, "_lat", "_lon", "_site_water") if c in sites]].drop_duplicates(k)
        jk = s.get("join_field")
        left = d[jk] if jk and jk in d else d[s["sample_fields"][0]]
        d = d.assign(_k=left.astype(str).str.replace(r"-\d{4}$", "", regex=True)).merge(
            sites.assign(_k=sites[k].astype(str)), on="_k", how="left")
    return d


def _species_of(r, s):
    """The species a row names (fishspecies.with_origin), possibly none."""
    out = []
    codes = s.get("species_codes") or {}
    if s.get("species_fixed"):
        fixed = s["species_fixed"]                      # (one name or a list of them)
        out += [fishspecies.with_origin(x) for x in ([fixed] if isinstance(fixed, str) else fixed)]
    if s.get("species_value"):
        out.append(fishspecies.with_origin(s["species_value"]))
    if s.get("species_columns"):
        for col, nm in s["species_columns"].items():
            v = pd.to_numeric(r.get(col), errors="coerce")
            if pd.notna(v) and v > 0:
                out.append(fishspecies.with_origin(nm))
    for fld in (s.get("species_fields") or ([s["species_field"]] if s.get("species_field") else [])):
        sep = s.get("species_list_separator")
        parts = str(r.get(fld) or "").split(sep) if sep else re.split(r"(?i)[;/]|,(?!\s*(?:wild|stocked|hatchery)\b)| and ", str(r.get(fld) or ""))
        for x in parts:
            x = x.strip()
            if x and x.lower() != "nan":
                out.append(fishspecies.with_origin(codes.get(x, codes.get(x.upper(), x))))
    if s.get("count_fields"):
        if not any(pd.to_numeric(r.get(c), errors="coerce") > 0 for c in s["count_fields"]):
            return []
    elif s.get("count_field") and s.get("zero_means_absent"):
        v = pd.to_numeric(r.get(s["count_field"]), errors="coerce")
        if pd.notna(v) and v <= 0:
            return []
    return [x for x in out if x]


COLS = ["water", "year", "species", "lat", "lon", "lake", "absent"]


def _llid(v):
    """The place an LLID gives (the Northwest's stream number: the longitude and latitude of the stream's mouth,
    1215291457743 = 121.5291 W, 45.7743 N): (lat, lon), NaN for none."""
    m = re.fullmatch(r"(\d{7})(\d{6})", str(v).split(".")[0].strip())
    return (int(m.group(2)) / 1e4, -int(m.group(1)) / 1e4) if m else (float("nan"), float("nan"))


def _rows(s, bounds):
    """A source's rows with _lat, _lon (NaN where it gives none) and _year; None when it can't be read (a NOTE) or holds
    no species."""
    if s.get("needs_user"):       # only from the user's file (a CSV, zip or spreadsheet; an ArcGIS layer isn't one)
        ext = {"csv": ".csv", "zip_csv": ".zip", "xlsx": ".xlsx", "shapefile": ".zip", "zip_gdb": ".zip"}.get(s["type"])
        f = user_file(s["key"], ext) or user_copy(s.get("file_url")) if ext else None
        if not f and ext and s.get("kept"):     # its address was open once and closed later: our last good copy of then
            f = f"{NATIONAL}/survey_files/{s['key']}{ext}"
        if not f or not os.path.exists(f):
            return None
        s = dict({k: v for k, v in s.items() if k != "needs_user"}, _local=f)
    if s.get("habitat_only") or s.get("metrics_only") or s.get("station_only") or s.get("sites_only") \
            or s["type"] in ("pdf", "json_api") or not (
            s.get("species_field") or s.get("species_columns") or s.get("species_columns_after") or s.get("species_fixed") or s.get("species_fields")
            or s.get("species_value") or s.get("absence_species")):
        return None
    try:
        t = _table(s, bounds)
    except Exception as e:      # noqa: BLE001
        print(f"NOTE: survey source {s['key']} not read ({netfetch._short(e)}); left out")
        return None
    for c_, v_ in (s.get("where_equals") or {}).items():
        if c_ in t:
            t = t[t[c_].astype(str) == str(v_)]
    if not len(t):
        return None
    joined = "_lat" in t and any(s.get(k) for k in ("site_table", "site_layer", "place_layers", "place", "expand"))
    shaped = s["type"] in ("shapefile", "zip_gdb")
    lat = "_lat" if joined or shaped or (s["type"] == "arcgis" and not s.get("lat_field")) else s.get("lat_field")
    lon = "_lon" if joined or shaped or (s["type"] == "arcgis" and not s.get("lon_field")) else s.get("lon_field")
    if not lat or not lon or lat not in t or lon not in t:
        if not s.get("state"):          # (with its state, its waters are looked up by name: unplaced())
            print(f"NOTE: survey source {s['key']}: no place columns; left out")
            return None
        t = t.assign(_lat=float("nan"), _lon=float("nan"))
        lat, lon = "_lat", "_lon"
    t = t.assign(_lat2=pd.to_numeric(t[lat], errors="coerce"), _lon2=pd.to_numeric(t[lon], errors="coerce"))
    t = t.drop(columns=[c for c in ("_lat", "_lon") if c in t]).rename(columns={"_lat2": "_lat", "_lon2": "_lon"})
    # a row with no coordinates but its stream's LLID: at the stream's mouth
    if s.get("llid_field") in t:
        no = t._lat.isna() | t._lon.isna()
        at = [_llid(v) for v in t.loc[no, s["llid_field"]]]
        t.loc[no, ["_lat", "_lon"]] = pd.DataFrame(at, columns=["_lat", "_lon"], index=t.index[no], dtype=float)
    lost = (t._lat.isna() | t._lon.isna()).mean()
    if lost > 0.05 and not s.get("state"):      # (NRSA 2018-19 joined 8 of 22,057 rows to its places, 2026-12-29: unseen)
        print(f"NOTE: survey source {s['key']}: {lost:.0%} of its {len(t):,} rows have no place and are left out")
    if s.get("year_field"):
        yr = pd.to_numeric(t[s["year_field"]], errors="coerce")
    elif s.get("date_field"):
        d = t[s["date_field"]]
        yr = (pd.to_datetime(d, unit="ms", errors="coerce") if pd.api.types.is_numeric_dtype(d)
              else pd.to_datetime(d, errors="coerce", format="mixed")).dt.year
    elif s.get("year_in"):           # (the year ends the sample's number: "ACS-99-1994")
        yr = pd.to_numeric(t[s["year_in"]].astype(str).str.extract(r"((?:19|20)\d\d)$")[0], errors="coerce")
    elif s.get("year_value"):        # (the last year of the field work, where the rows give none)
        yr = pd.Series(float(s["year_value"]), index=t.index)
    else:
        yr = pd.Series(float("nan"), index=t.index)
    return t.assign(_year=yr.values)


def _water(f, s):
    """The water's name in a source's row."""
    w = s.get("water_value") or (_text(f.get(s["water_field"])) if s.get("water_field") else "") or _text(f.get("_site_water"))
    w = w.replace("_", " ")          # ("NF_Moccasin")
    if s.get("water_names"):         # (its field crew's short names for the creeks: "Blacktail")
        w = s["water_names"].get(w, w)
    return re.sub(s["water_drop"], "", w).strip() if s.get("water_drop") else w


def samples(s, bounds):
    """One row per sample of the source inside the map's box: water, year, species, lat, lon, lake. Empty when it can't
    be read (a NOTE)."""
    t = _rows(s, bounds)
    if t is None:
        return pd.DataFrame(columns=COLS)
    W, S, E, N = bounds
    t = t[t._lat.between(S, N) & t._lon.between(W, E)]
    if not len(t):
        return pd.DataFrame(columns=COLS)
    t = t.assign(_spp=[_species_of(r, s) for r in t.to_dict("records")])
    keys = [k for k in (s.get("sample_fields") or []) if k in t] or ["_lat", "_lon", "_year"]
    rows = []
    for _, g in t.groupby(keys, dropna=False, sort=False):
        sp = sorted({x for v in g._spp for x in v})
        f = g.iloc[0]
        lake = bool(s.get("all_lake")) or (bool(s.get("lake_field")) and str(f.get(s.get("lake_field"))) == str(s.get("lake_value")))
        rows.append(dict(water=_water(f, s),
                         year=g._year.max(), species=", ".join(sp), lat=f._lat, lon=f._lon, lake=lake, absent=bool(s.get("absence_species")) and not sp))
    return pd.DataFrame(rows, columns=COLS)


def unplaced(s, bounds):
    """The rows of a source that name a water and give no place, in pdf_unplaced's columns, for troutdata.py to place where the
    name is one water's in the map: only of a source whose spec says its `state` (and its county's column, county_field):
    a name alone is not looked up in another state."""
    if not s.get("state"):
        return pd.DataFrame()
    t = _rows(s, bounds)
    if t is None:
        return pd.DataFrame()
    t = t[t._lat.isna() | t._lon.isna()]
    if not len(t):
        return pd.DataFrame()
    recs = t.to_dict("records")
    t = t.assign(water=[_water(r, s).strip() for r in recs], species=[_species_of(r, s) for r in recs])
    t = t.explode("species").dropna(subset=["species"])
    t = t[t.water.ne("")]
    lake = (t[s["lake_field"]].astype(str).eq(str(s.get("lake_value"))) if s.get("lake_field") in t else pd.Series(bool(s.get("all_lake")), index=t.index))
    out = pd.DataFrame(dict(water=t.water, state=s["state"], year=t._year, species=t.species, lake=lake.astype(int)))
    if s.get("county_field") in t:
        out["county"] = t[s["county_field"]].map(_text)
        out["county"] = out.county.where(out.county.ne(""), None)
    return out.drop_duplicates().reset_index(drop=True)


def pdf_samples(bounds):
    """The species tables read out of reports (data/survey_pdf/<key>.csv: water, location_text, county, state, lat, lon,
    year, species, count, full_community, lake, source_url): {key: DataFrame as samples() plus full}. Rows with no
    place are kept in the files and not put on the map (a table naming only a water has no point to put it at)."""
    out = {}
    if not os.path.isdir(PDF_DIR):
        return out
    W, S, E, N = bounds
    for fn in sorted(os.listdir(PDF_DIR)):
        if not fn.endswith(".csv"):
            continue
        t = pd.read_csv(os.path.join(PDF_DIR, fn))
        if not {"lat", "lon", "species", "year"} <= set(t.columns):
            continue
        t = t.assign(lat=pd.to_numeric(t.lat, errors="coerce"), lon=pd.to_numeric(t.lon, errors="coerce"),
                     year=pd.to_numeric(t.year, errors="coerce"))
        t = t[t.lat.between(S, N) & t.lon.between(W, E)]
        if not len(t):
            continue
        n = pd.to_numeric(t.get("count"), errors="coerce")
        t = t[~(n.notna() & (n <= 0))] if "count" in t else t
        rows = []
        for (w, la, lo, y), g in t.groupby([t.water.fillna(""), "lat", "lon", t.year.fillna(0)], sort=False):
            sp = sorted({x for x in (fishspecies.with_origin(v) for v in g.species.dropna()) if x})
            rows.append(dict(water=w, year=y or float("nan"), species=", ".join(sp), lat=la, lon=lo,
                             lake=bool(pd.to_numeric(g.get("lake"), errors="coerce").fillna(0).max()) if "lake" in g else False,
                             full=bool(pd.to_numeric(g.get("full_community"), errors="coerce").fillna(0).max())
                             if "full_community" in g else False, source=str(g.source_url.iat[0]) if "source_url" in g else ""))
        if rows:                       # a table whose rows inside the box all counted 0 adds nothing (an empty frame has no columns)
            out[fn[:-4]] = pd.DataFrame(rows)
    return out


def pdf_unplaced():
    """The report tables' rows with no coordinates but a water's name: {key: DataFrame(water, state, county, year,
    species, lake, count)}. troutdata.py places them on the NHD creek or lake of that name where the name is one
    stream's inside the map (_place_by_name); the others stay stored."""
    out = {}
    if not os.path.isdir(PDF_DIR):
        return out
    for fn in sorted(os.listdir(PDF_DIR)):
        if not fn.endswith(".csv"):
            continue
        t = pd.read_csv(os.path.join(PDF_DIR, fn))
        if not {"lat", "lon", "species", "year", "water"} <= set(t.columns):
            continue
        t = t.assign(year=pd.to_numeric(t.year, errors="coerce"))
        # (a water a keyword search guessed from a page, not one the table names, is kept stored and never placed: it
        # would credit a creek with fish it may not have)
        if "location_text" in t:
            t = t[~t.location_text.astype(str).str.contains(r"(?i)most-(?:named|mentioned)|may be wrong|species by keyword|guessed from (?:the )?page")]
        t = t[t.lat.isna() & t.water.notna() & t.species.notna()]
        n = pd.to_numeric(t.get("count"), errors="coerce")
        t = t[~(n.notna() & (n <= 0))] if "count" in t else t
        if len(t):
            out[fn[:-4]] = t
    return out
