"""one phone page with stored answers, for look.py and sweep.py: scenario = as | usual | low | busy | nogauge:<site,...> | day:<yyyy-mm-dd> (the gauges' own daily means of that day, no weather)"""
import sys, subprocess, time, json, os, socket, contextlib
sys.path.insert(0, "/Users/mac/Fishing/.claude/worktrees/live-score-gaps-da149c/tools/test_site")
import stored, quiet
from playwright.sync_api import sync_playwright
H = "/Users/mac/Fishing/local/work.noindex/live-score-gaps"; WT = "/Users/mac/Fishing/.claude/worktrees/live-score-gaps-da149c"


def scene(s, m, site):
    K = json.loads(json.dumps(stored.kept())); G = K["gauges"]
    if s in ("usual", "low", "high2"):
        import gzip
        f = f"{site}/{m}/today_data.js"
        t = open(f).read() if os.path.exists(f) else gzip.open(f + ".gz", "rt").read()
        T = json.JSONDecoder().raw_decode(t, t.index("{"))[0]
        for g in T["g"]:
            q = [g[6][23 * 7 + k] for k in range(7)]
            G.setdefault(g[0], {})["q"] = round(10 ** (g[5] + q[{"usual": 3, "low": 0, "high2": 5}[s]] / 100), 2)
    if s.startswith("day:"):
        import pandas as pd
        q = pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz", dtype={"site_no": str}); q = q[q.date == s[4:]]
        for x, v in zip(q.site_no, q.cfs): G.setdefault(x, {})["q"] = float(v)
    if s.startswith("nogauge:"):
        for x in s[8:].split(","): G.pop(x, None)
    stored._kept = K


AT = {"lexington_va": "37.87,-79.97,10.3", "jackson": "43.6,-110.7,9.5", "central_vt": "43.95,-72.8,9.5"}


@contextlib.contextmanager
def page(site, m, scenario="as", today=False, js=None):
    scene(scenario, m, site)
    k = socket.socket(); k.bind(("127.0.0.1", 0)); port = k.getsockname()[1]; k.close()
    srv = subprocess.Popen(["/Users/mac/miniconda3/bin/python3", f"{WT}/scripts/serve.py", str(port), "--bind", "127.0.0.1", "--directory", site], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try: socket.create_connection(("127.0.0.1", port), .2).close(); break
            except OSError: time.sleep(.05)
        with sync_playwright() as p:
            b = p.chromium.launch(channel="chromium", headless=True, args=["--use-angle=metal", "--ignore-gpu-blocklist", stored.ARG])
            g = b.new_context(viewport={"width": 375, "height": 812}, device_scale_factor=2, has_touch=True, is_mobile=True).new_page(); g.set_default_timeout(int(os.environ.get("WAIT", 45000)))
            g.err = []; g.on("pageerror", lambda e: g.err.append(str(e)[:300])); g.on("console", lambda q: g.err.append(q.text[:200]) if "Today:" in q.text or q.type == "error" else None)
            if scenario == "busy": g.route(lambda u: "usgs.gov" in u, lambda r: r.fulfill(status=429, headers=stored.HEAD, body='{"error":{"code":"OVER_RATE_LIMIT"}}'))
            def html(r):
                x = r.fetch(); t = x.text().replace("O = o; M = o.map;", "O = o; M = o.map; window.__O = o;"); r.fulfill(response=x, body=js(t) if js else t)
            g.route("**/stream_map.html*", html)
            g.goto(f"http://127.0.0.1:{port}/{m}/stream_map.html#{AT[m]}&mode=fish" + ("&when=" + (scenario[4:] if scenario.startswith("day:") else "today") if today else ""), wait_until="domcontentloaded")
            try: g.wait_for_function("()=>window.__O&&window.troutToday&&window.streamFilter")
            except Exception: print("PAGE DIDN'T START", g.err[:5], g.evaluate("[!!window.__O,!!window.troutToday,!!window.streamFilter,document.title]")); raise
            try:
                if today: g.wait_for_function("()=>troutToday.core.L&&(troutToday.core.L.byDrain||0)")
            except Exception: print("PAGE ERRORS", g.err[:5]); raise
            yield g
            b.close()
    finally: srv.terminate()


def quietly(g, ms=6000):          # the map is drawn: nothing left to load
    g.evaluate("ms=>new Promise(f=>{const M=__O.map;let d=0;const e=()=>{if(!d){d=1;f(1)}};M.once('idle',e);M.triggerRepaint();setTimeout(e,ms)})", ms)
