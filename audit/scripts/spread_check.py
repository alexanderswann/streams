"""Measures how far species records may spread along a river (scripts/spread.py), on the agencies' survey sites.

Truth: the survey samples that list the trout they found and say when they found none (CT DEEP's electrofishing samples,
TWRA's surveys). A sample that found trout but not brown trout is a site where brown trout were looked for and not
found; one that found no trout, where none of them were.
For each fold (FOLDS), the fold's survey sites are held out; the species at each held-out site's reach are taken from
the other records (the other surveys, stocking, iNaturalist, GBIF), as the old rule spread them (the
creek of the same name within 5 km of a survey or stocking point, 1.5 km of a sighting) and as spread.py's rule does,
for a grid of its limits. Per species:
  claims       species the rule gives a held-out site
  false        of those, ones the held-out survey looked for and didn't find (1 - precision)
  found        species the held-out survey found
  covered      of those, ones the rule gave the site (recall)
    .venv/bin/python audit/scripts/spread_check.py <build root> <area> ...
Writes spread_check.csv in AUDIT_TABLES (one row per area, rule and species)."""
import os, re, sys, glob, itertools
import numpy as np, pandas as pd, geopandas as gpd
ROOT = sys.argv[1]
sys.path.insert(0, f"{ROOT}/scripts")
import troutspecies, spread
spread.FALL_M = float(os.environ.get("FALL_M", spread.FALL_M))
TABLES = os.environ.get("AUDIT_TABLES", ".")
FOLDS = 5
TROUT = ("brook", "brown", "rainbow")
SURVEY = re.compile(r"(?i)survey|sample")
GRID = dict(size_band=(2.0, 3.0, 5.0), temp_c=(1.0, 2.0, 3.0, 99.0), max_km=(10.0, 25.0), fall=(True, False))
if os.environ.get("SPREAD_GRID"):
    GRID = eval(os.environ["SPREAD_GRID"])


def load(a):
    out = f"{ROOT}/output/{a}"
    s = pd.concat([gpd.read_file(p) for p in sorted(glob.glob(f"{out}/*/streams_scored.gpkg"))], ignore_index=True)
    s = gpd.GeoDataFrame(s, crs=s.crs).to_crs(s.estimate_utm_crs())
    r = pd.read_csv(f"{out}/stream_reaches_ranked.csv", low_memory=False,
                    usecols=lambda c: c in ("sid", "area_full_km2", "water_aug", "in_lake")).drop_duplicates("sid")
    s = s.drop(columns=[c for c in ("in_lake",) if c in s]).merge(r, on="sid", how="left")
    ev = [gpd.read_file(f"{out}/context/{f}.gpkg") for f in ("trout_evidence", "salmon_evidence")
          if os.path.exists(f"{out}/context/{f}.gpkg")]
    ev = gpd.GeoDataFrame(pd.concat(ev, ignore_index=True), crs=ev[0].crs).to_crs(s.crs)
    ev = ev[~ev.lake.astype(bool)]
    ev["spp"] = [troutspecies.named(str(l)) & set(troutspecies.SPECIES) if t else set() for l, t in zip(ev.label, ev.trout)]
    # barriers: NHD's and OSM's dams (05_score.py's), and the falls the map measured
    dams = []
    for p in glob.glob(f"{ROOT}/data/raw/{a}/*/osm_dams.gpkg"):
        dams.append(gpd.read_file(p).to_crs(s.crs)[["geometry"]])
    falls = []
    for p in glob.glob(f"{out}/*/waterfall_candidates.gpkg"):
        w = gpd.read_file(p).to_crs(s.crs)
        falls.append(gpd.GeoDataFrame(dict(height_m=w.drop_m.astype(float)), geometry=w.geometry, crs=s.crs))
    dams = gpd.GeoDataFrame(pd.concat(dams, ignore_index=True), crs=s.crs) if dams else None
    falls = gpd.GeoDataFrame(pd.concat(falls, ignore_index=True), crs=s.crs) if falls else None
    return s, gpd.GeoDataFrame(ev, crs=s.crs), dams, falls


def old_rule(e, s, named):
    """The reaches the old rule gave a record (11_context.trout_attrs, simplified: same-named creek within 5 km of a
    survey or stocking point, else the nearest reach within 300 m; a sighting's reach within 150 m and its creek
    within 1.5 km)."""
    d = s.distance(e.geometry)
    j = d.idxmin()
    if e.kind in ("iNaturalist", "GBIF record"):
        if d[j] > 150:
            return []
        return list(s.sid[(d <= 1500) & (named == named[j])]) if named[j] else [s.sid[j]]
    k = spread._key(e.water) if isinstance(e.water, str) else ""
    sel = (d <= 5000) & (named == k) & (named != "")
    if sel.any():
        return list(s.sid[sel])
    if d[j] <= 300:
        return list(s.sid[(d <= 1500) & (named == named[j])]) if named[j] else [s.sid[j]]
    return []


