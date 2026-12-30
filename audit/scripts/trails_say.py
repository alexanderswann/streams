"""Do the trails say the right thing of bikes? (scripts/bikerules.py's labels in the trail layer, scripts/02d_trails.py.) Each question is asked here in another way than
the rule was made, on the built layer:

  long trail   a way that lies on the Pacific Crest or the Appalachian Trail as OpenStreetMap's route has it (pct.gpkg, 02c_pct.py: by its place, whatever its name),
               or is named for one, and is called open or likely open to bikes; not a bike path, nor a road (a fire road's label is a rule of thumb)
  closed land  a way inside land closed to everybody (closedwaters.py) that is called open or likely open to bikes, or isn't marked closed though no agency keeps it
  winter       a ski or snowmobile trail called open
  itself       a card that contradicts itself: "Open to: hikers, bikes" with "No bikes", or "Open to: hikers" with "Open to bikes"
  no dates     a Forest Service record's months and e-bikes are not on the layer at all (the step ran without the network and without a copy of them)

Any of the first four fails the check, and with it the publish gate (run_all.sh). It also names the published rules (data/bike_rules.csv) read more than
DUE_DAYS ago, which is work to do, not a failure.

    .venv/bin/python audit/scripts/trails_say.py [area ...]      (AUDIT_BUILD_ROOT: common.py)
Writes trails_say.csv. Reads the built layers; asks no server."""
import datetime as dt, os, re, sys
import geopandas as gpd, numpy as np, pandas as pd, shapely
from common import BROOT, NAMES, SCR, TABLES, epsg
sys.path.insert(0, SCR)
import bikerules as B, closedwaters as C

ON_M, ON_SHARE, LEAST_M, DUE_DAYS = 12.0, 0.9, 60.0, 365
OPEN = ["yes", "likely"]
NAMED = re.compile(r"^(?:PCT|ANST)\b|\bPacific Crest (?:National Scenic )?Trail\b|\bAppalachian (?:National Scenic )?Trail\b", re.I)
COLS = ["map", "kind", "name", "mi", "bike", "why", "osm_id"]


def on_line(lines, trail):
    """The share of each line (points 25 m apart) within ON_M of the trail's own line."""
    zone = trail.buffer(ON_M)
    return shapely.length(shapely.intersection(lines, zone)) / np.maximum(shapely.length(lines), 1e-9)


def findings(t, long_=None, areas=()):
    """[(kind, row of t)] of one map's trail layer t (projected); long_: the long trails' own line, or None; areas: closedwaters.areas()."""
    out = []
    opened, path = t.bike.isin(OPEN), t.highway.eq("cycleway") | t.kind.eq("fire road")
    if long_ is not None:
        c = t[opened & ~path & (t.length >= LEAST_M) & t.intersects(long_.buffer(ON_M))]
        out += [("long trail", i) for i, s in zip(c.index, on_line(c.geometry.values, long_) if len(c) else ()) if s >= ON_SHARE]
    n = t["name"].fillna("")
    out += [("long trail", i) for i in t.index[opened & ~path & n.map(lambda x: bool(NAMED.search(x)) and not re.search(B.BESIDE, x))]]
    row = C.inside(t.geometry.values, areas)
    inside = pd.Series([r is not None for r in row], index=t.index)
    keeps = t.official.notna() if "official" in t else pd.Series(False, index=t.index)
    out += [("closed land", i) for i in t.index[inside & (opened | ~t.closed.fillna(False).astype(bool) & ~keeps)]]
    if "winter" in t:
        out += [("winter", i) for i in t.index[t.winter.notna() & opened]]
    u = t.uses.fillna("")
    out += [("itself", i) for i in t.index[u.ne("") & (u.str.contains("bikes") & t.bike.isin(["no", "unlikely"]) | ~u.str.contains("bikes") & t.bike.eq("yes"))]]
    seen = set()
    return [(k, t.loc[i]) for k, i in out if not (i in seen or seen.add(i))]


def one(area):
    raw, crs = f"{BROOT}/data/raw/{area}/_shared", epsg(area)
    if not os.path.exists(f"{raw}/trails.gpkg"):
        print(f"  {area}: no trail layer here, not checked")
        return []
    t = gpd.read_file(f"{raw}/trails.gpkg").to_crs(crs)
    old = "bike_odds" not in t
    if "undrawn" in t:
        t = t[~t.undrawn.fillna(False).astype(bool)].reset_index(drop=True)
    p = gpd.read_file(f"{raw}/pct.gpkg").to_crs(crs) if os.path.exists(f"{raw}/pct.gpkg") else None
    if p is not None:
        p = p[p.section.fillna("").str.contains(r"\bPCT\b|Appalachian Trail")]
    got = findings(t, shapely.union_all(p.geometry.values) if p is not None and len(p) else None, C.areas(crs, f"{raw}/netcache"))
    mi = t.length / 1609.344
    print(f"  {area}: {len(t):,} ways, bikes: " + ", ".join(f"{k} {mi[t.bike.eq(k)].sum():,.0f} mi" for k in ("yes", "likely", "unlikely", "no", "unknown")) +
          (f"; {int(t.bike_when.notna().sum()):,} with their months" if not old else "; made before the rules of 2026-12-30") + f"; {len(got)} that say the wrong thing")
    if not old and t.official.fillna("").str.contains("Forest Service").sum() > 200 and not (t.bike_when.notna() | t.ebike.notna()).any():
        print(f"  {area}: NOTE no months and no e-bike words on any forest trail: the step had no copy of them")
    return [(area, k, r["name"], round(r.geometry.length / 1609.344, 2), r.bike, r.bike_why, r.osm_id) for k, r in got]


def due(rows, today=None):
    today = today or dt.date.today()
    return [r for r in rows if (today - dt.date.fromisoformat(r["read"])).days > DUE_DAYS]


if __name__ == "__main__":
    for r in due(B.table()):
        print(f"  DUE to be read again: {r['source']} (read {r['read']}) {r['url']}")
    d = pd.DataFrame([x for a in sys.argv[1:] or list(NAMES) for x in one(a)], columns=COLS)
    d.to_csv(f"{TABLES}/trails_say.csv", index=False)
    if len(d):
        g = d.groupby(["map", "kind", d["name"].fillna("(no name)"), "bike", "why"]).mi.agg(["size", "sum"]).reset_index().sort_values("sum", ascending=False)
        print(g.head(60).to_string(index=False, max_colwidth=60))
        print(f"\nFAILED: {len(d)} ways, {d.mi.sum():.1f} mi (trails_say.csv)")
        sys.exit(1)
    print("every trail says of bikes what its own rule allows")
