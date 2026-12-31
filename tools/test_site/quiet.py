"""Run a Playwright script with the live services answered from what is stored (stored.py says why); none of them is asked.
    python quiet.py <script.py> [its arguments]
Every browser the script starts gets stored.ARG, every page the stored answers; an answer the script fetches itself (route.fetch()) is the stored one
too. A request stored.py has no answer for ends the script with an error."""
import json
import os
import runpy
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stored  # noqa: E402
from playwright.sync_api import APIResponse, Browser, BrowserContext, BrowserType, Route  # noqa: E402,F401

given, unknown = [], []


class Kept:
    """a stored answer, as route.fetch() would hand it over"""
    status, ok, headers = 200, True, stored.HEAD

    def __init__(self, got):
        self.got = got

    def json(self):
        return json.loads(json.dumps(self.got))

    def text(self):
        return json.dumps(self.got)

    def body(self):
        return self.text().encode()


def ask(url):
    got = stored.answer(url)
    (unknown if got is None else given).append(url)
    return got


def play(route):
    got = ask(route.request.url)
    route.abort() if got is None else route.fulfill(status=200, headers=stored.HEAD, body=json.dumps(got))


launch, context, page, fetch, fulfill = BrowserType.launch, Browser.new_context, Browser.new_page, Route.fetch, Route.fulfill


def _launch(self, **k):
    return launch(self, **{**k, "args": [*(k.get("args") or []), stored.ARG]})


def _guard(where):
    where.route(lambda u: stored.is_live(u), play)      # (a route the script adds itself is asked first)
    return where


def _context(self, **k):
    return _guard(context(self, **{"service_workers": "block", **k}))


def _page(self, **k):
    return _guard(page(self, **{"service_workers": "block", **k}))


def _fetch(self, **k):
    if not stored.is_live(self.request.url):
        return fetch(self, **k)
    got = ask(self.request.url)
    if got is None:
        raise RuntimeError(f"no stored answer for {self.request.url[:200]}")
    return Kept(got)


def _fulfill(self, **k):
    r = k.get("response")
    if isinstance(r, Kept):
        k = {**k, "response": None, "status": 200, "headers": stored.HEAD, "body": k.get("body") or r.text()} if "json" not in k else {
            "status": 200, "headers": stored.HEAD, "body": json.dumps(k["json"])}
    return fulfill(self, **k)


BrowserType.launch, Browser.new_context, Browser.new_page, Route.fetch, Route.fulfill = _launch, _context, _page, _fetch, _fulfill


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    sys.argv = sys.argv[1:]
    sys.path[0] = os.path.dirname(os.path.abspath(sys.argv[0]))
    try:
        runpy.run_path(sys.argv[0], run_name="__main__")
    finally:
        print(f"live services: asked 0 times; {len(given)} request(s) answered from what is stored", flush=True)
        for u in unknown[:5]:
            print(f"ERROR no stored answer for {u[:200]}")
    sys.exit(1 if unknown else 0)
