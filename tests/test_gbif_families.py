"""gbiffish.records: a family GBIF doesn't answer for is left out alone and named (n_georgia and se_pa, 2026-12-17: the
sunfishes' list timed out and every GBIF trout went with it); the publish gate hears of the families the maps show; a
list too long to page through is read in four boxes."""
import os, sys
os.environ.setdefault("AREA", "ne_ct")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from shapely.geometry import box
import gbiffish as g, netfetch, fishspecies, wqpfish

row = lambda sp: dict(datasetKey="k", species=sp, year=2020, decimalLatitude=34.71234, decimalLongitude=-84.01234,
                      coordinateUncertaintyInMeters=30, basisOfRecord="HUMAN_OBSERVATION", occurrenceStatus="PRESENT",
                      locality=None, waterBody=None, informationWithheld=None)
DATA = {1: [row("trout")], 2: [row("bass")], 3: [row("dace")]}
down = set()
def last_good(tag, fetch, what, also=()):
    if tag == "gbif-fish-datasets" and "titles" in down:
        raise netfetch.FetchError("no usable answer")
    if tag.startswith("gbif-fish-datasets"):
        return {"k": "A survey"}
    key = int(tag.split("-")[2])
    if key in down:
        raise netfetch.FetchError("no usable answer from api.gbif.org after 3 tries")
    return DATA[key]
g.taxon_keys = lambda: {"Centrarchidae": 2, "Leuciscidae": 3, "Salmonidae": 1}
g.netfetch.fresh_copy, g.netfetch.last_good = (lambda *a: None), last_good
wqpfish.common_name = fishspecies.name = lambda s: s
read = lambda: (sorted(x for s in g.records((-85, 34, -83, 35), box(-1e9, -1e9, 1e9, 1e9)).species for x in s.split(", ")),
                [m["source"] for m in g.missing])
assert read() == (["bass", "dace", "trout"], [])
down = {2}
assert read() == (["dace", "trout"], []), read()                       # not shown on the maps: a NOTE, no more
down = {1}
assert read() == (["bass", "dace"], ["gbif_fish (Salmonidae)"]), read()
down = {"titles"}
assert read() == ([], ["gbif_fish (all)"]), read()
DATA_, down = DATA, set()
DATA = {k: [] for k in DATA_}                       # every family answers, none has a record: a map with no GBIF fish at all is named
assert read() == ([], ["gbif_fish (all)"]), read()
DATA = DATA_
def no_taxa():
    raise netfetch.FetchError("no usable answer")
g.taxon_keys, down = no_taxa, set()
assert read() == ([], ["gbif_fish (all)"]), read()
# a network that is gone altogether stops the step: every source after it would be left out too
def gone():
    raise netfetch.NetworkDown("the network is down")
g.taxon_keys = gone
os.environ.pop("NET_FAIL", None)
try:
    read()
    raise AssertionError("went on without a network")
except netfetch.NetworkDown:
    pass

# the long list: 20,000 records in the box, 5,000 in each quarter
asked = []
def get(path, **p):
    (s, n), (w, e) = ([float(v) for v in p[k].split(",")] for k in ("decimalLatitude", "decimalLongitude"))
    count = 20000 if e - w > 1.5 else 5000
    if p["limit"] == 0:
        return {"count": count}
    asked.append((p["offset"], round(e - w, 2)))
    return {"results": [row("bass")] * 300, "endOfRecords": p["offset"] + 300 >= count}
g._get, g.time.sleep = get, lambda s: None
g._search(2, (-85, 34, -83, 35))
assert len(asked) == 4 * 17 and max(o for o, _ in asked) < g.DEEP and {w for _, w in asked} == {1.0}, (len(asked), asked[:3])
print("test_gbif_families: ok")
