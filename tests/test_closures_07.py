"""07_road_closures.py's own rules, taken out of the step (it reads the lists as it runs): what counts in mid-July, what a list says, what stays when a list can't be read."""
import datetime as dt, os, re, sys, types
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
os.environ.setdefault("AREA", "smokies")
import numpy as np, pandas as pd
import closuretable as T, closedbridges, roadclosures as rc
src = open(os.path.join(HERE, "..", "scripts", "07_road_closures.py"), encoding="utf-8").read()
cut = lambda a, b: src[src.index(a):src.index(b, src.index(a))]
g = dict(re=re, dt=dt, pd=pd, np=np, closedbridges=closedbridges, NOW=dt.datetime(2026, 12, 30, 3), SEASON=dt.datetime(2027, 7, 15), LAST_SEASON=dt.datetime(2026, 7, 15))
def block(start):
    """A top-level statement of the step: from its first line to the next line that isn't indented (or a closing bracket)."""
    a = src.index("\n" + start) + 1
    m = re.compile(r"\n(?=[^\s)\]}])").search(src, src.index("\n", a) if src[a:a + 3] == "def" else a)
    return src[a:m.start()]
g["roadclosures"] = rc
for start in ("SEASONAL = ", "def text_end(", "def season_rule("):
    exec(block(start), g)
row = lambda **k: types.SimpleNamespace(**{**dict(road="X Road", reason="", placed=True, gate=None, counts=None, t0=pd.NaT, t1=pd.NaT), **k})
says = lambda **k: g["season_rule"](row(**k))
D = lambda *a: pd.Timestamp(*a)
# in force on July 15, by its dates; a winter closure, a storm's and one that ends before are said, not counted
assert says(t0=D(2025, 12, 24), reason="Emergency Work · Full closure")[0] and says(t1=D(2027, 8, 1))[0] and says(reason="Due to emergency repairs · by Caltrans' road conditions")[0]
assert not says(t1=D(2027, 5, 14), reason="closed for the season (open 5/14–10/11 this year)")[0] and "until May 14" in says(t1=D(2027, 5, 14), reason="closed for the season")[2]
assert not says(reason="Upcoming Storm")[0] and not says(reason="EMERGENCY CLOSURE STORM EVENT · Full closure")[0] and not says(reason="The highway is closed for the season.")[0]
assert says(reason="Wash Out Due To Storms")[0] and says(reason="Storm damage")[0]                                  # what a storm broke stays broken
# the end by its own words: what is said of the closure, not what is open meanwhile; the last of several days
teton = "closed to cars: over-snow travel only \u00b7 Groomed road is open to skiing, snowshoeing, and hiking from mid-December to mid-March. The Teton Park Road is closed to vehicles Nov. 1-Apr. 30 (Taggart Lake Trailhead to Signal Mountain Lodge)."
ends = lambda t: g["text_end"](t)[1]
assert ends(teton) == "Apr 30" and ends(teton + " \u00b7 Seasonal Closure Nov1 to May1.") == "May 1" and "Apr 30" in says(reason=teton)[2], (ends(teton), says(reason=teton))
assert ends("closed November 1 until mid-May based on conditions") == "mid-May" and ends("Seasonal Closure End of Winter Use Through May31.") == "May 31" and ends("not open until late June") == "late-Jun"
assert ends("Open May 1 to October 31.") is None and ends("Closed from Exit 5 to Marion and through Augusta") is None and ends("Closed to Junction Road") is None
assert ends("Closed through January 2027") == "Jan" and rc.said_end(teton, g["NOW"]) == dt.datetime(2027, 4, 30, 23, 59)
# a bridge: a state's list counts, whatever creek it crosses; the national one alone on a small road only
assert says(reason="Bridge closed to all traffic over Wet Weather Stream (VDOT bridge list, inspected Jul 2025)")[0]
no = says(road="SR 73", counts=False, reason="Bridge closed to all traffic over Little River (national bridge list of 2025, inspected Oct 2023; no word of the state's own)")
assert not no[0] and no[2] == "SR 73: bridge closed to all traffic over Little River on the national list of 2025", no
assert not says(counts=False, reason="County Line Road is closed during the week")[0]
assert says(gate="closed")[0] and not says(gate="season")[0] and not says(placed=False, t0=D(2020, 1, 1))[0]
# the Game Commission's roads: closed all year, open on its days, or in summer
ms = lambda *a: dt.datetime(*a).timestamp() * 1000
r = dict(road_name="Dam Road", sgl=75, road_classification="II - Seasonal Road", date_opened_fall=ms(2026, 9, 19), date_closed_fall=ms(2027, 2, 7), date_opened_spring=ms(2027, 4, 24), date_closed_spring=ms(2027, 6, 1), road_exists="Yes")
assert T.pgc_road(r) == ("closed", "Dam Road", "Game land road open to vehicles Sep 19 to Feb 7 and Apr 24 to Jun 1 only"), T.pgc_road(r)
assert T.pgc_road(dict(r, date_opened_fall=None, date_closed_fall=None, date_opened_spring=ms(2026, 4, 1), date_closed_spring=ms(2026, 9, 30)))[0] == "season"
assert T.pgc_road(dict(r, road_classification="III - Admin Road"))[0] == "closed" and T.pgc_road(dict(r, road_exists="Proposed")) is None and T.pgc_road(dict(r, road_classification="I - Public Road")) is None
assert T.pgc_road(dict(r, road_classification="I - Public Road", temporary_closure="Yes", temporary_closure_notes="Closed due to bridge construction."))[2] == "Closed for now: Closed due to bridge construction."
# no list of bridges among the live layers any more (SCDOT's of April 2020; the national one is closedbridges.py's)
assert not any("bridge" in s["key"].lower() for s in T.LIVE)
# the words the step asks: Virginia's shoulders
assert "said = roadclosures.shuts(msg)" in src
assert rc.shuts("On I-81 ... The south right shoulder is closed.") is None
# the seasonal table of the Smokies
pat = re.compile(re.search(r'm = re\.fullmatch\(r"(\(\?:20.*?)", tds\[1\]\)', src)[1])
assert pat.fullmatch("5/14-10/11").groups() == ("5", "14", "10", "11") and pat.fullmatch("2027: 3/5-12/31 2026: Closes 12/31") and not pat.fullmatch("Year-round") and not pat.fullmatch("TBD / closed due to Hurricane Helene impacts")
# no name the step or its helpers use is without a definition (07 can't be run here: it reads the lists)
import ast, builtins
def undefined(path):
    t = ast.parse(open(path, encoding="utf-8").read())
    have = set(dir(builtins)) | {"__file__"}
    for n in ast.walk(t):
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            have.add(n.name)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            have |= {(x.asname or x.name).split(".")[0] for x in n.names}
        elif isinstance(n, ast.arg):
            have.add(n.arg)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            have.add(n.name)
        elif isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
            have.add(n.id)
    star = any(isinstance(n, ast.ImportFrom) and n.names[0].name == "*" for n in ast.walk(t))
    return set() if star else {n.id for n in ast.walk(t) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)} - have
for f in ("07_road_closures", "roadclosures", "waysin", "closuretable", "closuresources", "closedbridges", "caltransroads", "caltransheld", "fspages", "08_hike", "09_drive"):
    assert not undefined(os.path.join(HERE, "..", "scripts", f + ".py")), (f, undefined(os.path.join(HERE, "..", "scripts", f + ".py")))
print("test_closures_07: ok")
