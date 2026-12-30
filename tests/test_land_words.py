"""The land layer's words (landwords.py, publicowner.kind, map_land.js): military and tribal land never open, a club's land filed as a town's
is the club's, two records that disagree give the more careful word and name both, a name written as a name is, one source per piece, and the
card of a parcel says which easement it lies on. Every name below but the agencies' is made up.
    .venv/bin/python tests/test_land_words.py
"""
import csv, json, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
sys.path.insert(0, os.path.join(HERE, "..", "audit", "scripts"))
os.environ.setdefault("AREA", "smokies")
import accessareas, landsrc, landwords as w, publicowner as po

# ---- military land, by who holds it; the Corps of Engineers' lakes are not ----
mil = lambda feat="Fee", own=None, mang=None, lo=None, lm=None, des=None: w.military(feat, own, mang, lo, lm, des)
assert mil("Proclamation", "DESG", "DOD", None, None, "MIL")                                       # PAD-US's boundary of a base
assert mil(own="DOD", mang="NGO", lo="Other Federal") and mil(own="OTHS", lo="Fernvale Army National Guard", des="MIL")
assert mil(own="OTHS", lo="Fernvale Military Division") and mil(lo="Dept of Defense") and mil(lm="U.S. Air Force")
assert not mil(own="OTHF", lo="Department of Defense/Corps of Engineers", des="SP") and not mil(own="USACE", mang="USACE", des="REC")
assert not mil(own="OTHF", lo="United States Army Corps of Engineers", des="LP") and not mil(own="OTHF", lo="USA Dept of Army", des="POTH")
assert mil(own="USACE", mang="USACE", lo="Army Signal Corps", des="MIL")                           # the Corps' own, and designated military
assert not mil(lo="Salvation Army Incorporated") and not mil(lo="Fernvale Township") and not mil(own="NPS", lo="NPS", des="HCA")
assert not mil("Easement", "PVT", "DOD", "Doe Jane", "Department of Defense", "CONE")              # a buffer beside a base stays its owner's

# ---- filed under a government, and a club's, an association's or a firm's by name ----
for x in ("FERNVALE COUNTRY CLUB INC", "HGC GOLF, LLC", "FERNVALE RESIDENTS ASSOC", "Fernvale Swim Club", "FERNVALE ELECTRIC CO", "FERNVALE TOWNSHIP ATHLETIC CLUB"):
    assert w.not_public(x), x
for x in ("City of Sweet Home", "Corporation of Fernvale", "FERNVALE CO RECREATION DISTR", "Fernvale Area Water Authority", "Fernvale Township", "Fernvale Land Conservancy",
          "City of Fernvale Department of Environmental Services", "FERNVALE MUNICIPAL GOLF COURSE AUTHORITY", "Fernvale Nature Society", "State of Oregon", "", None):
    assert not w.not_public(x), x
for x in ("Fernvale Swim Club", "Fernvale Swim & Tennis Club", "Maple Springs Swimming Assn.", "FERNVALE GUN & ROD CLUB", "Fernvale Golf & Country Club"):
    assert w.club(x), x
for x in ("Fernvale Civic Club Playground", "Fernvale Swimming Pool", "Fernvale Tennis Courts", "Former Fernvale Country Club", "Fernvale Golf Club", "Fernvale State Park", None):
    assert not w.club(x), x
assert w.golf("Fernvale Golf Club") and w.golf("Fernvale Golf Course & Tennis Center") and not w.golf("Fernvale Disc Golf Course") and not w.golf("Golfview Park")

# ---- two records of one piece ----
assert w.careful([("OA", "PAD"), ("XA", "CT")]) == ("XA", "CT", ("OA", "PAD")) and w.careful([("XA", "PAD"), ("OA", "CT")]) == ("XA", "PAD", ("OA", "CT"))
assert w.careful([("UK", "PAD"), ("OA", "CT")]) == ("OA", "CT", None) and w.careful([("OA", "PAD"), ("UK", "CT")]) == ("OA", "PAD", None)
assert w.careful([("RA", "PAD"), ("OA", "CT")]) == ("RA", "PAD", ("OA", "CT")) and w.careful([("UK", "PAD")]) == ("UK", "PAD", None) and w.careful([]) == ("UK", None, None)

