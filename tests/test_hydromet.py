"""hydromet.py: the reply becomes one row a station, series and day; empty readings are left out; a page that is no table is a
failure; a state that fails keeps the rows of the earlier build, and a new build adds its days without doubling any."""
import os, sys, tempfile
os.environ.setdefault("AREA", "jackson")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import pandas as pd, hydromet as hy, netfetch

T = "DateTime,jck_qd,jck_af\n2026-12-01,280.5,412000\n2026-12-02,,411900\n"
r = hy.parse(T)
assert len(r) == 3 and set(r.param) == {"qd", "af"} and r.value.max() == 412000
try:
    hy.parse("<html><body>Not available</body></html>")
    raise SystemExit("a web page was read as a table")
except netfetch.FetchError:
    pass
d, asked = tempfile.mkdtemp(), []
def good(key, fetch, what):
    asked.append(key)
    if key == "hydromet-ID":
        raise netfetch.FetchError("down")
    return hy.parse(T if len(asked) < 3 else T.replace("280.5", "281.5") + "2026-12-03,290,411800\n").to_dict("records")
netfetch.last_good = good
hy.records(d, ["WY", "ID", "CA"])
a = pd.read_csv(f"{d}/hydromet_daily.csv.gz")
hy.records(d, ["WY", "ID", "CA"])
b = pd.read_csv(f"{d}/hydromet_daily.csv.gz")
assert asked == ["hydromet-WY", "hydromet-ID"] * 2 and len(a) == 3 and len(b) == 5
assert not b.duplicated(["station", "param", "date"]).any() and b.value.min() == 281.5      # (the later reading stands)
hy.records(tempfile.mkdtemp(), ["CA"])      # a state with no series asks nothing
assert len(asked) == 4
print("ok: Hydromet's daily series are read, kept and added to")
