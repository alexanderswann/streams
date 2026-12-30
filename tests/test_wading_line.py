"""The card's words on wading at high water (todaylive.PAR wade, map_today.js wadeRisk()): the lines start low enough for every
size of creek, and the card warns where the flow isn't known"""
import os, sys
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, f"{HERE}/../scripts")
import todaylive as t

a, b, c = t.PAR["wade"]
care, danger = (lambda sq_mi: a * sq_mi ** c), (lambda sq_mi: b * sq_mi ** c)
# where a usual creek of 1, 10 and 100 sq mi reaches 3.2, 6.5 and 10 sq ft a second at its deepest, fastest place (USGS's measurements)
for sq_mi, safe, child, crews in ((1, 11.2, 30.3, 55.6), (10, 26.1, 70.8, 129.9), (100, 61.0, 165.5, 303.5)):
    assert care(sq_mi) <= safe and danger(sq_mi) <= child < crews, (sq_mi, care(sq_mi), danger(sq_mi))
js = open(f"{HERE}/../scripts/map_today.js").read()
assert "if (q == null || !(q >= 0) || !(R.sq > 0)) return 2;" in js, "without a flow in cfs, or a size, the card warns"
assert ": wading is dangerous" in js and ": wade only with care, and keep children out" in js
assert "look before you wade" in js, "every card says so, warned or not"
# more water than usual, not high for the date: a line only where the day's water takes the creek over the first line (Mossy Creek, 2026-12-29:
# 13 to 15 sq mi, usually about 20 cfs, 43 that day), not on a river that is always over it, nor under it
more = lambda sq_mi, cfs, usual: cfs >= care(sq_mi) and usual < care(sq_mi) and cfs > 1.05 * usual
assert more(15.4, 43, 20) and not more(15.4, 25, 20) and not more(200, 150, 100)
assert "!wade(R) && m != null && u != null && R.sq > 0 && m >= c && u < c && m > 1.05 * u ? wadeRisk(R) || 1 : 0" in js
assert "it may be too high to wade: this flow is a rough estimate" in js
print("ok")
