"""The FCC's API is asked at most once every PACE_S s, also while NET_FAIL names another host that refused us (2026-12-29: any
NET_FAIL at all dropped the pause); a run with no network waits for nothing."""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import netfetch
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "11e_coverage.py")).read()
body = src[src.index("_last = [0.0]"):src.index("def api_json")]
slept, asked = [], []
class T:
    now = 100.0
    @staticmethod
    def time(): return T.now
    @staticmethod
    def sleep(s): slept.append(s)
class N:
    UA, _forced = {}, staticmethod(netfetch._forced)
    @staticmethod
    def fcc_auth(u): return {"x": "y"}
    @staticmethod
    def request(m, u, **k): asked.append(u); return "ok"
g = dict(os=os, time=T, netfetch=N, API="https://broadbandmap.fcc.gov/api/public", PACE_S=7.0)
exec(body, g)
for fail, waits in (("", True), (r"www\.tn\.gov|pubs\.usgs\.gov", True), ("1", False), (r"broadbandmap\.fcc\.gov", False)):
    os.environ["NET_FAIL"] = fail
    slept.clear(); g["_last"][0] = T.now
    g["call"]("map/listAsOfDates")
    assert (slept == [7.0]) == waits, (fail, slept)
os.environ.pop("NET_FAIL", None)
print("ok: the FCC's API is asked at its pace, whatever other hosts NET_FAIL names")
