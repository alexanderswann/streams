"""Load pages in headless Chrome at phone and desktop size and list what went wrong (deploy.sh's page-load check).
    python pagecheck.py <url> [<url> ...]        env SIZES (default "375x812 1440x860"), WAIT (s after load, 10)
For each page and size: uncaught exceptions, console.error / console.assert calls, and failed loads (the browser's
own error log: 404s, blocked requests) of the page's own site. Failed loads of other hosts (basemap tiles, USGS live
flows) are listed apart and don't fail it: they are the network's, not the page's. Only map tiles of another host that
fail in a second load too do. Exit 1 when a page has an error.
The live services (USGS's gauges, the weather) are never asked: stored.py answers in the browser, and a request it has no answer for is an error.
Chrome is driven over --remote-debugging-pipe (DevTools protocol, JSON messages ending in NUL on fds 3 and 4), so no
package is needed; WebGL through SwiftShader. Each run has a fresh profile: nothing of the user's Chrome is read."""
import base64, glob, json, os, re, shutil, subprocess, sys, tempfile, time
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stored  # noqa: E402

CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
SIZES = [tuple(int(v) for v in s.split("x")) for s in os.environ.get("SIZES", "375x812 1440x860").split()]
WAIT = float(os.environ.get("WAIT", "10"))


# MapLibre writes a load that failed to the console too ("pt: AJAXError: Internal Server Error (500): https://...", the class's short name first)
LOAD = re.compile(r"(?:\w+: )?AJAXError: [^\n]*? \(\d+\): (https?://\S+)\s*(?:\n\s+at [^\n]*)*\s*")


def outside(said, own):
    """The other host, where a console.error is nothing but a failed load from there (2026-12-30: one 500 of the elevation tiles stopped a
    deploy); else "". Any other words in it, or a file of the site's own, and it is the page's error."""
    m = LOAD.fullmatch(said)
    host = urlparse(m[1]).netloc if m else ""
    return "" if host == own else host


def judge(load, again=20):
    """load() -> (loaded, errors, other hosts' failures, the hosts whose map tiles failed). Where tiles of another host failed, the page is loaded
    once more: a host that fails both times is gone, not hiccuping, and that is an error (the shading or the basemap would be missing for everybody)."""
    ok, errs, other, lost = load()
    if ok and not errs and lost:
        time.sleep(again)
        ok, errs, more, still = load()
        other = sorted(set(other) | set(more))
        errs = errs + [f"map tiles of {h} failed in two loads of the page, {again} s apart" for h in sorted(set(lost) & set(still))]
    return ok, errs, other


def tidy(where=None, day=86400):
    """Remove the profiles that runs which were killed left behind (five in a day, 1 GB): this check's own, a day old or more, and open in no
    browser (Chrome's lock names its process). Returns what it removed."""
    gone = []
    for d in glob.glob(os.path.join(where or tempfile.gettempdir(), "pagecheck????????")):
        lock = os.path.join(d, "SingletonLock")
        if os.path.islink(d) or not os.path.isdir(d) or os.stat(d).st_uid != os.getuid():
            continue
        if time.time() - max(os.lstat(p).st_mtime for p in [d, *glob.glob(d + "/*"), *([lock] if os.path.islink(lock) else [])]) < day:
            continue
        try:
            os.kill(int(os.readlink(lock).rsplit("-", 1)[1]), 0)         # (still running: it is somebody's)
        except (ProcessLookupError, FileNotFoundError, ValueError, IndexError):
            shutil.rmtree(d, ignore_errors=True)
            gone.append(d)
        except OSError:
            pass
    return gone


class Chrome:
    """live: the live services are asked for real (live_look.py alone); else stored.py answers them. given, unknown: the addresses it had an
    answer for, and those it had none for"""
    def __init__(self, live=False):
        self.live, self.given, self.unknown, self.away = live, [], [], set()
        tidy()
        self.prof = tempfile.mkdtemp(prefix="pagecheck")
        to_c, self.w = os.pipe()           # we write commands, Chrome reads fd 3
        self.r, from_c = os.pipe()         # Chrome writes fd 4, we read

        def fds():
            os.dup2(to_c, 3); os.dup2(from_c, 4)
        self.p = subprocess.Popen([CHROME, "--headless=new", "--remote-debugging-pipe", "--use-angle=swiftshader",
                                   "--enable-unsafe-swiftshader", "--no-first-run", "--no-default-browser-check",
                                   f"--user-data-dir={self.prof}", *([] if live else [stored.ARG]), "about:blank"],
                                  preexec_fn=fds, pass_fds=tuple({3, 4, to_c, from_c}), stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL)
        os.close(to_c); os.close(from_c)
        self.n, self.buf, self.events = 0, b"", []

    def quiet(self, session):
        """This tab's requests to the live services come to paused(), not to the network."""
        if not self.live:
            self.call("Fetch.enable", {"patterns": [{"urlPattern": p} for p in stored.PATTERNS]}, session)

    def paused(self, e):
        """Answer a held request: from what is stored, as a dead line where the tab's connection is off, and not at all where nothing is stored."""
        s, p = e.get("sessionId"), e["params"]
        url, held = p["request"]["url"], {"requestId": p["requestId"]}
        if s in self.away:
            return self.send("Fetch.failRequest", {**held, "errorReason": "InternetDisconnected"}, s)
        got = stored.answer(url)
        (self.unknown if got is None else self.given).append(url)
        if got is None:
            return self.send("Fetch.failRequest", {**held, "errorReason": "BlockedByClient"}, s)
        return self.send("Fetch.fulfillRequest", {**held, "responseCode": 200, "responseHeaders": [{"name": k, "value": v} for k, v in stored.HEAD.items()],
                                                  "body": base64.b64encode(json.dumps(got).encode()).decode()}, s)

    def send(self, method, params=None, session=None):
        if method == "Network.emulateNetworkConditions":        # (an answer from here would reach a tab whose connection is off)
            (self.away.add if params["offline"] else self.away.discard)(session)
        self.n += 1
        m = {"id": self.n, "method": method, "params": params or {}}
        if session:
            m["sessionId"] = session
        os.write(self.w, json.dumps(m).encode() + b"\0")
        return self.n

    def read(self, timeout):
        """Messages until timeout (s); events kept in self.events, replies returned as {id: result}."""
        import select
        out, end = {}, time.time() + timeout
        while time.time() < end:
            ready, _, _ = select.select([self.r], [], [], max(0.0, end - time.time()))
            if not ready:
                break
            chunk = os.read(self.r, 1 << 20)
            if not chunk:
                break
            self.buf += chunk
            while b"\0" in self.buf:
                raw, self.buf = self.buf.split(b"\0", 1)
                m = json.loads(raw)
                if "id" in m:
                    out[m["id"]] = m.get("result", m.get("error"))
                elif m.get("method") == "Fetch.requestPaused":
                    self.paused(m)
                else:
                    self.events.append(m)
        return out

    def call(self, method, params=None, session=None, timeout=30):
        i = self.send(method, params, session)
        end = time.time() + timeout
        while time.time() < end:
            got = self.read(min(1.0, end - time.time()))
            if i in got:
                return got[i]
        raise SystemExit(f"pagecheck: no answer to {method}")

    def close(self):
        try:
            self.send("Browser.close")
            self.p.wait(10)
        except Exception:
            self.p.kill()
        shutil.rmtree(self.prof, ignore_errors=True)


