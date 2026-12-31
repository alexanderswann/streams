"""A map's flow table and the map must be of one build (tools/today_test/flow_model/fitcheck.py, run by the test site's deploy.sh): a new build
numbers its stretches again, and the same number is then another creek"""
import base64, gzip, json, os, sys, tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, f"{HERE}/../tools/today_test/flow_model")
import fitcheck

d = tempfile.mkdtemp()
lows = [round(0.05 * 1.13 ** i, 3) for i in range(60)]
import math


def table(ids, f=0, figures=dict(stretches=60, without=1), keep=True):
    rows = "sid,l,s,k,x,f,w" + ",keep,keepq" * keep + "\n" + "".join(f"{s},{round(100 * math.log(v))},0,0,0,{f},{',0,0' * keep}\n" for s, v in zip(ids, lows))
    open(f"{d}/x_flow.csv.gz.b64", "w").write(base64.b64encode(gzip.compress(rows.encode())).decode())
    json.dump(dict(shapes=[[0] * 24], **({"figures": figures} if figures else {})), open(f"{d}/x_flow.json", "w"))


def cards(ids, k=1.0):
    open(f"{d}/stream_reaches_ranked.csv", "w").write("sid,low_cfs\n" + "".join(f"{s},{v * k}\n" for s, v in zip(ids, lows)))


ids = [f"r:s{i}" for i in range(60)]
cards(ids); table(ids)
ok, say = fitcheck.check("x", d, d)
assert ok and say.endswith(". ok"), say
table(ids[7:] + ids[:7])                       # the same numbers, other creeks
ok, say = fitcheck.check("x", d, d)
assert not ok and "NOT THIS MAP'S TABLE" in say, say
table(ids[:-1] + ["r:s99"])                    # a stretch the map doesn't have
assert not fitcheck.check("x", d, d)[0]
# a map whose stretches lacked the soil figures can't go out quietly, nor one that doesn't say (Central Vermont until 2026-12-30: 98 in 100)
table(ids, figures=dict(stretches=60, without=59))
ok, say = fitcheck.check("x", d, d)
assert not ok and "SOIL FIGURES WERE MISSING on 59 of 60" in say, say
table(ids, figures=None)
assert not fitcheck.check("x", d, d)[0]
# nor one that lost sight of the earlier warnings: a warning on big water goes only where a gauge backs the lower figure (keepwords.py)
table(ids, keep=False)
ok, say = fitcheck.check("x", d, d)
assert not ok and "earlier warnings" in say, say
half = [v if i % 5 else v * 1.6 for i, v in enumerate(lows)]      # a card in five with another late-summer flow: it belongs, and it is said
table(ids)
open(f"{d}/stream_reaches_ranked.csv", "w").write("sid,low_cfs\n" + "".join(f"{s},{v}\n" for s, v in zip(ids, half)))
ok, say = fitcheck.check("x", d, d)
assert ok and "two late-summer flows" in say, say
# the spring map's files go by the same numbers: another build's would call other creeks spring-fed (Lexington, 2026-12-31: 16 in 100 kept theirs)
assert fitcheck.springs("x", d, d) == (True, ""), "a map without them"


def springs(ids, names, reach):
    rows = "sid,name,sq_mi\n" + "".join(f"{s},{n},{1 + i}\n" for i, (s, n) in enumerate(zip(ids, names)))
    open(f"{d}/x_springs.csv.gz.b64", "w").write(base64.b64encode(gzip.compress(rows.encode())).decode())
    json.dump(dict(curves=[], reach={s: [0, 1, 0, 9] for s in reach}, flow_ordinary=[]), open(f"{d}/x_curves.json", "w"))


names = [f"Creek {i}" for i in range(60)]
open(f"{d}/stream_reaches_ranked.csv", "w").write("sid,name,area_full_km2\n" + "".join(f"{s},{n},{(1 + i) * 2.59}\n" for i, (s, n) in enumerate(zip(ids, names))))
springs(ids, names, ids[:3])
ok, say = fitcheck.springs("x", d, d)
assert ok and say.endswith("ok"), say
springs(ids[7:] + ids[:7], names, ids[:3])     # the same numbers on other creeks
assert not fitcheck.springs("x", d, d)[0]
springs(ids, names, ["r:s99"])                 # a thermometer on a stretch the map doesn't have
assert not fitcheck.springs("x", d, d)[0]
springs(ids[:-1], names[:-1], [])
assert not fitcheck.springs("x", d, d)[0]
s = open(f"{HERE}/../tools/test_site/deploy.sh").read()
assert "flow_model/fitcheck.py $m output/$m data/today" in s and s.index("fitcheck.py") < s.index("  # 4. "), "the deploy asks before it goes on"
# ... every table on file says it, and the step that learns stops before it writes one
import glob
F = f"{HERE}/../"
for p in glob.glob(f"{F}data/today/*_flow.json"):
    g = json.load(open(p)).get("figures")
    assert g and g["without"] <= fitcheck.LACK * g["stretches"], (p, g)
    head = gzip.decompress(base64.b64decode(open(p.replace(".json", ".csv.gz.b64")).read())).decode().split("\n")[0].split(",")
    assert {"keep", "keepq"} <= set(head), (p, head)
s = open(f"{F}tools/today_test/flow_model/lexuse.py").read()
assert s.index("STOP: {len(lack)} figures") < s.index("without=int(") < s.index("late-summer usual cfs per sq mi"), "stops before the table, and counts"
print("flow_fitcheck: ok")
