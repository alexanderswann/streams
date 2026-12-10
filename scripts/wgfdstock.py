"""Wyoming Game and Fish's Fish Stocking Report (wgfapps.wyo.gov/FishStock, public, no sign-in): every stocking since
1985 by water, with the month, species or strain, number and average length (the user, 2026-12-03: "have you found the
specific stocking reports for the different rivers? those exist and should be accounted for"). WGFD offers no export or
API: the report is an ASP.NET form, read here as a browser does, one county at a time from a start year (30 rows a page,
paged), a few seconds apart.

rows(counties, start_year): a DataFrame of month ("2026-09"), species, number, length_in, water, county; empty where it
can't be read (the caller's NOTE). Each county's rows are kept as their own last good copy (netfetch)."""
import re, json, html, time
import pandas as pd, requests
import netfetch

URL = "https://wgfapps.wyo.gov/FishStock/FishStock"
UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
PAUSE_S = 3.0
FIRST_YEAR = 1985          # the start-year list's first entry (its index is the year - FIRST_YEAR)
COUNTIES = ("ALBANY", "BIG HORN", "CAMPBELL", "CARBON", "CONVERSE", "CROOK", "FREMONT", "GOSHEN", "HOT SPRINGS",
            "JOHNSON", "LARAMIE", "LINCOLN", "NATRONA", "NIOBRARA", "PARK", "PLATTE", "SHERIDAN", "SUBLETTE", "SWEETWATER",
            "TETON", "UINTA", "WASHAKIE", "WESTON")      # the report's county list (Wyoming's 23)
MON = {m: i + 1 for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}


def _hidden(page):
    out = {}
    for k in ("__VIEWSTATE", "__VIEWSTATEGENERATOR", "__EVENTVALIDATION"):
        m = re.search(r'id="%s"[^>]*value="([^"]*)"' % re.escape(k), page)
        out[k] = html.unescape(m.group(1)) if m else ""
    return out


def _combo(v):
    return json.dumps({"logEntries": [], "value": v, "text": v, "enabled": True, "checkedIndices": [],
                       "checkedItemsTextOverflows": False})


def _grid(page):
    """(rows, pages, next control name) of a result page."""
    t = page[page.find("FishStockGrid_ctl00"):]
    m = re.search(r"(\d[\d,]*)\s+items\s+in\s+(\d+)\s+pages?", re.sub(r"<[^>]*>", " ", t))
    pages = int(m.group(2)) if m else 1
    rows = [[html.unescape(re.sub(r"<[^>]*>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", r_, re.S)]
            for r_ in re.findall(r'<tr class="rg(?:Alt)?Row"[^>]*>(.*?)</tr>', t, re.S)]
    nxt = re.search(r'name="(ctl00\$MainContent\$FishStockGrid\$ctl00\$ctl03\$ctl01\$ctl\d+)"[^>]*rgPageNext', page)
    return rows, pages, nxt.group(1) if nxt else None


def _county(county, start_year):
    r = netfetch.fetch("GET", URL, headers=UA, tries=3, timeout=(20, 120))
    jar, page = r.cookies, r.text           # the form's session cookie, carried by hand (netfetch has no session)
    form = {"__EVENTTARGET": "", "__EVENTARGUMENT": "", "ctl00$MainContent$Species": "",
            "ctl00_MainContent_Species_ClientState": "", "ctl00$MainContent$WaterName": "",
            "ctl00_MainContent_WaterName_ClientState": "", "ctl00$MainContent$CountyDropDownList": county,
            "ctl00_MainContent_CountyDropDownList_ClientState": _combo(county),
            "ctl00_MainContent_StartDateDropDownList_ClientState": json.dumps(
                {"enabled": True, "logEntries": [], "selectedIndex": int(start_year) - FIRST_YEAR,
                 "selectedText": str(start_year), "selectedValue": str(start_year)})}
    time.sleep(PAUSE_S)
    r = netfetch.fetch("POST", URL, headers=UA, cookies=jar, tries=3, timeout=(20, 180),
                       data={**_hidden(page), **form, "ctl00$MainContent$Search": "Search"})
    jar.update(r.cookies)
    page = r.text
    rows, pages, nxt = _grid(page)
    if pages * 30 >= 500:
        raise RuntimeError(f"WGFD's stocking report: {county} County from {start_year} passes the report's 500-row cap")
    for _ in range(pages - 1):
        if not nxt:
            raise RuntimeError(f"WGFD's stocking report: no next page for {county} County")
        time.sleep(PAUSE_S)
        r = netfetch.fetch("POST", URL, headers=UA, cookies=jar, data={**_hidden(page), **form, "__EVENTTARGET": nxt}, tries=3,
                           timeout=(20, 180))
        jar.update(r.cookies)
        page = r.text
        r_, _, nxt = _grid(page)
        rows += r_
    return [r_ for r_ in rows if len(r_) >= 6]


def rows(counties, start_year):
    out = []
    for c in sorted({str(c).strip().upper() for c in counties if str(c).strip()}):
        key = netfetch.key("wgfd-stocking", c, start_year)
        try:
            d = netfetch.fresh_copy(key, 7) or netfetch.last_good(key, lambda: {"rows": _county(c, start_year)},
                                                                  f"WGFD's stocking report ({c.title()} County)")
        except netfetch.NetworkDown:
            raise
        except (RuntimeError, requests.RequestException, ValueError) as e:
            print(f"NOTE: WGFD's stocking report for {c.title()} County not read ({netfetch._short(e)})")
            continue
        out += d["rows"]
    if not out:
        return pd.DataFrame(columns=["month", "species", "number", "length_in", "water", "county"])
    t = pd.DataFrame([r_[:6] for r_ in out], columns=["when", "species", "number", "length_in", "water", "county"])
    m = t.when.str.extract(r"([A-Z]{3})\s+(\d{4})")
    t["month"] = m[1] + "-" + m[0].map(MON).map(lambda v: f"{int(v):02d}" if v == v else "")
    t["number"] = pd.to_numeric(t.number.str.replace(",", ""), errors="coerce")
    t["length_in"] = pd.to_numeric(t.length_in, errors="coerce")
    return t[["month", "species", "number", "length_in", "water", "county"]].drop_duplicates().reset_index(drop=True)
