"""The one map in a browser: the front page, into a region, to 3D and back, and out again with no page load, the list and
Back, a saved region with no connection; a region this browser never opened, with the connection gone and back, and with
each of its files failing once or always; a region not saved beside a saved one (deploy.sh's check beside pagecheck.py, whose Chrome this uses).
    python onemap_check.py <site folder> [region] [another region]      (default: the two smallest on the front page)
Serves the folder itself (scripts/serve.py, byte ranges), so that it can take the connection away. Exit 1 on a failure."""
import functools, http.server, json, os, re, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "scripts")]
import pagecheck, serve as serve_py

QUIET = ("ERR_INTERNET", "ERR_CONNECTION", "ERR_FAILED", "Failed to load resource", "Failed to fetch", "Load failed")


class Faulty(serve_py.Handler):
    """The site from a server that fails as told: rule(path) gives None, 503, "drop" (the line goes dead) or
    "hang" (no answer comes, a bar of signal and no data)."""
    max_age, rule, asked, gate = 0, None, [], threading.Event()             # (0: every request comes to the server)

    def do_GET(self):
        p = self.path.split("?")[0].lstrip("/")
        Faulty.asked.append(self.path.lstrip("/"))
        how = Faulty.rule and Faulty.rule(p)
        if how == "drop":
            self.close_connection = True
            return self.connection.shutdown(2)
        if how == "hang":
            Faulty.gate.wait(90)
            return None
        return self.send_error(how) if how else super().do_GET()

    def log_message(self, *a):
        pass


