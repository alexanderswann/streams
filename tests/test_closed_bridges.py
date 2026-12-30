"""Closed bridges by the states' current lists (closedbridges.py): each rule and its opposite."""
import datetime as dt, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
os.environ.setdefault("AREA", "smokies")
from shapely.geometry import Point
import closedbridges as B
now = dt.datetime.now(); ms = lambda d: d.timestamp() * 1000
nbi = lambda st, num, road, over, pre="4": dict(STATE_CODE_001=B.FIPS.get(st, st), STRUCTURE_NUMBER_008=num.zfill(15), ROUTE_PREFIX_005B=pre, FACILITY_CARRIED_007=road, FEATURES_DESC_006A=over, DATE_OF_INSPECT_090="1023")
pa = lambda num, status, road, over, when=now, on="1": dict(BRKEY=float(num), POST_STATUS=status, FACILITY=road, FEATINT=over, INSPDATE=ms(when), SERVTYPON=on)
P = lambda x, y=0: Point(x, y)
nat = [(nbi("PA", "2259", "THOMPSON RD", "BULL CREEK"), P(0)), (nbi("PA", "77", "MLK Jr. Drive", "SCHUYLKILL RIVER"), P(5000)), (nbi("PA", "88", "CREPS ROAD", "BRUSH CREEK"), P(9000)), (nbi("47", "9", "I40", "PIGEON RIVER", "1"), P(20000)),
       (nbi("47", "10", "SR 73", "LITTLE RIVER", "3"), P(30000)), (nbi("47", "11", "OLD MILL ROAD", "MILL CREEK"), P(40000)), (nbi("47", "12", "BARTERBROOK RD", "RTE 81"), P(50000)), (nbi("47", "13", "Ramp P", "RAMP E"), P(60000)), (nbi("47", "14", "C3061", "STATE ROUTE 12"), P(70000))]
state = {"PA": [(pa(2259, "A", "THOMPSON RD", "BULL CREEK"), P(3)), (pa(68890, "C", "THOMPSON RD", "OTHER RUN"), P(100)), (pa(77, "P", "MLK Jr. Drive", "SCHUYLKILL RIVER"), P(5002)), (pa(88, "C", "T-328 CREPS ROAD", "BRUSH CREEK", dt.datetime(2026, 5, 2)), P(9001)),
                (pa(99, "C", "LOST LANE", "PINE RUN"), P(12000)), (pa(100, "C", "ABANDONED RAILWAY", "PINE RUN", on="2"), P(13000)), (pa(101, "C", "OLD ROAD", "PINE RUN", dt.datetime(2009, 5, 1)), P(14000)), (pa(102, "C", "LOST LANE", "PINE RUN"), P(12050))]}
rows, out = B.judge(nat, state)
got = {r["road"]: r for r in rows}
assert "MLK Jr. Drive" not in got and out["open by the state's own list"] == 2, out          # the state has it open or only posted: open
assert got["THOMPSON RD"]["geometry"].x == 100 and got["T-328 CREPS ROAD"]["source"] == "PennDOT bridge list"          # (the neighbour of the open one is closed, by its own number)
assert got["LOST LANE"]["counts"] and sum(r["road"] == "LOST LANE" for r in rows) == 1 and "ABANDONED RAILWAY" not in got and "OLD ROAD" not in got
assert "I40" not in got and got["SR 73"]["counts"] is False and got["OLD MILL ROAD"]["counts"] is True and "Ramp P" not in got and "BARTERBROOK RD" in got and "C3061" not in got, got.keys()
assert "national bridge list of 2025, inspected Oct 2023; no word of the state's own" in B.reason(got["OLD MILL ROAD"]) and B.reason(got["T-328 CREPS ROAD"]) == "Bridge closed to all traffic over Brush Creek (PennDOT bridge list, inspected May 2026)"
# a state's list that can't be read has no say: neither open nor closed
rows, _ = B.judge(nat[:2], {"PA": None})
assert [(r["road"], r["source"]) for r in rows] == [("THOMPSON RD", B.NBI["source"]), ("MLK Jr. Drive", B.NBI["source"])]
# South Carolina: its list of closed bridges; one missing there is said and not counted
sc = [(nbi("SC", "1", "S-39-277", "TWELVE MILE CR"), P(0)), (nbi("SC", "2", "S-37-19", "CHAUGA RIVER"), P(900))]
rows, _ = B.judge(sc, {}, [("S-39-277", "TWELVE MILE CREEK"), ("S-37-168", "LITTLE CHOESTOEA CREEK")])
assert [(r["source"], r["counts"]) for r in rows] == [(B.SC["source"], True), (B.NBI["source"], False)] and "not on the list" in B.reason(rows[1])
nc0 = lambda road, over="ELK CREEK": dict(BRDG_NBR="1", F_CARRIED=road, FTR_INTRSC=over, POSTED_SV=0, SERVICEON="1")
rows, _ = B.judge([(nbi("NC", "5", "SR1344", "ELK CREEK"), P(0))], {"NC": [(nc0("SR1344"), P(4)), (nc0("NC197(CLSD)"), P(3000)), (nc0("SR2783"), P(6000)), (nc0("I 40 EAST BOUND", "NC215"), P(9000))]})
assert {r["road"]: r["counts"] for r in rows} == {"SR1344": True, "NC197": True, "SR2783": False}, rows          # 0 tons alone is said, not counted; an interstate's isn't even that
assert "so likely closed" in B.reason(rows[-1])
nc, va = B.LISTS["NC"]["read"], B.LISTS["VA"]["read"]
assert nc(dict(F_CARRIED="SR1344", POSTED_SV=0))[3] == "closed" and nc(dict(F_CARRIED="NC9", POSTED_SV=99))[3] == "open" and nc(dict(F_CARRIED="NC211(CLOSED)", POSTED_SV=99))[3] is None
assert va(dict(OPPOSTCL="K"))[3] == "closed" and va(dict(OPPOSTCL="A"))[3] == "open" and va(dict(OPPOSTCL=None))[3] is None
print("test_closed_bridges: ok")
