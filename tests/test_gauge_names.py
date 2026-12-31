"""The gauges the flow steps read by their names (flowlib.PLUMBING, ABOVE): led water is out, the creek above it stays in."""
import os
import re
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
os.environ.setdefault("AREA", "jackson")
import flowlib as fl


def creek(name):
    led = re.search(r"\b(?:CN|CANAL|DITCH|FLUME|CONDUIT|TUNNEL|PIPELINE)\b.*\b(?:AB|ABOVE)\b", name, re.I)
    return not re.search(fl.PLUMBING, name, re.I) or bool(re.search(fl.ABOVE, name, re.I) and not led)


for n in ("GRANITE C AB GRANITE C SUPPLEMENTAL, NR MOOSE, WY", "INDIAN CREEK ABOVE RESERVOIR, NEAR ALPINE, WY",
          "SMITH RIVER AB PHILPOTT LAKE", "JACKSON RIVER NEAR BACOVA, VA"):
    assert creek(n), n
for n in ("SAR SUPP GAGE NR MENTONE CA", "GRANITE CREEK SUPPLEMENTAL, NR MOOSE, WY", "TWIN CREEK CANAL ABOVE LAKE", "MILL DITCH AB DAM",
          "GRANITE C BL GRANITE C SUPPLEMENTAL"):
    assert not creek(n), n
print("ok")
