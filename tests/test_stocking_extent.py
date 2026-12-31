"""Where a stocking counts (2026-12-29: Virginia's 318 stocked miles showed as 872, for each record was one point carried 5 km along
its creek's name). A record with a line or a stated section marks the reaches on it and no more; one with a site or a name alone is
"somewhere on this creek"; the card's year, its species and the stocked score mark the same reaches (stocked.marked); a water off
the newest list is "stocked until" its last year; two creeks of one name are told apart by a site, or neither is marked; and each
build counts its listed waters and its lines' miles (stockcheck.py)."""
import ast, difflib, functools, os, re, sys
os.environ.setdefault("AREA", "lexington_va")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import numpy as np, pandas as pd, geopandas as gpd, shapely
from shapely.geometry import LineString, Point, box
import finds, nhdline, stocked, stockcheck, troutspecies, waternames
import troutdata as T

CRS, KM, Y = T.CRS, 1000.0, T.THIS_YEAR
line = lambda x, y, km: LineString([(x * KM, y * KM), ((x + km) * KM, y * KM)])
# 11_context.py's own functions, as it has them
want = {"norm", "cut_lines", "alike", "record_hits", "stock_hits", "trout_attrs", "whole_area", "GENERIC", "DNA_NONE", "SEEN", "DOC_NONE", "NOT_EXACT", "STOCKED_KIND"}
src = open(os.path.join(os.path.dirname(T.__file__), "11_context.py")).read()
body = [n for n in ast.parse(src).body if getattr(n, "name", None) in want or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) in want]
C = dict(pd=pd, np=np, gpd=gpd, re=re, os=os, difflib=difflib, functools=functools, troutspecies=troutspecies, nhdline=nhdline, statestreams=__import__("statestreams"), finds=finds, stocked=stocked,
         troutdata=T, side_stream=waternames.side_stream, long_name=waternames.long_name, short_name=waternames.short_name, kept_finds=lambda s: (), state_of=lambda s: {}, same_water=waternames.same_water, CA=False, CRS=CRS, MAP_OUT="", dna_ev=pd.DataFrame(), trout_ev=None)
exec(compile(ast.Module(body, []), "11_context.py", "exec"), C)

# a creek of ten reaches of 1 km, a like-named one 4 km off, a tributary at its mouth, an unnamed one beside it, a lake
reach = [(f"a:s{i}", "Cowpasture River", line(i, 0, 1), False) for i in range(10)] + [("a:s20", "Cowpasture River", line(3, 4, 1), False),
         ("a:s21", "Mill Run", LineString([(4.5 * KM, 0), (4.5 * KM, 900)]), False), ("a:s22", None, line(3, .02, 1), False), ("a:s23", "Cowpasture River", line(10, 0, 1), True)]
s = gpd.GeoDataFrame(dict(sid=[r[0] for r in reach], name=[r[1] for r in reach], in_lake=[r[3] for r in reach], area_km2=10.0), geometry=[r[2] for r in reach], crs=CRS)


def both(g, year=Y, words="on the state's list (RBT)", **kw):
    """(the card's columns, the score's) for one state's record on the geometry g, as a reader writes them."""
    g = gpd.GeoDataFrame(geometry=g if isinstance(g, list) else [g], crs=CRS)
    T._stk[:] = []
    n = pd.Series(["Cowpasture River"] * len(g))
    T._stocked(g, n, "VA:stocked", words + " (VA DWR)", **kw)
    ev = T._ev(g, "VA DWR stocking", n, year, True, words, **kw)
    a = C["trout_attrs"](s, ev)
    k = stocked.attrs(s, pd.concat(T._stk, ignore_index=True), waternames.same_water, C["norm"], CRS)
    return stocked.now_or_until(a.merge(k, on="sid"), Y).set_index("sid"), ev


mk = lambda c: {x[3:] for x in c.index[c.trout_stocked.notna()]} if "trout_stocked" in c else set()
sc = lambda c: {x[3:] for x in c.index[c.stock_prog.notna()]}

# 1. a line marks the reaches on it, for the card, the species and the score alike; not its tributary, not the lake, not the like name
c, ev = both(line(3, 0, 2))
assert mk(c) == sc(c) == {"3", "4", "22"} and set(c.index[c.spp_found.notna()]) == {"a:s3", "a:s4", "a:s22"}, (mk(c), sc(c))
assert c.stock_where["a:s3"] == "here" and "part" not in c.stock_note["a:s3"] and c.trout_found.isna().all()      # (never a wild find)
c, ev = both(line(3, 0, 1.4))                                      # a stretch only partly on it says so, on the card's two lines
assert mk(c) == sc(c) == {"3", "4", "22"} and c.stock_where["a:s4"] == "part" and "part of this stretch only, about 45%" in c.stock_note["a:s4"] and "part of this" in c.trout_ev["a:s4"], c.stock_note["a:s4"]
assert mk(both(line(3, 0, 1.1))[0]) == {"3", "22"}                    # (a line's end at a confluence marks no more)
c, ev = both([line(3, 0, 2), line(8, 0, 1)])                       # two sections: both, not the creek between them
assert mk(c) == sc(c) == {"3", "4", "22", "8"}

