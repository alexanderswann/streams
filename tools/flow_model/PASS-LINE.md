# The pass line of the last blind test. Written Dec 30, 2026, 8:55 pm PT, before any closed river was opened
The closed rivers are opened ONCE, after the model, its settings and this page are frozen (FROZEN.json: sha256 of each file). Anything changed after that: these rivers are used up for that map, and it is said so.

A map PASSES when all four hold on its closed rivers:
1. Within 50 % of the real flow on more July-October days than the old model (RESULTS-11 grown without the closed rivers, the page's weighing), on the same gauges and days.
2. No worse than the old model on creeks under 25 sq mi, and on limestone (20 % of the basin or more, by EPA's StreamCat or by our own bedrock layer, whichever sees more): mean miss of the late-summer low and of the July-October days, gauges and hand-measured places together. "No worse": the new one's mean miss is not over the old one's by more than 0.03 (3 %). The low flow is counted a river's share at a time, misses over 1.5 (4.5 times) as 1.5. Fewer than 5 places: the open rivers' hidden test decides, and it is said so.
3. The range holds the real flow on 75 of 100 days or more, all year and in July to October.
4. For cfs on a card: 60 of 100 July-October days within 50 % at 8 hidden gauges or more. Not moved, whatever comes out. A gauge that ended counts if its days are real daily flows since October 2010.
Which usual flow is put to the test on a map was chosen on the open rivers, each hidden, mean of three random splits (code/m32_choose.py, choice.json): the new one; where it is worse than the old one by more than 0.03 on creeks under 25 sq mi, on limestone or at the gauges in July to October, the middle of the two; where that fails too, the old one with the new news of the day. A map that fails 1 or 2 on its closed rivers keeps the old model. One that fails 3 is held back or its range is widened, and then its closed rivers are used up. One that fails 4 shows a range alone.

## What each map keeps closed (whole rivers, drawn by lot before anything was grown)
Two gauges left the closed set on Dec 30, because their low flows were read by accident in another session's report: Flat Creek below Cache Creek and Teton Creek near Driggs. closed_rivers.csv is the list as drawn, closed_rivers_2.csv the one that counts.
| map | closed gauges | on rivers | under 15 sq mi | with a year or more of days since Oct 2010 (we hold them) | of those in the map's box | of those under 15 sq mi | of those under 25 | hand-measured places |
|---|---|---|---|---|---|---|---|---|
| central_vt | 32 | 26 | 8 | 10 | 7 | 4 | 4 | 1 |
| jackson | 28 | 19 | 4 | 5 | 3 | 0 | 0 | 3 |
| lexington_va | 143 | 106 | 43 | 36 | 23 | 3 | 4 | 22 |

Each map's closed rivers are opened once, a map at a time. First Vermont and Lexington. Jackson's stay closed until Wyoming's newer records (branch claude/sources-water) are taken in: it holds only 5 closed gauges with days and keeps its old usual flow meanwhile.
Only rivers with days or hand measurements we hold are looked at. The closed gauges whose records we don't hold yet stay unseen and can serve once more.

What the test can prove: enough gauges for 1, 3 and 4 in Lexington and Vermont. Jackson has under 8 with days: its closed rivers can show the model is wrong there, not that it is right; it keeps a range alone unless USGS's records bring more. Creeks under 15 sq mi: only a handful of closed gauges anywhere; the open rivers' hidden test and the hand-measured places carry that part.
