"""The monthly look at the cards' links (audit/scripts/link_check.py): what is one link, whom it never asks, how slowly it asks, what counts as dead.
A made-up server answers; nobody on the network is asked."""
import contextlib, io, json, os, sys, tempfile, types
TMP = tempfile.TemporaryDirectory()
D = TMP.name
os.environ.update(SITE_DIR=D, AUDIT_TABLES=D, TABLES_DIR=D, SITE_NAME="test", AUDIT_BUILD_ROOT=D)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audit", "scripts"))
import link_check as L

assert list(L.addresses('<a href=\'https://a.gov/x?id=1&amp;center=2\'>"https:\\/\\/b.org\\/c." (see https://c.org/d_(e)) https://e.gov/#top https://f.gov/map/#/7')) == [
    "https://a.gov/x?id=1&center=2", "https://b.org/c", "https://c.org/d_(e)", "https://e.gov/", "https://f.gov/map/#/7"]
p = L.pattern
assert p("https://a.gov/lake/123") == p("https://a.gov/lake/9") != p("https://a.gov/river/9") and p("https://a.gov/?ll=-71.5,40.2") == p("https://a.gov/?ll=-80,41")
assert p("https://x.arcgis.com/apps/index.html?id=3e10ba78e6be4ce2936a3be2955b1a45") == p("https://x.arcgis.com/apps/index.html?id=63b2ec2459fe474995ece6d91cb5f384")
# never asked
for u in ("https://www.fs.usda.gov/r06/x", "https://www.sciencebase.gov/a", "https://www.tn.gov/twra", "https://smartway.tn.gov/", "https://dec.vermont.gov/a", "https://trails.lacounty.gov/", "https://www.parks.ca.gov/?page_id=4",
          "https://qpublic.schneidercorp.com/Application.aspx?App=1", "https://wdfw.wa.gov/a", "https://apps.wdfw.wa.gov/a", "https://www.worldwaterfalldatabase.com/x"):
    assert not L.may_ask(u), u
assert L.may_ask("https://gis.hamiltontn.gov/") and L.may_ask("https://parks.lacounty.gov/") and not L.may_ask("https://a.gov/x", {"a.gov"})
# whom to ask first: a host's longest unasked, then the one on the most cards; every host's first before any second; at most PER_HOST
found = {f"a.gov/{c}": [f"https://a.gov/{c}", n, {"la"}] for c, n in zip("abcdefgh", range(8))} | {"b.org/": ["https://b.org/", 1, {"la"}], "www.tn.gov/": ["https://www.tn.gov/", 99, {"la"}]}
assert L.choose(found, {}, 3) == ["a.gov/h", "b.org/", "a.gov/g"] and len(L.choose(found, {}, 99)) == L.PER_HOST + 1
assert L.choose(found, {"a.gov/h": "2026-12-01", "a.gov/g": "2026-11-01"}, 1) == ["a.gov/f"]

WEB = {("HEAD", "https://a.gov/ok"): 200, ("HEAD", "https://a.gov/gone"): 404, ("GET", "https://a.gov/gone"): 404, ("HEAD", "https://a.gov/get"): 405, ("GET", "https://a.gov/get"): 200,
       ("HEAD", "https://a.gov/moved"): (301, "/ok"), ("HEAD", "https://a.gov/lost"): (302, "https://a.gov/"), ("HEAD", "https://a.gov/"): 200, ("HEAD", "https://a.gov/loop"): (302, "/loop"),
       ("HEAD", "https://a.gov/fs"): (301, "https://www.fs.usda.gov/x"), ("HEAD", "https://no.gov/a"): 403, ("HEAD", "https://a.gov/ill"): 500, ("GET", "https://a.gov/ill"): 500, ("HEAD", "https://a.gov/old"): (301, "/gone")}
WEB["HEAD", "https://a.gov/app"] = WEB["GET", "https://a.gov/app"] = 404
BODY = {"https://a.gov/app": b'<link href="/_app/immutable/entry/start.js" rel="modulepreload">'}
asked = []


class Session:
    def request(self, how, u, headers, timeout, allow_redirects, stream):
        assert headers["User-Agent"] == "stream-map-research/0.1 (automated reader; academic)" and not allow_redirects
        asked.append((how, u))
        code = WEB[how, u]
        code, to = code if isinstance(code, tuple) else (code, None)
        r = types.SimpleNamespace(status_code=code, headers={"Location": to} if to else {}, iter_content=lambda n: iter([BODY.get(u, b"x")]))
        return contextlib.nullcontext(r)


