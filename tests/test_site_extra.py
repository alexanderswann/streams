"""tools/test_site/deploy.sh: a build with a page of its own (TEST_SITE_HOME/extra/<map>__<word>/) is laid out beside the
maps on every deploy, listed on the index and page-checked, its "live map" link goes to the map's own live page, and a
folder that isn't one stops the deploy before anything is built"""
import json, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.realpath(__file__))
T = f"{HERE}/../tools/test_site"
sh = open(f"{T}/deploy.sh").read()
head = sh[sh.index("# a map's files on the site"):sh.index("PAGES_ONLY=${PAGES_ONLY-")]
body = sh[sh.index("assemble() {"):sh.index("  (cd $ROOT/scripts && ../.venv/bin/python weblib.py install")] + "}\n"


def run(h, tail):
    return subprocess.run(["zsh", "-c", f"set -u; H={h}; ROOT=$H/root; DOCS=$H/docs; MAPS=(aa_bb); typeset -A rebuilt\n{head}\n{body}\n{tail}"],
                          capture_output=True, text=True)


def put(p, t="x"):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(t)


with tempfile.TemporaryDirectory() as h:
    for f in ("stream_map.html", "profiles_x.js", "parcels_data.js"):
        put(f"{h}/root/output/aa_bb/{f}")
        put(f"{h}/extra/aa_bb__trial/{f}", "trial")
    r = run(h, "print never")
    assert r.returncode == 1 and "STOP" in r.stdout and "never" not in r.stdout, r      # no extra.txt: what is it?
    put(f"{h}/extra/aa_bb__trial/extra.txt", 'A "trial" build\nmore\n')
    r = run(h, "assemble; print -r -- $rebuilt[aa_bb__trial]")
    assert r.returncode == 0 and r.stdout == "A trial build\n", r
    assert sorted(os.listdir(f"{h}/docs/aa_bb__trial")) == ["profiles_x.js", "stream_map.html"]     # (never the owners' file)
    assert open(f"{h}/docs/aa_bb__trial/stream_map.html").read() == "trial" and open(f"{h}/docs/aa_bb/stream_map.html").read() == "x"
    put(f"{h}/docs/index.html"), put(f"{h}/state.json", json.dumps(dict(maps=["aa_bb"], extra=["aa_bb__trial"], patches=[], rebuilt={"aa_bb__trial": "A trial build"},
                                                                       deployed="now", main="abc", baseline="b")))
    put(f"{h}/docs/aa_bb__trial/stream_map.html", "<html><head><title>t</title></head><body></body></html>")
    subprocess.run([sys.executable, f"{T}/inject.py", f"{h}/docs", "https://x.y/streams/", f"{h}/state.json"], check=True, capture_output=True)
    ix, pg = open(f"{h}/docs/index.html").read(), open(f"{h}/docs/aa_bb__trial/stream_map.html").read()
    assert 'href="aa_bb__trial/stream_map.html"' in ix and "A trial build" in ix
    link = re.search(r"location\.pathname(\.replace\(.*?\))? \+ location\.hash", pg)[0]
    assert r'.replace(/__\w+\//, "/")' in link, link
    os.rename(f"{h}/extra/aa_bb__trial", f"{h}/extra/trial")
    assert run(h, "print never").returncode == 1                                          # not <map>__<word>
assert sh.count("$MAPS $EXTRA") == 2 and "receive_dir.sh $label" in sh[sh.index("(( ${#EXTRA} == 0 ))"):]
print("ok")