# ---- names ----
for a, b in {"FERNVALE, TOWN OF": "Town of Fernvale", "FERNVALE TOWN OF": "Town of Fernvale", "NORTHFERN, CITY OF - BOARD OF WATER COMMISSIONERS": "City of Northfern, Board of Water Commissioners",
             "Fernvale - Department of Parks and Recreation, County of": "County of Fernvale, Department of Parks and Recreation", "CITY OF FERNVALE": "City of Fernvale",
             "Fernvale County Department of Beaches, County of": "Fernvale County Department of Beaches", "VA Dept of Forestry": "Virginia Department of Forestry",
             "Mossy County, PA": "Mossy County", "City of Fernvale": "City of Fernvale", "TNC": "TNC", "The Nature Conservancy (TNC)": "The Nature Conservancy (TNC)"}.items():
    assert w.owner_name(a, "PA") == b, (a, w.owner_name(a, "PA"))
assert w.unit_name("Fernvale-Moss Forest (Owned By Fernvale University)") == ("Fernvale-Moss Forest", "Fernvale University")
assert w.unit_name("Fernvale Field Office") == ("", "") and w.unit_name("FERNVALE STATE FOREST")[0] == "Fernvale State Forest"
assert w.RIGHT_ON.search("NC Land and Water Fund Conservation Agreement") and w.RIGHT_ON.search("Fernvale Easement #12") and not w.RIGHT_ON.search("Fernvale Conservation Area")
assert all(w.NO_ONE.match(x) for x in ("Land Trusts", "a city or town", "a local government", "County/Local government", "Joint Ownership")) and not w.NO_ONE.match("Fernvale Land Trust")

# ---- parcels: a public body, a base, a tribe ----
known = po.places(["City of Fernvale", "Fernvale Village of"], ["Mossy County, VA"])
for x in ("FERNVALE, TOWN OF", "COMMONWEALTH OF PA GAME COMM", "Fernvale Town Of-093", "Cambridge Village Of", "Commonwealth Of Virginiavdot", "PENNDOT", "George Moss National Forest",
          "Mossy County Serviceauthority", "Penna Comwth Dept Trans", "Fernvale Town Of & Open Space Mill Road", "Wyoming Game & Fish Comm.", "Fernvale Village"):
    assert po.kind(x, known) == 1, x
for x in ("Village of Mossy Pines", "Doe Jane", "Fernvale Village Shops LLC", "Village Green Homeowners", "Smith John & Town Mary"):
    assert po.kind(x, known) == 0, x
assert [po.kind(x) for x in ("Department Of Military Affairs", "United States Navy", "U S Army Corps of Engineers", "Salvation Army", "Army Navy Store Inc")] == [2, 2, 1, 0, 0]
assert [po.kind(x) for x in ("Eastern Band Of Cherokee Indians", "Pit River Tribe", "Mossy Indian Nation", "Tribe Properties LLC", "Doe Cherokee Jane", "Red Men Tribe Lodge")] == [3, 3, 3, 0, 0, 0]

