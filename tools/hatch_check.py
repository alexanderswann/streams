#!/usr/bin/env python3
"""The card's hatches held against the hatch charts on file (data/hatch_chart_list.csv), whole rivers held back: for each
river (and each region's chart) the seasons, the ranks and the river's own chart are made without any chart of that river
or of a chart family that speaks for it, and the card of its best trout reaches is scored against its charts.

  .venv/bin/python tools/hatch_check.py --maps DIR [--tables DIR] [--own] [--script JS --as-built] [--codes]

--maps: the folder of built maps; --tables: calendar tables to use instead of the maps' own (<map>.json: calendar.json's form);
--own: with the river's own charts in (what the page shows); --as-built: the tables as they are, nothing refitted (with
--script, an older page script: the state before). Scores, a river and insect counting once whatever its charts and reaches:
  shown      the card names it in a month the chart has it          on       on then, named or left off
  middle     the middle of our season within a month of the chart's
  outside    half-months the card names an insect the chart lists, but over a half-month outside the chart's (tables only)
  unlisted   half-months it names an insect the chart doesn't list (a shop's list is not a survey: no error by itself)
Ranges: 95 %, rivers drawn anew 2,000 times."""
import argparse
import collections
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "scripts")]
import hatch_card
import hatchcharts as hc
import troutcal as tc

# the hatches anglers go for: the rest (fall's, the small and the local ones) are scored in "all"
MINOR = {"midges", "caddis", "green sedges", "giant stoneflies", "yellow drakes", "golden drakes", "gray drakes", "chocolate duns", "Cahills",
         "Pink Alberts", "Callibaetis", "large BWOs", "fall caddis", "little black stoneflies"}
OLD = {"Pink Alberts": ["Cahills"], "black caddis": ["Mother's Day caddis"]}                          # the names an earlier page had for them


def tailwater(p):
    return "w" in p["fx"].split()[8:]


