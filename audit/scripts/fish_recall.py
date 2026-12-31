"""Fish species recall: does the map show, on each surveyed reach, every species the agency's sample found there? (The
user, 2026-12-02: "we MUST have all of the most updated a accurate data"; Otter Creek's browns, pike and bass, which the
public records hold and the map didn't show.)

Only the species the maps show count (fishspecies.shown: the salmonids, 2026-12-03); the others are stored, not drawn.
The reference is every survey sample the sources list, as 11_context.py writes them (context/fish_evidence.gpkg, from
troutdata.fish() and CDFW's surveys: one row per sample, its species). For each sample, the drawn reach it lies on
(the nearest within NEAR_M; at a junction, where another reach lies within TIE_M more, the one named as the sample's
water), and for each species the sample names:
  here      the reach shows it as recorded here: a trout species in its "sp" (capital), another fish in its "fh"
  shown     ... or reported nearby ("spn", "fn") or designated: the popup names it in some tier
Samples past the map's edge (on_map) are not the map's and are left out, with their count printed. Samples farther than NEAR_M from every drawn reach (a pond, a ditch the map doesn't draw) are counted apart as not
placed. Per map and source: samples, placed, species-sample pairs, here %, shown %. The check fails where a map's
pairs shown fall below MIN_SHOWN of its placed pairs.

    .venv/bin/python audit/scripts/fish_recall.py [area ...]
      MAP_DIR    folder of <area>/map3d_data.js to check (default: BROOT's output/; the published site's docs/ folder
                 for the "before" numbers)
      REF_DIR    folder of <area>/context/fish_evidence.gpkg (default: BROOT's output/)
Writes fish_recall.md and fish_recall_misses.csv in AUDIT_TABLES. Exit 1 on a failure."""
import os, re, sys
import numpy as np, pandas as pd, geopandas as gpd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if sys.argv[1:]:        # (a new area's entry joins common.AREAS only where a run names it)
    os.environ["AUDIT_AREAS"] = " ".join([os.environ.get("AUDIT_AREAS", "")] + sys.argv[1:]).strip()
from common import AREAS, NAMES, BROOT, TABLES, ROOT, load_map
sys.path.insert(0, f"{ROOT}/scripts")
import troutspecies, fishspecies, spread
import shapely
from shapely.geometry import shape

NEAR_M = 300
COARSE_M = 1200     # a coarse record (a point rounded to 0.01 degree: USGS NAS's, MARIS's) speaks for the water within this (spread.ANCHOR_M)
LAKE_M = 100        # a sample this near a drawn lake is the lake's (11_context.py: sightings within 100 m of an NHD lake are the lake's)
TIE_M = 20
MIN_SHOWN = 0.95
STATE = {"CT DEEP": "CT", "TWRA": "TN", "CDFW": "CA", "NC DEQ": "NC", "GA EPD": "GA", "NJDEP": "NJ", "Idaho DEQ": "ID",
         "TDEC": "TN", "VAFWIS observation": "VA", "VT Fish & Wildlife": "VT", "NY DEC": "NY",
         "UW stream species record": "WY", "Fishes of Vermont": "VT", "EPA NRSA": "federal", "USGS NAWQA": "federal",
         "EPA EMAP": "federal", "EPA REMAP": "federal", "National Park Service": "federal",
         "ODFW habitat distribution": "OR", "WDFW habitat distribution": "WA"}


def md(df):
    if not len(df):
        return "(none)"
    cols = list(df.columns)
    out = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(out)


def nerka(sp):
    """Sockeye and kokanee are one species (Oncorhynchus nerka): the map draws the lake form or the sea-run form by the water,
    a sighting's name by the observer's words, so either name is shown by either."""
    return sp | ({"kokanee", "sockeye"} if sp & {"kokanee", "sockeye"} else set())


def reach_species(p, lbl):
    """(here, shown): the species a drawn reach's record shows recorded here, and in any tier."""
    code = {c: k for k, c in troutspecies.CODE.items()}
    sp = p.get("sp") or ""
    here = {code[c] for c in sp if c.isupper() and c in code}
    shown = here | {code[c.upper()] for c in sp if c.islower() and c.upper() in code}
    shown |= {code.get(t.split(":")[0]) for t in str(p.get("spn") or "").split(",") if t} - {None}
    names = [f[0] for f in (lbl.get("fish") or [])]
    fh = {names[int(t.split(":")[0])] for t in str(p.get("fh") or "").split(",") if t and int(t.split(":")[0]) < len(names)}
    fn = {names[int(t.split(":")[0])] for t in str(p.get("fn") or "").split(",") if t and int(t.split(":")[0]) < len(names)}
    return nerka(here | fh), nerka(shown | fh | fn)


