"""Below a dam and without a gauge a creek has no number for today, and its card says why in plain words: how much of its water the dam holds, and that no gauge says what it lets down (the overview,
2026-12-31: a good creek mustn't look like missing data). Run: python tests/test_why_no_number.py"""
import json, os, shutil, subprocess, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
js = open(f"{R}/scripts/map_today.js", encoding="utf-8").read()
cut = lambda a, b: js[js.index(a):js.index(b, js.index(a))]
assert "const unk = R.unk === 1 ? whyDam(R, p) :" in js and "`no gauge on ${ungauged(who)} says how much there is today`" in js
if shutil.which("osascript"):
    code = "let asof = null; const X = {}, D = {hd: [[14, 0, \"3,2\"], [30, 1, \"1\"], [64, 0, \"7\"], [400, 0, \"8\"], [900, 0, \"9\"]]}, silent = R => R.s || \"\", riverOf = R => R.v || null, LBLX = () => ({gauge_list: [[\"1\", \"Big Creek Near Town, Va\"]]});\n" + \
        cut("    X.hd = new Map();", "    X.arm = new Set") + cut("  const ungauged = p =>", "\n") + "\n" + cut("  const water = p =>", "\n") + "\n" + cut("  const DAM = ", "\n") + "\n" + cut("  const daysHeld = ", "  const usualFor = ") + \
        """const o = [whyDam({i: 5}, {n: "Dry Run"}), whyDam({i: 1}, {n: "Pedlar River"}), whyDam({i: 3}, {n: "Big Creek"}), whyDam({i: 99}, {}), whyDam({i: 5, s: "sent nothing"}, {}) === DAM, whyDam({i: 5, v: {}}, {}) === DAM, [7, 8, 9].map(i => whyDam({i}, {}).split(" of this")[0])];
        asof = "2026-06-08"; o.push(whyDam({i: 5}, {}), whyDam({i: 1}, {})); JSON.stringify(o)"""
    o = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert o[0] == "The dam above holds about 14 days of this creek's water, and no gauge on this creek says how much it lets down today.", o[0]
    assert o[1] == "The dams above hold about 30 days of this river's water, and no gauge on this stretch of river says how much they let down today.", o[1]
    assert "no gauge on this stretch of creek says" in o[2] and "about 14 days" in o[2], o[2]                  # (a gauge elsewhere on it)
    assert o[3] == "A dam above holds back this creek's water, and no gauge on this creek says how much it lets down today.", o[3]      # nobody states its size
    assert o[4] and o[5] and o[6] == ["The dam above holds about 2 months", "The dam above holds about a year", "The dam above holds about 2 years"], o
    assert o[7].endswith("it lets down that day.") and o[8].endswith("they let down that day."), o
# the days: only what the dams' list states, two figures, the nearest line of the stretch's own size
os.environ.setdefault("AREA", "lexington_va"); sys.path.insert(0, f"{R}/scripts")
import geopandas as gpd, numpy as np, pandas as pd, todaylive
from shapely.geometry import LineString, Point
line = lambda y: LineString([(0, y), (1000, y)])
held = gpd.GeoDataFrame(dict(totdasqkm=[20.0, 20.0, 400.0, 20.0], days=[14.4, 31.0, 90.0, 200.0], said=[14.4, 31.0, 90.0, 0.0], one=[True, False, True, True]), geometry=[line(0), line(100), line(10), line(5000)], crs=5070)
rp = gpd.GeoDataFrame(geometry=[Point(500, 5), Point(500, 90), Point(500, 5001), Point(500, 4), Point(500, 9000)], crs=5070)
got = todaylive.held_days(rp, np.array([20.0, 21.0, 20.0, 390.0, 20.0]), {0, 1, 2, 3, 4}, held)
assert got == [[14, 0, "0"], [31, 1, "1"], [90, 0, "3"]], got
assert todaylive.held_days(rp, np.array([20.0] * 5), set(), held) == []
print("why there is no number: ok")
