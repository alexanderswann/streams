"""A creek's fishing closure or restriction (11_context.py: the Cherokee waters open to enrolled members only, Rhode
Island's closed spring, Pennsylvania's children-only waters, Virginia's landowner permits) reaches its card. From
2026-12-15 to 2026-12-29 its column had the name of one score() writes (water_rule), and no card showed one.
Run: .venv/bin/python tests/test_fishing_rule_kept.py  (no network; writes to a temporary folder only)."""
import os, re, sys, tempfile
os.environ["AREA"] = "smokies"
S = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "scripts")
sys.path.insert(0, S)
os.chdir(S)
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString
import scoring

CLOSED = "Closed to the public: fishing for enrolled members only"
g = gpd.GeoDataFrame({"sid": ["r1:s0", "r1:s1"], "geometry": [LineString([(0, 0), (1, 1)]), LineString([(1, 1), (2, 2)])]}, crs=4326)
for col in ("fishing_rule", "water_rule"):           # today's table, and one written before the change
    with tempfile.TemporaryDirectory() as t:
        d = f"{t}/r1"
        os.makedirs(d)
        g.to_file(f"{d}/streams_scored.gpkg")
        pd.DataFrame({"sid": g.sid, col: [CLOSED, None], "wilderness": [None, "W"]}).to_csv(f"{d}/context_streams.csv", index=False)
        a = scoring.attach(g, "sid", [d], "streams")
    assert a.fishing_rule.iloc[0] == CLOSED and pd.isna(a.fishing_rule.iloc[1]) and "water_rule" not in a, (col, list(a.columns))

# what was read at a reach and is changed by the score is named; the score's own evidence may change
b = a.assign(water_class="mostly dry", water_rule="x")
assert scoring.written_over(b, b) == []
assert scoring.written_over(b, b.assign(water_class="year-round", water_rule="NHD class")) == []
assert scoring.written_over(b, b.assign(fishing_rule="NHD class")) == ["fishing_rule"]
assert scoring.written_over(b, b.iloc[::-1].assign(new=1)) == [], "the order of the rows is no change"
assert scoring.written_over(b.assign(burn_year=[np.nan, 2020.0]), b.assign(burn_year=[np.nan, 2021.0])) == ["burn_year"]

# no column of 11_context.py's has the name of one scoring.py makes, and the card reads the one 11_context.py writes
ctx, sco, page = (open(f"{S}/{f}", encoding="utf-8").read() for f in ("11_context.py", "scoring.py", "06_map.py"))
made = set(re.findall(r'\bs\["(\w+)"\]\s*=[^=]', sco))
read = set(re.findall(r'\b(?:out|cs)\["(\w+)"\]\s*=[^=]', ctx))
assert "water_rule" in made and "fishing_rule" in read, "the patterns no longer find the columns"
assert not made & read, f"both 11_context.py and scoring.py write {sorted(made & read)}"
flags = page[page.index('"flags": ['):]
assert "s_show.fishing_rule" in flags[:3000] and "s_show.water_rule" not in flags[:3000]
# ... and alone as "fr", which the phone's card shows under the name: never guessed from the notes' words, since a map
# built before the repair above still has "⚠ typical" there
shell = open(f"{S}/map_shell.js", encoding="utf-8").read()
assert re.search(r'"fr": \[wrl .* for wrl in s_show\.fishing_rule\]', page) and re.search(r'for k_ in \([^)]*"fr"[^)]*\):', page)
assert shell.index("if (p.fr)") < shell.index("troutToday.card(p"), "the rule comes before how the creek fishes today"
print("fishing rules on the cards: ok")
