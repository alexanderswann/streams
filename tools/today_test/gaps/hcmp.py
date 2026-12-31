"""hcmp.py <before> <after> [leave out gauge,...]: marks off by season, before and after, the mean over the gauges"""
import sys, pandas as pd
a, b = (pd.read_pickle(f"out/hide_{t}.pkl") for t in sys.argv[1:3]); x = sys.argv[3].split(",") if len(sys.argv) > 3 else []
j = a.merge(b[["day", "s", "em", "live"]], on=["day", "s"], suffixes=("", "2")); j = j[~j.s.isin(x)]
f = lambda q: (lambda g: pd.Series(dict(gauges=len(g), before=g.em.mean(), after=g.em2.mean(), usual=g.um.mean(), better_at=(g.em2 < g.em - 1e-9).sum(), worse_at=(g.em2 > g.em + 1e-9).sum())))(q.groupby("s")[["em", "em2", "um"]].mean())
print(sys.argv[1:3], "without", x); print(pd.DataFrame({**{s: f(q) for s, q in j.groupby("sea")}, "all": f(j), "days away from usual": f(j[j.away])}).T.round(2).to_string())
