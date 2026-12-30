#!/usr/bin/env python3
"""The fish score's breakdown in the stream popups against the score shown, on every drawn reach of every map.

Each reach carries fx (06_map.py fs_parts): the terms scoring.score() combines. The popups (scripts/map_score.js)
multiply them out as score() does and show each one's points; this recomputes every reach's score from its fx two ways
and compares it with the fs the map shows:
  python  an implementation of its own here, from score()'s formula (README "Fish score")
  page    scripts/map_score.js itself, run by macOS's JavaScriptCore (jsc, the engine of Safari on the iPhone) on each
          map's map3d_data.js; it also builds every reach's popup line, so a breakdown that throws is caught too
The stocked-trout score (stocked.py, 2026-12-01) the same way, where a reach has one: its sx rebuilt here and by
map_score.js's ssParts against ss (stocked_* columns).
A mismatch is a reach whose rebuilt score, rounded (a half to the even number, as numpy rounds), isn't fs; a reach
drawn without fx is counted apart. Table: <AUDIT_TABLES>/fish_breakdown.csv (one row per map), and the mismatches,
if any, in fish_breakdown_mismatches.csv.
    SITE_DIR=<folder with <area>/map3d_data.js> python audit/scripts/fish_breakdown_check.py [area ...]
"""
import csv, json, os, subprocess, sys, tempfile
import sitefile                          # map3d_data.js plain or as the site keeps it (.gz, since 2026-11-25)

ROOT = "/Users/mac/Fishing"
SITE_DIR = os.environ.get("SITE_DIR", f"{ROOT}/publish/streams-site/docs")
TABLES = os.environ.get("AUDIT_TABLES", f"{ROOT}/audit/tables")
SCORE_JS = os.environ.get("SCORE_JS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts",
                                                   "map_score.js"))
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc"
CLASS_LIFT = {"blue": 0.5, "A": 0.5, "I": 0.5, "red": 0.25, "II": 0.25}       # the part of what is left to 100 a state's class closes
clip = lambda v: min(max(v, 0.0), 1.0)


def rebuilt(p):
    """The score from fx, as scoring.score() computes it (same operations, same order); None without fx."""
    fx = p.get("fx")
    if not isinstance(fx, str) or p.get("gr") is None:
        return None
    t = fx.split(" ")
    val = lambda v, fill: fill if v == "-" else float(v)
    W, S, wt, cp, sp, am, bm = float(t[0]), float(t[1]), val(t[2], None), val(t[3], 0.0), val(t[4], 20.0), val(t[6], 0.0), val(t[7], 0.0)
    nn, gr = (0.0 if t[5] == "-" else int(t[5]) / 100), float(p["gr"])
    B = H = T = CH = K = AC = NO = BA = 1.0
    C, tw, tm, brook, deep, seen, cls = None, False, False, False, 0.0, 1.0, 0.0
    for k in t[8:]:
        if k == "t": T = 1.2
        elif k == "b": brook = True        # wild brook trout water: gradient best to 12 % (scoring.BROOK_GRAD_TOP)
        elif k in ("c", "d", "u"): CH = 0.2   # a built channel: by name, NHD's canal areas, buried (channels.py)
        elif k == "x": K = 0.5
        elif k == "a": AC = 0.2           # measured acid water (scoring.acid_factor, chemistry.py)
        elif k[0] == "n": NO = 0.7        # a survey took every fish, no trout on record (scoring.none_factor)
        elif k == "f": BA = 1.2           # native trout above a waterfall (scoring.barrier_factor)
        elif k == "e": BA = 0.5           # above a waterfall, no trout on record there (the same; off: BARRIER_EMPTY_ON)
        elif k == "w": tw = True
        elif k == "m": tm = True                    # its own summer water measured: the temperature shown counts
        elif k[0] == "B": B = float(k[1:])
        elif k[0] == "H": H = float(k[1:])
        elif k[0] == "C": C = float(k[1:])
        elif k[0] == "G": gr = float(k[1:])
        elif k[0] == "N": nn = float(k[1:])
        elif k[0] == "P": deep = float(k[1:])   # deep water as cover, where it beats the shade (scoring.deep_cover)
        elif k[0] == "S": seen = float(k[1:])   # shade and slope on a big stream (scoring.RIVER_SCORE)
        elif k[0] == "L": cls = CLASS_LIFT[k[1:]]     # the state's class of trout water (the same)
    shade = clip((1 - (1 - sp / 100) * (1 - 0.8 * clip(cp / 100))) / 0.45)
    north, cover = clip((nn + 0.15) / 0.30), max(shade, deep)
    c1 = C if C is not None else 1.0 if tw and not tm else clip((25 - wt) / 5)
    thermal = 0.5 * c1 + 0.35 * cover + 0.15 * north if seen >= 1 else (1 - 0.5 * seen) * c1 + seen * 0.35 * cover + seen * 0.15 * north
    grad = clip(1 - max(max(1 - gr, gr - (12 if brook else 8)), 0.0) / 10)
    remote = clip((am + bm) / 120)
    x = 100 * W * (0.30 * S + 0.30 * thermal + 0.15 * grad + 0.25 * remote) * B * T * H * CH * K * AC * NO * BA
    x = min(max(x, 0.0), 100.0)
    return x + (100 - x) * (cls * W * B * H * CH * K * AC * NO * min(BA, 1.0))