# ---- an easement: whose land it is on, and what kind it is ----
assert not w.owns_under("JNT", "JNT", "Fernvale County", "LOC", "AGRE") and not w.owns_under("STAT", "STAT", "Fernland", "STAT", "CONE")
assert not w.owns_under("LOC", "Local", "Fernvale Township", "LOC") and not w.owns_under("NGO", "Non-Governmental Organization", "Fernvale Land Trust", "NGO")
assert not w.owns_under("FED", "USDA FOREST SERVICE", "Forest Service Region 06", "FED") and not w.owns_under("STAT", "Commonwealth of Virginia", "Commonwealth of Virginia", "STAT")
assert not w.owns_under("LOC", None, "Fernvale Township", "LOC") and not w.owns_under("LOC", "City Land", "x", "LOC") and not w.owns_under("STAT", "Other State Land", "", "UNK")
assert w.owns_under("LOC", "Town of Fernvale", "Vermont Land Trust", "NGO", "CONE") and w.owns_under("STAT", "VT Department of Fish and Wildlife", "USDA Natural Resource Conservation Service", "FED")
assert w.owns_under("NGO", "The Nature Conservancy", "VT Housing and Conservation Board", "STAT") and w.owns_under("STAT", "University of Fernland", "Fernvale Land Trust", "NGO")
assert [w.right_words(*x) for x in (("CONE",), ("AGRE",), ("OTHE",), (None,), (None, "a right of way"))] == \
    ["a conservation easement", "a farm easement", "an easement", "an easement", "a right of way"]

# ---- the agencies' own layers: an agreement isn't an easement, a list of hunting areas says nothing of fishing ----
src = {s["key"]: s for s in accessareas.SOURCES}
yale = src["CT areas open for hunting"]["fn"]({"HuntAName": "Fernvale Forest (Owned By Fernvale University)", "Property_Type": "Permit-Required Area"})
assert yale["Pub_Access"] == "H" and yale["EsmtHldr"] is None and "hunters" in yale["deal"]
assert src["CT areas open for hunting"]["fn"]({"HuntAName": "Fernvale State Forest", "Property_Type": "State Forest"})["says"] == 0
assert src["IDFG Access Yes!"]["fn"]({"fishing": 1})["Pub_Access"] == "RA" and src["IDFG Access Yes!"]["fn"]({"fishing": 0})["Pub_Access"] == "H"
assert not src["Vermont ANR lands"]["fn"]({"SOVInterest": "Fee"})["says"]                       # its access is only what such land usually is
cdfw = lambda own, acc: src["CDFW lands"]["fn"]({"Name": "Fernvale Conservation Easement", "CDFW_OWN": own, "ACCESS": acc})
assert (cdfw("No", "Closed")["FeatClass"], cdfw("No", "Closed")["Own_Type"], cdfw("No", "Closed")["Pub_Access"]) == ("Easement", "PVT", "XA")      # a ranch, not the state's
assert (cdfw("Yes", "Open; Refer to regulations")["FeatClass"], cdfw("Yes", "Open; Refer to regulations")["Pub_Access"]) == ("Fee", "OA")
assert [src["ODFW wildlife areas and A&H"]["fn"]({"OpenAccess": v})["Pub_Access"] for v in (1, 2, 0, 9, None)] == ["OA", "RA", "UK", "UK", "UK"]
blm = lambda tp, who="BL", acc="PUBLIC": src["BLM Oregon easements"]["fn"]({"ESMTROW_TP": tp, "RGT_HOLDER": who, "ACCESS_ESMTROW": acc})
assert blm("RROW") is None and blm("RWP") is None and blm("ROW", "PVI") is None and blm("ESMT", acc="ADMIN") is None and blm("RROW", "PVI", "NA") is None
assert (blm("ROW")["right"], blm("ESMT")["right"], blm("ESMT", acc="MIXED")["Pub_Access"]) == ("a right of way", "an access easement", "RA")
assert accessareas._kind("Fishing Easements") == "a fishing easement" and accessareas._kind("Access Easement") == "an access easement" and accessareas._kind(None) is None
farm = next(s for s in landsrc.sources() if s["key"] == "pa_conserved_farms")
f_ = landsrc.holdings(farm, [{"sitename": "Fernvale Farm #1", "eholdtype": "Joint", "esmthldr": "Fernvale County", "pub_access": "Closed"}])[0]
assert (f_["FeatClass"], f_["Own_Type"], f_["Des_Tp"], f_["Pub_Access"], f_["EHoldTyp"]) == ("Easement", "PVT", "AGRE", "XA", "JNT")
deep = next(s for s in landsrc.sources() if s["key"] == "ct_deep_property")
said = lambda v: landsrc.holdings(deep, [{"PROPERTY": "Fernvale", "AV_LEGEND": v}])[0]["Pub_Access"]
assert [said(v) for v in ("State Forest", "State Park Trail", "Water Access", "Wildlife Area", "Wildlife Sanctuary", "Fish Hatchery", "Flood Control")] == ["OA", "OA", "OA", "RA", None, None, None]

