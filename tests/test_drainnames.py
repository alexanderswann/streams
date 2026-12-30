"""A drainage takes the name of the creek it drains, read on the line at its outlet (drainnames.py): the first real name up the main
stem, NHDPlus's name where the reaches near the outlet are off the map, never a side creek's last piece or the river it joins."""
import os, sys
os.environ.setdefault("AREA", "w_nc")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from shapely.geometry import LineString
import drainnames as D

def rows(*reaches):
    """reaches: (name, x and y of the start, of the end, km2)."""
    return D.stem([LineString([a, b]) for _, a, b, _ in reaches], [n for n, *_ in reaches], [k for *_, k in reaches])

# a creek whose last piece carries its own name, joined near the outlet by a bigger creek: Arroyo Calabasas and Dry Canyon Creek
calabasas = rows(("Arroyo Calabasas", (0, 290), (0, 0), 24), ("Dry Canyon Creek", (0, 5700), (0, 290), 19), ("Arroyo Calabasas", (900, 6000), (0, 290), 5))
assert [r[0] for r in calabasas] == ["Arroyo Calabasas", "Dry Canyon Creek"] and calabasas[0][4]
assert D.pick(calabasas, 24) == "Arroyo Calabasas"
# ... but not of a brook that a creek with twice its channel joins just above the mouth: Allen Brook and Malletts Creek
allen = [("Allen Brook", (0, 660), (0, 0), 61), ("Malletts Creek", (0, 14000), (0, 660), 49), ("Allen Brook", (900, 5000), (0, 660), 11.7)]
assert D.pick(rows(*allen), 61) == "Malletts Creek" == D.pick(rows(*allen), 61, "Allen Brook")
# ... nor of a river on whose line the creek's last piece runs, no water added there; a river that two arms make keeps its name
raystown = rows(("Juniata River", (0, 654), (0, 0), 2492.2), ("Raystown Branch Juniata River", (0, 9000), (0, 654), 2492.1))
assert D.pick(raystown, 2492) == "Raystown Branch Juniata River"
yantic = rows(("Yantic River", (0, 1184), (0, 0), 37.8), ("Bartlett Brook", (0, 8071), (0, 1184), 36.1))
assert D.pick(yantic, 38) == "Yantic River"
# the outlet of a lake cut off by the map's edge: its name is on no other line, so it is no side creek's
dunmore = rows(("Leicester River", (0, 25), (0, 0), 52.3), (None, (0, 1031), (0, 25), 52), ("Sucker Brook", (0, 10300), (0, 1031), 40.4))
assert D.pick(dunmore, 52) == "Leicester River" == D.pick(dunmore, 52, feeder=("Leicester River", 52, 25)) and D.pick(dunmore, 52, feeder=("Sucker Brook", 40, 9300)) == "Sucker Brook"
# ... nor one whose own upper course is a fork of the drainage, not among these reaches (Santiago Creek above Silverado Creek)
santiago = [LineString([(0, 3700), (0, 0)]), LineString([(0, 21000), (0, 3700)])], ["Santiago Creek", "Silverado Creek"], [103, 102.5]
assert D.pick(D.stem(*santiago), 135) == "Silverado Creek" and D.pick(D.stem(*santiago, {"Santiago Creek": 27300.0}), 135) == "Santiago Creek"
# ... nor where a pond breaks the stem above the mouth and the biggest feeder is that creek (Temescal Wash above Prado, not Chino Creek)
chino = rows(("Chino Creek", (0, 501), (0, 0), 729), (None, (0, 1174), (0, 501), 584), ("Chino Creek", (500, 900), (0, 501), 144))
assert D.pick(chino, 729, "Chino Creek", feeder=("Temescal Wash", 561, 8500)) == "Temescal Wash" and D.pick(chino, 729, "Chino Creek", feeder=("Temescal Wash", 400, 8500)) == "Chino Creek"
swamp = rows(("Minister Creek", (0, 340), (0, 0), 96), ("Swamp Creek", (0, 479), (0, 340), 74), ("Minister Creek", (900, 3000), (0, 340), 20))
assert D.pick(swamp, 96, "Swamp Creek", feeder=("Minister Creek", 96, 3500)) == "Swamp Creek"
# ... nor of a slough beside the big river: Camas Slough and the Washougal River
camas = rows(("Camas Slough", (0, 2000), (0, 0), 560), ("Washougal River", (0, 40000), (0, 2000), 540))
assert D.pick(camas, 560, "Camas Slough") == "Washougal River" and D.pick(rows(("Jack Slough", (0, 9000), (0, 0), 90)), 90) == "Jack Slough"
assert D.pick(rows(("Washougal River", (0, 40000), (0, 0), 400)), 560, "Camas Slough") == "Washougal River" and D.pick([], 55, "Columbia Slough") is None
# a side creek's last piece drawn on the river: Winfield Creek and the Susquehanna
winfield = rows(("Winfield Creek", (0, 200), (0, 0), 18088), ("Susquehanna River", (0, 9000), (0, 200), 18060), ("Winfield Creek", (900, 900), (0, 200), 20))
assert D.pick(winfield, 18088) == "Susquehanna River" == D.pick(winfield, 18088, "Susquehanna River")
# NHDPlus's name at the outlet decides between two names of the lower stem (Lake James: the Catawba, with its old bed beside it); without
# it the river with three quarters of the water and most of the channel is not its old bed's either
catawba = rows(("Old Catawba River", (0, 400), (0, 0), 1000), ("Catawba River", (0, 9000), (0, 400), 760), ("Old Catawba River", (900, 900), (0, 400), 240))
assert D.pick(catawba, 1000, "Catawba River") == "Catawba River" and D.pick(catawba, 1000, "Another River") == "Catawba River"
# the reaches near the outlet are not on the map: NHDPlus's name; without one, none (05c takes the biggest feeder's then)
gauley = rows(("Gauley River", (0, 9000), (0, 0), 136))
assert D.pick(gauley, 1430, "Gauley River") == "Gauley River" and D.pick(gauley, 1430) is None and D.pick([], 1430, "Gauley River") == "Gauley River"
assert D.pick([], 90, "Platte River, La") is None
fork = rows(("South Fork Shenandoah River", (0, 72000), (0, 0), 4060))
assert D.pick(fork, 7191, "Shenandoah River") == "Shenandoah River" and D.pick(fork, 7191, "Shenandoah River", own=4520) == "South Fork Shenandoah River"
# ... and where NHDPlus's is a side water's, the creek drawn with half the water or more; a river's, off the map, is its forks' drainage's
widow = rows(("Widow Valley Creek", (0, 9000), (0, 0), 51))
assert D.pick(widow, 71, "Bull Run Slough") == "Widow Valley Creek" and D.pick(widow, 71, "Pit River") == "Pit River" and D.pick(widow, 710, "Bull Run Slough") is None
assert D.pick(rows(("North Fork Willow Creek", (0, 6863), (0, 0), 144)), 265, "Willow Creek") == "Willow Creek"
# unnamed at the outlet, named above; a name high on the stem (under half the water) is a feeder's
assert D.pick(rows((None, (0, 900), (0, 0), 50), ("Bear Creek", (0, 5000), (0, 900), 40)), 50) == "Bear Creek"
assert D.pick(rows((None, (0, 900), (0, 0), 50), ("Bear Creek", (0, 5000), (0, 900), 20)), 50) is None
# a creek and its wash: the longer stretch's name
assert D.pick(rows(("Big Rock Wash", (0, 6000), (0, 0), 144), ("Big Rock Creek", (0, 24000), (0, 6000), 130)), 144, "Big Rock Wash") == "Big Rock Creek"
# a tributary with a drainage of its own: not the river's name on its last piece; the river's own upper course keeps it
muddy = rows(("Greenbrier River", (0, 800), (0, 0), 170), ("Muddy Creek", (0, 9000), (0, 800), 168))
assert D.pick(muddy, 170, "Greenbrier River", {"Greenbrier River"}, "Greenbrier River") == "Muddy Creek"
fontana = rows(("Little Tennessee River", (0, 4600), (0, 0), 1728), (None, (0, 5000), (0, 4600), 3))
assert D.pick(fontana, 1723, None, {"Little Tennessee River"}, "Little Tennessee River") == "Little Tennessee River"
assert D.pick(fontana, 1723, None, {"Little Tennessee River"}, "Tuckasegee River") is None
# one short name and nothing else
assert D.pick(rows(("Eaton Wash", (0, 100), (0, 0), 30)), 30) == "Eaton Wash"
assert D.stem([], [], []) == [] and D.pick([], 5) is None
print("drainnames: ok")
