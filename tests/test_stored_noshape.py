"""A server that hides its features' shapes: their rows are kept as a table and the note says so, not "0 features" with no
word (five services on 18 maps' lists, 2026-12-25); a few features without a shape don't hide the others."""
import os, sys, tempfile
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import pandas as pd, config, stored

config.MAP_OUT = tempfile.mkdtemp()
stored._layers = lambda u: [(f"{u}/0", "Land", "Feature Layer")]
row = dict(id="X", key="x", url="https://x.gov/MapServer", layer="", where="", fields="")
shape = dict(type="Point", coordinates=[-118.0, 34.0])
feats = lambda *g: [dict(type="Feature", properties=dict(n=i), geometry=x) for i, x in enumerate(g)]
stored._whole = lambda *a: (feats(None, None), "")
g, why = stored.read(row, (-119, 33, -117, 35))
assert not len(g) and "no shape for 2 of its 2 features" in why and "kept whole: 2 rows" in why, why
assert len(pd.read_csv(f"{config.MAP_OUT}/context/stored/x_table.csv.gz")) == 2
stored._whole = lambda *a: (feats(shape, None), "")
g, why = stored.read(row, (-119, 33, -117, 35))
assert len(g) == 1 and "no shape for 1 of its 2 features" in why, why
stored._whole = lambda *a: ([], "")
assert stored.read(row, (-119, 33, -117, 35))[1] == "no feature inside the study area"
print("test_stored_noshape OK")
