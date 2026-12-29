# Fishing rules: kept, not used yet (2026-12-29)

The user decided that fishing regulations come later, "but we still need to keep track of them". So the rules are collected in one table and
stop there: no card, map layer, score, build step or publish check reads it. What the cards showed before (`11_context.py`'s few special
waters) is unchanged.

## What is kept

`data/seed/rules/rules.csv`: 3,671 rules by water from 17 of the 18 states of the 14 maps (all but Massachusetts); 2,129 of them lie on a creek we draw. One row a rule: state, zone,
water, county, basin and stretch in the source's words, the rule in its words, short plain words, what it closes, the season, the year of the
rule book, the book and its link, the state's own number, how well it is placed, why not, the maps and the miles.

- **closed**: `all year`, `from-to` (a season, or closed outside an open season), `part` (only some of the water), `no`. A water open to other
  fish but closed to trout counts as closed and says "Closed to trout". A closure for salmon, steelhead or bull trout alone is
  `no`. `not known`: the source has a line or a page and we have no words for it, so it may be a closure.
- **placed**: on the state's own line 1,904; the whole creek 28; between the landmarks its words give 24; somewhere on this creek, its stretch
  could not be placed 158; a creek of this name, which one could not be told 15; not placed 1,542 (nearly all outside the maps; `why` says).