# ---- game lands and leased land: the owner's agreement, never the owner's name; land of the state's own ----
game = lambda st, own="Doe Jane": src["NC game lands"]["fn"]({"GML_HAB": "Fernvale", "GML_OWN": own, "GML_STATUS": st, "GML_DESIG": "Permit-only"})
assert game("OWN")["Pub_Access"] == "OA"            # (the hunt goes by a permit, not the visit)
assert (game("PRV")["FeatClass"], game("PRV")["Own_Type"], game("PRV")["Pub_Access"]) == ("Easement", "PVT", "RA") and "agreement" in game("PRV")["deal"] and "Doe" not in json.dumps(game("PRV"))
assert (game("OWN")["Own_Type"], game("STATE", "Fernland Forest Service")["Loc_Own"], game("LOCGOV", "Town of Fernvale")["Own_Type"]) == ("STAT", "Fernland Forest Service", "LOC")
wrc = lambda t: src["NC Wildlife Commission land"]["fn"]({"Tract": "Fernvale", "Type": t})
assert [(wrc(t)["FeatClass"], wrc(t)["Pub_Access"], wrc(t)["says"]) for t in (401, 402.0, 501, 208)] == [("Fee", "OA", 1), ("Fee", "OA", 1), ("Fee", "UK", 0), ("Easement", "UK", 1)]
dnr = lambda t, own, acc="Open": src["SCDNR public lands"]["fn"]({"PropertyName": "Fernvale WMA", "PropertyOwner": own, "PropertyType": t, "PublicAccess": acc})
assert dnr("Leas", "US Forest Service") is None and dnr("Leas", "SC Forestry Commission") is None and dnr("Leas", None) is None and dnr("Other", "x") is None
assert dnr("Leas", "DoeFamily")["deal"] and "Doe" not in json.dumps(dnr("Leas", "DoeFamily")) and [dnr("Own", "x", v)["Pub_Access"] for v in ("Open", "Closed", "SS")] == ["OA", "XA", "RA"]
assert [accessareas._unit(v) for v in ("No official SCDNR property name", "Not named", " ", "Noname Creek Preserve", "Fernvale WMA")] == [None, None, None, "Noname Creek Preserve", "Fernvale WMA"]
assert [accessareas._unit(v, True) for v in ("J. Doe Trust Fernvale Bank", "Unnamed WMA", "Fernvale Gorges")] == [None, None, "Fernvale Gorges"]
row = {s["key"]: s for s in landsrc.sources()}
gap = lambda v: landsrc.holdings(row["ga_conserved_easements"], [{"Pub_Access": v, "Mang_Type": "NGO"}])[0]["Pub_Access"]
assert [gap(v) for v in ("OA", "Open Access", "Opeen Access", "RA", "XA", "Closed", "No Public Access", "3", "UK", "Unknown", " ")] == ["OA", "OA", "OA", "RA", "XA", "XA", "XA"] + [None] * 4
assert landsrc.holdings(row["us_bia_lar"], [{"LARNAME": "Fernvale"}])[0]["Own_Type"] == "TRIB" and row["us_bia_lar"] in landsrc.applicable(landsrc.sources(), {"VT"})
assert row["ga_conserved_fee"] not in landsrc.applicable(landsrc.sources(), {"VT"})

