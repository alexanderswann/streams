"""The Forest Service's two pages the project no longer asks (fspages.py): what was read stays with its day, and a page a person saved takes its place."""
import json, os, re, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
SCR = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, SCR)
os.environ.setdefault("AREA", "smokies")
import fspages as F, roadclosures as rc, waysin as W
rows, day = F.kept("cherokee")
assert len(rows) > 20 and "Begin Lat/Long" in rows[0] and day == " (as of Dec 17, 2026)" and F.kept("nothing") == ([], "")
nc, day = F.kept("nc_seasonal")
assert len(nc) > 50 and {"name", "id", "window", "july"} <= set(nc[0])
src = "Cherokee NF (USFS)" + day
assert rc.source(src) == "Cherokee NF (USFS)" and rc.read_day(src, "2026-12-30 03:00") == "2026-12-17"          # never the day of the build
assert W._by("Cherokee NF (USFS) (as of Dec 17)") == "Cherokee NF, as of Dec 17" and W._by("Pennsylvania Game Commission") == "Pennsylvania Game Commission"
# no script asks the site: its addresses are links on cards and in the credits, or in fspages.py, which has no download in it
for f in sorted(os.listdir(SCR)):
    if f.endswith(".py"):
        t = open(os.path.join(SCR, f), encoding="utf-8").read()
        assert not re.search(r"(?:fetch|get_text|get_json|requests\.\w+|urlopen)\([^\n]*www\.fs\.usda\.gov", t), f
assert not re.search(r"\b(netfetch|requests|urllib)\b", open(F.__file__, encoding="utf-8").read())
# a person's saved page
page = """<html><table><tr><th>District</th><th>County</th><th>Road_Number</th><th>Road_Name</th><th>Milepost</th><th>Begin Lat/Long</th><th>End Lat/Long</th><th>Reason for Closure</th><th>Construction_Start_Date</th>
<th>Construction_End_Date</th></tr><tr><td>Tellico</td><td>Monroe</td><td>35-1</td><td>Citico&nbsp;Creek Rd</td><td>1</td><td>35.5,-84.1</td><td>35.4,-84.0</td><td>Bridge out</td><td>July 2026</td><td>TBD</td></tr></table></html>"""
with tempfile.TemporaryDirectory() as d:
    keep, F.KEPT = F.KEPT, f"{d}/kept.json"
    open(f"{d}/a.html", "w").write(page)
    open(f"{d}/b.html", "w").write("<html><h2>Trail and Road Seasonal Closures</h2><p>January 2nd - April 1st</p><p>Deep Gap (FS 71)</p><p>May 16th - October 1st</p><p>Seaborn (FS 174): gate</p>Peregrine Falcon Rock Cliff</html>")
    open(f"{d}/c.html", "w").write("<html>Access denied</html>")
    assert F.take(f"{d}/a.html", "2027-01-05") == "cherokee" and F.take(f"{d}/b.html", "2027-01-06") == "nc_seasonal"
    rows, day = F.kept("cherokee")
    assert rows[1][3] == "Citico Creek Rd" and day == " (as of Jan 5, 2027)"
    assert [(r["name"], r["id"], r["july"]) for r in F.kept("nc_seasonal")[0]] == [("Deep Gap", "71", False), ("Seaborn", "174", True)]
    F.take(f"{d}/a.html", "2026-12-20")
    assert F.kept("cherokee")[1] == " (as of Jan 5, 2027)"          # (an older page takes nothing's place)
    try:
        F.take(f"{d}/c.html")
        raise SystemExit("a refusal was taken for a page")
    except ValueError:
        pass
    assert F.kept("cherokee")[1] == " (as of Jan 5, 2027)"          # (and what is held stays)
    F.KEPT = keep
print("test_fs_pages: ok")
