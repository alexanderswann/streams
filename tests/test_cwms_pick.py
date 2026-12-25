"""opgauges._pick: of a Corps project's series, one that gives readings (2026-12-25: the catalog lists series whose values
the service doesn't give out, and or_cascades showed none of its six dam releases). No network."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
os.environ.setdefault("AREA", "central_vt")
import netfetch  # noqa: E402
import opgauges as o  # noqa: E402

CAT = ["CGR.Flow-Out.Ave.~1Day.1Day.CBT-RAW", "CGR.Flow-Out.Ave.~1Day.1Day.CBT-REV", "CGR.Flow-Out.Ave.1Hour.1Hour.CBT-REV",
       "CGR.Flow-Out.Inst.0.0.MIXED-COMPUTED-REV", "CGR.Flow-Out.Inst.1Day.0.National-CWMS-FCST",
       "CGR.Flow-In.Ave.~1Day.1Day.CBT-REV", "CGR2.Flow-Out.Ave.~1Day.1Day.CBT-REV"]
Q = o.CWMS_PARAMS["q"]


def picked(answers, down=()):
    def latest(off, n):
        if n in down:
            raise netfetch.FetchError("HTTP 404")
        return (1.0, "2026-12-25T00:00:00Z") if n in answers else None
    o._cwms_latest = latest
    return o._pick(CAT, "CGR", Q, "NWDP")


r = o._ranked(CAT, "CGR", Q)
assert r == [CAT[1], CAT[0], CAT[2], CAT[3]], r              # revised before raw, no forecast, no inflow, no other dam
assert o._pick(CAT, "CGR", Q) == CAT[1]                       # nothing asked without the office
assert picked({CAT[1]}) == CAT[1]
assert picked({CAT[3]}) == CAT[3]                              # the only one that answers, at no fixed interval
assert picked({CAT[2], CAT[3]}, down={CAT[1]}) == CAT[2]       # one that fails is passed over
assert picked(set()) == CAT[1]                                 # none answers: the first all the same
assert o._pick([], "CGR", Q, "NWDP") is None
print("ok: test_cwms_pick")
