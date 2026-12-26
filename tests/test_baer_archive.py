"""11_context.py's baer_archive(): the yearly sheets of the whole country are left out, a fire's map is asked again when the
service answers with an error page, and what stays unread is named for the publish gate (2026-12-25). No network: the
block is run by itself with a stand-in for netfetch. Run: .venv/bin/python tests/test_baer_archive.py"""
import os, re, sys, tempfile, time
import numpy as np, pandas as pd, geopandas as gpd, shapely, rasterio, rasterio.io
from rasterio.transform import from_origin
from rasterio.windows import from_bounds
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
src = open(f"{R}/11_context.py").read()
block = src[src.index("BAER_SBS = "):src.index("baer_arc = baer_archive()")]
CRS = "EPSG:5070"
sq = lambda x, y, d=900: shapely.box(x, y, x + d, y + d)
feat = lambda oid, name, year, g: {"attributes": {"objectid": oid, "name": name, "beginyear": year},
                                   "geometry": {"rings": [list(map(list, g.exterior.coords))]}}

class Net:
    class NetworkDown(RuntimeError): pass
    class Refused(RuntimeError): pass
    def __init__(self, cat, answers):
        self.cat, self.answers, self.asked, self.notes = cat, {k: list(v) for k, v in answers.items()}, [], []
    def note(self, t): self.notes.append(t)
    def fetch(self, *a, **k):
        if isinstance(self.cat, Exception): raise self.cat
        return type("R", (), {"json": lambda s_: {"features": self.cat}})()
    def get(self, url, params=None, **k):
        oid = int(re.search(r"\[(\d+)\]", params["mosaicRule"]).group(1)); self.asked.append(oid)
        v = self.answers[oid].pop(0)
        if v is None: return type("R", (), {"content": b"<html>error</html>"})()
        w, h = map(int, params["size"].split(",")); x0, y0, x1, y1 = map(float, params["bbox"].split(","))
        with rasterio.io.MemoryFile() as m:
            with m.open(driver="GTiff", height=h, width=w, count=1, dtype="uint8", crs=CRS, transform=from_origin(x0, y1, 30, 30)) as d:
                d.write(np.full((h, w), v, "uint8"), 1)
            return type("R", (), {"content": m.read()})()

def run(net, folder):
    g = dict(netfetch=net, NATIONAL=folder, UA={}, FIRE_SINCE=2016, CRS=CRS, W=0, S=0, E=1, N=1, area_u=sq(0, 0, 9000), os=os, re=re,
             time=type("T", (), {"sleep": staticmethod(lambda s_: None)}), np=np, pd=pd, gpd=gpd, shapely=shapely, rasterio=rasterio,
             from_origin=from_origin, from_bounds=from_bounds, baer=gpd.GeoDataFrame(),
             SEV={"Very Low or Unburned": .15, "Low": .4, "Moderate": .75, "High": 1.0})
    exec(block, g); q = g["baer_archive"](); return q, g["baer_missing"]

bad = 0
def chk(name, ok):
    global bad; bad += not ok; print("ok   " if ok else "FAIL ", name)
cat = [feat(1, "BAER_SBS_2021", 2021, sq(0, 0, 9000)), feat(2, "CALDOR_sbs", 2021, sq(900, 900)), feat(3, "DIXIE_sbs", 2021, sq(3000, 3000))]
with tempfile.TemporaryDirectory() as t:
    n = Net(cat, {2: [None, 4], 3: [None, None, None]}); q, miss = run(n, t)
    chk("the yearly sheet is not asked for", 1 not in n.asked)
    chk("a fire's map is asked again after an error page", n.asked.count(2) == 2 and set(q.fire) == {"Caldor"} and set(q.sev) == {1.0})
    chk("one that stays unread is asked three times, noted and named", n.asked.count(3) == 3 and len(n.notes) == 1 and len(miss) == 1 and "DIXIE" in miss[0]["reason"])
    q, miss = run(Net(RuntimeError("down"), {}), t)
    chk("no list: the kept maps are read, and the gate is told", set(q.fire) == {"Caldor"} and len(miss) == 1 and set(miss[0]) == {"state", "source", "reason"})
    q, miss = run(Net(cat[:2], {}), t)
    chk("a kept map is not downloaded again; all read: nothing named", set(q.fire) == {"Caldor"} and miss == [])
    with rasterio.open(f"{t}/baer_sbs/9.tif", "w", driver="GTiff", height=30, width=30, count=1, dtype="uint8", crs=CRS, transform=from_origin(0, 900, 30, 30)) as d:
        d.write(np.full((30, 30), 3, "uint8"), 1); d.update_tags(name="BAER_SBS_2018", year=2018)
    q, _ = run(Net(RuntimeError("down"), {}), t)
    chk("a sheet kept from before is not read", set(q.fire) == {"Caldor"})
print("test_baer_archive:", "FAIL" if bad else "ok"); sys.exit(bool(bad))
