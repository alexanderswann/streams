# The second blind test: result (opened once, Dec 31, 2026, 12:42:53 pm PT)

Checked before: all 31 files of FROZEN2.json and the pass line unchanged at 12:41:40 pm PT (frozen 11:03 am). Both scripts were tried once more on the rehearsal rivers first, then run once. Vermont and Virginia are used up now; Jackson's 16 gauges are still closed. Nothing in the model is changed for these rivers.

**By PASS-LINE-2.md the improved model passes points 1 to 4 on both maps: it takes the place of the Dec 30 version in the version after the sixth.** Virginia's point 4 passes by one: 61 of 100, the line is 60.

## 1 and 2. The late-summer low flow (mean miss, smaller is better; may be at most 0.03 worse)
| | gauges (rivers) | before | improved | better in, of 100 redraws | verdict |
|---|---|---|---|---|---|
| **Virginia, against Dec 30's:** all | 60 (50) | 0.550 | 0.450 | 99 | pass |
| under 25 sq mi | 26 (26) | 0.628 | 0.528 | 92 | pass |
| limestone | 8 (6) | 0.634 | 0.212 | 100 | pass |
| **Virginia in the box, against the page before:** all | 7 (5) | 0.274 | 0.278 | 40 | pass: level, **no gain** |
| under 25 sq mi | 4 (4) | 0.252 | 0.225 | 69 | under 5: open rivers 0.614 -> 0.552, pass |
| limestone | 0 | | | | none: open rivers 0.652 -> 0.511, pass |
| **Vermont, against Dec 30's:** all | 18 (15) | 0.459 | 0.445 | 73 | pass, a small gain |
| under 25 sq mi | 4 (4) | 0.699 | 0.669 | 87 | under 5: open rivers 0.680 -> 0.538, pass |
| limestone | 1 | 0.286 | 0.306 | 0 | under 5: open rivers 0.796 -> 0.531, pass |
| **Vermont in the box, against the page before:** all | 3 (3) | 0.518 | 0.562 | 26 | under 5: open rivers 0.504 -> 0.423, pass. **These three alone are 0.044 worse** |
| under 25 sq mi | 2 | 0.458 | 0.470 | 24 | under 5: open rivers 0.707 -> 0.584, pass |
| limestone | 1 | 0.199 | 0.306 | 0 | under 5: open rivers 0.537 -> 0.397, pass |

Of the gauges in the boxes (10 in Virginia, 4 in Vermont) 7 and 3 can be compared with the page before; the others stand on no drawn creek, or the page before had no answer without them.

## 3. Days inside the range (at least 75 of 100)
Virginia all year 80, July to October 77: pass. Vermont 82 and 82: pass. Weak: two Virginia creeks under 5 sq mi, 60 in July to October.

## 4. July-October days within 50 % (at least 60 of 100 at 8 gauges)
| | gauges | Dec 30's usual flow | improved | |
|---|---|---|---|---|
| Virginia, all | 22 (19 rivers) | 53 | **61** | better in 98 of 100; the rivers drawn again give 54 to 67, so it may as well lie under 60 |
| under 25 sq mi | 4 | 36 | 64 | |
| limestone | 5 | 41 | 77 | |
| no limestone | 17 | 56 | 56 | no gain |
| Vermont, all | 6 (5 rivers) | 77 | 76 | with the 24 open gauges (70) together 71 at 30: pass |

Within 25 %: Virginia 28 -> 34, Vermont 47 -> 47. All year within 50 %: Virginia 70 -> 73, Vermont 86 -> 85.

**Added at 1 pm: the Dec 30 model's 53 is not the sixth's figure in Virginia.** There the sixth ships the usual flow the pages had before, which can't be asked at these gauges. What it has instead: VIRGINIA-NUMBER-dec31.md.

**What looks bad, plainly**
- Virginia's 61 is far under the 75 its open gauges gave with the river hidden. The open figure must not be told without this one.
- None of the 28 gauges with daily flows stands on a creek the maps draw. So the days are tested around the maps, not on them. The sixth's 63 and 68 are neither proven nor refuted by them.
- The worst: Chopawamsic Creek (2.5 sq mi, one year of days) 15 of 100, the Blackwater River in the coastal plain 28 and 30, New Hope Creek in North Carolina 32, Pocatalico 39. Three got clearly worse: Clear Fork at Clear Fork 59 -> 42, Dry Fork at Beartown 92 -> 76, Blackwater near Dendron 34 -> 28.

