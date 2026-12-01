"""The Census Bureau's 2024 Gazetteer files (public domain), for the map search (mapsearch.py): the places (cities,
towns, villages, census-designated places), the county subdivisions (New England's towns, townships) and the ZIP Code
Tabulation Areas, each a name or a code with an interior point and a land area. Downloaded once through netfetch.py
into data/raw/_national/census_gazetteer/ and read from there after; a map built with no network and no copy gets no
places in its search (the rest of the search is the map's own names).

  rows(bounds)   [(kind, name, state, lon, lat, land km2)] inside bounds (w, s, e, n): kind "place", "town" or "zip"
"""
import csv, io, os, sys, zipfile

sys.path.insert(0, os.path.dirname(__file__))
from config import NATIONAL

DIR = f"{NATIONAL}/census_gazetteer"
BASE = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2024_Gazetteer/"
FILES = {"place": "2024_Gaz_place_national.zip", "town": "2024_Gaz_cousubs_national.zip",
         "zip": "2024_Gaz_zcta_national.zip"}


def _zip(kind):
    """The file's local copy, downloaded the first time (None when it can't be: no network and no copy)."""
    path = f"{DIR}/{FILES[kind]}"
    if os.path.exists(path):
        return path
    import netfetch
    os.makedirs(DIR, exist_ok=True)
    try:
        r = netfetch.fetch("GET", BASE + FILES[kind], timeout=300,
                           headers={"User-Agent": "stream-analysis/0.1 (personal GIS project)"},
                           ok=lambda r: r.status_code == 200 and r.content[:2] == b"PK")
    except RuntimeError as e:
        print(f"NOTE: Census gazetteer {kind}: {e}; the map search has no {kind} names", flush=True)
        return None
    with open(path + ".tmp", "wb") as f:
        f.write(r.content)
    os.replace(path + ".tmp", path)
    return path


def _read(kind):
    path = _zip(kind)
    if not path:
        return []
    with zipfile.ZipFile(path) as z:
        name = [n for n in z.namelist() if n.endswith(".txt")][0]
        text = z.read(name).decode("latin-1")
    rd = csv.DictReader(io.StringIO(text), delimiter="\t")
    rd.fieldnames = [c.strip() for c in rd.fieldnames]
    return list(rd)


_cache = {}


def rows(bounds):
    """[(kind, name, state, lon, lat, land km2)] of the three files inside bounds (w, s, e, n)."""
    w, s, e, n = bounds
    out = []
    for kind in FILES:
        if kind not in _cache:
            _cache[kind] = _read(kind)
        for r in _cache[kind]:
            try:
                lat, lon = float(r["INTPTLAT"]), float(r["INTPTLONG"])
            except (KeyError, ValueError):
                continue
            if not (w <= lon <= e and s <= lat <= n):
                continue
            km2 = float(r.get("ALAND_SQMI") or 0) * 2.589988
            if kind == "zip":
                out.append((kind, r["GEOID"].strip(), "", lon, lat, km2))
            else:
                out.append((kind, r["NAME"].strip(), r["USPS"].strip(), lon, lat, km2))
    return out


if __name__ == "__main__":
    # download the three files now (python gazetteer.py), and count what a box would get: gazetteer.py w s e n
    b = tuple(map(float, sys.argv[1:5])) if len(sys.argv) >= 5 else (-180, -90, 180, 90)
    from collections import Counter
    print(Counter(r[0] for r in rows(b)))