- Streams only. A zone's or state's general season (Oregon's Willamette Zone: trout May 22 to October 31) is not a row: it applies wherever no row does.

| state | rules | on our maps | closed all year | closed for a season | part closed | source, year |
|---|---|---|---|---|---|---|
| CA | 347 | 120 | 28 | 32 | 0 | CDFW's rules map and its words, 2021-22 or later; Lassen, Yosemite 2026 |
| OR | 432 | 66 | 12 | 2 | 11 | booklet 2027 |
| WA | 34 | 26 | 11 | 1 | 0 | WDFW's trout rules layer, season 2025/26 |
| ID | 183 | 6 | 0 | 1 | 0 | booklet 2025-2027 |
| WY | 13 | 11 | 2 | 5 | 0 | booklet 2026; Grand Teton |
| PA | 616 | 289 | 7 | 180 | 0 | PFBC's layers and summary 2026 |
| VT | 26 | 26 | 1 | 10 | 0 | ANR's layer and the state's page of each water |
| CT | 123 | 22 | 0 | 0 | 0 | River and Stream Regulations 2026 |
| RI | 2 | 0 | 0 | 0 | 0 | 250-RICR-60-00-10 |
| NC | 1,696 | 1,432 | 0 | 93 | 0 | mountain trout waters 2026-27; Blue Ridge Parkway, Smokies |
| TN | 25 | 12 | 0 | 5 | 0 | TWRA trout regulations; Smokies |
| GA | 63 | 61 | 0 | 0 | 0 | WRD's layer; digest 2026-27 |
| SC | 3 | 3 | 0 | 0 | 0 | digest 2026 |
| VA | 62 | 29 | 0 | 0 | 0 | DWR's special and delayed-harvest pages 2026; Shenandoah, Blue Ridge Parkway |
| WV | 43 | 23 | 0 | 0 | 0 | regulations summary 2026 |
| MD | 1 | 1 | 0 | 1 | 0 | guide 2026 |
| DE | 2 | 2 | 0 | 0 | 0 | guide 2026 |

(The three closed columns count only the rules on our maps.)

## What is missing, and why

- **California's current words.** The table beside CDFW's map gives no year, and three of its sections still carry the page headers of the
  2021-2022 booklet; others name 2022 to 2025. The 2026 booklet (<https://nrm.dfg.ca.gov/FileHandler.ashx?DocumentID=209090&inline>) came as an
  empty file twice: a person must fetch it. Every CA row says 2021 until then. On our maps five of its lines have no words of
  a rule and are `not known`: 7.40(b)(10), 7.40(b)(50)(E)6, 7.50(b)(63), (96), (146).
- **Georgia's rule text** (391-4-3-.14): only the state's layer and the yearly digest are read.
- **Vermont's words** come from the state's page of each of the 26 waters on the map, not from the statutes; the page of Dead Creek at Panton is empty.
- **Massachusetts:** no rule at all; mass.gov refuses programs. For the user: <https://www.mass.gov/doc/2026-guide-to-freshwater-fishing-hunting-and-trapping/download>.
- **Washington 2026/27:** ours is a layer WDFW made for a meeting in September 2025. The pamphlet and the emergency rules are for the user:
  <https://wdfw.wa.gov/fishing/regulations>.
- **Yellowstone:** not checked. The map jackson ends at 44.118 N, just south of the park's line as we know it; no park outline was compared.
- **New York:** none of its special waters lies on our maps (central_pa's strip).
- **Parks by outline** (Sequoia-Kings Canyon, and the general rules of Grand Teton, Shenandoah, the Smokies): rows without a place, because the parks'
  outlines are not among the kept copies.
- **Tennessee's closed days** of single waters (Gatlinburg, Tellico-Citico): tn.gov answers 403. **Cherokee waters** stay with `11_context.py`.
- Lakes; orders during the season (Idaho's and Washington's; Oregon's page of December 18, 2026 closed no trout water of ours).

`data/agency_inventory.csv` says the same source by source (hand-back: `audit/inventory/fishing_rules.csv`).

## Measured so far

- The coordinator checked 31 places with a rule of their own on the published maps (2026-12-29): `fishing_rule` was empty at all 31, six of them closed
  all year. Six maps, all western, have no such column. The six are in the table as closed: Macklin and Pole Creek, Rock Creek (Shasta Co.), Canyon
  and Pinnacle Creek, Kitchen Creek.
- **Drawn creek closed to trout all year: 728 miles, of which 150 have a fish score of 75 or more.** Only surely placed closures are counted (eight more
  are on a creek whose stretch or name is unsure).

| state (map) | closed all year, mi | score 75+, mi | best score | the most miles at 75+ |
|---|---|---|---|---|
| WA (or_cascades) | 282 | 57 | 93 | Wind River tributaries, Washougal River, East Fork Lewis River |
| OR (or_cascades) | 277 | 57 | 100 | Metolius River tributaries, Lookout Creek, Canyon Creek |
| CA (feather_yuba) | 25 | 15 | 95 | Butte Creek (closed to trout), Big Chico Creek |
| CA (la) | 89 | 14 | 92 | San Juan Creek, San Mateo Creek |
| CA (shasta_lassen) | 30 | 4 | 81 | McCloud River tributaries, Rock Creek |
| PA (central_pa) | 9 | 2 | 85 | Kitchen Creek |
| PA (se_pa) | 11 | 0 | 71 | |
| CA (s_sierra) | 5 | 0 | 69 | |

## When it is picked up again

4. **The card.** Closed waters first and unmistakable, right under the name; then the special rule; always with the year and "check the state's
   current rules" with the link. An unsure place reads "part of this creek is closed: read the rule" or "a stretch of this creek has its own
   rule", never a guess, and a closure is never left out. A draft of the place on the card is in the overview's notes
   (`live-score/fishing-rule-first.patch`); drafts of the reach's words and the gate's count are in this branch's first commit (c05582f). A rule says
   nothing of how good a creek is for trout: no wild score moves. For the user: hide the closed creeks, or mark them on the map?
5. **The checks.** In the publish gate as for stocking: for each state the listed closed waters on drawn creeks, all shown as closed; a test for each kind of source.

## Every year

Rule books change every January to July: OR, PA, VA, WV, CT, MD, WY and VT for January; CA in spring with changes to July; WA in July; NC and GA in late summer;
ID every third year. Read the new books before the season, then:

    python -I tools/fishrules_books.py <folder of the states' files>      # books.csv, vt.csv, ca_text.csv
    .venv/bin/python tools/fishrules.py place <map> output/<map>/*/streams_scored.gpkg <folder>      # each map, 1 to 5 minutes, no request
    .venv/bin/python tools/fishrules.py table <folder>                    # rules.csv

`lists.csv` (waters listed on web pages) and `types.csv` (the words of a layer's rule types) are kept by hand; check their years too.
