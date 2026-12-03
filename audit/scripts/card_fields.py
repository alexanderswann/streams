"""Card-field parity, v1 (a published or baseline map) vs v2 (a build with 05f), for the unmapped finds both show.

    python cardcheck.py <old map folder> <new map folder> [--max-lost N]
Each folder is one map's output (or the site's docs/<area>): map3d_core.js(.gz) for fs_list (each find's place, name,
icon, height, creek, drainage) and detail.pmtiles for what the card reads on a tap (cr, akm, wc, th, ap, dr, run, ...).
A v1 find and a v2 find within MATCH_M are the same find. For every card field v1 filled, v2 must fill it too; v2 must
also give its confidence (cf) and why (wy). Exit 1 when any field is lost on more than --max-lost (default 0) finds.
"""
import sys, os, gzip, json, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts"))
import tilelib

MATCH_M = 100
CARD = ["cr", "akm", "wc", "th", "ap", "dr", "run"]       # what today's card shows besides its name, icon and height
NEW = ["cf", "wy"]


def core(folder):
    for n in ("map3d_core.js", "map3d_core.js.gz"):
        p = os.path.join(folder, n)
        if os.path.exists(p):
            t = (gzip.open(p, "rt") if n.endswith(".gz") else open(p)).read()
            return json.loads(t[t.index("{"):t.rindex("}") + 1])
    raise SystemExit(f"no map3d_core.js in {folder}")


def details(folder, layer="unmapped"):
    tiles, _ = tilelib.read_pmtiles(os.path.join(folder, "detail.pmtiles"))
    out = {}
    for b in tiles.values():
        d = json.loads(gzip.decompress(b))
        for k, v in (d.get(layer) or {}).items():
            out.setdefault(int(k), {}).update(v)
    return out


def finds(folder):
    C = core(folder)
    rows = (C.get("fs_list") or {}).get("u", [])
    det = details(folder)
    out = []
    for i, r in enumerate(rows):
        rec = dict(zip(["lon", "lat", "name", "ic", "hm", "hs", "cr", "akm", "rk", "cf"], r))
        for k, v in det.get(i, {}).items():
            if rec.get(k) in (None, "") or k not in rec:
                rec[k] = v
        out.append(rec)
    return out


def dist(a, b):
    r = math.pi / 180
    x = (b["lon"] - a["lon"]) * math.cos((a["lat"] + b["lat"]) / 2 * r) * 111320
    y = (b["lat"] - a["lat"]) * 110540
    return math.hypot(x, y)


old_f, new_f = sys.argv[1], sys.argv[2]
max_lost = int(sys.argv[sys.argv.index("--max-lost") + 1]) if "--max-lost" in sys.argv else 0
O, N = finds(old_f), finds(new_f)
cell = {}
for j, n in enumerate(N):
    cell.setdefault((round(n["lat"], 2), round(n["lon"], 2)), []).append(j)
filled = lambda v: v not in (None, "", [], {}) and not (isinstance(v, float) and math.isnan(v))
pairs, lost = 0, {k: [] for k in CARD}
missing_new = {k: 0 for k in NEW}
for o in O:
    best, bd = None, MATCH_M
    for dl in (-0.01, 0, 0.01):
        for dn in (-0.01, 0, 0.01):
            for j in cell.get((round(o["lat"] + dl, 2), round(o["lon"] + dn, 2)), []):
                d = dist(o, N[j])
                if d < bd:
                    best, bd = j, d
    if best is None:
        continue
    pairs += 1
    n = N[best]
    for k in CARD:
        if filled(o.get(k)) and not filled(n.get(k)):
            lost[k].append(f"{o.get('name')} on {o.get('cr')} ({o['lat']:.5f}, {o['lon']:.5f})")
    for k in NEW:
        if not filled(n.get(k)):
            missing_new[k] += 1
print(f"finds: v1 {len(O)}, v2 {len(N)}, the same find in both {pairs}")
bad = False
for k in CARD:
    nv1 = sum(1 for o in O if filled(o.get(k)))
    print(f"  {k:4s} filled on v1 {nv1:5d} | lost on v2 {len(lost[k]):4d}" + (f"  e.g. {lost[k][0]}" if lost[k] else ""))
    bad |= len(lost[k]) > max_lost
for k in NEW:
    print(f"  {k:4s} (new) missing on v2 {missing_new[k]} of {pairs}")
    bad |= missing_new[k] > max_lost
print("CARD FIELDS: FAIL" if bad else "CARD FIELDS: PASS")
sys.exit(1 if bad else 0)
