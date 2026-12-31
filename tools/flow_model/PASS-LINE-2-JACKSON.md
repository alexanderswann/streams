# Beside PASS-LINE-2.md: Jackson's 16 closed gauges, what is known of them (Dec 31, 2026, 1:05 pm PT)

PASS-LINE-2.md itself is unchanged (it is frozen by its checksum). None of the 16 is opened. Everything below was found by site numbers, file dates and counts of days; no flow of theirs was read for it.

The list to go by is closed.csv (closed.py): 48 sites, every measuring place on these rivers. 20 of them are in the learning table; 16 of those have a late-summer low and are the test.

## 13015000, Gros Ventre at Zenith (added 1:19 pm PT)
It lies on the closed river of 13014500 (Kelly) and was in both lists of the draw, but not in the first closed.csv. It is not in the learning table (measured only April to September, so no usual flow for a whole year), so the frozen model, its news of the day, the fills and the hidden tests never had it, and it is none of the 16. Two older things did read it, as they read the five below: the old usual flow of Dec 29, and the cards' own step in a real build. The old model's answer for the test is grown without it. So Jackson's test is not touched, and nothing in the rules below changes.

## The live-score session's weather test
It had 3 of the 16 among its gauges, read their 2026 flows from the map's own daily file, and fitted Jackson's day-to-day fall partly on them (told by the overview; that session deletes the results and computes again).
- By the dates in that file they can only be **13011500 Pacific Creek at Moran, 13014500 Gros Ventre River at Kelly, 13019500 Hoback River near Jackson**: the only ones of the 16 with days in 2026. Worked out here, not told.
- **Nothing of that test is in my folders.** What I read of that session is its learning tables and day file of Dec 29 and 30, the page's scripts of Dec 30, and the online pages' tables, the newest of 7:08 am PT today. No figure of the test was told to me. The model was frozen at 11:03 am and is unchanged.

## What is not quite unseen on my own side
- **The five gauges inside the map's box** (the three, and 13019438 Little Granite Creek, 13051000 Trail Creek) are read by the map's own cards, which show their late-summer low, and four of them count in the step's own test in a real build. So "nobody ever saw a number" in PASS-LINE-2.md is too strong for their LOW flow. My table for the user of this noon shows the cards' low of the Gros Ventre and the Hoback, before and after. It was made after the freeze. My own test of that step leaves all closed gauges out, and it lets my figure in on Jackson as well (33 places).
- The old usual flow, which Jackson ships, learned from the same five on Dec 29. The answer grown without them is stored for all five (old_closed.npz) and is the one to compare with.
- Three trial fills of Jackson this morning (7:31, 9:05 and 9:55 am) ran as for a finished map, with every gauge: four or five of the closed ones stand in them as live gauges, and the program learned from their rivers there. None shipped (Jackson's sixth is the page's own table, only moved). The hidden tests leave closed rivers out. The one in the shared notes folder (maps/trial-dec31) is taken out.

- **Seen by me on Dec 31, about 2 pm PT, while checking the sixth's fill:** I printed the map cards' notes, which give the late-summer low at three closed gauges: Pacific Creek (13011500), the Gros Ventre (13014500, with the range at 13015000) and the Hoback (13019500). They are the three that count apart anyway. A summary of lost warnings had also told that the Pacific Creek and Gros Ventre gauges read under the wading line where a warning ends. The model was frozen at 11:03 am and nothing in it was changed. The list of lost warnings no longer reads closed gauges.

- **Written down elsewhere on Dec 31 (told by the overview, not read here):** one reading of the Hoback (13019500) in a code comment of commit 1c3e2bfd, made at 2:16 pm PT and taken out of the code in abbe5e84, but still in the history of claude/test-round-6-trial; and figures of closed gauges in the gaps session's Wyoming note (CHECK-6-jackson.md) between about 2:22 and 2:30 pm. Both are later than the freeze at 11:03 am. That commit is in none of this model's branches or code trees (checked by ancestry alone).

## How they will be judged, fixed now, before anything is opened
1. The three count apart. Every table shows the 13 others, the three, and all 16.
2. **A point is passed only if it holds on the 13 and on all 16.** So the three can stop the model, but never carry it.
3. A group with fewer than 5 gauges among the 13 goes to the open rivers, as PASS-LINE-2.md says, and it is said so.

What that leaves:
| | all 16 | the 13 |
|---|---|---|
| late-summer low, all | 16 | 13 |
| under 25 sq mi | 6 | 6 |
| limestone | 3 | 3: open rivers decide either way |
| in the map's box (point 2) | 5 | 2: the open rivers decide |
| a year or more of days since October 2010 (points 3 and 4) | 5 | 2 (Dinwoody Creek, Medicine Lodge Creek, both off the map): the open rivers decide |

So Jackson's test can judge the low flow, but hardly the days: with all 16 there were only 5 gauges with days, and a number in cfs needs 8.