# ---- which record of the same ground speaks: an owner alone, with no name and no word of access, comes after an easement that has them ----
import numpy as np, pandas as pd
code = re.search(r"^rank = \(\(np\.select.*?(?=^pad\[\"cls\"\])", open(os.path.join(HERE, "..", "scripts", "11c_land.py")).read(), re.S | re.M)[0]


class Pad(pd.DataFrame):
    area = property(lambda self: self["ar"])


def first(*rows):
    pad = Pad([dict(zip(("cls", "kind", "extra", "Unit_Nm", "Pub_Access", "ar"), r)) for r in rows])
    n = len(pad)
    ns = dict(np=np, pad=pad, cls=pad.cls.values, typ=pad.cls.map({"public": "STAT", "open": "NGO"}).fillna("PVT").values, fee=pad.kind.eq("Fee").values, ease=pad.kind.eq("Easement").values,
              own=np.array(["STAT"] * n), PUBLIC={"STAT"}, military=np.zeros(n, bool), members=np.zeros(n, bool), known=np.ones(n, bool))
    exec(code, ns)
    return int(np.argmin(ns["rank"]))


ease_ = ("private", "Easement", "", "Fernvale Demonstration State Forest", "RA", 5e6)
assert first(("public", "Fee", "ca_x", None, None, 1e6), ease_) == 1                    # the owner's list with nothing but the owner
assert first(("public", "Fee", "ca_x", "Fernvale State Forest", None, 1e6), ease_) == 0  # a name: the owner's record goes first, as PAD-US's does
assert first(("public", "Fee", "", None, None, 1e6), ease_) == 0

# ---- what the agencies' and owners' pages say of their land, on its card: the rows' patterns, on made-up names ----
import accesswords
fits = lambda t: [r["name"] for r in accesswords.table() if r["land"] and re.search(r["land"], t.lower())]
assert fits("Fernvale State Forest @ Virginia Department of Forestry") == ["Virginia's state forests"] and fits("Fernvale State Forest @ State of Fernland") == []
assert fits("State Game Lands Number 999 @ State of Pennsylvania") == ["Pennsylvania's state game lands"] and fits("Fernvale Wildlife Management Area @ Virginia Department of Wildlife Resources")
assert all(r["kind"] in ("in", "ask", "care", "permit", "land") for r in accesswords.table())

# ---- the guard finds each of these on a map that says it wrong, and nothing on one that says it right ----
import land_says
S = ["Fernvale Air Force Base", "Department of Defense", "Military Land", "Fernvale Reservation", "Native American Land", "Fernvale Swim Club", "Town of Fernvale", "THOMPSON, TOWN OF"]
good = {"s": S, "g": [["No Public Access", "", ""]], "t": [["PAD-US 4.1 (USGS)", "read Dec 3, 2026"]],
        "f": [{"c": 3, "x": 1, "a": "M", "n": 0, "m": 1, "d": 2, "s": 0}, {"c": 2, "a": "T", "n": 3, "d": 4, "s": 0}, {"c": 3, "a": "C", "n": 5, "o": 6, "s": 0, "q": 1},
              {"c": 0, "a": "OA", "o": 6, "s": 0}, {"c": 0, "a": "XA", "o": 6, "g": [0], "s": 0}, {"c": 3}]}
assert land_says.broken(good) == [], land_says.broken(good)
# an open access easement over a club's land, named for the club, is the easement's word; the club's own land open to all is not
_club = lambda **k: {"s": S, "g": [], "f": [{"c": 1, "a": "OA", "n": 5, "s": 0, **k}]}
assert land_says.broken(_club(e=1)) == [] and len(land_says.broken(_club())) == 1
bad = [(0, dict(c=0, a="OA", x=0)), (0, dict(a="OA")), (1, dict(a="OA")), (1, dict(c=0)), (2, dict(c=0, a="OA")), (4, dict(a="OA")), (3, dict(o=7)), (3, dict(s=None)), (3, dict(e=1, o=None, h=6)), (3, dict(e=1, h=6))]
for i, ch in bad:
    L = json.loads(json.dumps(good))
    L["f"][i].update(ch)
    assert len(land_says.broken(L)) == 1, (i, ch, land_says.broken(L))