def main(areas):
    rows = []
    for a in areas:
        s, ev, dams, falls = load(a)
        named = s["name"].fillna("").map(spread._key)
        up, down = spread.network(s)
        bar_f = spread.barriers(s, dams, falls)
        area = dict(zip(s.sid, s.area_full_km2))
        temp = dict(zip(s.sid, s.water_aug))
        lake = dict(zip(s.sid, s.in_lake.fillna(False).astype(bool)))
        length = dict(zip(s.sid, s.length))
        ev["anchor"] = spread.anchors(ev, s)
        truth = ev[ev.kind.str.contains(SURVEY) & ev.anchor.notna()].copy()
        truth["found"] = [set(x) & set(TROUT) for x in truth.spp]
        rng = np.random.default_rng(0)
        truth["fold"] = rng.integers(0, FOLDS, len(truth))
        print(f"{a}: {len(s):,} reaches, {len(ev):,} records ({ev.anchor.notna().sum():,} on a reach), "
              f"{len(truth):,} survey sites, barriers {pd.Series(bar_f).value_counts().to_dict()}")
        old_cache = {i: set(old_rule(e, s, named)) for i, e in zip(ev.index, ev.itertuples())}
        combos = [dict(zip(GRID, v)) for v in itertools.product(*GRID.values())]
        rules = [("old 5 km", None)] + [(f"band {c['size_band']:g} temp {c['temp_c']:g} km {c['max_km']:g} "
                                         f"falls {'stop' if c['fall'] else 'pass'}"
                                         + (f" up {c['up_band']:g}" if c.get("up_band") else ""), c) for c in combos]
        walks = {}
        for name, c in rules:
            stats = {sp: dict(claims=0, false=0, found=0, covered=0) for sp in TROUT}
            for f in range(FOLDS):
                held = truth[truth.fold == f]
                use = ev.drop(index=held.index)
                claim = defaultdict_set()
                for i, e in zip(use.index, use.itertuples()):
                    if not e.spp:
                        continue
                    if c is None:
                        reach = old_cache[i]
                    else:
                        if e.anchor is None or pd.isna(e.anchor):
                            continue
                        k = (e.anchor, c["size_band"], c["temp_c"], c["max_km"], c["fall"], c.get("up_band"))
                        if k not in walks:
                            walks[k] = set(spread.walk(e.anchor, up, down, area, temp, lake, length,
                                                       bar_f if c["fall"] else {k_: v for k_, v in bar_f.items() if v == "dam"},
                                                       size_band=c["size_band"], temp_c=c["temp_c"], max_km=c["max_km"],
                                                       up_band=c.get("up_band")))
                        reach = walks[k] | {e.anchor}
                    for sid in reach:
                        claim[sid] |= e.spp
                for h in held.itertuples():
                    got = claim.get(h.anchor, set()) & set(TROUT)
                    for sp in TROUT:
                        if sp in got:
                            stats[sp]["claims"] += 1
                            stats[sp]["false"] += sp not in h.found
                        if sp in h.found:
                            stats[sp]["found"] += 1
                            stats[sp]["covered"] += sp in got
            for sp, v in stats.items():
                rows.append(dict(map=a, rule=name, species=sp, **v))
    t = pd.DataFrame(rows)
    t["precision"] = (1 - t["false"] / t.claims.replace(0, np.nan)).round(3)
    t["recall"] = (t.covered / t.found.replace(0, np.nan)).round(3)
    t.to_csv(f"{TABLES}/spread_check.csv", index=False)
    return t


def defaultdict_set():
    from collections import defaultdict
    return defaultdict(set)


if __name__ == "__main__":
    t = main(sys.argv[2:])
    agg = t.groupby("rule")[["claims", "false", "found", "covered"]].sum()
    agg["precision"] = (1 - agg["false"] / agg.claims).round(3)
    agg["recall"] = (agg.covered / agg.found).round(3)
    pd.set_option("display.width", 200)
    print(agg.sort_values(["precision", "recall"], ascending=False).head(25).to_string())
    print(agg.loc[["old 5 km"]].to_string())
    per = t.groupby(["map", "species", "rule"])[["claims", "false", "found", "covered"]].sum()
    per["precision"] = (1 - per["false"] / per.claims.replace(0, np.nan)).round(2)
    per["recall"] = (per.covered / per.found.replace(0, np.nan)).round(2)
    print(per.to_string())
