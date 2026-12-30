"""A stocking counts for the water in its own place, not for every water of its name (2026-12-28: Virginia stocked the
South Rivers of Rockbridge and of Greene County five times each, and the map said "10x" on Greene's and nothing on
Rockbridge's). Synthetic counties and creeks: troutdata._dated on a report by county, with and without the state's own map
of stocked sections; _pfbc_of (Pennsylvania's section numbers); _attach_plan_notice (planned dates); waternames.fit."""
import os, sys
os.environ.setdefault("AREA", "lexington_va")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import numpy as np, pandas as pd, geopandas as gpd, shapely
from shapely.geometry import LineString, box
import troutdata as T

CRS, KM, Y = T.CRS, 1000.0, T.THIS_YEAR
county = {"Rockbridge": box(0, 0, 40 * KM, 40 * KM), "Greene": box(40 * KM, 0, 80 * KM, 40 * KM), "Bland": box(0, 40 * KM, 40 * KM, 80 * KM)}
T._area_u = box(0, 0, 80 * KM, 80 * KM)
T._tw["51"] = gpd.GeoDataFrame(dict(key=[T._tkey(k) for k in county], kind="county", fips=["163", "079", "021"]), geometry=list(county.values()), crs=CRS)
line = lambda x, y, km: LineString([(x * KM, y * KM), ((x + km) * KM, y * KM)])
nhd = [("1", "South River", line(5, 5, 10)), ("2", "South River", line(50, 5, 10)),
       ("3", "Mill Creek", line(5, 10, 4)), ("4", "Mill Creek", line(20, 20, 5)), ("5", "Mill Creek", line(50, 10, 6)),      # two in Rockbridge
       ("6", "Back Creek", line(5, 30, 20)), ("7", "Back Creek", line(5, 35, 2)),                                          # one much the longer
       ("8", "Panther Creek", line(50, 30, 8)), ("9", "Wolf Creek", line(5, 50, 20))]
T._nl.append(gpd.GeoDataFrame(dict(gnis_id=[a for a, _, _ in nhd], gnis_name=[b for _, b, _ in nhd], key=[T._wkey(b) for _, b, _ in nhd]),
                              geometry=[g for _, _, g in nhd], crs=CRS))


def report(rows):
    """rows: (words, county, number of stockings[, category])."""
    out = [dict(water=T.re.sub(r"\s*\(.*?\)", "", w), where=w, county=[c] if c else [], towns=[], date=f"{Y}-03-{d + 1:02d}", species="rainbow trout",
                number=np.nan, geometry=None, code=(q + [""])[0]) for w, c, n, *q in rows for d in range(n)]
    return pd.DataFrame(out)


def run(rows, **kw):
    del T._stk[:], T._lists[:], T._events[:]
    ev = T._dated(report(rows), "51", "VA:stocked", "Test's schedule (per water)", "DWR", "DWR stocking", **kw)
    st = pd.concat(T._stk, ignore_index=True) if T._stk else pd.DataFrame(dict(note=[], geometry=[]))
    lists = pd.DataFrame([x for x in T._lists if "per water" in x["source"]])
    return st, lists, (pd.concat(ev, ignore_index=True) if ev else pd.DataFrame(dict(label=[], geometry=[])))


def at(st, i):
    """The notes of the stocked records on one NHD line (its number)."""
    g = nhd[i - 1][2]
    return [n for n, x in zip(st.note, st.geometry) if x.intersection(g).length > 100]


# 1. by county alone: each county's stockings on its own creek
st, lists, ev = run([("South River", "Rockbridge", 5), ("South River", "Greene", 4)])
assert [len(at(st, 1)), len(at(st, 2))] == [1, 1], st.note.tolist()
assert "5x" in at(st, 1)[0] and "Rockbridge County" in at(st, 1)[0], at(st, 1)
assert "4x" in at(st, 2)[0] and "Greene County" in at(st, 2)[0], at(st, 2)
assert not st.note.str.contains("9x").any()
assert st.fish_key.nunique() == 2
for lab, p in zip(ev.label, ev.geometry):
    assert ("5x" in lab) == (p.x < 40 * KM), (lab, p)

