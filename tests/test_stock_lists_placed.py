"""No stocking list is only kept (2026-12-29: nine readers saved lists "kept, not placed", and Georgia's 2026 list alone named 34
trout streams the map did not show as stocked). Every list troutdata reads is one of: read for its waters, or left with a reason
(stocklists.RULES); every water on a list that is read is shown, placed or told why not (troutdata._settle). And a water is stocked
only where its state says so: DWR's codes, WVDNR's, RIDEM's. Synthetic counties and creeks."""
import ast, glob, os, re, sys
os.environ.setdefault("AREA", "lexington_va")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import numpy as np, pandas as pd, geopandas as gpd, shapely
from shapely.geometry import LineString, Point, box
import stocklists as L
import troutdata as T

CRS, KM, Y = T.CRS, 1000.0, T.THIS_YEAR
TODAY = f"{Y}-12-29"

# ---- 1. the class: no reader keeps a list that no rule reads or explains
src = open(T.__file__).read()
tree = ast.parse(src)
MAPS = {s for f in glob.glob(os.path.join(T.ROOT, "data/derived/[!_]*/_shared/area.json")) for s in __import__("json").load(open(f)).get("states", [])}
assert {"GA", "VA", "PA", "CT", "TN"} <= MAPS, MAPS


def names(fn, node):
    """The source names a reader's `source=` can write: a constant, or an f-string with what its loop puts in it."""
    if isinstance(node, ast.Constant):
        return [node.value]
    if isinstance(node, ast.JoinedStr):
        fill = {"_pa_text_pages": list(T.PFBC_PAGES), "_tn_pdfs": [x.split("/")[-1] for x in T.TWRA_TROUT_PDFS]}.get(fn, ["2026"])
        return ["".join(v.value if isinstance(v, ast.Constant) else (x if i == next(j for j, w in enumerate(node.values) if not isinstance(w, ast.Constant)) else "20250902")
                        for i, v in enumerate(node.values)) for x in fill]
    return []                 # (a name handed in: _dated's, _gen_*'s: from _WEST below, or a report placed as it is read)


written = [(f.name, ast.literal_eval(k["state"]), n) for f in tree.body if isinstance(f, ast.FunctionDef) for c in ast.walk(f)
           if isinstance(c, ast.Call) and getattr(c.func, "id", "") == "dict" and (k := {x.arg: x.value for x in c.keywords}).keys() >= {"state", "source", "water", "where"}
           and "geometry" not in k and isinstance(k["state"], ast.Constant) for n in names(f.name, k["source"])]
written += [(f"_WEST[{s}]", s, x[1]) for w in (T._WEST, T._WEST_MORE, T._WARM_PLANS) for s, v in w.items() for x in v]
assert len(written) > 90, len(written)
bad = sorted({w for w in written if w[1] in MAPS and L.rule(w[1], w[2])[1] == L.UNKNOWN})
assert not bad, f"stocking lists kept with no rule that reads or explains them (stocklists.RULES): {bad}"
assert not re.search(r"kept,? not placed", src), "a reader still says its lists are kept, not placed"
# (the live maps' own tables, where this checkout has them)
for f in glob.glob(os.path.join(T.ROOT, "output/*/context/stock_events.csv")) + glob.glob(os.path.join(T.ROOT, "output/*/context/stock_plans.csv")):
    for s, n in pd.read_csv(f, dtype=str, usecols=["state", "source"]).drop_duplicates().values:
        assert L.rule(s, n)[1] != L.UNKNOWN, (f, s, n)

# ---- a study area of two counties and a town, their creeks and lakes
land = {"Union": box(0, 0, 40 * KM, 40 * KM), "Rabun": box(40 * KM, 0, 80 * KM, 40 * KM)}
T._area_u = box(0, 0, 80 * KM, 40 * KM)
for fips in ("13", "51", "50", "09", "54"):
    T._tw[fips] = gpd.GeoDataFrame(dict(key=[T._tkey(k) for k in land] + ["easttown"], kind=["county"] * 2 + ["town"], fips=["1", "2", None]),
                                   geometry=[*land.values(), box(60 * KM, 0, 70 * KM, 40 * KM)], crs=CRS)
