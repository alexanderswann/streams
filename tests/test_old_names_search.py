"""The map's search finds a creek by the names it had before (mapsearch.py older_names, map_search.js byOldName): the right creek of
several of one name, by the old name typed whole or short of its last word, below every creek that has that name today; and no old
name stands in the file or in the result, for some were changed for being offensive. And a creek without a name is found by the hollow or
canyon a state's lines say it lies in, below a creek of that name."""
import json, os, subprocess, sys, tempfile
os.environ.setdefault("AREA", "w_nc")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import numpy as np, pandas as pd
import gazetteer, gnisnames, mapsearch as m

# the register: two creeks named Engine Creek (one was Injun Creek), one renamed whose old name another creek has today, a river cut by
# the map's edge at both ends, a creek the map still calls by its old name
reg = pd.DataFrame([(1, "Engine Creek", 35.70, -83.40, 35.68, -83.42), (2, "Engine Creek", 35.30, -83.10, 35.28, -83.12),
                    (3, "Smith Creek", 35.50, -83.50, 35.52, -83.52), (4, "Mill Creek", 35.60, -83.60, 35.62, -83.62),
                    (5, "Long River", 34.00, -83.05, 37.00, -83.05), (6, "Tsi-squa-hi Branch", 35.40, -83.30, 35.42, -83.32),
                    (7, "Far Creek", 30.0, -80.0, 30.1, -80.1), (8, "No Source Creek", 35.45, -83.45, np.nan, np.nan)],
                   columns=["id", "name", "lat", "lon", "slat", "slon"]).assign(cls="Stream")
old = {1: ["Injun Creek"], 3: ["Mill Creek"], 5: ["Rivière Longue", "Squaw Fork"], 6: ["Chesquaw Branch"], 7: ["Mill Creek"], 8: ["Nosource Creek"]}
gnisnames.register = lambda states: reg
gnisnames.other_names = lambda ids: {k: v for k, v in old.items() if k in set(ids)}
gazetteer.rows = lambda b: []


def reach(name, *pts, score=50, **more):
    x, y = pts[0]
    return {"type": "Feature", "geometry": {"type": "LineString", "coordinates": pts}, "properties": {"n": name, "x": x, "y": y, "fs": score, "a": 1, **more}}


D = {"streams": {"features": [
    reach("Engine Creek", (-83.42, 35.68), (-83.40, 35.70)), reach("Engine Creek", (-83.12, 35.28), (-83.10, 35.30)),
    reach("Smith Creek", (-83.52, 35.52), (-83.50, 35.50)), reach("Mill Creek", (-83.62, 35.62), (-83.60, 35.60)),
    reach("Long River", (-83.05, 35.70), (-83.05, 35.20)), reach("Chesquaw Branch", (-83.32, 35.42), (-83.30, 35.40)),
    reach("No Source Creek", (-83.46, 35.46), (-83.45, 35.45)), reach("Engine Creek Branch", (-83.70, 35.21), (-83.71, 35.20)),
    reach(None, (-83.72, 35.72), (-83.71, 35.71), va="Volcano Canyon"), reach(None, (-83.71, 35.71), (-83.70, 35.70), va="Volcano Canyon"), reach(None, (-83.60, 35.71), (-83.60, 35.70)),
    reach("Volcano Canyon Creek", (-83.20, 35.72), (-83.20, 35.70))]}}
with tempfile.TemporaryDirectory() as d:
    n, _ = m.build(D, d, (-83.8, 35.1, -83.0, 35.8), lambda p: 8)
    js = open(f"{d}/names.js", encoding="utf-8").read()
    assert n["s"] == 10 and n["with an older name"] == 5, n
    low = js.lower()
    assert not any(w in low for w in ("injun", "squaw fork", "rivi", "nosource")), js
    assert "chesquaw" in low and "squa-hi" not in low                          # (its own name on this map until the names are renewed)
    ask = ["Injun Creek", "injun", "Injun Cr", "injun cree", "inju", "mill creek", "Engine Creek", "squaw fork", "Riviere Longue", "tsi-squa-hi",
           "Tsi squa hi br", "nosource", "", "creek", "volcano canyon", "volcano"]
    test = f"""var window = this, document = undefined; const L = require_("{HERE}/../scripts/map_search.js");
    function require_(p) {{ load(p); return streamSearch; }}
    load("{d}/names.js");
    const map = {{getCenter: () => ({{lng: -83.4, lat: 35.5}}), getBounds: () => ({{getEast: () => -83, getWest: () => -83.8, getNorth: () => 35.8, getSouth: () => 35.1}})}};
    print(JSON.stringify({json.dumps(ask)}.map(q => L.find(window.STREAMS_NAMES, map, q).map(r => [r[0][1], r[0][4], r[1]]))));"""
    JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc"
    if os.path.exists(JSC):                                                    # (a Mac's; the Linux builder has none)
        with open(f"{d}/t.js", "w") as f:
            f.write(test)
        r = subprocess.run([JSC, f"{d}/t.js"], capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stdout + r.stderr
        got = dict(zip(ask, json.loads(r.stdout)))
        for q in ("Injun Creek", "injun", "Injun Cr", "injun cree"):
            assert [(a, c) for a, _, c in got[q]] == [("Engine Creek", True)] and got[q][0][1] > 35.6, (q, got[q])     # the one that had it
        assert got["inju"] == [] and got[""] == []
        assert [(a, c) for a, _, c in got["mill creek"]] == [("Mill Creek", False), ("Smith Creek", True)], got["mill creek"]
        assert [a for a, _, c in got["Engine Creek"]] == ["Engine Creek", "Engine Creek", "Engine Creek Branch"] and not any(c for *_, c in got["Engine Creek"])
        assert [a for a, *_ in got["squaw fork"]] == [a for a, *_ in got["Riviere Longue"]] == ["Long River"], got
        for q in ("tsi-squa-hi", "Tsi squa hi br"):                            # today's name, on a map that has the old one yet
            assert [a for a, *_ in got[q]] == ["Chesquaw Branch"], (q, got[q])
        assert [a for a, *_ in got["nosource"]] == ["No Source Creek"]
        assert not any(c for *_, c in got["creek"])
        for q in ("volcano canyon", "volcano"):
            assert [a for a, *_ in got[q]] == ["Volcano Canyon Creek", "Unnamed creek in Volcano Canyon"], (q, got[q])
# the lists the two files share are read, not copied
assert m.CANON["cr"] == "creek" and "branch" in m.KINDS and m.words("Injun Cr.") == ["injun", "creek"] and m.keys("Creek") == [m.key(["creek"])]
print("old names in the search ok")
