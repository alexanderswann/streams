"""A private road's card (map_places.js road; map3d.html): whose road it is comes first, and nothing on it reads as "drive in"
(2026-12-30: 911 private roads in Vermont read "Graded dirt: car OK when dry"). Every other road reads as before."""
import json, os, re, shutil, subprocess
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
page, js = open(f"{S}/map3d.html").read(), open(f"{S}/map_places.js").read()
WORD = dict(re.findall(r'^      "?(\w+)"?: \["([^"]+)", "#', page[page.index("    ROAD = {"):page.index("    if (D.roads) {")], re.M))
assert set(WORD) == {"paved", "graded", "high_clearance", "4wd", "bike", "dirt", "closed"}, WORD
PRIVATE, TOWN = "a private road on Vermont's road map", "a class 4 town road: public, not kept up in winter and often rough"
cases = [dict(c="graded", pv=1, ln=PRIVATE), dict(c="paved", pv=1, ln=PRIVATE), dict(c="high_clearance", pv=1), dict(c="bike", pv=1, ln=PRIVATE), dict(c="bike", pv=2),
         dict(c="graded", ln="on public land, but " + PRIVATE), dict(c="bike", ln="on public land, but " + PRIVATE), dict(c="closed", pv=2, ln="military land, no public access"),
         dict(c="graded", ln=TOWN), dict(c="paved"), dict(c="dirt", pv=1, ln="given up as a road by its town: it may be private now")]
if shutil.which("osascript"):       # (a Mac's; the Linux builder has none)
    run = "var window = globalThis;\n" + js + f"\nJSON.stringify({json.dumps(cases)}.map(p => placeSay.road(p, ({json.dumps(WORD)})[p.c])))"
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", run], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-400:]
    got = [(x["t"], x.get("more"), bool(x.get("told"))) for x in json.loads(r.stdout)]
    up = lambda s: s[0].upper() + s[1:]
    ask = " · ask its owner before you use it"
    assert got == [(up(PRIVATE), "Graded dirt" + ask, True), (up(PRIVATE), "Paved" + ask, True), ("Private road", "Rough dirt" + ask, False), ("Closed to cars, private", None, False),
                   ("Closed to cars, no bikes by its keeper's list", None, False), ("On public land, but " + PRIVATE, "Graded dirt", True), ("On public land, but " + PRIVATE, "Closed to cars", True),
                   (WORD["closed"], None, False), (WORD["graded"], None, False), (WORD["paved"], None, False), ("Given up as a road by its town: it may be private now", "Dirt road, condition unknown" + ask, True)], got
    for c, g in zip(cases, got):
        if c.get("pv") or "private" in c.get("ln", ""): assert not re.search(r"car OK|any car|bikes usually|high clearance|4WD", " ".join(filter(None, g[:2]))), (c, g)
    # the map draws as private (fainter) just the roads whose card says so
    said = [bool(re.search("private", g[0], re.I)) for g in got]
    drawn = json.loads(re.search(r"const MINE = (\[.*\]);", page)[1])
    def ev(x, p):
        if not isinstance(x, list): return x
        op, *a = x
        if op == "get": return p.get(a[0])
        a = [ev(v, p) for v in a]
        return {"any": lambda: any(a), "==": lambda: a[0] == a[1], "in": lambda: a[0] in a[1], "downcase": lambda: a[0].lower(), "coalesce": lambda: next((v for v in a if v is not None), None)}[op]()
    assert [ev(drawn, c) for c in cases] == said and 3 < sum(said) < len(said), said
assert page.count('["case", MINE, ') == 3 and re.search(r'g\[0\] === "roads" \? `<div class="gl">[^`]*private[^`]*others can be private too', page)
card = page[page.index('if (id.startsWith("road-core-")) {'):]; card = card[:card.index("\n      }\n")]
assert "placeSay.road(p, ROAD[p.c][0])" in card and "p.ln && !say.told" in card and card.index("say.t") < card.index("say.more") < card.index("p.sf")
print("road_card: ok")
