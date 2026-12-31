#!/usr/bin/env python3
"""The agencies' own lists of roads and gates (closuretable.GATES): Virginia's wildlife-area gates and Vermont's state land roads (2026-12-30)."""
import os, sys
from shapely.geometry import LineString, Point
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import closuretable as T, roadclosures as RC
by = {s["key"]: s for s in T.GATES}

g = by["Virginia DWR WMA gates"]
assert g["beside"] and g["source"] == by["Virginia DWR WMA roads"]["source"], "a gate on a road of the same agency's list says nothing more"
assert not {"notes", "created_user"} & set(g["fields"].lower().split(","))
assert g["fn"](dict(TYPE="Closed Gate", WMA="Fairystone"))[0] == "closed" and g["fn"](dict(TYPE="Seasonal Gate", WMA="Highland"))[0] == "season"
assert g["fn"](dict(TYPE="Gate", WMA="Highland")) is None and g["fn"](dict(TYPE="Kiosk")) is None
# the gate shuts the area's track, not the street that has the area's name
street, track = LineString([(-200, 30), (200, 30)]), LineString([(0, 5), (0, -400)])
ring = Point(0, 0).buffer(60).exterior
said = ([g["fn"](dict(TYPE="Closed Gate", WMA="Fairystone"))[1]], ["closed"])
assert RC.closing([street, track], [ring], (["Fairystone Farm Lane", None], ["residential", "track"]), said) == [[], [0]]

v = by["Vermont ANR roads"]
assert "Notes" not in v["fields"] and "'ANR'" in v["where"], "people's names stand in the notes; a town's road is the town's to close"
assert v["fn"](dict(RoadClass="Class C", RoadName="Cotton Brook Road"))[:2] == ("closed", "Cotton Brook Road")
assert v["fn"](dict(RoadClass="Class B"))[0] == "season" and v["fn"](dict(RoadClass="Class A")) is None
print("test_agency_gates: ok")