def words(n):
    """A water's own words ("N Toe River" and "North Toe River" alike)."""
    short = {"n": "north", "s": "south", "e": "east", "w": "west", "m": "middle"}
    w = re.sub(r"[^a-z ]", " ", "" if pd.isna(n) else str(n).lower().replace("'", "")).split()
    return " ".join(sorted(short.get(x, x) for x in w if x not in ("creek", "river", "branch", "br", "brook", "run", "stream")))


def named_reach(e, g):
    """The drawn reach of the water a record names nearest it within spread.NAMED_M (the map's anchor for a survey or
    stocking site off the drawn lines: spread.anchors), or None; never for iNaturalist or a coarse record."""
    import difflib
    if e.kind.startswith("iNaturalist") or e.kind in {*spread.NEAR_ONLY, spread.SQUARE} or "n" not in g:
        return None
    w = words(e.water) if isinstance(e.water, str) else ""
    if not w:
        return None
    ks = g.sindex.query(e.geometry, predicate="dwithin", distance=spread.NAMED_M)
    ks = [k for k in ks if (n_ := words(g["n"].iat[k])) and difflib.SequenceMatcher(None, w, n_).ratio() >= 0.85]
    return min(ks, key=lambda k: g.geometry.iat[k].distance(e.geometry)) if ks else None


def on_reach(ev, g):
    """Per sample, the row of g it lies on: the nearest within NEAR_M, the same-named one among those within TIE_M more."""
    import difflib
    i_, k_ = g.sindex.query(ev.geometry.values, predicate="dwithin", distance=NEAR_M)
    d = ev.geometry.values[i_].distance(g.geometry.values[k_])
    c = pd.DataFrame(dict(i=i_, k=k_, d=d))
    c = c[c.d <= c.groupby("i").d.transform("min") + TIE_M]
    water = ev.water.map(words).to_numpy() if "water" in ev else np.full(len(ev), "")
    name = g["n"].map(words).to_numpy() if "n" in g else np.full(len(g), "")
    c["other"] = [not (water[i] and name[k] and difflib.SequenceMatcher(None, water[i], name[k]).ratio() >= 0.85)
                  for i, k in zip(c.i, c.k)]
    # (a sample within TIE_M of two reaches lies on either: the map's anchor is the nearer or the same-named, so they speak for it together)
    ties = {ev.index[i]: list(v) for i, v in c.groupby("i").k}
    c = c.sort_values(["i", "other", "d", "k"]).drop_duplicates("i")
    return pd.Series(c.k.values, index=ev.index[c.i.values]), ties


def drawn_lakes(a, mdir, crs):
    """The area's drawn lakes (map3d_layers.js: their polygons and "sp", the species letters) as a GeoDataFrame in crs."""
    import json
    p = f"{mdir}/{a}/map3d_layers.js"
    if not os.path.exists(p):
        return None
    t = open(p, encoding="utf-8").read()
    d, _ = json.JSONDecoder().raw_decode(t[t.index('{"'):])
    f = (d.get("lakes") or {}).get("features", [])
    if not f:
        return None
    return gpd.GeoDataFrame([x["properties"] for x in f], geometry=[shape(x["geometry"]) for x in f], crs=4326).to_crs(crs)


def lake_species(p, lakes):
    """(here, shown): the species the drawn lakes within LAKE_M of a point name: dated by a record (capital) / any."""
    code = {c: k for k, c in troutspecies.CODE.items()}
    here = shown = set()
    if lakes is None:
        return here, shown
    for sp in lakes.sp[lakes.distance(p) <= LAKE_M].dropna():
        here = here | {code[c] for c in sp if c.isupper() and c in code}
        shown = shown | {code[c.upper()] for c in sp if c.upper() in code}
    return nerka(here), nerka(shown)


def trout_key(n):
    """A sample's trout-family species as troutspecies' key ("brown trout" -> "brown"), else None."""
    k = troutspecies.named(n) & set(troutspecies.SPECIES)
    return next(iter(k)) if len(k) == 1 else None