line = lambda x, y, km: LineString([(x * KM, y * KM), ((x + km) * KM, y * KM)])
nhd = [("1", "Wolf Creek", line(5, 5, 10)), ("2", "Wolf Creek", line(50, 5, 12)), ("3", "Canada Creek", line(5, 10, 8)), ("4", "Mill Creek", line(5, 15, 5)),
       ("5", "Mill Creek", line(20, 15, 5)), ("6", "Hiwassee River", line(5, 20, 20)), ("7", "Rapid Run", line(5, 25, 10)), ("8", "Long Brook", line(45, 30, 30)),
       ("9", "Tiger Creek", line(50, 12, 10)), ("10", "Lonely Branch", line(5, 33, 6)), ("11", "Wide River", line(30, 36, 30)), ("12", "Edge River", line(60, 2, 19.8)),
       *[("13", "Piece River", line(20 + 5 * q, 8, 5)) for q in range(8)]]
T._nl[:] = [gpd.GeoDataFrame(dict(gnis_id=[a for a, _, _ in nhd], gnis_name=[b for _, b, _ in nhd], key=[T._wkey(b) for _, b, _ in nhd]), geometry=[g for *_, g in nhd], crs=CRS)]
lakes = [("Lake Vogel", box(10 * KM, 38 * KM, 11 * KM, 39 * KM))]
T._NAMES = {T._wname(n): gpd.GeoDataFrame(dict(gnis_name=[n], kind=["lake"], key=[T._wname(n)]), geometry=[g], crs=CRS) for n, g in lakes}
T._gnis_streams.update({s: {} for s in ("GA", "VA", "VT", "CT", "WV")})
T._gnis_streams["GA"] = {T._wkey("Piece River"): [("13", "Union")], T._wkey("Edge River"): [("12", "Rabun")], T._wkey("Lonely Branch"): [("10", "Union")], T._wkey("Wolf Creek"): [("1", "Union"), ("2", "Rabun")], T._wkey("Wide River"): [("11", "Union")]}
FREQ, WEEK = "GA WRD's trout stocking frequencies", "GA WRD's weekly stocking reports (Internet Archive copies)"
ga = lambda w, c, y=Y, s=FREQ, sp="trout": dict(state="GA", source=s, water=w, where=f"{c} County" if c else "", year=y, species=sp, program="twice each month", window="", flags="")
wa_ = lambda n, g, d: T._waters(gpd.GeoDataFrame(geometry=[g], crs=CRS), n, d)


def run(plans, events=(), ev=(), wa=(), stk=(), today=TODAY):
    T._plans[:], T._events[:], T._lists[:], T._stk[:], T._classes[:] = list(plans), list(events), [], list(stk), []
    new = T._settle(list(ev), list(wa), today)
    new = pd.concat(new, ignore_index=True) if new else pd.DataFrame(dict(water=[], label=[], year=[], lake=[], kind=[], geometry=[]))
    return new, pd.DataFrame(T._lists), pd.concat(T._stk, ignore_index=True) if T._stk else pd.DataFrame(dict(Name=[], note=[], prog=[], geometry=[]))


