"""The lidar-share guard (scripts/lidarshare.py, 2026-12-10): a lidar-reading step whose share of the creeks read on
lidar falls more than a few points below the map's previous build stops, and batch.sh's gate row fails. The numbers
are 2026-12-03's: W NC's 05f ran with lidar along 1,908 of 12,988 km of creeks where the build before had 89 %.
Run:
    .venv/bin/python tests/test_lidarshare.py"""
import json, os, subprocess, sys, tempfile, types
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, SCRIPTS)
import lidarshare as LS
os.environ["BASELINES"] = tempfile.mkdtemp()          # (not the project's: a first build stays a first build)

KM = 1000.0
T = "2026-12-10 09:00"

# a first build records, and never stops
rec, msg = LS.judge("05f_falls", 11_560 * KM, 12_988 * KM, {}, now=T)
assert msg is None and abs(rec["05f_falls"]["share"] - 0.89) < 0.001, rec
assert rec["05f_falls"]["total_mi"] == round(12_988_000 / 1609.344, 1)

# 2026-12-03: the same map, a machine with 15 % of its lidar: stops, names the cause, keeps the record
rec2, msg = LS.judge("05f_falls", 1_908 * KM, 12_988 * KM, rec, now=T)
assert msg and "lacks the map's tiles" in msg and "89%" in msg and "15%" in msg and " mi)" in msg, msg
assert rec2["05f_falls"]["share"] == rec["05f_falls"]["share"], "the record must stay the good build's"
assert rec2["05f_falls"]["stopped"]["share"] == round(1908 / 12988, 4)
assert "STOP w_nc 05f_falls" in LS.stopped(rec2, "w_nc", "05f_falls")
assert LS.stopped(rec, "w_nc", "05f_falls") is None
assert LS.stopped(rec2, "w_nc", "05f_falls", since=rec2["05f_falls"]["stopped"]["t"] + 1) is None, "an older stop is not this run's"

# running again on the same machine stops again (the record was not lowered)
_, msg = LS.judge("05f_falls", 1_908 * KM, 12_988 * KM, rec2, now=T)
assert msg, "a second run on the same machine must stop too"

# a drop within the allowance (5 points) passes and clears the stopped attempt; a rise passes
rec3, msg = LS.judge("05f_falls", 0.85 * 12_988 * KM, 12_988 * KM, rec2, now=T)
assert msg is None and "stopped" not in rec3["05f_falls"] and rec3["05f_falls"]["share"] == 0.85
rec4, msg = LS.judge("05f_falls", 0.99 * 12_988 * KM, 12_988 * KM, rec3, now=T)
assert msg is None and rec4["05f_falls"]["share"] == 0.99
_, msg = LS.judge("05f_falls", 0.80 * 12_988 * KM, 12_988 * KM, rec3, drop=3, now=T)
assert msg, "LIDAR_SHARE_DROP sets the allowance"

# LIDAR_SHARE_OK: the drop is recorded, marked accepted
rec5, msg = LS.judge("05f_falls", 1_908 * KM, 12_988 * KM, rec, accept=True, now=T)
assert msg is None and rec5["05f_falls"]["share"] == round(1908 / 12988, 4) and "accepted" in rec5["05f_falls"]

# steps are kept apart; nothing read (no creek to trace) leaves the record as it was
rec6, msg = LS.judge("05e_trace_lines", 0.0, 0.0, rec, now=T)
assert msg is None and rec6 == rec
rec7, _ = LS.judge("05e_trace_lines", 99.0, 100.0, rec, now=T)
assert set(rec7) == {"05f_falls", "05e_trace_lines"} and rec7["05f_falls"] == rec["05f_falls"]

# check(), as a step calls it: SystemExit on the drop, the file keeps the record and the attempt
with tempfile.TemporaryDirectory() as d:
    out = os.path.join(d, "w_nc")
    sys.modules["config"] = types.SimpleNamespace(AREA="w_nc", MAP_OUT=out)
    LS.check("05f_falls", 11_560 * KM, 12_988 * KM)
    try:
        LS.check("05f_falls", 1_908 * KM, 12_988 * KM)
        raise AssertionError("check() did not stop on the drop")
    except SystemExit as ex:
        assert ex.code == 3
    r = LS.load(out)
    assert abs(r["05f_falls"]["share"] - 0.89) < 0.001 and "stopped" in r["05f_falls"]
    os.environ["LIDAR_SHARE_OK"] = "1"
    try:
        LS.check("05f_falls", 1_908 * KM, 12_988 * KM)
    finally:
        del os.environ["LIDAR_SHARE_OK"]
    assert "accepted" in LS.load(out)["05f_falls"] and "stopped" not in LS.load(out)["05f_falls"]
    del sys.modules["config"]

