"""The states' phone tests beside the carriers' claims (signaltests.py, map_coverage.js): which round is the newest, what a source's rows
become, what the page is given, how the tests check the layer, and the card's own words.
Run: .venv/bin/python tests/test_signal_tests.py"""
import contextlib, io, json, os, shutil, subprocess, sys, tempfile
import pandas as pd, shapely
os.environ.setdefault("AREA", "central_vt")
SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, SCRIPTS)
import signaltests as S

# ---- rounds ----
assert S.when("VT", "202425") == "2024–25" and S.when("CA", "winter-2026") == "winter 2026"
assert sorted(["fall-2025", "winter-2026", "spring-2025"], key=S._key("CA")) == ["spring-2025", "fall-2025", "winter-2026"]

# ---- rows: the carriers a phone can have ----
raw = pd.DataFrame([(44.0, -72.8, "att", 3, 5), (44.0, -72.8, "firstnet", 5, 5), (44.0, -72.8, "combined", 9, 15), (44.0, -72.8, "tmobile", 0, 2),
                    (None, -72.8, "att", 1, 1), (44.0, -72.8, "verizon", 0, 0)], columns=S.COLS)
t = S.tidy(raw)
assert list(zip(t.carrier, t.ok, t.n)) == [("AT&T", 3, 5), ("T-Mobile", 0, 2)]
assert set(S.tidy(raw.assign(carrier=["AT&T", "T-Mobile", "T-Mobile LTE", "Verizon", "AT&T", "AT&T"])).carrier) == {"AT&T", "T-Mobile", "Verizon"}


# ---- a finished coverage_data.js: a square each, the tests inside and outside it ----
def enc(pts):
    """11e_coverage.py's enc(), of [(lon, lat), ...]"""
    out, la0, lo0 = [], 0, 0
    for lo, la in pts:
        la1, lo1 = round(la * 1e4), round(lo * 1e4)
        for v in (la1 - la0, lo1 - lo0):
            v = ~(v << 1) if v < 0 else v << 1
            while v >= 0x20:
                out.append(chr((0x20 | (v & 0x1f)) + 63))
                v >>= 5
            out.append(chr(v + 63))
        la0, lo0 = la1, lo1
    return "".join(out)


sq = lambda x0, y0, x1, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
west, whole = [[enc(sq(-73, 44, -72.9, 44.1))]], [[enc(sq(-73, 44, -72.8, 44.1)), enc(sq(-72.86, 44.04, -72.84, 44.06))]]
assert S._ring(west[0][0]) == sq(-73, 44, -72.9, 44.1)
assert abs(S.shape(whole).area - (0.02 - 0.0004)) < 1e-9
pts = pd.DataFrame([(44.05, -72.95, "AT&T", 60, 80), (44.05, -72.85, "AT&T", 20, 100), (44.051, -72.95, "Verizon", 10, 60), (44.05, -72.85, "Verizon", 40, 60),
                    (44.05, -72.0, "AT&T", 1, 1)], columns=S.COLS)
R = [S.Round("VT", "202425", pts)]
outline = shapely.box(-73, 44, -72.8, 44.1)
cell = dict(v=1, asof="Jun 30, 2026", c=[dict(n="Verizon", id="v", p=99, r=whole), dict(n="AT&T", id="a", p=50, r=west), dict(n="VTel", id="t", p=1, r=west)],
            any=dict(p=99, r=whole))
with tempfile.TemporaryDirectory() as d:
    p = f"{d}/coverage_data.js"
    write = lambda: open(p, "w").write("window.CELL=" + json.dumps(cell) + ";\n")
    read = lambda: json.loads(open(p).read()[12:].rstrip().rstrip(";"))
    S.table = lambda states: []
    write(); before = open(p).read(); S.add(p, {"PA"}, outline)
    assert open(p).read() == before                                      # a state with no tests: not a byte changed
    S.table = lambda states: R
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        S.add(p, {"VT"}, outline)
    got = read()
    T = got["tests"]
    assert len(T) == 1 and (T[0]["who"], T[0]["what"], T[0]["when"], T[0]["c"]) == ("Vermont", "test calls", "2024–25", ["Verizon", "AT&T"])
    assert sorted(T[0]["p"]) == [[440500, -729500, 0, 0, 60, 80], [440500, -728500, 40, 60, 20, 100], [440510, -729500, 10, 60, 0, 0]]
    assert T[0]["chk"] == [[[10, 60], [40, 60]], [[60, 80], [20, 100]]]        # (Verizon's second place lies in its hole)
    assert {k: got[k] for k in cell} == cell                             # the claims themselves: untouched
    assert "WARNING: Verizon" in log.getvalue() and "  AT&T: worked inside its claimed coverage 75 % of 80, outside it 20 % of 100" in log.getvalue()
    with contextlib.redirect_stdout(io.StringIO()):
        S.add(p, {"VT"}, outline)
    assert read() == got                                                 # a second run changes nothing

# ---- the card's words and the key's (map_coverage.js, as the page runs it) ----
JS = open(f"{SCRIPTS}/map_coverage.js", encoding="utf-8").read()
assert "Signal here (FCC, outdoors)" not in JS
if shutil.which("osascript"):          # (a Mac's; the Linux builder has none)
    page = """const window = {addEventListener() {}, innerHeight: 800, CELL: %s}, H = {}, legend = {q: null, html: "", querySelector() { return this.q; },
      insertAdjacentHTML(w, h) { this.q = {style: {}, innerHTML: "", querySelectorAll: () => []}; }};
    const document = {getElementById: i => i === "shell-keys" ? legend : null, querySelector: () => null, querySelectorAll: () => []};
    %s
    const src = {setData() {}};
    window.cellMaplibre({addSource() {}, addLayer() {}, getLayer: () => 1, getSource: () => src, getLayoutProperty: () => "visible", on(e, f) { H[e] = f; }}, {lbl: {cell: 1}});
    H.render(); window.cellNote({lat: 1, lng: 1});
    const say = (lat, lng, full) => window.cellNote({lat, lng}, full).replace(/<br>/g, "|").replace(/<[^>]*>/g, "");
    JSON.stringify([say(44.052, -72.952), say(44.05, -72.85), say(44.09, -72.99), say(44.052, -72.952, true)]);""" % (json.dumps(got), JS)
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", page], capture_output=True, text=True, timeout=60)
    near, east, none, full = json.loads(r.stdout or r.stderr)
    assert near == ("📶 Signal here, as the carriers claim it (FCC, outdoors): Verizon 4G · AT&amp;T 4G · VTel 4G|"
                    "Test calls that worked within a mile: Verizon 10 of 60 · AT&amp;T 60 of 80 (Vermont, 2024–25)"), near
    assert east.endswith("Verizon none · AT&amp;T none · VTel none|Test calls that worked within a mile: Verizon 40 of 60 · AT&amp;T 20 of 100 (Vermont, 2024–25)"), east
    assert "|" not in none and "Test calls" not in none                 # no test near: no line
    assert "60 of 80" in full and "The carriers' models, not a measurement" in full
print("ok: rounds, carriers, the page's tests, the check of the layer, the card's words")