def best(rows, c, n=8):
    """The chart's reaches: the better half by fish score of its river, n of them by size; a region's, 40 good creeks"""
    rows = [p for p in rows if p.get("cz") and len(p.get("fx", "").split()) >= 8 and p.get("n") and "(side channel)" not in p["n"]]
    if not c["river"]:
        v = sorted((p for p in rows if (p.get("fs") or 0) >= 60 and p["a"] >= 15), key=lambda p: (p["x"], p["y"]))
        random.Random(1).shuffle(v)
        return v[:40]
    w, s, e, nn = (float(c[k]) for k in ("west", "south", "east", "north"))
    v = [p for p in rows if p["n"] == c["river"] and w <= p["x"] <= e and s <= p["y"] <= nn and p["a"] >= float(c["min_sq_mi"]) * 2.59
         and (not c["tailwater"] or tailwater(p) == (c["tailwater"] == "yes"))]
    if not v:
        return []
    cut = sorted(p.get("fs") or 0 for p in v)[len(v) // 2]
    v = sorted((p for p in v if (p.get("fs") or 0) >= cut), key=lambda p: p["a"])
    return v if len(v) <= n else [v[round(i * (len(v) - 1) / (n - 1))] for i in range(n)]


def table(cal, area, charts, own):
    """The map's calendar table with its hatch part made again from these charts"""
    f = dict(cal["fly"])
    side = "W" if f["west"] else "E"
    f.update(win=hc.windows(side == "W", charts), pw=hc.ranks(side == "W", charts), charts=hc.river_charts(area, charts) if own else [])
    if f.get("smp"):
        f["smp"] = dict(f["smp"], dam=hc.scarce_below_dams(side == "W", charts))
    return dict(cal, fly=f)


def names(insect):
    kinds = {"caddis": ["tan caddis", "black caddis", "green sedges", "Mother's Day caddis"]}
    return kinds.get(insect, [insect] + OLD.get(insect, []))


def spans(s):
    return [tuple(x) for x in hc._spans([h in s for h in range(24)])]


def mid(a, b):
    return (a + (b - a) % 24 / 2) % 24


def apart(x, y):
    return min((x - y) % 24, (y - x) % 24)


def score(c, res):
    """{insect: [(shown, on, middle's distance or None) per reach]}, [(outside, unlisted) share per reach]"""
    out, inv = collections.defaultdict(list), []
    for o in res:
        if not o or not o["h"]:
            continue
        on, sh = collections.defaultdict(set), collections.defaultdict(set)
        for h, x in o["h"].items():
            for y in x["on"]:
                on[y["name"]].add(int(h))
            for y in x.get("show") or x["on"][:3]:
                sh[y["name"]].add(int(h))
        near = collections.defaultdict(set)
        for k, sp in c["on"].items():
            want = {(a + i) % 24 for a, b in sp for i in range((b - a) % 24 + 1)}
            for n in names(k):
                near[n] |= {(h + d) % 24 for h in want for d in (-1, 0, 1)}
            if k == "midges":
                continue
            o_, s_ = set().union(*(on[n] for n in names(k))), set().union(*(sh[n] for n in names(k)))
            if not c["river"] and not o_:
                continue                                     # a region's chart doesn't say the insect lives in this creek
            m = {h // 2 for h in want}
            out[k].append((bool({h // 2 for h in s_} & m), bool({h // 2 for h in o_} & m),
                           min(apart(mid(*a), mid(*b)) for a in spans(o_) for b in sp) if o_ else None))
        if c["kind"] == "table" and len(c["on"]) >= 6:
            t = [(n, h) for n, s in sh.items() if n != "midges" for h in s]
            if t:
                inv.append((sum(n in near and h not in near[n] for n, h in t) / len(t), sum(n not in near for n, h in t) / len(t)))
    return out, inv


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--maps", required=True), a.add_argument("--tables"), a.add_argument("--script", default=hatch_card.SCRIPT)
    a.add_argument("--own", action="store_true"), a.add_argument("--as-built", action="store_true"), a.add_argument("--codes", action="store_true")
    a.add_argument("--json", help="write each river's scores here")
    a = a.parse_args()
    every = hc.charts()
    folds = collections.OrderedDict()
    for c in every:
        if c["map"]:
            folds.setdefault((c["map"], c["river"], c["tailwater"]) if c["river"] else ("region", c["family"], ""), []).append(c)
    rows, cal, cells, inv = {}, {}, collections.defaultdict(list), collections.defaultdict(list)
    for m in sorted({c["map"] for c in every if c["map"]}):
        rows[m] = hatch_card.reaches(f"{a.maps}/{m}")
        cal[m] = json.load(open(f"{a.tables}/{m}.json" if a.tables else f"{a.maps}/{m}/calendar.json"))
    for fold, cs in folds.items():
        fam, rv = {c["family"] for c in cs}, {c["river"] for c in cs} - {""}
        left = every if a.own else [c for c in every if c["family"] not in fam and c["river"] not in rv]
        for c in cs:
            m, v = c["map"], best(rows[c["map"]], c)
            if not v:
                continue
            t = cal[m] if a.as_built else table(cal[m], m, left, a.own)
            got, iv = score(c, hatch_card.run(v, t, a.script))
            for k, x in got.items():
                cells[fold, k] += x
            inv[fold] += iv
    kind = {"rivers": lambda f: f[0] != "region", "regions": lambda f: f[0] == "region"}
    share = lambda v: sum(v) / len(v) if v else float("nan")
    val = {k: (share([x[0] for x in v]), share([x[1] for x in v]),
               share([x[2] <= 2 for x in v if x[2] is not None]) if any(x[2] is not None for x in v) else None) for k, v in cells.items()}
    rng = random.Random(7)
    for name, ok in kind.items():
        fs = [f for f in folds if ok(f)]
        for label, keep in (("main hatches", lambda k: k not in MINOR), ("all insects", lambda k: True)):
            of = {f: [v for (g, k), v in val.items() if g == f and keep(k)] for f in fs}
            def stat(fl):
                v = [x for f in fl for x in of[f]]
                i = [x for f in fl for x in ([tuple(map(share, zip(*inv[f])))] if inv[f] else [])]
                return [share([x[0] for x in v]), share([x[1] for x in v]), share([x[2] for x in v if x[2] is not None]),
                        share([x[0] for x in i]), share([x[1] for x in i])]
            s = stat(fs)
            b = [stat([rng.choice(fs) for _ in fs]) for _ in range(2000)]
            lo_hi = [sorted(x[i] for x in b if x[i] == x[i]) for i in range(5)]
            print(f"{name}, {label} ({len([f for f in fs if of[f]])}, {sum(len(v) for v in of.values())} river-insects): " + ", ".join(
                f"{w} {100 * s[i]:.0f} % ({100 * q[int(.025 * len(q))]:.0f}-{100 * q[int(.975 * len(q))]:.0f})"
                for i, (w, q) in enumerate(zip(("shown", "on", "middle", "outside", "unlisted"), lo_hi)) if q))
    if a.codes:
        by = collections.defaultdict(list)
        for (f, k), v in val.items():
            if f[0] != "region":
                by[k].append(v)
        for k, v in sorted(by.items(), key=lambda x: -len(x[1])):
            print(f"  {k:24s} {len(v):2d} rivers: shown {100 * share([x[0] for x in v]):3.0f} %, on {100 * share([x[1] for x in v]):3.0f} %, "
                  f"middle {100 * share([x[2] for x in v if x[2] is not None]):3.0f} %")
    if a.json:
        json.dump([[*f, k, *v] for (f, k), v in val.items()], open(a.json, "w"))


if __name__ == "__main__":
    main()
