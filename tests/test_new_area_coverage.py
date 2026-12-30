"""No hand-built lists: a made-up new area that crosses several states gets every kind of place-specific data with no
edit beyond its config entry, and nothing in scripts/ or data/ is keyed by a map's name (the user, 2026-12-03: "you
already had many issues with these hand built lists and given that is a known issue why would you not address it").

Run in a scratch clone (it writes data/derived/_test_*/ and downloads the TIGER state and county outlines, PRISM's
summer rain and the WBD units once, into that clone's data/raw/_national):
    .venv/bin/python tests/test_new_area_coverage.py
Checks:
  1. three made-up areas across state lines (given only label, home and outline, in an AREAS_FILE): 00_area.py works
     them out, config.py loads them, and each gets its states and counties, every place-specific source whose coverage
     meets it (sources.SOURCES), the depth surveys, GNIS states and state lake lists of its states, its summer rain and
     the late-summer test where summers are dry; credits.py credits it for each of them;
  2. no hand lists: no map key as a string anywhere in scripts/ but config.py; no config entry typing sources, HUC
     units or terrain constants; no curated row naming a map, no data file named for one; lake records and NHD name
     errata keyed by place; every credits entry's maps a worked-out form.
It prints, for each state the areas reach, which kinds of agency data the code has for it (a gap there is missing
data, the coverage matrix's business, not a hand list).
"""
import ast, glob, json, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, "scripts")
PY = sys.executable
sys.path.insert(0, SCRIPTS)

TEST = {    # small enough for one box each (derive.MAX_BOX_KM2)
    "_test_cumberland_gap": dict(label="Cumberland Gap (test)", outline=[-83.80, 36.52, -83.52, 36.70],
                                 home=dict(label="Middlesboro", lon=-83.716, lat=36.608), want_states={"KY", "TN", "VA"}),
    "_test_delaware_gap": dict(label="Delaware Water Gap (test)", outline=[-75.20, 40.92, -74.98, 41.08],
                               home=dict(label="Stroudsburg", lon=-75.194, lat=40.987), want_states={"PA", "NJ"}),
    "_test_goose_lake": dict(label="Goose Lake corner (test)", outline=[-120.10, 41.90, -119.90, 42.08],
                             home=dict(label="New Pine Creek", lon=-120.30, lat=41.99), want_states={"CA", "OR", "NV"}),
}
fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)
        print("FAIL", msg)


# ---- 1. made-up areas ----
af = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
json.dump({k: {kk: vv for kk, vv in v.items() if kk != "want_states"} for k, v in TEST.items()}, af)
af.close()
env = dict(os.environ, AREAS_FILE=af.name)
import sources
for key, t in TEST.items():
    r = subprocess.run([PY, "00_area.py"], cwd=SCRIPTS, env=dict(env, AREA=key), capture_output=True, text=True)
    check(r.returncode == 0, f"{key}: 00_area.py failed: {r.stderr[-400:]}")
    if r.returncode:
        continue
    probe = ("import json, config as c, credits; "
             "print(json.dumps(dict(states=c.AREA_STATES, counties=c.AREA_COUNTIES, sources=sorted(c.SOURCES), "
             "hu4=sorted({h for r in c.REGIONS.values() for h in r['hu4']}), w=c.WORKED_OUT, "
             "credited=sorted(s['key'] for s in credits.SOURCES if c.AREA in credits.areas_of(s)))))")
    r = subprocess.run([PY, "-c", probe], cwd=SCRIPTS, env=dict(env, AREA=key), capture_output=True, text=True)
    check(r.returncode == 0, f"{key}: config.py / credits.py failed to load it: {r.stderr[-400:]}")
    if r.returncode:
        continue
    got = json.loads(r.stdout.strip().splitlines()[-1])
    w = got["w"]
    check(set(got["states"]) == t["want_states"], f"{key}: states {got['states']}, want {sorted(t['want_states'])}")
    check(len(got["counties"]) >= len(t["want_states"]), f"{key}: counties {got['counties']}")
    check(bool(got["hu4"]), f"{key}: no HUC units worked out")
    check(w.get("summer_precip_mm") is not None, f"{key}: no summer rain worked out")
    for n, e in sources.SOURCES.items():     # every source whose states the area reaches (no boxes, or one meets it)
        if "states" in e and set(e["states"]) & set(got["states"]) and "boxes" not in e and not e.get("dry_summer"):
            check(n in got["sources"], f"{key}: {n} covers {sorted(set(e['states']) & set(got['states']))} but is off")
    dry = w["summer_precip_mm"] < sources.DRY_SUMMER_MM
    check(("late_summer_green" in got["sources"]) == dry, f"{key}: late_summer_green {'off' if dry else 'on'} at "
                                                          f"{w['summer_precip_mm']} mm")
    check(set(w["gnis_states"]) == set(got["states"]), f"{key}: GNIS states {w['gnis_states']}")
    check(set(w["lake_states"]) == {s for s in got["states"] if s in sources.LAKE_LISTS}, f"{key}: lake lists {w['lake_states']}")
    for n in got["sources"]:              # a source it reads is credited on it (credits.py's src:<key>)
        import credits as _cr
        cr = [s["key"] for s in _cr.SOURCES if s["maps"] != "all" and f"src:{n}" in
              ([s["maps"]] if isinstance(s["maps"], str) else list(s["maps"]))]
        check(not cr or set(cr) & set(got["credited"]), f"{key}: source {n} read but its credit {cr} doesn't name the map")
    print(f"{key}: states {', '.join(got['states'])}; {len(got['counties'])} counties; HU4 {', '.join(got['hu4'])}; "
          f"summer {w['summer_precip_mm']} mm; sources {', '.join(got['sources']) or 'national only'}")
