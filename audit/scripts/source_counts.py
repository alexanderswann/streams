"""No agency's records are lost between two builds without anybody noticing (2026-12-30): how many of each source's records a build holds, per map, state
and layer, against the live build's (data/source_counts_live.csv). A download that failed, a source renamed, a filter too strict: each has taken an
agency off a map before, and the map looked fine.

  counted     what the drawn map shows: access sites and lots (src), closures (source), waterfalls (src), miles of trail with an agency's record (of); and
              the tables of the same build: road_closures.csv and context/ (stocking events, lists and plans, stocked waters, designated trout
              waters, fish surveys). A place with several sources counts for each. Only official sources: not OpenStreetMap's mappers nor sightings
  FAILS       a source with none left that had records; one that lost more than 10 % and more than 5 records
  explained   a line in data/source_counts_known.csv with its reason and its day: map (or *), layer, state (or *), source, least (the count it
              explains: with fewer than that it fails again), why, date. No reason or no day: the line counts for nothing
  gained      printed, never a failure

    .venv/bin/python audit/scripts/source_counts.py [area ...]                the build in SITE_DIR and TABLES_DIR against the live one
    .venv/bin/python audit/scripts/source_counts.py --counts DIR [area ...]   a builder's own counts (DIR/<map>.csv: map, layer, source, rows; no states)
    .venv/bin/python audit/scripts/source_counts.py --save [area ...]         this build is the live one now: write its counts (after a publish)
Writes source_counts.csv: map, layer, state, source, live, now, what."""
import collections, csv, functools, os, re, sys
import numpy as np, pandas as pd, pyogrio, shapely
from common import BROOT, NAMES, ROOT, TABLES
from drawnmap import Map

LIVE, KNOWN = f"{ROOT}/data/source_counts_live.csv", f"{ROOT}/data/source_counts_known.csv"
SHARE, LEAST = 0.10, 5
STATES = f"{BROOT}/data/raw/_national/tl_2024_us_state.zip"
DRAWN = {"access sites": ("parking", "src", ", "), "closures drawn": ("closures", "source", None), "waterfalls": ("falls", "src", " · "), "trail miles": ("trails", "of", None)}
TABLE = {"stock_events": ("stock_events.csv", "source"), "stock_list": ("stock_list.gpkg", "source"), "stock_plans": ("stock_plans.csv", "source"),
         "stocked_waters": ("stocked_waters.gpkg", "prog"), "wild_trout_waters": ("wild_trout_waters.gpkg", "Designation"), "trout_evidence": ("trout_evidence.gpkg", "kind")}
NOT_OFFICIAL = re.compile(r"(?i)^(?:|nan|none|osm|openstreetmap|inaturalist|gbif|wikidata|stocked waters read)$")      # (the last: our own copy of stocked_waters)
COLS = ["map", "layer", "state", "source", "rows"]


def named(source, sep=None):
    """The sources of one record, by the name they keep: without the day of a kept copy ("Cherokee NF (USFS) (as of Dec 17)")."""
    parts = str(source if source == source and source is not None else "").split(sep) if sep else [str(source if source == source and source is not None else "")]
    return [s for s in dict.fromkeys(re.sub(r"\s*\(as of [^)]*\)$", "", x.strip()) for x in parts) if not NOT_OFFICIAL.match(s)]


@functools.lru_cache(None)
def outlines():
    if not os.path.exists(STATES):
        return None
    d = pyogrio.read_dataframe(STATES, columns=["STUSPS"])
    return shapely.STRtree(d.geometry.values), d.STUSPS.values


def states(geoms):
    """The state each shape's middle lies in; "" where it is in none, or the outlines aren't here."""
    out = np.full(len(geoms), "", dtype=object)
    if len(geoms) and outlines():
        tree, names = outlines()
        i, k = tree.query(shapely.point_on_surface(geoms), predicate="intersects")
        out[i] = names[k]
    return out


def count(area):
    """{(layer, state, source): rows} of the build at hand; and the layers it has no file for."""
    m, n, none = Map(area), collections.Counter(), []
    if not m.there:
        return None, []
    for layer, (key, field, sep) in DRAWN.items():
        feats = [(p, g) for p, g in m.layer(key) if named(p.get(field), sep)]
        geoms = np.array([shapely.geometry.shape(g) for _, g in feats], dtype=object)
        for (p, _), g, st in zip(feats, geoms, states(geoms)):
            w = 1
            if key == "trails":
                x, y = shapely.get_coordinates(g).T
                w = float(np.hypot(np.diff(x) * 111.32 * np.cos(np.radians(y[0])), np.diff(y) * 110.9).sum() / 1.609344)
            for s in named(p[field], sep):
                n[layer, st, s] += w
    for layer, (f, field) in {"road_closures": ("../road_closures.csv", "source"), **TABLE}.items():
        p = f"{m.where}/context/{f}" if m.where else ""
        if not os.path.exists(p):
            none.append(layer)
            continue
        if p.endswith(".csv"):
            d = pd.read_csv(p, low_memory=False)
            st = d.state.fillna("").values if "state" in d else [""] * len(d)
        else:
            d = pyogrio.read_dataframe(p)
            st = d.state.fillna("").values if "state" in d else states(d.geometry.to_crs(4326).values)
        for s0, x in zip(d[field], st):
            for s in named(s0):
                n[layer, x, s] += 1
    return {k: round(v) for k, v in n.items()}, none


