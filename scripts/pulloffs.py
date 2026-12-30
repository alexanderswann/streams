"""Parking, pull-offs and walk-in points beside a creek that the map's own points (02e_access.py) lack, for 11h_public.py (the
user, 2026-12-28: "on other streams there are public access pulloffs not listed on the map"). Every candidate comes from an
agency or OpenStreetMap; none is guessed from a road that runs near water. Each says why the map lacked it.

  agency's access map   the parking signs of access_maps.geojson (DWR's maps of Buffalo Creek, the upper South River, ...)
  agency's pages        access_points_read.csv: the points DWR's river pages list with coordinates
  DWR's site table      Explore_the_Wild/EDMSCOMBINED_FULLSITE: its boating access and fishing sites that are active and open
  Forest Service        EDW recreation sites by the water: picnic, day use, fishing, boating and swimming sites
  OpenStreetMap         amenity=parking by a named creek, on open public land (02e_access.py takes a lot only in mountain
                        terrain or within 300 m of a trail)
A lot OpenStreetMap marks private, for customers, residents or permit holders is left out, and so is one that stands on
land the records don't show as public: by a creek in a town that is a shop's or a church's lot.
Not read: the Park Service's own parking and overlook points (its server refused, HTTP 403, 2026-12-28); VDOT publishes no pull-off
layer, only its park-and-ride lots (read the same day)."""
import csv, glob, json, os, re
import numpy as np, pandas as pd, geopandas as gpd, shapely

NEAR_M = 100          # a lot this close to the creek is the creek's
SAME_M = 150          # a point the map has this near is the same place (02e_access.py's own rule)
SAME_SITE_M = 300     # and an agency's site this near is one the map has as an access or a trailhead,
SAME_NAME_M = 1000    # or this near under the same name (an agency's two lists put one site up to half a mile apart)
RESERVED = re.compile(r"(?i)permit|staff|employee|faculty|student|resident|customer|private|reserved|tenant|visitor only")
PLAIN = {"river", "creek", "fork", "north", "south", "east", "west", "middle", "branch", "parking", "access", "area", "boat", "boating", "ramp",
         "landing", "hand", "launch", "park", "picnic", "site", "angler", "fishing", "route", "road", "recreation", "public", "upper", "lower",
         "group", "shelter", "family", "canoe", "point", "bridge", "from", "with", "lake"}


def words(name, *waters):
    """the words that make a site's name its own: not the plain ones, nor its water's"""
    w = lambda s: set(re.findall(r"[a-z]{4,}", (s or "").lower().replace("'", "")))
    return w(name) - PLAIN - set().union(*map(w, waters))
def on_map(site, place, d, source):
    """whether a found site is a place the map has already: `place` its card (a place without a name has no "n" there), d the distance in metres"""
    official = source != "OpenStreetMap" and place.get("k") != "parking"
    return d < SAME_M or official and (d < SAME_SITE_M or bool(words(site["name"], site["water"]) & words(place.get("n"), site["water"])))


EDMS = "https://services.dwr.virginia.gov/arcgis/rest/services/Explore_the_Wild/EDMSCOMBINED_FULLSITE/FeatureServer/0"
EDW = "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_InfraRecreationSites_01/MapServer/0"
NOT_PUBLIC = {"private", "customers", "no", "permit", "residents", "employees", "delivery", "members", "military", "agricultural",
              "forestry", "official", "staff", "tenants", "destination", "customer", "students", "school", "resident"}
LAY_BY = {"lay_by", "layby", "street_side", "on_street", "roadside", "pull_off", "pullout"}
COLS = ["name", "kind", "water", "source", "url", "note", "parking", "why"]
s_ = lambda v: re.sub(r"\s+", " ", v).strip() or None if isinstance(v, str) else None


def _gdf(rows, crs):
    d = pd.DataFrame(rows, columns=COLS + ["lon", "lat"]).astype({c: object for c in COLS})
    g = gpd.GeoDataFrame(d.where(d.notna(), None))
    return g.set_geometry(gpd.points_from_xy(g.lon, g.lat), crs=4326).drop(columns=["lon", "lat"]).to_crs(crs)


