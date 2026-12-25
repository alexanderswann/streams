"""Collect the agencies' per-water stocking records statewide, every species, for the states the maps don't reach yet
(the user, 2026-12-03: "make sure to check all the new states listed too", "still collect data on all fish if we want
to change in the future"; collecting is apart from showing: a map read in such a state uses troutdata.py's readers).
Each source is read as its agency publishes it (public pages and services only; nothing behind a bot check or a login)
and written whole to data/raw/_national/stocking/<STATE>_<source>.csv.gz, with the day it was read. A source that
can't be read keeps its last file and is logged (stocking/collect_log.csv: when, state, source, rows or the error).

    .venv/bin/python scripts/stock_collect.py [STATE ...]        (default: every state below)"""
import os, re, io, sys, csv, json, time, html, datetime as dt
import pandas as pd, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netfetch       # every download through it: its time limits and its breaker
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{ROOT}/data/raw/_national/stocking"
UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
PAUSE = 1.5
NM_PAUSE = 4.0
TODAY = dt.date.today()


def get(url, **kw):
    r = netfetch.get(url, headers=UA, timeout=(20, 180), **kw)
    if r.status_code in (401, 403, 429) or re.search(r"(?i)just a moment|request rejected|captcha|datadome", r.text[:3000]):
        raise RuntimeError(f"refused ({r.status_code}): {url} (a bot check or block: not gone around)")
    r.raise_for_status()
    return r


def arcgis_all(url, where="1=1", fields="*", page=2000):
    out, off = [], 0
    while True:
        j = get(f"{url}/query", params=dict(where=where, outFields=fields, f="json", returnGeometry="true", outSR=4326,
                                            resultOffset=off, resultRecordCount=page)).json()
        if "error" in j:
            raise RuntimeError(str(j["error"])[:200])
        for f in j.get("features", []):
            a = dict(f["attributes"])
            g = f.get("geometry") or {}
            if "x" in g:
                a["lon"], a["lat"] = g["x"], g["y"]
            out.append(a)
        if not j.get("exceededTransferLimit") and len(j.get("features", [])) < page:
            return pd.DataFrame(out)
        off += page
        time.sleep(PAUSE)


# ---- the states (each: a function returning one DataFrame of the agency's rows as published) ----
def mt():
    return arcgis_all("https://services3.arcgis.com/Cdxz8r11hT0MGzg1/arcgis/rest/services/FISH_PLANTS/FeatureServer/0")


def ut():
    rows = []
    for y in range(2002, TODAY.year + 1):
        h = get("https://dwrapps.utah.gov/fishstocking/Fish", params={"y": y}).text
        for tr in re.findall(r'<tr class="table\d">(.*?)</tr>', h, re.S):
            c = dict(re.findall(r'<td class="(\w+)"[^>]*>(.*?)</td>', tr, re.S))
            if c.get("watername"):
                rows.append({k: html.unescape(c.get(k, "")).strip() for k in ("watername", "county", "species", "quantity",
                                                                                "length", "stockdate")})
        time.sleep(PAUSE)
    return pd.DataFrame(rows)


def nv():
    rows, page = [], 1
    while True:
        r = netfetch.get("https://www.ndow.org/wp-json/wp/v2/waters", headers=UA, timeout=(20, 120),
                         params={"per_page": 100, "page": page, "_fields": "id,title,waters_type,acf.stocking_updates"})
        if r.status_code == 400:
            break
        w = r.json()
        if not w:
            break
        for x in w:
            for u in ((x.get("acf") or {}).get("stocking_updates") or []):
                rows.append(dict(water=html.unescape((x.get("title") or {}).get("rendered", "")), water_id=x.get("id"), **u))
        if page >= int(r.headers.get("X-WP-TotalPages", page)):
            break
        page += 1
        time.sleep(PAUSE)
    return pd.DataFrame(rows)


def nh():
    b = "https://services8.arcgis.com/hg1B9Egwk1I5p300/arcgis/rest/services/FishStocking_view/FeatureServer"
    c, f = arcgis_all(f"{b}/4", page=1000), arcgis_all(f"{b}/5", page=1000)
    return f.merge(c, left_on="stockcardguid", right_on="GlobalID", how="left", suffixes=("", "_card"))