os.unlink(af.name)

# ---- 2. no hand lists ----
os.environ.setdefault("AREA", "la")
import config
keys = set(config.AREAS) | set(config.NEW_AREAS) | set(config.ARCHIVED_AREAS)
# "la" here is a reach's key for the land beside it, in the pages' data since 2026-12-28 (map_shell.js p.la): not the map of that name.
# These four lines only, word for word
NOT_A_MAP = {("creekfacts.py", "la"): ['for k, v in (("dm", drive(p.get("acc"))), ("pf", memo[t]), ("la", l), ("wi", w), ("pm", m)):', 'l.append((q.get("la") or "") + ("w" if q.get("wi") else ""))',
                                      "land {say('la'):.0%}, a walk in"],
             ("tiles.py", "la"): ['return "c" if p.get("shut") is not None else (p.get("la") or "")[:1] or None']}
for p in sorted(glob.glob(f"{SCRIPTS}/*.py")):
    if os.path.basename(p) == "config.py":
        continue
    src = open(p).read()
    tree, lines = ast.parse(src), src.split("\n")
    doc = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))
           and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value in keys and id(n) not in doc:
            if any(s in lines[n.lineno - 1] for s in NOT_A_MAP.get((os.path.basename(p), n.value), [])):
                continue
            check(False, f"{os.path.basename(p)}:{n.lineno}: the map name {n.value!r} in code")
for k, e in {**config.AREAS, **config.NEW_AREAS}.items():
    hand = {"sources", "min_relief", "elev_band", "artificial_path"} & set(e)
    hand |= {"hu4"} if any("hu4" in r for r in e.get("ranges", {}).values()) else set()
    check(not hand, f"config.py {k}: typed by hand: {sorted(hand)}")
for p in sorted(glob.glob(f"{ROOT}/data/known_falls_curated*.csv")):
    head = open(p).readline().strip().split(",")
    check("area" not in head and "maps" not in head, f"{os.path.basename(p)}: a column names maps")
    check(not any(k in os.path.basename(p) for k in keys), f"{os.path.basename(p)}: a file named for a map")
import lakedata
check(isinstance(lakedata.DEPTHS, list) and isinstance(lakedata.SURVEYS, list), "lakedata.py: tables keyed by map")
src5c = open(f"{SCRIPTS}/05c_drainages.py").read()
check(not re.search(r'\(\s*"[a-z_]+"\s*,\s*"[A-Z]', src5c), "05c_drainages.py: an NHD erratum keyed by a box name")
import credits
for s in credits.SOURCES:
    try:
        credits.areas_of(s)
    except ValueError as e:
        check(False, str(e))

# ---- the kinds of agency data the code has for each state the test areas reach (a report, not a check) ----
import accesspoints, stocked
reach = sorted({s for t in TEST.values() for s in t["want_states"]})
print("state  trout  access  lake-list  closures  DH-window")
for s in reach:
    has_kind = lambda *steps: any(s in e.get("states", ()) and any(x in e.get("steps", "") for x in steps)
                                  for e in sources.SOURCES.values())
    print(f"{s:5s}  {'yes' if has_kind('troutdata', '11_context') else '-':5s}  {'yes' if s in accesspoints.ADAPTERS else '-':6s}  "
          f"{'yes' if s in sources.LAKE_LISTS else '-':9s}  {'yes' if has_kind('07_road') else '-':8s}  "
          f"{'yes' if s in getattr(stocked, 'DH', {}) else '-'}")

print("test_new_area_coverage: " + ("ok" if not fails else f"{len(fails)} FAILED"))
sys.exit(1 if fails else 0)
