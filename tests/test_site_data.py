"""The site without the maps' whole data files (2026-12-25): what the publish does to them, who still finds them, and what
the gate takes for a change.
  - weblib.pack puts export_data.json.gz in place of map3d_data.js and map3d_layers.js and keeps the two by their sha1; a
    folder packed before is left as it is unless SLIM_LIVE=1; KEEP_OLD_DATA=1 leaves them on the site too; packing twice,
    or packing the live .gz files, gives the same bytes;
  - audit/scripts/sitefile.py reads a published map's data from there: the very bytes, of that version only;
  - prune takes only old data files no map names;
  - build_stamp's gate passes a map whose only change is that, made from the live site's own files, and otherwise judges
    a changed export_data.json as a change to both files;
  - publish_site.sh with PUBLISH_ONLY=none sends no map."""
import contextlib, gzip, hashlib, io, os, re, shutil, subprocess, sys, tempfile, time
here = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(here, "..")
sys.path[:0] = [os.path.join(ROOT, "scripts"), os.path.join(ROOT, "audit", "scripts")]
import build_stamp, exportdata, sitefile, weblib

fc = lambda *f: '{"type":"FeatureCollection","features":[' + ",".join(f) + "]}"
reach = lambda n, fs: f'{{"type":"Feature","properties":{{"n":"{n}","fs":{fs}}},"geometry":{{"type":"LineString","coordinates":[[-72.1,44.1],[-72.2,44.2]]}}}}'
def data(n, fs=60):
    return f'window.MAP3D={{"streams":{fc(reach(n, fs), reach("low", 20))},"parking":{fc()}}};'.encode()
def layers(n):
    return f'Object.assign(window.MAP3D, {{"falls":{fc()},"note":"{n}"}});'.encode()
sha = lambda b: hashlib.sha1(b).hexdigest()


def put(path, b):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b)


def pack(site, keep, **env):
    old = {k: os.environ.pop(k, None) for k in ("SLIM_LIVE", "KEEP_OLD_DATA")}
    os.environ.update(env)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            weblib.pack(site, keep)
    finally:
        for k, v in old.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


