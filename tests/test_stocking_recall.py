"""The stocking check reads a per-water report's date wherever the card says it: in the stocked note, or as "stocked until 2024, on no list since".
    .venv/bin/python tests/test_stocking_recall.py"""
import csv, os, subprocess, sys, tempfile
import geopandas as gpd, pandas as pd, shapely
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = "WGFD's stocking report (per water)"


def run(reaches, listed):
    """(exit code, the misses) of the check on a made-up map. reaches: (name, stock_note, stock_until); listed: (water, year); each a mile from the next."""
    with tempfile.TemporaryDirectory() as d:
        t = f"{d}/output/jackson"
        os.makedirs(f"{t}/context"), os.makedirs(f"{t}/hoback")
        line = lambda i: shapely.LineString([(-110.6, 43.2 + i * .02), (-110.59, 43.2 + i * .02)])
        sid = [f"hoback:s{i}" for i in range(len(reaches))]
        gpd.GeoDataFrame({"sid": sid}, geometry=[line(i) for i in range(len(sid))], crs=4326).to_file(f"{t}/streams_drawn.gpkg")
        pd.DataFrame({"sid": sid, "name": [r[0] for r in reaches], "in_lake": False}).to_csv(f"{t}/stream_reaches_ranked.csv", index=False)
        pd.DataFrame({"sid": sid, "stock_note": [r[1] for r in reaches], "stock_until": [r[2] for r in reaches], "spp_found": "cutthroat 2024"}).to_csv(f"{t}/hoback/context_streams.csv", index=False)
        at = [next(i for i, r in enumerate(reaches) if r[0] == w) for w, _ in listed]
        gpd.GeoDataFrame({"state": "WY", "source": SRC, "year": [float(y) for _, y in listed], "water": [w for w, _ in listed], "where": "Sublette County", "species": "Cutthroat", "why": ""},
                         geometry=[line(i) for i in at], crs=4326).to_file(f"{t}/context/stock_list.gpkg")
        p = subprocess.run([sys.executable, "-W", "ignore", f"{ROOT}/audit/scripts/stocking_recall.py", "jackson"], capture_output=True, text=True,
                           env={**os.environ, "TABLES_DIR": f"{d}/output", "AUDIT_TABLES": f"{d}/audit"})
        f = f"{d}/audit/stocking_recall_misses.csv"
        assert os.path.exists(f), p.stderr[-2000:]
        rows = list(csv.DictReader(open(f))) if os.path.getsize(f) > 2 else []
        return p.returncode, [(r["water"], r["undated"], r["stock_until"]) for r in rows]


NOTE = "WGFD stocked it 1x in 2025, last June 2025"
# the report's older stocking stands on the card as "stocked until 2024": its date is there
assert run([("Cabin Creek", None, 2024), ("Salt River", NOTE, None)], [("Cabin Creek", 2024), ("Salt River", 2025)]) == (0, [])
# marked by another list alone, or with an older year than the report's: the report's date is missing, and the check says so
assert run([("Cabin Creek", "on the state's list of stocked waters", None)], [("Cabin Creek", 2024)]) == (1, [("Cabin Creek", "True", "")])
assert run([("Cabin Creek", None, 2023)], [("Cabin Creek", 2024)]) == (1, [("Cabin Creek", "True", "2023")])
# not marked at all: a miss for the mark, not for the date
assert run([("Cabin Creek", None, None)], [("Cabin Creek", 2024)]) == (1, [("Cabin Creek", "False", "")])
print("test_stocking_recall: ok")