# 2. a site, or a name alone: somewhere on this creek, in a column of its own; the creek nearest the site, not another of the name
c, ev = both(Point(2.5 * KM, 100))
assert mk(c) == sc(c) == {str(i) for i in range(6)} and set(c.stock_where.dropna()) == {"creek"} and "somewhere on this creek" in c.stock_note["a:s2"] and "somewhere on this creek" in c.trout_ev["a:s2"], mk(c)
assert mk(both(Point(3.5 * KM, 3.9 * KM))[0]) == {"20"}
c, ev = both(line(0, 0, 10), somewhere=True)
assert mk(c) == sc(c) == {str(i) for i in range(10)} | {"22"} and set(c.stock_where.dropna()) == {"creek"}

# 3. the newest year first: an older list's line doesn't pass for this year's, and what no newer list has was stocked until then
old, new = both(line(0, 0, 3), year=Y - 1, words="last year's list")[1], both(line(3, 0, 2))[1]
a = C["trout_attrs"](s, gpd.GeoDataFrame(pd.concat([old, new], ignore_index=True), crs=CRS))
k = stocked.attrs(s, pd.concat(T._stk, ignore_index=True), waternames.same_water, C["norm"], CRS)       # (this year's line alone)
c = stocked.now_or_until(a.merge(k, on="sid"), Y).set_index("sid")
assert c.trout_stocked["a:s1"] == Y - 1 and c.stock_until["a:s1"] == Y - 1 and c.trout_ev["a:s1"].startswith(f"stocked until {Y - 1}") and pd.isna(c.stock_prog["a:s1"]), c.loc["a:s1"].to_dict()
assert c.trout_stocked["a:s3"] == Y and pd.isna(c.stock_until["a:s3"]) and "until" not in c.trout_ev["a:s3"]
caught = T._ev(gpd.GeoDataFrame(geometry=[Point(2.5 * KM, 0)], crs=CRS), "stocking (fish in a VA DWR survey)", ["Cowpasture River"], Y - 5, True, "stocked trout caught")
c = stocked.now_or_until(C["trout_attrs"](s, caught).assign(stock_prog=None), Y).set_index("sid")
assert c.stock_until.isna().all() and c.trout_stocked["a:s2"] == Y - 5       # (a stocked fish caught is no list's last year)

T._stk[:] = []; T._stocked(gpd.GeoDataFrame(geometry=[line(3, 0, 2)], crs=CRS), ["Cowpasture River"], "GA:stocked", "a heavily stocked trout stream (GA DNR)")
c = stocked.now_or_until(C["trout_attrs"](s, ev.iloc[:0]).merge(stocked.attrs(s, pd.concat(T._stk, ignore_index=True), waternames.same_water, C["norm"], CRS), on="sid"), Y).set_index("sid")
assert mk(c) == sc(c) == {"3", "4", "22"} and c.trout_stocked["a:s3"] == Y        # (a class with no dated record: the card has it too)

# 4. California's sites of one name: two waters where they lie apart
assert (lambda g: g[0] == g[1] != g[2])(stocked.together(["Deer Creek"] * 3, [Point(0, 0), Point(4 * KM, 0), Point(60 * KM, 0)]))

# 5. a stated section between its two ends (a town's own stocking)
T._nl[:] = [gpd.GeoDataFrame(dict(gnis_id=["1", "1"], gnis_name=["Cowpasture River"] * 2, key=[T._wkey("Cowpasture River")] * 2), geometry=[line(0, 0, 5), line(5, 0, 5)], crs=CRS)]
g = T._between("Cowpasture River", Point(7 * KM, 20), Point(2 * KM, 0))
assert abs(g.length - 5 * KM) < 1 and T._between("Cowpasture River", Point(7 * KM, 5 * KM), Point(2 * KM, 0)) is None

# 6. the build's two checks: listed waters against marked ones, the lines' miles against the marked miles
def check(marks, some=None, until=None):
    c, _ = both(line(3, 0, 2))
    r = c.reset_index().merge(s[["sid", "name", "in_lake", "geometry"]], on="sid").query("sid != 'a:s22'")
    if marks is not None:
        r["stock_where"] = [("here" if x[3:] in marks else None) for x in r.sid]; r["stock_prog"] = [("VA:stocked" if x[3:] in marks else None) for x in r.sid]
    if until:
        r["stock_until"] = [(until if x[3:] == "4" else None) for x in r.sid]
    lst = gpd.GeoDataFrame(dict(state="VA", water=["Cowpasture River"], where="x", why="", year=Y, how="section"), geometry=[line(3, 0, 2)], crs=CRS)
    return stockcheck.check(gpd.GeoDataFrame(r, crs=CRS), pd.concat(T._stk, ignore_index=True), lst, waternames.same_water, few=1).set_index("state").loc["VA"]
