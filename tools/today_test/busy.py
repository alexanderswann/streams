"""The page against a USGS that says "busy" (planted here; nothing goes out): python busy.py <a built map's page> <its map3d_data.js>. Whichever of the three
askers hears it first (a gauge's card, a creek's card, "How is it today?"), the two others and a reload ask USGS nothing more, and each says so."""
import json, os, sys
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "test_site"))
import stored  # noqa: E402  (no check asks the live services)
U, DATA = sys.argv[1:3]
s = open(DATA, encoding="utf-8").read()
F = [f["properties"] for f in json.JSONDecoder().raw_decode(s, s.index("{"))[0]["streams"]["features"]]
gauge = next(g for g in json.JSONDecoder().raw_decode(s, s.index('"gauge_list":') + 13)[0] if g[0][0].isdigit() and g[4] is not None)
L = sorted((f for f in F if f.get("n") and 5 < f["a"] * .386 < 60 and f.get("shut") is None), key=lambda f: -f["fs"])[:12:2]
WORDS, bad = "No live reading just now: USGS is busy. Asked again after", []


def ok(what, v, more=""):
    print(("ok    " if v else "FAIL  ") + what, more, flush=True)
    if not v:
        bad.append(what)


with sync_playwright() as p:
    b = p.chromium.launch(channel="chromium", headless=True, args=["--use-angle=metal", "--ignore-gpu-blocklist", stored.ARG])
    for first in ("the gauge's card", "a creek's card", "How is it today?"):
        c = b.new_context(viewport={"width": 375, "height": 812}, has_touch=True, is_mobile=True, service_workers="block")
        g, usgs, wx, errs = c.new_page(), [], [], []
        g.set_default_timeout(40000)
        g.on("pageerror", lambda e: errs.append(str(e)[:200]))

        def answer(r):
            u = r.request.url
            (usgs if "usgs.gov" in u else wx).append(u)
            r.fulfill(status=429, headers=stored.HEAD, body="{}") if "usgs.gov" in u else r.fulfill(status=200, headers=stored.HEAD, body=json.dumps(stored.answer(u)))
        c.route(lambda u: stored.is_live(u), answer)
        text = lambda q: g.evaluate("q => [...document.querySelectorAll(q)].map(e => e.innerText.replace(/\\s+/g, ' ')).join(' | ')", q)
        pop = ".maplibregl-popup-content"

        def load(h):
            g.goto("about:blank")
            g.goto(U + h, wait_until="domcontentloaded")
            g.wait_for_function("window.troutToday && window.gaugeLive && window.StreamsOne && StreamsOne.map && StreamsOne.map.loaded()")
            g.wait_for_timeout(2500)

        def the_gauge():
            load(f"#{gauge[2]},{gauge[3]},13&on=gauges&gauge={gauge[0]}")
            g.wait_for_timeout(2500)
            return text(pop)

        def creek(k, new=True):
            f = L[k]
            if new:
                load(f"#{f['y']},{f['x']},15")
            q = g.evaluate("([x, y]) => { document.querySelectorAll('.maplibregl-popup-close-button').forEach(e => e.click()); const p = StreamsOne.map.project([x, y]); return [p.x, p.y]; }", [f["x"], f["y"]])
            g.touchscreen.tap(*q)
            g.wait_for_timeout(3000)
            return text(pop)

        def today():
            g.evaluate("document.querySelector('.td-ask button').click()")
            g.wait_for_timeout(3000)
            return text(".td-box")
        # the first asker hears it
        if first == "How is it today?":
            load("#mode=fish")
            g.evaluate("troutToday.set(true)")
            g.wait_for_timeout(3500)
            key = g.evaluate("troutToday.key().replace(/<[^>]*>/g, '')")
            ok(f"{first} first: the key says so", WORDS in key and "So high or low water doesn't show" in key, key[-330:])
        else:
            t = the_gauge() if first == "the gauge's card" else creek(0)
            ok(f"{first} first: it says so", WORDS in t, t[max(0, t.find(WORDS) - 10):][:190])
        n = len(usgs)
        # (those that went out side by side before the first answer: the readings, and the daily numbers 40 gauges at a time)
        most = g.evaluate("(X => X ? 1 + Math.ceil(X.g.length / 40) + Math.ceil(X.w.length / 40) : 2)(troutToday.core.X)")
        ok(f"{first} first: it asked, and only it", 1 <= n <= max(2, most), f"{n} request(s), at most {max(2, most)}")
        # the others, each on a page loaded anew, and an "Update" tapped five times
        t = the_gauge()
        ok("   then the gauge's card", len(usgs) == n and WORDS in t, t[max(0, t.find(gauge[1][:12])):][:260])
        t = creek(1)
        ok("   then a creek's card: high water isn't known", len(usgs) == n and WORDS in t and "We can't say whether the water is high: look before you wade." in t)
        rows = g.evaluate("[...document.querySelectorAll('.sq')].map(e => [e.dataset.q, e.querySelector('.sq-a').innerText.replace(/\\s+/g, ' ')])")
        ok("   its rows are the usual ones", len(rows) == 4, str(dict(rows).get("season")))
        t = today()
        ok("   then 'How is it today?' on it", len(usgs) == n and WORDS in t and "We can't say whether the water is high." in t, t[:330])
        m = len(wx)
        for _ in range(5):
            g.evaluate("troutToday.again()")
            g.wait_for_timeout(500)
        ok("   'Update' five times: nobody is asked", len(usgs) == n and len(wx) == m, f"(the weather, a service of its own: {m} before)")
        ok("   no page errors", not errs, str(errs[:2]))
        c.close()
    b.close()
print("busy:", f"{len(bad)} FAILED" if bad else "all well")
sys.exit(1 if bad else 0)
