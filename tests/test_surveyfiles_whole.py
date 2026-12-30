"""surveyfiles.py keeps whole tables: every page of a Socrata table under its own `where`, an ArcGIS error is a failure and
never "nothing there", a table without shapes is placed by its service's layers, a survey that counted no fish names none
(2026-12-25: 1,000 of 119,632 creel records were kept as the whole)."""
import csv, gzip, io, json, os, sys, tempfile
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import netfetch, surveyfiles as sf

B = (-80.0, 40.0, -77.0, 42.0)


class R:
    def __init__(self, js): self.js, self.content = js, json.dumps(js).encode()
    def json(self): return self.js


def with_answers(answer):
    asked = []
    def fetch(method, url, params=None, data=None, **kw):
        asked.append((url, dict(params or data or {})))
        return R(answer(url, dict(params or data or {})))
    netfetch.fetch = fetch
    sf.NATIONAL = tempfile.mkdtemp()
    return asked


# Socrata: all pages, the source's own where, no species where nothing was counted
rows = [dict(ev=str(i), species="Coho salmon" if i % 2 else "Chinook salmon", live="0" if i < 3 else "2", dead="1" if i == 1 else "0",
             w="Hamilton Cr (28.0303)", y="2020", la="41.0", lo="-78.0") for i in range(120)]
sf.SOCRATA_PAGE = 50
asked = with_answers(lambda u, q: rows[q["$offset"]:q["$offset"] + q["$limit"]])
s = dict(key="t", type="socrata", file_url="https://x.gov/resource/a.json", where="wria='28'", species_field="species",
         count_fields=["live", "dead"], sample_fields=["w", "y"], year_field="y", water_field="w", water_drop=r"\s*\([\d.]+\)\s*$",
         lat_field="la", lon_field="lo")
got = sf.samples(s, B)
assert [q["$offset"] for _u, q in asked] == [0, 50, 100] and all(q["$where"] == "wria='28'" for _u, q in asked), asked
assert len(got) == 1 and got.water[0] == "Hamilton Cr" and set(got.species[0].split(", ")) == {"chinook salmon", "coho salmon"}, got
n = len(asked); sf.samples(s, B); assert len(asked) == n, "the copy wasn't read"
asked = with_answers(lambda u, q: rows[:1] if q["$offset"] == 0 else [])
assert sf.samples(s, B).species.tolist() == [""], "a survey that counted no fish named one"

# ArcGIS: an error answer is not an empty layer
with_answers(lambda u, q: {"error": {"code": 400, "message": "Invalid URL"}})
a = dict(key="e", type="arcgis", layer_url="https://x.gov/MapServer/0 (points)", species_field="sp", sample_fields=[])
try:
    sf._arcgis(a, B)
except netfetch.FetchError:
    pass
else:
    raise AssertionError("an error was kept as an empty layer")
assert not len(sf.samples(a, B)) and not os.listdir(f"{sf.NATIONAL}/survey_files"), "an error was kept"

# a table with no shapes, placed by the layers beside it
def service(u, q):
    n = u.split("/")[-2]
    table = {1: dict(K="a", sp="Brown Trout", W="Pine Creek"), 2: dict(K="a", sp="Walleye", W="Pine Creek"),
             3: dict(K="b", sp="Walleye", W="Bald Lake"), 4: dict(K="z", sp="Walleye", W="Elsewhere")}
    if q.get("returnIdsOnly"):
        assert n == "2" or q["geometry"].startswith("-80"), "the places are asked for inside the box"
        return dict(objectIds=list(table) if n == "2" else [1])
    if n == "2":
        return dict(features=[dict(attributes=table[int(i)]) for i in q["objectIds"].split(",")])
    return dict(features=[dict(properties=dict(K="b" if n == "0" else "a"), geometry=dict(coordinates=[-78.0, 41.0 + int(n) / 10]))])
with_answers(service)
u = "https://x.gov/MapServer"
p = dict(key="p", type="arcgis", layer_url=f"{u}/2", place_layers=[f"{u}/0", f"{u}/1"], lake_layers=[f"{u}/0"], join_field="K",
         lake_field="_lake", lake_value="True", species_field="sp", sample_fields=["K"], water_field="W")
got = sf.samples(p, B).set_index("water")
assert list(got.index) == ["Pine Creek", "Bald Lake"] and got.lake.to_dict() == {"Pine Creek": False, "Bald Lake": True}, got
assert got.species["Pine Creek"] == "brown trout, walleye" and round(got.lat["Pine Creek"], 1) == 41.1, got

# one water's interviews, with no place of their own
with_answers(lambda u, q: dict(objectIds=[1, 2]) if q.get("returnIdsOnly") else
             dict(features=[dict(attributes=dict(d=1664841600000, rb=1, bn=0)), dict(attributes=dict(d=1696377600000, rb=0, bn=2))]))
c = dict(key="c", type="arcgis", layer_url=f"{u}/0", place=[-78.2, 41.2], water_value="Toccoa River", date_field="d", sample_fields=[],
         species_columns={"rb": "rainbow trout", "bn": "brown trout"})
got = sf.samples(c, B)
assert got.species.tolist() == ["rainbow trout", "brown trout"] and got.year.tolist() == [2022, 2023] and set(got.lon) == {-78.2}, got

# the hatchery tables: pages of Socrata's csv under one header, every row the same width
import troutdata as td
page = "a,b,c\n" + "".join(f'{i},,"x, {i}"\n' for i in range(50000))
last = "a,b,c\n7,late,\n"
td.time.sleep = lambda s: None
class C(R):
    def __init__(self, t): self.status_code, self.content = 200, t.encode()
netfetch.request = lambda m, url, params=None, **kw: C(page if params["$offset"] == 0 else last)
f = f"{sf.NATIONAL}/w.csv.gz"
td._soc_to_file("zz", f)
got = list(csv.reader(gzip.open(f, "rt")))
assert len(got) == 50002 and {len(r) for r in got} == {3} and got[-1] == ["7", "late", ""] and got[5] == ["4", "", "x, 4"], (len(got), got[-1])
print("test_surveyfiles_whole OK")

# a `member` is the end of a file's name in the zip, not words about it: with words no file ever matched, and California's fish
# tissue samples were read on no map (StopIteration in every build's log until 2026-12-29)
_L = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "survey_sources.json"), encoding="utf-8"))
_w = [s["key"] for s in (_L if isinstance(_L, list) else _L["sources"]) if s.get("member") and not s.get("habitat_only") and (" (" in s["member"] or ", " in s["member"])]
assert not _w, _w
print("test_surveyfiles_whole: a zip's file is named by its name: OK")
