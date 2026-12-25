"""data/stored_layers.csv: keys are unique, and every ArcGIS address names a whole service. Three were cut at a "(" when
the rows were made (Burn_Severity_Fire_Perimeters_(2015_2023)_Public_View ...), so the servers answered 404 and the
layers were listed as failed on five maps (found 2026-12-24)."""
import csv, os, re

rows = list(csv.DictReader(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "stored_layers.csv"),
                                encoding="utf-8")))
keys = [r["key"] for r in rows]
assert len(keys) == len(set(keys)), sorted({k for k in keys if keys.count(k) > 1})
WHOLE = re.compile(r"/(Feature|Map|Image|VectorTile|Scene)Server(/\d+)?/?$", re.I)
cut = [(r["key"], r["url"]) for r in rows if "/rest/services/" in r["url"].lower() and not WHOLE.search(r["url"].strip())]
assert not cut, cut
print(f"test_stored_registry: ok, {len(rows)} rows")
