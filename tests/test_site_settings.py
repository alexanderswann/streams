"""tools/test_site/settings.py: a test page made with another setting than page_settings.txt says, or than the page online, is
refused; deploy.sh asks it before the push and gives each map its settings"""
import gzip, json, os, sys, tempfile
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, f"{HERE}/../tools/test_site")
import settings as s

want = s.read()
assert want["lexington_va"] == {"PAGES_ONLY": "", "WATER_SUMMERS": "off"} and all("PAGES_ONLY" in want[m] for m in ("central_vt", "jackson")), want
assert all(v["WATER_SUMMERS"] == "off" for v in want.values()), "the laptop builds them with config.py's own setting"
with tempfile.TemporaryDirectory() as d:
    f = f"{d}/page_settings.txt"
    open(f, "w").write("# x\ncentral_vt PAGES_ONLY\nlexington_va PAGES_ONLY WATER_SUMMERS=recent_mark_normal\n")
    def page(m, v):
        os.makedirs(f"{d}/{m}", exist_ok=True)
        with gzip.open(f"{d}/{m}/map3d_core.js.gz", "wt") as g:
            g.write("window.MAP3D={" + (f'"water_summers":"{v}"' if v else "") + "};")
    page("lexington_va", "recent_mark_normal"), page("central_vt", None)
    both = ["central_vt", "lexington_va"]
    now = json.dumps({"settings": {m: s.made(d, m) for m in both}})
    assert s.check(d, now, both, f) == [] and s.check(d, "", both, f) == [] and s.check(d, "{}", both, f) == []
    other = json.dumps({"settings": {"lexington_va": {"WATER_SUMMERS": "off"}}})
    assert len(s.check(d, other, both, f)) == 1
    page("lexington_va", None)
    assert len(s.check(d, "", both, f)) == 1 and len(s.check(d, now, both, f)) == 2
    assert len(s.check(d, "", ["gone"], f)) == 1
sh = open(f"{HERE}/../tools/test_site/deploy.sh").read()
assert sh.index("settings.py check") < sh.index("push_site || die") and sh.count("push_site") == 2 and sh.count("WATER_SUMMERS=$ws") == 2
assert "$act == run:12_profiles ]] && {" in sh and "act=copy:profiles.html; }" in sh, "PAGES_ONLY keeps the profiles' data too"
assert "$act == run:06_map ]]" in sh and "SETTINGS_OK" in sh
# a note on a map's page: in its bar and on the index, on that map only
import re, subprocess
with tempfile.TemporaryDirectory() as d:
    tool = f"{d}/t"
    os.makedirs(tool)
    open(f"{tool}/inject.py", "w").write(open(f"{HERE}/../tools/test_site/inject.py").read())
    open(f"{tool}/notes.txt", "w").write("# x\nlexington_va water temperatures are being corrected\n")
    for m in ("central_vt", "lexington_va"):
        os.makedirs(f"{d}/docs/{m}")
        open(f"{d}/docs/{m}/stream_map.html", "w").write("<html><head><title>t</title></head><body></body></html>")
    json.dump(dict(maps=["central_vt", "lexington_va"], patches=[], rebuilt={}, deployed="now", main="a", baseline="b"), open(f"{d}/s.json", "w"))
    subprocess.run([sys.executable, f"{tool}/inject.py", f"{d}/docs", "https://x.y/", f"{d}/s.json"], check=True, capture_output=True)
    bar = {m: re.search(r'createTextNode\("(.*?)"\)', open(f"{d}/docs/{m}/stream_map.html").read())[1] for m in ("central_vt", "lexington_va")}
    assert bar["central_vt"].startswith("TEST VERSION") and "water temperatures are being corrected" in bar["lexington_va"], bar
    assert open(f"{d}/docs/index.html").read().count("being corrected") == 1
print("ok")