def ky():
    import xml.etree.ElementTree as ET
    maps = {2025: "1w2nRfFaOcYg6aY_6AD8BuiceufgpK1k", 2024: "16l089BVyi0jcsaL1OZ_vuAOvl32-Kvo",
            2023: "1K3S60roLM1NacFulQwyWpylgJ7xDKo0", 2022: "10r06g-D8uzOdZ3-XXJu9lx_rIgEDtLY6",
            2021: "16qACIqPKYdlQzVy32Gi1Lm7QeyvSqwc6", 2020: "1jNJt0SjguZIh0qyhMipPzlfXYPHa_ODz",
            2019: "1gARA4mE7o_pPT35ix1LxvydvHFzvhaYt"}
    ns = "{http://www.opengis.net/kml/2.2}"
    rows = []
    for y, mid in maps.items():
        import surveyfiles                       # www.google.com refuses Claude's agents: only the user's saved KML
        p = surveyfiles.user_file("ky_stocking", f"{mid}.kml".lower())
        if not p:
            raise FileNotFoundError(f"{mid}.kml: a file for the user to download into {surveyfiles.INBOX}/KY/ky_stocking/")
        with open(p, encoding="utf-8") as fh:
            k = fh.read()
        for pm in ET.fromstring(k.encode()).iter(f"{ns}Placemark"):
            nm = (pm.findtext(f"{ns}name") or "").strip()
            co = (pm.findtext(f".//{ns}coordinates") or "").strip().split(",")
            for d in pm.iter(f"{ns}Data"):
                if d.get("name") not in ("Latitude", "Longitude"):
                    rows.append(dict(year=y, site=nm, species=d.get("name"), number=(d.findtext(f"{ns}value") or "").strip(),
                                     lon=co[0] if len(co) > 1 else None, lat=co[1] if len(co) > 1 else None))
        time.sleep(PAUSE)
    return pd.DataFrame(rows)


def co():
    h = get("https://cpw.state.co.us/activities/fishing/fishing-awards-and-records/fish-stocking-report").text
    h = h[h.find("<tbody"):]
    rows = [dict(water=html.unescape(w).strip(), region=html.unescape(r_).strip(), report_date=d, atlas_id=v)
            for w, r_, d, v in re.findall(r"<tr>\s*<th>(.*?)</th>\s*<td>.*?</span>\s*(\w+)\s*</td>.*?(\d{1,2}/\d{1,2}/\d{4}).*?value=(\d+)",
                                          h, re.S)]
    return pd.DataFrame(rows)


def co_atlas():
    return arcgis_all("https://ndismaps.nrel.colostate.edu/arcgis/rest/services/FishingAtlas2025/NonDisplay2025/MapServer/0")


def nm():
    """NMDGF's weekly stocking report PDFs (2020 on), every row (species heading, water, hatchery, length, pounds,
    number, date)."""
    import pypdf
    FISH = re.compile(r"(?i)\b(?:trout|bass|catfish|walleye|bluegill|sunfish|crappie|pike|salmon|kokanee|perch|saugeye|"
                      r"musk\w*|grayling|char|bullhead|carp|sucker|minnow|splake|tiger)\b")
    lst, page = [], 1
    while True:
        r = netfetch.get("https://wildlife.dgf.nm.gov/wp-json/wp/v2/wpdmpro", headers=UA, timeout=(20, 120),
                         params={"search": "stocking report", "per_page": 100, "page": page, "_fields": "id,date,title,link"})
        if r.status_code == 400 or not r.json():
            break
        lst += r.json()
        if page >= int(r.headers.get("X-WP-TotalPages", page)):
            break
        page += 1
    seen, prev = set(), pd.DataFrame()       # (every report is parsed again from its kept text: the parsing may change)
    missed = []
    rows = []
    ROW = re.compile(r"^(.*?)\s+([\d.]+)\s+([\d,]*\.?\d*)\s+([\d,]+)\s+(\d{1,2}/\d{1,2}/\d{4})\s+(\S+)\s*$")
    for x in lst:
        if x["id"] in seen or not re.search(r"(?i)stocking report", x["title"]["rendered"]):
            continue
        # each report's text is kept (stocking/nm_text/<id>.txt), so a change to the parsing never downloads it again
        tp = f"{OUT}/nm_text/{x['id']}.txt"
        if os.path.exists(tp):
            text = open(tp).read()
        else:
            try:
                b = get(f"{x['link']}?wpdmdl={x['id']}").content
            except Exception as e:          # noqa: BLE001 (one report that fails is skipped, logged; the rest go on)
                log("NM", "weekly_reports", f"report {x['id']} not read: {type(e).__name__}")
                missed.append(x["id"])
                time.sleep(NM_PAUSE * 5)
                continue
            if not b.startswith(b"%PDF"):
                continue
            text = "\n".join(pg.extract_text() or "" for pg in pypdf.PdfReader(io.BytesIO(b)).pages)
            os.makedirs(os.path.dirname(tp), exist_ok=True)
            open(tp, "w").write(text)
            time.sleep(NM_PAUSE)              # NMDGF's server: one request at a time, seconds apart (2026-12-03: 503s)
        sp = ""
        for ln in text.splitlines():
            ln = ln.strip()
            m = ROW.match(ln)
            if m:
                rows.append(dict(report_id=x["id"], report=x["title"]["rendered"], species=sp, row=m.group(1),
                                 length_in=m.group(2), lbs=m.group(3), number=m.group(4), date=m.group(5), hatchery_id=m.group(6)))
            elif ln and not re.search(r"\d", ln) and FISH.search(ln) and len(ln) < 60 and not re.search(r"\b[A-Z]{3,}\b", ln):
                sp = ln                     # a species heading (a line naming a fish, no numbers)
        time.sleep(PAUSE)
    d = pd.concat([prev.drop(columns=["water"], errors="ignore"), pd.DataFrame(rows)], ignore_index=True)
    # the water: each row's words less its hatchery's name (two words and "TROUT HATCHERY" / "TROUT REARING ...", or a
    # national or warmwater hatchery: "LOS PINOS RIVER RED RIVER TROUT HATCHERY" is the Los Pinos River)
    HATCH = re.compile(r"\s+[A-Z]+\s+[A-Z]+\s+TROUT\s+(?:HATCHERY|REARING)\b.*$|\s+[A-Z]+\s+(?:NATIONAL\s+FISH|WARM\s*WATER)\s+HATCHERY\b.*$")
    d["water"] = [HATCH.sub("", str(r_)).strip() for r_ in d.row]
    d.attrs["partial"] = f"{len(missed)} reports not read" if missed else ""
    return d