ls = lambda d: sorted(os.listdir(d))
with tempfile.TemporaryDirectory() as t:
    site, keep = f"{t}/clone/docs", f"{t}/site-data"
    put(f"{site}/new/stream_map.html", b"<p>"); put(f"{site}/new/map3d_data.js", data("A")); put(f"{site}/new/map3d_layers.js", layers("A"))
    put(f"{site}/live/stream_map.html", b"<p>")
    put(f"{site}/live/map3d_data.js.gz", weblib.gz_bytes(data("B"))); put(f"{site}/live/map3d_layers.js.gz", weblib.gz_bytes(layers("B")))
    put(f"{site}/bare/stream_map.html", b"<p>"); put(f"{site}/bare/map3d_data.js", data("C"))
    shutil.copytree(site, f"{t}/again"); shutil.copytree(site, f"{t}/both")

    pack(site, keep)
    assert ls(f"{site}/new") == ["export_data.json.gz", "stream_map.html"] == ls(f"{site}/bare")
    assert ls(f"{site}/live") == ["map3d_data.js.gz", "map3d_layers.js.gz", "stream_map.html"], "packed before: left alone"
    assert ls(keep) == sorted([f"{sha(data('A'))}.map3d_data.js.gz", f"{sha(layers('A'))}.map3d_layers.js.gz", f"{sha(data('C'))}.map3d_data.js.gz"])
    before = {f: open(f"{site}/new/{f}", "rb").read() for f in ls(f"{site}/new")}
    pack(site, keep, SLIM_LIVE="1")
    assert ls(f"{site}/live") == ["export_data.json.gz", "stream_map.html"]
    assert before == {f: open(f"{site}/new/{f}", "rb").read() for f in ls(f"{site}/new")}, "packing twice changes nothing"
    assert gzip.open(f"{site}/live/export_data.json.gz").read() == exportdata.make(data("B"), layers("B"))
    pack(f"{t}/both", f"{t}/k2", SLIM_LIVE="1", KEEP_OLD_DATA="1")
    assert ls(f"{t}/both/new") == ["export_data.json.gz", "map3d_data.js.gz", "map3d_layers.js.gz", "stream_map.html"] == ls(f"{t}/both/live")
    assert gzip.open(f"{t}/both/new/map3d_data.js.gz").read() == data("A")
    pack(f"{t}/again", None)                                       # phone copies and the test site: nothing kept
    assert ls(f"{t}/again/new") == ["export_data.json.gz", "stream_map.html"]
    assert [f[0] for f in weblib._files(f"{site}/new", f"{site}/new")] and "export_data.json.gz" in weblib.DATA_ONLY

    # the audits
    os.environ.pop("SITE_DATA", None)
    p = f"{site}/new/map3d_data.js"
    assert sitefile.exists(p) and sitefile.sha1(p) == sha(data("A")) and sitefile.read_text(p) == data("A").decode()
    assert sitefile.read_text(f"{site}/live/map3d_layers.js") == layers("B").decode()
    assert not sitefile.exists(f"{site}/bare/map3d_layers.js") and not sitefile.exists(f"{site}/new/routes_data.js")
    has = lambda d, **env: subprocess.run([sys.executable, "-B", f"{ROOT}/audit/scripts/sitefile.py", "has", d], env={**os.environ, **env}).returncode
    assert (has(f"{site}/new"), has(f"{t}/both/new"), has(f"{t}/again/new"), has(f"{t}/nowhere")) == (0, 0, 3, 1)
    assert has(f"{t}/again/new", SITE_DATA=keep) == 0
    os.rename(f"{keep}/{sha(data('A'))}.map3d_data.js.gz", f"{t}/a.gz")
    assert not sitefile.exists(p), "another version's data is never read for it"
    os.rename(f"{t}/a.gz", f"{keep}/{sha(data('A'))}.map3d_data.js.gz")
    r = lambda d: subprocess.run([sys.executable, "-B", f"{ROOT}/scripts/exportdata.py", "made-of", f"{site}/new/export_data.json.gz", d]).returncode
    put(f"{t}/out/new/map3d_data.js", data("A")); put(f"{t}/out/new/map3d_layers.js", layers("A"))
    assert r(f"{t}/out/new") == 0
    put(f"{t}/out/new/map3d_layers.js", layers("A2"))
    assert r(f"{t}/out/new") != 0

    # prune
    put(f"{keep}/{'0' * 40}.map3d_data.js.gz", b"old"); put(f"{keep}/{'1' * 40}.map3d_data.js.gz", b"young"); put(f"{keep}/mine.txt", b"x")
    long_ago = time.time() - 40 * 86400
    for f in ls(keep):
        if f[0] != "1":
            os.utime(f"{keep}/{f}", (long_ago, long_ago))
    with contextlib.redirect_stdout(io.StringIO()):
        assert weblib.prune(site, keep) == ["0" * 40 + ".map3d_data.js.gz"]
    assert len(ls(keep)) == 7 and sitefile.exists(p)

    # the gate: the live site's own files, then the publish
    clone = f"{t}/clone"
    git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", clone, *a], check=True, capture_output=True, text=True).stdout
    shutil.move(site, f"{t}/packed")
    for k in ("new", "live"):
        put(f"{site}/{k}/stream_map.html", b"<p>")
        n = "A" if k == "new" else "B"
        put(f"{site}/{k}/map3d_data.js.gz", weblib.gz_bytes(data(n))); put(f"{site}/{k}/map3d_layers.js.gz", weblib.gz_bytes(layers(n)))
    git("init", "-q", "-b", "gh-pages"); git("add", "-A"); git("commit", "-q", "-m", "live"); git("update-ref", "refs/remotes/origin/gh-pages", "HEAD")
    pack(site, keep, SLIM_LIVE="1")
    git("add", "-A")
    changed = git("diff", "--cached", "--no-renames", "--name-only", "origin/gh-pages").split()
    assert changed == [f"docs/{k}/{f}" for k in ("live", "new") for f in ("export_data.json.gz", "map3d_data.js.gz", "map3d_layers.js.gz")], changed
    three = {"export_data.json", "map3d_data.js", "map3d_layers.js"}
    real = build_stamp._only_slimmed
    only = lambda a, f: real(a, f, site=clone)
    assert only("new", sorted(three)) is True and only("live", ["export_data.json"]) is True
    assert only("new", sorted(three | {"map.pmtiles"})) is None and only("new", []) is None
    assert only("new", ["map3d_data.js", "map3d_layers.js"]) is True, "KEEP_OLD_DATA=1 first, the two taken off later"
    put(f"{site}/new/export_data.json.gz", weblib.gz_bytes(exportdata.make(data("A", 61), layers("A"))))
    assert only("new", sorted(three)) is False and only("new", ["map3d_data.js", "map3d_layers.js"]) is False
    # what the gate says of the same two maps (its git calls on this clone; output/, the stamps and the checks from nowhere)
    said = {}
    keepers = {k: getattr(build_stamp, k) for k in ("ROOT", "_only_slimmed", "load", "_checks_status", "code_state", "_area_boxes")}
    build_stamp.ROOT = t
    build_stamp._only_slimmed = only
    build_stamp.load = lambda a: {"runs": {}}
    build_stamp._checks_status = lambda: []
    build_stamp.code_state = lambda c: ("x", {}, [])
    build_stamp._area_boxes = lambda a: None
    for a, n in (("new", "A"), ("live", "B")):
        put(f"{t}/output/{a}/map3d_data.js", data(n)); put(f"{t}/output/{a}/map3d_layers.js", layers(n))
    try:
        got = io.StringIO()
        with contextlib.redirect_stdout(got), contextlib.redirect_stderr(got):
            rc = build_stamp.gate(changed)
    finally:
        for k, v in keepers.items():
            setattr(build_stamp, k, v)
    text = got.getvalue()
    assert re.search(r"live: the map as it is on the live site", text), (rc, text)
    assert "new/map3d_data.js: not written by a recorded step run" in text and "new/map3d_layers.js: not written" in text, (rc, text)
    assert not re.search(r"live/map3d|live: the standing", text), text

