"""USGS's springs and sinks beside the national map's (NHD) springs layer: data/usgs_springs.csv (tools/sciencebase/springs.py makes it from
the releases the user saved): 106 groundwater springs beside the upper Snake River, the springs of the western Smokies' dye traces, those of
Shenandoah National Park, and the places where a creek of Tennessee's karst loses all its water into the ground. NHD had 5 of the 156
springs within 1,000 ft (2026-12-29).

add(springs, crs, within): NHD's springs (gnis_name, geometry) and USGS's inside `within`, with `tip`, the words the map shows. A spring
both have (SAME_M) is drawn once, at USGS's place."""
import os
import geopandas as gpd, pandas as pd

TABLE = f"{os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}/data/usgs_springs.csv"
SAME_M = 60.0            # NHD's springs are drawn from 1:24,000 maps: good to about 40 ft, and the older field points to 100


def tip(name, kind=None, note=None):
    """The words of one point: NHD's has a name or none; USGS's has its kind and what was seen there."""
    name = name if isinstance(name, str) else ""
    if kind is None:
        return f"{name} (spring, NHD)" if name else "Spring or seep (NHD)"
    note = note if isinstance(note, str) else ""
    if kind == "sink":
        return f"Sinking creek: {note} (USGS)"
    return f"{name or 'Spring'}{f': {note}' if note else ''} (USGS)"


def add(springs, crs, within, table=TABLE):
    out = springs.assign(tip=[tip(n) for n in springs.gnis_name])
    if not os.path.exists(table):
        return out
    t = pd.read_csv(table)
    g = gpd.GeoDataFrame(t, geometry=gpd.points_from_xy(t.lon, t.lat), crs=4326).to_crs(crs)
    g = g[g.within(within)].reset_index(drop=True)
    if not len(g):
        return out
    s = g[g.kind.eq("spring")]
    if len(s) and len(out):
        out = out[~out.geometry.to_crs(crs).distance(s.geometry.union_all()).le(SAME_M)]
    new = gpd.GeoDataFrame(dict(gnis_name=g.name, tip=[tip(*r) for r in zip(g.name, g.kind, g.note)]), geometry=g.geometry, crs=crs)
    return gpd.GeoDataFrame(pd.concat([out, new], ignore_index=True), crs=crs)
