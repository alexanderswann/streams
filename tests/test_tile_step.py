"""06t_tiles.py's manners (2026-12-30): a file it needs that isn't there is named before anything is written; its line goes into the build stamp of
the map folder it was given; a look (--check) or a run that stops early leaves the line of the last real run; and the publish gate judges a map whose
tiles it wrote again by 06_map's run too."""
import contextlib, importlib.util, io, json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("AREA", "central_vt")
os.environ["BUILD_STAMP"] = "off"
sys.path.insert(0, f"{ROOT}/scripts")
import build_stamp as B, creekfacts, tiles, troutkinds as K

spec = importlib.util.spec_from_file_location("t06", f"{ROOT}/scripts/06t_tiles.py")
T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)


def put(p, text="x"):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(text)


def stops(fn):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            fn()
    except SystemExit as e:
        return str(e)
    return None


with tempfile.TemporaryDirectory() as t:
    # ---- a missing file is named, and nothing is written ----
    out = f"{t}/map"
    st = lambda **p: {"type": "Feature", "properties": p, "geometry": {"type": "LineString", "coordinates": [[-72.9, 44.2], [-72.89, 44.2]]}}
    D = {"streams": {"features": [st(x=-72.9, y=44.2, la="o", tk="b;l;n;;;;;40;lw:VT list")]}, "relief": [{"u": "one/hillshade.png", "b": [0, 0, 1, 1]}]}
    whole = {"map3d_data.js": "window.MAP3D=" + json.dumps(D) + ";\n", "map3d_layers.js": "if (window.MAP3D) Object.assign(window.MAP3D, {});\n", "routes_data.js": 'window.R={"s":[],"l":[]};\n',
             "land_data.js": "window.L={};", "one/hillshade.png": "x", "stream_reaches_ranked.csv": "x", "streams_drawn.gpkg": "x", "context/wild_trout_waters.gpkg": "x",
             **{f"context/kinds_{n}.csv.gz": "x" for n in K.PARTS}}
    for f, text in whole.items():
        put(f"{out}/{f}", text)
    said, keep = [], (B.to, creekfacts.add, T.kinds, tiles.build)
    B.to = lambda folder: said.append(("stamp", folder))
    creekfacts.add = lambda D_, o, R: said.append("facts")
    T.kinds = lambda D_, o: said.append("kinds")
    tiles.build = lambda src, o, D_, R: said.append("tiles")
    try:
        for f, text in whole.items():
            os.remove(f"{out}/{f}")
            why = stops(lambda: T.main(out))
            assert why and f"{out}/{f}" in why and "nothing written" in why and why.count(out) == 1, (f, why)
            put(f"{out}/{f}", text)
        for name in ("MODEL", "SIZES", "SAMPLES"):
            was = getattr(K, name)
            setattr(K, name, f"{t}/gone/{name}.json")
            why = stops(lambda: T.main(out))
            setattr(K, name, was)
            assert why and f"{t}/gone/{name}.json" in why, (name, why)
        assert set(said) == {("stamp", None)}, said                                  # stopped before any work, no line
        # ---- a look leaves the stamp alone; a real run names the folder before it writes ----
        said.clear(); assert stops(lambda: T.main(out, check=True)) is None and said == [("stamp", None), "facts", "kinds"], said
        said.clear(); assert stops(lambda: T.main(out)) is None and said == [("stamp", None), "facts", "kinds", ("stamp", out), "tiles"], said
        # a map without land and kinds needs neither's files
        put(f"{out}/map3d_data.js", "window.MAP3D=" + json.dumps({"streams": {"features": [st(x=1)]}}) + ";\n")
        shutil.rmtree(f"{out}/context"); os.remove(f"{out}/land_data.js"); os.remove(f"{out}/streams_drawn.gpkg")
        assert stops(lambda: T.main(out)) is None
    finally:
        B.to, creekfacts.add, T.kinds, tiles.build = keep

    # ---- the line itself: a step of this name in a small project of its own ----
    p = f"{t}/project"
    put(f"{p}/scripts/config.py", "import os, build_stamp\nbuild_stamp.start(os.environ['AREA'], None)\n")
    shutil.copy(f"{ROOT}/scripts/build_stamp.py", f"{p}/scripts/build_stamp.py")
    put(f"{p}/scripts/06t_tiles.py", "import sys, config, build_stamp\nwhat, out = sys.argv[1:]\nbuild_stamp.to(None)\nif what == 'look': sys.exit()\nif what == 'stop': raise SystemExit('no file')\n"
        "build_stamp.to(out)\nopen(out + '/index.js', 'w').write(what)\nif what == 'crash': raise ValueError('x')\n")
    git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", p, *a], check=True, capture_output=True, text=True).stdout.strip()
    git("init", "-q"); git("add", "-A"); git("commit", "-q", "-m", "one")
    env = {k: v for k, v in os.environ.items() if k != "BUILD_STAMP"} | {"AREA": "aa"}
    there = f"{t}/elsewhere"
    put(f"{there}/build_stamp.json", json.dumps({"area": "aa", "runs": {"06_map/all": {"step": "06_map"}}}))
    run = lambda what: subprocess.run([sys.executable, f"{p}/scripts/06t_tiles.py", what, there], env=env, capture_output=True, text=True)
    lines = lambda: json.load(open(f"{there}/build_stamp.json"))["runs"]
    r = run("write"); assert r.returncode == 0 and not r.stderr, r.stderr
    first = lines()["06t_tiles/all"]
    s = os.stat(f"{there}/index.js")
    assert first["wrote"] == {"index.js": [s.st_mtime_ns, s.st_size]} and first["commit"] == git("rev-parse", "HEAD") and first["uncommitted"] == [], first
    assert "scripts/06t_tiles.py" in first["code"] and "06_map/all" in lines() and not os.path.exists(f"{p}/output/aa/build_stamp.json")
    for what in ("look", "stop"):
        run(what); assert lines()["06t_tiles/all"] == first, what
    run("crash"); assert lines()["06t_tiles/all"]["status"] == "failed"

    # ---- the publish gate ----
    g = f"{t}/gate"
    put(f"{g}/output/aa/index.js"); put(f"{g}/output/aa/profiles_index.js"); put(f"{g}/output/aa/public_core.js")
    of = lambda f: [os.stat(f"{g}/output/aa/{f}").st_mtime_ns, os.stat(f"{g}/output/aa/{f}").st_size]
    rec = lambda step, at, wrote=(), **k: {"step": step, "box": "all", "started": at, "ended": at + 1, "started_at": str(at), "status": "ended", "commit": "c", "code": {}, "uncommitted": [],
                                           "edited_during": [], "changed_data": True, "wrote": {f: of(f) for f in wrote}, **k}
    keep = {k: getattr(B, k) for k in ("ROOT", "load", "_checks_status", "_area_boxes", "_git")}

    def gate(*runs):
        B.ROOT, B._checks_status, B._area_boxes, B._git = g, lambda: [], lambda a: None, lambda *a, **k: ""
        B.load = lambda a: {"runs": {f"{r['step']}/all": r for r in runs}}
        got = io.StringIO()
        try:
            with contextlib.redirect_stdout(got):
                B.gate(["docs/aa/index.js"])
        finally:
            for k, v in keep.items():
                setattr(B, k, v)
        return [x for x in got.getvalue().split("\n") if x.startswith("REFUSED")]

    score, profiles, ours = rec("05_score", 10), rec("12_profiles", 30, ["profiles_index.js"]), rec("06t_tiles", 50, ["index.js"])
    assert gate(score, rec("06_map", 20), profiles, ours) == []                      # clean; the profiles are not out of date by it
    public = lambda at: rec("11h_public", at, ["public_core.js"])
    again = gate(score, rec("06_map", 20), public(30), ours)                         # its lines carry the scores of before
    assert len(again) == 1 and "aa/public_core.js: 06t_tiles changed data after 11h_public started: rebuild from 11h_public" in again[0], again
    assert gate(score, rec("06_map", 20), public(60), ours) == []
    late = gate(rec("05_score", 40), rec("06_map", 20), ours)
    assert len(late) == 1 and "05_score changed data after 06_map started" in late[0], late      # older than the scores, though written after them
    assert any("06_map ran on uncommitted code: scripts/x.py" in x for x in gate(score, rec("06_map", 20, uncommitted=["scripts/x.py"]), ours))
    assert any("06t_tiles ran on uncommitted code: scripts/y.py" in x for x in gate(score, rec("06_map", 20), rec("06t_tiles", 50, ["index.js"], uncommitted=["scripts/y.py"])))
    assert any("no run of 06_map is recorded" in x for x in gate(score, ours))
    broken = rec("06t_tiles", 50, status="failed")
    assert any("latest run of 06t_tiles/all failed" in x for x in gate(rec("06_map", 20, ["index.js"]), broken))
    assert gate(score, rec("06_map", 60, ["index.js"]), rec("12_profiles", 70, ["profiles_index.js"]), broken) == []       # drawn anew since
print("test_tile_step: ok")
