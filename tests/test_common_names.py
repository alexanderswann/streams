"""wqpfish.common_name: a species the maps know keeps a name they know it by (GBIF's "grey trout" is the lake trout)."""
import os, sys
os.environ.setdefault("AREA", "ne_ct")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import troutspecies, wqpfish

wqpfish._names = {"Salvelinus namaycush": "grey trout", "Prosopium williamsoni": "mountain whitefish",
                  "Oncorhynchus virginalis": "black-spotted cutthroat trout", "Oncorhynchus nerka": "sockeye salmon",
                  "Micropterus dolomieu": "smallmouth bass", "Oncorhynchus clarkii x Oncorhynchus mykiss": None, "Chironomus": ""}
got = {s: wqpfish.common_name(s) for s in wqpfish._names}
assert got == {**wqpfish._names, "Salvelinus namaycush": "lake trout",
               "Oncorhynchus clarkii x Oncorhynchus mykiss": "oncorhynchus clarkii x oncorhynchus mykiss"}, got
assert troutspecies.named(got["Salvelinus namaycush"]) == {"lake"}
print("test_common_names: ok")
