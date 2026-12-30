"""The day on a card is the data's own (audit/scripts/printed_day.py): not later than the build or the source's last edit, not the build's own day on
source after source; a rule read by hand keeps its own day. No network."""
import datetime as dt, gzip, json, os, sys, tempfile, types
TMP = tempfile.TemporaryDirectory()
D = TMP.name
os.environ.update(SITE_DIR=D, AUDIT_TABLES=D, TABLES_DIR=D, SITE_NAME="test", AUDIT_BUILD_ROOT=D)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audit", "scripts"))
import printed_day as P

day = dt.date
assert P.days("as of Oct 5, 2026") == (day(2026, 10, 5), True) and P.days("2025-12") == (day(2025, 12, 1), False) and P.days("June 2025") == (day(2025, 6, 1), False)
assert P.days("(as of 2026-12-01)")[0] == day(2026, 12, 1) and P.days("tax year 2023") == P.days("") == P.days(None) == (None, False)
assert P.reading("read Dec 3, 2026") and P.reading("copy 2026-12-03") and not P.reading("2026-12-03")

B, own = {day(2026, 12, 17), day(2026, 12, 18)}, lambda e, a: {"S": (day(*e), day(*a))}
wrong = lambda text, cards=900, edits={}: P.judge("parcels", "S", text, cards, B, edits)[0]
assert not wrong("2026-11-30") and not wrong("2025-12") and not wrong("FY varies by town") and not wrong("") and not wrong("read Dec 17, 2026")
assert "later than the build" in wrong("2026-12-20") and "later than the build" in wrong("read Dec 30, 2026")
# our copy says when the source was last edited, if it is as new as the claim
assert "last edit (2025-06-01)" in wrong("2026-08-15", edits=own((2025, 6, 1), (2026, 12, 17))) and not wrong("2026-08-15", edits=own((2025, 6, 1), (2026, 8, 1)))
assert not wrong("2026-08-15", edits=own((2026, 8, 15), (2026, 12, 17)))
# the build's own day: right where the copy proves the edit, wrong where it shows another, else to be looked at
assert not wrong("2026-12-17", edits=own((2026, 12, 17), (2026, 12, 17))) and wrong("2026-12-17", edits=own((2026, 5, 1), (2026, 12, 17)))
assert P.judge("parcels", "S", "2026-12-17", 900, B, {}) == (None, P.SAME) and P.judge("parcels", "S", "2026-12-17", 9, B, {})[1] != P.SAME
assert P.judge("parcels", "S", "", 900, B, {}) == (None, "no day of the record")

# the cards' own text: one day, the build's, on nearly all of a source's waters; a real stocking of one river on that day isn't
card = lambda water, d: f'"tr":"{water}: SCDNR stocked it 4x in 2026, last {d}"'
M = lambda *t: types.SimpleNamespace(text=lambda f: ",".join(t) if f == P.FILES[0] else "")
got = lambda *t: [w for *_, w in P.texts(M(*t), B)]
assert got(*[card(f"River {x}", "Dec 17, 2026") for x in "abc" * 20]) == ["the day the map was made on nearly every card"]
assert got(*[card("South Saluda River", "Dec 17, 2026")] * 60) == [] and got(*[card(f"River {x}", "Dec 1, 2026") for x in "abc" * 20]) == []
assert got(card("River a", "Dec 19, 2026")) == ["later than the build (2026-12-18)"] and got('"end":"2027-07-15"', '"t":"closed until Jul 15, 2027"', '"note":"looked up by hand 2026-11-23"') == []

# rules read by hand keep the day they were read
open(f"{D}/falls_rules.csv", "w").write("name,url,read\nA,https://a,2026-12-20\nB,https://b,2026-12-21\n")
lbl = lambda d: types.SimpleNamespace(lbl={"fall_rules": [{"u": "https://a", "s": "a", "d": d}, {"u": "https://c", "d": "2026-12-30"}]})
assert P.rules(lbl("2026-12-20"), D) == P.rules(lbl("Dec 20, 2026"), D) == [] and P.rules(lbl("2026-12-30"), D) == [("falls_rules.csv", "a", "2026-12-30", "2026-12-20")]


# a map: its stamp, the kept copies, and a today() for every source
def built(asof):
    os.makedirs(f"{D}/se_pa", exist_ok=True)
    os.makedirs(f"{D}/data/raw/se_pa/_shared/netcache", exist_ok=True)
    json.dump({"runs": {"06_map/all": {"started_at": "2026-12-17 23:00:00", "ended_at": "2026-12-18 02:00:00"}}}, open(f"{D}/se_pa/build_stamp.json", "w"))
    for n in P.FILES:
        open(f"{D}/se_pa/{n}", "w").write('window.X={"streams":{"type":"FeatureCollection","features":[]},"lbl":{}};')
    open(f"{D}/se_pa/stream_reaches_ranked.csv", "w").write("x\n")
    open(f"{D}/se_pa/parcels_data.js", "w").write("window.P=" + json.dumps({"src": [[f"S{i}", "county", "", x, ""] for i, x in enumerate(asof)], "f": [[[], 0, 0, 0, i, 0] for i in range(len(asof)) for _ in range(60)]}) + ";")
    with gzip.open(f"{D}/data/raw/se_pa/_shared/netcache/parcels-meta-1.json.gz", "wt") as f:
        json.dump({"fetched": "2026-12-17T20:00:00", "what": "S0: its date", "data": {"t": 1.7e12}}, f)          # (2023-11-14)
    return P.main(["se_pa"])


assert P.made(f"{D}/se_pa") == set() and built(["2023-11-14", "2026-12-17", "2026-12-17"]) == 0
assert built(["2023-11-14", "2026-12-17", "2026-12-17", "2026-12-17"]) == 1 and built(["2026-12-17", "", ""]) == 1
print("ok")