def ak():
    """ADF&G's Alaska Lake Database (ALDAT): the stocked lakes (with coordinates) and each one's stockings (date,
    species, length, number). Stops at the first refusal (the site runs bot detection: never gone around)."""
    b = "https://www.adfg.alaska.gov/SF_Lakes"
    r = netfetch.post(f"{b}/GoogleEarth/FetchLakes", headers=UA, timeout=(20, 120),
                      data=dict(currentlyStocked="true", previouslyStocked="true", notStocked="false",
                                stockingStartDate="", stockingEndDate=""))
    if r.status_code != 200 or r.text.lstrip()[:1] not in "[{":
        raise RuntimeError(f"ALDAT's lake list refused ({r.status_code}): not gone around")
    lakes = [x for x in r.json() if x.get("StockingDataAvailable")]
    rows = []
    for x in lakes:
        h = get(f"{b}/Stocking/GetStockingGridViewDataForLake", params=dict(lakeId=x["lakeID"], yearFrom=1939,
                                                                              yearTo=TODAY.year, speciesId=-1)).text
        for tr in re.findall(r"<tr>(.*?)</tr>", h, re.S):
            td = [html.unescape(re.sub(r"<[^>]*>", "", c)).strip() for c in re.findall(r"<td>(.*?)</td>", tr, re.S)]
            if len(td) >= 4:
                rows.append(dict(lake_id=x["lakeID"], lake=x["lakeName"], lat=x["decDegLat"], lon=x["decDegLon"],
                                 date=td[0], species=td[1], length_mm=td[2], number=td[3]))
        time.sleep(PAUSE)
    return pd.DataFrame(rows)