P = {"s": ["Town of Fernvale", "Doe Jane"], "yn": {}, "f": [[[], 0, 0, 0, 0, 0, 1], [[], 0, 0, 1, 0, 0]]}
assert land_says.parcels(P) == []
P["f"][0].pop()
assert len(land_says.parcels(P)) == 1

# ---- the cards ----
if shutil.which("osascript"):       # (a Mac's; the Linux builder has none)
    js = open(os.path.join(HERE, "..", "scripts", "map_land.js")).read()
    LAND = {"src": "PAD-US 4.1 (USGS); Another list", "s": S + ["Yale", "State of Fernland", "Fernvale State Forest", "A city or town", "Open to hunters with a permit", "Fernvale Land Trust", "a farm easement", "a right of way"], "built": "2026-12-30",
            "t": [["PAD-US 4.1 (USGS)", "read Dec 3, 2026"], ["Fernvale Forests (Fernvale DEP)", "as of 2026"]], "o": [], "y": [["Mossy County, VA", "", "", ""]], "g": [["No Public Access", "Fernvale Marsh", ""]], "f": [],
            "ru": [["A Forest Use Permit is needed from age 16", "Fernland Forestry, its page", "https://example.org/permit", "2026-12-30"]]}
    PARC = {"s": ["Town of Fernvale", "Doe Jane", "Fernvale Water Co", "Eastern Band Of Cherokee Indians", "Department Of Military Affairs"],
            "src": [["NC Parcels", "Fernland GIS", "public", "read Dec 18, 2026", "", "k"]], "ez": {"1": ["Fernvale Land Trust", 1], "4": ["Fernvale County", 0, "a farm easement"]}, "f": []}
    ask = "var window = {LAND: %s, PARCELS: %s}, document = {};\n%s\n" % (json.dumps(LAND), json.dumps(PARC), js) + """
    // (the tables load once in a page; here they are in the window already)
    var out = {}, L = window.landLoad(), pop = p => window.landPopup(p, 38, -78), par = q => window.landParcelPopup(q, 38, -78);
    out.base = pop({c: 3, x: 1, a: "M", n: 0, m: 1, d: 2, s: 0}); out.basetip = window.landTip({c: 3, x: 1, n: 0});
    out.tribe = pop({c: 2, a: "T", n: 3, d: 4, s: 0}); out.oldtribe = pop({c: 2, a: "OA", n: 3, d: 4});
    out.forest = pop({c: 0, a: "OA", n: 10, o: 9, s: 0, v: [1], ru: "[0]"}); out.both = pop({c: 0, a: "XA", n: 10, o: 9, s: 0, v: [1, "OA", 0]});
    out.club = pop({c: 3, a: "C", n: 5, o: 6, s: 0, q: 1, v: [0, "OA", 0]}); out.nobody = pop({c: 0, a: "OA", w: 11, s: 0}); out.hunt = pop({c: 3, a: "H", o: 8, u: 12, s: 1});
    out.flag = pop({c: 0, a: "XA", g: [0], o: 9, s: 0, v: [0, "OA", 0]}); out.plain = pop({c: 3, y: 0}); out.ease = pop({c: 3, e: 1, h: 13, a: "XA", s: 0});
    out.farm = pop({c: 3, e: 1, h: 13, z: 14, a: "XA", s: 0}); out.way = pop({c: 3, e: 1, z: 15, a: "UK", s: 0}); out.baretip = window.landTip({c: 3, y: 0}); out.farmpar = par({n: 1, src: 0, y: 0, i: 4});
    out.town = par({n: 0, src: 0, y: 0, pb: 1, i: 0}); out.doe = par({n: 1, src: 0, y: 0, i: 1}); out.tile = par({nm: "Doe Jane", src: 0, y: 0, eh: "", ep: 0});
    out.water = par({n: 2, src: 0, y: 0, i: 2}); out.trust = par({n: 3, src: 0, y: 0, pb: 3, i: 3}); out.guard = par({n: 4, src: 0, y: 0, pb: 2, i: 4});
    JSON.stringify(out)"""
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", ask], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-600:]
    o = json.loads(r.stdout)
    open_ = "Open to the public"
    assert "Military land" in o["base"] and "Closed unless the base says otherwise" in o["base"] and open_ not in o["base"] and "Public land" not in o["base"], o["base"]
    assert "Military land: closed unless" in o["basetip"]
    for k in ("tribe", "oldtribe"):
        assert "The tribe's rules apply" in o[k] and "permit" in o[k] and open_ not in o[k], o[k]
    assert open_ in o["forest"] and "From Fernvale Forests" in o["forest"] and "PAD-US 4.1 (USGS), read Dec 3, 2026" in o["forest"] and "Another list" not in o["forest"], o["forest"]
    assert "A Forest Use Permit is needed from age 16." in o["forest"] and "Fernland Forestry, its page" in o["forest"] and "read Dec 30, 2026" in o["forest"], o["forest"]
    assert "Rules" not in o["club"] and "Closed to the public" in o["both"] and "So says Fernvale Forests" in o["both"] and "PAD-US 4.1 lists it as open to the public" in o["both"], o["both"]
    assert "Ask first" in o["club"] and "members' club's" in o["club"] and open_ not in o["club"] and "PAD-US 4.1 lists it as open" in o["club"], o["club"]
    assert "A city or town" in o["nobody"] and "No source gives its name" in o["nobody"]
    assert "To hunters only" in o["hunt"] and "with a permit" in o["hunt"] and "asement" not in o["hunt"] and "Fernvale Forests (Fernvale DEP), as of 2026" in o["hunt"], o["hunt"]
    assert "No Public Access: Fernvale Marsh" in o["flag"] and "Another record of it lists it as open" in o["flag"], o["flag"]
    assert "No public land recorded here" in o["plain"] and "Treat it as private and ask the owner" in o["plain"] and "layer made Dec 30, 2026" in o["plain"], o["plain"]
    assert "Private land under a conservation easement" in o["ease"] and "Private land under a farm easement" in o["farm"] and "A farm easement, held by Fernvale Land Trust" in o["farm"], o["farm"]
    assert "Private land under a right of way" in o["way"] and "onservation" not in o["way"].split("Names and outlines")[0] and "No public land recorded" in o["baretip"], o["way"]
    assert "A farm easement, held by Fernvale County" in o["farmpar"] and "conservation easement" not in o["farmpar"], o["farmpar"]
    assert "On none of this map" in o["plain"] and "PAD-US 4.1, Fernvale Forests" in o["plain"], o["plain"]
    assert "Held by Fernvale Land Trust" in o["ease"] and "Closed to the public" in o["ease"]
    assert "Publicly owned land" in o["town"] and "Public access not recorded: check with the owner" in o["town"] and ", read Dec 18, 2026" in o["town"]
    assert "Private land" in o["doe"] and "on part of it, held by Fernvale Land Trust" in o["doe"] and "doesn't open it to the public" in o["doe"], o["doe"]
    assert "A conservation easement<" in o["tile"] and "easement" not in o["water"] and "water company's land" in o["water"]
    assert "Tribal land" in o["trust"] and "ask the tribe" in o["trust"] and "Military land" in o["guard"] and "ask the base" in o["guard"], (o["trust"], o["guard"])
    assert not any("undefined" in v or "NaN" in v for v in o.values())
print("ok")