# ---- 2. a water is matched by its name in its county, never by a like name elsewhere; its year is the list's, no date made up
new, lst, st = run([ga("Wolf Creek", "Rabun")])
assert len(new) and new.geometry.within(land["Rabun"]).all() and new.year.eq(Y).all() and new.kind.str.endswith("stocking").all(), new
assert "somewhere on this creek in Rabun County" in new.label[0] and len(st) == 1 and st["last"].isna().all() and st.hs.isna().all(), st.iloc[0].to_dict()
assert not re.search(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w* \d", new.label[0]), new.label[0]
new, lst, st = run([ga("Canada Creek", "Rabun"), ga("Mill Creek", "Union")])
assert not len(new) and not len(st) and "no creek of that name" in lst.why[lst.water.eq("Canada Creek")].iat[0] and lst.why[lst.water.eq("Mill Creek")].iat[0].startswith("2 creeks"), lst
new, lst, st = run([ga("Hiawassee River", "Union")])                     # the list's spelling of the one such river there
assert set(new.water) == {"Hiwassee River"}, new
_nl = T._nl[0]                # (Vermont's own way to write a branch, two of them in the town: each list's is the branch of its name, a third neither)
T._nl[0] = pd.concat([_nl, gpd.GeoDataFrame(dict(gnis_id=["21", "22"], gnis_name=["North Branch Otter River", "South Branch Otter River"]), geometry=[line(5, 27, 9), line(5, 29, 9)], crs=CRS).assign(key=lambda d: d.gnis_name.map(T._wkey))], ignore_index=True)
new, lst, st = run([ga(f"Otter River-{b} Branch", "Union") for b in ("North", "South", "Middle")])
assert set(new.water) == {"North Branch Otter River", "South Branch Otter River"} and lst.why.ne("").sum() == 1, lst
T._nl[0] = _nl
# the list names no county: another list's place for it, else the state's only stream of the name, else it isn't placed
new, lst, st = run([ga("Wolf Creek", ""), ga("Lonely Branch", ""), ga("Wide River", "")])
assert set(new.water) == {"Lonely Branch"} and "names no county" in lst.why[lst.water.eq("Wolf Creek")].iat[0] and "runs through several" in lst.why[lst.water.eq("Wide River")].iat[0], lst
assert "runs through several" in run([ga("Piece River", "")])[1].why[0]          # (a river NHD has in pieces, some in the county of its mouth)
assert "runs through several" in run([ga("Edge River", "")])[1].why[0]          # (one county's on this map, and it runs on beyond it)
# a list's short names are read in full, and a water with no county is looked up by its own name, a lake among the lakes; the reason
# says what the names file has (Oregon's report: "MCKENZIE R" and "TRILLIUM LK" were "not one stream's")
W = T.waternames
assert [W.in_full(x, True) for x in ("BLUE R", "TRILLIUM LK", "TWIN LK, LWR", "POWDER R-2", "CINCHA LK, L")] == \
    ["Blue River", "Trillium Lake", "Lower Twin Lake", "Powder River", "CINCHA LK, L"]
assert W.in_full("Salmon, Lower") == "Salmon, Lower" and T._odfw_name("FALL CR (WILLAMETTE R)") == "Fall Creek"
_rep = pd.DataFrame(dict(where=["Annual report 2025", "MCKENZIE R | RAINBOW | 72T | LEABURG | 0 | 900 | 0 | 900 | 300",
                                "TRILLIUM LK | RAINBOW | 72T | OAK SPRINGS | 0 | 0 | 0 | 0 | 0"]))
assert [r["water"] for r in __import__("stocklists").or_report(_rep)] == ["Mckenzie River"]        # (none released: not stocked)
T._gnis_streams["OR"] = {T._wkey("McKenzie River"): [("1", "Lane")], T._wkey("Salmon Creek"): [("2", "Lane"), ("3", "Linn")]}
T._gnis_streams[("OR", "lake")] = {"trillium": [("4", "Clackamas")]}
assert T._gnis_counties("OR", "Mckenzie River") == ["Lane"] and T._gnis_counties("OR", "Salmon Creek") == []
assert T._gnis_counties("OR", "Trillium Lake", True) == ["Clackamas"] and T._gnis_counties("OR", "Trillium Lake") == []
new, lst, st = run([ga("Wolf Creek", ""), ga("Wolf Creek", "Rabun", s=WEEK) | dict(date=f"{Y}-04-02")])
assert len(lst) == 1 and new.geometry.within(land["Rabun"]).all(), lst

# ---- 3. the state's designated part of the creek before the whole of it, never its wild or unstocked part; a town limits a brook
part = line(5, 5, 4)
new, lst, st = run([ga("Wolf Creek", "Union")], wa=[wa_("Wolf Creek", part, "Georgia designated trout stream (GA DNR)")])
assert lst.how.eq("designated").all() and abs(lst.geometry[0].length - 4 * KM) < 100 and "somewhere on its trout water in Union" in new.label[0], lst
new, lst, st = run([ga("Wolf Creek", "Union")], wa=[wa_("Wolf Creek", part, "Wild trout water, not stocked (VA DWR)")])
assert lst.how.eq("creek").all() and abs(lst.geometry[0].length - 6 * KM) < 100 and new.distance(part).min() > 100, lst.geometry[0].length
new, lst, st = run([ga("Wolf Creek", "Union")], wa=[wa_("Wolf Creek", line(5, 5, 10), "Wild trout water, not stocked (VA DWR)")])
assert not len(new) and "does not stock" in lst.why[0], lst
vt = dict(state="VT", source="Vermont's stocking search", water="Long Brook", where="", place="Easttown", date=f"{Y}-05-01", species="BKT", number="100")
new, lst, st = run([], [vt])
assert abs(lst.geometry[0].length - 10.2 * KM) < 500 and new.geometry.within(box(59 * KM, 0, 71 * KM, 40 * KM)).all(), lst
# (Vermont's search gives a stocking as planned and as released: the fish are those released, a plan's only where nothing was)
_vs = lambda w, n, how, d=f"{Y}-05-01": dict(vt, water=w, number=n, status=how, date=d)
_n = __import__("stocklists").rows(pd.DataFrame([_vs("Long Brook", "865", "actual"), _vs("Long Brook", "900", "planned"), _vs("Long Brook", "900", "planned", f"{Y}-06-08"), _vs("Wolf Creek", "400", "planned")]),
                                   pd.DataFrame(), TODAY)[0].groupby("water").number.sum()
assert _n.to_dict() == {"Long Brook": 865, "Wolf Creek": 400}, _n
# a stated stretch no map draws, in a whole county: not the whole creek
new, lst, st = run([dict(state="VA", source="Virginia DWR's pre-announced trout stockings", water="Canada Creek", where="Canada Creek – Upper Gorge (Union Co.)", year=Y, date=f"{Y}-03-01", species="trout")])
assert not len(new) and "stretch" in lst.why[0], lst
# the list's own line stands as it is
new, lst, st = run([dict(state="PA", source=f"PFBC TroutStocked{Y}", water="Wolf Creek", where="section 3, Union County", year=Y, program="stocked trout water", species="", geometry=line(7, 5, 2))])
assert lst.how.eq("own").all() and abs(lst.geometry[0].length - 2 * KM) < 1, lst

# ---- 4. dropped from the newest list: its last year stays as a record, and it is not stocked now
new, lst, st = run([ga("Wolf Creek", "Union", Y - 1), ga("Tiger Creek", "Rabun", Y)])
assert set(new.water) == {"Wolf Creek", "Tiger Creek"} and new.year[new.water.eq("Wolf Creek")].eq(Y - 1).all() and set(st.Name) == {"Tiger Creek"}, st
assert f"not on the {Y} list" in new.label[new.water.eq("Wolf Creek")].iat[0]
g_ = gpd.GeoDataFrame(geometry=[line(5, 5, 10), line(50, 12, 10)], crs=CRS)
T._stk[:] = []; T._stocked(g_, ["Wolf Creek", "Tiger Creek"], "GA:stocked", "x", last=[f"{Y - 2}-04-01", f"{Y - 2}-04-01"]); old = list(T._stk)
new, lst, st = run([ga("Tiger Creek", "Rabun", Y)], stk=old)
assert "Wolf Creek" not in set(st.Name) and "Tiger Creek" in set(st.Name), st.Name.tolist()
new, lst, st = run([ga("Wolf Creek", "Union", Y - 3)])                   # older than the last three seasons
assert not len(new) and not len(lst)
new, lst, st = run([ga("Wolf Creek", "Union") | dict(source="Virginia DWR's monthly trout stocking schedule", state="VA", place="Union County", date=f"{Y + 1}-02-01")])
assert new.year.eq(Y).all(), new                                         # a stocking still to come is this year's list, no stocking of next year's

# an undated map layer is no word on this year where the state has its years' own lists (PFBC: Left Branch Young Womans Creek)
pa = lambda src, y, c, prog="stocked trout water": dict(state="PA", source=src, water=c, where="section 3, Union County", year=y, program=prog, species="", geometry=line(7, 5, 2) if c == "Wolf Creek" else line(5, 10, 3))
T._whole["PA"] = Y                 # (this year's sections, which PFBC's own reader places)
new, lst, st = run([pa("PFBC map services", Y, "Wolf Creek"), pa(f"PFBC TroutStocked{Y - 1}", Y - 1, "Wolf Creek"), pa(f"PFBC TroutStocked{Y}", Y, "Canada Creek")])
assert new.year[new.water.eq("Wolf Creek")].eq(Y - 1).all() and set(st.Name) == {"Canada Creek"}, (new.drop(columns="geometry"), st.Name)
new, lst, st = run([pa(f"PFBC TroutStocked{Y - 2}", Y - 2, "Wolf Creek"), pa(f"PFBC TroutStocked{Y - 1}", Y - 1, "Wolf Creek") | dict(geometry=None)])
assert lst.how.eq("own").all() and new.year.eq(Y - 1).all() and not len(st), lst.drop(columns="geometry")      # (the year before's line of the same section)
T._whole.clear()

# ---- 5. shown already: told, not placed twice; an older record gets the list's year
rec = lambda y: gpd.GeoDataFrame(dict(kind=["GA DNR stocking"], water=["Wolf Creek"], year=[float(y)], trout=[True], lake=[False], label=["x"], wild_brook=[False], url=[None]), geometry=[Point(10 * KM, 5 * KM)], crs=CRS)
new, lst, st = run([ga("Wolf Creek", "Union")], ev=[rec(Y)])
assert not len(new) and lst.how.eq("shown").all(), lst
assert len(run([ga("Wolf Creek", "Union")], ev=[rec(Y - 2)])[0]) and len(run([ga("Wolf Creek", "Rabun")], ev=[rec(Y)])[0])       # (and another county's creek of the name is no proof)

# a creek its state counts the fish of keeps its count on the list's line; a new one has its list's own total, only in a state that counts
pt = gpd.GeoDataFrame(geometry=[Point(47 * KM, 30 * KM)], crs=CRS)
def counted(prog="VT"):
    T._stk[:] = []; T._stocked(pt, ["Long Brook"], prog, "on the 2021 list", fish=[1200.0], fish_year=[Y], fish_kind="actual", fish_key=["VT|long|x"]); return list(T._stk)
of_ = lambda w, n, d="05-01", sp="BKT": vt | dict(water=w, number=str(n), date=f"{Y}-{d}", species=sp)
new, lst, st = run([], [of_("Long Brook", 100), of_("Long Brook", 60, "05-02", "RBT")] , stk=counted())
got = st[~st.point.astype(bool)]
assert len(got) == 1 and "BKT, RBT" in got.note.iat[0], got.note.tolist()
assert got.fish.iat[0] == 160 or got.fish_key.iat[0] == "VT|long|x", got.iloc[0].to_dict()
near = lambda: [x_.set_geometry([Point(62 * KM, 30 * KM)], crs=CRS) for x_ in counted()]
new, lst, st = run([], [of_("Long Brook", 100)], stk=near())
assert st.fish[~st.point.astype(bool)].tolist() == [1200.0] and st.fish_key.nunique() == 1, st.drop(columns="geometry").to_dict("records")
assert st.fish.isna().all() if len(st := run([], [of_("Long Brook", 100)])[2]) else False
# two stocked lines that lie along a reach alike: which one counts doesn't depend on other creeks' lines
import stocked, waternames
sr = gpd.GeoDataFrame(dict(sid=["a:s1"], name=["Wolf Creek"]), geometry=[line(6, 5, 4)], crs=CRS)
def pick(extra):
    T._stk[:] = []; T._stocked(gpd.GeoDataFrame(geometry=[line(5, 5, 10), line(4, 5, 10)] + [line(6 + q / 9, 5.1 + q / 9, 3) for q in range(extra)], crs=CRS),
                               ["Wolf Creek"] * 2 + ["Other Run"] * extra, "GA:stocked", ["first", "second"] + ["x"] * extra)
    return stocked.attrs(sr, pd.concat(T._stk, ignore_index=True).assign(nxt=None, ntc=None), waternames.same_water, lambda n: str(n).lower(), CRS).stock_note[0]
assert {pick(n_) for n_ in (0, 3, 15, 40)} == {"first"}

# a list's own section is placed though a site is shown somewhere on that creek, and not twice where the state's line has it
own = pa(f"PFBC TroutStocked{Y}", Y, "Wolf Creek") | dict(geometry=line(7, 5, 4))
new, lst, st = run([own], ev=[rec(Y)])
assert lst.how.eq("own").all() and len(st) == 1 and not st.somewhere.any(), lst
T._stk[:] = []; T._stocked(gpd.GeoDataFrame(geometry=[line(5, 5, 10)], crs=CRS), ["Wolf Creek"], "PA:stocked", "x"); line_ = list(T._stk)
assert run([own], ev=[rec(Y)], stk=line_)[1].how.eq("shown").all()

# ---- 6. warm-water fish are no trout; a lake is a lake
new, lst, st = run([dict(state="GA", source="Georgia walleye fishing and stocking information", water="Wolf Creek", where="Union County", year=Y, species="walleye")])
assert not len(new) and not len(lst) and T._list_notes[0]["why"] == L.FISH, T._list_notes
new, lst, st = run([ga("Wolf Creek", "Union", sp="channel catfish")])
assert not len(new) and not len(lst) and T._list_notes[0]["why"] == L.FISH, T._list_notes
new, lst, st = run([ga("Vogel Lake", "Union"), ga("Nowhere Pond", "Union")])
assert len(new) == 1 and new.lake.all() and not len(st) and new.within(lakes[0][1]).all() and "no lake of that name" in lst.why[lst.water.eq("Nowhere Pond")].iat[0], lst

# ---- 7. every listed water ends placed, shown or told why not; a list no rule knows is said
everything = [ga(w, c) for w in ("Wolf Creek", "Mill Creek", "Canada Creek", "Nowhere Pond", "Hiawassee River") for c in ("Union", "Rabun", "Elsewhere", "")]
new, lst, st = run(everything)
assert ((lst.why != "") | lst.geometry.notna()).all() and {(w, c) for w in ("Wolf Creek", "Mill Creek") for c in ("Union", "Rabun", "Elsewhere")} <= {(w, x.split(", ")[-1].replace(" County", "")) for w, x in zip(lst.water, lst["where"])}, lst
run([ga("Wolf Creek", "Union", s="GA WRD's new list")])
assert T._list_notes[0]["why"] == L.UNKNOWN

# ---- 8. what each state's codes say: an unknown code is never stocked
kind = L.va_kind
assert [kind(c, "PNT") for c in ("A", "B", "C", "CR", "DH", "U", "+", "FF", "YTH")] == ["stocked"] * 9 and kind("", "PNT") == kind("", "DH") == "stocked"
assert kind("WT", "SR", dated=True) == kind("", "WT") == "wild"                          # the Rapidan, the Conway, the St. Marys: "Wild trout (no stockings)"
assert kind("SR", "SR") == "rule" and kind("SR", "SR", dated=True) == "stocked" and kind("SR", "SR", "Catch and Release. Wild Rainbows and Brooks.") == "rule"
assert kind("SR", "SR", "Fingerlings stocked once a year in spring") == kind("SR", "SR", "Stock Fingerling Brook Trout (PGT)") == kind("SR", "SR", fingerling=True) == "fingerling"
assert kind("Z", "SR") == kind("", "") == kind("Q", "") == "unknown" and kind("Q", "", dated=True) == "stocked" and kind("B", "WT") == "stocked"
row = lambda sched, des, **k: dict(state="VA", source="VA DWR stocked trout reaches", water="Wolf Creek", year=Y, species="", program="layer",
                                   where=f"Waterbody=Wolf Creek; County=Union; StockSched={sched}; Designation={des}; RainbowTrout=0; BrownTrout=1; BrookTrout=1" + "".join(f"; {a}={b}" for a, b in k.items()))
for sched, des, note, n in (("WT", "SR", "Wild trout(no stockings).", 0), ("SR", "SR", "9in Minimum", 0), ("Z", "PNT", "", 0), ("A", "PNT", "", 1), ("SR", "SR", "Fingerlings stocked once a year in spring", 1)):
    assert len(run([row(sched, des, Notes=note)])[1]) == n, (sched, des, note)            # the flags name the fish that live there, no stocking
assert re.search(r"odd = ~s\.StockCode[^\n]*isin\(WV_CODES\)", src) and re.search(r"a_ = a_\[a_\.StockCode[^\n]*isin\(WV_CODES\)\]", src)
assert {"NS", "MD"}.isdisjoint(T.WV_CODES)
T._plans[:] = [dict(state="RI", source="RIDEM designated trout waters page", year=Y, program="table row", water="", where=w) for w in ("Falls River | Exeter", "Beach Pond | Exeter")]
assert T._ri_names() == {"Falls River"}
T._plans[:] = []
assert T._ri_names() is None
print("ok: no stocking list is kept without a rule; every listed water is shown, placed or explained; a code no rule knows is not stocked")
