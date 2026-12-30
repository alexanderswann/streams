"""Vermont Fish & Wildlife's Master Angler program: the notable catches anglers entered since 2010 (anrweb.vt.gov, public, no
sign-in), each with its species, date, water and town. One fish an angler caught there: a sighting, no survey, and a big
one (the program has a least length for each species). The page is an ASP.NET form, read here as a browser does: a
species, then "show 1000", a few seconds apart. The anglers' names on it are not read.

rows(): a DataFrame of species, year, water, town, county, inches; empty where it can't be read (a NOTE). Each species'
catches are kept as their own last good copy (netfetch)."""
import html
import re
import time
import pandas as pd
import requests
import netfetch

URL = "https://anrweb.vt.gov/FWD/FW/MasterAnglerSearch.aspx"
UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
PAUSE_S = 3.0
# the form's name of each trout, char and salmon, and ours
SPECIES = {"Trout, Brook": "brook trout", "Trout, Brown": "brown trout", "Trout, Rainbow": "rainbow trout",
           "Trout, Lake": "lake trout", "Salmon, Landlocked Atlantic": "landlocked Atlantic salmon"}
COLS = ["species", "year", "water", "town", "county", "inches"]


def parse(page):
    """The catches on a result page, [[date, water, place, length], ...]; every other field (the angler's name) is left there."""
    t = re.sub(r"(?s)<select.*?</select>|<script.*?</script>|<style.*?</style>|<input[^>]*>", " ", page)
    t = re.sub(r"(?:\|\s*)+", "|", re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "|", t))))
    out = []
    for c in t.split("|Catch|")[1:]:
        f = {k: (re.search(rf"\|?{k}: *\|? *([^|]*)", c) or ["", ""])[1].strip() for k in ("Date of catch", "Waterbody", "Location", "Length")}
        if f["Waterbody"] and f["Date of catch"]:
            out.append(list(f.values()))
    return out


def _species(name):
    from wgfdstock import _hidden
    p = "ctl00$body$"
    form = {p + k: "" for k in ("ddlYear", "ddlSpecies", "ddlWaterbody", "ddlAngler", "ddlAnglingType")} | {p + "ddlMonthOfCatch": "0", p + "ddlSpecies": name}
    r = netfetch.fetch("GET", URL, headers=UA, timeout=(20, 120))
    jar = r.cookies
    for target, show in (("ddlSpecies", "10"), ("ddlShowMore", "1000")):
        time.sleep(PAUSE_S)
        r = netfetch.fetch("POST", URL, headers=UA, cookies=jar, timeout=(20, 180),
                           data={**_hidden(r.text), **form, p + "ddlShowMore": show, "__EVENTTARGET": p + target, "__EVENTARGUMENT": ""})
        jar.update(r.cookies)
    got = parse(r.text)
    if not got:
        raise RuntimeError(f"Vermont's Master Angler search: no catches of {name}")
    return got


def rows(lost=None):
    """The catches (COLS). lost(species, the error): called for a species whose list could not be read."""
    out = []
    for form, name in SPECIES.items():
        key = "vt-master-angler-" + name.lower().replace(" ", "-")
        try:
            d = netfetch.fresh_copy(key, 30) or netfetch.last_good(key, lambda: {"rows": _species(form)}, "Vermont's Master Angler catches")
        except netfetch.NetworkDown:
            raise
        except (RuntimeError, requests.RequestException, ValueError) as e:
            print(f"NOTE: Vermont's Master Angler catches ({name}) not read ({netfetch._short(e)})")
            if lost:
                lost(name, e)
            continue
        for date, water, place, length in d["rows"]:
            y, at, n = re.search(r"\b(?:19|20)\d\d\b", date), re.match(r"(.+?) in (.+?) County$", place), re.match(r"([\d.]+) inches", length)
            if y:
                out.append([name, int(y[0]), re.sub(r"\s+", " ", water), at[1] if at else place, at[2] if at else "", float(n[1]) if n else None])
    return pd.DataFrame(out, columns=COLS)
