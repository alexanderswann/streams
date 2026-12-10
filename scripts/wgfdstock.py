"""Wyoming Game and Fish's Fish Stocking Report (wgfapps.wyo.gov/FishStock, public, no sign-in): every stocking since
1985 by water, with the month, species or strain, number and average length (the user, 2026-12-03: "have you found the
specific stocking reports for the different rivers? those exist and should be accounted for"). WGFD offers no API: the
report is an ASP.NET form, read here as a browser does, one county at a time: a search from a start year to this year,
then the page's own "Export All (.csv)" (every row of the search, no page cap), a few seconds apart.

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


def _county(county, start_year):
    """Every stocking in a county from start_year to this year: the search, then its CSV export, as rows of the report's
    columns (when, species, number, length, water, county)."""
    import csv, io, datetime as dt
    year = lambda y: json.dumps({"enabled": True, "logEntries": [], "selectedIndex": int(y) - FIRST_YEAR,
                                 "selectedText": str(y), "selectedValue": str(y)})
    r = netfetch.fetch("GET", URL, headers=UA, tries=3, timeout=(20, 120))
    jar = r.cookies                         # the form's session cookie, carried by hand (netfetch has no session)
    form = {"__EVENTTARGET": "", "__EVENTARGUMENT": "", "ctl00$MainContent$Species": "",
            "ctl00_MainContent_Species_ClientState": "", "ctl00$MainContent$WaterName": "",
            "ctl00_MainContent_WaterName_ClientState": "", "ctl00$MainContent$CountyDropDownList": county,
            "ctl00_MainContent_CountyDropDownList_ClientState": _combo(county),
            "ctl00_MainContent_StartDateDropDownList_ClientState": year(start_year),
            "ctl00_MainContent_EndDateDropDownList_ClientState": year(dt.date.today().year)}
    time.sleep(PAUSE_S)
    r = netfetch.fetch("POST", URL, headers=UA, cookies=jar, tries=3, timeout=(20, 300),
                       data={**_hidden(r.text), **form, "ctl00$MainContent$Search": "Search"})
    jar.update(r.cookies)
    time.sleep(PAUSE_S)
    e = netfetch.fetch("POST", URL, headers=UA, cookies=jar, tries=3, timeout=(20, 300),
                       data={**_hidden(r.text), **form, "ctl00$MainContent$Export": "Export All (.csv)"})
    if "csv" not in (e.headers.get("content-type") or ""):
        raise RuntimeError(f"WGFD's stocking report: no CSV for {county} County")
    rows = list(csv.reader(io.StringIO(e.content.decode("utf-8", "replace"))))
    # StockingMonth ("2026 09 SEPTEMBER"), Species, NumberStocked, Length, WaterName, County, WaterId
    return [[f"{r_[0][8:11]} {r_[0][:4]}", r_[1], r_[2], r_[3], r_[4], r_[5]] for r_ in rows[1:] if len(r_) >= 6]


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
