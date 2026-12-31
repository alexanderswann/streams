# May Virginia's cards in the sixth print a middle number? (Dec 31, 2026, 1 pm PT)

Asked by the overview; its rule, set before the numbers: only if the Dec 30 version has 60 or more of 100 July-October days within 50 % on the unseen gauges, counting only days on which a card would print a middle number.

Counted so (fixed before the first run): the range's top at most 4 times its bottom, the estimate 0.1 cfs or more, and 15 sq mi or more in the sixth and the improved table (the fifth has no such limit in Virginia). A gauge's share first, then the mean of the gauges. No USGS request, nothing changed in any model; the 31 frozen files are the same.

## By the letter: 65, so the number stays. But that 65 proves next to nothing
| the 22 unseen gauges (opened Dec 31) | all days | days with a number | gauges | number shown on |
|---|---|---|---|---|
| Dec 30 model | 53 | **65** (rivers redrawn 56 to 74) | 12 | 4 of 100 days |
| improved model | 61 | **72** (66 to 77) | 15 | 35 of 100 days |
| (c) Dec 30 model without coastal plain and N.C. | 56 | 72 | 10 | 4 |
| (c) improved, the same | 66 | 72 | 14 | 42 |

(c) leaves out four: the two gauges of the Blackwater River and the two in North Carolina.
Of the Dec 30 model's 1,565 days with a number 1,403 are one creek's (Laurel Hill Creek, Pennsylvania). The other 11 gauges have 11 to 17 days each: the last day of October, which already goes by November's narrower range. Without that day: 68, at one gauge. Our own line asks for 8.

## The Dec 30 model is not what the sixth ships in Virginia
It failed Virginia's pass line on Dec 30 (limestone, small creeks). So the sixth keeps the usual flow the pages had, set on the card's low flow, with the new news of the day and the range it had. That flow needs the map's own descriptions of a creek and can't be asked at any of the 22, which all lie off the drawn creeks. So neither the 53 nor the 65 is the sixth's. The first report of the blind test should have said this.

What ships was hidden from 21 gauges on the map's own creeks that were unseen until Dec 30, and from 45 open ones:

| days with a number, July to October | fifth (online) | sixth (due) | Dec 30 model | improved |
|---|---|---|---|---|
| **21 on the map, unseen until Dec 30** | 78 (18 gauges, shown on 32 of 100 days) | **75** (18 gauges, 31; redrawn 69 to 81) | 83 (15, 25) | 85 (16, 42) |
| open, river hidden | 67 (44 of 45, 39) | 71 (43 of 45, 40) | 75 (41 of 47, 24) | 81 (40 of 47, 49) |
| both, the same 66 gauges | 70 (62, 37) | 72 (61, 37) | 78 (55, 25) | 82 (55, 47) |
| both, ALL days | 67 | 68 | 74 | 76 |
| November to June, days with a number | 83 | 85 | 92 | 90 |

Without the last day of October the sixth has 77 at 15 gauges (unseen) and 70 at 49 (all 66).
One reservation: that Virginia keeps its old usual flow was decided after these 21 were opened, because the new one did worse there. The old flow never learned from them, but the choice had seen them, so 75 may be a little kind.

## (b) Sixth against fifth: level
At the 61 gauges where both print a number: 71 and 72 (redrawn 0 to +2, the sixth better in 83 of 100). On the 21 unseen alone the sixth is 3 lower (better in 1 of 100), on the open ones 2 higher (99 of 100).

## Where the sixth prints a number at all, July to October
Rehearsal table, 29,506 miles with an estimate: limestone creeks of 25 sq mi and more (696 mi) in any water, and other creeks over 100 sq mi in low water only (1,856 mi together). Everywhere else the range stands alone already. November to June 3,231 to 3,681 mi.

Scripts: z5_ask.py, z6_spread.py, z6_middle.py, z7_show.py (tools/flow_model/steps). Full output:

