"""Sources that are stored for a map and not drawn, beside agencystore.py's ArcGIS layers (follow-up falls-barriers-3):
  418  OSM features 02f leaves out (gorge/canyon, gorge-named valleys, unnamed rapids, potholes/punch bowls), from
       local Geofabrik state extracts in OSM_DIR (no server is asked);
  425  RiverBrain's public map markers for the map's box (robots.txt allows them; no licence, so stored only).
Both go to <SHARED>/store/ with a manifest line.   AREA=<area> python storesources.py"""
import csv, json, os, re, time
import geopandas as gpd
import shapely
import osmium
from config import *
import sources
import netfetch
from geomatch import UA

OSM_DIR = os.environ.get("OSM_DIR", "/Volumes/Extreme/Claude/osm")
STORE = f"{SHARED}/store"
STATE = dict(AK="alaska", AL="alabama", CA="california", CT="connecticut", DE="delaware", GA="georgia", ID="idaho",
             MA="massachusetts", MD="maryland", MT="montana", NC="north-carolina", NH="new-hampshire", NJ="new-jersey",
             NV="nevada", NY="new-york", OH="ohio", OR="oregon", PA="pennsylvania", RI="rhode-island",
             SC="south-carolina", TN="tennessee", VA="virginia", VT="vermont", WA="washington", WV="west-virginia",
             WY="wyoming")
NAME = re.compile(r"(?i)\b(gorge|glen|flume|narrows|pothole|punch ?bowl|chasm)s?\b")


def wanted(t):
    n = t.get("name", "")
    if t.get("natural") in ("gorge", "canyon") or t.get("waterway") == "rapids":
        return True
    if t.get("natural") == "valley" and NAME.search(n):
        return True
    return bool(re.search(r"(?i)pothole|punch ?bowl", n)) and ("natural" in t or "waterway" in t)


def osm_rows(path):
    """[(id, lon, lat, tags)] of the wanted nodes and ways (a way at its middle node) of one extract, two passes."""
    nodes, ways = [], []
    keys = osmium.filter.KeyFilter("natural", "waterway", "name")
    for o in osmium.FileProcessor(path, osmium.osm.NODE | osmium.osm.WAY).with_filter(keys):
        t = dict(o.tags)
        if not wanted(t):
            continue
        if o.is_node():
            nodes.append((f"node/{o.id}", o.location.lon, o.location.lat, t))
        else:
            ways.append((f"way/{o.id}", o.nodes[len(o.nodes) // 2].ref, t))
    loc = {}
    if ways:
        ids = osmium.filter.IdFilter({w[1] for w in ways})
        for o in osmium.FileProcessor(path, osmium.osm.NODE).with_filter(ids):
            loc[o.id] = (o.location.lon, o.location.lat)
    return nodes + [(i, *loc[r], t) for i, r, t in ways if r in loc]


def keep(row, url, layer, n, geometry):
    man = f"{STORE}/manifest.csv"
    new = not os.path.exists(man)
    with open(man, "a", newline="") as m:
        w = csv.writer(m)
        if new:
            w.writerow(["row", "url", "layer", "features", "fields", "geometry", "read"])
        w.writerow([row, url, layer, n, "", geometry, time.strftime("%Y-%m-%d")])


def main():
    os.makedirs(STORE, exist_ok=True)
    states = set(sources.pick("gnis_states", AREA, WORKED_OUT.get("gnis_states", AREA_STATES))) | set(AREA_STATES)
    boxes = gpd.GeoSeries([shapely.box(*R["bbox"]) for R in REGIONS.values()], crs=CRS)
    W, S, E, N = gpd.GeoSeries([boxes.union_all().envelope.segmentize(1000)], crs=CRS).to_crs(4326).total_bounds
    out, seen, missing = [], set(), []
    for st in sorted(states):
        path = f"{OSM_DIR}/{STATE.get(st, st)}-latest.osm.pbf"
        if not os.path.exists(path):
            missing.append(st)
            continue
        for i, x, y, t in osm_rows(path):
            if W <= x <= E and S <= y <= N and i not in seen:
                seen.add(i)
                out.append(dict(type="Feature", geometry=dict(type="Point", coordinates=[x, y]), properties=dict(id=i, **t)))
    if missing:
        print(f"OSM: no extract for {', '.join(missing)} in {OSM_DIR}; not read there")
    if len(missing) < len(states):
        with open(f"{STORE}/418_osm_gorges_rapids.geojson", "w") as f:
            json.dump(dict(type="FeatureCollection", features=out), f)
        keep(418, "Geofabrik state extracts (local)", "osm_gorges_rapids", len(out), "Point")
        print(f"OSM gorges, rapids, potholes: {len(out)}")
    try:
        r = netfetch.get("https://riverbrain.com/map/markers", headers=UA, timeout=90,
                         params=dict(sw_lat=round(S, 5), sw_lng=round(W, 5), ne_lat=round(N, 5), ne_lng=round(E, 5)))
        r.raise_for_status()
        n = sum(len(v.get("markers", [])) for v in r.json()["layers"].values())
        with open(f"{STORE}/425_riverbrain_markers.json", "w") as f:
            f.write(r.text)
        keep(425, "https://riverbrain.com/map/markers", "riverbrain_markers", n, "json")
        print(f"RiverBrain markers: {n}")
    except Exception as e:  # noqa: BLE001 (any network or service failure: the stored copy, if any, stays)
        print(f"NOTE: RiverBrain markers could not be fetched ({str(e)[:120]})")


if __name__ == "__main__":
    main()
