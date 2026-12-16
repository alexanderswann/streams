"""Store every ArcGIS layer of the agency inventory that no reader maps (follow-up falls-barriers-2, 2026-12-10; the
user's rule "everything means every source": a source is read and stored, the map shows only what has a use).
Per area: each listed layer (a FeatureServer/MapServer layer URL, a service URL whose layers are all taken, or a
sharing item page resolved to its service) is read once for the area's lon/lat box, a page a second (geomatch.esri,
netfetch's dated last good copy when offline), all fields, and kept as <SHARED>/store/<row>_<layer>.geojson with a line
in <SHARED>/store/manifest.csv (row, url, layer name, features, fields, geometry type, date). A layer is read only
where the area reaches into the layer's state (config GNIS_STATES), so a new area needs no list.
  AREA=<area> python agencystore.py <rows.csv>      rows.csv: columns row, state, url (more columns are ignored)
"""
import csv, json, os, re, signal, sys, time
import geopandas as gpd
import shapely
from config import *
import sources
import netfetch
from geomatch import esri, UA

STORE = f"{SHARED}/store"
GNIS_STATES = set(sources.pick("gnis_states", AREA, WORKED_OUT.get("gnis_states", AREA_STATES))) | set(AREA_STATES)
boxes = gpd.GeoSeries([shapely.box(*R["bbox"]) for R in REGIONS.values()], crs=CRS)
W, S, E, N = gpd.GeoSeries([boxes.union_all().envelope.segmentize(1000)], crs=CRS).to_crs(4326).total_bounds


def _json(url, **params):
    r = netfetch.get(url, headers=UA, timeout=60, params=dict(f="json", **params))
    return r.json()


def layers_of(url):
    """[(layer url, name)] for a layer, a service or a sharing item."""
    u = url.split(" ; ")[0].split(" (")[0].strip()
    m = re.search(r"arcgis\.com/(?:home/item\.html\?id=|sharing/rest/content/items/)([0-9a-f]{32})", u)
    if m:
        item = _json(f"https://www.arcgis.com/sharing/rest/content/items/{m.group(1)}")
        if not item.get("url") or item.get("type") not in ("Feature Service", "Map Service"):
            return []
        u = item["url"]
    u = u.split("?")[0].rstrip("/")
    if re.search(r"/(?:Feature|Map)Server/\d+$", u):
        return [(u, u.rsplit("/", 2)[-2])]
    if re.search(r"/(?:Feature|Map)Server$", u):
        j = _json(u)
        return [(f"{u}/{l['id']}", l.get("name", str(l["id"]))) for l in j.get("layers", [])]
    return []


def main(rows_csv):
    os.makedirs(STORE, exist_ok=True)
    man = f"{STORE}/manifest.csv"
    seen = set()
    if os.path.exists(man):
        with open(man) as f:
            seen = {(r["row"], r["url"]) for r in csv.DictReader(f) if not r["read"].startswith("failed")}   # a failed layer is asked again
    out = open(man, "a", newline="")
    wr = csv.writer(out)
    if not seen:
        wr.writerow(["row", "url", "layer", "features", "fields", "geometry", "read"])
    with open(rows_csv) as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        st = r["state"]
        if st != "US" and st not in GNIS_STATES:
            continue
        try:
            lays = layers_of(r["url"])
        except Exception as e:  # noqa: BLE001
            print(f"row {r['row']}: {str(e)[:120]}; layers not listed")
            continue
        netfetch.wait(1.0, r["url"])
        for url, name in lays:
            if (r["row"], url) in seen:
                continue
            try:
                signal.signal(signal.SIGALRM, lambda *a: (_ for _ in ()).throw(TimeoutError("no answer within 15 minutes")))
                signal.alarm(900)           # a layer that hangs is written down as failed, not waited for (2026-12-10: 1 h)
                g = esri(url, (W, S, E, N), "*", pause=1.0)
                signal.alarm(0)
                n = len(g)
                if n:
                    g.to_file(f"{STORE}/{r['row']}_{re.sub(r'[^A-Za-z0-9]+', '_', name)[:40]}.geojson", driver="GeoJSON")
                wr.writerow([r["row"], url, name, n, ";".join(c for c in g.columns if c != "geometry")[:400],
                             g.geom_type.iat[0] if n else "", time.strftime("%Y-%m-%d")])
                out.flush()
                print(f"row {r['row']}: {name}: {n} features")
            except Exception as e:  # noqa: BLE001 (a layer that cannot be read: kept on the manifest as failed)
                signal.alarm(0)
                wr.writerow([r["row"], url, name, "", str(e)[:200].replace("\n", " "), "", "failed " + time.strftime("%Y-%m-%d")])
                out.flush()
                print(f"row {r['row']}: {name}: FAILED {str(e)[:120]}")
    out.close()


if __name__ == "__main__":
    main(sys.argv[1])
