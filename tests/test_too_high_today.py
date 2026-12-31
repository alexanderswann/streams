"""Too high to fish today (the user, 2026-12-30: "Yes, both red"): where a gauge on the river says that the water is high for the date and dangerous to wade, the map's line is
solid red and wider, and the card says "too high to fish" with the low number in a red box; the same number on the map, the card and in the list, where such a river stands last.
What is only estimated, not known, as high as every June, or rising but not high yet: words, no red line. Run: python tests/test_too_high_today.py. (With the pages: tools/today_test/gaps/samenum.py)"""
import json, os, re, shutil, subprocess
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
page = lambda f: open(f"{S}/{f}", encoding="utf-8").read()
cut = lambda s, a, b: s[s.index(a):s.index(b, s.index(a))]
t, h, m, f = page("map_today.js"), page("map3d.html"), page("map_list.js"), page("map_filter.js")
card = cut(t, "  function html(p, id, stocked) {", "  // ---- the day's gauges before anything is tapped")

# one number: nothing but fishes() reaches the map, the card's box and sum, and the list
assert "Math.round(fishes(R) * 10) / 10" in cut(t, "  async function paint() {", "  // before today's numbers are in") and "score * fishes(R) / 100" in t and t.count("Math.round(fishes(R))") == 2 and "v * fishes(R) * off / 100" in t
assert "R.rating" not in re.sub(r"mayBeHot\(R\) && R\.rating >= 35", "", card), "the card's number not by fishes()"
assert '"too high to fish"' in card and '"qh"' in card and card.index("unk ? \"not known\"") < card.index('"too high to fish"')
# the map: before every other colour, not on land closed to the public; wider than the best creek (4.0), not only red; the key says it
assert 'highV = () => ["all", ["!", ["has", "shut"]], troutToday.highX]' in h and '["case", highV(), troutToday.HIGHCOL, noneV(), NONECOL,' in h and '["case", highV(), ["max", 5, ["+", 1.2, WO]], wX(calV())]' in h and '["case", highV(), 1, noneV(),' in h
assert 'Too high ${asof ? "that day" : "today"}, by the gauge on the river. Wading is dangerous there, so it gets at most ${CAP}% of its score.' in t and "${reds}${dots}" in t
reds = {x.lower() for x in re.findall(r"#[0-9a-fA-F]{6}\b", page("map_routes.js") + h)}
col = re.search(r'const HIGHCOL = "(#\w{6})"', t).group(1)
assert col not in reds, "the red of a way in or a closure"
# every state is set anew with each reading
assert len(re.findall(r'setFeatureState\(\{source: "streams", id: i\}, \{td: [^}]*hi: ', t)) == 3 and t.count('{source: "streams", id: i}, {td:') == 3
assert "usual score" in f and 'addEventListener("today-scores"' in f       # the filter goes by the usual score and says so

if shutil.which("osascript"):       # (a Mac's; the Linux builder has none)
    run = lambda js: json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60, check=True).stdout)
    part = cut(t, "  const tooHigh = R =>", "  // big water: a reach whose usual flow")
    js = """const X = {P: {high: [[2, 1], [3, 0.8], [5, 0.5], [15, 0.1]]}}, K = () => ({lin: (c, v) => { if (v <= c[0][0]) return c[0][1]; for (let i = 1; i < c.length; i++) if (v <= c[i][0]) { const [a, b] = [c[i - 1], c[i]]; return a[1] + (b[1] - a[1]) * (v - a[0]) / (b[0] - a[0]); } return c[c.length - 1][1]; }}),
        halfOf = () => 23, bigAt = i => i === 9 ? 2 : 0, wadeRisk = R => R.risk; let V = null; const riverOf = () => V;
      """ + part + """
      const own = (ratio, risk, o) => { V = null; return tooHigh({i: 1, mine: {}, ratio, risk, rise: 0, ...o}); }, by = (ratio, risk, warn, o) => { V = {R: {ratio, risk, rise: 0}, warn}; return tooHigh({i: 1, src: "river", held: true, risk: 0, ratio: 1, ...o}); };
      JSON.stringify([[own(5, 2), own(5, 1), own(1.1, 2), own(1.4, 2, {rise: 0.3}), own(5, 0, {i: 9}), own(5, 2, {unk: 2})], [by(5, 2, 0), by(5, 1, 0), by(1.1, 2, 0), by(5, 2, 1), by(5, 2, 0, {unk: 1})], (V = null, tooHigh({i: 1, src: "near", ratio: 8, risk: 2})), tooHigh(null), [21, 14.2, 3.7].map(rating => fishes({i: 1, mine: {}, ratio: 5, risk: 2, rating})), [fishes({i: 1, mine: {}, ratio: 5, risk: 1, rating: 40}), fishes({i: 1, src: "near", ratio: 8, risk: 2, rating: 40})]])"""
    got = run(js)
    #        high and dangerous; high, with care; June's usual; rising only; big water; an old reading
    assert got[0] == [True, False, False, False, True, False], got[0]
    #        by the river's gauge the same; one that only warns says nothing of this stretch; not known
    assert got[1] == [True, False, False, False, False], got[1]
    assert got[2:4] == [False, False], got                                  # an estimate: words, no red
    # the cap: no more than 14 %, less stays; a river that isn't too high, or only by an estimate, has its own sum
    assert got[4] == [14, 14, 3.7] and got[5] == [40, 40], got
    # the card's sum: score x percent is the number shown, for every whole score, and always under 15
    words = cut(t, "  function sumWords(p, R, stocked) {", "  const gaugeName")
    got = run("const window = {}, fishes = () => 14, X = {P: {out: 1}};\n" + words + " JSON.stringify(Array.from({length: 101}, (_, v) => sumWords({fs: v}, {h: 0}, false)))")
    for v, w in enumerate(got):
        a, b, c = map(int, re.fullmatch(r"Fish score (\d+) × (\d+)% = <b>(\d+)</b> today", w).groups())
        assert a == v and b == 14 and c == int(v * 14 / 100 + 0.5) < 15, w
    # the list: last, however it is sorted; a creek's other stretch stands for it; marked
    got = run("""const F = [{fs: 90}, {fs: 40}, {fs: 80}, {fs: 50}, {fs: 95}].map(p => ({properties: p})), LEAST = 15, bad = [0, 2, 4], window = {troutToday: {on: () => true, high: i => bad.includes(i), scored: (s, i) => bad.includes(i) ? s * 0.9 : s / 2}},
      troutToday = window.troutToday, ground = () => 0, inside = () => true; let live, blank, sort;
      const C = [{e: "a", r: [{id: 0}, {id: 1}]}, {e: "b", r: [{id: 2}]}, {e: "c", r: [{id: 3}]}, {e: "d", r: [{id: 4}]}];
      """ + cut(m, "  const drive = r =>", "  // the creeks a filter lets some stretch of through") + """
      F.forEach((q, i) => q.properties.dm = [1, 9, 2, 8, 3][i]);
      JSON.stringify(["best", "close", "size"].map(s => (sort = s, rank().map(x => [x.c.e, x.r.id, x.no]))))""")
    end = [["b", 2, 1], ["d", 4, 1]]
    assert got[0] == [["c", 3, 0], ["a", 1, 0], ["d", 4, 1], ["b", 2, 1]] and got[1] == [["c", 3, 0], ["a", 1, 0], *end], got
    assert [x[0] for x in got[2]][:2] == ["c", "a"], got
assert "Too high to fish ${T.day()" in m and "x.no ? T.HIGHCOL" in m
print("too high today: ok")