def builders(folder, area):
    """A builder's own counts, which know no states."""
    p = f"{folder}/{area}.csv"
    if not os.path.exists(p):
        return None
    n = collections.Counter()
    for r in csv.DictReader(open(p, encoding="utf-8")):
        if r["layer"] in TABLE or r["layer"] == "road_closures":
            for s in named(r["source"]):
                n[r["layer"], "", s] += int(r["rows"])
    return n


def live(area, path=None):
    with open(path or LIVE, encoding="utf-8") as f:
        return {(r["layer"], r["state"], r["source"]): int(r["rows"]) for r in csv.DictReader(f) if r["map"] == area}


def known(path=None):
    p = path or KNOWN
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    ok = [r for r in rows if len((r["why"] or "").split()) >= 4 and re.fullmatch(r"\d{4}-\d\d-\d\d", r["date"] or "") and re.fullmatch(r"\d+", r["least"] or "")]
    for r in rows:
        if r not in ok:
            print(f"  NOT COUNTED: the line for {r['map']} {r['layer']} {r['source']} in {os.path.basename(p)} has no reason, no day or no least number")
    return ok


def explained(area, layer, state, source, now, rows):
    return next((r["why"] for r in rows if r["map"] in ("*", area) and r["layer"] in ("*", layer) and r["state"] in ("*", state) and r["source"] == source and now >= int(r["least"])), None)


def compare(area, old, new, rows, skip=()):
    """[(layer, state, source, live, now, what)]; what: LOST, FEWER, or "explained: ..." """
    out = []
    if not any(st for _, st, _ in new):                      # (a builder's counts: all states together)
        both = collections.Counter()
        for (l, _, s), v in old.items():
            both[l, "", s] += v
        old = both
    for (l, st, s), was in sorted(old.items()):
        now = new.get((l, st, s), 0)
        if l in skip or not was or not (now == 0 or was - now > LEAST and now < (1 - SHARE) * was):
            continue
        why = explained(area, l, st, s, now, rows)
        out.append((l, st, s, was, now, f"explained: {why}" if why else "LOST" if now == 0 else "FEWER"))
    return out


def save(areas):
    keep = [] if not os.path.exists(LIVE) else [r for r in csv.DictReader(open(LIVE, encoding="utf-8")) if r["map"] not in areas]
    for a in areas:
        n, none = count(a)
        if n is None:
            print(f"  {a}: no map here, its counts stay")
            continue
        keep += [dict(zip(COLS, (a, *k, v))) for k, v in n.items() if v]
        print(f"  {a}: {len(n)} counts" + (f"; no file for {', '.join(none)}" if none else ""))
    keep.sort(key=lambda r: tuple(str(r[c]) for c in COLS[:4]))
    with open(LIVE + ".tmp", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(keep)
    os.replace(LIVE + ".tmp", LIVE)


def main(args):
    counts = args[args.index("--counts") + 1] if "--counts" in args else None
    areas = [a for a in args if not a.startswith("--") and a != counts] or list(NAMES)
    if "--save" in args:
        return save(areas) or 0
    rows, out, bad = known(), [], 0
    for a in areas:
        new, none = (builders(counts, a), []) if counts else count(a)
        if new is None:
            continue
        old = live(a)
        if counts:
            old = {k: v for k, v in old.items() if k[0] in TABLE or k[0] == "road_closures"}
        if not old:
            print(f"  {a}: no counts of a live build to compare with (source_counts.py --save {a}, once it is live)")
            continue
        got = compare(a, old, new, rows, none)
        lost = [x for x in got if not x[5].startswith("explained")]
        bad += len(lost)
        for l in none:
            if any(k[0] == l for k in old):
                bad += 1
                print(f"  {a}: BROKEN no table {l} in this build, and the live one has it")
        have = {(l, s) for l, _, s in old}
        gained = collections.Counter()
        for (l, _, s), v in new.items():
            if (l, s) not in have and v > LEAST:
                gained[f"{s} ({l})"] += v
        print(f"  {a}: {len(old)} counts, {len(lost)} lost or fewer, {len(got) - len(lost)} explained" + (f"; new: {', '.join(f'{s[:70]} {v:,}' for s, v in gained.most_common(6))}" if gained else ""))
        for l, st, s, was, now, what in got:
            print(f"    {'' if what.startswith('explained') else 'BROKEN '}{l}{' ' + st if st else ''}: {s[:90]} {was:,} -> {now:,} {what}")
            out.append([a, l, st, s, was, now, what])
    with open(f"{TABLES}/source_counts.csv", "w", newline="") as f:
        csv.writer(f).writerows([["map", "layer", "state", "source", "live", "now", "what"], *out])
    print(f"source_counts: {bad} sources lost or fewer without a reason" if bad else "source_counts: no source lost without a reason")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
