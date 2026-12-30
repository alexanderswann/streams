"""The standing check of what the maps call closed to entry (audit/scripts/closed_land.py): an official access point, a state's own stocking,
a public road or a kept trail inside it shows, and fails unless data/closed_known.csv explains it. On made-up places."""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "audit", "scripts"))
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import LineString, Point, box
import closed_land as K

CRS = 26917
line = lambda *c: LineString(c)
G = lambda geoms, **k: gpd.GeoDataFrame(k, geometry=list(geoms), crs=CRS)
area = lambda t, g: (dict(place="", t=t, s="PAD-US", u="https://x"), g, 12.2)
base, empty = area("Listed as closed: a base", box(0, 0, 10000, 10000)), area("Listed as closed: a base with no creek", box(50000, 0, 60000, 10000))
reaches = G([line((1000, 1000), (5000, 1000)), line((1000, 8000), (5000, 8000)), line((-5000, 1000), (-1000, 1000))], sid=["a", "b", "c"], name=["Mill Creek", "Oak Creek", "Mill Creek"],
            shut=["x", "x", None], trout_stocked=[np.nan] * 3)
find = lambda r=reaches, **k: K.findings(r, [base, empty], **k)
kinds = lambda f: [(x[0], x[1]) for x in f]
assert find() == []
# an agency's access point inside; not OpenStreetMap's, one outside, one at the fence, nor one in an area where the map marks nothing
pts = G([Point(2000, 2000), Point(2000, 2000), Point(-500, 0), Point(5, 5000), Point(55000, 5000)], name=["Boat ramp"] + ["x"] * 4, source=["NCWRC", "OSM", "NCWRC", "NCWRC", "USFS"])
assert kinds(find(access=[pts, None])) == [("access", "Boat ramp (NCWRC)")]
assert ("access", "x (USFS)") in kinds(find(access=[pts], others=[Point(52000, 5000)]))              # a closed lake there makes it one to check
# a through road open to cars, and how much closed creek lies beside it; not a gated one, a lane, a short piece; once, though two layers draw it
roads = G([line((-1000, 1020), (11000, 1020)), line((-1000, 5000), (11000, 5000)), line((-1000, 6000), (11000, 6000)), line((3000, 9900), (3000, 11000))],
          name=["Old Highway", "Gated Road", "Lane", "Short Road"], highway=["secondary", "tertiary", "service", "primary"], cls=["paved", "bike", "dirt", "paved"])
other = G([line((-1000, 1060), (11000, 1060))], name=["Old Highway"], highway=["secondary"])
f = find(roads=[roads, other])
assert kinds(f) == [("road", "Old Highway")] and abs(f[0][2] - 9975.6 / K.MI) < .01 and abs(f[0][3] - 4000 / K.MI) < .01, f
# a trail somebody keeps, not one that is closed or only drawn
trails = G([line((0, 8200), (9000, 8200))] * 3, name=["Long Trail", "Shut Trail", "A path"], official=["A club", "A club", None], closed=[False, True, False])
f = find(trails=trails)
assert kinds(f) == [("trail", "Long Trail")] and f[0][3] == 0
# a state's own line on a closed creek; a list that only names the creek is none, but a table that still says so is
water = lambda some: G([line((-5000, 1000), (9000, 1000)).buffer(25)], prog=["NC:HS"], Name=["Mill Creek"], note=["stocked"], somewhere=[some])
assert kinds(find(water=water(False))) == [("stocking", "Mill Creek (NC:HS, its line): stocked")] and find(water=water(True)) == []
still = reaches.assign(trout_stocked=[2026.0, np.nan, 2026.0])
assert kinds(find(still, water=water(True))) == [("said", "Mill Creek")] and kinds(find(still.drop(columns="shut"), water=water(True))) == []      # (a build from before the marks)
assert kinds(find(still, water=water(False))) == [("stocking", "Mill Creek (NC:HS, its line): stocked")]
# explained or not
known = pd.DataFrame([dict(map="m", kind="road", name="Old Highway", why="a public road")])
d = K.explained([("m", *x) for x in find(roads=[roads], trails=trails)] + [("n", *x) for x in find(roads=[roads])], known)
assert d.why.tolist() == ["a public road", "", ""] and list(d.columns) == K.COLS and K.explained([], known).empty

k = pd.read_csv(K.KNOWN, dtype=str)
assert list(k.columns) == ["map", "kind", "name", "why"] and k.notna().all().all() and not k.duplicated(["map", "kind", "name"]).any()
assert k["map"].isin(K.NAMES).all() and k.kind.isin(["access", "stocking", "road", "trail"]).all()        # (a creek "said" to be stocked is never explained: it is a fault)
sh = open(os.path.join(HERE, "..", "audit", "scripts", "run_all.sh"), encoding="utf-8").read()
assert re.search(r"closed_land\.py \$\{=AUDIT_AREAS\} .*failed\+=closed_land", sh)
print("test_closed_land_check: ok")
