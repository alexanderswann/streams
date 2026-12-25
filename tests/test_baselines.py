"""The newest baseline is the one made last, whatever its files' times or its name say (scripts/baselines.py), and every
tool that wants the newest asks there (2026-12-25: the test site cloned the slimmed one of Dec 10, whose BASELINE.txt had
been written to after tonight's was made). A slimmed baseline isn't cloned by accident (baseline.sh)."""
import os, re, subprocess, sys, tempfile

T = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{T}/scripts")
import baselines

with tempfile.TemporaryDirectory() as d:
    B = f"{d}/baselines"
    # (name, first line, file time): ef9097a's file is the newest and its name the last, 3066beb was made last
    for name, first, t in (("pub_3066beb", "baseline pub_3066beb made 2026-12-25 01:09 EST", 100),
                           ("pub_ef9097a", "baseline pub_ef9097a made 2026-12-10 17:13 PST", 900),
                           ("pub_aaa", "baseline pub_aaa made 2026-12-24 21:30 PST", 50)):          # = 00:30 EST
        os.makedirs(f"{B}/{name}/output/central_vt")
        for x in ("data", "scripts"):
            os.makedirs(f"{B}/{name}/{x}")
        open(f"{B}/{name}/output/central_vt/map3d_data.js", "w").write("x")
        open(f"{B}/{name}/BASELINE.txt", "w").write(first + "\ncode x\nsite x\n")
        os.utime(f"{B}/{name}/BASELINE.txt", (1.8e9 + t,) * 2)
    want = ["pub_3066beb", "pub_aaa", "pub_ef9097a"]
    assert [os.path.basename(x) for x in baselines.newest_first(B)] == want
    run = lambda *a: subprocess.run([sys.executable, f"{T}/scripts/baselines.py", *a], capture_output=True, text=True)
    assert run(B).stdout.split() == want[:1] and run(B, "all").stdout.split() == want
    assert run(f"{d}/none").returncode == 1 and run(f"{d}/none").stdout.strip() == ""

    # the shell tools' own lines, on a project folder of ours
    os.symlink(f"{T}/scripts", f"{d}/scripts")
    line = lambda p, pat: re.search(pat, open(f"{T}/{p}").read(), re.M).group(0)
    sh = lambda s: subprocess.run(["zsh", "-c", f"set -u; P={d}; T={d}; BASELINES={B}; {s}"], capture_output=True, text=True)
    r = sh(line("tools/test_site/deploy.sh", r"^B=.*$") + "; echo $B")
    assert r.stdout.strip() == want[0], r
    r = sh(line("tools/overview/wave_output.sh", r"^B=.*$") + "; echo $B")
    assert r.stdout.strip() == f"{B}/{want[0]}", r
    r = sh(line("tools/overview/batch.sh", r"^  newest=.*$") + "; echo $newest")
    assert r.stdout.strip() == want[0], r
    r = sh(line("tools/worker/receive_map.sh", r"^    base=\$\(.*$") + "; echo $base")
    assert r.stdout.strip() == want[0], r
    r = sh("gz() { [[ -f $1/map3d_data.js ]]; }; " + line("audit/scripts/check_build.sh", r"^published\(\)(.|\n)*?^\}") + "; published central_vt")
    assert r.stdout.strip() == want[0], r

    # a slimmed one: STOP, unless asked for
    open(f"{B}/pub_aaa/BASELINE.txt", "a").write("slimmed 2026-12-24 PT: data/raw removed\n")
    clone = lambda name, **e: subprocess.run(["zsh", f"{T}/scripts/baseline.sh", "clone", name, f"{d}/c_{name}"],
                                             env={**os.environ, "FISHING_ROOT": d, **e}, capture_output=True, text=True)
    r = clone("pub_aaa")
    assert r.returncode == 1 and "slimmed" in r.stdout and not os.path.exists(f"{d}/c_pub_aaa"), r
    assert clone("pub_aaa", SLIM_OK="1").returncode == 0 and clone("pub_3066beb").returncode == 0

# nobody picks by a file's time or by name any more
bad = subprocess.run(["git", "-C", T, "grep", "-nE", r"baselines?\}?/pub_\*.*(om\)|tail|sort)", "--", "*.sh", "*.py", ":!tests"], capture_output=True, text=True).stdout
assert not bad, bad
print("test_baselines: ok")
