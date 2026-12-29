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

## Not tested

- Creeks under 5 sq mi: 71 % of the map's stretches, and no gauge is on one. The card says "a rough guess".
- Fishing itself: no catch rates by flow exist for these creeks. The marks for low and high water are a judgement from the above.
- Any map but Lexington. Snowmelt rivers and the dry West need their own look at `PAR`.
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
