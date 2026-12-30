"""The card's wading warning (todaylive.PAR wade, map_today.js knocks()): starts low enough for every size of creek, and stays
where the flow isn't known"""
import os, sys
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, f"{HERE}/../scripts")
import todaylive as t

a, b = t.PAR["wade"]
start = lambda sq_mi: a * sq_mi ** b
# USGS's 2,195 visits at high water: crews waded 98-100 % of the creeks at these flows; at 300-500 cfs they waded 63 %
assert 7 < start(0.5) < 9 and 24 < start(10) < 26 and 55 < start(100) < 65, [start(x) for x in (.5, 10, 100)]
assert start(500) < 150, "a river's warning starts far under the flows crews stay out of"
js = open(f"{HERE}/../scripts/map_today.js").read()
assert "q == null || !(q >= 0) || !(R.sq > 0) ||" in js, "without a flow in cfs, or a size, the card warns"
assert 'knocks(R) ? ": wading is dangerous" : ""' in js and "X.P.wade[0] * R.sq ** X.P.wade[1]" in js
assert "look before you wade" in js, "every card says so, warned or not"
print("ok")
