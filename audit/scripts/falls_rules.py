"""The rules at waterfalls and swimming holes (scripts/placerules.py: private land, no swimming, closed): what is due to be asked again, and
whether the maps keep to them.

  due       a row of data/falls_rules*.csv or falls_rules_areas.geojson whose `read` is more than `ask_days` ago. A place closed for a time
            (fire, trail works) comes round every month, a guide's word once a year. Never fails the check: it is a list of work. Open the
            row's `url` (a host whose robots.txt names Claude is the user's to open), then put the day in `read`, change the words, or take
            the row out when the place is open again
  --ask     asks the Forest Service's own list of recreation sites (EDW, on apps.fs.usda.gov) about the rows that name a site there
            (`ask` = fs:<its number>), and prints what it says now. The other rows are read by hand
  kept      on every map built since: no place with a rule against it has a swimming place's icon, and none that nobody may enter gives
            a trailhead, a walking time or a drive. A map that breaks this fails, and with it the publish gate (run_all.sh)
  heights   each list's heights of 20 ft and more against lidar's whole drop at the same falls: a list with over 40% at more than twice
            lidar's drop most likely wrote lengths, as the Forest Service's survey after Helene did (62%; every other list 5 to 26%,
            2026-12-30: scripts/fallnotes.py). Said, never failed: such a list goes into agencyfalls.LENGTHS once its remarks are read

    .venv/bin/python audit/scripts/falls_rules.py [--ask] [area ...]        (SITE_DIR: the maps; common.py)"""
import csv, datetime, json, math, os, re, sys
import sitefile
from common import NAMES, SCR, SITE_DIR
sys.path.insert(0, SCR)
import placerules as R

EDW = "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_RecreationOpportunities_01/MapServer/0/query"
SWIM = {"swim", "likely", "possible"}


def rows():
    """Every row of the table and of the outlines, alike."""
    out = R.table()
    with open(f"{R.DATA}/falls_rules_areas.geojson", encoding="utf-8") as f:
        out += [{**q["properties"], "name": q["properties"]["place"], "file": "falls_rules_areas.geojson"} for q in json.load(f)["features"]]
    return out


def due(rs, today=None):
    """The rows to be asked again, the longest overdue first: [(days overdue, row)]."""
    today = today or datetime.date.today()
    late = [((today - datetime.date.fromisoformat(r["read"])).days - int(r["ask_days"]), r) for r in rs if r["kind"]]          # (a row without one only says how well one must swim)
    return sorted(((d, r) for d, r in late if d >= 0), key=lambda x: -x[0])


