"""Stocking recall: does each map mark as stocked the streams the agencies' full stocking lists name, and show the
species stocked there? (2026-12-02: Otter Creek, stocked in five stretches with browns and rainbows, showed only brook
trout, and six stocked creeks on the central VT map weren't marked stocked at all; the user found it, no check did.)

The reference is each state's full stocking list as 11_context.py writes it (context/stock_list.gpkg, from
troutdata.stock_lists(): one row per listed stretch, placed on its water's NHD lines inside its towns where it could
be). For every listed stretch of a stream:
  named on the map   a drawn reach of the same name lies within NEAR_M of the placed stretch (a stretch the list's
                     towns or county don't place on this map is counted apart, as not placed: off the map, mostly)
  marked             one of those reaches is marked stocked (stock_note, the stocked score's)
  species            the species the list stocks there, against the species those reaches show (spp_found, the popup's
                     and the filter's)
  dated              for an agency's per-water stocking report (a source "(per water ...)": Wyoming's, Virginia's
                     daily schedule, ... 2026-12-03), the marked reaches' stocked note names the report's latest year:
                     its dates reached the map, not only another list's mark. An older stocking's card says "stocked until 2024, on no
                     list since" instead of a note: that is its date too (Cabin Creek, Sublette County, 2026-12-30)
Lake and reservoir reaches are left out (the stocked score is for streams). Misses are listed with the miles of the
stream's reaches (imperial). A report's water that could
not be told apart or found in its place (stock_list's why, but for those outside the map: two creeks of the name in its county,
2026-12-28) is counted (not_told) and named apart: it is no miss of the map's, but a stocking no reach shows. The check
fails where a map's misses pass
MAX_MISS of its listed stretches named on it, for marking or for species.

    .venv/bin/python audit/scripts/stocking_recall.py [area ...]      (TABLES_DIR / BROOT's output/: the build's tables)
Writes stocking_recall.md and stocking_recall_misses.csv in AUDIT_TABLES. Exit 1 on a failure."""
import os, re, sys, glob, json
import numpy as np, pandas as pd, geopandas as gpd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import NAMES, BROOT, TABLES, ROOT
sys.path.insert(0, f"{ROOT}/scripts")
import troutspecies

# A state's per-water stocking report that no build reads, and why (2026-12-03): the recall rows say so, so that a
# missing dated row reads as a choice or a block, not a miss
PER_WATER_NOTE = {
    "DE": "DNREC's per-water stocking schedule (a PDF) left out by the user's choice (\"Skip Delaware\", 2026-12-03)",
    "RI": "RIDEM's stocking pages refuse automated reading: its rivers layer's stocked flag only",
    "MA": "mass.gov refuses automated reading: the stocking map's own table read (this season only)",
    "TN": "tn.gov's dated stocking tables refuse automated reading: TWRA's stocking layer (sites, NumStocked) read",
}
NEAR_M = 200
MAX_MISS = 0.05
MI = 1609.344
key = lambda n: re.sub(r"[^a-z ]", "", re.sub(r"\s*\(.*?\)", "", str(n)).lower()).strip()


def tables(a):
    for d in (os.environ.get("TABLES_DIR"), f"{BROOT}/output"):
        if d and os.path.exists(f"{d}/{a}/stream_reaches_ranked.csv"):
            return f"{d}/{a}"
    return None


def species(text):
    """The species a list's words or codes name ("BKT, BNT", "brown trout")."""
    return set(troutspecies.named(str(text) or ""))


def shown(text):
    """The species a reach's spp_found shows ("brook 2021, brown 2024, cutthroat, snc": species keys, a year each)."""
    return {w for w in re.findall(r"[a-z]+", str(text)) if w in troutspecies.SPECIES}


def md(df):
    """A markdown table (no tabulate in the project's venv)."""
    if not len(df):
        return "(none)"
    cols = list(df.columns)
    out = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(out)


