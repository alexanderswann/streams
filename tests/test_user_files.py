"""The files the user downloads by hand are read right (the first 44 came 2026-12-25; three readers written without the
real file would have failed on them: an encoding that was a sentence, a fixed species given as one name and read letter by
letter, and FLOwPER's yearly date column, named Obs_Date). The last part needs the files and is left out without them.
Run: .venv/bin/python tests/test_user_files.py  (no network)"""
import codecs, csv, json, os, sys, warnings, zipfile
warnings.filterwarnings("ignore")
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
os.environ.setdefault("AREA", "jackson"); os.environ["NET_FAIL"] = "1"
sys.path.insert(0, os.path.join(R, "scripts"))
os.chdir(sys.path[0])
import geopandas as gpd
import permanence, surveyfiles

for s in surveyfiles.specs():
    codecs.lookup(s.get("encoding") or "utf-8")              # (raises LookupError on a sentence)
assert surveyfiles._species_of({}, dict(species_fixed="brook trout")) == ["brook trout"]
assert surveyfiles._species_of({}, dict(species_fixed=["steelhead", "brook trout"])) == ["steelhead", "brook trout"]

# a ScienceBase item saved under its number (tools/sciencebase/get.py) is found where no file stands under the source's own name (2026-12-29)
import tempfile
with tempfile.TemporaryDirectory() as d_:
    os.environ["FISHING_INBOX"], hucs = d_, permanence.area_huc2
    for it, n_ in (("aaa", 1), ("bbb", 30)):
        os.makedirs(f"{d_}/sciencebase/{it}")
        open(f"{d_}/sciencebase/{it}/km.table_17_{n_}day.txt", "w").write('"area.km2" "p" "se" "lo" "hi"\n"1" 0.2 0.5 0.1 0.2 1\n"2" 10 0.1 0.1 0 0.3\n')
    permanence.area_huc2 = lambda poly: {"17"}
    tabs, _, units = permanence.read_lookup(dict(slug="lookup75", url="sb:zzz"), None, None, None, dict(sets=["aaa", "bbb"], n=[1, 30]))
    assert units == ["17"] and set(tabs) == {("17", 1), ("17", 30)} and tabs["17", 1].prob.tolist() == [0.5, 0.1]
    assert permanence.by_hand("sb:aaa#km\\.table_17.*", "us", "some_slug").endswith("sciencebase/aaa/km.table_17_1day.txt")
    permanence.area_huc2 = hucs
    del os.environ["FISHING_INBOX"]

n = 0
for r in permanence.table():
    if r["format"] != "shp_zip" or not r["url"].startswith("sb:"):
        continue
    try:
        p = permanence.download(r["slug"], r["url"], r["state"].split("|")[0].lower())
    except PermissionError:                                  # not downloaded (or not on this machine)
        continue
    spec = json.loads(r["fields"])
    shp = next(x for x in zipfile.ZipFile(p).namelist() if x.lower().endswith(".shp"))
    g = gpd.read_file(f"/vsizip/{p}/{shp}", rows=5000)
    miss = {spec.get("date"), spec["state"].get("col")} - {None} - set(g.columns)
    assert not miss, (r["slug"], miss, list(g.columns))
    d = permanence.normalise(g.drop(columns="geometry").assign(lon=0.0, lat=0.0), spec, r["row"], r["slug"])
    assert (d.date != "").mean() > 0.8, (r["slug"], "rows without a date")     # (746 of PROSPER's 24,316 are "Unknown" in the source)
    n += 1
print(f"test_user_files: ok ({n} of the user's flow files read)")
