"""Virginia DWR's warmwater stocking summary of 2023 is a scan with no text (troutdata._va_more; 2026-12-30: the map held none of its
rows): it is read from the copy made by eye (data/seed/va), whose walleye add up to the total the scan prints."""
import contextlib, io, os, sys
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import pandas as pd
import fishspecies, troutdata as T

f = f"{T.ROOT}/data/seed/va/warmwater_stocking_2023.csv"
t = pd.read_csv(f)
assert len(t) == 260 and t.number[t.species.eq("WALLEYE")].sum() == 2_075_274 and not t.species.map(lambda x: bool(fishspecies.is_trout(fishspecies.name(x) or ""))).any()
asked = []
T._kept = lambda key, *a, **k: asked.append(key)            # (every other list of Virginia's: not here)
T.VA_SEED = os.path.dirname(f)
T._events.clear()
with contextlib.redirect_stdout(io.StringIO()):
    T._va_more()
e = pd.DataFrame([x for x in T._events if x["source"] == "Virginia DWR's warmwater stocking summary"])
assert len(e) == 260 and e.date.str.startswith("2023-").all() and "va-warmwater-2023" not in asked and "va-warmwater-2024" in asked
assert e[e.water.eq("South River Augusta")][["date", "species", "number"]].values.tolist() == [["2023-06-29", "Smallmouth Bass", 4003]]
# a plan for warmwater fish that nobody can fetch leaves out itself alone, never the state's trout lists (2026-12-30: off the net it had taken all of _west's)
import netfetch
def down(state, url, source, key):
    if "warmwater plan" in source:
        raise netfetch.HostDown("dwr.virginia.gov didn't answer")
    T._plans.append(dict(state=state, source=source))
T._gen_auto, T._west_events = down, lambda state: None
for st in ("VA", "WV"):
    T._plans.clear(), T._missing.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        T._west(st), T._warm_plans(st)
    assert [m["source"] for m in T._missing] == [f"warm_plans_{st.lower()}"] and len(T._plans) == len(T._WEST.get(st, [])), (T._missing, len(T._plans))
print("test_va_warmwater_scan: ok")
