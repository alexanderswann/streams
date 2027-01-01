# The "Today" fish score: what it is, where its numbers come from, how far off it is

Prototype, Lexington (`lexington_va`) only, 2026-12-28. Code: `scripts/map_today.js` (the page's part), `scripts/todaylive.py`
(its data file, `today_data.js`, and every number of the sum: `PAR`), `data/today/<area>.json` (usual water and air temperatures).

**Today's score = the fish score x how the creek fishes today** (0-100 %). The fish score and the calendar don't change, and
nothing live loads until someone picks "Today (live)" under "When" or presses "How is it today?" on a card.

How it fishes today = the calendar's own sum with four of its terms made live:

| term | from | where no live number is near |
|---|---|---|
| flow | the creek's gauge, else the nearby gauges' standing against their own usual for the date | the usual for the date, and the card says "if its flow is about usual" |
| water temperature | the calendar's estimate for the date + how far the nearby USGS thermometers were off theirs yesterday + the air's change | the air alone, else the usual |
| sun | Open-Meteo's sunshine hours over the day's length | full sun, as the calendar |
| clearness | the season's turbidity x what high or rising water does to it | the season's |

Ice, oxygen, insects and "runs dry some summers" stay the calendar's. Air pressure is shown, not scored.

Below a dam that holds 30 days or more of the creek's mean flow (National Inventory of Dams), only the creek's own gauge counts,
and that gauge never speaks for another creek.

## The flow in cfs (2026-12-29, shown and never scored)

A creek's usual flow for the date (`todaylive.flows`, files `data/today/<area>_flow.*`) x the ratio the sum uses, with the range that held the real flow on 77 days in 100 (the card says about 3 in 4). A range over four times from end to end is shown without a middle number. A map shows cfs only where its own hidden
gauges pass (`todaylive.cfs_ok`: at least 8 gauges, 60 of 100 late-summer days within 50 %; `tests/test_today_cfs.py`): the test's result travels in `_flow.json`. The usual flow is
learned from 896 natural gauges and 1,150 hand-measured places (`flow_model/`, RESULTS-11 in the overview's notes); each river hidden, late-summer days within 25 % of the real flow: 44 in
100, against 32 with the natural-flows model. Its late-summer level is half the card's own low flow (better than either alone on 1,329 hidden places), a stretch USGS measured keeps its own
figure, and what that adds in cfs is added all year (`carry.py`). The ranges are by limestone, size, season and the neighbours' water; on Lexington's 92 hidden rivers 77 days in 100 were inside. No figure below a dam that holds back 10 days or
more, nor on a lake. Made by `flow_model/{lexuse,lowmix,lowmix2,lowmix3,carry,lexflow,rngtab2,pack}.py`.

## Where the cut-offs come from

- **Low water** (`low`: 25 % of the usual -> 0.25, half -> 0.5, 70 % -> 0.72, usual -> 0.9). The user's rule: below its own usual
  is really bad. Studies back harm to trout at about a quarter of the usual flow (Hakala & Hartman 2004, West Virginia, 1999
  drought: 60 % fewer adults); near half they are mixed. They measure trout, not fishing: *trout sightings by day at our own gauges were
  not fewer on low days* (1.04-1.17 of expected), and Virginia's DWR says low water can fish well. In the wet months half the
  season's surplus is counted, so a creek at half its March usual isn't called low.
- **Above usual is best** (`low`: 1.0 from 1.3x the usual). Thin and conflicting: up on the Logan River (Utah), the opposite on the
  River Don (Scotland). So it is worth a tenth, no more.
- **High and blown out** (`high`, `big`). Trout records in the East by day (iNaturalist, 2,944, against the same places in other weeks):
  0.77 of expected at 2-3x the usual, 0.48 over 5x, 0.42 above the 95th percentile. Wading limits of 1-1.7x the median
  in December-May and 2.3-4.6x in June-November agree.
- **Too high to fish** (`tooHigh`, `CAP` in map_today.js). Where a gauge on the river reads about 2.4 times its usual for the date or more, and the flow is over
  the line from which wading is dangerous (`wade`), today's score is at most 14 % of the river's own: over that line USGS's crews waded on 32 of 100 visits,
  under it on 93 and more. It is a judgement on wading, not on trout. An estimate never sets it.
- **How old a reading may be** (`oldq`, `olddam`, `old`). A creek's own gauge counts for 12 hours, below a dam for 6. On days the creeks rise by a quarter or more
  a reading 12 hours old is 11 marks of 100 off in Virginia and 14 in Vermont, one 36 hours old 26 and 25, the gauges near 10 and 13; of high water one 36 hours old
  misses 43 and 62 in 100, the gauges near 7 (`gaps/oldread.py`, 103 gauges). Gauges are seldom late: in 15 builds none of 485 readings was over 2 hours old
  (`gaps/late.py`). Each gauge 20 hours silent in turn on 24 days: no warning lost on its own creek (`gaps/oldq.py`); an old reading goes on warning, it no longer scores.
  Where fewer than three gauges of a map are fresh (a phone without signal since the morning) all count to 36 hours.
- **Mud** (`mud`). 31,000 state turbidity readings beside the gauges' flow that day: 4.9 NTU at the usual, 8.6 at 2-3x, 50 at
  5-8x, muddier while rising. Chattahoochee creel counts: 0.40-0.89 trout an hour under 12 NTU, 0.05 above 18.
- **Heat** (`stop`). No deaths after release under 68 deg F, up to 16 % of rainbows at 73+ (Montana). The 65 deg F for brook trout is agencies'
  advice without a study of deaths behind it, so the card says less there.
- **Pressure.** No study of trout found; not scored.
- **Deeper or shallower** (`depth`): depth goes as flow^0.247 (26 USGS gauges).

## How far off it is

**Flow, by hiding each gauge** (`hide_gauges.py`: the page's own code, 110 days of 2020-2026, 73 gauges not below dams). The mark
is flow and clearness together, 0-100; "usual" is what you'd get by assuming the usual for the date.

| day | cases | estimate off | usual off | under 30 sq mi (6 gauges): estimate / usual off |
|---|---|---|---|---|
| very low (lowest tenth) | 777 | 10 | 47 | 16 / 54 |
| low | 1,496 | 9 | 29 | 14 / 34 |
| usual | 3,992 | 7 | 8 | 10 / 9 |
| high | 1,377 | 13 | 25 | 20 / 25 |
| blown out (top twentieth) | 301 | 11 | 73 | 13 / 75 |
| all | 7,943 | 9 | 21 | 13 / 22 |

The flow itself is typically 17 % off (39 % on blown-out days; under 30 sq mi 24 % and 106 %). Poor-flow days: 84 % called so (64 % under 30 sq mi; none by the
usual). Good days called poor: 0.6 % (1.9 %). The usuals include the test years; a run with usuals from before 2020 gave the same picture.

**Water temperature** (the page's own code on 4,298 hand readings by the states, 150 days of 2023-2026): 2.6 deg F off on average, 3.4 by the usual alone; within
3 deg F 67 % of the time, within 5 deg F 88 %. Under 1 sq mi: 3.9 off. The warning from 66 deg F caught 94 % of readings of 68 or more, and
warned on 11 % of cooler ones. The calendar's usual was partly fitted on readings of the same kind.

**The days ahead**, with the rain that really fell (a forecast will do worse): flow 18 % off after one day (21 % by "same as today"), 48 % after
five (66 %). High days caught: 84 % at one day, 59 % at five.

**By map** (`days_ahead.py`, 2026-12-31): each map's own gauges say whether the common nine numbers fit its creeks, by one rule for all; `data/today/days_ahead.json` holds what differs.
Jackson: "same as today", because creeks fed by snow and springs hardly change from day to day; its card then says that the flow is taken as it is today. Tested on 2026 with the
forecasts of the time (`weather/`: every second day, Apr 15 to Nov 30): Jackson's flow tomorrow 11 % -> 5 % off, in three days 29 -> 11 % (7 gauges). Vermont and Virginia keep the common numbers.
**Jackson is an exception** (the overview, 2026-12-31), not "limit met": its false high-water alarms are 0.0862 for each right one against 0.0856, in the first half 0.082 against 0.043. Taken because
it finds 580 instead of 526 of 620 high-water days, and the ten false ones for tomorrow stood at the line (3 to 19 % off). Seven gauges; the second half's high water is almost all one river's.

**The weather's source** (same test, 94 gauges on the three maps): NBM, ECMWF, GFS or their average make tomorrow's flow no better than the present source (16.5 % off; 16.2 to 17.1), and even
the rain that really fell only brings 15.0. So the page keeps it.

## Central Vermont and Jackson (2026-12-30)

Each gauge hidden, 400 days: Central Vermont 10 off against 23 by the usual, better at 17 of 17 gauges; Jackson 7.3 against 8.8, better at 9 of 13, in winter no
better and no worse (most of its gauges freeze). Water temperature by hand readings (`hand_temps.py`): Central Vermont 2.2 deg F off (199 readings), Jackson 4.5 (151):
the cards say each map's own number (`off` in `data/today/<area>.json`). No figure in cfs on either (`flow_model/rngmap.py`: Central Vermont 59 late-summer days in 100
within 50 %, the bar is 60). Big water has its own test (`flow_model/bigtest.py`, `todaylive.big_ok`). Held against the usual flow of the gauges on rivers of 300 sq mi and more, the page is silent over the line in 9 of 165 half-months (Jackson) and 4 of 111 (Vermont), most of them within 15 % of it (`big_words.py`). A map without its flow files says "often too deep or too fast to wade" by size alone (`rough` in map_today.js). Rain and snow are told apart: only rain lifts a creek.

## Not tested

- Creeks under 5 sq mi: 71 % of the map's stretches, and no gauge is on one. The card says "a rough guess".
- Fishing itself: no catch rates by flow exist for these creeks. The marks for low and high water are a judgement from the above.
- Any map but Lexington, Central Vermont and Jackson. Snowmelt rivers and the dry West need their own look at `PAR`.
- Real forecasts, and creeks below dams without a gauge (never estimated).

## Limits of the services

USGS without a key: 1,000 requests an hour an address; one visitor's "Today" takes 7, and the page left open asks again
every 30 minutes, also when USGS refuses. A "429" means the limit is used up (several tools on one address can do that): the page then says the gauges' numbers are missing, or keeps the last ones of the same day. Open-Meteo: free for
non-commercial use, no key, credit shown (CC BY 4.0). The page asks for the weather at a fixed grid of 20 points and for the
map's gauges, never for the visitor's place or the creek they look at.

## Speed

All 71,336 stretches: about a second of sums on this Mac, in slices of 25 ms, so the map can be moved meanwhile (longest pause 0.06 s
on a computer slowed four times; the whole "Today", readings included, 8 s there). A real iPhone has not been tried.

## For another map

1. `python usual_temps.py <area> <its map3d_core.js>` makes `data/today/<area>.json` (about five minutes).
2. Step `06p_pages` then writes `today_data.js` and puts the choice on the pages; without that file nothing changes on them.
3. `python hide_gauges.py ...` prints that map's own table. Read it before the choice goes live there.

`#...&mode=fish&when=2026-05-10` in a map's address rates a past day (for checks; no button makes it).

## Creeks that springs feed (Lexington's test version, 2026-12-29)

`data/today/<area>_springs.csv.gz.b64` (base64 of the packed table, so a patch carries it as text; a row a drawn reach: the miles under each answer, the answer, why) and
`data/today/<area>_curves.json` (the usual water through the year where a thermometer has stood) switch this on; without them the
page works as before (0 of 71,336 reaches differ on four days). `todaylive.springs()` packs them, `PAR["spring"]`, `["sure"]` and
`["heat"]` hold the numbers, `map_today.js` `springWords()`, `flowFrom()`, `waterFrom()` the words. The tests are on the branch
`claude/live-score-30104f`, `tools/today_test/spring/`.

- **Flow without a gauge on a spring creek**: the neighbours' news in part (0.46 of the last weeks', 0.56 of the months', 0.91 of
  a year's and longer), and 0.35 of the season's swing. Each river hidden (4 rivers, daily since 1950): 9.3 marks off, today's
  way 14.6, "as usual" 13.4. When the neighbours run over 2.8 times their usual, today's way says 1.9 times the real flow, this 1.0.
- **Water**: a creek's own past readings where a thermometer stood within a quarter mile (1,605 reaches), one within a mile on spring
  creeks (105), the kind's own rule on the other spring creeks (52). Elsewhere as before: tested, a thermometer a mile off is no better there.
- **How sure**: the ranges are what the real value fell in on creeks left out, 8 days in 10 (water on spring creeks 9 in 10).
- **Heat warnings** go by the warm end of the range. Readings of 68 deg F and more caught / false among cooler ones, daily highs and
  visits, creeks left out: spring creeks with their own readings 97 / 7.0 % (before 71 / 5.4), by their kind 84 / 4.1 (72 / 5.0);
  partly spring-fed 97 / 11.3 (81 / 6.4); ordinary with their own 97 / 9.3 (80 / 3.7), without 90 / 8.8 (77 / 3.6); not known 87 / 6.3 (65 / 2.3).
- "Not spring-fed" is said as a fact only where it was measured. Where it is a guess the card says "counted as an ordinary creek"
  and how often such creeks turned out steady; where nothing is known, "we don't know if springs feed this creek".

## The maps' own late-summer flow against the learned one (2026-12-29)
`flow_model/` g1, cmp1, g2 (g2slim: without the spring and soil columns), cmp4, cmp5, g3a, g3, in this order: the figure the score reads (`dry_cfs`), the one the cards show (`handflow.py`) and a learned one at 1,733 measured
places, each river hidden. Within 50 % of the measured low at 55, 63 and 67 of 100 places. Better than the cards' on eight maps; no better at telling whether a creek holds 0.1 cfs, which is all the score asks.

`small_brooks.py`: may a brook under 1 sq mi say less than "wading is dangerous" in high water where the map knows no flow in cfs? At 31 gauges on such
brooks, by their neighbours alone: how often the milder words (map_today.js `tiny()`) would have stood, and what the brook then really carried,
yearly peaks too.