def rebuilt_ss(p):
    """The stocked score from sx, as stocked.combine() computes it; None without one."""
    sx = p.get("sx")
    if p.get("ss") is None or not isinstance(sx, str):
        return None
    t = sx.split(" ")
    Q, Tm, S, Wd = (float(v) for v in t[:4])
    CH = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"
    hs = set()
    for r in filter(None, t[5].split(",")):
        a, b = CH.index(r[0]), CH.index(r[1])
        while True:
            hs.add(a)
            if a == b:
                break
            a = (a + 1) % 24
    dh, B = "D" in t[7:], next((float(k[1:]) for k in t[7:] if k[0] == "B"), 1.0)
    F = next((float(k[1:]) for k in t[7:] if k[0] == "F"), 1.0)            # the stocking amount (stocked.AMOUNT)
    x = 100 * Q * (0.35 * Tm + 0.20 * min(len(hs) / 16, 1.0) + 0.25 * S + 0.20 * Wd) * (1.2 if dh else 1.0) * F * B
    return min(max(x, 0.0), 100.0)


DRIVER = r"""
var D = window.MAP3D, out = {n: 0, nofx: 0, bad: [], ties: 0, capped: 0, rows: 0, ss: 0, ssbad: []};
["streams", "streams_lake"].forEach(function (k) {
  ((D[k] || {}).features || []).forEach(function (f, i) {
    var p = f.properties; out.n++;
    if (p.ss != null) {
      out.ss++;
      var q = ssParts(p);
      if (!q || q.score !== p.ss || ssRow(p).indexOf("fsb") < 0) out.ssbad.push([k, i, p.ss, q ? q.score : null]);
    }
    var r = fsParts(p);
    if (!r) { out.nofx++; return; }
    if (fsRow(p).indexOf("fsb") < 0) out.bad.push([k, i, p.fs, "no breakdown drawn"]);
    out.rows++;
    if (r.score !== p.fs) out.bad.push([k, i, p.fs, r.score, r.x]);
    if (r.x * 2 === Math.round(r.x * 2) && r.x % 1 !== 0) out.ties++;
    if (r.raw > 100) out.capped++;
  });
});
print(JSON.stringify(out));
"""


