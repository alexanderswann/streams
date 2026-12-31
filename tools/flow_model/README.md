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
  half-month (624 from MACH, Zenodo 18686475, CC BY 4.0), and 2,000 places USGS and the states' crews measured by hand. Made by steps/all.sh.
- `flowlearn.py`: the learners. `forest.py`: the forest that answers with the middle of like places, not their mean.
- `describe.py`, `stretches.py`: what describes a creek, the same way at a gauge and at a stretch.
- `visits.py`: the usual late-summer low from the days somebody measured a creek, in any month, dry beds too: each visit against that
  day's news of the gauges around, with the creek's own swing learned from its visits (steps/w8_lows.py, w8b_read.py).
- `rocks.py`: from the build's own layers: the share of shale under a creek and all that flows into it (output/<area>/bedrock.gpkg) and the
  springs with a flow on record above it (data/spring_flows.csv.gz, or `--springs <file>`). `flowlearn.own()` says what they change.
- `lows.py`, `hidden_lows.npz`: the model's usual low for the cards' low-flow step (scripts/handflow.py takes it by
  patches/handflow-flow-model.patch): one figure behind the card and the live flow, on each map where the step's own test lets it in.
  It reads StreamCat's rows and prism.npz from data/raw/<area>/_shared/flow/basins (or FLOW_MODEL_KEEP); without them the step is as before.
- `range.json`: how far off a day's figure may be (steps/m3_hidden.py, m4_range.py, m4_fit.py): eight days in ten inside.
- `steps/`: every test on the way, by the names the results give them. Not needed to train a map.
- Two low flows: the card's is the average of each summer's driest month, the middle summer; the model's is the middle day of the lowest
  half-month. In the East the first is 1.16 times the second (991 gauges, steps/w32_cardlow.py, w37_ratio.py). `lows.py` and
  `hidden_lows.npz` hand the cards' step the card's quantity (as_card()); the table itself holds the model's. `shipped.json`: what a table
  set on the card's low keeps of its accuracy (steps/w39_shipped.py).

## Before a page takes a new table
`words.py <map> --page <folder of the page to be replaced> --old <its build> --built <the new build> --out <folder with the new table> ...` runs after `train.py`, every time: it makes the table's `keep` and `keepq` anew, the half-months in which a warning about big water stays although the new usual flow alone wouldn't give it (only a gauge may take one back). The rule is the page's own (`savewords.py`, `keepwords.py`). `steps/fill_page.sh` runs both.

The table's json says for the cards: `alone` (under so many square miles a range without a number, 15 until the small creeks stand their own hidden-gauge test), `untested` (under so many no hidden gauge stood) and `figures` (stretches, and how many are described without the soil and climate figures).

`wade` (json) and the column `c` (1: limestone in 30 % of the basin or more) are for the words about wading only: `top[c][size][season][water]`, how many times its figure a creek may carry at the most. The page holds figure x the wider of this top and the range's own against the danger line, 30 x (sq mi)^0.37 cfs. The card's range alone would find fewer of the dangerous days on small creeks (`steps/t29_danger.py`, `t30_wade.py`, days in 100 at 28, 43 and 261 hidden gauges):

| | under 5 sq mi | 5 to 15 | over 15 |
|---|---|---|---|
| before this model | 88 | 91 | 95 |
| the new range alone | 85 | 89 | 96 |
| the wider of the two | 90 | 92 | 96 |
