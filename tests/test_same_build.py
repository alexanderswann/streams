"""A page and its data files are one build (2026-12-31): the files name a creek by its line number, and a page left open over a publish
took the new today_data.js: 62 % of Vermont's creeks in dangerous water lost that warning to another creek's.
  - weblib.pack writes each file's mark into the pages, the same when written again; a map packed before keeps its pages;
  - in a browser, against a server that lets it keep files for 10 minutes as GitHub Pages does: a page open when the site changes
    never runs the new build's file and loads itself again; a page loaded right after a visit to the old build gets its own
    files, not the browser's copy; where the site has no file of the page's build at all it reloads once, says so, and stops;
    pages without marks load as before."""
import contextlib, functools, hashlib, http.server, io, json, os, shutil, sys, tempfile, threading, time
here = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(here, "..")
sys.path[:0] = [os.path.join(ROOT, "scripts"), os.path.join(ROOT, "tools", "test_site")]
import weblib

PAGE = """<!DOCTYPE html><html><head><script src="../lib/streams/load.js"></script></head><body><script>
var PAGE = "%s", RAN = [];
function note(f) { const a = JSON.parse(localStorage.getItem("ran") || "[]"); a.push(PAGE + ":" + f); localStorage.setItem("ran", JSON.stringify(a)); }
localStorage.setItem("loads", +(localStorage.getItem("loads") || 0) + 1);
StreamsLoad(["map3d_core.js"], () => { window.UP = 1; });
</script></body></html>"""


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(text if isinstance(text, bytes) else text.encode())


def build(site, n):
    """one publish: build n of the map aa"""
    put(f"{site}/lib/streams/load.js", open(f"{ROOT}/scripts/web/lib/streams/load.js").read())
    put(f"{site}/aa/stream_map.html", PAGE % n)
    for f in ("map3d_core.js", "today_data.js"):
        put(f"{site}/aa/{f}", f'note("{f[:5]}{n}");')
    put(f"{site}/aa/map.pmtiles", bytes(range(256)) * 80 + n.encode())       # alike in its first 16 KB
    with contextlib.redirect_stdout(io.StringIO()):
        weblib.pack(site)


def test_marks():
    with tempfile.TemporaryDirectory() as t:
        build(t, "1")
        page = open(f"{t}/aa/stream_map.html").read()
        m = json.loads(page.split('type="application/json">')[1].split("</script>")[0])
        assert set(m) == {"map3d_core.js.gz", "today_data.js.gz", "map.pmtiles"}
        z = open(f"{t}/aa/today_data.js.gz", "rb").read()
        assert m["today_data.js.gz"] == hashlib.sha256(z).hexdigest()[:16]
        whole = open(f"{t}/aa/map.pmtiles", "rb").read()
        assert m["map.pmtiles"] == hashlib.sha256(whole[:16384]).hexdigest()[:16] + hashlib.sha256(whole).hexdigest()[:8]
        assert page.index('id="streams-files"') < page.index("lib/streams/load.js?v="), "the marks come before the code that reads them"
        weblib.marks(t, "aa")
        assert open(f"{t}/aa/stream_map.html").read() == page, "written again it is the same"
        # the check before a publish: a file changed after the marks were written would never be run
        sys.path.insert(0, f"{ROOT}/audit/scripts")
        import site_files
        wrong = lambda: [x for x in site_files.problems(t) if "says its" in x]
        assert wrong() == []
        put(f"{t}/aa/today_data.js.gz", weblib.gz_bytes(b"other"))
        assert len(wrong()) == 1 and "today_data.js.gz" in wrong()[0], wrong()
        put(f"{t}/aa/today_data.js.gz", z)
        put(f"{t}/aa/new_data.js", "1"); assert len(wrong()) == 1 and "new_data.js isn't one" in wrong()[0], wrong(); os.remove(f"{t}/aa/new_data.js")
        put(f"{t}/aa/stream_map.html", PAGE % "1")
        assert wrong() == [] and len([x for x in site_files.problems(t, strict=True) if "no marks" in x]) == 1
        put(f"{t}/aa/stream_map.html", page)
        # a map packed before, its page without marks: left as it is
        put(f"{t}/bb/stream_map.html", PAGE % "0"); put(f"{t}/bb/index.js.gz", weblib.gz_bytes(b"1"))
        with contextlib.redirect_stdout(io.StringIO()):
            weblib.pack(t)
        assert open(f"{t}/bb/stream_map.html").read() == PAGE % "0"


class Site(http.server.SimpleHTTPRequestHandler):
    root = [""]

    def translate_path(self, p):
        return self.root[0] + p.split("?")[0]

    def end_headers(self):
        self.send_header("Cache-Control", "max-age=600")
        super().end_headers()

    def log_message(self, *a):
        pass


