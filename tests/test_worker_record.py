"""A worker build that was stopped is never recorded or taken as finished (2026-12-25: Kenai, ended by the laptop's memory
guard in 03_hydrology, was recorded as "done, exit 0"). build_map.sh and receive_map.sh both ask for run_area.sh's own
"steps: OK" line."""
import json, os, re, subprocess, sys, tempfile, time
here = os.path.dirname(os.path.abspath(__file__))
W = os.path.join(here, "..", "tools", "worker")

# build_map.sh: its lines from the run's output to its exit status, as they are
b = open(f"{W}/build_map.sh").read()
tail = b[b.index('summary=("${(@f)$(grep'):b.index("\ncd $R\nstate $(")].replace("rm -f $out $out.rc\n", "")
assert "steps: OK" in tail
for text, rc, want in (("steps: OK in 5 min\nchecks: OK\n", 0, 0), ("steps: OK in 5 min\nchecks: FAILED: x\n", 1, 1),
                       ("== run_area kenai: run_base.sh 18:48\n", 0, 1), ("", 0, 1), ("checks: OK\n", 0, 1),
                       ("steps: FAILED in run_base.sh after 3 min\n", 1, 1), ("", 143, 143)):
    with tempfile.TemporaryDirectory() as t:
        open(f"{t}/out", "w").write(text)
        r = subprocess.run(["zsh", "-c", f"emulate -L zsh\nout={t}/out; rc={rc}\n{tail}\nprint -r -- $rc; print -l -- $summary"],
                           text=True, capture_output=True)
        got = r.stdout.split("\n")
        assert int(got[0]) == want, (text, rc, r.stdout, r.stderr)
        assert text or rc or "STOPPED" in r.stdout, r.stdout

# build_map.sh: a signal to the script itself while the build runs, with the trap it has: the build's own exit status stays
trap = re.search(r"(?m)^trap .*$", b).group(0)
pipe = b[b.index("{ ./run_area.sh $area $from"):b.index("summary=(")]
for body, sig, want in (("sleep 1; exit 1", True, "1"), ("sleep 1; exit 0", True, "0"), ("kill -TERM $$", False, "143"),
                        ("exit 7", False, "7")):
    with tempfile.TemporaryDirectory() as t:
        open(f"{t}/run_area.sh", "w").write(f"#!/bin/zsh\n{body}\n"), os.chmod(f"{t}/run_area.sh", 0o755)
        open(f"{t}/b.sh", "w").write(f"emulate -L zsh\ncd {t}; awake=; out={t}/out; area=a1; from=\n{trap}\n{pipe}\nprint -r -- rc=$rc\n")
        p = subprocess.Popen(["zsh", f"{t}/b.sh"], text=True, stdout=subprocess.PIPE)
        if sig:
            time.sleep(0.4), p.terminate()
        assert p.communicate()[0].strip().endswith(f"rc={want}"), (body, want)

# receive_map.sh: the check on the manifest
sh = open(f"{W}/receive_map.sh").read()
code = re.search(r"<<'PY' \|\| \{ rm -rf \$\{lst:h\}; echo \"STOP: the inbox's.*?\n(.*?)\nPY\n", sh, re.S).group(1)
for summary, ok in ((["steps: OK in 5 min", "checks: OK"], True), ([], False), (["steps: STOPPED before the end"], False)):
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(f"{t}/src")
        json.dump(dict(area="a1", commit="c" * 40, record=dict(state="done", exit=0, summary=summary), files={}),
                  open(f"{t}/src/MANIFEST.json", "w"))
        open(f"{t}/lst", "w").close()
        r = subprocess.run([sys.executable, "-c", code, f"{t}/src", "a1", "c" * 40, "", f"{t}/lst", "1", W], text=True,
                           capture_output=True)
        said = "no 'steps: OK' line" in r.stdout + r.stderr
        assert said != ok, (summary, r.stdout, r.stderr)
print("test_worker_record: ok")

# receive_map.sh: the laptop's own check logs may differ (its checks write them during the push), a file of the map never
import hashlib
chk = open(f"{W}/receive_map.sh").read()
chk = chk[chk.index("import hashlib, json, os, sys\nsrc, area"):]
chk = chk[:chk.index("\nPY\n")]
for change, ok in ((None, True), ("audit/tables/build_kenai/x.log", True), ("output/kenai/a.txt", False), ("data/raw/kenai/a.txt", False)):
    for how in ("changed", "gone"):
        with tempfile.TemporaryDirectory() as t:
            files = {}
            for rel in ("data/raw/kenai/a.txt", "data/derived/kenai/a.txt", "output/kenai/a.txt", "audit/tables/build_kenai/x.log"):
                os.makedirs(os.path.dirname(f"{t}/{rel}"), exist_ok=True)
                open(f"{t}/{rel}", "w").write(rel)
                files[rel] = [len(rel), hashlib.sha256(rel.encode()).hexdigest()]
            json.dump({"area": "kenai", "commit": "c", "files": files, "record": {"state": "done", "exit": 0, "summary": ["steps: OK in 5 min"]}},
                      open(f"{t}/MANIFEST.json", "w"))
            if change and how == "changed":
                open(f"{t}/{change}", "a").write("more")
            elif change:
                os.remove(f"{t}/{change}")
            q = subprocess.run([sys.executable, "-", t, "kenai", "c", "", os.devnull, "1", W], input=chk, text=True, capture_output=True)
            assert (q.returncode == 0) == ok, (change, how, q.stdout, q.stderr)
            assert ("check logs differ" in q.stdout) == bool(change and "audit" in change), q.stdout
print("test_worker_record: check logs may differ, map files not: ok")
