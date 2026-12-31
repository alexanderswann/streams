"""The Forest Service's campgrounds, picnic and day-use sites as places to leave the car (accesstable.py's "USFS places", 2026-12-30): not the
shelters and huts reached on foot, not the numbered camp spots, not one closed; its words read for them too, a campground's fee not taken for a lot's."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/scripts")
import accesstable as A, accesswords as W

p = lambda n, t="CAMPGROUND", s="": A._fs_place(dict(public_site_name=n, site_name=s or (n or "").upper(), site_type=t))
for n in ("Big Rock Campground", "Woodbine Picnic Area", "Cranberry Rua Campsites", "Granite Creek Campground", "Blowout Campground & Boat Ramp"):
    assert p(n) == n, n
for n in (None, "", "Wapiti Shelter", "Skyline Lodge & Tent Area", "Curtis 1", "Shadow Upper 23b", "Pacific Creek Dispersed Camping Area", "Dogway Shelter", "Hemlock Cabin", "Backcountry Site"):
    assert p(n) is None, n
assert p("Wapiti", "CAMPING AREA", "WAPITI A.T. SHELTER") is None
s = [x for x in A.SOURCES if x["key"] == "USFS places"]
assert len(s) == 1 and s[0]["source"] == "USFS" and s[0]["rough"] and "USFS" in A.rough() and "TRAILHEAD" not in s[0]["where"]
assert s[0]["kind"](dict(public_site_name="Big Rock Campground")) == "parking" and s[0]["kind"](dict(public_site_name="Wapiti Shelter")) is None
assert s[0]["status"](dict(seasonal_operational_status="CLOSED FOR SEASON")) == "closed for season" and s[0]["status"](dict(seasonal_operational_status="OPEN")) is None
fee = dict(fee_charged="Y", fee_description="$14 a night", seasonal_operational_status="OPEN")
assert "fee" not in {k for k, v in W.usfs_site(dict(fee, site_type="CAMPGROUND")).items() if v} and W.usfs_site(dict(fee, site_type="TRAILHEAD")).get("fee")
assert W.usfs_site(dict(site_type="CAMPGROUND", seasonal_operational_status="CLOSED FOR SEASON"))["k"] == "care"
L = next(x for x in W.L if x["src"] == "USFS" and "RecInfraRecreationSites_02" in x["url"])
assert "'CAMPGROUND'" in L["where"] and "site_type" in L["fields"]
print("ok")