# the gate row (batch.sh): FAIL on a stopped step or a share below the live map's; JUDGE on an accepted drop
with tempfile.TemporaryDirectory() as d:
    now, old = os.path.join(d, "now"), os.path.join(d, "old")
    put = lambda root, m, r: (os.makedirs(os.path.join(root, m), exist_ok=True),
                              json.dump(r, open(os.path.join(root, m, "lidar_share.json"), "w")))
    good = {"05e_trace_lines": dict(share=0.99, at=T), "05f_falls": dict(share=0.89, at=T)}
    put(old, "w_nc", good); put(old, "la", good); put(old, "smokies", good); put(old, "central_pa", good)
    put(now, "la", good)                                                          # the same: ok
    put(now, "w_nc", {**good, "05f_falls": dict(share=0.15, at=T)})               # lower, not stopped: FAIL
    put(now, "smokies", {**good, "05f_falls": dict(share=0.15, at=T, accepted="LIDAR_SHARE_OK")})   # JUDGE
    put(now, "central_pa", rec2 | {"05e_trace_lines": dict(share=0.99, at=T)})    # stopped: FAIL
    put(now, "ne_ct", good)                                                       # no live record yet: ok
    R = {m: (v, t) for m, v, t in LS.compare(now, old, ["la", "w_nc", "smokies", "central_pa", "ne_ct"])}
    assert R["la"][0] == "ok" and R["ne_ct"][0] == "ok" and "no record yet" in R["ne_ct"][1], R
    assert R["w_nc"][0] == "FAIL" and "DOWN 74 points" in R["w_nc"][1], R["w_nc"]
    assert R["smokies"][0] == "JUDGE" and R["central_pa"][0] == "FAIL" and "STOPPED" in R["central_pa"][1], R
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "lidarshare.py"), "compare", now, old, "la", "ne_ct"],
                       capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout.splitlines()[-1].startswith("ALL ok 2 map(s)"), p.stdout + p.stderr
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "lidarshare.py"), "compare", now, old, "la", "w_nc", "smokies"],
                       capture_output=True, text=True)
    assert p.stdout.splitlines()[-1].startswith("ALL FAIL 3 map(s); FAIL: w_nc; JUDGE: smokies"), p.stdout
# LIDAR_STORE_ONLY: held to what the store reaches
r0 = {"05f_falls": dict(share=0.89, at="x")}
r, m = LS.judge("05f_falls", 70, 100, r0, reach_m=72)          # the store holds no more than that: taken, JUDGE
assert m is None and r["05f_falls"]["accepted"].startswith("LIDAR_STORE_ONLY (the store reaches 72%)"), (r, m)
assert LS.judge("05f_falls", 70, 100, r0, reach_m=88)[1]          # the store has it, the step didn't read it: STOP
assert LS.judge("05f_falls", 15, 100, r0, reach_m=15)[1]          # not this map's store: STOP
assert LS.judge("05f_falls", 88, 100, r0, reach_m=88)[1] is None and "accepted" not in LS.judge("05f_falls", 88, 100, r0, reach_m=88)[0]["05f_falls"]
# no record of its own: held against the newest pub_* baseline (jackson, 2026-12-16: 63 untraced reaches live, 1,313 new)
with tempfile.TemporaryDirectory() as d:
    import geopandas as gpd
    from shapely.geometry import LineString
    line = lambda y, m: LineString([(0, y), (m, y)])
    for name, age, no in (("pub_old", 100, 5000), ("pub_new", 0, 100)):
        p = os.path.join(d, name, "output", "jackson")
        os.makedirs(p)
        os.makedirs(os.path.join(d, name, "data"))
        gpd.GeoDataFrame(dict(kept=["traced", "no_lidar", "in_lake", "short"]),
                         geometry=[line(0, 9900), line(1, no), line(2, 7000), line(3, 10)], crs=32612
                         ).to_file(os.path.join(p, "streams_traced.gpkg"), driver="GPKG")
        open(os.path.join(d, name, "data", "late_jackson.log"), "w").write(
            "lidar along 8449 of 8530 scanned reaches (6,523 of 6,591 km)\n")
        open(os.path.join(d, name, "BASELINE.txt"), "w").write(name)
        os.utime(os.path.join(d, name, "BASELINE.txt"), (1e9 - age,) * 2)
    os.environ["BASELINES"] = d
    assert LS.live("05e_trace_lines", "jackson") == (0.99, "pub_new"), LS.live("05e_trace_lines", "jackson")
    assert abs(LS.live("05f_falls", "jackson")[0] - 6523 / 6591) < 1e-9
    assert LS.live("05e_trace_lines", "new_map") is None
    out = os.path.join(d, "now", "jackson")
    sys.modules["config"] = types.SimpleNamespace(AREA="jackson", MAP_OUT=out)
    for _ in range(2):                                  # a rerun on the same machine stops again
        try:
            LS.check("05e_trace_lines", 85 * KM, 100 * KM, reach_m=0.99 * 100 * KM, untraced=(1313, 942 * 1609.344))
            raise AssertionError("no stop against the live map")
        except SystemExit as ex:
            assert ex.code == 3
    r = LS.load(out)
    assert "share" not in r["05e_trace_lines"] and "record of 99%" in LS.stopped(r, "jackson", "05e_trace_lines")
    cmp = lambda: subprocess.run([sys.executable, os.path.join(SCRIPTS, "lidarshare.py"), "compare", os.path.join(d, "now"),
                                  os.path.join(d, "pub_new", "output"), "jackson"], capture_output=True, text=True).stdout
    s = cmp()
    print(s, end="")
    assert "ALL FAIL" in s and "untraced for want of tiles: jackson 1,313 reaches (942 mi)" in s, s
    # the record a build made before this check had one (85 %) still fails the gate against the live map's files
    json.dump({"05e_trace_lines": dict(share=0.85, at=T)}, open(os.path.join(out, "lidar_share.json"), "w"))
    s = cmp()
    assert "ALL FAIL" in s and "DOWN 14 points" in s, s
    del sys.modules["config"]

print("test_lidarshare: ok")