rows, misses, left = [], [], []
areas = sys.argv[1:] or list(NAMES)
for a in areas:
    t = tables(a)
    lst_p = f"{t}/context/stock_list.gpkg" if t else None
    ms_p = f"{t}/context/missing_sources.json" if t else None
    if ms_p and os.path.exists(ms_p):
        for m_ in json.load(open(ms_p)):        # a source this build could not read (troutdata.missing_sources)
            rows.append(dict(map=a, state=m_.get("state") or "-", source=m_["source"],
                             note="NOT RUN: source not read, no earlier copy: " + m_["reason"]))
            print(f"NOT RUN: {a} {m_.get('state') or ''} {m_['source']}: {m_['reason']}")
    if not t or not os.path.exists(lst_p):
        rows.append(dict(map=a, state="-", note="no stock_list.gpkg (built before 2026-12-02, or no full list read)"))
        continue
    lst = gpd.read_file(lst_p)
    if not len(lst):
        rows.append(dict(map=a, state="-", note="no full stocking list read for this map's states"))
        continue
    r = pd.read_csv(f"{t}/stream_reaches_ranked.csv", low_memory=False,
                    usecols=lambda c: c in ("sid", "name", "in_lake", "water_class")).drop_duplicates("sid")
    # lake and reservoir reaches are left out: the stocked score is for streams (troutdata.py), so a schedule water's
    # points that fall on Blue River Reservoir aren't a miss (2026-12-03)
    lk = r["in_lake"].fillna(False).astype(bool) if "in_lake" in r else pd.Series(False, index=r.index)
    if "water_class" in r:
        lk |= r["water_class"].astype(str).eq("reservoir")
    r = r[~lk.to_numpy()]
    cs = pd.concat([pd.read_csv(p_, low_memory=False, usecols=lambda c: c in ("sid", "stock_note", "spp_found", "stock_until"))
                    for p_ in glob.glob(f"{t}/*/context_streams.csv")], ignore_index=True).drop_duplicates("sid")
    r = r.merge(cs, on="sid", how="left")
    for c_ in ("stock_note", "spp_found", "stock_until"):
        if c_ not in r:
            r[c_] = np.nan
    d = gpd.read_file(f"{t}/streams_drawn.gpkg")
    crs = d.estimate_utm_crs()
    d = d.to_crs(crs).merge(r, on="sid", how="inner")
    d["k"] = d["name"].map(key)
    d["mi"] = d.length / MI
    lst = lst.to_crs(crs)
    lst["k"] = lst.water.map(key)
    named_anywhere = set(d.k[d["name"].notna()])
    why = lst["why"].fillna("") if "why" in lst else pd.Series("", index=lst.index)
    lst["left"] = [w_ if w_ and w_ not in ("outside the map", "no creek of that name in the part of its place on this map") and (g_ is None or g_.is_empty) else "" for w_, g_ in zip(why, lst.geometry)]
    left += [dict(map=a, state=x.state, source=x.source, water=x.water, where=x.where, why=x.left, name_on_map=x.k in named_anywhere)
             for x in lst[lst.left.ne("")].itertuples()]
    for (st, src), g in lst.groupby(["state", "source"]):
        n_list = n_named = n_marked = n_sp = n_sp_ok = n_unplaced = n_dated = 0
        per_water = "(per water" in src          # an agency's per-water stocking report: its stockings' dates
        for x in g.itertuples():
            n_list += 1
            same = d[d.k == x.k]
            if x.geometry is None or x.geometry.is_empty:
                n_unplaced += 1         # its place (towns, county) not found on this map: off the map, or a name to fix
                continue
            on, placed = same[same.distance(x.geometry) <= NEAR_M], True
            if not len(on):
                continue
            n_named += 1
            # (an earlier year's list, whose water no newer one has: the card says "stocked until" that year)
            marked = on.stock_note.notna().any() or on.stock_until.notna().any()
            n_marked += marked
            # a per-water report's stretch: its marked reaches name the report's latest year (its dates are on the map)
            # (that year or a later one: a stretch last listed in 2025 whose water the map shows stocked in 2026 has
            # the report's newer dates, Greenbrier River's 2025 Gold Rush sections, 2026-12-18)
            yrs = [int(y_) for v_ in on.stock_note.dropna().astype(str) for y_ in re.findall(r"\b(20\d\d)\b", v_)]
            yrs += [int(y_) for y_ in pd.to_numeric(on.stock_until, errors="coerce").dropna()]
            dated = bool(marked and per_water and any(y_ >= int(x.year) for y_ in yrs))
            n_dated += dated
            want = species(x.species)
            have = set().union(*[shown(v) for v in on.spp_found.dropna()]) if on.spp_found.notna().any() else set()
            lack = want - have
            if want:
                n_sp += 1
                n_sp_ok += not lack
            undated = bool(marked and per_water and not dated)   # listed too, so a dates failure names its stretches
            if not marked or lack or undated:
                misses.append(dict(map=a, state=st, source=src, water=x.water, where=x.where, listed=x.species,
                                   shown=", ".join(troutspecies.ordered(have)) if have else "",
                                   marked=bool(marked), species_missing=", ".join(sorted(lack)), placed=placed,
                                   mi=round(on.mi.sum(), 1), undated=undated,
                                   stock_note=" | ".join(sorted(set(on.stock_note.dropna().astype(str))))[:300] if undated else "",
                                   stock_until=", ".join(sorted({f"{y_:.0f}" for y_ in pd.to_numeric(on.stock_until, errors="coerce").dropna()})) if undated else ""))
        rows.append(dict(map=a, state=st, source=src, year=int(g.year.max()) if g.year.notna().any() else "", listed=n_list,
                         not_placed=n_unplaced, not_told=int(g.left.ne("").sum()), named_on_map=n_named, marked=n_marked,
                         marked_pct=round(100 * n_marked / n_named, 1) if n_named else np.nan,
                         species_checked=n_sp, species_ok=n_sp_ok,
                         species_pct=round(100 * n_sp_ok / n_sp, 1) if n_sp else np.nan,
                         note=PER_WATER_NOTE.get(st, ""),
                         dated=n_dated if per_water else np.nan,
                         dated_pct=round(100 * n_dated / n_marked, 1) if per_water and n_marked else np.nan))
