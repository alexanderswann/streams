"""The US Army Corps of Engineers in USGS's place (map_today.js corps(); the overview, 2026-12-30): asked only when USGS sends nothing, one request for all gauges, one wait after whatever comes,
never a gauge that may stand under ice; its readings are said to be its own. Run: python tests/test_corps_stand_in.py"""
import csv, json, os, re, shutil, subprocess, sys, time
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [f"{R}/tools/test_site", f"{R}/scripts"]      # (scripts has another stored.py)
os.environ.setdefault("AREA", "lexington_va")
import stored, todaylive as t
js = open(f"{R}/scripts/map_today.js", encoding="utf-8").read()
cut = lambda a, b: js[js.index(a):js.index(b, js.index(a))]
# the list: by USGS number, so a new map's stretch numbers change nothing; only gauges that passed; the dam gauges among them
L = list(csv.DictReader(open(f"{R}/data/today/corps_gauges.csv")))
assert all(re.fullmatch(r"\d{8,15}", r["site"]) and float(r["within5"]) >= 95 and int(r["days"]) >= 20 and "," not in r["series"] for r in L), L
assert {"02011470", "02011500", "02011800", "02019500", "02024752", "02034000"} <= {r["site"] for r in L} and not {"02013100", "13011000"} & {r["site"] for r in L}
assert {r["office"] for r in L} == {"NAO", "NAB", "LRH", "SAW"}, "an office none of whose gauges was checked at the same quarter hour"
got = t.corps_gauges(f"{R}/data/today/lexington_va.json", ["02011800", "02013100", "09999999"])
assert got == {"o": "NAO", "s": {"02011800": "Gathright DS.Flow.Inst.15Minutes.0.Rev-DCP"}}, got
# one office a map, the one with most of its gauges
got = t.corps_gauges(f"{R}/data/today/lexington_va.json", [r["site"] for r in L])
assert got["o"] == "NAO" and set(got["s"]) == {r["site"] for r in L if r["office"] == "NAO"} and len(got["s"]) == 20, got
assert t.corps_gauges("/nowhere/x.json", ["02011800"]) == {}
# asked for only where USGS's own request came to nothing, and never for a past day
assert "const cw = asof || lat ? {} : await corps();" in js and js.count("CORPS + ") == 1 and js.count("corpsAsk()") == 2 and js.count("await corps()") == 2
look = cut("  function look() {", "  // what is said of the water at the card's head")
assert "if (!flows(S)) { const cw = await corps();" in look and "if (!S.corps) try { localStorage.setItem(GKEY()" in look
if shutil.which("osascript"):
    code = """let area = "x"; const LBLX = () => ({area}), cal = () => 0, halfOf = () => 0, day0 = () => "", console = {warn: () => 0};
      let ice = 0, asof = null, store = {}, asked = [], answer = null, T = 1e12, L = {S: {}};
      const localStorage = {getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = v; }}, iceAt = (c, i) => i === 0 && ice;
      Date.now = () => T;
      const X = {P: {again: 30, old: 36}, D: {cw: {o: "NAO", s: {a: "A.Flow", b: "B.Flow", c: "C.Flow"}}, cell: [0, 0, 1, 10]}, gi: new Map([["a", 0], ["b", 1], ["c", 2]]), g: [{y: 0, x: 0, a: 1}, {y: 0, x: 1, a: 1}, {y: 0, x: 2, a: 1}]};
      class URLSearchParams { constructor(o) { this.o = o; } toString() { return JSON.stringify(this.o); } }
      const json = u => { asked.push(u); if (answer instanceof Error) throw answer; return answer; };
      const q = (id, value, h, code, unit) => ({id, dqu: {"date-time": T - h * 36e5, value, "unit-id": unit || "cfs", "quality-code": code || 0}});
      """ + cut("  const CORPS = ", "  async function wxAsk(day) {").replace("async function corpsAsk", "function corpsAsk").replace("await json(", "json(") + cut("  const byCorps = ", "  const clock = t =>") + """
      const corps = corpsAsk, o = {}, sum = f => Object.entries(f).map(([s, v]) => s + ":" + v[0]).join(), fresh = () => { store = {}; corpsHeld = null; corpsWait = 0; asked = []; };
      answer = [q("A.Flow", 2630, 1, 3), q("B.Flow", 100, 40), q("C.Flow", 50, 1, 5), q("other", 7, 1)];
      o.first = sum(corps()); o.url = asked[0]; T += 10 * 6e4; o.again = sum(corps()); corpsHeld = null; o.reload = sum(corps()); o.n = asked.length; T += 21 * 6e4; corps(); o.later = asked.length;
      fresh(); answer = Object.assign(new Error("answered 429"), {status: 429}); o.busy = sum(corps()); for (let i = 0; i < 20; i++) corps(); corpsHeld = null; corpsWait = 0; area = "y"; corps(); area = "x"; o.nbusy = asked.length; T += 31 * 6e4; corps(); o.nbusy2 = asked.length;
      fresh(); answer = Object.assign(new Error("answered 403"), {status: 403}); corps(); T += 5 * 36e5; corps(); o.n403 = asked.length; T += 20 * 36e5; corps(); o.n403b = asked.length;
      fresh(); answer = [q("A.Flow", 9, 1), q("B.Flow", 8, 1), q("C.Flow", 7, 1, 0, "cms")]; ice = 0.4; o.ice = sum(corps()); o.iceurl = asked[0]; ice = 0;
      fresh(); asof = "2026-06-08"; o.past = sum(corps()); o.npast = asked.length; asof = null; X.D.cw = undefined; o.none = sum(corps()); o.nnone = asked.length;
      o.by = [byCorps({corps: true}), byCorps({corps: false}), byCorps(null)]; o.whose = [{}, {corps: 1}, {corps: 1, kept: 1}].map(S => { L = {S}; return whose(); });
      JSON.stringify(o)"""
    o = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert o["first"] == "a:2630", o["first"]                                          # not one 40 hours old, one marked missing, or one never asked for
    assert o["url"].startswith("https://cwms-data.usace.army.mil/cwms-data/timeseries/recent?") and "A.Flow,B.Flow,C.Flow" in o["url"] and '"office":"NAO"' in o["url"]
    assert o["again"] == o["reload"] == "a:2630" and o["n"] == 1 and o["later"] == 2, o     # one request in half an hour, whatever is tapped or reloaded
    assert o["busy"] == "" and o["nbusy"] == 1 and o["nbusy2"] == 2, o                       # "busy": one wait, on a reload and on another map too
    assert o["n403"] == 1 and o["n403b"] == 2, o                                        # turned away: a day
    assert o["ice"] == "b:8" and "A.Flow" not in o["iceurl"], o                         # a gauge that may stand under ice isn't asked for; nor is another unit believed
    assert o["npast"] == 0 and o["nnone"] == 0 and o["past"] == o["none"] == ""
    assert o["by"] == [", by the Army Corps of Engineers, provisional", "", ""] and o["whose"] == ["USGS (provisional)", "Army Corps of Engineers (provisional)", "USGS, Army Corps of Engineers (provisional)"], o
    # this morning's readings kept from USGS, the Corps' of now laid over them: the newer one of a gauge counts, the rest stay, yesterday's flow stays
    code = "const o = {day: 1, wx: 'w0', flow: {a: [100, 1000, 0, 90], b: [50, 5000, 0, 40], c: [7, 1000, 0, 6]}}; let S = {corps: 1, wx: null, flow: {a: [900, 2000, 0, null, 1], b: [51, 3000, 0, null, 1], d: [3, 2000, 0, null, 1]}};" + \
        cut("          if (S && S.corps) for (const s in S.flow)", " } else if (flows(S)") + " JSON.stringify(S)"
    k = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert k["flow"] == {"a": [900, 2000, 0, 90, 1], "b": [50, 5000, 0, 40], "c": [7, 1000, 0, 6], "d": [3, 2000, 0, None, 1]} and k["kept"] == k["corps"] == 1 and k["wx"] == "w0", k
# a reading of the Corps' counts by its own time beside older ones kept from USGS, and is never kept as USGS's
load = cut("      // no answer, or none from the gauges: the last whole one this phone had", "      digest(S || NONE());")
assert "flows(S) && !S.corps ? null" in load and "else if (flows(S) && !S.corps) localStorage" in load and "by && L.S.kept && !by.corps" in js
# the checks' stored answers know the request
a = stored.answer(f"https://cwms-data.usace.army.mil/cwms-data/timeseries/recent?office=NAO&ts-ids=Gathright%20DS.Flow.Inst.15Minutes.0.Rev-DCP&unit-system=EN", time.time())
assert [q["dqu"]["value"] for q in a if q["id"].startswith("Gathright")] == [2630.0], a
assert stored.answer("https://cwms-data.usace.army.mil/cwms-data/timeseries/recent?ts-ids=Gathright%20DS.Flow.Inst.15Minutes.0.Rev-DCP", time.time()) is None      # no office: no answer
print("the Corps' stand-in: ok")
