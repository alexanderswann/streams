"""The parks' fish lists held against the maps' records (audit/scripts/park_fish.py): the kinds by their scientific names, a hybrid and a
fish not in the park are none, steelhead is rainbow's species, and what each side lacks is named."""
import os, sys, tempfile
os.environ["AUDIT_TABLES"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audit", "scripts"))
import park_fish as P

rows = [dict(ScientificName=n, Occurrence=o) for n, o in (
    ("Oncorhynchus clarkii bouvieri", "Present"), ("Oncorhynchus mykiss", "Present"), ("Prosopium williamsoni", "Probably Present"),
    ("Salmo trutta X Salvelinus fontinalis", "Present"), ("Salvelinus namaycush", "Not In Park"), ("Catostomus ardens", "Present"), (None, None))]
assert P.on_list(rows) == {"cutthroat", "rainbow", "whitefish"}
assert P.compare({"cutthroat", "rainbow", "whitefish"}, {"steelhead", "brown", "cutthroat"}) == (["brown"], ["whitefish"])
print("test_park_fish: ok")