def al():
    """The Sipsey Fork below Smith Dam (Alabama's one trout water): ADCNR's monthly rainbow trout stocking schedule
    (date, length range, pounds)."""
    h = get("https://www.outdooralabama.com/rivers-and-mobile-delta/sipsey-fork-below-smith-lake").text
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
        td = [html.unescape(re.sub(r"<[^>]*>", "", c)).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
        if td and re.search(r"\d{1,2}/\d{1,2}/\d{2,4}", td[0]):
            rows.append(dict(water="Sipsey Fork below Smith Dam", date=td[0], cells=" | ".join(td[1:]), species="rainbow trout"))
    return pd.DataFrame(rows)


def hi():
    """DLNR's Division of Aquatic Resources posts on the Kōkeʻe trout season (Puʻu Lua Reservoir, Kauaʻi): the post,
    its date and the stocking it reports, in its words (the counts are in the prose)."""
    rows = []
    for u in ("https://dlnr.hawaii.gov/dar/wp-json/wp/v2/posts", "https://dlnr.hawaii.gov/wp-json/wp/v2/posts"):
        for p in get(u, params={"search": "trout", "per_page": 100, "_fields": "date,link,title,content"}).json():
            t = html.unescape(re.sub(r"<[^>]*>", " ", p["content"]["rendered"]))
            n = [x for x in re.findall(r"(\d[\d,]{2,})\s+(?:rainbow\s+trout|yearling|fingerling|trout)", t, re.I)
                 if not re.fullmatch(r"(?:19|20)\d\d", x)]             # not "2025 trout season"
            rows.append(dict(water="Puʻu Lua Reservoir (Kōkeʻe)", post_date=p["date"][:10], title=html.unescape(p["title"]["rendered"]),
                             link=p["link"], numbers="; ".join(n), species="rainbow trout"))
        time.sleep(PAUSE)
    return pd.DataFrame(rows).drop_duplicates("link")


SOURCES = {"MT": {"fwp_stocking": mt}, "UT": {"dwr_report": ut}, "NV": {"ndow_updates": nv}, "NH": {"nhfg_cards": nh},
           "KY": {"kdfwr_maps": ky}, "CO": {"cpw_weekly": co, "cpw_atlas": co_atlas}, "NM": {"weekly_reports": nm},
           "AK": {"aldat": ak}, "AL": {"sipsey_schedule": al}, "HI": {"dar_posts": hi}}
# Not collected, and why (each try is logged with the reason):
BLOCKED = {"AZ": "https://www.azgfd.com/fishing-2/where-to-fish/fish-stocking-schedule/ (a Cloudflare challenge)",
           "ME": "https://www.maine.gov/ifw/docs/current_stocking_report.pdf and the yearly PDFs (CloudFront refuses scripts)",
           "KY": "https://fw.ky.gov/Fish/Pages/Monthly-Trout-Stocking.aspx (dated monthly pages: 403 to scripts)",
           "MS": "no trout stocking report published (MDWFP)"}
RETRY = {"OH": ["https://ohiodnr.gov/troutstockings", "https://data.ohio.gov/wps/portal/gov/data/view/ohio-fish-stocking-records"]}


def log(state, source, what):
    os.makedirs(OUT, exist_ok=True)
    new = not os.path.exists(f"{OUT}/collect_log.csv")
    with open(f"{OUT}/collect_log.csv", "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["when", "state", "source", "result"])
        w.writerow([dt.datetime.now().isoformat(timespec="seconds"), state, source, what])
    print(f"{state} {source}: {what}", flush=True)


def main(states):
    os.makedirs(OUT, exist_ok=True)
    for st in states:
        for name, fn in SOURCES.get(st, {}).items():
            path = f"{OUT}/{st}_{name}.csv.gz"
            try:
                d = fn()
            except Exception as e:          # noqa: BLE001 (a source that can't be read keeps its last file)
                log(st, name, f"NOT READ: {type(e).__name__}: {' '.join(str(e).split())[:200]}; the last file kept")
                continue
            # a read replaces the last file only when it is complete and no smaller (the network rule: a failed or
            # partial read never replaces a good file; 2026-12-03)
            old = len(pd.read_csv(path, usecols=[0])) if os.path.exists(path) else 0
            part = d.attrs.get("partial", "")
            if part or len(d) < old:
                log(st, name, f"KEPT the last file ({old} rows): this read had {len(d)} rows" + (f", {part}" if part else "")
                    + ("" if old else "; no file before, so written as it is") )
                if old:
                    continue
            d.insert(0, "read_on", TODAY.isoformat())
            d.to_csv(path + ".tmp", index=False, compression="gzip")
            os.replace(path + ".tmp", path)
            log(st, name, f"{len(d)} rows" + (f" ({part})" if part else ""))
        if st in BLOCKED:
            log(st, "blocked", BLOCKED[st])
        for u in RETRY.get(st, []):
            try:
                r = netfetch.get(u, headers=UA, timeout=(20, 60))
                log(st, "retry", f"{r.status_code} {u}")
            except Exception as e:          # noqa: BLE001 (logged)
                log(st, "retry", f"{type(e).__name__} {u}")


if __name__ == "__main__":
    main([a.upper() for a in sys.argv[1:]] or list(dict.fromkeys(list(SOURCES) + list(BLOCKED) + list(RETRY))))