assert check(None).ok, check(None).to_dict()
assert not check({str(i) for i in range(10)}).ok and "miles" in check({str(i) for i in range(10)}).why          # 6 of 10 miles off the state's line
assert not check(set()).ok and "waters" in check(set()).why
assert "waters" not in check(set(), until=Y - 2).why and check(set(), until=Y - 2).marked == 1          # (stocked until a year: marked, with its year; Cabin Creek, WY)
# a short line on long reaches (Peters Mill Creek VA: 1.2 miles on reaches of 5.9 and 3.1, so 8 and 23 %): its creek is marked, as part of the stretch
lg = gpd.GeoDataFrame(dict(sid=["a:l0", "a:l1", "a:l2", "a:l3"], name=["Peters Mill Creek", "Peters Mill Creek", "Mill Run", "Peters Mill Creek"], in_lake=False, area_km2=10.0),
                      geometry=[line(0, 0, 9.5), line(9.5, 0, 5), LineString([(9.5 * KM, 0), (9.5 * KM, 900)]), line(14.5, 0, 6)], crs=CRS)
rec_ = lambda *g_, **kw: gpd.GeoDataFrame(dict(Name=["Peters Mill Creek"] * len(g_), **kw), geometry=[x_.buffer(25) for x_ in g_], crs=CRS)
mk = lambda r_: stocked.marked(lg, r_, waternames.same_water, C["norm"], CRS)
short = mk(rec_(line(8.75, 0, 1.9)))
assert sorted(short.i) == [0, 1] and set(short["where"]) == {"part"} and short.share.max() < stocked.STOCK_OWN_SHARE, short
assert not len(mk(rec_(line(9.47, 0, .02))))                                      # a line that only crosses there marks nothing
assert sorted(mk(rec_(line(8.75, 0, 1.9), line(9.5, 0, 5))).i) == [1, 1]          # its creek marked by the rule itself: nothing is added
two = mk(rec_(line(8.75, 0, 1.9), line(8.75, 0, 1.9), year=[Y, Y - 4]))
assert set(two.k) == {0}, two                                                     # the newest year's mark stands, no older one beside it
# a water the map names otherwise (the state's Pads Creek is NHD's South Fork Pads Creek): the creek the line lies along is marked, a side creek at its mouth isn't
fk = gpd.GeoDataFrame(dict(sid=["a:f0", "a:f1", "a:f2", "a:f3"], name=["South Fork Pads Creek", "South Fork Pads Creek", "Porters Mill Creek", None], in_lake=False, area_km2=10.0),
                      geometry=[line(0, 0, 2), line(2, 0, 2), LineString([(2 * KM, 0), (2 * KM, 45)]), line(4, 0, 2)], crs=CRS)
pad = lambda *g_, n="Pads Creek", **kw: stocked.marked(fk, gpd.GeoDataFrame(dict(Name=[n] * len(g_), **kw), geometry=[x_.buffer(25) for x_ in g_], crs=CRS), waternames.same_water, C["norm"], CRS)
other = pad(line(0, 0, 3.8))
assert sorted(other.i) == [0, 1] and set(other["where"]) == {"here"}, other
assert not len(pad(LineString([(2.5 * KM, -900), (2.5 * KM, 900)])))                # a line that only crosses there marks nothing
assert set(pad(line(0, 0, 3.8), n="South Fork Pads Creek").i) == {0, 1}              # its own name: the rule itself
yrs = pad(line(0, 0, 2), line(0, 0, 3.8), year=[Y, Y - 4])
assert set(yrs.k) == {0}, yrs                                                       # the newest year's mark stands, no older one beside it
arm = pad(line(0, 0, 3.8), line(2, 0, 1.99)).pipe(lambda d: set(d.i)), stocked.marked(fk.assign(name=["South Fork Pads Creek", "South Fork Pads Creek", None, None]), gpd.GeoDataFrame(dict(Name=["Pads Creek"]), geometry=[line(0, 0, 3.8).buffer(25)], crs=CRS), waternames.same_water, C["norm"], CRS)
assert arm[0] == {0, 1} and set(arm[1].i) == {0, 1, 2}, arm                         # a nameless side arm marked by the share alone doesn't stand for the creek
half = fk.assign(name=["Alder Run", "Birch Run", "Porters Mill Creek", None])
assert not len(stocked.marked(half, gpd.GeoDataFrame(dict(Name=["Pads Creek"]), geometry=[line(0, 0, 4).buffer(25)], crs=CRS), waternames.same_water, C["norm"], CRS)), "two creeks share the line: which is it?"
print("ok: a stocking marks the reaches on its line, a site or a name is somewhere on the creek, and the card and the score agree")
