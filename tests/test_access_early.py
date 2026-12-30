"""The early steps' side of the access sites (02e_access.py's sources, 08_hike.py's starts): a closed site stays on the map with its status, codes
are read as their words, a plan is no access site, "No Closure" is no closure, and no route starts at a site that is closed but for a season."""
import os, sys
import geopandas as gpd, numpy as np, pandas as pd, shapely
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import accesspoints as P, accesssites as S, accesstable as T

# ---- the words of a status ----
assert T._closed("Closed for repairs") == "closed for repairs" and T._closed("Not open") == "not open" and T._closed("Seasonal")
assert T._closed("No Closure") is None and T._closed("None") is None and T._closed("Open") is None and T._closed(None) is None
assert P._shut("CLOSED") == "closed" and P._shut("OPEN") is None and P._shut("NON-NCWRC") is None and P._shut("No closure") is None and P._shut(None) is None

# ---- Washington's and Oregon's codes ----
one = lambda key: next(s for s in T.SOURCES if s["key"] == key)
get = lambda key, r, f: one(key)[f](r) if callable(one(key)[f]) else one(key)[f]
wa = lambda t, st: tuple(get("WA DNR", dict(SITE_TYPE=t, SITE_STATUS=st, NAME="Buck Creek"), f) for f in ("kind", "status"))
assert wa("TH", "O") == ("trailhead", None) and wa("DUA", "CT") == ("parking", "closed for now") and wa("CG", "O")[0] is None and wa("TH", "P")[0] is None
odf = lambda t, st: tuple(get("ODF", dict(facilitytype=t, facilitystatus=st), f) for f in ("kind", "name", "status"))
assert odf(6, 0) == ("trailhead", "State forest trailhead", None) and odf(6, 1)[2] == "closed for the season" and odf(1, 0)[0] is None and odf(8, 0)[0] is None
assert not any("ShenandoahWatershedRiverAccess" in s["url"] for s in T.SOURCES)

# ---- a closed site stays, with its status ----
g = lambda **c: gpd.GeoDataFrame(c, geometry=[shapely.Point(-81 - i / 100, 36) for i in range(len(next(iter(c.values()))))], crs=4326)
P._g = lambda url, bb, fields, where="1=1": g(Name=["Open Ramp", "Shut Ramp"], Waterbody=["X", "X"], WaterType=["Lake"] * 2, Link1=[None] * 2, Link2=[None] * 2, Ramp=["Y", "Y"], BankOnly=["N"] * 2, CanoeAcc=["N"] * 2, PierFish=["N"] * 2,
                                              Parking=["Y", "Y"], Status=["Open", "Closed"], Draw=["Public"] * 2)
d = P.gadnr(None)
assert d.name.tolist() == ["Open Ramp", "Shut Ramp"] and d.status.isna().tolist() == [True, False] and d.status[1] == "closed", d
P._g = lambda url, bb, fields, where="1=1": g(BAA_Name=["A", "B"], Water_Access=["X"] * 2, Website=[None] * 2, Site_Status=["OPEN", "CLOSED"], Launch_Lane_No=[1, 1]) if "Boating" in url else \
    g(PFA_Name=["C", "D"], Water_Access=["X"] * 2, Site_Status=["NON-NCWRC", "Closed until further notice"], Fix_Pier_No=[1, 0], Float_Pier_No=[0, 0], Portable_Boat_Access_Type=[None] * 2, Website=[None] * 2)
d = P.ncwrc(None)
assert {n: v if isinstance(v, str) else None for n, v in zip(d.name, d.status)} == {"A": None, "B": "closed", "C": None, "D": "closed until further notice"}, d

# ---- no route from a closed one ----
crs = 32617
pk = g(name=["Shut", "Winter", "Open", "Penland"], source=["Georgia DNR", "ODF", "NCWRC", "NCWRC"], kind=["access"] * 4, status=["closed", "closed for the season", None, None])
said = dict(read="2026-12-30", sites=[], closed=[dict(src="NCWRC", name="Penland", county="Mitchell", w=dict(k="in", t="Closed until further notice: hurricane damage.", s="x"))])
assert S.closed(pk, said, crs).tolist() == [True, False, False, True] and S.closed(pk, None, crs).tolist() == [True, False, False, False] and not len(S.closed(pk.iloc[:0], None, crs))

# ---- Oregon's two fields for one launch: the exact one goes first ----
or_ = lambda **k: T._or_atype(dict(facility_type="Boat Ramp", **k))
assert or_(launch_type="Hand Carry Boat Launch") == "hand launch" == or_(launch_type="Boat Slide") and or_(launch_type="Trailered Boat Launch") == "boat ramp" == or_() and T._or_atype({}) is None

# ---- a winter's closing is a warning, a closure is a closure ----
assert S._status("closed for the season", "ODF", "trailhead") == dict(k="care", t="Closed for the season.") and S._status("closed for now", "WA DNR", "trailhead")["k"] == "in"
print("test_access_early: ok")
