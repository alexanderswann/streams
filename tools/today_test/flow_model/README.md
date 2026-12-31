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

## A map's flow in cfs, step by step (Central Vermont, 2026-12-30)
1. `scmap.py <map> <features csv>`: EPA StreamCat's soil and climate figures for the map's segments. Without them `lexuse.py` stops: its trees learned with those figures, and on stretches that lack them Vermont's April came out a third too low.
2. `newcard.py <map> <folder>`: the late-summer flow the new map's cards show at each measured place, its river hidden. `f3blank.py <map>`: the usual flow with the figures blanked that most stretches lacked (the stricter test).
3. `cfstest.py <map> <old|new|blank>`: may the cards say cfs? 60 of 100 July-October days within 50 % at hidden gauges, on the same 60 days a gauge and on all days. Vermont: 59 with the old card, 75 with the new one, 73.8 with the figures
   blanked (the number told). `inside.py <map>`: the same gauge by gauge for the range, and for the other months (Vermont: 83 of 100).
4. `rngmap.py <map> <share> write`: the ranges. A class whose own hidden gauges lie outside on most days is widened until 8 of their days in 10 are inside.
5. `claymap.py`: the land on 35 % clay and more, and whether the map's hidden places there fail (at least 5, typically over 2 times off). Vermont: 8 places, 4 times too high; Lexington: 167 places, 1.43 times off, so no rule there.
6. `fit.sh <map> <folder with output/<map>> <name>`: all of it for one build of the map, one command: `fitmap.py` (a new build numbers its stretches again: matched by place), `claymap.py`, `lexfit.sh` (`lexuse.py`, in a build slot),
   `fitpack.sh` (side arms, gauges, `lexflow2.py`, `pack3.py`, `pack4.py`, `claypack.py`), `fitcheck.py` (stops where table and map don't belong together). Then copy both files into `data/today/`.
`../cfs_cards.py <folder or url> [day] [times the readings]` looks at the cards at phone size; run it through `tools/test_site/quiet.py`. The paths of the work folder stand in the shell scripts.
