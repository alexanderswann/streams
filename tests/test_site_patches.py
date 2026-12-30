"""tools/test_site/deploy.sh: two deploys in a row into the same root with a patch that adds files outside scripts/, text and
binary (data/trout_samples_2001_2012.csv.gz, 2026-12-30: a binary file has no "+++ b/" line in a patch, stayed behind and the
second deploy stopped on "already exists"). Its own functions, on a small repository."""
import os, re, subprocess, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__))
sh = open(f"{here}/../tools/test_site/deploy.sh").read()
fn = lambda n: re.search(rf"^{n}\(\) \{{.*?^\}}$", sh, re.M | re.S).group(0)
with tempfile.TemporaryDirectory() as t:
    P, R = f"{t}/repo", f"{t}/root"
    os.makedirs(f"{P}/data"); os.makedirs(R)
    git = lambda *a: subprocess.run(["git", "-C", P, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True).stdout
    git("init", "-q", "-b", "main")
    open(f"{P}/data/old.txt", "w").write("one\n"); open(f"{P}/data/old.bin", "wb").write(b"\0\1old"); open(f"{P}/data/gone.txt", "w").write("x\n")
    git("add", "-A"); git("commit", "-qm", "main")
    git("checkout", "-qb", "work")
    open(f"{P}/data/new.txt", "w").write("two\n"); open(f"{P}/data/new.bin", "wb").write(bytes(range(256)) * 9); open(f"{P}/data/empty.txt", "w").close()
    open(f"{P}/data/old.bin", "wb").write(b"\0\1new"); open(f"{P}/data/old.txt", "a").write("more\n"); os.remove(f"{P}/data/gone.txt")
    git("add", "-A"); git("commit", "-qm", "work")
    open(f"{t}/1.patch", "wb").write(git("diff", "--binary", "--full-index", "main", "work"))
    run = "\n".join([f"P={P} ROOT={R} H={t}", "say() { print -- $1 }; die() { print STOP: $1; exit 1 }", fn("code_list"), fn("clear_old_code"), fn("new_files_clear"),
                     f"export GIT_CEILING_DIRECTORIES={t}", f"clear_old_code main {t}/1.patch", "git -C $P archive main | tar -x -C $ROOT", f"new_files_clear {t}/1.patch",
                     f"(cd $ROOT && git apply --check {t}/1.patch 2>&1 && git apply {t}/1.patch) || die 'does not apply'"])
    def deploy(what):
        r = subprocess.run(["zsh", "-c", run], capture_output=True, text=True)
        assert r.returncode == 0, (what, r.stdout[-400:], r.stderr[-400:])
        assert sorted(f for f in os.listdir(f"{R}/data")) == ["empty.txt", "new.bin", "new.txt", "old.bin", "old.txt"], (what, os.listdir(f"{R}/data"))
        assert open(f"{R}/data/new.bin", "rb").read() == bytes(range(256)) * 9 and open(f"{R}/data/old.bin", "rb").read() == b"\0\1new"
        return r.stdout
    deploy("first"); deploy("second"); deploy("third")
    # a root from before the list of the last deploy's files: what the patch creates and main hasn't goes first
    os.remove(f"{R}/.test_site_code")
    assert "data/new.bin" in deploy("without the list")
# a map built elsewhere is put in where the root shows another (after a fresh clone too), left alone where it is there, and the
# deploy stops where it isn't at the end (2026-12-30: old maps in the root again, without a word)
with tempfile.TemporaryDirectory() as t:
    R, D = f"{t}/root", f"{t}/built"
    def a_map(root, word, flow):
        os.makedirs(f"{root}/output/vt"); os.makedirs(f"{root}/data/raw/vt/_shared/flow")
        for f in ("map3d_data.js", "map.pmtiles", "calendar.json", "stream_reaches_ranked.csv", "today_data.js"):
            open(f"{root}/output/vt/{f}", "w").write(word)
        open(f"{root}/data/raw/vt/_shared/flow/gauges_daily.csv.gz", "w").write(flow)
    a_map(R, "old", "old flow"); a_map(D, "new", "new flow"); open(f"{D}/output/vt/public_core.js", "w").write("x")
    head = "\n".join([f"ROOT={R} H={t}", "say() { print -- $1 }; die() { print STOP: $1; exit 1 }", re.search(r"^PLACED=\S+", sh, re.M).group(0), fn("placed_same"), fn("placed_maps")])
    go = lambda what: subprocess.run(["zsh", "-c", f"{head}\nplaced_maps {what}; print done"], capture_output=True, text=True).stdout
    read = lambda f: open(f"{R}/{f}").read()
    assert go("put") == "done\n" and go("check") == "done\n" and read("output/vt/map.pmtiles") == "old"          # no list: as ever
    open(f"{t}/placed", "w").write(f"# the laptop's\nvt {D}\n")
    assert "STOP: placed: the root's vt" in go("check") and "done" not in go("check")
    assert "vt: the map of" in go("put") and go("check") == "done\n" and read("output/vt/map.pmtiles") == "new" and os.path.exists(f"{R}/output/vt/public_core.js")
    assert read("data/raw/vt/_shared/flow/gauges_daily.csv.gz") == "new flow" and not os.path.exists(f"{R}/output/vt/today_data.js") and open(f"{D}/output/vt/today_data.js").read() == "new"
    open(f"{R}/output/vt/today_data.js", "w").write("made here"); assert go("put") == "done\n" and read("output/vt/today_data.js") == "made here"
    os.remove(f"{D}/output/vt/calendar.json"); assert "STOP: placed: no whole map" in go("put")
    # ... and always with pages written by the deploy's own code (2026-12-30: "nothing it shows changed", the laptop's pages stayed)
    acts = lambda *a: subprocess.run(["zsh", "-c", f"{head}\n{fn('placed_acts')}\n{here_}\nplaced_acts {' '.join(a)}; placed_here vt && print yes; placed_here v || print no"], capture_output=True, text=True).stdout.split("\n")
    here_ = re.search(r"^placed_here\(\) .*$", sh, re.M).group(0)
    assert acts("none")[:3] == ["pages:06p_pages copy:profiles.html", "yes", "no"], acts("none")
    assert acts("run:06_map", "run:06p_pages", "copy:profiles.html")[0] == "run:06_map run:06p_pages copy:profiles.html"
    assert acts("run:06p_pages", "run:12_profiles")[0] == "run:06p_pages run:12_profiles" and acts("inline:map_shell.js", "page:map3d.html")[0] == "pages:06p_pages copy:profiles.html" and acts("run:06_map")[0] == "run:06_map pages:06p_pages copy:profiles.html"
assert "placed_here $m && acts=($(placed_acts $acts))" in sh
assert re.search(r"^placed_maps put\nrebuild_maps\nassemble$", sh, re.M) and re.search(r"tiles_check failed\"; \}\n  placed_maps check\n", sh)
# a push that can't reach GitHub is tried again; one GitHub refuses isn't; one that arrived all the same counts (2026-12-30: no name lookup
# for some minutes, and a checked site stayed behind). A git that answers from a list, no network
with tempfile.TemporaryDirectory() as t:
    open(f"{t}/git", "w").write(f"""#!/bin/zsh
case $3 in
  rev-parse) print abc123;;
  ls-remote) cat {t}/remote 2>/dev/null;;
  push) print x >> {t}/tried; n=$(wc -l < {t}/tried | tr -d ' '); w=$(sed -n ${{n}}p {t}/answers); [[ $w == ok ]] && exit 0; print -u2 -- $w; exit 1;;
esac
"""); os.chmod(f"{t}/git", 0o755)
    def push(*answers, remote=""):
        open(f"{t}/answers", "w").write("\n".join(answers) + "\n"); open(f"{t}/remote", "w").write(remote)
        if os.path.exists(f"{t}/tried"): os.remove(f"{t}/tried")
        r = subprocess.run(["zsh", "-c", f"SITE={t}; say() {{ print -- $1 }}\n{fn('push_site')}\npush_site; print rc $?"], capture_output=True, text=True,
                           env=dict(os.environ, PATH=f"{t}:{os.environ['PATH']}", PUSH_TRIES="4", PUSH_WAIT="0"))
        return r.stdout.split("rc ")[1].strip() + "/" + str(len(open(f"{t}/tried").readlines())), r.stdout
    off = "fatal: unable to access 'https://github.com/x.git/': Could not resolve host: github.com"
    assert push("ok")[0] == "0/1" and push(off, off, "ok")[0] == "0/3" and push(off, off, off, off, "ok")[0] == "1/4"
    assert push("fatal: unable to access 'https://github.com/x.git/': The requested URL returned error: 502", "ok")[0] == "0/2"
    got = push("remote: Permission to x.git denied to y.", "ok"); assert got[0] == "1/1" and "Permission" in got[1], got
    assert push("! [remote rejected] gh-pages -> gh-pages (cannot lock ref)", remote="abc123\trefs/heads/gh-pages\n")[0] == "0/1"
assert "push_site || die" in sh and len(re.findall(r"push -q -f origin", sh)) == 1
print("test_site_patches: ok")
