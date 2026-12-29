# The flow of any stretch today, from all gauges of a region: test scripts (2026-12-29)

Results in plain words: RESULTS-11.md in the overview's notes (live-score/). Nothing here is read by the build, the pages or any score. They run in one scratch folder beside
the spring map's (`../spring/map/README.md`) and name it in full. Order: `f1.py` the natural gauges, their half-months in every year since 1890, daily since October 2010; `f2.py`
each gauge's usual flow in today's climate; `ft.py` what we hold of every drawn reach; `sc.py` EPA StreamCat's rain, air, soil and rock at the gauges' and hand-measured places'
segments (8 small requests); `f3b.py` the usual flow of a stretch without a gauge (trees, hand-measured late-summer flows, the neighbours' leftover); `f4.py` the news of the live
gauges, near ones as the page does and all together (kriged); `f5.py` the table; `rain.py`, `f6.py` rain and snowmelt; `f7.py` how sure; `f8.py` the day of each visit at places
USGS only visited. Each river is hidden with all its gauges and visits; SAME=1 hides only the gauge itself (a stretch on a river that has a gauge elsewhere).
f1, f2, ft, sc and rain run with the project's .venv, the rest with miniconda (scikit-learn).

Order: `f1`, `f2`, `ft` (project's .venv), `sc` (EPA StreamCat, a few small requests), then `chain.sh` (`f3b`, `f4`, `f5`, `f7`, `f8`), `rain.py`, `f6`, `f9` (the page's real blend against the
model, by low, normal and high water), `tab.py` (by map and creek size; SAME=1 is the test with only the gauge itself hidden). f5's "today's page" is a simpler copy of the page's blend: the
tables of RESULTS-11 come from `f9` and `tab`.
