"""tables.py matches a report's rows to creeks by name only where its line in table_sources.csv says so: a report on one
valley names creeks that other valleys have too (SIR 2014-5151 on Idaho's Wood River Valley: 108 of 108 name matches on
the jackson map were creeks some 165 miles away). Gauge ids and positions still match.
Run: .venv/bin/python tests/test_table_joins.py  (no network; nothing is written)."""
import os, sys
os.environ["AREA"] = "central_vt"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
os.chdir(sys.path[0])
import pandas as pd, tables as t

t._gauges = lambda: [("13011000", "TRAIL CREEK NR VICTOR ID", -111.1, 43.6, "gauge_sites.gpkg")]
t._reach_names = lambda: {"trail creek": [7]}
rows = [["Site", "Latitude", "Longitude"], ["Trail Creek at Ketchum", "43.68", "-114.36"],
        ["Trail Creek near Victor", "43.6", "-111.1"], ["13011000", "", ""]]
cells = pd.DataFrame([(s, 0, i, c, x) for s in ("A", "B") for i, r in enumerate(rows) for c, x in enumerate(r)],
                     columns=["row", "table", "r", "c", "text"])
j = t.join(cells, {("A", 0): rows[0], ("B", 0): rows[0]}, {"B"})
how = {s: sorted(set(zip(j.how[j.row == s], j.r[j.row == s]))) for s in ("A", "B")}
assert how["A"] == [("gauge_name", 1), ("gauge_name", 2), ("latlon", 2), ("reach", 1), ("reach", 2), ("site_no", 3)], how["A"]
assert how["B"] == [("latlon", 2), ("site_no", 3)], how["B"]

src = t.sources()
assert all(set(s["join"].split(";")) <= {"names", "site_no", "latlon"} for s in src)
assert len({s["row"] for s in src}) == len(src) == len({s["slug"] for s in src})
assert [s["row"] for s in src if "names" not in s["join"].split(";")] == ["ID-484ee2ea"]
print("table joins: ok")
