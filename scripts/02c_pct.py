"""The area's long-distance trail for the maps (config.py `long_trail`: the Pacific Crest Trail in LA, the
Appalachian Trail in North Georgia and at Lexington, the Long Trail in Vermont): the ways of its OSM hiking route
relations (LA: ref=PCT, named like "PCT - California Section D"), clipped to a box around all study areas with room
to spare, so the trail runs off the edge of the map rather than stopping short. No REGION needed.

Writes data/raw/<area>/_shared/pct.gpkg (the name is from when there was only the PCT): one line per OSM way, with
the section relation it belongs to. An area with several trails (config.py's long_trail as a list: western North
Carolina's Mountains-to-Sea Trail and Appalachian Trail) gets each trail's ways in turn, with a `trail` column naming
the trail each belongs to."""
import time, requests, geopandas as gpd, pandas as pd, shapely
from config import REGIONS, CRS, SHARED, LONG_TRAILS, AREA
if not LONG_TRAILS:
    raise SystemExit(f"{AREA}: no long-distance trail listed in config.py; nothing to do")

PAD_M = 60000
area = gpd.GeoSeries([shapely.box(*v["bbox"]) for v in REGIONS.values()], crs=CRS).union_all().envelope.buffer(PAD_M)
W, S, E, N = gpd.GeoSeries([area], crs=CRS).to_crs(4326).total_bounds
import netfetch     # the public Overpass mirrors in turn; when they can't be read, the last good copy
import re


def one_trail(NAME, REF, NAME_RE):
    q = f"""[out:json][timeout:300];
(relation["route"="hiking"]["ref"="{REF}"]({S},{W},{N},{E});
 relation["route"="hiking"]["name"~"{NAME_RE}",i]({S},{W},{N},{E}););
rel._["route"="hiking"]->.r;
.r out body;
way(r.r)({S},{W},{N},{E});
out geom;"""     # (the query's text keys its last good copy: kept exactly as it was)
    els = netfetch.last_good(f"overpass-trail-{netfetch.key(q)}", lambda: netfetch.overpass(q, tries=6, read=600),
                             f"{NAME} (OpenStreetMap)")

    rels = [e for e in els if e["type"] == "relation"]
    section = {}
    for rel in rels:   # section relations list their ways; the PCT super-relation lists the sections
        for m in rel.get("members", []):
            if m["type"] == "way":
                section.setdefault(m["ref"], rel["tags"].get("name", NAME))
    feats = [{"type": "Feature", "properties": {"osm_id": e["id"], "section": section.get(e["id"]),
                                                "name": e.get("tags", {}).get("name")},
              "geometry": {"type": "LineString", "coordinates": [[p["lon"], p["lat"]] for p in e["geometry"]]}}
             for e in els if e["type"] == "way" and len(e.get("geometry", [])) >= 2]
    pct = gpd.GeoDataFrame.from_features(feats, crs=4326)
    # only the trail itself: a side trail that carries its ref (the Arkaquah Trail is tagged ref=AT) is left out
    pct = pct[[bool(re.search(NAME_RE, str(s_), re.I)) or s_ is None for s_ in pct.section]]
    print("relations:", sorted({(x["tags"].get("name"), x["tags"].get("ref")) for x in rels}, key=str))
    print("ways", len(pct), "| km", round(pct.to_crs(CRS).length.sum() / 1000, 1))
    print(pct.groupby("section", dropna=False).size().to_string())
    return pct


parts = []
for t in LONG_TRAILS:
    part = one_trail(*t)
    if len(LONG_TRAILS) > 1:
        part["trail"] = t[0]
    parts.append(part)
pct = parts[0] if len(parts) == 1 else gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326)
pct.to_file(f"{SHARED}/pct.gpkg")
