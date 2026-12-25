"""Road closures' clock and Vermont's incident layer (07_road_closures.py, closuretable.py, troutcal.zone_of; 2026-12-24).
Run: .venv/bin/python tests/test_closure_times.py  (no network)."""
import datetime as dt, os, sys, time
os.environ.setdefault("AREA", "central_vt")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
os.chdir(sys.path[0])
import closuretable as c, troutcal as t

# the area's clock, whatever the machine's, with that day's own offset, and the same text in every build
for machine in ("America/Los_Angeles", "UTC"):
    os.environ["TZ"] = machine; time.tzset()
    os.environ["TZ"] = t.zone_of(("VT", "NH", "NY"), -72.8, 44.2); time.tzset()
    assert c.iso("2028-10-13T17:00:00Z") == dt.datetime(2028, 10, 13, 13, 0)       # summer time: 4 h
    assert c.iso("2027-01-08T22:00:00+00:00") == dt.datetime(2027, 1, 8, 17, 0)    # winter: 5 h
    assert {c.iso("2028-10-13T17:00:00Z").strftime("%H:%M") for _ in range(2000)} == {"13:00"}
    assert c.iso("") is None and c.iso(None) is None

# each live map's zone
for st, lon, lat, z in ((("CA",), -118.2, 34.4, "America/Los_Angeles"), (("WY", "ID", "MT"), -110.8, 43.6, "America/Denver"),
                        (("TN", "NC"), -83.5, 35.6, "America/New_York"), (("GA", "NC", "TN", "AL"), -84.2, 34.7, "America/New_York"),
                        (("OR",), -122.2, 44.3, "America/Los_Angeles"), (("PA", "NJ", "DE", "MD"), -75.6, 40.1, "America/New_York")):
    assert t.zone_of(st, lon, lat) == z, (st, t.zone_of(st, lon, lat))

# the incident layer: closed lanes on a record somebody touched lately
spec = next(s for s in c.LIVE if s["key"] == "VTrans closures")
ms = lambda d: (dt.datetime.now() - dt.timedelta(days=d)).timestamp() * 1000
row = lambda lanes, upd, made=None: spec["fn"](dict(startLocation_roadway="VT-100", desc_="VT-100 is CLOSED", LanesOpen=lanes,
                                                    UPDATE_DATE=upd, CREATE_DATE=made if made is not None else upd))
assert row("All Lanes Closed", ms(3))["severity"] == "full closure"
assert row("Partially Open", ms(3))["severity"] == "lane / one-way"
assert row("All Lanes Open", ms(3)) is None, "a reopened segment closes nothing"
assert row("All Lanes Closed", 1720692481000) is None, "the July 2024 flood"
assert row("All Lanes Closed", ms(3), 1720692481000)["start"].year == 2024, "a long closure still tended"
assert row("All Lanes Closed", None, None) is None and row(None, ms(3)) is None
assert {"UPDATE_DATE", "LanesOpen"} <= set(spec["fields"].split(","))
print("test_closure_times: OK")