def on_map(a, ev):
    """Whether each sample lies on the map: inside the area's own outline (config `outline`) and the states it stops at
    (clip_state), as 06_map.py cuts every context layer (areaclip.cut). A sample past the edge is no record of this map
    (kenai 2026-12-28: a museum's rainbow trout 78 m outside the outline counted as a miss). All True for an area that is
    just its boxes."""
    keep = np.ones(len(ev), bool)
    c = AREAS.get(a) or {}
    o = c.get("outline")
    if isinstance(o, str):
        f = next((x for x in (o, f"{BROOT}/{o}", f"{ROOT}/{o}") if os.path.exists(x)), None)
        if f is None:
            raise SystemExit(f"fish_recall: {a}'s outline {o} isn't there")
        keep &= ev.geometry.intersects(gpd.read_file(f).to_crs(ev.crs).geometry.union_all()).to_numpy()
    st = c.get("clip_state")
    if st:
        f = next((x for x in (f"{r}/data/raw/_national/tl_2024_us_state.zip" for r in (BROOT, ROOT)) if os.path.exists(x)), None)
        if f is None:
            raise SystemExit(f"fish_recall: no state outlines (tl_2024_us_state.zip) for {a}")
        q = gpd.read_file(f"zip://{f}")
        q = q[q.STUSPS.isin([st] if isinstance(st, str) else list(st))]
        keep &= ev.geometry.intersects(q.to_crs(ev.crs).geometry.union_all()).to_numpy()
    return keep