def check(c, url, w, h):
    t = c.call("Target.createTarget", {"url": "about:blank"})["targetId"]
    s = c.call("Target.attachToTarget", {"targetId": t, "flatten": True})["sessionId"]
    for m in ("Runtime.enable", "Log.enable", "Page.enable", "Network.enable"):
        c.call(m, session=s)
    c.quiet(s)
    c.call("Emulation.setDeviceMetricsOverride", {"width": w, "height": h, "deviceScaleFactor": 2 if w < 768 else 1,
                                                 "mobile": w < 768}, session=s)
    if w < 768:
        c.call("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5}, session=s)
    c.events, c.unknown = [], []
    c.call("Page.navigate", {"url": url}, session=s)
    end, loaded = time.time() + 120, None
    while time.time() < end and loaded is None:
        c.read(1.0)
        loaded = next((e for e in c.events if e.get("sessionId") == s and e["method"] == "Page.loadEventFired"), None)
    c.read(WAIT)
    own = urlparse(url).netloc
    errs, other, lost = [f"asks a live service, and stored.py has no answer for it: {u[:200]}" for u in c.unknown], [], set()
    reqs = {}
    for e in c.events:
        if e.get("sessionId") != s:
            continue
        m, p = e["method"], e.get("params", {})
        if m == "Network.requestWillBeSent":
            reqs[p["requestId"]] = p["request"]["url"]
        elif m == "Runtime.exceptionThrown":
            d = p["exceptionDetails"]
            errs.append("uncaught: " + ((d.get("exception") or {}).get("description") or d.get("text", "")).split("\n")[0][:200])
        elif m == "Runtime.consoleAPICalled" and p.get("type") in ("error", "assert"):
            said = " ".join(str(a.get("value", a.get("description", ""))) for a in p.get("args", []))
            host = outside(said, own)
            lost |= {host} - {""}
            (other if host else errs).append("console." + p["type"] + ": " + said[:200])
        elif m == "Log.entryAdded" and p["entry"].get("level") == "error":
            u = p["entry"].get("url") or ""
            if u.endswith("/favicon.ico"):          # the browser's own ask, not the page's
                continue
            (errs if urlparse(u).netloc in ("", own) else other).append(f"{p['entry'].get('source')}: "
                                                                        f"{p['entry'].get('text', '')[:160]} {u[:120]}")
        elif m == "Network.loadingFailed" and not p.get("canceled"):
            u = reqs.get(p["requestId"], "")
            if p.get("errorText") != "net::ERR_ABORTED":
                (errs if urlparse(u).netloc == own else other).append(f"load failed: {p.get('errorText')} {u[:140]}")
    c.call("Target.closeTarget", {"targetId": t})
    return loaded is not None, sorted(set(errs)), sorted(set(other)), lost


def main():
    urls = sys.argv[1:]
    if not urls:
        raise SystemExit(__doc__)
    c, bad = Chrome(), 0
    try:
        c.read(2)
        for u in urls:
            for w, h in SIZES:
                ok, errs, other = judge(lambda: check(c, u, w, h))
                tag = "ok" if ok and not errs else "ERROR"
                bad += tag != "ok"
                print(f"{tag:5s} {w}x{h} {u}" + ("" if ok else " (no load event in 120 s)")
                      + (f": {len(errs)} error(s)" if errs else "") + (f"; {len(other)} other-host failure(s)" if other else ""))
                for x in errs[:8]:
                    print(f"        {x}")
                for x in other[:3]:
                    print(f"        (other host) {x}")
        print(f"live services: asked 0 times; {len(c.given)} request(s) answered from what is stored")
    finally:
        c.close()
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
