"""tools/test_site/settings.py: a test page made with another setting than page_settings.txt says, or than the page online, is
refused; deploy.sh asks it before the push and gives each map its settings"""
import gzip, json, os, sys, tempfile
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, f"{HERE}/../tools/test_site")
import settings as s

want = s.read()
assert want["lexington_va"] == {"PAGES_ONLY": "", "WATER_SUMMERS": "recent_mark_normal"} and "PAGES_ONLY" in want["central_vt"], want
with tempfile.TemporaryDirectory() as d:
    def page(m, v):
        os.makedirs(f"{d}/{m}", exist_ok=True)
        with gzip.open(f"{d}/{m}/map3d_core.js.gz", "wt") as f:
            f.write("window.MAP3D={" + (f'"water_summers":"{v}"' if v else "") + "};")
    page("lexington_va", "recent_mark_normal"), page("central_vt", None)
    both = ["central_vt", "lexington_va"]
    now = json.dumps({"settings": {m: s.made(d, m) for m in both}})
    assert s.check(d, now, both) == [] and s.check(d, "", both) == [] and s.check(d, "{}", both) == []
    other = json.dumps({"settings": {"lexington_va": {"WATER_SUMMERS": "off"}}})
    assert len(s.check(d, other, both)) == 1
    page("lexington_va", None)
    assert len(s.check(d, "", both)) == 1 and len(s.check(d, now, both)) == 2
    assert len(s.check(d, "", ["gone"])) == 1
sh = open(f"{HERE}/../tools/test_site/deploy.sh").read()
assert sh.index("settings.py check") < sh.index("push -q -f origin gh-pages") and sh.count("WATER_SUMMERS=$ws") == 2
assert "$act == run:06_map ]]" in sh and "SETTINGS_OK" in sh
print("ok")