class Page(pagecheck.Chrome):
    def __init__(self, w, h):
        super().__init__()
        self.read(1.5)
        self.size = (w, h)
        self.profile = self.t = None
        self.open({})

    def fresh(self):
        """A browser that was never here: a new profile's page, the last one closed."""
        self.call("Target.disposeBrowserContext", {"browserContextId": self.profile}) if self.profile else self.call("Target.closeTarget", {"targetId": self.t})
        self.profile = self.call("Target.createBrowserContext")["browserContextId"]
        self.open({"browserContextId": self.profile})

    # (the first page is in the browser's own profile: what a visit leaves is kept on disk there; a profile made here keeps it
    # in memory, and lets go of it when that runs short)
    def open(self, where):
        w, h = self.size
        t = self.t = self.call("Target.createTarget", {"url": "about:blank", **where})["targetId"]
        self.s = self.call("Target.attachToTarget", {"targetId": t, "flatten": True})["sessionId"]
        for m in ("Runtime.enable", "Page.enable", "Network.enable"):
            self.do(m)
        self.quiet(self.s)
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
    # (a browser may keep the files 10 minutes, as GitHub Pages lets it: a region seen before opens from that with no connection)
    serve = lambda: subprocess.Popen([sys.executable, os.path.join(HERE, "..", "..", "scripts", "serve.py"), str(port), "--bind", "127.0.0.1",
                                      "--directory", site, "--max-age", "600"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    srv, bad, U = serve(), [], f"http://127.0.0.1:{port}/"
    time.sleep(1)
    opened = lambda c, k: c.until(f"!StreamsOne.state().busy && StreamsOne.state().open === {json.dumps(k)}")
    drawn = lambda c, k: c.until(f"StreamsOne.map.getLayer('{k}/streams') && StreamsOne.map.queryRenderedFeatures({{layers: ['{k}/streams', '{k}/streams-lo'].filter(l => StreamsOne.map.getLayer(l))}}).length > 5")
    turns = lambda c, page, tilted, ground=True: (c.js("document.getElementById('to2d').click()"), c.until(
        f"location.pathname.endsWith('/{page}') && !StreamsOne.map.isMoving() && StreamsOne.map.getPitch() {'> 5' if tilted else '=== 0'}"
        f" && !!StreamsOne.map.getTerrain() === {json.dumps(tilted and ground)}"))[1]

    # by hand: the map moved there, not a link or the menu
    move = lambda c, x, y, z: c.js(f"void StreamsOne.map.jumpTo({{center: [{x}, {y}], zoom: {z}}})")
    mid = lambda k: next(((x["v"][0] + x["v"][2]) / 2, (x["v"][1] + x["v"][3]) / 2) for x in J["areas"] if x["k"] == k)
    # as far in as the region just fits, or that many zooms farther out (a small one on a wide screen opens later, a large one sooner)
    into = lambda c, k, out=0: c.js("(m => { const b = m.cameraForBounds([[%s, %s], [%s, %s]]); m.jumpTo({center: b.center, zoom: b.zoom - %s}); })(StreamsOne.map)"
                                    % (*next(x["v"] for x in J["areas"] if x["k"] == k), out))
    whole = lambda c: c.until("StreamsOne.map.loaded() && StreamsOne.map.getLayer('om-area') && StreamsOne.map.queryRenderedFeatures({layers: ['om-area']}).length > 0") and c.js(
        "(m => { const w = m.getContainer().clientWidth, h = m.getContainer().clientHeight, at = b => m.queryRenderedFeatures(b, {layers: ['om-area']}).map(f => f.properties.t);"
        # over an edge, or under the phone's bar and round buttons
        " const under = [...document.querySelectorAll('#om-top, #om-fabs')].map(e => e.getBoundingClientRect()).filter(r => r.width).flatMap(r => at([[r.left, r.top], [r.right, r.bottom]]));"
        " return [...at([[-40, 0], [1, h]]), ...at([[w - 1, 0], [w + 40, h]]), ...at([[0, -40], [w, 1]]), ...under].join(', '); })(StreamsOne.map)")

    # the regions without a name on the first map. Few regions: none. Many on a phone: not all names go in; those left out come
    # as the map is moved in on them, before the region opens
    named = "[...new Set(StreamsOne.map.queryRenderedFeatures({layers: ['om-area']}).map(f => f.properties.a))]"
    def nameless(c):
        none = [k for k in (x["k"] for x in J["areas"]) if k not in c.js(named)]
        if len(J["areas"]) <= 6 or not none:
            return none, ""
        still = []
        for k in none:
            into(c, k, 0.75)
            c.until("StreamsOne.map.loaded() && !StreamsOne.map.isMoving()")
            if not c.until(f"{named}.includes({json.dumps(k)})", 5):
                still.append(k)
        c.js("history.replaceState(null, '', location.pathname)")
        return still, f" (or, for {len(none)} of {len(J['areas'])}, as the map is moved in)"

    line, name = "((document.getElementById('om-shut') || {}).innerText || '')", {x["k"]: x["t"] for x in J["areas"]}
    # the line says that a region (the one under the middle first, others in view after it) isn't saved
    unsaved = lambda k: f"({line}.startsWith({json.dumps(name[k])}) && /n't saved: /.test({line}))"
    # the country on the screen, no region's page or white sheet over it, and the line with its button
    stands = lambda c, said: c.until(f"!StreamsOne.state().busy && !StreamsOne.state().open && {line}.includes({json.dumps(said)}) && /Try again/.test({line})", 30) and c.js(
        "(m => m.loaded() || m.isStyleLoaded())(StreamsOne.map) && StreamsOne.map.queryRenderedFeatures({layers: ['om-river', '~%s/streams', '~%s/streams-lo'].filter(l => StreamsOne.map.getLayer(l))}).length > 0" % (b, b) +
        " && !(e => e && getComputedStyle(e).display !== 'none')(document.getElementById('err')) && !/stream_map/.test(location.pathname)")
    front = lambda c, U: c.do("Page.navigate", {"url": U}) and c.read(1) or c.until("window.StreamsOne && StreamsOne.map && StreamsOne.map.loaded()")

    def never(c, say, srv):
        """A region this browser never opened: the connection goes on the front page, the map is moved in, it comes back."""
        c.errors()
        c.fresh()
        front(c, U)
        c.js("(e => e && e.offsetParent && e.click())(document.querySelector('.om-tomap'))")
        into(c, b, 2.5)
        c.read(2)
        was = c.js("location.hash")
        srv.kill(); srv.wait()
        c.do("Network.emulateNetworkConditions", {"offline": True, "latency": 0, "downloadThroughput": -1, "uploadThroughput": -1})
        c.read(1)
        into(c, b)
        lost = c.until(unsaved(b), 15)
        c.read(5)
        c.errors()
        srv = serve()
        time.sleep(1)
        c.do("Network.emulateNetworkConditions", {"offline": False, "latency": 0, "downloadThroughput": -1, "uploadThroughput": -1})
        say(f"{b}, never opened in this browser, opens once the connection is back", lost and opened(c, b) and drawn(c, b) and c.until("!document.getElementById('om-shut')", 10))
        c.js("history.back()")                      # (where the map stood over it, shut, is no place to come back to: it would open again)
        gone = opened(c, None) and c.until("!StreamsOne.map.isMoving()")
        c.read(4)
        say("    and Back from there comes to the country where it was, and stays", gone and c.js("!StreamsOne.state().open && !StreamsOne.state().busy") and c.js("location.hash") == was)
        return srv

    # two regions next to each other, the smallest such pair: a and b where they are
    box = {x["k"]: x["v"] for x in J["areas"]}
    apart = lambda p, q: max(p[0] - q[2], q[0] - p[2], p[1] - q[3], q[1] - p[3])
    small = [x["k"] for x in sorted(J["areas"], key=lambda x: x["n"])]
    two = next((t for t in [(a, b)] + [(x, y) for i, y in enumerate(small) for x in small[:i]] if t[0] != t[1] and apart(box[t[0]], box[t[1]]) < 0.3), None)

    def beside(c, say):
        """A region that isn't saved at the side of the screen, the saved one next to it open: the line and the panel say so."""
        F, u = faulty()
        net = lambda on: c.do("Network.emulateNetworkConditions", {"offline": not on, "latency": 0, "downloadThroughput": -1, "uploadThroughput": -1})
        try:
            for (x, y), how, t in ((two, "drop", "no connection"), (two[::-1], "hang", "a bar of signal, no data")):
                Faulty.rule = None
                Faulty.gate.clear()
                c.fresh()
                front(c, u)
                c.js(f"StreamsOne.goTo('{x}')")
                opened(c, x)
                c.until("navigator.serviceWorker.controller && document.querySelector('.ofl [data-act=area]')")
                c.read(1.5)
                c.js("(document.querySelector('[data-act=anyway]') || {click() {}}).click(); document.querySelector('.ofl [data-act=area]').click()")
                saved = c.until(f"StreamsOffline.saved('{x}')", 240)
                Faulty.rule = lambda p: how
                c.do("Network.setBlockedURLs", {"urls": ["*server.arcgisonline.com*", "*api.waterdata.usgs.gov*"]})
                if how == "drop":
                    net(False)
                c.do("Page.navigate", {"url": f"{u}{x}/stream_map.html"})
                c.read(3)
                up = opened(c, x) and c.until("StreamsOne.state().areas > 0") and drawn(c, x)
                # half of each: the map's middle between the two, on the saved one's side
                (x0, y0), (x1, y1) = mid(x), mid(y)
                z = c.js("(m => m.cameraForBounds([[%s, %s], [%s, %s]], {padding: 20}).zoom)(StreamsOne.map)" % (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
                move(c, x0 * .55 + x1 * .45, y0 * .55 + y1 * .45, z)
                says = c.until(f"({line}.includes({json.dumps(name[y])}) || /more maps here/.test({line})) && /n't saved: /.test({line})", 20) and name[x] not in c.js(line)
                c.read(3)
                say(f"{t}: {y}, not saved, at the side of {x}: the line says so, nothing says 'all creeks shown'", saved and up and says and c.js(f"/n't saved/.test({line})")
                    and not c.js("/all creeks shown/.test(document.body.innerText)"))
                into(c, x, -2)
                say(f"{t}: and not where {x} fills the screen", c.until("!document.getElementById('om-shut')", 15) and c.js("!StreamsOne.missing()"))
                move(c, x0 * .55 + x1 * .45, y0 * .55 + y1 * .45, z)
                again = c.until(f"/n't saved/.test({line})", 15)
                Faulty.rule = None
                Faulty.gate.set()
                c.do("Network.setBlockedURLs", {"urls": ["*api.waterdata.usgs.gov*"]})
                net(True)
                c.js("(e => e && e.click())(document.querySelector('#om-shut button'))")
                say(f"{t}: gone, and {y}'s creeks drawn, once it is back", again and c.until(f"!document.getElementById('om-shut') && ['{y}/streams', '~{y}/streams'].some(l => StreamsOne.map.getLayer(l))", 40)
                    and c.until("StreamsOne.map.loaded() && !StreamsOne.missing()", 20))
                c.errors()
        finally:
            Faulty.rule = None
            Faulty.gate.set()
            F.shutdown()
            F.server_close()

    def faulty():
        F = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Faulty, directory=site))
        F.daemon_threads = True
        F.handle_error = lambda *a: None               # (a page that left before its answer was through)
        threading.Thread(target=F.serve_forever, daemon=True).start()
        return F, f"http://127.0.0.1:{F.server_address[1]}/"

    def faults(c, say, all_):
        """The connection there, and a file of the region's doesn't come: once (each of them), or always (one at a time)."""
        F, u = faulty()
        try:
            for how, t in ((503, "answered 503"), ("drop", "dropped")):
                Faulty.rule = None
                c.fresh()
                front(c, u)
                c.read(1)
                seen = set()
                Faulty.asked.clear()
                Faulty.rule = lambda p: None if p in seen or not p.startswith(f"{b}/") and "lib/" not in p else (seen.add(p), how)[1]
                c.js(f"StreamsOne.goTo('{b}')")
                say(f"{b} opens with each file's first request {t}", opened(c, b) and drawn(c, b) and len(seen) > 3)
            files = [f"{b}/map3d_core.js.gz", f"{b}/map.pmtiles", f"{b}/stream_map.html"] + sorted({p.split("?")[0] for p in Faulty.asked if p.startswith("lib/") and f"?one-map={b}" in p})
            for f in files if all_ else files[:1]:
                Faulty.rule = None
                c.fresh()                                    # (what came is kept: each from the start)
                front(c, u)
                c.read(1)
                Faulty.rule = lambda p: 503 if p == f or p + ".gz" == f else None
                c.js(f"StreamsOne.goTo('{b}')")
                say(f"{f} never comes: the country map, and a line with 'Try again'", stands(c, "didn't open"))
                Faulty.rule = None
                c.js("document.querySelector('#om-shut button').click()")
                say("    and that opens it once the file is there", opened(c, b) and drawn(c, b) and c.until("!document.getElementById('om-shut')", 10))
            # by its own address: what its page itself needs
            for f in ([f"{b}/map3d_core.js.gz"] + sorted({s.split("?")[0] for s in re.findall(r'<script src="\.\./(lib/[^"]+)"', open(f"{site}/{b}/stream_map.html", encoding="utf-8").read())})) if all_ else []:
                c.fresh()
                Faulty.rule = lambda p: 503 if p == f or p + ".gz" == f else None
                c.do("Page.navigate", {"url": f"{u}{b}/stream_map.html"})
                c.read(1)
                if f.startswith(b):
                    say(f"its own page without {f}: the country map, and a line with 'Try again'", c.until("!/stream_map/.test(location.pathname)", 20) and stands(c, "didn't open"))
                    continue
                say(f"its own page without {f}: says so, with 'Try again'", c.until("(e => e && getComputedStyle(e).display === 'block' && /Try again/.test(e.innerText))(document.getElementById('err'))", 15))
            c.errors()
        finally:
            Faulty.rule = None
            F.shutdown()
            F.server_close()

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
                for w1, h1 in ((w, h), (320, 568)) if w < 768 else ((w, h),):        # the smallest phone too
                    if w1 != w:
                        c.do("Emulation.setDeviceMetricsOverride", {"width": w1, "height": h1, "deviceScaleFactor": 1, "mobile": True})
                        c.do("Page.reload")
                        c.read(1)
                    cut = whole(c)
                    say(f"every name on the first map whole at {w1} px" + (f": {cut or 'none is drawn'}" if cut != "" else ""), cut == "")
                    none, how = nameless(c)
                    say(f"every region has its name at {w1} px" + how + (f": {', '.join(none)} has none" if none else ""), not none)
                if w < 768:
                    c.do("Emulation.setDeviceMetricsOverride", {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": True})
                c.do("Page.navigate", {"url": "about:blank"})
                c.read(0.5)
                c.do("Page.navigate", {"url": U})
                c.read(1)
                c.until("window.StreamsOne && StreamsOne.map && StreamsOne.map.loaded()")
                c.js("window.__same = 1")
                c.js(f"document.querySelector('.om-a[data-k={a}]').click()")
                say(f"{a} opens from the list", opened(c, a) and drawn(c, a))
                say("its address is its own page's", f"/{a}/stream_map.html#" in (c.js("location.href") or ""))
                c.js("history.back()")
                say("Back comes to the front page", opened(c, None))
                # into a region by moving the map alone: one step, and Back brings the country back where it was
                c.js("(e => e && e.offsetParent && e.click())(document.querySelector('.om-tomap'))")
                into(c, a, 2.5)
                c.read(1.5)
                c.js("history.pushState(null, '', location.href)")      # (what Forward had goes, so that the length counts steps)
                was, n = c.js("location.hash"), c.js("history.length")
                into(c, a)
                say(f"{a} opens as the map is moved into it", opened(c, a) and drawn(c, a))
                n1 = c.js("history.length")
                if b != a:
                    into(c, b)
                    say(f"and {b} from there", opened(c, b) and drawn(c, b))
                say(f"one step for the first, none for the next ({n}, {n1}, {c.js('history.length')})", n1 == n + 1 and c.js("history.length") == n1)
                c.js("history.back()")
                say("Back brings the country back where it was", opened(c, None) and c.until("!StreamsOne.map.isMoving()") and not c.read(1)
                    and c.js("location.hash") == was and "stream_map" not in c.js("location.pathname"))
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
                    if b != a:                              # (the other region seen by its own address too, not saved)
                        c.do("Page.navigate", {"url": f"{U}{b}/stream_map.html"})
                        c.read(1)
                        c.until("window.StreamsOne && StreamsOne.state().open && StreamsOne.state().areas > 0")
                        c.read(2)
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
                    say("no connection: a reload in 3D", c.until("window.__same !== 2 && window.StreamsOne && StreamsOne.state().open && StreamsOne.state().areas > 0") and drawn(c, a))
                    c.js(f"StreamsOne.goTo('{b}')")
                    say(f"no connection: {b}, not saved, says so", b == a or c.until(f"{unsaved(b)} || /isn't saved/.test((document.querySelector('.ofl-net') || {{}}).textContent)"))
                    if b != a:                              # next door the first one's panel is still there, farther off the front page's: neither says all is shown
                        c.until("StreamsOne.map.loaded() && !StreamsOne.map.isMoving() && (StreamsOne.missing() || !StreamsOne.state().open)", 10)
                        say(f"no connection: nothing says 'all creeks shown' over {b}", not c.js("/all creeks shown/.test(document.body.innerText)"))
                        shut = unsaved(b)
                        lasts = c.until(shut, 10)
                        for z in (9.5, 11.5):               # closer in, and after the passing notes have gone
                            move(c, *mid(b), z)
                            c.read(5)
                            lasts = lasts and c.js(shut)
                        say(f"no connection: a line over {b} stays and says so", lasts)
                        into(c, a)
                        back = opened(c, a) and c.until(f"!{line}.includes({json.dumps(name[a])})", 10)
                        into(c, a, -2)                      # (closer in: a neighbor that isn't saved is out of view too)
                        say(f"no connection: gone again over {a}", back and c.until("!document.getElementById('om-shut')", 15))
                    # its page by its address: the browser may have it from the visit above, with some of its creeks
                    c.do("Page.navigate", {"url": f"{U}{b}/stream_map.html"})
                    c.read(2)
                    if b != a:
                        c.until("window.StreamsOne && StreamsOne.state().open", 15)
                        move(c, *mid(b), 12.5)
                        lost = c.until("StreamsOne.missing()", 15)
                        say(f"no connection: {b} from an earlier visit: the line, and no 'all creeks shown'", lost
                            and c.until(unsaved(b), 10)
                            and not c.js("/all creeks shown/.test(document.body.innerText)") and c.js("/creeks missing here/.test(document.body.innerText)"))
                    e = c.errors(True)
                    say("no errors" + "".join("\n        " + x for x in e[:5]), not e)
                    if b != a:                              # and it opens by itself once the connection is back
                        c.do("Page.navigate", {"url": U})
                        c.read(1)
                        c.until("window.StreamsOne && StreamsOne.map && StreamsOne.map.loaded()")
                        c.js(f"StreamsOne.goTo('{b}')")
                        lost = c.until(unsaved(b), 15)
                    srv = serve()
                    time.sleep(1)
                    if b != a:
                        c.do("Network.emulateNetworkConditions", {"offline": False, "latency": 0, "downloadThroughput": -1, "uploadThroughput": -1})
                        say(f"the connection is back: {b} opens by itself", lost and opened(c, b) and drawn(c, b) and c.until("!document.getElementById('om-shut')", 10))
                srv = never(c, say, srv)
                faults(c, say, w < 768)
                if two:
                    beside(c, say)
            finally:
                print(f"      live services: asked 0 times; {len(c.given)} request(s) answered from what is stored")
                say("every request to a live service had a stored answer" + "".join(f": not {u[:160]}" for u in c.unknown[:2]), not c.unknown)
                c.close()
    finally:
        srv.kill()
    print(f"onemap_check: {'all well' if not bad else f'{len(bad)} failed'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main()