## What the cards say today at these gauges
Seven of the gauges stand on a drawn creek and are read by the cards' step: the card shows the gauge's own record there, so it is right by itself. Asked as if the gauge weren't there (whole river hidden):
| | own reading, cfs | card's step today | with the improved model | the model alone |
|---|---|---|---|---|
| Jail Branch, VT, 39 sq mi | 7.1 | 11.7 | 13.3 | 15.1 |
| Sunny Brook, VT, 2.3 | 0.25 | 0.57 | 0.47 | 0.39 |
| South Fork near Orwell, VT, 13 | 1.3 | 5.2 | 2.7 | 1.4 |
| Contrary Creek, VA, 5.6 | 0.70 | 0.32 | 0.38 | 0.44 |
| North Fork Cranberry, WV, 9.8 | 5.8 | 2.1 | 2.8 | 3.6 |
| Cherry River at Fenwick, WV, 151 | 28 | 115 | 75 | 49 |
| Cherry River at Richwood, WV, 86 | 33 | 53 | 39 | 29 |
Mean miss: Vermont 0.904 -> 0.670, Virginia 0.915 -> 0.622. Closer at six of seven, further off at Jail Branch. Seven gauges on six rivers are few; the flow model had never seen them, and they point the way the table for the user does.

Not in the pass line, added after the opening and deciding nothing: the Dec 30 version's days, the cards with the river hidden. The Dec 30 version was run over the open rivers (same rivers hidden) after the opening too, because it had never been run with these same rivers hidden.

Scripts: m62_second_low.py, m13_blind.py; after it z1 to z4 (tools/flow_model/steps). Raw output below.

