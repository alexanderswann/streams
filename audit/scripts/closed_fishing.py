"""The creeks a state closes to fishing (data/closed_fishing.geojson: 31 waters of California, Pennsylvania, Oregon and Wyoming, each by its
agency's own line or area, or by its name near a point): does the creek's card say so?

The user decided that fishing rules come later, and are not to be forgotten. So this only counts: "tracked, not shown yet", a line a water, and
their number per map. FAILS = True (or CLOSED_FISHING=fail) makes every one that isn't said a failure, and with it the publish gate (run_all.sh);
the golden places of the kind `no_fishing` (golden_check.py) go by the same switch.

    .venv/bin/python audit/scripts/closed_fishing.py [area ...]        (SITE_DIR: the maps; common.py)
Writes closed_fishing.csv. A list is a year's: the rows' `read` is the day it was read, and one of an earlier year is DUE to be read again."""
import csv, datetime, json, os, re, sys
import numpy as np, shapely
from common import NAMES, ROOT, TABLES
from drawnmap import CREEKS, Map, metres

FAILS = os.environ.get("CLOSED_FISHING", "") == "fail"          # the switch: True when the rules are to be on the cards
LIST = f"{ROOT}/data/closed_fishing.geojson"
NEAR_M = 45                    # a drawn creek whose middle lies this near an agency's line is that creek (lidar's line against the 1:24,000 one)
SAYS = re.compile(r"(?i)\bclosed to (?:all )?(?:fishing|angling)|\bno (?:fishing|angling)\b|\bfishing (?:is )?(?:closed|prohibited|not allowed|forbidden)")
COLS = ["map", "rule", "water", "reaches", "say_so", "best_score", "closed", "url"]


def says(m, p):
    """The words by which a creek's card says it is closed to fishing, or None: its access flags, trout and water lines, and the orders on it."""
    orders = m.lbl.get("orders") or []
    text = [str(p.get(k) or "") for k in ("flags", "tr", "uc", "fr", "acc")] + [orders[int(i)].get("t", "") for i in str(p.get("oc") or "").split(",") if i.isdigit() and int(i) < len(orders)]
    hit = next((x for x in text if SAYS.search(x)), None)
    return hit and SAYS.search(hit)[0]


def waters(area, path=LIST):
    with open(path, encoding="utf-8") as f:
        return [(x["properties"], shapely.geometry.shape(x["geometry"])) for x in json.load(f)["features"] if x["properties"]["map"] == area]


def reaches(m, p, g):
    """The drawn reaches of one closed water: inside its area, along its line, or of its name round its point."""
    out = []
    for k in CREEKS:
        geoms, tree = m.shapes(k)
        feats = m.layer(k)
        c = g.centroid
        zone = shapely.box(*g.buffer((p.get("within_m") or NEAR_M) / 80_000).bounds)
        for i in tree.query(zone, predicate="intersects") if len(geoms) else ():
            q, mid = feats[i][0], geoms[i].interpolate(0.5, normalized=True) if geoms[i].geom_type == "LineString" else geoms[i].representative_point()
            if p.get("name"):
                ok = re.search(p["name"], str(q.get("n") or "")) and re.search(p.get("drainage") or "", f"{q.get('d')} {q.get('k')}") and metres(geoms[i], c.y, c.x) <= p["within_m"]
            else:
                ok = g.covers(mid) if "Polygon" in g.geom_type else metres(g, mid.y, mid.x) <= NEAR_M
            if ok:
                out.append(q)
    return out


def one(area, m=None):
    m = m or Map(area)
    if not m.there:
        return []
    out = []
    for p, g in waters(area):
        r = reaches(m, p, g)
        out.append([area, p["rule"], p["water"], len(r), sum(says(m, q) is not None for q in r), max((int(q.get("fs") or 0) for q in r), default=None), p["closed"], p["url"]])
    return out


def main(areas):
    rows = [x for a in areas or NAMES for x in one(a)]
    with open(f"{TABLES}/closed_fishing.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerows([COLS, *rows])
    with open(LIST, encoding="utf-8") as f:
        old = {x["properties"]["url"] for x in json.load(f)["features"] if x["properties"]["read"][:4] < str(datetime.date.today().year)}
    for u in sorted(old):
        print(f"  DUE to be read again, this year's rules: {u}")
    bad = 0
    for a in dict.fromkeys(x[0] for x in rows):
        mine = [x for x in rows if x[0] == a]
        drawn = [x for x in mine if x[3]]
        silent = [x for x in drawn if x[4] < x[3]]
        bad += len(silent)
        print(f"  {a}: {len(mine)} waters closed to fishing, {len(drawn)} of them drawn ({sum(x[3] for x in drawn)} reaches); {len(silent)} "
              + ("DON'T SAY SO" if FAILS else "tracked, not shown yet"))
        for x in silent:
            print(f"    {'BROKEN' if FAILS else 'tracked'} {x[2][:110]} ({x[1]}): {x[3]} reaches, {x[4]} say so, best score {x[5]}")
        for x in mine:
            if not x[3]:
                print(f"    not drawn: {x[2][:110]}")
    print(f"closed_fishing: {len(rows)} waters, {bad} not said on the map" + ("" if FAILS else " (tracked, no failure until the switch FAILS is on)"))
    return bad if FAILS else 0


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1:]) else 0)