```

(a) THE 22 UNSEEN, opened Dec 31 (all around the map)
  dec30                                                 22 gauges | all days 53 | with a middle number: 65 at 12 gauges (redrawn 56-74, 60 or more in 78 of 100), all such days in one pool 68 | shown on 4 of 100 days | without the last day of October: 68 at 1 gauges, the most from one gauge 100 % | November to June: 82 at 12, shown on 48
  improved                                              22 gauges | all days 61 | with a middle number: 72 at 15 gauges (redrawn 66-77, 60 or more in 99 of 100), all such days in one pool 72 | shown on 35 of 100 days | without the last day of October: 72 at 15 gauges, the most from one gauge 13 % | November to June: 82 at 15, shown on 68

(c) the same without coastal plain and N.C.
  dec30                                                 18 gauges | all days 56 | with a middle number: 72 at 10 gauges (redrawn 67-76, 60 or more in 100 of 100), all such days in one pool 69 | shown on 4 of 100 days | without the last day of October: 68 at 1 gauges, the most from one gauge 100 % | November to June: 84 at 10, shown on 48
  improved                                              18 gauges | all days 66 | with a middle number: 72 at 14 gauges (redrawn 66-78, 60 or more in 99 of 100), all such days in one pool 72 | shown on 42 of 100 days | without the last day of October: 72 at 14 gauges, the most from one gauge 14 % | November to June: 82 at 14, shown on 78

the 35 unseen until Dec 30
  fifth                                                 21 gauges | all days 68 | with a middle number: 78 at 18 gauges (redrawn 71-84, 60 or more in 100 of 100), all such days in one pool 80 | shown on 32 of 100 days | without the last day of October: 78 at 15 gauges, the most from one gauge 16 % | November to June: 82 at 19, shown on 83
  fifth, not set                                        21 gauges | all days 69 | with a middle number: 80 at 18 gauges (redrawn 73-86, 60 or more in 100 of 100), all such days in one pool 81 | shown on 32 of 100 days | without the last day of October: 80 at 15 gauges, the most from one gauge 16 % | November to June: 83 at 19, shown on 83
  sixth                                                 21 gauges | all days 67 | with a middle number: 75 at 18 gauges (redrawn 69-81, 60 or more in 100 of 100), all such days in one pool 80 | shown on 31 of 100 days | without the last day of October: 77 at 15 gauges, the most from one gauge 16 % | November to June: 84 at 18, shown on 81
  dec30                                                 35 gauges | all days 79 | with a middle number: 87 at 27 gauges (redrawn 85-89, 60 or more in 100 of 100), all such days in one pool 87 | shown on 27 of 100 days | without the last day of October: 87 at 11 gauges, the most from one gauge 13 % | November to June: 94 at 27, shown on 74
  improved                                              35 gauges | all days 78 | with a middle number: 85 at 30 gauges (redrawn 82-89, 60 or more in 100 of 100), all such days in one pool 87 | shown on 56 of 100 days | without the last day of October: 85 at 30 gauges, the most from one gauge 6 % | November to June: 93 at 30, shown on 82
  at the same gauges:
  fifth                                                 21 gauges | all days 68 | with a middle number: 78 at 18 gauges (redrawn 71-84, 60 or more in 100 of 100), all such days in one pool 80 | shown on 32 of 100 days | without the last day of October: 78 at 15 gauges, the most from one gauge 16 % | November to June: 82 at 19, shown on 83
  fifth, not set                                        21 gauges | all days 69 | with a middle number: 80 at 18 gauges (redrawn 74-86, 60 or more in 100 of 100), all such days in one pool 81 | shown on 32 of 100 days | without the last day of October: 80 at 15 gauges, the most from one gauge 16 % | November to June: 83 at 19, shown on 83
  sixth                                                 21 gauges | all days 67 | with a middle number: 75 at 18 gauges (redrawn 68-81, 60 or more in 100 of 100), all such days in one pool 80 | shown on 31 of 100 days | without the last day of October: 77 at 15 gauges, the most from one gauge 16 % | November to June: 84 at 18, shown on 81
  dec30                                                 21 gauges | all days 73 | with a middle number: 83 at 15 gauges (redrawn 81-86, 60 or more in 100 of 100), all such days in one pool 82 | shown on 25 of 100 days | without the last day of October: 81 at 6 gauges, the most from one gauge 22 % | November to June: 93 at 15, shown on 70
  improved                                              21 gauges | all days 73 | with a middle number: 85 at 16 gauges (redrawn 80-89, 60 or more in 100 of 100), all such days in one pool 84 | shown on 42 of 100 days | without the last day of October: 85 at 16 gauges, the most from one gauge 13 % | November to June: 90 at 16, shown on 70

of them on the map's creeks (where all four can be asked)
  fifth                                                 21 gauges | all days 68 | with a middle number: 78 at 18 gauges (redrawn 71-84, 60 or more in 100 of 100), all such days in one pool 80 | shown on 32 of 100 days | without the last day of October: 78 at 15 gauges, the most from one gauge 16 % | November to June: 82 at 19, shown on 83
  fifth, not set                                        21 gauges | all days 69 | with a middle number: 80 at 18 gauges (redrawn 74-86, 60 or more in 100 of 100), all such days in one pool 81 | shown on 32 of 100 days | without the last day of October: 80 at 15 gauges, the most from one gauge 16 % | November to June: 83 at 19, shown on 83
  sixth                                                 21 gauges | all days 67 | with a middle number: 75 at 18 gauges (redrawn 68-81, 60 or more in 100 of 100), all such days in one pool 80 | shown on 31 of 100 days | without the last day of October: 77 at 15 gauges, the most from one gauge 16 % | November to June: 84 at 18, shown on 81
  dec30                                                 21 gauges | all days 73 | with a middle number: 83 at 15 gauges (redrawn 81-86, 60 or more in 100 of 100), all such days in one pool 82 | shown on 25 of 100 days | without the last day of October: 81 at 6 gauges, the most from one gauge 22 % | November to June: 93 at 15, shown on 70
  improved                                              21 gauges | all days 73 | with a middle number: 85 at 16 gauges (redrawn 80-89, 60 or more in 100 of 100), all such days in one pool 84 | shown on 42 of 100 days | without the last day of October: 85 at 16 gauges, the most from one gauge 13 % | November to June: 90 at 16, shown on 70

both unseen sets together
  fifth                                                 21 gauges | all days 68 | with a middle number: 78 at 18 gauges (redrawn 71-84, 60 or more in 100 of 100), all such days in one pool 80 | shown on 32 of 100 days | without the last day of October: 78 at 15 gauges, the most from one gauge 16 % | November to June: 82 at 19, shown on 83
  fifth, not set                                        21 gauges | all days 69 | with a middle number: 80 at 18 gauges (redrawn 74-86, 60 or more in 100 of 100), all such days in one pool 81 | shown on 32 of 100 days | without the last day of October: 80 at 15 gauges, the most from one gauge 16 % | November to June: 83 at 19, shown on 83
  sixth                                                 21 gauges | all days 67 | with a middle number: 75 at 18 gauges (redrawn 69-82, 60 or more in 100 of 100), all such days in one pool 80 | shown on 31 of 100 days | without the last day of October: 77 at 15 gauges, the most from one gauge 16 % | November to June: 84 at 18, shown on 81
  dec30                                                 57 gauges | all days 69 | with a middle number: 80 at 39 gauges (redrawn 76-84, 60 or more in 100 of 100), all such days in one pool 85 | shown on 18 of 100 days | without the last day of October: 85 at 12 gauges, the most from one gauge 12 % | November to June: 91 at 39, shown on 64
  improved                                              57 gauges | all days 71 | with a middle number: 81 at 45 gauges (redrawn 78-84, 60 or more in 100 of 100), all such days in one pool 82 | shown on 48 of 100 days | without the last day of October: 81 at 45 gauges, the most from one gauge 4 % | November to June: 89 at 45, shown on 77
  at the same gauges:
  fifth                                                 21 gauges | all days 68 | with a middle number: 78 at 18 gauges (redrawn 71-84, 60 or more in 100 of 100), all such days in one pool 80 | shown on 32 of 100 days | without the last day of October: 78 at 15 gauges, the most from one gauge 16 % | November to June: 82 at 19, shown on 83
  fifth, not set                                        21 gauges | all days 69 | with a middle number: 80 at 18 gauges (redrawn 74-85, 60 or more in 100 of 100), all such days in one pool 81 | shown on 32 of 100 days | without the last day of October: 80 at 15 gauges, the most from one gauge 16 % | November to June: 83 at 19, shown on 83
  sixth                                                 21 gauges | all days 67 | with a middle number: 75 at 18 gauges (redrawn 68-81, 60 or more in 100 of 100), all such days in one pool 80 | shown on 31 of 100 days | without the last day of October: 77 at 15 gauges, the most from one gauge 16 % | November to June: 84 at 18, shown on 81
  dec30                                                 21 gauges | all days 73 | with a middle number: 83 at 15 gauges (redrawn 80-86, 60 or more in 100 of 100), all such days in one pool 82 | shown on 25 of 100 days | without the last day of October: 81 at 6 gauges, the most from one gauge 22 % | November to June: 93 at 15, shown on 70
  improved                                              21 gauges | all days 73 | with a middle number: 85 at 16 gauges (redrawn 80-89, 60 or more in 100 of 100), all such days in one pool 84 | shown on 42 of 100 days | without the last day of October: 85 at 16 gauges, the most from one gauge 13 % | November to June: 90 at 16, shown on 70

OPEN, river hidden
  fifth                                                 45 gauges | all days 67 | with a middle number: 67 at 44 gauges (redrawn 61-74, 60 or more in 92 of 100), all such days in one pool 70 | shown on 39 of 100 days | without the last day of October: 65 at 34 gauges, the most from one gauge 6 % | November to June: 84 at 44, shown on 94
  fifth, not set                                        45 gauges | all days 67 | with a middle number: 69 at 44 gauges (redrawn 63-75, 60 or more in 98 of 100), all such days in one pool 67 | shown on 39 of 100 days | without the last day of October: 69 at 34 gauges, the most from one gauge 6 % | November to June: 85 at 44, shown on 94
  sixth                                                 45 gauges | all days 69 | with a middle number: 71 at 43 gauges (redrawn 65-78, 60 or more in 99 of 100), all such days in one pool 73 | shown on 40 of 100 days | without the last day of October: 66 at 34 gauges, the most from one gauge 6 % | November to June: 85 at 43, shown on 93
  dec30                                                 47 gauges | all days 74 | with a middle number: 75 at 41 gauges (redrawn 70-79, 60 or more in 100 of 100), all such days in one pool 82 | shown on 24 of 100 days | without the last day of October: 82 at 21 gauges, the most from one gauge 10 % | November to June: 90 at 41, shown on 74
  improved                                              47 gauges | all days 76 | with a middle number: 81 at 40 gauges (redrawn 77-84, 60 or more in 100 of 100), all such days in one pool 82 | shown on 49 of 100 days | without the last day of October: 81 at 40 gauges, the most from one gauge 5 % | November to June: 90 at 40, shown on 80
  at the same gauges:
  fifth                                                 45 gauges | all days 67 | with a middle number: 67 at 44 gauges (redrawn 61-74, 60 or more in 93 of 100), all such days in one pool 70 | shown on 39 of 100 days | without the last day of October: 65 at 34 gauges, the most from one gauge 6 % | November to June: 84 at 44, shown on 94
  fifth, not set                                        45 gauges | all days 67 | with a middle number: 69 at 44 gauges (redrawn 63-75, 60 or more in 98 of 100), all such days in one pool 67 | shown on 39 of 100 days | without the last day of October: 69 at 34 gauges, the most from one gauge 6 % | November to June: 85 at 44, shown on 94
  sixth                                                 45 gauges | all days 69 | with a middle number: 71 at 43 gauges (redrawn 65-78, 60 or more in 99 of 100), all such days in one pool 73 | shown on 40 of 100 days | without the last day of October: 66 at 34 gauges, the most from one gauge 6 % | November to June: 85 at 43, shown on 93
  dec30                                                 45 gauges | all days 75 | with a middle number: 76 at 40 gauges (redrawn 73-80, 60 or more in 100 of 100), all such days in one pool 82 | shown on 25 of 100 days | without the last day of October: 82 at 21 gauges, the most from one gauge 10 % | November to June: 91 at 40, shown on 77
  improved                                              45 gauges | all days 78 | with a middle number: 82 at 39 gauges (redrawn 78-85, 60 or more in 100 of 100), all such days in one pool 82 | shown on 50 of 100 days | without the last day of October: 82 at 39 gauges, the most from one gauge 5 % | November to June: 90 at 39, shown on 81

open and those opened Dec 30, on the map
  fifth                                                 66 gauges | all days 67 | with a middle number: 70 at 62 gauges (redrawn 65-75, 60 or more in 99 of 100), all such days in one pool 73 | shown on 37 of 100 days | without the last day of October: 69 at 49 gauges, the most from one gauge 4 % | November to June: 83 at 63, shown on 91
  fifth, not set                                        66 gauges | all days 68 | with a middle number: 72 at 62 gauges (redrawn 67-77, 60 or more in 100 of 100), all such days in one pool 71 | shown on 37 of 100 days | without the last day of October: 72 at 49 gauges, the most from one gauge 4 % | November to June: 84 at 63, shown on 91
  sixth                                                 66 gauges | all days 68 | with a middle number: 72 at 61 gauges (redrawn 67-77, 60 or more in 100 of 100), all such days in one pool 75 | shown on 37 of 100 days | without the last day of October: 70 at 49 gauges, the most from one gauge 4 % | November to June: 85 at 61, shown on 90
  dec30                                                 66 gauges | all days 74 | with a middle number: 78 at 55 gauges (redrawn 75-81, 60 or more in 100 of 100), all such days in one pool 82 | shown on 25 of 100 days | without the last day of October: 82 at 27 gauges, the most from one gauge 7 % | November to June: 92 at 55, shown on 75
  improved                                              66 gauges | all days 76 | with a middle number: 82 at 55 gauges (redrawn 80-85, 60 or more in 100 of 100), all such days in one pool 83 | shown on 47 of 100 days | without the last day of October: 83 at 55 gauges, the most from one gauge 3 % | November to June: 90 at 55, shown on 78
```
