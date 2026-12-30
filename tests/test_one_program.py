"""All maps of a publish made by one program (audit/scripts/one_program.py): a step whose own script differs between two maps fails, a helper that
differs is only listed, a line with a reason explains one content on one map. No network."""
import contextlib, io, json, os, sys, tempfile
TMP = tempfile.TemporaryDirectory()
D = TMP.name
os.environ.update(SITE_DIR=D, AUDIT_TABLES=D, SITE_NAME="test")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audit", "scripts"))
import one_program as O

run = lambda step, own, helper="h1", end=1: {"step": step, "code": {f"scripts/{step}.py": own * 10, "scripts/config.py": helper}, "commit": "c" + own, "ended": end, "ended_at": "2026-12-30 01:00:00"}


def says(**maps):
    for a in ("la", "se_pa", "ne_ct"):
        os.makedirs(f"{D}/{a}", exist_ok=True)
        open(f"{D}/{a}/map3d_data.js", "w").write("window.X={};")
        p = f"{D}/{a}/build_stamp.json"
        if a in maps:
            json.dump({"area": a, "runs": maps[a]}, open(p, "w"))
        elif os.path.exists(p):
            os.remove(p)
    with contextlib.redirect_stdout(io.StringIO()) as out:
        rc = O.main([])
    return rc, out.getvalue()


O.KNOWN = f"{D}/known.csv"
same = {"05_score/a": run("05_score", "x"), "06_map/all": run("06_map", "y")}
assert says(la=same, se_pa=same, ne_ct=same)[0] == 0
rc, t = says(la=same, se_pa=same, ne_ct={**same, "05_score/b": run("05_score", "z")})          # one box of one map
assert rc == 1 and "BROKEN 05_score: 2 versions" in t and "zzzzzzzz 1 maps (ne_ct)" in t and "06_map" not in t.split("one_program")[0], t
rc, t = says(la=same, se_pa=same, ne_ct={**same, "06_map/all": run("06_map", "y", "h2")})
assert rc == 0 and "config.py (1 steps)" in t, t
rc, t = says(la=same, se_pa=same)                                                                # a map without its stamp
assert rc == 1 and "BROKEN ne_ct: no build_stamp.json" in t
odd = {**same, "05_score/a": run("05_score", "z")}
line = "05_score,ne_ct,zzzzzzzz,the change only touches Alaska's rivers,2026-12-30\n"
for text, want in ((line, 0), (line.replace("zzzzzzzz", "wwwwwwww"), 1), (line.replace("ne_ct", "la"), 1), (line.replace("2026-12-30", ""), 1), (line.replace("the change only touches Alaska's rivers", "ok"), 1)):
    open(O.KNOWN, "w").write("step,map,script,why,date\n" + text)
    assert says(la=same, se_pa=same, ne_ct=odd)[0] == want, text
print("ok")
