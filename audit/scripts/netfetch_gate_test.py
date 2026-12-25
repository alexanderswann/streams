"""netfetch's refusal of hosts that name Claude's agents. No network: requests is replaced.
    python3 audit/scripts/netfetch_gate_test.py"""
import os, sys, tempfile
os.environ["ROBOTS_DIR"] = tempfile.mkdtemp()
os.environ.pop("NET_FAIL", None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import requests
import netfetch

ROBOTS = {
    "www.sciencebase.gov": (200, "User-agent: ClaudeBot\nUser-agent: anthropic-ai\nDisallow: /\n"),
    "star.example": (200, "User-agent: *\nDisallow: /\n"),
    "part.example": (200, "User-agent: Claude-User\nDisallow: /private\nAllow: /private/open\n"),
    "none.example": (404, ""),
    "broken.example": (503, ""),
}
asked = []


class R:
    def __init__(self, status, text="ok"):
        self.status_code, self.text, self.ok, self.is_redirect = status, text, status < 400, False


def fake_get(url, **kw):
    host = url.split("/")[2]
    asked.append(host)
    if host == "slow.example":
        raise requests.Timeout("timed out")
    return R(*ROBOTS[host])


requests.get = fake_get
requests.request = lambda method, url, **kw: R(200)


def refused(url):
    try:
        netfetch.get(url)
    except netfetch.Refused as e:
        return str(e)
    return ""


why = refused("https://www.sciencebase.gov/catalog/item/x")
assert "claudebot" in why or "anthropic-ai" in why, why
assert not refused("https://star.example/data")                    # the "*" group never blocks
assert refused("https://part.example/private/x")
assert not refused("https://part.example/private/open/x") and not refused("https://part.example/data")
assert not refused("https://none.example/data")
assert not refused("https://broken.example/data") and not refused("https://slow.example/data")
assert asked.count("www.sciencebase.gov") == 1 and asked.count("part.example") == 1     # one read a host
netfetch._robots.clear()
n = len(asked)
assert refused("https://www.sciencebase.gov/x") and len(asked) == n                   # the kept copy, with its date
for call in (lambda: netfetch.fetch("GET", "https://www.sciencebase.gov/y"),
             lambda: netfetch.urlretrieve("https://www.sciencebase.gov/y", "/nonexistent/y")):
    try:
        call()
    except netfetch.Refused as e:
        assert isinstance(e, (netfetch.FetchError,)) and isinstance(e, requests.RequestException) and isinstance(e, OSError)
    else:
        raise AssertionError("not refused")


class Redirect(R):
    def __init__(self):
        super().__init__(302)
        self.is_redirect, self.url, self.headers = True, "https://star.example/a", {"location": "https://www.sciencebase.gov/f"}


try:
    netfetch._check_redirect(Redirect())
except netfetch.Refused:
    pass
else:
    raise AssertionError("redirect not refused")
print("netfetch gate: all checks pass")