rows, misses, unplaced = [], [], []
mdir = os.environ.get("MAP_DIR") or f"{BROOT}/output"
rdir = os.environ.get("REF_DIR") or f"{BROOT}/output"
for a in sys.argv[1:] or list(NAMES):
    ref = f"{rdir}/{a}/context/fish_evidence.gpkg"
    if not os.path.exists(ref):
        rows.append(dict(map=a, source="-", note="no fish_evidence.gpkg (no species-per-sample source on this map)"))
        continue
    ev = gpd.read_file(ref)
    in_ = on_map(a, ev)
    if not in_.all():
        print(f"{a}: {int((~in_).sum())} of {len(ev)} samples lie past the map's edge: not the map's, not judged")
    ev = ev[in_]
    try:
        m = load_map(a, mdir)
    except Exception as e:          # noqa: BLE001
        rows.append(dict(map=a, source="-", note=f"no map3d_data.js in {mdir} ({e})"))
        continue
    lbl = m.get("lbl") or {}
    feats = (m.get("streams") or {}).get("features", [])
    g = gpd.GeoDataFrame([f["properties"] for f in feats], geometry=[shape(f["geometry"]) for f in feats], crs=4326)
    crs = g.estimate_utm_crs()
    g, ev = g.to_crs(crs), ev.to_crs(crs)
    ev = ev.reset_index(drop=True)
    sq_ = ev.kind.eq(spread.SQUARE)
    squares = dict(zip(ev.index[sq_], spread.squares(ev.geometry[sq_]))) if sq_.any() else {}
    lakes = drawn_lakes(a, mdir, crs)
    j, ties = on_reach(ev, g)
    ll = ev.geometry.to_crs(4326)        # (the misses file: where a sample is, the reach it was put on, and how far the nearest drawn reach is)
    # (by index: every record against every reach took over 16 minutes on lexington_va, 2026-12-29)
    at, d = shapely.STRtree(g.geometry.values).query_nearest(ev.geometry.values, return_distance=True, all_matches=False)
    nearest = pd.Series(np.nan, index=ev.index)
    nearest.iloc[at[0]] = np.round(d, 1)
    # (a source: the agency, or for GBIF's and iNaturalist's records their dataset)
    reach_m = pd.Series(spread.reach_of(ev), index=ev.index)
    gb_ = ev.kind.str.startswith("GBIF record") | ev.kind.eq("iNaturalist")
    src_ = ev.kind.str.replace(r" (survey|stocking).*$", "", regex=True).where(
        ~gb_, ev.label.fillna("").str.replace(r"\s*\d{4}$", "", regex=True))
    for src, s in ev.groupby(src_):
        n = placed = pairs = here_n = shown_n = 0
        for i, e in s.iterrows():
            n += 1
            k = j.get(i)
            anchor_m = reach_m.at[i]
            if k is not None and nearest.at[i] > anchor_m:
                k = None        # (a point record the map anchors within its kind's distance only: spread.reach_of, 150 m for sightings)
            near_ = ties.get(i, ())
            # within TIE_M of the anchor distance's edge the drawn lines (simplified, a few metres off the reaches the map
            # anchors on) can't tell whether the map's anchor is the nearest reach or, past the edge, the nearest reach of
            # the water the record names within spread.NAMED_M (spread.anchors): either speaks for it (jackson 2026-12-19:
            # WGFD's Granite Creek sample 297 m from drawn side creeks, 302 m from their reaches, the map's on Granite Creek)
            if k is not None and nearest.at[i] > anchor_m - TIE_M:
                kn = named_reach(e, g)
                if kn is not None and kn != k:
                    near_ = tuple(near_) + (kn,)
            if e.kind == "GBIF record (coarse)":     # (the map reports it nearby on the water around it: any reach within COARSE_M)
                ks = list(g.sindex.query(e.geometry, predicate="dwithin", distance=COARSE_M))
                if ks:
                    k, near_ = ks[0], ks
            elif e.kind == spread.SQUARE:            # (its creek's reaches in its square, or near on the biggest stream there)
                ks = list(g.sindex.query(squares[i], predicate="intersects"))
                k, near_ = (ks[0], ks) if ks else (None, ())
            lh, ls = lake_species(e.geometry, lakes)        # (the lake's popup names its species: a lake sample is shown there)
            if k is None and ls:
                placed += 1
                for x in [y for y in str(e.species or "").split(", ") if y and fishspecies.shown(y)]:
                    key = trout_key(x) if fishspecies.is_trout(x) else x
                    if key is not None:
                        pairs += 1
                        here_n += key in lh
                        shown_n += key in ls
                        if key not in ls:
                            misses.append(dict(map=a, source=src, water=e.water, sample=e.label, species=x, year=e.year,
                                               lat=ll.at[i].y, lon=ll.at[i].x, reach="(a lake)", nearest_m=nearest.at[i]))
                continue
            if k is None:
                if any(fishspecies.shown(y) for y in str(e.species or "").split(", ")):
                    unplaced.append(dict(map=a, source=src, water=e.water, sample=e.label, species=e.species, year=e.year,
                                         lat=ll.at[i].y, lon=ll.at[i].x, nearest_m=nearest.at[i]))
                continue
            placed += 1
            here, shown = reach_species(feats[int(k)]["properties"], lbl)
            for k2 in near_:
                h2, s2 = reach_species(feats[int(k2)]["properties"], lbl)
                here, shown = here | h2, shown | s2
            here, shown = here | lh, shown | ls
            # (only the species the maps show: fishspecies.shown; the others are stored, not drawn)
            for x in [y for y in str(e.species or "").split(", ") if y and fishspecies.shown(y)]:
                key = trout_key(x) if fishspecies.is_trout(x) else x
                if key is None:
                    continue
                pairs += 1
                here_n += key in here
                shown_n += key in shown
                if key not in shown:
                    misses.append(dict(map=a, source=src, water=e.water, sample=e.label, species=x, year=e.year, lat=ll.at[i].y,
                                       lon=ll.at[i].x, reach=feats[int(k)]["properties"].get("n"), reach_m=round(float(
                                           g.geometry.iat[int(k)].distance(e.geometry)), 1),
                                       reach_sp=feats[int(k)]["properties"].get("sp"), reach_spn=feats[int(k)]["properties"].get("spn"),
                                       nearest_m=nearest.at[i]))
        rows.append(dict(map=a, state=STATE.get(src, ""), source=src, newest=int(s.year.max()) if s.year.notna().any() else "",
                         samples=n, placed=placed, pairs=pairs,
                         here_pct=round(100 * here_n / pairs, 1) if pairs else np.nan,
                         shown_pct=round(100 * shown_n / pairs, 1) if pairs else np.nan))
t_ = pd.DataFrame(rows)
m_ = pd.DataFrame(misses)
os.makedirs(TABLES, exist_ok=True)
m_.to_csv(f"{TABLES}/fish_recall_misses.csv", index=False)
pd.DataFrame(unplaced).to_csv(f"{TABLES}/fish_recall_unplaced.csv", index=False)
fail = [f"{x.map} {x.source}: {x.shown_pct}% of {x.pairs} species-sample pairs shown" for x in t_.itertuples()
        if getattr(x, "pairs", 0) and isinstance(x.pairs, (int, np.integer)) and x.pairs and x.shown_pct < 100 * MIN_SHOWN]
with open(f"{TABLES}/fish_recall.md", "w") as f:
    f.write(f"# Fish species recall ({mdir})\n\n" + md(t_) + "\n")
pd.set_option("display.width", 250)
print(t_.to_string(index=False))
if len(m_):
    print(f"\n{len(m_)} species-sample pairs not shown; most missed:", m_.species.value_counts().head(10).to_dict())
print("\nFAIL:\n  " + "\n  ".join(fail) if fail else "\nPASS")
sys.exit(1 if fail else 0)
