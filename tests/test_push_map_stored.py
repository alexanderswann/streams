"""push_map.sh's staging (tools/worker): a map's push leaves the stored layers' own files and downloads behind, their
tables go, and PUSH_STORED=1 sends everything (2026-12-24: 22 GB of them would have filled the Mac's disk with one map).
PUSH_LEAN=1 also leaves out the download cache and the HU4 files the Mac has, and keeps what the Mac's checks read."""
import json, os, re, subprocess, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__))
sh = open(os.path.join(here, "..", "tools", "worker", "push_map.sh")).read()
code = re.search(r"<<'PY' \|\| \{ echo \"FAILED: staging\"; exit 1; \}\n(.*?)\nPY\n", sh, re.S).group(1)


def stage(env):
    with tempfile.TemporaryDirectory() as t:
        root, out = f"{t}/root", f"{t}/box/maps/a1"
        os.makedirs(out)
        for rel in ("data/raw/a1/x.tif", "data/derived/a1/_shared/lakes.gpkg", "output/a1/stream_map.html",
                    "output/a1/stored_reach.csv.gz", "output/a1/stored_manifest.csv", "output/a1/context/roads.gpkg",
                    "output/a1/context/stored/or_1.gpkg", "output/a1/context/stored/.partial/r1.json",
                    "output/a1/context/stored.sha256", "audit/tables/build_a1/s.json",
                    "data/raw/a1/_shared/netcache/stored-1.json.gz", "data/raw/a1/_shared/netcache/osm-1.json.gz",
                    "data/raw/a1/_shared/cache/wqp.csv", "data/derived/a1/r1/dem_10m.tif",
                    "data/raw/_national/NHD_H_1707_HU4_GPKG.gpkg", "data/raw/_national/NHD_H_0101_HU4_GPKG.gpkg"):
            os.makedirs(os.path.dirname(f"{root}/{rel}"), exist_ok=True)
            open(f"{root}/{rel}", "w").write(rel)
        json.dump(dict(ranges=dict(r1=dict(hu4=["1707"]))), open(f"{root}/data/derived/a1/_shared/area.json", "w"))
        json.dump(dict(commit="c", started_epoch=4e9, started=""), open(f"{root}/data/worker_a1.json", "w"))
        json.dump({}, open(f"{root}/data/worker_inputs_a1.json", "w"))
        os.makedirs(f"{t}/main"); open(f"{t}/main/base_a1.log", "w").write("log")     # a worktree's log is a link
        os.symlink(f"{t}/main/base_a1.log", f"{root}/data/base_a1.log")
        env = {"PUSH_STORED": "", "PUSH_LEAN": "", **env}
        r = subprocess.run([sys.executable, "-c", code, root, out, "a1", "data/worker_a1.json", "b"], text=True, cwd=root,
                           capture_output=True, env={**os.environ, **env})
        assert r.returncode == 0, r.stderr
        whole = json.load(open(f"{t}/box/MANIFEST_a1.json")); man = whole["files"]
        assert whole["lean"] == bool(env.get("PUSH_LEAN")) and whole["hu4"] == ["1707"]
        disk = {os.path.relpath(os.path.join(d, f), out) for d, _, fs in os.walk(out) for f in fs}
        assert not [f for f in disk if os.path.islink(f"{out}/{f}")] and "data/base_a1.log" in disk, "a link goes as its file"
        assert disk == set(man), "the manifest lists what is staged, no more and no less"
        return disk, r.stdout


got, said = stage({"PUSH_STORED": ""})
assert not [f for f in got if "/context/stored/" in f], got
assert {"output/a1/stored_reach.csv.gz", "output/a1/stored_manifest.csv", "output/a1/context/roads.gpkg",
        "output/a1/context/stored.sha256", "output/a1/stream_map.html", "data/raw/a1/x.tif"} <= got
assert "left here" in said
every, said = stage({"PUSH_STORED": "1"})
stored_dl = "data/raw/a1/_shared/netcache/stored-1.json.gz"
assert every - got == {"output/a1/context/stored/or_1.gpkg", "output/a1/context/stored/.partial/r1.json", stored_dl}
assert "left here" not in said
assert "data/raw/_national/NHD_H_1707_HU4_GPKG.gpkg" in got and "data/raw/_national/NHD_H_0101_HU4_GPKG.gpkg" not in got
lean, said = stage({"PUSH_LEAN": "1"})
assert got - lean == {"data/raw/a1/_shared/netcache/osm-1.json.gz",
                      "data/raw/_national/NHD_H_1707_HU4_GPKG.gpkg"} and not lean - got, (got - lean, lean - got)
assert "lean push" in said and "data/raw/a1/x.tif" in lean, "popup_checks skips silently without the rasters"
print("ok")
