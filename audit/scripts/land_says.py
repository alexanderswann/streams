"""No land card invites a visitor where they may not go (2026-12-30). For each map's land layer (land_data.js and parcels_data.js, 11c_land.py
and 11d_parcels.py, in a build's output):
  - military land (landwords.military on the names and the kind the card prints) is drawn and worded as military, never public, never open;
  - tribal land says the tribe's rules, never "open to the public";
  - land that an agency's record closes ("No Public Access"), a club's, an association's or a firm's land filed as public, a golf course: never "open";
  - an easement is public land only where a public body is named as the owner under it, and that isn't the holder;
  - private land is never "open to the public"; no owner reads "a city or town" or "THOMPSON, TOWN OF"; every holding names its source;
  - every parcel of a public body, a base or a tribe is marked by its owner's name (publicowner.kind), so none is worded as a private owner's.
FAILS (exit 1) on any of these. The published site has no land_data.js (land.pmtiles holds the shapes), so its maps are read from the build's
output beside it (TABLES_DIR, else this project's output/): build_stamp.py's stamps tie the two.
    .venv/bin/python audit/scripts/land_says.py [area ...]
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import NAMES, SITE_DIR, ROOT
import sitefile
sys.path.insert(0, f"{ROOT}/scripts")
os.environ.setdefault("AREA", "smokies")
import landwords as W, publicowner


def broken(L):
    """[(the holding, what is wrong)] of one map's LAND."""
    S = lambda i: L["s"][i] if isinstance(i, int) and 0 <= i < len(L["s"]) else ""
    out = []
    for p in L["f"]:
        n, o, m, d, a = S(p.get("n")), S(p.get("o")), S(p.get("m")), S(p.get("d")), p.get("a")
        flags = [L["g"][i][0] for i in p.get("g") or []]
        what = None
        mil = p.get("x") or d == "Military Land" or not p.get("e") and W.military("Fee", None, None, o, m, None) or "Department of Defense" in (o, m)
        if mil:
            if not (p["c"] == 3 and p.get("x") and a == "M"):
                what = f"military land drawn as class {p['c']}, access {a}"
        elif p["c"] == 2 or d == "Native American Land":
            if p["c"] != 2 or a != "T":
                what = f"tribal land drawn as class {p['c']}, access {a}"
        elif a in ("OA", "RA") and "No Public Access" in flags or a == "OA" and "Restricted Access" in flags:
            what = f"open ({a}) under a record that says {flags[0]}"
        elif "Unknown Access" in flags:
            what = "a warning that only says nobody recorded it"
        # (not an easement: the Forest Service's access easement over a club's land carries the club's name, and its word is of the easement)
        elif a == "OA" and not p.get("e") and (W.club(n) or p["c"] == 0 and W.not_public(o)):
            what = "a club's or a firm's by name, and open to the public"
        elif a == "OA" and W.golf(n):
            what = "a golf course, and open to the public"
        elif p["c"] == 0 and p.get("e") and (not o or W.TYPE_WORD.match(o) or o == S(p.get("h"))):
            what = "public land only by the type of its easement's holder"
        elif p["c"] == 3 and a == "OA":
            what = "private land, open to the public"
        elif p.get("a") and p.get("s") is None:
            what = "names no source"
        elif next((x for x in (o, m, S(p.get("h"))) if x and (W.NO_ONE.match(x) or W.INVERTED.match(x) and W.owner_name(x) != x)), None):
            what = "an owner that is no name, or one written backwards"
        if what:
            out.append((n or o or m or "(no name)", what))
    return out


def parcels(P):
    """[(owner, what)] of the parcels whose mark isn't what publicowner.py makes of their owner's name."""
    Q = {"s": P["s"], "yn": P.get("yn") or {}, "f": [list(f) for f in P["f"]]}
    publicowner.mark(Q)
    return [(P["s"][f[3]], f"marked {f[6:] or 'private'}, by its name {q[6:] or 'private'}") for f, q in zip(P["f"], Q["f"]) if f[6:] != q[6:]]


def load(path):
    if not sitefile.exists(path):
        return None
    return json.loads(sitefile.read_text(path).split("=", 1)[1].rstrip().rstrip(";"))


def main(areas):
    bad = 0
    for a in areas:
        for d in (SITE_DIR, os.environ.get("TABLES_DIR") or "", f"{ROOT}/output"):
            L = load(f"{d}/{a}/land_data.js") if d else None
            if L is not None:
                break
        if L is None:
            print(f"  {a}: no land_data.js here")
            continue
        P = load(f"{d}/{a}/parcels_data.js")
        b, q = broken(L), parcels(P) if P else []
        bad += len(b) + len(q)
        k = lambda f: sum(1 for p in L["f"] if f(p))
        print(f"  {a}: {len(L['f']):,} pieces, {k(lambda p: p.get('x'))} military, {k(lambda p: p['c'] == 2)} tribal, {k(lambda p: p.get('a') == 'XA')} closed; "
              f"{len(P['f']) if P else 0:,} parcels, {sum(len(f) > 6 for f in P['f']) if P else 0:,} of public bodies, bases and tribes; {len(b) + len(q)} that break a rule")
        for what in sorted({x[1] for x in b + q}):
            hit = [x[0] for x in b + q if x[1] == what]
            print(f"    BROKEN {len(hit)} {what}: {'; '.join(dict.fromkeys(hit[:6]))}")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1:] or NAMES) else 0)
