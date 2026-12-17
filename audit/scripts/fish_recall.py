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
Samples farther than NEAR_M from every drawn reach (a pond, a ditch the map doesn't draw) are counted apart as not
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
from common import NAMES, BROOT, TABLES, ROOT, load_map
sys.path.insert(0, f"{ROOT}/scripts")
import troutspecies, fishspecies
from shapely.geometry import shape

NEAR_M = 300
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
    return here | fh, shown | fh | fn


def words(n):
    """A water's own words ("N Toe River" and "North Toe River" alike)."""
    short = {"n": "north", "s": "south", "e": "east", "w": "west", "m": "middle"}
    w = re.sub(r"[^a-z ]", " ", "" if pd.isna(n) else str(n).lower().replace("'", "")).split()
    return " ".join(sorted(short.get(x, x) for x in w if x not in ("creek", "river", "branch", "br", "brook", "run", "stream")))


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
    c = c.sort_values(["i", "other", "d", "k"]).drop_duplicates("i")
    return pd.Series(c.k.values, index=ev.index[c.i.values])


def trout_key(n):
    """A sample's trout-family species as troutspecies' key ("brown trout" -> "brown"), else None."""
    k = troutspecies.named(n) & set(troutspecies.SPECIES)
    return next(iter(k)) if len(k) == 1 else None


rows, misses = [], []
mdir = os.environ.get("MAP_DIR") or f"{BROOT}/output"
rdir = os.environ.get("REF_DIR") or f"{BROOT}/output"
for a in sys.argv[1:] or list(NAMES):
    ref = f"{rdir}/{a}/context/fish_evidence.gpkg"
    if not os.path.exists(ref):
        rows.append(dict(map=a, source="-", note="no fish_evidence.gpkg (no species-per-sample source on this map)"))
        continue
    ev = gpd.read_file(ref)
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
    j = on_reach(ev, g)
    # (a source: the agency, or for GBIF's and iNaturalist's records their dataset)
    gb_ = ev.kind.str.startswith("GBIF record") | ev.kind.eq("iNaturalist")
    src_ = ev.kind.str.replace(r" (survey|stocking).*$", "", regex=True).where(
        ~gb_, ev.label.fillna("").str.replace(r"\s*\d{4}$", "", regex=True))
    for src, s in ev.groupby(src_):
        n = placed = pairs = here_n = shown_n = 0
        for i, e in s.iterrows():
            n += 1
            k = j.get(i)
            if k is None:
                continue
            placed += 1
            here, shown = reach_species(feats[int(k)]["properties"], lbl)
            # (only the species the maps show: fishspecies.shown; the others are stored, not drawn)
            for x in [y for y in str(e.species or "").split(", ") if y and fishspecies.shown(y)]:
                key = trout_key(x) if fishspecies.is_trout(x) else x
                if key is None:
                    continue
                pairs += 1
                here_n += key in here
                shown_n += key in shown
                if key not in shown:
                    misses.append(dict(map=a, source=src, water=e.water, sample=e.label, species=x))
        rows.append(dict(map=a, state=STATE.get(src, ""), source=src, newest=int(s.year.max()) if s.year.notna().any() else "",
                         samples=n, placed=placed, pairs=pairs,
                         here_pct=round(100 * here_n / pairs, 1) if pairs else np.nan,
                         shown_pct=round(100 * shown_n / pairs, 1) if pairs else np.nan))
t_ = pd.DataFrame(rows)
m_ = pd.DataFrame(misses)
os.makedirs(TABLES, exist_ok=True)
m_.to_csv(f"{TABLES}/fish_recall_misses.csv", index=False)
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
