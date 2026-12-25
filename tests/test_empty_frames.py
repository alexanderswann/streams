"""An empty frame is "nothing there", never a stop (w_nc's 06_map on the laptop, 2026-12-02: every box's
buried_reaches.gpkg was empty, and draw_through stopped on shapely.points([])). Run:
    .venv/bin/python tests/test_empty_frames.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np, shapely, geopandas as gpd
from geomutil import xy_points

# the frame draw_through reads the buried reaches from, with no rows (the files there, all empty)
empty = gpd.GeoDataFrame({"area_km2": []}, geometry=[], crs=26917)
try:
    shapely.points([g_.coords[-1][:2] for g_ in empty.geometry.values])
    raise AssertionError("shapely.points([]) no longer stops: the guard may be dropped, but keep the test")
except ValueError:
    pass                                            # the failure as it was

p = xy_points(g_.coords[-1][:2] for g_ in empty.geometry.values)
assert p.shape == (0,), p.shape
t = shapely.STRtree(p)
assert len(t.query(shapely.Point(0, 0), predicate="dwithin", distance=80)) == 0

# with rows, the same points as before: last vertex, x and y only (3D lines too)
lines = gpd.GeoSeries([shapely.LineString([(0, 0, 5), (1, 2, 6)]), shapely.LineString([(3, 3), (4, 5)])])
q = xy_points(g_.coords[-1][:2] for g_ in lines.values)
assert q.shape == (2,) and [(g.x, g.y) for g in q] == [(1.0, 2.0), (4.0, 5.0)] and not shapely.has_z(q).any()
assert shapely.equals(q, shapely.points([g_.coords[-1][:2] for g_ in lines.values])).all()

# readers whose source has rows in the box and none that may be used (kenai_test's 05_score, 2026-12-25: the Water Quality
# Portal's 94 fish rows there are an estuary's and a lake's): no samples, never a stop
os.environ.setdefault("AREA", "la")
import tempfile
import pandas as pd
import benthic, config, flowstats, gbiffish, netfetch, wqpfish
config.CRS = wqpfish.CRS = gbiffish.CRS = 26911
box, everywhere = (-118.2, 34.2, -118.1, 34.3), shapely.box(-1e7, -1e7, 1e7, 1e7)
d = tempfile.mkdtemp(prefix="empty_frames_")
pd.DataFrame(dict(OrganizationIdentifier="X", ActivityStartDate="2015-07-01", MonitoringLocationIdentifier=["a", "b"],
                  SubjectTaxonomicName="Oncorhynchus mykiss", BiologicalIntentName=["", "Tissue"])).to_csv(f"{d}/r.csv", index=False)
pd.DataFrame(dict(MonitoringLocationIdentifier=["a", "b"], MonitoringLocationName="n", MonitoringLocationTypeName=["Estuary", "River/Stream"],
                  LatitudeMeasure=34.25, LongitudeMeasure=-118.15)).to_csv(f"{d}/s.csv", index=False)
benthic.cells, wqpfish.fetch = (lambda b: [b]), (lambda c: (f"{d}/r.csv", f"{d}/s.csv"))
g = wqpfish.samples(box, everywhere)
assert len(g) == 0 and {"org", "water", "year", "species", "trout"} <= set(g.columns), g

gbiffish.taxon_keys = lambda: {"trout": 1}
netfetch.fresh_copy = lambda tag, days: [dict(datasetKey="k", species="Salmo nemo", year=2015, decimalLatitude=34.25,
                                              decimalLongitude=-118.15, basisOfRecord="HUMAN_OBSERVATION")]
gbiffish._dataset_titles = lambda keys: {"k": "A survey"}
wqpfish.common_name = lambda s: ""                    # (no fish by that name)
g = gbiffish.records(box, everywhere)
assert len(g) == 0 and {"kind", "water", "year", "species", "full", "label"} <= set(g.columns), g

got = {}
netfetch.last_good = lambda tag, fetch, what: [dict(id=1, code="1", name="a gauge", location=dict(coordinates=[-118.15, 34.25]), statistics=[])]
flowstats.join_points = lambda g, v2: pd.DataFrame(dict(arc_id=g.arc_id, comid=0))
flowstats._write = lambda t, p: got.__setitem__(os.path.basename(p), len(t))
flowstats.read_gagestats({}, dict(bbox=box, outline=shapely.box(*box), v2=None, gauge_sites=set(), out=d))
assert got == {"gagestats_sites.csv.gz": 1, "gagestats_stats.csv.gz": 0}, got
print("test_empty_frames: ok")
