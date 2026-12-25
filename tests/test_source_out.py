"""One source that can't be read leaves out its own data and is named for the publish gate; it doesn't take the rest of
its state with it (risegis.ri.gov down: no Rhode Island trout water at all, though the rivers have a second server,
2026-12-24), nor stop an offline test build (NET_FAIL=1: ne_ct would have stopped at 11_context). A drop of the real
network still stops the step. Run: .venv/bin/python tests/test_source_out.py  (no network; nothing is written)."""
import contextlib, io, os, sys, tempfile
os.environ["AREA"] = "central_vt"
os.environ.pop("NET_FAIL", None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
os.chdir(sys.path[0])
import netfetch, troutdata as t

t.UNPLACED = os.path.join(tempfile.mkdtemp(prefix="source_out_"), "unplaced.csv")
HOST = netfetch.HostDown("risegis.ri.gov didn't answer 3 requests in a row; not tried again before 23:44:07")
NET = netfetch.NetworkDown("the network didn't answer 5 requests in a row; risegis.ri.gov not tried again before 23:44:10")
assert netfetch.reason(HOST) == "risegis.ri.gov didn't answer" and netfetch.reason(NET) == "the network didn't answer"
assert netfetch.reason(ValueError("no  usable\nanswer")) == "no usable answer"
now = {"e": None}


@t._guarded
def _ri_more():
    t._plans.append(dict(state="RI", source="press", water="A Brook"))
    raise now["e"]


@t._guarded
def _west(state):
    raise now["e"]


def _ri():
    _ri_more()
    _west("RI")
    t._plans.append(dict(state="RI", source="rivers", water="B Brook"))
    return [], []


def _ma():
    t._plans.append(dict(state="MA", source="half read", water="C Brook"))
    raise now["e"]


def _vt():
    t._plans.append(dict(state="VT", source="plan", water="D Brook"))
    return [], []


t.has = lambda s: s in ("ri_trout", "ma_trout", "vt_trout")
t._BY_SOURCE = (("ri_trout", _ri), ("ma_trout", _ma), ("vt_trout", _vt))
for name in ("_wqp", "_nfhp", "_usgs_bkt", "_edi", "_shen_fish", "_usgs_shen_valley", "_vfwd_historic", "_survey_files"):
    setattr(t, name, lambda: ([], []))


def load(e, **env):
    t._done, now["e"] = None, e
    os.environ.update(env)
    b = io.StringIO()
    try:
        with contextlib.redirect_stdout(b):
            t._load()
        return [p["water"] for p in t._plans], t.missing_sources(), b.getvalue()
    finally:
        for k in env:
            os.environ.pop(k)


for e, env, why in ((HOST, {}, "risegis.ri.gov didn't answer"), (NET, {"NET_FAIL": "1"}, "the network didn't answer")):
    waters, miss, out = load(e, **env)
    assert waters == ["A Brook", "B Brook", "D Brook"], waters       # Rhode Island's rivers stay; Massachusetts' half read goes
    assert miss.values.tolist() == [["RI", "ri_more", why], ["RI", "west_ri", why], ["MA", "ma_trout", why]], miss
    assert out.count("SOURCE NOT READ") == 3, out
for env in ({}, {"NET_FAIL": "example.test"}):                        # the network itself dropped
    try:
        load(NET, **env)
        raise SystemExit("a dropped network must stop the step")
    except netfetch.NetworkDown:
        pass
print("test_source_out: OK")