# 2. two creeks of the name in the county: placed on neither, and named with the reason, also where one is much the longer; the one a
# known stocking site of that water lies by (2026-12-29: Tulare County's two Deer Creeks)
st, lists, _ = run([("Mill Creek", "Rockbridge", 7), ("Mill Creek", "Greene", 3), ("Back Creek", "Rockbridge", 2), ("Mill Creek", "Shenandoah", 6)])
assert at(st, 3) == [] and at(st, 4) == [] and len(at(st, 5)) == 1 and "3x" in at(st, 5)[0], st.note.tolist()
assert at(st, 6) == [] and at(st, 7) == []
why = dict(zip(lists["where"], lists.why))
assert why["Mill Creek, Rockbridge County"].startswith("2 creeks of that name there") and why["Back Creek, Rockbridge County"].startswith("2 creeks") and why["Mill Creek, Shenandoah County"] == T.OUTSIDE, why
assert len(lists) == 4                                   # every listed water is a row of the list, placed or not
T.STOCK_SITES["VA"] = [("Back Creek", shapely.Point(6 * KM, 35.5 * KM)), ("Mill Creek", shapely.Point(200 * KM, 0))]
st, lists, _ = run([("Mill Creek", "Rockbridge", 7), ("Back Creek", "Rockbridge", 2)])
assert at(st, 6) == [] and len(at(st, 7)) == 1 and at(st, 3) == [] and at(st, 4) == [], st.note.tolist()
T.STOCK_SITES.clear()

# 3. the state's own map of stocked sections: a record goes to the section of its county, words and category
sec = gpd.GeoDataFrame(dict(n=["South River (Rockbridge)", "South River (upper)", "South River (lower)", "Mill Creek", "Back Creek", "Back Creek (DH)", "Wolf Creek"],
                            q=["B", "B", "B", "A", "A", "DH", "A"]),
                       geometry=[line(8, 5, 3), line(50, 5, 2), line(56, 5, 3), line(20, 20, 2), line(5, 30, 3), line(15, 30, 2), line(10, 50, 4)], crs=CRS)
S = T._sections(sec, sec.n, code=sec.q)
st, lists, _ = run([("South River", "Rockbridge", 5, "B"), ("South River (Upper)", "Greene", 4, "B"), ("Mill Creek", "Rockbridge", 7, "A"),
                    ("Back Creek", "Rockbridge", 3, "A"), ("Back Creek", "Rockbridge", 2, "DH"), ("Panther Creek", "", 4), ("Wolf Creek", "Bland", 8, "A")], sections=S)
got = {w: g for w, g in zip(st.note.str.extract(r"(\d+x)")[0], st.geometry)}
on = lambda k, i: got[k].intersection(sec.geometry[i]).length > 0.95 * sec.geometry[i].length
assert on("5x", 0) and not got["5x"].intersects(sec.geometry[1]) and on("4x", 1) and not got["4x"].intersects(sec.geometry[2])
assert on("7x", 3) and on("3x", 4) and on("2x", 5) and not got["3x"].intersects(sec.geometry[5]) and on("8x", 6), st.note.tolist()
# a delayed-harvest section's stockings are its line's: marked so, and told from the stocked section's in words
dh = dict(zip(st.note.str.extract(r"(\d+x)")[0], zip(st.dh, st.prog)))
assert dh["2x"] == (True, "VA:DH") and dh["3x"] == (False, "VA:stocked") and "delayed harvest" in st.note[st.dh].iloc[0]
# a report that names no place, a water the state's map has not here: no creek of the name is guessed
assert at(st, 8) == [] and lists.why[lists.water.eq("Panther Creek")].tolist() == [T.OUTSIDE]
whole = T._sections(sec, sec.n, code=sec.q, whole=True)
_, lists, _ = run([("Panther Creek", "", 4)], sections=whole)
assert lists.why.tolist() == ["on no section of the state's map"]

