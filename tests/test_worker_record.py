"""A worker build that was stopped is never recorded or taken as finished (2026-12-25: Kenai, ended by the laptop's memory
guard in 03_hydrology, was recorded as "done, exit 0"). build_map.sh and receive_map.sh both ask for run_area.sh's own
"steps: OK" line."""
import json, os, re, subprocess, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__))
W = os.path.join(here, "..", "tools", "worker")

# build_map.sh: its lines from the run's output to its exit status, as they are
b = open(f"{W}/build_map.sh").read()
tail = b[b.index('summary=("${(@f)$(grep'):b.index("\ncd $R\nstate $(")].replace("rm -f $out\n", "")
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