```
frozen Dec 31, 2026, 11:03 Pacific | opened Dec 31, 2026, 12:42 Pacific

central_vt: 18 gauges on 15 rivers; the flow of before known at 3
  A all                                         18 gauges on  15 rivers | Dec 30's 0.459, improved 0.445, better in 73 of 100 -> True
  A under 25 sq mi                               4 gauges on   4 rivers | Dec 30's 0.699, improved 0.669, better in 87 of 100 -> under 5: the open rivers decide
  A limestone, a fifth of the basin or more      1 gauges on   1 rivers | Dec 30's 0.286, improved 0.306, better in 0 of 100 -> under 5: the open rivers decide
  B in the map's box, all                        3 gauges on   3 rivers | the page before 0.518, improved 0.562, better in 26 of 100 -> under 5: the open rivers decide
  B in the map's box, under 25 sq mi             2 gauges on   2 rivers | the page before 0.458, improved 0.470, better in 24 of 100 -> under 5: the open rivers decide
  B in the map's box, limestone                  1 gauges on   1 rivers | the page before 0.199, improved 0.306, better in 0 of 100 -> under 5: the open rivers decide
  real over estimated, improved: a tenth, half, nine tenths [0.46 0.88 1.32] | within a factor of 1.5: 61 of 100 (Dec 30's 56)

lexington_va: 60 gauges on 50 rivers; the flow of before known at 7
  A all                                         60 gauges on  50 rivers | Dec 30's 0.550, improved 0.450, better in 99 of 100 -> True
  A under 25 sq mi                              26 gauges on  26 rivers | Dec 30's 0.628, improved 0.528, better in 92 of 100 -> True
  A limestone, a fifth of the basin or more      8 gauges on   6 rivers | Dec 30's 0.634, improved 0.212, better in 100 of 100 -> True
  B in the map's box, all                        7 gauges on   5 rivers | the page before 0.274, improved 0.278, better in 40 of 100 -> True
  B in the map's box, under 25 sq mi             4 gauges on   4 rivers | the page before 0.252, improved 0.225, better in 69 of 100 -> under 5: the open rivers decide
  B in the map's box, limestone: none
  real over estimated, improved: a tenth, half, nine tenths [0.51 0.96 2.09] | within a factor of 1.5: 57 of 100 (Dec 30's 47)
exit 0

frozen Dec 31, 2026, 11:03 Pacific | opened Dec 31, 2026, 12:42 Pacific
central_vt of them the old model had: 3 | asked anew without them 3
central_vt closed places in the box 4 stand on a stretch 3 | the old table knows 3

central_vt: 6 closed gauges on 5 rivers, 0 in the box
  all                6 | Jan-Mar 70/91 Apr-Jun 60/87 Jul-Oct 47/76 Nov-Dec 65/90 | inside the range 85 80 82 82
  around             6 | Jan-Mar 70/91 Apr-Jun 60/87 Jul-Oct 47/76 Nov-Dec 65/90 | inside the range 85 80 82 82
  15-100 sq mi       2 | Jan-Mar 54/79 Apr-Jun 57/85 Jul-Oct 36/64 Nov-Dec 54/82 | inside the range 82 86 81 84
  100-1000000000 sq mi   4 | Jan-Mar 77/96 Apr-Jun 62/89 Jul-Oct 53/82 Nov-Dec 70/93 | inside the range 87 77 83 81
  July-October within 50 %, rivers drawn again: [70. 81.]
  PASS 1: same 0 gauges, July-October within 50 %: old nan, new nan -> False
  PASS 2 under 25 sq mi: none 
  PASS 2 limestone, a fifth of the basin or more: none 
  PASS 2 all: none 
  PASS 3: inside the range all year 82, July-October 82 -> True
  PASS 4 (cfs on a card): 6 gauges, 76 of 100 -> False
lexington_va of them the old model had: 4 | asked anew without them 4
lexington_va closed places in the box 10 stand on a stretch 4 | the old table knows 4

lexington_va: 22 closed gauges on 19 rivers, 0 in the box
  all               22 | Jan-Mar 59/85 Apr-Jun 49/76 Jul-Oct 34/61 Nov-Dec 45/73 | inside the range 87 80 77 75
  around            22 | Jan-Mar 59/85 Apr-Jun 49/76 Jul-Oct 34/61 Nov-Dec 45/73 | inside the range 87 80 77 75
  0-5 sq mi          2 | Jan-Mar 46/70 Apr-Jun 57/80 Jul-Oct 34/50 Nov-Dec 33/47 | inside the range 73 81 60 50
  15-100 sq mi      10 | Jan-Mar 61/86 Apr-Jun 50/79 Jul-Oct 37/66 Nov-Dec 47/76 | inside the range 88 82 82 77
  100-1000000000 sq mi  10 | Jan-Mar 60/89 Apr-Jun 46/74 Jul-Oct 31/57 Nov-Dec 46/75 | inside the range 89 77 76 77
  July-October within 50 %, rivers drawn again: [54. 67.]
  PASS 1: same 0 gauges, July-October within 50 %: old nan, new nan -> False
  PASS 2 under 25 sq mi: none 
  PASS 2 limestone, a fifth of the basin or more: none 
  PASS 2 all: none 
  PASS 3: inside the range all year 80, July-October 77 -> True
  PASS 4 (cfs on a card): 22 gauges, 61 of 100 -> True
exit 0

--- after the opening: Dec 30's usual flow on the same days, gauge by gauge

central_vt: 6 gauges, with a Dec 30 answer 6
  all                6 on 5 rivers | July-October within 25/50 %: Dec 30 47/77, improved 47/76 (better in 16 of 100) | all year within 50: 86, 85
  25 and more        6 on 5 rivers | July-October within 25/50 %: Dec 30 47/77, improved 47/76 (better in 16 of 100) | all year within 50: 86, 85
  no limestone       6 on 5 rivers | July-October within 25/50 %: Dec 30 47/77, improved 47/76 (better in 16 of 100) | all year within 50: 86, 85
    01135300   SLEEPERS RIVER (SITE W-5) NEAR ST. JOHNS        42.9 sq mi rock 0.00 years 16.3 | within 50:  64 ->  59 | estimate / real, middle: 1.28 -> 1.33
    01330000   GLOWEGEE CREEK AT WEST MILTON NY                26.0 sq mi rock 0.00 years 16.2 | within 50:  67 ->  68 | estimate / real, middle: 0.82 -> 0.88
    04293500   MISSISQUOI RIVER NEAR EAST BERKSHIRE, VT       479.0 sq mi rock 0.00 years 16.3 | within 50:  71 ->  70 | estimate / real, middle: 1.11 -> 1.13
    04293000   MISSISQUOI RIVER NEAR NORTH TROY, VT           131.0 sq mi rock 0.00 years 16.3 | within 50:  83 ->  83 | estimate / real, middle: 1.04 -> 1.03
    01091000   SOUTH BRANCH PISCATAQUOG RIVER NEAR GOFF       104.0 sq mi rock 0.00 years 16.3 | within 50:  86 ->  84 | estimate / real, middle: 0.88 -> 1.00
    01076000   BAKER RIVER NEAR RUMNEY, NH                    143.0 sq mi rock 0.00 years 16.3 | within 50:  91 ->  92 | estimate / real, middle: 1.03 -> 0.83

lexington_va: 22 gauges, with a Dec 30 answer 22
  all               22 on 19 rivers | July-October within 25/50 %: Dec 30 28/53, improved 34/61 (better in 98 of 100) | all year within 50: 70, 73
  under 25 sq mi     4 on 4 rivers | July-October within 25/50 %: Dec 30 19/36, improved 38/64 (better in 100 of 100) | all year within 50: 57, 71
  25 and more       18 on 15 rivers | July-October within 25/50 %: Dec 30 29/56, improved 33/60 (better in 79 of 100) | all year within 50: 73, 73
  limestone          5 on 4 rivers | July-October within 25/50 %: Dec 30 15/41, improved 41/77 (better in 100 of 100) | all year within 50: 66, 80
  no limestone      17 on 15 rivers | July-October within 25/50 %: Dec 30 31/56, improved 32/56 (better in 53 of 100) | all year within 50: 71, 71
    01660000   S BRANCH CHOPAWAMSIC CREEK NR GARRISONVI         2.5 sq mi rock 0.00 years  1.0 | within 50:  14 ->  15 | estimate / real, middle: 0.10 -> 0.12
    02047500   BLACKWATER RIVER NEAR DENDRON, VA              290.0 sq mi rock 0.00 years 16.3 | within 50:  34 ->  28 | estimate / real, middle: 0.83 -> 0.61
    02049500   BLACKWATER RIVER NEAR FRANKLIN, VA             613.0 sq mi rock 0.00 years 16.3 | within 50:  30 ->  30 | estimate / real, middle: 0.77 -> 0.61
    02097314   NEW HOPE CREEK NEAR BLANDS, NC                  75.9 sq mi rock 0.00 years 16.3 | within 50:  33 ->  32 | estimate / real, middle: 0.39 -> 0.38
    03201000   POCATALICO RIVER AT SISSONVILLE, WV            238.0 sq mi rock 0.00 years 11.3 | within 50:  41 ->  39 | estimate / real, middle: 1.14 -> 1.15
    03202750   CLEAR FORK AT CLEAR FORK, WV                   126.0 sq mi rock 0.00 years 16.3 | within 50:  59 ->  42 | estimate / real, middle: 1.13 -> 1.57
    01643880   BEAVERDAM CREEK AT RT 734 NEAR MOUNTVILL        47.2 sq mi rock 0.00 years 16.3 | within 50:  47 ->  42 | estimate / real, middle: 1.54 -> 1.67
    03073000   South Fork Tenmile Creek at Jefferson, P       180.0 sq mi rock 0.00 years 16.2 | within 50:  44 ->  48 | estimate / real, middle: 1.45 -> 1.33
    0208521324 LITTLE RIVER AT SR1461 NEAR ORANGE FACTO        78.2 sq mi rock 0.00 years 16.3 | within 50:  57 ->  61 | estimate / real, middle: 0.73 -> 0.97
    01615000   OPEQUON CREEK NEAR BERRYVILLE, VA               58.2 sq mi rock 0.38 years 16.3 | within 50:  58 ->  65 | estimate / real, middle: 0.57 -> 1.14
    01609000   TOWN CREEK NEAR OLDTOWN, MD                    148.0 sq mi rock 0.00 years 16.3 | within 50:  63 ->  67 | estimate / real, middle: 1.25 -> 1.19
    03080000   Laurel Hill Creek at Ursina, PA                121.0 sq mi rock 0.00 years 16.3 | within 50:  70 ->  71 | estimate / real, middle: 0.80 -> 0.75
    01595300   ABRAM CREEK AT OAKMONT, WV                      42.6 sq mi rock 0.00 years 14.3 | within 50:  76 ->  73 | estimate / real, middle: 0.91 -> 1.04
    01619000   ANTIETAM CREEK NEAR WAYNESBORO, PA              93.5 sq mi rock 0.63 years 16.3 | within 50:  72 ->  74 | estimate / real, middle: 0.79 -> 0.88
    03212980   DRY FORK AT BEARTOWN, WV                       209.0 sq mi rock 0.00 years 16.3 | within 50:  92 ->  76 | estimate / real, middle: 0.98 -> 1.23
    01636316   SPOUT RUN AT RT 621 NEAR MILLWOOD, VA           21.4 sq mi rock 0.95 years 16.3 | within 50:   9 ->  77 | estimate / real, middle: 0.27 -> 0.71
    01617800   MARSH RUN AT GRIMES, MD                         18.9 sq mi rock 1.00 years 16.3 | within 50:  40 ->  78 | estimate / real, middle: 0.46 -> 1.09
    03198350   CLEAR FORK AT WHITESVILLE, WV                   62.8 sq mi rock 0.00 years 16.3 | within 50:  68 ->  79 | estimate / real, middle: 0.65 -> 0.91
    01591700   HAWLINGS RIVER NEAR SANDY SPRING, MD            27.0 sq mi rock 0.00 years 16.3 | within 50:  65 ->  82 | estimate / real, middle: 1.35 -> 1.15
    01613525   LICKING CREEK AT PECTONVILLE, MD               193.0 sq mi rock 0.00 years 16.3 | within 50:  81 ->  83 | estimate / real, middle: 0.92 -> 0.87
    01583580   BAISMAN RUN AT BROADMOOR, MD                     1.5 sq mi rock 0.06 years 16.2 | within 50:  82 ->  85 | estimate / real, middle: 1.08 -> 1.02
    01616500   OPEQUON CREEK NEAR MARTINSBURG, WV             273.0 sq mi rock 0.59 years 16.3 | within 50:  26 ->  90 | estimate / real, middle: 0.39 -> 0.79
```
