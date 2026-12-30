"""The popup's line on cool and hot summers: only while the water stands for named summers, only on a map whose loggers gave the figure, short enough for one line of a phone."""
import os, re, sys
import pandas as pd
here = os.path.dirname(os.path.abspath(__file__)); src = open(os.path.join(here, "../scripts/06_map.py")).read()
fn = src[src.index("def summer_spread():"):src.index("SPREAD = summer_spread()")]
t = pd.read_csv(os.path.join(here, "../scripts/summer_spread.csv"), comment="#")
assert (t.low_f <= t.spread_f).all() and (t.spread_f <= t.high_f).all() and (t.loggers >= 8).all() and t["map"].is_unique
def line(area, words):
    g = dict(pd=pd, os=os, AREA=area, WT_FOR=words, __file__=os.path.join(here, "../scripts/06_map.py")); exec(fn, g); return g["summer_spread"]()
assert line("lexington_va", "") == "" and line("central_vt", "the summers of 2016–2025") == ""
v = line("lexington_va", "the summers of 2016–2025"); assert v == "; creeks here: 3.6 °F from a cool to a hot summer" and len(v) <= 52, v
print("ok")