def agency_maps(path, states):
    out = []
    for f in json.load(open(path))["features"]:
        p = f["properties"]
        if p["kind"] == "parking" and p["st"] in states:
            out.append([f"{p['water']} angler parking", "parking", p["water"], "Virginia DWR", p["url"],
                        f"on DWR's access map of {p['date'][:4]}", True, "only on DWR's access map (a picture, not data)", *f["geometry"]["coordinates"]])
    return out


def agency_pages(path, states):
    rows = csv.DictReader(ln for ln in open(path, encoding="utf-8") if not ln.startswith("#"))
    return [[r["name"], r["atype"], r["water"], r["source"], r["url"], r["note"] or None, True if r["parking"] == "yes" else None,
             "only on DWR's web page of the river", float(r["lon"]), float(r["lat"])] for r in rows if r["st"] in states]


def dwr_sites(get):
    g = get(EDMS, "SiteType,PromotedToThePublic,SiteName,Owner,Website,Active,Waterbody,Ramp_Type,Parking,Warm_Water_Fishing,"
                  "Cold_Water_Fishing,Fishing,Fees_Permit_Required")
    out = []
    for r, p in zip(g.drop(columns="geometry").to_dict("records"), g.geometry.values):
        water = " ".join(str(r.get(c) or "") for c in ("Warm_Water_Fishing", "Cold_Water_Fishing"))
        if r.get("PromotedToThePublic") == "No" or r.get("Active") == "No" or p is None or p.is_empty or not s_(r.get("SiteName")):
            continue
        boat = r.get("SiteType") == "Boating Access"
        if not boat and (r.get("Fishing") != "Yes" or "Lake" in water):          # a lake's site, or no fishing: not a creek's
            continue
        kind = "walk-in access" if not boat else "hand launch" if re.search(r"(?i)hand|cartop|canoe", r.get("Ramp_Type") or "") else "boat ramp"
        url = s_(r.get("Website"))
        out.append([s_(r["SiteName"]), kind, s_(r.get("Waterbody")), "Virginia DWR",
                    url if url and url.startswith("http") else "https://dwr.virginia.gov/boating/access/", None,
                    True if r.get("Parking") == "Yes" else None, "in DWR's site table, which the map doesn't read", p.x, p.y])
    return out


def forest_sites(get):
    want = {"PICNIC SITE": "picnic site", "GROUP PICNIC SITE": "picnic site", "DAY USE AREA": "day use area", "FISHING SITE": "walk-in access",
            "BOATING SITE": "hand launch", "SWIMMING SITE": "swimming site", "OBSERVATION SITE": "observation site"}
    g = get(EDW, "site_name,public_site_name,site_subtype,recarea_status", "development_status='EXISTING'")
    return [[(s_(r.get("public_site_name")) or s_(r.get("site_name")) or "Forest Service site").title(), want[r["site_subtype"]], None, "USFS",
             "https://www.fs.usda.gov/gwj", None, True, "the map reads only the Forest Service's fishing, boating and trailhead sites", p.x, p.y]
            for r, p in zip(g.drop(columns="geometry").to_dict("records"), g.geometry.values)
            if r.get("site_subtype") in want and not re.search(r"(?i)closed", r.get("recarea_status") or "")]


def osm_lots(folder):
    out, seen = [], set()
    for path in sorted(glob.glob(f"{folder}/access_osm_*.json")):
        if "cycleway" in path:
            continue
        for e in json.load(open(path)):
            t = e.get("tags") or {}
            if t.get("amenity") != "parking" or (e["type"], e["id"]) in seen:
                continue
            seen.add((e["type"], e["id"]))
            c = e.get("center") or e
            if "lon" not in c or t.get("access", "yes") in NOT_PUBLIC or t.get("parking") in ("underground", "multi-storey", "rooftop") or \
                    RESERVED.search(t.get("name") or ""):
                continue
            lay = t.get("parking") in LAY_BY
            out.append([s_(t.get("name")) or ("Pull-off" if lay else "Parking"), "parking", None, "OpenStreetMap",
                        f"https://www.openstreetmap.org/{e['type']}/{e['id']}", None if t.get("fee") != "yes" else "fee", True,
                        "a lot not in mountain terrain nor within 300 m of a trail", c["lon"], c["lat"]])
    return out
