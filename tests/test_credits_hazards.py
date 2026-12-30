"""The credits page says what the maps warn of, and names the maps with a debris-flow warning by their own tables (credits._hazards).
    .venv/bin/python tests/test_credits_hazards.py"""
import os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/scripts")
os.environ.setdefault("AREA", "central_vt")
import pandas as pd
import credits

maps = credits._visible()
with tempfile.TemporaryDirectory() as t:
    keep, credits.ROOT = credits.ROOT, t
    for k, v in ((maps[0], ["high (2024 fire)", None]), (maps[1], [None, None])):
        os.makedirs(f"{t}/output/{k}")
        pd.DataFrame(dict(sid=["a", "b"], debris_flow=v)).to_csv(f"{t}/output/{k}/stream_reaches_ranked.csv", index=False)
    w = credits._hazards()
    assert f'href="{maps[0]}/stream_map.html"' in w and f'href="{maps[1]}/' not in w and "No map checks landslides" in w, w
    os.remove(f"{t}/output/{maps[0]}/stream_reaches_ranked.csv")          # no map has one: no empty list
    assert "now on" not in credits._hazards() and "assessed." in credits._hazards()
    credits.ROOT = keep
assert '<p class="lede" id="hazards">' in open(f"{ROOT}/scripts/credits.py").read()
print("test_credits_hazards: ok")
