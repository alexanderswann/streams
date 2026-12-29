"""StreamNet's yearly counts (troutdata._streamnet_counts): a trend is a record of the latest year that counted a fish, along its
whole stretch; salmon and steelhead are the species filter's, a trout or char a trout record, hatchery fish alone no wild
trout, an angler's catch no survey, a count of none no record."""
import os, sys
os.environ.setdefault("AREA", "or_cascades")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, pandas as pd
from shapely.geometry import LineString, MultiLineString, Point
import troutdata as T

p = T._area_u.representative_point()
line = lambda a, b, y=0: LineString([(p.x + a * 1000, p.y + y), (p.x + b * 1000, p.y + y)])
def trend(i, sp, cat="Spawner Counts", geom=None, prod="Natural", run="N/A", typ="Total live fish", name="Clear Creek", by="ODFW"):
    return dict(TrendID=i, StreamName=name, Species=sp, Run=run, Production=prod, DataCategory=cat, Type_=typ, CompiledBy=by, geometry=geom or line(0, 5, i))
rows = [trend(1, "Chinook salmon", "Redd Counts", run="Spring", typ="Redd count"), trend(2, "Steelhead", "Redd Counts", run="Winter", typ="Redds per mile"),
        trend(3, "Bull trout", "Redd Counts", typ="Redd count"), trend(4, "Coastal cutthroat trout", "Dam / Weir Counts", Point(p.x, p.y + 9), prod="Hatchery"),
        trend(5, "Rainbow trout", "Freshwater Harvest", typ="Freshwater sport"), trend(6, "Coho salmon"), trend(7, "Speckled dace", "Fish Counts"),
        trend(8, "Mixed salmon"), trend(9, "Chum salmon", geom=MultiLineString([line(0, 20, 9), line(30, 31, 9)])), trend(10, "Coho salmon", "Hatchery Returns", prod="Hatchery"),
        trend(11, "Brook trout", "Fish Counts"), trend(12, "Pink salmon", "Freshwater Harvest", typ="Freshwater treaty")]
years = {"1": [(1998, 12), (2015, 34), (2016, 0)], "2": [(2012, 1.26)], "3": [(2017, 40)], "4": [(2014, 1200)], "5": [(2011, 88)], "6": [(1999, 0)], "7": [(1994, 3)],
         "8": [(2009, 5)], "9": [(2006, 7)], "10": [(2020, 900)], "12": [(2003, 6)]}          # (11: no count since 1990)
g = gpd.GeoDataFrame(rows, crs=T.CRS)
T.fetch = lambda key, *a, **k: g if key == "streamnet_trends_1" else g[:0]
T._trend_years = lambda ids: years
for x in (T._fish, T._sal_ev):
    x.clear()
ev = pd.concat(T._streamnet_counts()[0])
got = set(zip(ev.kind, ev.year, ev.trout, ev.wild_brook, ev.label))
assert got == {("ODFW survey", 2017, True, False, "ODFW redd count 2017: bull trout (40 redds) (StreamNet)"),
               ("stocking (fish in a ODFW count)", 2014, True, False, "ODFW count at a dam or weir 2014: hatchery coastal cutthroat trout (1,200 fish) (StreamNet)"),
               ("angler catch", 2011, True, False, "ODFW anglers' catch 2011: rainbow trout (88 fish) (StreamNet)")}, sorted(got)
sal = pd.concat(T._sal_ev)
assert set(sal.label) == {"ODFW redd count 2015: spring Chinook salmon (34 redds); counted 1998-2016 (StreamNet)", "ODFW redd count 2012: winter steelhead (1.3 redds a mile) (StreamNet)",
                          "ODFW spawner count 2006: chum salmon (7 fish) (StreamNet)", "ODFW count of fish back at the hatchery 2020: hatchery coho salmon (900 fish) (StreamNet)",
                          "ODFW commercial or treaty catch 2003: pink salmon (6 fish) (StreamNet)"}
assert sal.label.str.contains("chum").sum() == 4            # (20 km in three points, 1 km in one)
f = pd.concat(T._fish)
assert {"speckled dace", "bull trout", "chinook salmon"} <= set(f.species) and not f.species.str.contains("mixed").any() and f.year.notna().all()
print("test_streamnet_counts: ok")
