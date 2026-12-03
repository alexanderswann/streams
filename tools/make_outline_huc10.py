"""An area outline from whole WBD HUC10 watersheds (2026-12-02, for the Kenai map).

    ../.venv/bin/python make_outline_huc10.py <area> <out.geojson> <huc10 or prefix>[,...] [--drop huc10,...]

Each argument is a 10-digit HUC10 or a shorter prefix (every HUC10 under it); --drop leaves some out. The union of the
watersheds is written in lon/lat as one Feature with properties.area, like the other outlines: its edge follows the
drainage divides, so no river flows in across it. Shapes come from the National Map's WBD service (layer 5, HUC10),
asked with maxAllowableOffset (the full shapes time out), through netfetch.
"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import netfetch
import shapely
from shapely.geometry import shape, mapping

URL = "https://hydro.nationalmap.gov/arcgis/rest/services/wbd/MapServer/5/query"
OFFSET = 0.0003          # degrees (about 30 m): the edge is simplified this much


def huc10s(prefixes):
    where = " OR ".join(f"huc10 LIKE '{p}%'" for p in prefixes)
    r = netfetch.fetch("GET", URL, params=dict(where=where, outFields="huc10,name,areasqkm", returnGeometry="true",
                                               maxAllowableOffset=OFFSET, outSR=4326, f="geojson"),
                       timeout=120, ok=lambda r: r.status_code == 200 and "features" in r.json())
    return r.json()["features"]


def main(a):
    drop = set()
    if "--drop" in a:
        i = a.index("--drop"); drop = set(a[i + 1].split(",")); del a[i:i + 2]
    area, out, codes = a[0], a[1], a[2].split(",")
    feats = [f for f in huc10s(codes) if f["properties"]["huc10"] not in drop]
    for f in sorted(feats, key=lambda f: f["properties"]["huc10"]):
        p = f["properties"]
        print(f"  {p['huc10']}  {p['name']:32s} {p['areasqkm']:9.1f} km2")
    u = shapely.union_all([shape(f["geometry"]) for f in feats]).buffer(0)
    parts = list(u.geoms) if u.geom_type == "MultiPolygon" else [u]
    print(f"{len(feats)} watersheds, {len(parts)} piece(s), {sum(f['properties']['areasqkm'] for f in feats):,.0f} km2 by the service")
    with open(out, "w") as f:
        json.dump({"type": "FeatureCollection", "name": area,
                   "features": [{"type": "Feature", "properties": {"area": area}, "geometry": mapping(shapely.set_precision(u, 1e-5))}]}, f, separators=(",", ":"))


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(sys.argv[1:])