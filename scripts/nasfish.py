"""USGS's Nonindigenous Aquatic Species records of fish (its own service, a state at a time; data/survey_sources.json, type "nas"): fish
caught outside the water they are native to, which in the East is every brown and rainbow trout, with the place and in words the stream.

rows(records): one row a record that says which creek, for surveyfiles.py: water, species, year, lat, lon.
  - Left out: the surveys of MARIS (12,133 of the 37,638 records of seven states, 8,360 of their 10,008 trout and salmon: their points are cut
    off at 0.01 degree and name no water, as in GBIF's copy, which gbiffish.py reads for what it is) and any other point as coarse;
    iNaturalist's (read from iNaturalist itself); places USGS calls approximate or the middle of a county or basin; and the fish it says did
    not last (failed, extirpated, eradicated).
  - A record USGS calls stocked is a stocked fish, no wild one. Most are the state's brown trout whatever the creek: USGS says how the
    fish came to the state, not whether they spawn there. A record with no word on it stands as it is.
  - A book, atlas or web page lists where a fish lives: its year is the page's, no catch's, so the record has none."""
import re
import numpy as np
import pandas as pd

NOT_READ = re.compile(r"(?i)\bMARIS\b|iNaturalist")
GONE = re.compile(r"(?i)failed|extirpated|eradicated")
LISTS = {"Book", "Book Chapter", "Web Page", "News", "Newspaper Article", "Magazine Article"}
KIND = r"(?:creek|brook|river|run|branch|fork|prong|kill|stream|pond|lake|reservoir|cr|br|r)\b\.?"


def water(text):
    """The water a locality names at its start ("Jacob Fork, at SR 1924", "Dog River near Montpelier", "Winooski River: Chittenden Co."), else ""."""
    t = re.split(r"[,;:\[(/]| - |-\s|\s(?:at|near|between|below|above|off|on|in|from|downstream|upstream|north|south|east|west|ca\.)\s(?!fork|branch|prong)",
                 str(text or "").strip(), maxsplit=1, flags=re.I)[0].strip()
    return t if t[:1].isupper() and re.search(rf"(?i)\w+\s+{KIND}|^lake\s+\w+", t) and len(t.split()) <= 9 else ""


def coarse(lat, lon):
    """Whether a point is rounded to 0.01 degree (about 0.7 mi)."""
    return np.isclose(lat * 100, np.round(lat * 100), atol=2e-3) & np.isclose(lon * 100, np.round(lon * 100), atol=2e-3)


def rows(records):
    d = pd.DataFrame(records)
    if not len(d):
        return pd.DataFrame(columns=["water", "species", "year", "lat", "lon"])
    refs = d.references.map(lambda v: v if isinstance(v, list) else [])
    said = refs.map(lambda v: " ".join(f"{r.get('author')} {r.get('title')}" for r in v))
    lat, lon = (pd.to_numeric(d[c], errors="coerce") for c in ("decimalLatitude", "decimalLongitude"))
    status = d.status.fillna("").astype(str)
    ok = (~said.str.contains(NOT_READ) & d.latLongAccuracy.eq("Accurate") & lat.notna() & lon.notna() & ~coarse(lat, lon)
          & ~status.str.contains(GONE))
    lists = refs.map(lambda v: bool(v) and all(r.get("refType") in LISTS for r in v))
    stocked = status.str.fullmatch("(?i)stocked")
    return pd.DataFrame(dict(water=d.locality.map(water), species=np.where(stocked, "stocked ", "") + d.commonName.fillna("").astype(str),
                             year=pd.to_numeric(d.year, errors="coerce").where(~lists), lat=lat, lon=lon))[ok].reset_index(drop=True)
