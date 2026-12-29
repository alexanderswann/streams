#!/usr/bin/env python3
"""The low flow a card shows against the same creek's mean flow, on the maps' reach tables: two checks that need no other
source (an outside auditor's, 2026-12-29: Crystal Creek on the Jackson map read 54.5 cfs in late summer and 50.9 over the year).

  above the mean   a late-summer low flow over the yearly mean can't be: one of the two figures is wrong
  over 55 %        suspicious off spring-fed creeks: of 357 gauges with no dam above them 7 are over it (the McCloud, Hat
                   Creek, Spring Creek, Fish Creek ... : springs), and none over its mean

Per map the reaches and miles of each, and the ten longest creeks above the mean. Either figure may be the wrong one: of
the 9 measured places on such a creek the low flow found was above our mean at 5 and far below it at 4, so nothing here
corrects a figure. It fails where a map has more miles above the mean than audit/low_vs_mean_known.json holds for it, plus
a tenth (the tables with handflow.py, which this came with: a build without its measurements shows here); "--known" writes the file anew from these tables.
    low_vs_mean.py [area ...]        tables: TABLES_DIR, else output/  ->  audit/tables/low_vs_mean.csv
"""
import json, os, sys
import numpy as np, pandas as pd

ABOVE, HIGH, SPRING = 1.02, 0.55, 0.3      # (the two are rounded to 0.01 cfs; SPRING: the limestone share of a spring creek's ground)
LEAST = 0.1                                # cfs: under it the rounding makes the ratio
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KNOWN = f"{ROOT}/audit/low_vs_mean_known.json"


def check(t):
    """Bool per reach of a table (low_cfs or, before cardflow.py, dry_cfs; q_ann_cfs; carb_ws): above, high."""
    col = lambda c: pd.to_numeric(t[c], errors="coerce") if c in t else pd.Series(np.nan, index=t.index)
    low, mean = col("low_cfs") if "low_cfs" in t else col("dry_cfs"), col("q_ann_cfs")
    on = ~t.water_class.eq("reservoir") & (low >= LEAST) & (mean > 0)
    return on & (low > ABOVE * mean), on & (low > HIGH * mean) & ~(col("carb_ws") >= SPRING)


def main(areas):
    from common import NAMES, TABLES
    base = os.environ.get("TABLES_DIR") or f"{ROOT}/output"
    known = json.load(open(KNOWN)) if os.path.exists(KNOWN) else {}
    rows, bad, now = [], [], {}
    for a in areas or list(NAMES):
        p = f"{base}/{a}/stream_reaches_ranked.csv"
        if not os.path.exists(p):
            print(f"{a}: no reach table in {base}")
            continue
        t = pd.read_csv(p, low_memory=False).drop_duplicates("sid")
        above, high = check(t)
        mi = pd.to_numeric(t.len_m) / 1609.344
        now[a] = round(float(mi[above].sum()), 1)
        rows.append(dict(area=a, reaches=len(t), miles=round(mi.sum()), above_mean=int(above.sum()), above_mean_mi=now[a],
                         over_55=int(high.sum()), over_55_mi=round(float(mi[high].sum()), 1)))
        top = mi[above].groupby(t.name[above]).sum().sort_values(ascending=False).head(10)
        if len(top):
            print(f"{a}: above the mean: " + ", ".join(f"{n} {v:.1f} mi" for n, v in top.items()))
        if a in known and now[a] > 1.1 * known[a] + 1:
            bad.append(f"{a}: {now[a]:.0f} mi with a low flow above the mean, {known[a]:.0f} when the check was made")
    r = pd.DataFrame(rows)
    r.to_csv(f"{TABLES}/low_vs_mean.csv", index=False)
    print(r.to_string(index=False))
    if "--known" in sys.argv:
        json.dump({**known, **now}, open(KNOWN, "w"), indent=1, sort_keys=True)
    for b in bad:
        print("FAILED", b)
    return 1 if bad and "--known" not in sys.argv else 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.exit(main([a for a in sys.argv[1:] if not a.startswith("-")]))
