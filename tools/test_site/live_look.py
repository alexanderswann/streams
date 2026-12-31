"""The one look of a deploy that asks the live services for real, so that a changed service is noticed (every other check: stored.py): one map, one
creek's card, "How is it today?" on it. It says what each service answered and fails nothing.
    python live_look.py <a map's page> <a file that remembers>
Where a service said "busy" (429), that is remembered, and no deploy of the same day looks again."""
import collections
import json
import os
import sys
import time
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pagecheck  # noqa: E402
import stored  # noqa: E402

FIND = """(() => { const m = StreamsOne.map, c = m.getContainer().getBoundingClientRect(), L = m.getStyle().layers.filter(l => /(^|\\/)streams$/.test(l.id)).map(l => l.id);
  if (!L.length || !m.loaded()) return null;
  for (let r = 20; r < 170; r += 15) for (let a = 0; a < 6.3; a += .4) { const p = [c.width / 2 + r * Math.cos(a), c.height * .45 + r * Math.sin(a)];
    if (m.queryRenderedFeatures(p, {layers: L}).length) return [p[0] + c.left, p[1] + c.top]; } return null; })()"""


def said(status):
    return "busy" if status == 429 else "ok" if status == 200 else str(status or "no answer")


def main():
    url, file = sys.argv[1:3]
    today = time.strftime("%Y-%m-%d")
    old = json.load(open(file)) if os.path.exists(file) else {}
    if old.get("day") == today and "busy" in old.get("said", {}).values():
        print(f"live look: none, the live services said busy today ({', '.join(k for k, v in old['said'].items() if v == 'busy')})")
        return
    c, got = pagecheck.Chrome(live=True), collections.OrderedDict()

    def note():
        for e in c.events:
            p = e.get("params", {})
            if e["method"] == "Network.requestWillBeSent" and stored.is_live(p["request"]["url"]):
                asked[p["requestId"]] = urlparse(p["request"]["url"]).netloc
                got.setdefault(asked[p["requestId"]], "no answer")
            elif e["method"] == "Network.responseReceived" and p["requestId"] in asked and got[asked[p["requestId"]]] != "busy":
                got[asked[p["requestId"]]] = said(p["response"]["status"])
        c.events = []
    asked = {}
    try:
        c.read(2)
        t = c.call("Target.createTarget", {"url": "about:blank"})["targetId"]
        s = c.call("Target.attachToTarget", {"targetId": t, "flatten": True})["sessionId"]
        for m in ("Runtime.enable", "Page.enable", "Network.enable"):
            c.call(m, session=s)
        c.call("Emulation.setDeviceMetricsOverride", {"width": 375, "height": 812, "deviceScaleFactor": 1, "mobile": True}, session=s)
        js = lambda x: ((c.call("Runtime.evaluate", {"expression": x, "returnByValue": True, "awaitPromise": True}, session=s) or {}).get("result") or {}).get("value")

        def until(x, n):
            end, v = time.time() + n, None
            while time.time() < end and not v:
                v = js(x)
                c.read(.5)
            return v
        c.call("Page.navigate", {"url": url}, session=s)
        at = until("window.StreamsOne && StreamsOne.map && " + FIND, 90)
        if at:
            for k in ("mousePressed", "mouseReleased"):
                c.call("Input.dispatchMouseEvent", {"type": k, "x": at[0], "y": at[1], "button": "left", "clickCount": 1}, session=s)
        card = until("!!document.querySelector('.td-ask button')", 15)
        c.read(8)
        note()
        if card and "busy" not in got.values():
            js("document.querySelector('.td-ask button').click()")
            until("!!document.querySelector('.td-box .td-h')", 25)
            c.read(2)
            note()
        n = len(asked)
        print(f"live look: {'a card opened' if card else 'NO CARD OPENED'}, {n} request(s): " + (", ".join(f"{k} {v}" for k, v in got.items()) or "none asked"))
        if any(v not in ("ok", "busy") for v in got.values()) or not got:
            print("   LOOK: a live service didn't answer as it used to")
        json.dump({"day": today, "said": got, "at": time.strftime("%H:%M")}, open(file, "w"))
    finally:
        c.close()


if __name__ == "__main__":
    main()