def ask(rs, get=None):
    """What the Forest Service's list says now of the sites named: [(number, its name, its status, our rows' names)]."""
    ids = sorted({r["ask"][3:] for r in rs if (r.get("ask") or "").startswith("fs:")})
    if not ids:
        return []
    if get is None:
        import netfetch
        get = lambda **q: netfetch.get(EDW, params=q, headers={"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}, timeout=60).json()
    j = get(f="json", where=f"recareaid IN ({','.join(ids)})", outFields="recareaid,recareaname,openstatus", returnGeometry="false")
    said = {str(f["attributes"]["recareaid"]): f["attributes"] for f in j.get("features", [])}
    return [(i, (said.get(i) or {}).get("recareaname"), (said.get(i) or {}).get("openstatus") or "not on the list now", [r["name"] for r in rs if r.get("ask") == f"fs:{i}"]) for i in ids]


def lbl_rules(folder):
    """lbl.fall_rules of a map (map3d_data.js), or None where the map was built before there were any. Read from its own place in the file,
    not the whole of it."""
    if not sitefile.exists(f"{folder}/map3d_data.js"):
        return None
    s, key = sitefile.read_text(f"{folder}/map3d_data.js"), '"fall_rules":'
    i = s.find(key)
    return None if i < 0 else json.JSONDecoder().raw_decode(s[i + len(key):i + len(key) + 1_000_000].lstrip())[0]


def broken(layers, said):
    """The falls and finds of one map that break their rule: [(layer, name, what)]."""
    out = []
    for lay in ("falls", "unmapped"):
        for f in (layers.get(lay) or {}).get("features", []):
            p = f["properties"]
            i = None if p.get("ru") is None else int(p["ru"])          # (a column with gaps comes out as 0.0, 1.0)
            r = said[i] if i is not None and i < len(said) else None
            if p.get("ru") is not None and r is None:
                out.append((lay, p.get("name"), "its rule is not in the page's table"))
            elif (p.get("shut") is not None or r and r["k"] in R.NO_SWIM) and p.get("ic") in SWIM:
                out.append((lay, p.get("name"), f"shown as a place to swim ({p['ic']}): {r['t'] if r else 'closed land'}"))
            if r and r["k"] in R.NO_WAY and any(p.get(k) is not None for k in ("th", "ap", "dr")):
                out.append((lay, p.get("name"), f"a way in is given: {r['t']}"))
    return out


LISTED = re.compile(r"(\d+(?:\.\d+)?) ft high, \((?:National Aquatic Barrier Inventory, from )?([^;,)]+)")


def against_lidar(layers, folder):
    """[(list, its height in feet, lidar's whole drop there in feet)] of a map's falls, from the notes and falls_known_lidar.csv."""
    if not sitefile.exists(f"{folder}/falls_known_lidar.csv"):
        return []
    steps, out = {}, []
    for r in csv.DictReader(sitefile.read_text(f"{folder}/falls_known_lidar.csv").splitlines()):
        steps.setdefault((round(float(r["lon"]), 3), round(float(r["lat"]), 3)), []).append((float(r["lon"]), float(r["lat"]), 3.28084 * max(float(r["h_m"]), float(r["htot_m"]))))
    for f in (layers.get("falls") or {}).get("features", []):
        said = LISTED.findall(f["properties"].get("note") or "")
        if not said:
            continue
        x, y = f["geometry"]["coordinates"][:2]
        k = math.cos(math.radians(y))
        near = [(math.hypot((a - x) * k, b - y) * 111_000, h) for i in (-1, 0, 1) for j in (-1, 0, 1) for a, b, h in steps.get((round(round(x, 3) + i / 1000, 3), round(round(y, 3) + j / 1000, 3)), [])]
        if near and min(near)[0] <= 30:
            out += [(s, float(h), min(near)[1]) for h, s in said]
    return out


def lengths(rows, least=20, share=0.4):
    """[(list, heights of 20 ft and more, share at over twice lidar's drop, whether that is a length's)], the worst first; lists with `least` or more."""
    by = {}
    for s, h, d in rows:
        if h >= 20 and d > 0:
            by.setdefault(s, []).append(h > 2 * d)
    return sorted(((s, len(v), sum(v) / len(v), sum(v) / len(v) > share) for s, v in by.items() if len(v) >= least), key=lambda x: -x[2])


def main(args):
    rs = rows()
    late = due(rs)
    print(f"falls_rules: {len(rs)} rows; {len(late)} due to be asked again")
    for d, r in late:
        print(f"  DUE {d} days: {r['name']}: {r['words']} (read {r['read']}) {r['url']}")
    soon = sorted((datetime.date.fromisoformat(r["read"]) + datetime.timedelta(int(r["ask_days"])), r["name"]) for r in rs if int(r["ask_days"]) < 365)
    print("  closed for a time, next asked:", "; ".join(f"{n} {d}" for d, n in soon))
    if "--ask" in args:
        for i, name, status, ours in ask(rs):
            print(f"  Forest Service {i} {name}: {status} <- {', '.join(ours)}")
    bad, high = 0, []
    for a in [x for x in args if not x.startswith("--")] or NAMES:
        said = lbl_rules(f"{SITE_DIR}/{a}")
        if said is None or not sitefile.exists(f"{SITE_DIR}/{a}/map3d_layers.js"):
            print(f"  {a}: no rules on this map (built before them, or none there)")
            continue
        s = sitefile.read_text(f"{SITE_DIR}/{a}/map3d_layers.js")
        layers = json.loads(s[s.index("{", s.index("MAP3D")):s.rindex("}") + 1])
        n = sum(f["properties"].get("ru") is not None for k in ("falls", "unmapped") for f in (layers.get(k) or {}).get("features", []))
        b = broken(layers, said)
        bad += len(b)
        high += against_lidar(layers, f"{SITE_DIR}/{a}")
        print(f"  {a}: {n} places with a rule, {len(b)} that break it" + "".join(f"\n    BROKEN {x}" for x in b))
    for s, n, part, long in lengths(high):
        print(f"  {'LENGTHS? ' if long else ''}{s}: {part:.0%} of {n} heights of 20 ft and more are over twice lidar's drop")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1:]) else 0)
