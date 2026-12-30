"""The one map in a browser: the front page, into a region, to 3D and back, and out again with no page load, the list and
Back, a saved region with no connection (deploy.sh's check beside pagecheck.py, whose Chrome this uses).
    python onemap_check.py <site folder> [region] [another region]      (default: the two smallest on the front page)
Serves the folder itself (scripts/serve.py, byte ranges), so that it can take the connection away. Exit 1 on a failure."""
import json, os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pagecheck

QUIET = ("ERR_INTERNET", "ERR_CONNECTION", "ERR_FAILED", "Failed to load resource", "Failed to fetch", "Load failed")


class Page(pagecheck.Chrome):
    def __init__(self, w, h):
        super().__init__()
        self.read(1.5)
        t = self.call("Target.createTarget", {"url": "about:blank"})["targetId"]
        self.s = self.call("Target.attachToTarget", {"targetId": t, "flatten": True})["sessionId"]
        for m in ("Runtime.enable", "Page.enable", "Network.enable"):
            self.do(m)
        self.do("Emulation.setDeviceMetricsOverride", {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": w < 768})

    def do(self, method, params=None):
        return self.call(method, params, self.s)

    def js(self, code):
        r = self.do("Runtime.evaluate", {"expression": code, "awaitPromise": True, "returnByValue": True})
        return (r or {}).get("result", {}).get("value")

    def until(self, code, s=40):
        end = time.time() + s
        while time.time() < end:
            if self.js(code):
                return True
            self.read(0.2)
        return False

    def errors(self, offline=False):
        out = []
        for e in self.events:
            p = e.get("params", {})
            if e["method"] == "Runtime.exceptionThrown":
                d = p["exceptionDetails"]
                out.append(((d.get("exception") or {}).get("description") or d.get("text", ""))[:200])
            elif e["method"] == "Runtime.consoleAPICalled" and p.get("type") in ("error", "assert"):
                out.append(" ".join(str(a.get("value", a.get("description", ""))) for a in p.get("args", []))[:200])
        self.events = []
        return [x for x in out if not (offline and (x == "Error" or any(q in x for q in QUIET))) and "server.arcgisonline.com" not in x]      # ("Error": a tile's fetch)


def main():
    site, port = os.path.abspath(sys.argv[1]), 18000 + os.getpid() % 2000
    J = json.loads(re.search(r'id="om-areas">(.*?)</script>', open(f"{site}/index.html", encoding="utf-8").read(), re.S).group(1))
    ks = sys.argv[2:4] or [a["k"] for a in sorted(J["areas"], key=lambda a: a["n"])][:2]
    a, b = ks[0], ks[-1]
    serve = lambda: subprocess.Popen([sys.executable, os.path.join(HERE, "..", "..", "scripts", "serve.py"), str(port), "--bind", "127.0.0.1",
                                      "--directory", site], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    srv, bad, U = serve(), [], f"http://127.0.0.1:{port}/"
    time.sleep(1)
    opened = lambda c, k: c.until(f"!StreamsOne.state().busy && StreamsOne.state().open === {json.dumps(k)}")
    drawn = lambda c, k: c.until(f"StreamsOne.map.getLayer('{k}/streams') && StreamsOne.map.queryRenderedFeatures({{layers: ['{k}/streams', '{k}/streams-lo'].filter(l => StreamsOne.map.getLayer(l))}}).length > 5")
    turns = lambda c, page, tilted, ground=True: (c.js("document.getElementById('to2d').click()"), c.until(
        f"location.pathname.endsWith('/{page}') && !StreamsOne.map.isMoving() && StreamsOne.map.getPitch() {'> 5' if tilted else '=== 0'}"
        f" && !!StreamsOne.map.getTerrain() === {json.dumps(tilted and ground)}"))[1]

    def ok(what, v):
        print(("ok    " if v else "FAIL  ") + what, flush=True)
        if not v:
            bad.append(what)
    try:
        for w, h in pagecheck.SIZES:
            c = Page(w, h)
            say = lambda t, v: ok(f"{w}x{h} {t}", v)
            try:
                c.do("Page.navigate", {"url": U})
                say("the front page draws", c.until("window.StreamsOne && StreamsOne.map && StreamsOne.map.loaded()"))
                c.js("window.__same = 1")
                c.js(f"document.querySelector('.om-a[data-k={a}]').click()")
                say(f"{a} opens from the list", opened(c, a) and drawn(c, a))
                say("its address is its own page's", f"/{a}/stream_map.html#" in (c.js("location.href") or ""))
                c.js("history.back()")
                say("Back comes to the front page", opened(c, None))
                c.js(f"StreamsOne.goTo('{b}')")
                say(f"on to {b}", opened(c, b) and drawn(c, b))
                say("over to 3D in place", turns(c, "stream_map_3d.html", True) and drawn(c, b))
                say("and to 2D", turns(c, "stream_map.html", False) and drawn(c, b))
                c.js("StreamsOne.goTo('*')")
                say("out to the whole country", opened(c, None))
                say("all of it one page, no page load", c.js("window.__same") == 1)
                e = c.errors()
                say("no errors" + "".join("\n        " + x for x in e[:5]), not e)
                if w < 768:                                 # saved, then with no connection
                    c.js(f"StreamsOne.goTo('{a}')"); opened(c, a)
                    c.until("navigator.serviceWorker.controller && document.querySelector('.ofl [data-act=area]')")
                    c.read(1.5)
                    c.js("(document.querySelector('[data-act=anyway]') || {click() {}}).click(); document.querySelector('.ofl [data-act=area]').click()")
                    say(f"{a} saves for offline", c.until(f"StreamsOffline.saved('{a}')", 240))
                    c.errors()
                    srv.kill(); srv.wait()
                    c.do("Network.emulateNetworkConditions", {"offline": True, "latency": 0, "downloadThroughput": -1, "uploadThroughput": -1})
                    c.do("Page.navigate", {"url": U})
                    say("no connection: the front page draws", c.until("window.StreamsOne && StreamsOne.map && StreamsOne.map.loaded()"))
                    c.js(f"document.querySelector('.om-a[data-k={a}]').click()")
                    say(f"no connection: {a} opens", opened(c, a) and drawn(c, a))
                    say("no connection: over to 3D, its terrain not saved", turns(c, "stream_map_3d.html", True, False))
                    c.js("window.__same = 2")
                    c.do("Page.reload")
                    say("no connection: a reload in 3D", c.until("window.__same !== 2 && window.StreamsOne && StreamsOne.state().open") and drawn(c, a))
                    c.js(f"StreamsOne.goTo('{b}')")
                    say(f"no connection: {b}, not saved, says so", b == a or c.until("/isn't saved here/.test((document.querySelector('.ofl-net') || {}).textContent)"))
                    e = c.errors(True)
                    say("no errors" + "".join("\n        " + x for x in e[:5]), not e)
                    srv = serve()
                    time.sleep(1)
            finally:
                c.close()
    finally:
        srv.kill()
    print(f"onemap_check: {'all well' if not bad else f'{len(bad)} failed'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main()
