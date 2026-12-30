"""The access sites, trailheads and parking lots as the built maps draw them (scripts/accesssites.py): whether they still say what their
agencies say, and which rows of data/access_rules.csv are due to be read again.

  due    a row whose `read` is more than `ask_days` ago: open its `url`, then put the day in `read`, change the words, or take the row out when
         the place is open again. A list of work, it never fails the check
  kept   on every map built since: a place marked closed says why on its card; none says "no closure" (nobody told us so); an agency's own place
         says whose it is, and its line never calls the site itself private; a start point at a closed place says so; no card gives directions
         to a point inside a city's closed water supply (data/closed_waters.geojson), except on a public road through it, where the road layers
         are at hand (else such a point is only counted). A map that breaks this fails, and with it the publish gate (run_all.sh)

    .venv/bin/python audit/scripts/access_says.py [area ...]        (SITE_DIR: the maps; common.py)"""
import datetime, json, math, os, re, sys
import geopandas as gpd, shapely
import sitefile
from common import BROOT, NAMES, SCR, SITE_DIR, epsg
sys.path.insert(0, SCR)
import accesssites as S, accesswords as W, closedwaters
from falls_rules import due


def layers(folder):
    """The layers of points a card sends people by. The places are in map3d_data.js, the start points in map3d_layers.js (or both in one)."""
    s = sitefile.read_text(f"{folder}/map3d_layers.js")
    lay = json.loads(s[s.index("{", s.index("MAP3D")):s.rindex("}") + 1])
    lay["parking"] = table(folder, "parking") or lay.get("parking")
    return lay


def table(folder, key):
    """One table of a map (map3d_data.js), or None on a map built before it; read from its own place in the file."""
    if not sitefile.exists(f"{folder}/map3d_data.js"):
        return None
    s, key = sitefile.read_text(f"{folder}/map3d_data.js"), f'"{key}":'
    i = s.find(key)
    return None if i < 0 else json.JSONDecoder().raw_decode(s[i + len(key):i + len(key) + 30_000_000].lstrip())[0]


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


def sent_in(lay, text, rules, told, areas, ways, crs, near_m=100):
    """Where a map gives directions to a point inside a closed area, off the public roads and trails through it (ways), and doesn't stop them:
    [(layer, name, what)]. text: the page's data, for the starts its creeks, falls and lakes name ("th":[lat,lon]); told: closed_places."""
    at = [(*f["geometry"]["coordinates"][:2], "parking", f["properties"].get("n")) for f in (lay.get("parking") or {}).get("features", [])
          if f["properties"].get("ru") is None or rules[int(f["properties"]["ru"])]["k"] not in S.NO_WAY]
    at += [(*f["geometry"]["coordinates"][:2], "start points", f["properties"].get("tip")) for f in (lay.get("trailheads") or {}).get("features", [])]
    at += [(float(b), float(a), "a card's directions", None) for a, b in sorted(set(re.findall(r'"th": ?\[ ?(-?[\d.]+), ?(-?[\d.]+) ?\]', text)))]
    if not at or not areas:
        return []
    got = S.shut_land(gpd.GeoSeries(gpd.points_from_xy([x for x, *_ in at], [y for _, y, *_ in at]), crs=4326).to_crs(crs).values, areas, ways)
    said = lambda x, y: any(k != "a" and math.hypot((b - x) * math.cos(math.radians(y)), a - y) * 111_000 <= near_m for a, b, _, _, k in told)
    return [(k, n or f"{y:.5f}, {x:.5f}", f"inside {r['place']}, closed, and it gives directions there") for (x, y, k, n), r in zip(at, got)
            if r and (k == "parking" or not said(x, y))]


def closed_supplies(area, folder, rules, lay):
    """sent_in() of one built map: (what breaks the rule, whether the public roads through the closed areas were at hand)."""
    crs = epsg(area)
    here = shapely.box(*gpd.GeoSeries([shapely.box(*gpd.points_from_xy(*zip(*[f["geometry"]["coordinates"][:2] for f in lay["parking"]["features"]])).total_bounds)], crs=4326).to_crs(crs).total_bounds)
    areas = [x for x in closedwaters.areas(crs, "/nowhere") if x[1].intersects(here)]
    if not areas:
        return [], True
    road = [f"{BROOT}/data/raw/{area}/_shared/{f}.gpkg" for f in ("access_roads", "trails")]
    near = lambda p: gpd.read_file(p, bbox=gpd.GeoSeries([shapely.union_all([g for _, g, _ in areas])], crs=crs).to_crs(4326)).to_crs(crs) if os.path.exists(p) else None
    layers_ = [near(p) for p in road]
    ways = closedwaters.ways(*layers_, areas) if layers_[0] is not None else None
    return sent_in(lay, sitefile.read_text(f"{folder}/map3d_data.js"), rules, table(folder, "closed_places") or [], areas, ways, crs), layers_[0] is not None


def main(args):
    rs = W.table()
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
        if not (lay["parking"] or {}).get("features"):
            bad += 1
            print(f"  {a}: BROKEN no access site, trailhead or parking lot on the map")
            continue
        b = broken(lay, rules)
        inside, sure = closed_supplies(a, folder, rules, lay)
        if sure:
            b += inside
        elif inside:
            print(f"  {a}: {len(inside)} points with directions inside a closed water supply; its road layers aren't here to say which lie on a public road")
        bad += len(b)
        fs = [f["properties"] for f in lay["parking"]["features"]]
        print(f"  {a}: {len(fs)} places, {sum(p.get('ru') is not None and rules[int(p['ru'])]['k'] in S.NO_WAY for p in fs)} closed, {sum(p.get('ow') is not None for p in fs)} say whose they are, "
              f"{sum(p.get('fee') not in (None, 'no') for p in fs)} with a fee, {len(b)} that break a rule" + "".join(f"\n    BROKEN {x}" for x in b[:40]))
    return bad


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1:]) else 0)