def test_browser():
    import pagecheck
    if not os.path.exists(pagecheck.CHROME):
        print("  no Chrome here: the browser part is left out"); return
    with tempfile.TemporaryDirectory() as t:
        for n in "123":
            build(f"{t}/s{n}", n)
        shutil.copy(f"{t}/s2/aa/today_data.js.gz", f"{t}/s3/aa/today_data.js.gz")       # build 3: the site never has its page's own file
        shutil.copytree(f"{t}/s1", f"{t}/s0"); put(f"{t}/s0/aa/stream_map.html", PAGE % "0")      # a page without marks
        for n in "0123":                    # (made in the same second, the server would call the next build's page unchanged)
            for d, _, fs in os.walk(f"{t}/s{n}"):
                for f in fs:
                    os.utime(f"{d}/{f}", (1.7e9 + 1000 * int(n),) * 2)
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{srv.server_port}/aa/stream_map.html"

        class Quick(pagecheck.Chrome):
            def call(self, method, params=None, session=None, timeout=30):
                """the answer as soon as it is there (pagecheck's own waits out its second each time: 2.3 minutes for this file)"""
                i, end = self.send(method, params, session), time.time() + timeout
                while time.time() < end:
                    got = self.read(0.01)
                    if i in got:
                        return got[i]
                raise SystemExit(f"no answer to {method}")
        c = Quick()
        try:
            t0 = c.call("Target.createTarget", {"url": "about:blank"})["targetId"]
            s = c.call("Target.attachToTarget", {"targetId": t0, "flatten": True})["sessionId"]
            js = lambda x: ((c.call("Runtime.evaluate", {"expression": x, "returnByValue": True, "awaitPromise": True}, s) or {}).get("result") or {}).get("value")

            def until(x, n=15):
                end = time.time() + n
                while time.time() < end:
                    if js(x):
                        return True
                    c.read(0.1)
                return False
            ran = lambda: json.loads(js("localStorage.getItem('ran')") or "[]")
            tap = "StreamsLoad.script('today_data.js').then(() => 'ran', e => 'not run')"

            def visit(n):
                Site.root[0] = f"{t}/s{n}"
                c.call("Network.enable", {}, s); c.call("Network.clearBrowserCache", {}, s)
                c.call("Page.navigate", {"url": url}, s)
                assert until(f"window.UP && PAGE === '{n}'"), f"the page of build {n} is up"
            visit("1"); assert js(tap) == "ran"
            # open while the site changes: the file isn't run, and the page is the new build's soon after, with its own files
            js("localStorage.clear()"); visit("1"); js("localStorage.clear()")
            Site.root[0] = f"{t}/s2"
            c.call("Network.enable", {}, s); c.call("Network.clearBrowserCache", {}, s)
            assert js(tap) in ("not run", None), "another build's file"
            assert until("window.UP && PAGE === '2'"), "the page loaded itself again"
            assert js(tap) == "ran" and all(x[0] == x[-1] for x in ran()), ran()
            # a visit to build 1, then the page of build 2 within the browser's 10 minutes
            visit("1"); js(tap); js("localStorage.clear()"); Site.root[0] = f"{t}/s2"
            c.call("Page.reload", {}, s)
            assert until("window.UP && PAGE === '2'") and js(tap) == "ran"
            assert ran() == ["2:map3d2", "2:today2"], ran()
            # no file of its own on the site: loaded again once, then words with a button, and never the wrong file
            visit("3"); js("localStorage.clear()"); js(tap)
            assert until("PAGE === '3' && localStorage.getItem('loads') === '1' && window.UP"), "once more by itself"
            assert js(tap) == "not run" and until("!!document.querySelector('[role=alert] button')", 5)
            c.read(1.2)
            assert js("localStorage.getItem('loads')") == "1", "and not again"
            assert not [x for x in ran() if "today" in x], ran()
            visit("0"); assert js(tap) == "ran", "a page without marks loads its files as before"
            # words being written are never lost: with a field in use, not empty, or changed in a closed panel it is left to a tap
            visit("1"); js("localStorage.clear(); sessionStorage.clear(); StreamsLoad.hold('log', () => true); 1"); Site.root[0] = f"{t}/s2"
            assert js(tap) in ("not run", None); c.read(1); assert js("PAGE") == "1" and js("!!document.querySelector('[role=alert] button')"), "a trip begun in a closed panel"
            for field, held in (('<textarea>brook trout by the bridge</textarea>', 1), ('<input value="Bridge pool">', 1), ('<input type="date" value="2026-12-31">', 1),
                                ('<div hidden><input id="x" value="old"></div>', 1), ('<input id="f">', 1), ('<div hidden><input value="old"></div>', 0), ('<input><input type="checkbox" checked>', 0)):
                visit("1"); js("localStorage.clear(); sessionStorage.clear()")
                js(f"document.body.insertAdjacentHTML('beforeend', {json.dumps(field)}); if (window.x) x.value = 'new'; if (window.f) f.focus(); 1")
                Site.root[0] = f"{t}/s2"
                assert js(tap) in ("not run", None), field
                if held:
                    c.read(1)              # (it would load again after 0.4 s)
                    assert js("PAGE") == "1" and js("!!document.querySelector('[role=alert] button')") and "Finish what you are doing" in js("document.querySelector('[role=alert]').textContent"), field
                    js("document.querySelector('[role=alert] button').click()")
                assert until("window.UP && PAGE === '2'"), field
        finally:
            c.close(); srv.shutdown()


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
