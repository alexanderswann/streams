"""No card offers a link known to be dead (scripts/deadlinks.py, data/links_dead.csv): left out with its source's name kept, or led to its address of today,
in every shape a card's link has: html, a field with an address alone, the land layer's lists. Nobody on the network is asked."""
import collections, csv, datetime as dt, os, re, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "scripts"))
import deadlinks as X

T = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False)
T.write("""kind,link,saw,day,replacement,note
pattern,http://a.gov/lake.asp?id=1,404,2026-12-30,,old lake pages
address,http://a.gov/lake.asp?id=7,404,2026-12-30,https://a.gov/lakes/seven?x=1&y=2,
address,http://b.org/trail,404,2026-12-30,,
host,http://gone.org/,no such host,2026-12-30,,
address,http://gone.org/one,no such host,2026-12-30,https://here.org/one,
""")
T.close()
dead = X.table(T.name)
os.remove(T.name)
# which row speaks: the address's, then the pattern's, then the host's; http or https and a slash at the end make no difference, another number does
for u, now in (("http://a.gov/lake.asp?id=7", "https://a.gov/lakes/seven?x=1&y=2"), ("http://a.gov/lake.asp?id=8", ""), ("https://b.org/trail/", ""), ("http://b.org/trail/2", None), ("http://b.org/", None),
               ("http://gone.org/one", "https://here.org/one"), ("http://gone.org/two", ""), ("http://www.gone.org/two", None), ("https://a.gov/other", None)):
    assert X.today(u, dead) == (u if now is None else now), (u, X.today(u, dead))

n = collections.Counter()
w = lambda s: X.words(s, dead, n)
ok = "<a href='https://ok.gov/' target='_blank'>Satellite view</a>"
# words that name nobody go whole, with the dot or the line before them; a name stays; what isn't dead isn't touched
assert w(f"<div>{ok} · <a href='http://a.gov/lake.asp?id=3' target='_blank'>Agency page ↗</a></div>") == f"<div>{ok}</div>"
assert w("(from USGS)<br><a href='http://b.org/trail' target='_blank'>Source page ↗</a>") == "(from USGS)"
assert w(f"{ok} · <a href=\"http://gone.org/two\">Trout Club ↗</a> · {ok}") == f"{ok} · Trout Club · {ok}"
assert w("<a class='x' href='http://a.gov/lake.asp?id=7' target='_blank'>Agency page ↗</a>") == "<a class='x' href='https://a.gov/lakes/seven?x=1&amp;y=2' target='_blank'>Agency page ↗</a>"
assert w(ok) == ok and w("see http://b.org/trail") == "see http://b.org/trail" and n == {"left out": 3, "replaced": 1}, n

# a map's layers: places' addresses, cards' html, tuples, the land's lists; shapes are not walked
X3D = {"parking": {"features": [{"properties": {"n": "Club lot", "u": "http://b.org/trail", "src": "DCNR"}, "geometry": {"coordinates": [1, 2]}}, {"properties": {"u": "https://ok.gov/"}}]},
       "falls": [{"html": "<b>Falls</b><br><a href='http://gone.org/x'>Source page ↗</a>"}], "lbl": {"place_rules": ({"t": "No swimming", "s": "The club", "u": "http://gone.org/one"},)}}
n = collections.Counter()
assert X.clean(X3D, dead, n) is X3D and n == {"left out": 2, "replaced": 1}, n
assert X3D["parking"]["features"][0]["properties"] == {"n": "Club lot", "u": "", "src": "DCNR"} and X3D["parking"]["features"][1]["properties"]["u"] == "https://ok.gov/"
assert X3D["falls"][0]["html"] == "<b>Falls</b>" and X3D["lbl"]["place_rules"][0] == {"t": "No swimming", "s": "The club", "u": "https://here.org/one"}
LAND = {"y": [["Clare County", "Parcel viewer", "http://gone.org/map", ""]], "o": [["State parks", "http://b.org/trail", "555"]]}
X.clean(LAND, dead)
assert LAND == {"y": [["Clare County", "Parcel viewer", "", ""]], "o": [["State parks", "", "555"]]}
assert X.clean({"u": "http://b.org/trail"}, {"address": {}, "pattern": {}, "host": {}}) == {"u": "http://b.org/trail"}

# the pages read an empty address as no link, never as a link to nowhere
page = {f: open(f"{HERE}/scripts/{f}", encoding="utf-8").read() for f in ("map_land.js", "map_places.js", "map_trails.js", "map_drainages.js")}
assert "o[1] ? `<a" in page["map_land.js"] and "if (!url) return row(" in page["map_land.js"] and "(p.u ? `<a" in page["map_places.js"] and "rule.u ? `<a" in page["map_trails.js"] and "if (p.u) mk" in page["map_drainages.js"]
# the steps that write the cards go through it before they write
s6, st = (open(f"{HERE}/scripts/{f}", encoding="utf-8").read() for f in ("06_map.py", "tiles.py"))
assert 0 < s6.index("deadlinks.clean(X3D") < s6.index('open(f"{MAP_OUT}/map3d_data.js", "w")') < s6.index("tiles.build(MAP_OUT)")
assert st.index("def land(") < st.index("deadlinks.clean(") < st.index("land_core.js\", \"w\"")

# the list itself: whole rows, days that can be read, no row twice, no replacement that is dead too
rows = list(csv.DictReader(open(X.TABLE, encoding="utf-8")))
real = X.table()
assert rows and list(rows[0]) == X.COLS and sum(map(len, real.values())) == len(rows)
for r in rows:
    assert r["kind"] in real and r["link"].startswith("http") and r["saw"] and r["note"] and dt.date.fromisoformat(r["day"]), r
    assert not r["replacement"] or r["replacement"].startswith("https://") and X.today(r["replacement"], real) == r["replacement"], r
assert X.today("http://www.dgif.virginia.gov/fishing/waterbodies/display.asp?id=122", real) == "https://dwr.virginia.gov/waterbody/smith-mountain-lake/"
print("ok")