def page_check(path):
    """map_score.js under jsc on one map3d_data.js: counts and mismatches, or None where jsc isn't there."""
    if not os.path.exists(JSC):
        return None
    with tempfile.TemporaryDirectory() as d:
        open(f"{d}/pre.js", "w").write("var window = this;\n")
        open(f"{d}/drv.js", "w").write(DRIVER)
        r = subprocess.run([JSC, f"{d}/pre.js", sitefile.plain(path, d), SCORE_JS, f"{d}/drv.js"], capture_output=True, text=True)
    if r.returncode or not r.stdout.strip():
        raise SystemExit(f"jsc failed on {path}: {r.stderr[-500:]}")
    return json.loads(r.stdout.strip().splitlines()[-1])


def main(areas):
    os.makedirs(TABLES, exist_ok=True)
    rows, bad = [], []
    for a in areas:
        path = f"{SITE_DIR}/{a}/map3d_data.js"
        if not sitefile.exists(path):
            continue
        s = sitefile.read_text(path)
        d = json.loads(s[s.index("{"):s.rindex("}") + 1])
        n = nofx = mis = ties = capped = nss = mss = 0
        size = 0
        for k in ("streams", "streams_lake"):
            for i, f in enumerate((d.get(k) or {}).get("features", [])):
                p = f["properties"]
                n += 1
                y = rebuilt_ss(p)
                if p.get("ss") is not None:
                    nss += 1
                    if y is None or round(y) != p["ss"]:
                        mss += 1
                        bad.append(dict(area=a, layer=k, i=i, name=p.get("n"), fs=p["ss"], rebuilt=y, fx=p.get("sx"), how="python stocked"))
                x = rebuilt(p)
                if x is None:
                    nofx += 1
                    continue
                size += len(json.dumps(p["fx"])) + len(',"fx":')
                if round(x) != p["fs"]:
                    mis += 1
                    bad.append(dict(area=a, layer=k, i=i, name=p.get("n"), fs=p["fs"], rebuilt=round(x, 4), fx=p["fx"], how="python"))
                ties += x * 2 == round(x * 2) and x % 1 != 0
                capped += x >= 100
        pg = page_check(path)
        if pg:
            for b in pg["bad"]:
                bad.append(dict(area=a, layer=b[0], i=b[1], name=None, fs=b[2], rebuilt=b[3] if len(b) > 3 else None,
                                fx=None, how="page"))
            for b in pg.get("ssbad", []):
                bad.append(dict(area=a, layer=b[0], i=b[1], name=None, fs=b[2], rebuilt=b[3], fx=None, how="page stocked"))
        rows.append(dict(area=a, reaches=n, without_fx=nofx, mismatch_python=mis,
                         mismatch_page="" if pg is None else len(pg["bad"]), exact_halves=ties, at_cap=capped,
                         fx_mb=round(size / 1e6, 3), stocked=nss, stocked_mismatch_python=mss,
                         stocked_mismatch_page="" if pg is None else len(pg.get("ssbad", []))))
        print(f"{a:16s} {n:6d} drawn reaches, {nofx} without fx; mismatches: python {mis}, page "
              f"{'(no jsc)' if pg is None else len(pg['bad'])}; exact halves {ties}; at the cap {capped}; fx {size / 1e6:.2f} MB; "
              f"stocked {nss}, mismatches python {mss}, page {'(no jsc)' if pg is None else len(pg.get('ssbad', []))}")
    with open(f"{TABLES}/fish_breakdown.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["area"])
        w.writeheader()
        w.writerows(rows)
    if bad:
        with open(f"{TABLES}/fish_breakdown_mismatches.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(bad[0]))
            w.writeheader()
            w.writerows(bad)
    tot = lambda c: sum(r[c] for r in rows if r[c] != "")
    print(f"ALL {tot('reaches')} drawn reaches on {len(rows)} maps; without fx {tot('without_fx')}; mismatches python "
          f"{tot('mismatch_python')}, page {tot('mismatch_page')}; fx {tot('fx_mb'):.2f} MB")
    return 1 if bad or tot("without_fx") else 0


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(a for a in os.listdir(SITE_DIR) if sitefile.exists(f"{SITE_DIR}/{a}/map3d_data.js"))
    sys.exit(main(names))