slept = []
A = L.Asker(Session(), sleep=slept.append)
say = lambda path, host="a.gov": A.ask(f"https://{host}/{path}")
assert say("ok") == ("ok", 200, "") and say("get")[:2] == ("ok", 200) and say("moved") == ("ok", 200, "moved to https://a.gov/ok") and "front page" in say("lost")[2]
assert say("gone") == ("dead", 404, "") and say("old") == ("dead", 404, "after a redirect to https://a.gov/gone") and say("ill")[0] == "no answer" and say("loop")[0] == "no answer"
assert say("app")[:2] == ("look", 404)                      # the server says no, the page's own script says yes
assert say("fs") == ("ok", "", "leads to www.fs.usda.gov, which isn't asked") and not any("fs.usda" in u for _, u in asked)
assert len(slept) == len(asked) - 1 and min(slept) > L.EVERY_S - 0.5                       # 2 seconds between two requests to one host, whatever for
n = len(asked)
assert say("a", "no.gov") == ("refused", 403, "") and say("b", "no.gov")[0] == "refused" and len(asked) == n + 1 and A.said_no == {"no.gov": 403}      # never a second try
L.REQUESTS = A.n
assert say("ok")[0] == "not asked" and len(asked) == n + 1
L.REQUESTS = 400

# a run: the table, the day each was asked, the hosts that refused kept for good
os.makedirs(f"{D}/se_pa")
open(f"{D}/se_pa/map3d_data.js", "w").write('{"a":"https://a.gov/ok https://a.gov/gone https://no.gov/a https://no.gov/z https://a.gov/lake/1 https://a.gov/lake/2"}')
WEB["HEAD", "https://a.gov/lake/1"] = 200
L.REFUSED, L.KEPT, L.OUT, L.EVERY_S = f"{D}/refused.csv", f"{D}/kept.json", f"{D}/out", 0
L.requests = types.SimpleNamespace(Session=Session, exceptions=L.requests.exceptions)
with contextlib.redirect_stdout(io.StringIO()) as out:
    assert L.main(["se_pa"]) == 0
rows = open(f"{D}/out/link_check.csv").read().splitlines()
assert rows[1].startswith("dead,https://a.gov/gone,404,1,se_pa") and len(rows) == 6 and "DEAD 404 https://a.gov/gone (1 cards; se_pa)" in out.getvalue(), rows
assert L.refused() == {"no.gov"} and set(json.load(open(L.KEPT))) == {"a.gov/ok?#", "a.gov/gone?#", "a.gov/lake/#?#", "no.gov/a?#", "no.gov/z?#"}, json.load(open(L.KEPT))
# the dead ones are proposed for the cards' list, never put on it; one that is on it is counted and not asked again, the others of its pattern are
prop = open(f"{D}/out/links_dead_proposed.csv").read().splitlines()
assert prop[0] == "kind,link,saw,day,replacement,note" and len(prop) == 2 and prop[1].startswith("address,https://a.gov/gone,404,20") and prop[1].endswith(",,on 1 cards of se_pa"), prop
assert [r["kind"] for r in L.proposed([("k", "dead", "", "no such host"), ("k", "look", 404, "")], {"k": ["https://x.org/1", 3, {"la"}, {"https://x.org/1", "https://x.org/2"}]}, "2026-12-30")] == ["host"]
before = open(L.deadlinks.TABLE).read()
del asked[:]
real, L.deadlinks.table = L.deadlinks.table, lambda: {"address": {"a.gov/gone": "", "a.gov/lake/1": ""}, "pattern": {}, "host": {}}
with contextlib.redirect_stdout(io.StringIO()) as out:
    WEB["HEAD", "https://a.gov/lake/2"] = 200
    L.main(["se_pa"])
L.deadlinks.table = real
assert "2 cards still offer a link" in out.getvalue() and {u for _, u in asked} == {"https://a.gov/ok", "https://a.gov/lake/2"} and open(L.deadlinks.TABLE).read() == before, asked
del asked[:]
with contextlib.redirect_stdout(io.StringIO()):
    L.main(["se_pa"])
assert asked and not any("no.gov" in u for _, u in asked)
print("ok")