t_ = pd.DataFrame(rows)
m_ = pd.DataFrame(misses)
os.makedirs(TABLES, exist_ok=True)
m_.to_csv(f"{TABLES}/stocking_recall_misses.csv", index=False)
fail = []
for x in t_.itertuples():
    if getattr(x, "named_on_map", 0) and isinstance(x.named_on_map, (int, np.integer)) and x.named_on_map > 0:
        if (x.named_on_map - x.marked) > MAX_MISS * x.named_on_map:
            fail.append(f"{x.map} {x.state} ({x.source}): {x.named_on_map - x.marked} of {x.named_on_map} listed stretches named on the map not marked stocked")
        if "(per water" in x.source and x.marked and (x.marked - x.dated) > MAX_MISS * x.marked:
            fail.append(f"{x.map} {x.state} ({x.source}): {x.marked - x.dated} of {x.marked} marked stretches don't show the report's dates")
        if x.species_checked and (x.species_checked - x.species_ok) > MAX_MISS * x.species_checked:
            fail.append(f"{x.map} {x.state} ({x.source}): species missing on {x.species_checked - x.species_ok} of {x.species_checked} stretches")
with open(f"{TABLES}/stocking_recall.md", "w") as f:
    f.write("# Stocking recall\n\n" + md(t_) + "\n\n")
    if len(m_):
        f.write("## Misses (miles of the stream's reaches near the stretch)\n\n" + md(m_) + "\n")
    if left:
        f.write("\n## Listed waters no line was found for in their place\n\n" + md(pd.DataFrame(left)) + "\n")
pd.set_option("display.width", 250)
print(t_.to_string(index=False))
if len(m_):
    print(f"\n{len(m_)} misses ({m_.mi.sum():.0f} mi); first ones:")
    print(m_.head(15).to_string(index=False))
if left:
    print(f"\n{len(left)} listed waters no line was found for in their place (not outside the map):")
    print(pd.DataFrame(left).to_string(index=False))
print("\nFAIL:\n  " + "\n  ".join(fail) if fail else "\nPASS")
sys.exit(1 if fail else 0)