# 4. Pennsylvania: a section number is its own county's; a section two counties list is one, not twice
d = lambda n, up: dict(n=n, last="2026-04-01", limits={(up, "mouth")})
dd = {"laurel run|2": {"huntingdon": d(3, "a"), "juniata": d(2, "b"), "perry": d(2, "c")}, "allegheny river|5": {"potter": d(2, "x"), "mckean": d(2, "x")}}
assert T._pfbc_of(dd, "Laurel Run", "2", "Juniata")[0]["n"] == 2 and T._pfbc_of(dd, "Allegheny River", "5", "Potter")[0]["n"] == 2
assert T._pfbc_of(dd, "Laurel Run", "2", "Union") == (None, "in 3 other counties: Huntingdon, Juniata, Perry")
assert T._pfbc_of(dd, "Allegheny River", "5", "Cameron")[0]["n"] == 2 and T._pfbc_of(dd, "Fox Run", "2", "Union") == (None, "")

# ... and Oregon's schedule, which names no county: not a creek of the name far from ODFW's own sites of it, or among another region's
sites = gpd.GeoDataFrame(dict(name=["Salmon, Lower", "Blue Lake", "Willow Pond", "Blue"], region=[0, 0, 3, 0]), geometry=[shapely.Point(x * KM, 0) for x in (0, 200, 400, 0)], crs=CRS)
sites["key"] = sites.name.map(T._okey)
creek = lambda x: LineString([(x * KM, 0), (x * KM, 5 * KM)])
assert T._odfw_there(creek(10), T._okey("SALMON CR"), 0, sites) and not T._odfw_there(creek(199), T._okey("SALMON CR"), 0, sites)
assert T._odfw_there(creek(199), T._okey("BLUE R"), 0, sites)          # ("Blue" is no Blue River)
assert T._odfw_there(creek(399), T._okey("WILLOW CR"), 3, sites) and not T._odfw_there(creek(201), T._okey("WILLOW CR"), 3, sites)

# 5. a planned date is for the county its schedule names
T._state_counties = lambda st: {"rockbridge", "greene", "bland", "bath"}
ahead = (T.dt.date.today() + T.dt.timedelta(days=9)).isoformat()
del T._events[:], T._notices[:]
T._events.append(dict(state="VA", source="Virginia DWR's monthly trout stocking schedule", water="South River", where="South River [Rockbridge County]", date=ahead,
                      status="planned"))
T._events.append(dict(state="VA", source="x", water="Wolf Creek", where="Wolf Creek", date=ahead, status="planned"))
out = T._attach_plan_notice(gpd.GeoDataFrame(dict(Name=["South River", "South River", "Wolf Creek"], prog="VA:stocked"),
                                             geometry=[nhd[0][2], nhd[1][2], nhd[8][2]], crs=CRS))
assert out.nxt.notna().tolist() == [True, False, True], out.nxt.tolist()

# 6. names
import waternames as wn
rank = lambda a, b: (wn.fit(a, b) or (None,))[0]
for a, b, want in (("Rockcastle Creek", "Rock Castle Creek", 0), ("Peak Creek-Town of Pulaski", "Peak Creek", 1), ("Howards Creek", "Howard Creek", 2),
                   ("Laurel Creek", "Laurel Creek of Cherry River", 3), ("Laurel Creek of New River", "Laurel Creek of Cherry River", None),
                   ("Laurel Creek of New River", "Laurel Creek", None), ("Little Stony Creek", "Stony Creek", None), ("Back Creek", "Mill Creek", None),
                   ("North River (Natural Chimneys)", "North River (Natural Chimney/Lower)", 0), ("Smith Creek (DH)", "Smith Creek DH", 1)):
    assert rank(a, b) == want, (a, b, wn.fit(a, b), want)
assert wn.against(["below", "powerhouse"], ["above", "powerhouse"]) and not wn.against(["upper"], ["upper"])
assert wn.split("R. D. Bailey Tailwaters Gold Rush")[0] == ["rd", "bailey", "tailwater"]
print("ok")