# publish_site.sh: PUBLISH_ONLY=none (the part tests/test_publish_only.py runs), and the order of what follows it
sh = open(f"{ROOT}/scripts/publish_site.sh").read()
part = re.search(r"# >>> only the named maps.*?\n(.*?)# <<<", sh, re.S).group(1)
with tempfile.TemporaryDirectory() as t:
    git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", f"{t}/site", *a], check=True, capture_output=True, text=True).stdout
    for f in ("index.html", "lib/x.js", "a/m.html", "b/m.html"):
        put(f"{t}/site/docs/{f}", b"live")
    git("init", "-q", "-b", "gh-pages"); git("add", "-A"); git("commit", "-q", "-m", "live"); git("update-ref", "refs/remotes/origin/gh-pages", "HEAD")
    for f in ("index.html", "lib/x.js", "a/m.html", "b/m.html"):
        put(f"{t}/site/docs/{f}", b"new")
    r = subprocess.run(["zsh", "-c", f"SITE=site; DEST=$SITE/docs\n{part}\ngit -C $SITE add -A docs"], cwd=t, capture_output=True, text=True,
                       env={**os.environ, "PUBLISH_ONLY": "none"})
    assert r.returncode == 0 and git("diff", "--cached", "--name-only", "origin/gh-pages").split() == ["docs/index.html", "docs/lib/x.js"], (r.stdout, r.stderr)
at = [sh.index(x) for x in ("# <<<", "weblib.py pack $DEST $KEEP", "weblib.py lists $DEST", "site_files.py $DEST", "commit -q -m", "weblib.py prune $DEST $KEEP")]
assert at == sorted(at), "maps put back first, then packed, listed, checked, committed, pruned"
print("ok")
