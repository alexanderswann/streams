# The flow model: cfs on any creek stretch, on any day

`scripts/flowest.py` is the one function: stretch, date, live gauges -> cfs, a low and a high end, "measured" or "estimated".
`tools/flow_model/train.py` trains it for a map and fills every stretch, in under half a minute, with the project's own Python:

    .venv/bin/python tools/flow_model/train.py jackson --built output/jackson --out data/today --keep <folder> --prism <prism.npz>

--keep holds EPA StreamCat's rows for the map's segments (steps/a2_streamcat.py <map> and <map>:area fetch them once),
--prism the monthly rain and air grid (steps/a3_prism.py). `--hide closed` leaves out the rivers kept for the last blind test.
`--before <folder>`: the map's table before this model. Where hidden or closed rivers showed the new usual flow worse (tests.json: usual
= half or before; choice by steps/m32_choose.py, verdict.json), it counts half or stands. `--cards`: set on the low flow the map's cards
show, until the map is built with this model's. A newer build that numbers its stretches anew needs nothing: gauges find their stretch.

- `places.npz`: what it learns from. 6,188 natural gauges of the country with their usual flow by month, 1,461 of them by
  half-month (624 from MACH, Zenodo 18686475, CC BY 4.0), and 1,150 places USGS measured by hand. Made by steps/ (a0 to c1, m1_pack.py).
- `flowlearn.py`: the learners. `forest.py`: the forest that answers with the middle of like places, not their mean.
- `describe.py`, `stretches.py`: what describes a creek, the same way at a gauge and at a stretch.
- `range.json`: how far off a day's figure may be (steps/m3_hidden.py, m4_range.py, m4_fit.py): eight days in ten inside.
- `steps/`: every test on the way, by the names the results give them. Not needed to train a map.

## Before a page takes a new table
`words.py <map> --page <folder of the page to be replaced> --old <its build> --built <the new build> --out <folder with the new table> ...` runs after `train.py`, every time: it makes the table's `keep` and `keepq` anew, the half-months in which a warning about big water stays although the new usual flow alone wouldn't give it (only a gauge may take one back). The rule is the page's own (`savewords.py`, `keepwords.py`). `steps/fill_page.sh` runs both.

The table's json says for the cards: `alone` (under so many square miles a range without a number, 15 until the small creeks stand their own hidden-gauge test), `untested` (under so many no hidden gauge stood) and `figures` (stretches, and how many are described without the soil and climate figures).

`wade` (json) and the column `c` (1: limestone in 30 % of the basin or more) are for the words about wading only: `top[c][size][season][water]`, how many times its figure a creek may carry at the most. The page holds figure x the wider of this top and the range's own against the danger line, 30 x (sq mi)^0.37 cfs. The card's range alone would find fewer of the dangerous days on small creeks (`steps/t29_danger.py`, `t30_wade.py`, days in 100 at 28, 43 and 261 hidden gauges):

| | under 5 sq mi | 5 to 15 | over 15 |
|---|---|---|---|
| before this model | 88 | 91 | 95 |
| the new range alone | 85 | 89 | 96 |
| the wider of the two | 90 | 92 | 96 |
