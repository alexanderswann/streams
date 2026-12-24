"""push_map.sh's staging (tools/worker): a map's push leaves the stored layers' own files behind, their tables go, and
PUSH_STORED=1 sends everything (2026-12-24: 13.3 GB of them would have filled the Mac's disk with one map)."""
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
                    "output/a1/context/stored.sha256", "audit/tables/build_a1/s.json"):
            os.makedirs(os.path.dirname(f"{root}/{rel}"), exist_ok=True)
            open(f"{root}/{rel}", "w").write(rel)
        json.dump(dict(commit="c", started_epoch=4e9, started=""), open(f"{root}/data/worker_a1.json", "w"))
        json.dump({}, open(f"{root}/data/worker_inputs_a1.json", "w"))
        r = subprocess.run([sys.executable, "-c", code, root, out, "a1", "data/worker_a1.json", "b"], text=True, cwd=root,
                           capture_output=True, env={**os.environ, **env})
        assert r.returncode == 0, r.stderr
        man = json.load(open(f"{t}/box/MANIFEST_a1.json"))["files"]
        disk = {os.path.relpath(os.path.join(d, f), out) for d, _, fs in os.walk(out) for f in fs}
        assert disk == set(man), "the manifest lists what is staged, no more and no less"
        return disk, r.stdout


got, said = stage({"PUSH_STORED": ""})
assert not [f for f in got if "/context/stored/" in f], got
assert {"output/a1/stored_reach.csv.gz", "output/a1/stored_manifest.csv", "output/a1/context/roads.gpkg",
        "output/a1/context/stored.sha256", "output/a1/stream_map.html", "data/raw/a1/x.tif"} <= got
assert "left here" in said
every, said = stage({"PUSH_STORED": "1"})
assert every - got == {"output/a1/context/stored/or_1.gpkg", "output/a1/context/stored/.partial/r1.json"}
assert "left here" not in said
print("ok")
