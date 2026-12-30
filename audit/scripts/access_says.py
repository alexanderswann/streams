"""The access sites, trailheads and parking lots as the built maps draw them (scripts/accesssites.py): whether they still say what their
agencies say, and which rows of data/access_rules.csv are due to be read again.

  due    a row whose `read` is more than `ask_days` ago: open its `url`, then put the day in `read`, change the words, or take the row out when
         the place is open again. A list of work, it never fails the check
  kept   on every map built since: a place marked closed says why on its card; none says "no closure" (nobody told us so); an agency's own place
         says whose it is, and its line never calls the site itself private; a start point at a closed place says so. A map that breaks this
         fails, and with it the publish gate (run_all.sh)

    .venv/bin/python audit/scripts/access_says.py [area ...]        (SITE_DIR: the maps; common.py)"""
import datetime, json, math, os, sys
import sitefile
from common import NAMES, SCR, SITE_DIR
sys.path.insert(0, SCR)
import accesssites as S, accesswords as W
from falls_rules import due


def layers(folder):
    s = sitefile.read_text(f"{folder}/map3d_layers.js")
    return json.loads(s[s.index("{", s.index("MAP3D")):s.rindex("}") + 1])


def table(folder, key):
    """lbl.<key> of a map (map3d_data.js), or None on a map built before it; read from its own place in the file."""
    if not sitefile.exists(f"{folder}/map3d_data.js"):
        return None
    s, key = sitefile.read_text(f"{folder}/map3d_data.js"), f'"{key}":'
    i = s.find(key)
    return None if i < 0 else json.JSONDecoder().raw_decode(s[i + len(key):i + len(key) + 4_000_000].lstrip())[0]


def broken(lay, rules, near_m=S.START_M):
    """What on one map breaks a rule: [(layer, name, what)]."""
    out, shut = [], []
    for f in (lay.get("parking") or {}).get("features", []):
        p, st = f["properties"], str(f["properties"].get("st") or "")
        r = rules[int(p["ru"])] if p.get("ru") is not None and int(p["ru"]) < len(rules) else None
        if p.get("ru") is not None and r is None:
            out.append(("parking", p.get("n"), "its rule is not in the page's table"))
        if "closed" in st and r is None:
            out.append(("parking", p.get("n"), f"marked closed ({st}) and nothing said"))
        if "no closure" in st.lower():
            out.append(("parking", p.get("n"), "says no closure"))
        ow = p.get("ow")
        if ow is None and S.src0(str(p.get("src"))) in S.WHO and r is None:
            out.append(("parking", p.get("n"), f"an agency's place ({p.get('src')}) and not whose"))
        if ow and ow.lower().startswith(("private", "ask")):
            out.append(("parking", p.get("n"), f"an agency's place called private: {ow}"))
        if r and r["k"] in S.NO_WAY:
            shut.append((*f["geometry"]["coordinates"][:2], p.get("n")))
    for f in (lay.get("trailheads") or {}).get("features", []):
        x, y = f["geometry"]["coordinates"][:2]
        for a, b, n in shut:
            if abs(b - y) < 0.001 and math.hypot((a - x) * math.cos(math.radians(y)), b - y) * 111_000 <= near_m * 0.95 and "closed" not in f["properties"].get("tip", ""):
                out.append(("start points", f["properties"].get("tip"), f"starts at {n}, which is closed, and doesn't say so"))
                break
    return out


def main(args):
    rs = [{**r, "words": r["w"]["t"], "url": r["w"]["u"], "kind": r["w"]["k"]} for r in W.table()]
    late = due(rs)
    print(f"access_says: {len(rs)} rows of data/access_rules.csv; {len(late)} due to be read again")
    for d, r in late:
        print(f"  DUE {d} days: {r['name']}: {r['words']} (read {r['read']}) {r['url']}")
    bad = 0
    for a in args or NAMES:
        folder = f"{SITE_DIR}/{a}"
        rules = table(folder, "place_rules")
        if rules is None or not sitefile.exists(f"{folder}/map3d_layers.js"):
            print(f"  {a}: built before its places said anything")
            continue
        lay = layers(folder)
        b = broken(lay, rules)
        bad += len(b)
        fs = [f["properties"] for f in lay["parking"]["features"]]
        print(f"  {a}: {len(fs)} places, {sum(p.get('ru') is not None and rules[int(p['ru'])]['k'] in S.NO_WAY for p in fs)} closed, {sum(p.get('ow') is not None for p in fs)} say whose they are, "
              f"{sum(p.get('fee') not in (None, 'no') for p in fs)} with a fee, {len(b)} that break a rule" + "".join(f"\n    BROKEN {x}" for x in b[:40]))
    return bad


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1:]) else 0)
