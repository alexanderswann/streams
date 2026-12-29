# State of the stream maps

How things are now. Edit this file in place, in the same commit as the change it describes: the rows a change
touches, its open items, and one ledger row when it is published. That commit's message is the record of the change:
what changed, why, and what was measured (longer results go in a note the message names). The history up to
2026-11-23 is in `MULTI_AREA_LOG.md` (frozen) and in git. Units: the data and code are metric, the maps show feet,
miles, square miles, acres and °F (`scripts/units.py`); this file gives both.

## 1. Live now

- **Repository:** github.com/alexanderswann/streams (public since 2026-11-22). The code is on `main`; the site is
  in `docs/` on `gh-pages`, served at alexanderswann.github.io/streams/. Local clones: the project
  (`/Users/mac/Fishing`, `main` tracking `origin/main`) and `publish/streams-site` (`gh-pages`; the live copy is its
  `docs/`). Until 2026-11-23 the maps lived in the `streams/` folder of the personal site repository
  (`publish/alexanderswann.github.io`), which no longer holds them (removed 2026-11-23 02:26).
- **Site:** `gh-pages` at `9acd24d` (2026-11-23 09:04 ET), 12 maps. The four Adirondack maps are built and
  published but listed nowhere (`hidden=True` in `scripts/config.py`).
- **Built from:** `70a8d76`: main as of 2026-11-23 08:02. That is `dd31f7c` (the night's installs: #1 `ee00f41`, #2
  `f71709a`, #4 `a37db23`, #5 `6e0898c`; then #6 `a9919eb`, `491aeba`, `f24e043`, `152b561`, `dd31f7c`; with `f18342c`
  and `8321c1d`), the six fixes installed at 06:09 (`b283368`, `6affd7e`, `b3411bf`, `3b97251`, `94ffe0a`, `83e9b26`;
  all 12 maps rebuilt from the drops, published 07:47 as `762269f`) and the pond-outlet floor `70a8d76` (the 10 maps it
  changes rebuilt from the drops; LA and the Smokies are the 07:47 build's, which it doesn't change).
- **Site size:** 693 MB of GitHub Pages' 1 GB (`du -sh publish/streams-site/docs`, 2026-11-23 09:20).

### Publish ledger (newest first; the builds before 2026-11-23 ran from the working tree, so their code commit is
the one nearest in time)

| Published (ET) | Site | Code | What changed on the maps |
|---|---|---|---|
| 2026-11-23 09:04 | `9acd24d` | `70a8d76` | a pond's outlet creek is drawn whichever way the routing splits its link in the pond: 17 mi more, 43 lake outlets more, none fewer (Howard Pond, a 4.7 ac pond in the High Peaks and the Dime Creek pond back; Dunham Pond Brook back unnamed) |
| 2026-11-23 07:47 | `762269f` | `83e9b26` | a river weaving along a map's edge goes in again where the river stays inside (Minister Creek); water carried across a box edge starts its line where it comes in (Still Brook, a Smokies creek); the West Branch California Aqueduct's floor lines gone; the streams layer's label names the size floor; a break below a lake takes the biggest of the creeks ending equally near it |
| 2026-11-23 06:02 | `9f6e867` | `dd31f7c` | water across swamps follows NHD's channel lines (#6); Blue Ridge Parkway closures by their Status, laid mile by mile; wild brook trout water sized for brook trout; a borrowed flow estimate outside LA never reads drier than no estimate; more swimming holes and falls (OSM creek pools, Overture, Google) and named ponds |
| 2026-11-23 02:19 | `9f778f8` | `6e0898c` | approach times for mid-July (`f18342c`); downloads fall back to the last good copy (`8321c1d`); creeks cut 650 ft below lakes (#1); summer flow never drier than NHD's class, trout records read as flowing (#2); rivers from outside carry their whole drainage, and creeks are drawn down to 0.1 sq mi where NHD maps them year-round or names them (#4); lakes' second outlets drawn as side channels (#5) |
| 2026-11-22 20:42-21:09 | `gh-pages` `d9d18d1`-`7782773` | `194bb83` | nothing: the same maps moved to their own repository, github.com/alexanderswann/streams |
| 2026-11-22 13:31 | `c178411` (old repository) | `945d3ac`, `3747e44` | an empty trout survey no longer halves a reach; a burn of unmapped severity marks nothing down; phone pages: credits on one line, my-location button |
| 2026-11-22 07:59 | `6c72e2e` | `f337bfb`, `e5fe7b2` | a lake ends at NHD's outlet and its water goes on from the top of its way out (Seventh Lake and 70 more lakes) |
| 2026-11-22 02:52 | `4315299` | `52c2139` | the Adirondack lake term counts only within 650 ft below a lake |
| 2026-11-21 23:47 | `d16a885` | `8bdf945` | reaches cut at lake shores; side channels; the stretch below a dam drawn as creek |
| 2026-11-21 22:16 | `6875118` | `40c2aa7` | lakes drain along NHD's lines; a river line below each outlet; the size floor counts carried water |

## 2. Areas

Eight maps, each a set of boxes ("ranges") with its own UTM zone and drive-time home point (`scripts/config.py`):
`la`, `jackson`, `n_georgia`, `central_vt`, `ne_ct`, `lexington_va`, `se_pa`, `smokies`. Adding one is still hand work
(audit finding 9; the general-rules plan in §5).

The four Adirondack maps (`adk_high_peaks`, `adk_northwest`, `adk_southwest`, `adk_southeast`) are archived since
2026-11-30 (the user: "archive everything to do with the Adirondacks for now, i dont want them taking up space on our
1GB that can be used for other things. in all future builds dont do any testing or anything else to do with the
adirondacks"). Their entries sit in config.py's `ARCHIVED_AREAS`, outside `AREAS`, so no step, driver, check or page
builds, tests, lists or publishes them; their data went to the external drive. Their code and rules stay.

`se_pa` reaches the Delaware River since 2026-11-23 (the user: "expand the PA map south and east to the delaware
river", "everything here west of the delaware river", "all the way up"): everything west of the river from Wilmington
Manor and Claymont up past Chester and Philadelphia to Bristol, Morrisville and Washington Crossing, in four boxes
(`brandywine` reaches 4,390.5 km N; new `claymont` and `pennypack_neshaminy`). The boxes reach into New Jersey, and
the map is cut at the state line in the river, as central Vermont's is at the New York line in Lake Champlain.

## 3. Rules in force

One row per rule that decides what the maps show. "Measured on" is where the rule's effect was checked; "all 12"
means it was measured on every map before it went in.

### Routing (`03_hydrology.py`, `03b_stitch.py`, `crossbox.py`)

| Rule | Value | Where | Since |
|---|---|---|---|
| A channel starts where this much drains to a cell | 0.25 km² (0.10 sq mi) | `scripts/config.py:12` | |
| ... and higher up where NHD names the creek or maps it year-round: from the upper end of NHD's named or year-round line (with nothing of NHD's network above it reaching the map's edge), on the terrain's own channel: the first cell down NHD's line that is the wettest within 40 m of it, gathers this much, lies nearest that line, and whose path follows NHD's lines (80 % of its next 200 m within 40 m); the line runs down its D8 path to the first stream, unless under 70 % of it lies within 40 m of NHD's lines. A line of its own, order 1: the stream it joins isn't cut there, and the Strahler order is still counted on the 0.25 km² network (the user's choice, 2026-11-24: named and year-round creeks) | 1 ha (2.5 acres); none within 300 m (980 ft) of the map's edge | `scripts/03b_stitch.py:89`, `scripts/03b_stitch.py:1027` | |
| A pond is a lake for routing only with this much level water | 2 ha (4.9 acres) | `scripts/03b_stitch.py:57` | |
| A lake drains to its outlet along NHD's lines through it | a step off the lines costs 5 along them | `scripts/03b_stitch.py:382` | `dd639bf` |
| A lake ends at NHD's outflow line; its water goes back in at the first cell of its way out | outflow line within 300 m of where the terrain takes the water on | `scripts/03b_stitch.py:59`, `scripts/crossbox.py:289` | `f337bfb` |
| A dead end on the seam between two boxes is mended | gathering 0.25 km² or more | `scripts/03b_stitch.py:293` | |
| A river entering from outside every box brings its whole drainage: each NHDPlus main-path line crossing the outer edge flowing in, at any size, brings NHDPlus's total at its lower end, less what the routing and the edge links already have there; minor arms of split rivers left out; the same water counts once, on NHDPlus's network | water the terrain sends straight back out goes in further down the mapped river, within 15 km (9.3 mi) | `scripts/crossbox.py:33` | `a37db23` |
| Such a river starts as a reach of its own where its water goes in: the terrain path to the first stream line, stopping at a lake whose water leaves the map | | `scripts/crossbox.py:852` | `a37db23` |
| Basins draining off an edge or into a lake are carried | from 0.1 km² | `scripts/crossbox.py:32` | |
| A lake's second outlet is drawn as a side channel, with no water added: an outflow line NHD maps as a channel (StreamRiver, or a path through water into one, with no connector, canal or pipeline first) that the terrain takes the water on down within 300 m, whose path stays on NHD's line for 200 m, and that leads neither back into its lake nor up into a lake standing higher | 0.5 m (1.6 ft) higher | `scripts/03b_stitch.py:67`, `scripts/03b_stitch.py:68` | `6e0898c` |
| Water across a filled flat (a swamp, wetland or valley flat the fill levelled) follows NHD HR's channel lines (StreamRiver, ArtificialPath, Connector; named ones first) to its outlet, and out over a low rim only where the water then stays on that line; the rest of the flat goes the shortest way to a walked line within 100 m, else as pysheds' resolve_flats sends it | a filled flat: 10 cells or more raised 5 cm or more, half the flat at least; a rim of 0.5 m (1.6 ft) at most, crossed within 200 m | `scripts/flatlines.py:38`, `scripts/flatlines.py:43`, `scripts/flatlines.py:630` | `a9919eb` |
| A river from outside whose terrain path leaves over the map's edge within 300 m of the river, while NHD's lines of it stay inside, goes in again at the first point down the mapped river whose path stays in the map for 200 m, runs along NHD's lines and meets no water already taken in | 50 m steps | `scripts/crossbox.py:33` | `6affd7e` |

### Reaches (`05_score.py`, `flowlib.py`)

| Rule | Value | Where | Since |
|---|---|---|---|
| A reach is drawn when it drains this much, counting the water it carries from upstream boxes and lakes | 1 km² (0.39 sq mi) | `scripts/05_score.py:13` | `80b42e8` |
| ... and down to this where NHD maps the link's own line perennial or names it (a name or year-round class it shares with a river 10 times its size alongside is the river's; canals, ditches, pipelines and lines named after one don't count, a name being a built channel's where NHD gives it a built line of the box and its stream lines carry under a tenth of its length); a creek kept this way runs on down to the next kept line (the user's choice, 2026-11-22) | 0.25 km² (0.1 sq mi) | `scripts/config.py:12`, `scripts/05_score.py:132`, `scripts/05_score.py:163`, `scripts/05_score.py:162` | `a37db23`; the canal share `94ffe0a` |
| ... and under it, a line 03b started along NHD's named or year-round lines (above), on the same vote less the test against a bigger stream alongside; the creek it runs into goes on with it to a kept line, from the middle of a link too (a link drawn only for that is marked with them: `low_channel` 2) | | `scripts/05_score.py:420`, `scripts/05_score.py:478` | |
| Those lines (`low_channel` 1 and 2) read the other reaches, but no rule that reads one reach by others reads them: the 0.25 km² network's reaches read as without them (the links meeting at a junction, a lake's second outlet's way and the creek it is a side channel of, the lines laid from a pond's or dam's outlet, an edge or outside the map to the first stream, which end a new line where it meets them, names along a reach and a river and a main stem's name carried down, the floor's and the names' bigger streams beside a reach, the distance below a lake and the cut 200 m below it, the creeks a reach with no estimate is compared with, a creek's reaches for the bare-channel rule, a gauge's creek, trout records, a drop's reach and the road test at its top, drainage and fork names, trailheads, the paths drawn through breaks and across dams, the basins joined across the box edges, a creek end drawn on to a lake's shore, and for a reach a city has buried the trout record nearest it and the stretches drawn above and below it, whose left-out lines keep the mark) | | `scripts/05_score.py:59`, `scripts/05_score.py:1385`, `scripts/scoring.py:163`, `scripts/11_context.py:467`, `scripts/flowlib.py:467`, `scripts/buried.py:234` | |
| A link that starts in a lake of the lakes layer (any size) and isn't kept whole votes again on each part, so a pond's outlet creek doesn't depend on where the routing splits the link in the pond: its first stretch along NHD's path through the lake, where the lake isn't one NHD maps as intermittent and NHD maps a creek below it, and its creek from where it leaves the lake | the path within 20 m, half the stretch in the lake; half the rest of the link within 60 m of an NHD line | `scripts/05_score.py:187`, `scripts/05_score.py:233` | `70a8d76` |
| A link is cut at a lake shore (creek or lake, never both) | where 50 m or more lies on each side | `scripts/flowlib.py:187` | `d06b50b` |
| A side channel of a big river takes the river's values | river 50 km² or more, 10x the channel, within 250 m, 60 % alongside | `scripts/05_score.py:128` | `d06b50b` |
| A creek is cut 200 m (650 ft) below a lake, along the channel the lake's water takes, so the outlet's warmth is in that stretch's own score. The cut is for water temperature only: both pieces keep the line's gradient, NHD class, flow evidence, gauge record, trout records and designations (the user's choice, 2026-11-22) | where the lake term there is 0.5 or more and neither piece is under 50 m | `scripts/flowlib.py:431` | `ee00f41` |
| A lake's second outlet is kept from the lake down to the first link the map keeps on its own, as a side channel of the creek the lake's main outlet starts, and takes that creek's drainage | within 5 km (3.1 mi) | `scripts/05_score.py:246` | `6e0898c` |
| Water carried across an edge two boxes share starts its line where it comes in, as a river from outside does, where the box it enters has no line at that cell | edge links of 0.25 km² or more | `scripts/crossbox.py:852` | `3b97251` |
| A reach a city has buried isn't drawn: no name and no NHD class once the reaches are named, NLCD 2021 impervious cover along it (3 x 3 cells every 20 m) at the value or more, an open OpenStreetMap waterway (not tagged as a tunnel, culvert, covered or underground) within 60 m of under 20 % of it, no NHD line but a pipeline or conduit within 60 m of half of it, no designated trout water within 30 m and no trout record within 300 m whose nearest reach it is; a drop candidate on it goes too, and the steps after it go on along it as before (buried_reaches.gpkg: 05b_flow.py reads it back for the way down to the first modelled reach and the segment it matches, and a path below a dam that runs into it, or whose lake's creek it is, isn't drawn; 05c_drainages.py measures its drainage, buried_areas.csv; the bare-channel test's creeks join through it, and a creek with a buried stretch isn't read bare) (the user's choice, "Option A", 2026-11-24). Two exceptions stay drawn: a reach that carries the outlet NHD maps from a lake of 1 ha or more, and a left-out stretch shorter than 500 m whose creek is drawn above and below it (topographic maps draw a creek through a short culvert; each its own switch, KEEP_LAKE_OUTLETS and KEEP_GAP_UNDER_M) | 40 %; 500 m | `scripts/buried.py:45`, `scripts/05_score.py:1200`, `scripts/05b_flow.py:63`, `scripts/06_map.py:162`, `scripts/scoring.py:383`, `scripts/05c_drainages.py:592`, `scripts/buried.py:220`, `scripts/05_score.py:1205`; downloads `scripts/02h_buried_inputs.py` (`run_mid.sh`, before 05_score) | (this commit) |

### Summer flow (`02b_download_flow.py`, `05b_flow.py`, `flowlib.py`)

| Rule | Value | Where | Since |
|---|---|---|---|
| LA: the class comes from The Nature Conservancy's natural-flow model; elsewhere from NHDPlus's mean flow times a yearly index | "kept flowing" from 0.1 cfs in the dry months | `scripts/flowlib.py:529` | |
| Waterbodies too small to control a creek's base flow | under 8 ha (20 acres) | `scripts/flowlib.py:8` | |
| A gauge's record stands for its creek | 4 km (2.5 mi) along its line; gauges within 500 m are one site | `scripts/flowlib.py:621` | |
| NHD's class is the floor of a borrowed estimate (one scaled from another creek, down a way through a lake, from an off-map lake's line, or one that leaves out a dam's water), and a creek NHD maps perennial reads year-round; only a USGS gauge's record, on the creek or below a diversion, goes lower | perennial 1.0, intermittent 0.35, no class 0.3, no NHD line 0.15, ephemeral 0.05 | `scripts/05b_flow.py:549` | `f71709a` |
| A trout record (trout found since 2016, no later survey finding none) means at least "usually flows" | water 0.69 | `scripts/scoring.py:180` | `f71709a` |
| LA and Jackson (Sentinel-2 greenness): a creek the model rates flowing reads seasonal where its typical summer low is under 0.45 cfs and its channel is bare in late summer, judged per creek between confluences, and only where none of the creek shows water (trout, a dam or tailwater, NHD perennial, open water, a green channel) | bare: under 0.45 in a median summer and 0.5 in every summer; green: 0.67; one creek: reaches within 0.8 of each other's drainage | `scripts/scoring.py:169`, `scripts/scoring.py:174`, `scripts/scoring.py:178` | `f71709a` |
| A reach with no estimate takes the median water of the area's reaches with its NHD label and a drainage within 2 times its own (then 4, then any size, while fewer than 20 match), never below NHD's class | | `scripts/scoring.py:406` | `f71709a` |
| Outside California a popup's "year-round" or "usually flows" carries NHD's doubt where NHD calls the line intermittent or ephemeral or has none | | `scripts/06_map.py:654` | `f71709a` |
| A lake's second outlet takes the water of the creek its lake's main outlet starts where that reads it at least as wet, NHD's class where NHD maps it intermittent or ephemeral, and never reads wetter than the creek it runs into (unless that is on its lake's own river); a trout record on it stands | | `scripts/scoring.py:222` | `6e0898c` |
| Outside LA, where the flow model can't see creeks dry up, a borrowed estimate reads no drier than the larger of NHD's class and what like creeks read; where NHD has no line and it still reads mostly dry, it reads as NHD labels it. In LA NHD's class stays the floor | | `scripts/scoring.py:429` | `152b561` |
| The California maps (TNC's natural flows): what a card says of the flow below a dam (`dry_cfs`, the score's input, stays the ground below the dam alone; the card reads `low_cfs`, `q_ann_cfs`, `flow_from`). A gauge on the reach's own creek: its measured low flow (median and second-lowest of its summers' lowest July-October month) and mean, with the years, on every reach it stands for, dam or not, where the drawn creek runs from the one to the other with no dam or diversion between. Else, with half the drainage or more behind a dam: the dam, named, and no figure. Below lakes with no dam: the model's flow for the whole drainage. The filter, "Similar streams", velocity and stocked score's wading go by the same mean | gauge: since 2011, 5 summers or more; its mean only where 3/4 of them are whole years (350 days) and its highest day is 1.1 times a usual year's; a dam within 100 m (330 ft) of the creek, or of a lake's shore (500 m (1,600 ft) for the National Inventory's) | `scripts/cardflow.py`, `scripts/06_map.py` (`card_flow`) | (this commit) |

### Water temperature (`watertemp.py`)

| Rule | Value | Where | Since |
|---|---|---|---|
| Each area fits summer water temperature to August air (PRISM), elevation and stream size from its measured sites; an area that stops at a state line, from the sites inside its states (New Jersey's coastal-plain streams had warmed southeastern Pennsylvania's fit) | at least 25 sites; must beat "every creek is the average" by 10 % (leave-one-out) | `scripts/watertemp.py:85`, `scripts/watertemp.py:218`, `scripts/watertemp.py:191` | the state-line sites: se_pa expansion |
| Three Adirondack maps add a lake term: the share of a creek's water that has just left a lake (carried past dams and ponds, and what runs on out of a lake along the routing before 03b's outlet) | counts within 200 m (650 ft) below a lake; full up to 50 km², none from 500 km² | `scripts/flowlib.py:315`, `scripts/flowlib.py:371`, `scripts/watertemp.py:208` | `52c2139`, `ee00f41` |
| Tailwaters below dams that release cold water take the elevation part of the thermal term in full | listed per area | `scripts/scoring.py:209` | |
| Full temperature credit up to, none from | 20 °C (68 °F), 25 °C (77 °F) | `scripts/scoring.py:186` | |

### Fish score (`scoring.py`)

| Rule | Value | Where | Since |
|---|---|---|---|
| The score | 100 x water x (0.30 size + 0.30 thermal + 0.15 gradient + 0.25 remoteness) x burn x trout x heat x channel, capped at 100 | `scripts/scoring.py:3` | |
| Trout | x1.2 with trout found in the last 10 years (no later survey finding none) or on a designated trout water or wild trout patch; a survey that found none marks nothing down | `scripts/scoring.py:339` | `945d3ac` |
| A fish record with no coordinates | is placed by what its source does give: an NHDPlus line's number (COMID: it counts for the reaches on that line, no further, where the stream's name agrees; "on this creek"), its site's number in a second table, its stream's LLID (the stream's mouth), or its water's name in a state (and county) where the name is one water's on the map (species stored, no survey record). A zero in a count of one species speaks for that species alone | `scripts/nhdline.py`, `scripts/surveyfiles.py:_rows`, `unplaced`; `scripts/troutdata.py:_usgs_bkt` | 2026-12-29 |
| Catches anglers report by water and town or county (Vermont's Master Angler, Georgia's Trout Slam) | A sighting, no survey: on the water's stretch in the town given; where the town has no such water, the county's one water of that name if it is short; else left out. No angler's name is read | `scripts/vtcatches.py`, `scripts/troutdata.py:_catch_place`, `_catches` | 2026-12-29 |
| BLM's fish distribution lines (Oregon, Washington) | Trout water where a biologist saw the fish (presence verified, field surveyed), as ODFW's lines; opinion, model and verified absence are left out | `scripts/troutdata.py:_blm_or` | 2026-12-29 |
| A survey that caught only stocked trout, where the source tells them apart (CT DEEP; any survey file or document) | A stocking record on the card ("stocked trout caught in 2014"), never "trout found", no wild brook trout, nothing for the score; a sample with a wild trout, or one of unsaid origin, is a trout record as before | `scripts/troutdata.py:_catch`, `_community`, `_ct_samples`; `scripts/fishspecies.py:with_origin` | 2026-12-29 |
| A survey of a lake or pond (by its source, or its water's name) | The lake's: neither trout nor none for the creek beside it | `scripts/troutdata.py:lake_surveys`, `lake_name`; `scripts/11_context.py` | 2026-12-29 |
| Fish seen in a document by people there for something else ("fish seen during a frog survey") | A sighting: trout found, on the creek within 0.9 mi as an iNaturalist sighting, no survey | `scripts/fishdocs.py:is_sighting`; `scripts/11_context.py:record_hits` | 2026-12-29 |
| A document that lists waters and their trout, no survey (the Smokies' 2015 list of brook trout water) | A line on the card with the list's year; no year of trout found, no survey | `scripts/fishdocs.py:is_list`, `scripts/troutdata.py:_documents` | 2026-12-29 |
| One survey both in a report's species table (`data/survey_pdf`) and in the documents' table | Stored once; the card tells the documents' row (method, numbers) | `scripts/troutdata.py:_not_told_again` | 2026-12-29 |
| "Any trout: none" in a document (`data/fish_surveys_documents.csv`) | A survey with no trout only where the method took every fish; a snorkel count, trap or angling that saw none is a line on the card | `scripts/fishdocs.py:every_fish` | 2026-12-29 |
| StreamNet's yearly counts of salmon, steelhead and trout | The latest year that counted a fish, on the stretch counted: salmon and steelhead for the species filter alone, a trout or char a trout record, hatchery fish alone no wild trout | `scripts/troutdata.py:_streamnet_counts` | 2026-12-29 |
| GBIF records whose coordinates are cut off at 0.01 degree (MARIS's, USGS NAS's) | The record stands for the square north-west of the printed point. One named creek in it and no nameless line over 0.8 sq mi beside it (or one such line and no name): recorded on that creek, "within about half a mile" (right 92 % of the time on 763 test squares); several: reported nearby, naming them; a lake alone: the lake. No score reads them, as before. Which datasets: measured (`audit/scripts/gbif_cutoff.py`), never assumed | `scripts/gbiffish.py:placed`, `CUT_OFF`; `scripts/spread.py:square_creek`, `lake_alone` | 2026-12-29 |
| A map GBIF has no fish record for at all | A source not read (missing_sources.json: the publish gate asks after it), not an empty map (w_nc, 2026-12-18) | `scripts/gbiffish.py:records` | 2026-12-29 |
| An agency's rating of long ago (WV DNR, 1975-80), a map of streams fish may spawn in (Idaho DEQ, 2014), a brook trout restoration (TWRA) | Words on the card's "Water class" line, after the state's own class, with their year; no designation, no score. Only for the creek they name, or the reaches on their NHDPlus line, never for what they touch | `data/stream_ratings.csv`, `scripts/troutdata.py:_rated`, `_id_spawning`; `scripts/11_context.py` (`state_class`) | 2026-12-29 |
| Surveys out of documents and files | one reviewed table, `data/fish_surveys_documents.csv` (`scripts/fishdocs.py` refuses a bad row), read by the rules every survey follows; a place only where the document's own words fix it, else the water's name alone (species stored, no survey record) or `survey_unplaced.csv`; stocked fish a survey caught are stocking; a single species not found is that species' card line alone; several methods at one place in one year: the best evidence speaks (`fishdocs.rank`), the others are named, and what the numbers count is said ("trout over 6 in only") | `scripts/troutdata.py:_documents`, `scripts/fishdocs.py:rank`, `says` | 2026-12-29 |
| Yellowstone cutthroat populations | a population the range-wide assessment (2025) marks "No Longer Present" is no trout water; the other trout it lists beside the cutthroat are for the species filter only, never a wild brook trout designation | `scripts/troutdata.py:_yct` | 2026-12-29 |
| DNA tests (USFS eDNAtlas) | a species' DNA found counts as trout found (not as a survey: the warm-water gate still asks for one); a test that did not find its species speaks for that one species there: a line on the card ("DNA test for brook trout: not found, 2020"), never a trout record, never "no trout found", in no score | `scripts/troutdata.py:_edna`, `dna_none`; `scripts/11_context.py:dna_attrs` | 2026-12-29 |
| Burn | fire 2 years ago or less x0.4, 3-5 x0.9, 6+ nothing (the user's "Burn recovery", 2026-11-30; until then 3-5 x0.7, 6-9 x0.9), scaled by the mapped burn severity (BAER, else LANDFIRE's for fires since 2020, 2026-12-10); unmapped severity marks nothing down | `scripts/scoring.py:BURN_YEARS` | `945d3ac`, (this commit) |
| Gradient best band: 1-8 %, nothing 10 points past it; on wild brook trout water 1-12 % (the user's "Steep brook creeks", 2026-11-30) | 8 %, 12 % | `scripts/scoring.py:GRAD_TOP` | (this commit) |
| Heat | from 29 °C (84 °F) of August air down to x0.2 at 30.5 °C (87 °F); never where trout are known or below a dam | `scripts/scoring.py:165` | |
| Built channel by name | x0.2, never where trout are recorded | `scripts/scoring.py:352` | |
| Warm-water gate (the user's choice, 2026-11-25): the estimated summer water temperature at or over the value halves the score, except on a tailwater, where a survey found trout in the last 10 years (no later survey finding none), and on wild brook trout water | 74 °F (23.3 °C), x0.5 | `scripts/scoring.py:186` | (this commit) |
| A minute ridden on the approach counts as this much remoteness (user's choice) | 2 minutes | `scripts/scoring.py:159` | |
| Wild brook trout water is sized for brook trout: its drainage counts six times over, on a reach a wild brook trout designation covers or where a survey found wild brook trout in the last 10 years with no later survey finding none (the user's choice, audit decision 5d) | x6: credit from 0.06 sq mi, full from 3.2 sq mi | `scripts/scoring.py:164`, `scripts/scoring.py:329` | `f24e043` |

### Access (`07_road_closures.py`, `08_hike.py`, `09_drive.py`)

| Rule | Value | Where | Since |
|---|---|---|---|
| Approach times are for mid-July: a closure counts only if, by its own dates and words, it will still be in force on the coming 15 July (winter gates, night work and lapsed closures don't); a counted closure cuts only the road it runs along; one the router can't lay on its road cuts nothing; today's other closures are a dated note | | `scripts/07_road_closures.py:62`, `scripts/roadclosures.py:15` | `f18342c` |
| Fire roads are ridden; a route on a doubtful one is flagged | flagged after 1 minute on it | `scripts/08_hike.py:72` | |
| Walking: trails (and every bike line) up to 15 % grade; along a channel and off trail at a share of trail speed | 0.45 and 0.30 | `scripts/08_hike.py:57`, `scripts/08_hike.py:59` | |
| A point in a lake is reached (on foot, as a route arrives) at the nearest shore cell that can be reached by land (a shore whose own fastest route crosses water doesn't count), or, where it is quicker and no slower than crossing to it, at the quickest mainland shore of its lake (land joined to a road without crossing water, not an island's) with the walk along the shore for its extra distance beyond the nearest charged at the off-trail pace; that second part can't get slower as the network grows (the first could: Cheoah Reservoir 39 -> 128 min with the faint trails and Forest Service roads, 2026-11-25); a Forest Service road record under a lake is cut at the shore | 1.5 km/h (the off-trail pace on the flat); looked for within 3 km beyond the nearest shore | `scripts/08_hike.py:60`, `scripts/08_hike.py:461`, `scripts/02e_access.py:123` | 2026-11-26 (lake rule) |
| Walking runs on every OSM road and trail of the range and on the trail layer's steps and bike paths, which the range's own OSM download lacks (Tallulah Gorge's stairs, 550 m of them, joined no path to the river) | | `scripts/08_hike.py:103` | 2026-11-25 (trails and roads) |
| Faint trails: the agencies' trails OSM lacks (the trail layer's dotted "official only"; not its undrawn water trails) are walked slower than a trail where no OSM way runs, switchbacks and all, never slower than the ground under them; the user, 2026-11-25: "Walk them slower" (OSM's lack of a trail often means it is overgrown) | 0.6 of a trail's speed | `scripts/08_hike.py:58`, `scripts/08_hike.py:304` | 2026-11-25 (trails and roads, follow-up) |
| Official fishing access sites and boat ramps with parking start approach routes where they lie within 400 m (1,300 ft) of an open road (09_drive's snap), so a site at the end of a lane OSM marks private or doesn't map counts; a route starting within 150 m of one is named after it ("park at ...") | 400 m; 150 m | `scripts/08_hike.py:71`, `scripts/08_hike.py:545` | 2026-11-25 (fishing access) |
| The Forest Service roads OSM lacks are walked like the fire roads and ridden as dirt roads, open or closed to cars; a route that rides one for a minute is flagged ("a Forest Service road missing from OpenStreetMap, maybe overgrown or gated"); the user, 2026-11-25: "Draw and ride them" | | `scripts/08_hike.py:110`, `scripts/08_hike.py:268` | 2026-11-25 (trails and roads, follow-up) |
| A bike line has a tread: one off the walked lines above (the trail layer's fire roads and singletrack, access roads, closed stretches) is walked at trail speed once the bike is left, on a faint trail at the faint speed | | `scripts/08_hike.py:255` | |
| Biking | 18 km/h (11 mph) on the flat; dirt x0.7, singletrack x0.5; up to 25 % grade | `scripts/08_hike.py:69` | |
| The bike only until it is left (the user, 2026-11-25: "make it realistic"): ridden on bike lines, walked along roads at walking speed, pushed elsewhere at half of it; once left, never ridden again (skimage with the bike, footlayer.py on foot) | push at 0.5 of walking speed | `scripts/08_hike.py:73`, `scripts/footlayer.py` | |
| Approach routes drawn on a tap (the user's request, 2026-11-24): each reach's route from 08_hike's traceback, its bike and trail-or-road runs on the lines it burned in (a cell takes a line within 7.5 m); a run under 30 m between two of one other kind takes theirs (60 m between off trail and creek bottom, which differ only in the dashes); the route stays after its popup closes until the next tap, and "See it on the map" shows it all (the user's choice); the popup's route and access lines give the legs (bike, the bike walked or pushed, hike) in the order the route takes them, a leg named from 0.05 mi, each kind's minutes shared out over its legs by the route's own minutes (the user, 2026-11-25: "Yes, fix it") | 7.5 m, 30 m, 60 m, 80 m | `scripts/approach_routes.py:50`, `scripts/approach_routes.py:54`, `scripts/approach_routes.py:53`, `scripts/map_routes.js` | |
| Driving: speed by road class; winding roads slower; a trailhead joins a road within 400 m | winding x0.75 | `scripts/09_drive.py:19`, `scripts/09_drive.py:22` | |
| Blue Ridge Parkway: a section closes only when the park's Status column says Closed; in an open section, the milepost ranges its notes call closed; each mile is laid on the Parkway's own OSM lines between the park's milepost points, and a closure with no milepost range closes no road | | `scripts/07_road_closures.py` (`blri_roads`) | `491aeba` |

### Trails and roads (`02d_trails.py`, `02e_access.py`, `trailrules.py`)

The user, 2026-11-24: "there seem to be many different trails missing across the different locations, for example the
rottenwood creek trail in atlanta"; then "Along water + bike paths" (2026-11-25, from three options measured on the 12
maps; numbers in the trails-and-roads notes, `trails-roads.md`).

| Rule | Value | Where | Since |
|---|---|---|---|
| The trail layer: OSM paths, footways, bridleways, steps, bike paths (`highway=cycleway`) and tracks (fire roads); named official trails OSM lacks are added, dotted | an official piece 400 m (1,300 ft) or longer, its median 300 m (1,000 ft) from the OSM paths and tracks and 100 m (330 ft) from the bike paths and steps, with OSM ways of its name within 150 m (500 ft) under a quarter of its length | `scripts/02d_trails.py:129`, `scripts/02d_trails.py:148`, `scripts/02d_trails.py:251` | bike paths and steps: 2026-11-25 (trails and roads) |
| Mountain terrain keeps every way. On flat ground a way is kept when it is named (any name), on a hiking route, follows an official trail, or runs along the water: half its length near a reach the map draws or a lake | relief 100 m (330 ft) within 1 km; 30 m in NE Connecticut and SE Pennsylvania, 50 m in the Adirondacks (`min_relief`); water 150 m (500 ft) | `scripts/02d_trails.py:303`, `scripts/trailrules.py:20` | 2026-11-25 (trails and roads); before, only names like a trail's |
| A sidepath isn't drawn (an unnamed footway, path or bike path beside a car road: the basemap draws the road); it stays in the trail data, so the approach times and the parking test are as before | 60 % of it within 20 m (65 ft) | `scripts/trailrules.py:19`, `scripts/02d_trails.py:309`, `scripts/02d_trails.py:317`, `scripts/06_map.py:1489` | 2026-11-25 (trails and roads) |
| A bike path is a trail; one OSM names as a road (Old Pass Road, Mount Hollywood Drive) or that is a USFS road is a road closed to cars, in the road layer | | `scripts/trailrules.py:26`, `scripts/02e_access.py:195` | 2026-11-25 (trails and roads) |
| Official water trails (NDT's trail type "Water Trail" or surface "Water": the Chattooga River and Toccoa canoe trails, Tennessee's river segments such as "Little River \| Peery's Mill to Coulters Bridge", the Forest Service's Rochester water trail) name no OSM way, draw no line and are no way in the approach times; their pieces stay in the data, undrawn, for the parking test. A saved copy without those columns is refreshed online; offline a line with no type goes by its name | | `scripts/02d_trails.py:190`, `scripts/02d_trails.py:46` | 2026-11-25 (trails and roads); by type, not name: 2026-11-25 (water trails) |
| The road layer: paved roads in mountain terrain or on USFS roads (the basemap draws the rest; town streets never); dirt roads and tracks anywhere, on flat ground when named or along the water; private roads left out | as the trail layer | `scripts/02e_access.py:200` | dirt roads on flat ground: 2026-11-25 (trails and roads) |
| Parking: public lots in mountain terrain, within 300 m (1,000 ft) of a trail the trail rule kept before 2026-11-25 (a bike path only where it follows an official trail: a rail trail), so a town lot by a new greenway or riverside path is no trail parking, or named after a trail ("Power Line Trail Parking") or a way onto the water ("Boat Ramp", a fishing or canoe access) | | `scripts/02e_access.py:224`, `scripts/02e_access.py:234` | 2026-11-25 (trails and roads) |
| The trail layer leaves a fire road to the road layer only where the road layer has that OSM way | | `scripts/06_map.py:1517` | 2026-11-25 (trails and roads) |
| Forest Service roads OSM lacks join the road layer (source "USFS records only", classed by their USFS layer, level and MVUM designation): the pieces of the USFS road lines (open and closed to the public) beyond every way the maps have, long enough, and not an offset copy of an OSM way; each piece is lengthened along its own line to meet the way it was cut from | 40 m (130 ft) from every way; 200 m (660 ft) or longer; a copy: its median within 100 m (330 ft) of an OSM way, or within 300 m (1,000 ft) with 60 % of it beside one running within 30° of its direction | `scripts/trailrules.py:111`, `scripts/02e_access.py:118` | 2026-11-25 (trails and roads, follow-up) |
| Official fishing access sites and boat ramps (the user, 2026-11-25): the states' fish and wildlife agencies' layers for the states a map's boxes reach into, with USFS fishing and boating sites, the Park Service's launches and water access and TVA's ramps; sources whose terms forbid passing the data on or ask to be contacted first are left out (DEC's ArcGIS layers, MassWildlife's, WV DNR's); sites within 75 m are one site (its best type: ramp, launch, pier, walk-in, parking); an OSM lot within 150 m is its parking; kept inside the boxes and near the water the map draws | 75 m; 150 m (500 ft); 1 km (0.6 mi) of a drawn reach or lake | `scripts/accesspoints.py:409`, `scripts/accesspoints.py:441`, `scripts/02e_access.py:258` | 2026-11-25 (fishing access) |

### Lakes, falls, the map, downloads

| Rule | Value | Where | Since |
|---|---|---|---|
| Lakes kept by size, per area (a table keyed by area name: audit finding 9) | 0.5-2 ha | `scripts/05d_lakes.py:44` | |
| A lake's outline from lidar where its surface is level | within 0.3 m; lakes over 600 ha keep NHD's outline | `scripts/05d_lakes.py:57`, `scripts/05d_lakes.py:444` | |
| A drop is a candidate fall | slope 0.25 or more, 8 m (26 ft) or more, on 1 km² or more | `scripts/04_knickpoints.py:16`, `scripts/04_knickpoints.py:17` | |
| Known falls merge OSM, NHD, GNIS, Wikidata, CDFW and the curated lists | | `scripts/02f_known_falls.py:49` | |
| An area that stops at a state line keeps what lies in its states (central Vermont: VT; southeastern Pennsylvania: PA, DE and MD, so not New Jersey across the Delaware); a reach or drop goes by its middle point, except a line lying in the water of the river that is the line (the Delaware above Trenton), kept whole: NHD's river area near the line, since TIGER's line strays up to about 250 m from NHD's centre line; the river's own known falls show with it (Scudders Falls and the Falls of the Delaware at Trenton, on the New Jersey side of the line); no creek profile past the line (New Jersey's creeks in southeastern Pennsylvania's boxes, New York's in central Vermont's) | half its length in NHD's river area within 400 m (1,300 ft) of the line; a falls within 25 m (80 ft) of that water | `scripts/areaclip.py:32`, `scripts/areaclip.py:77`, `scripts/areaclip.py:112`, `scripts/areaclip.py:133`, `scripts/config.py:225`; the map step's lines drawn through breaks go by the same test (`scripts/06_map.py:142`); the falls, `scripts/05_score.py:931`; the profiles, `scripts/creekprofiles.py:56` | se_pa expansion |
| A creek's long profile: NHD's named stream lines and Connectors of all the map's ranges, each line once; an unnamed NHD line along reaches the map names (from OpenStreetMap) takes their name, and a short run between two lines of one name (unnamed, or the creek's own ditch or pipe piece) is the creek's, not a side arm leaving beside its line; the longest path of each and each fork off it (not an arm of a split around an island), 2 km or more, cut to the map's boxes and ended at tidewater as the profile reads it (its channel bottom at or below 0.5 m; none from a head there), for the map's links too; a rise of 5x and 25 km2 in its last fifth and last 2 km is the river it runs into, not its drainage; one spelling per creek whatever its case (NHD's first: the map's "MIne Run" is NHD's Mine Run); a creek no source names gets one too ("Unnamed tributary of <the named line at its outlet>"): NHD's unnamed lines joined in flow direction, the longest path up from each outlet, where the map's unnamed reaches along it drain 2 km2 and score 50 somewhere; a reach links its creek's profile where the one its link opens (profiles.html: of that name, the one with the point nearest the link's) passes within 150 m of its line, measured on the profile's own points, more on a river, and on a river of 100 km2 or more up to twice that for the river's size near it (its braids' arms carry little of their own) where reaches of its name, each touching the next, lead within 3 km to one linked to the same profile; a reach no source names links its unnamed creek's profile where that passes within 150 m of the reach's middle or of both its ends (not a side creek meeting it at one end) | 2 km (1.2 mi), a 0.5 km (0.3 mi) piece in the map; tidewater 0.5 m (1.6 ft) on the channel bottom, the lowest cell within 20 m (66 ft); a gap of 1 km (0.6 mi); 150 m (490 ft) x (drainage / 100 km2 (39 sq mi)) ^ 0.25; an unnamed creek 2 km2 (0.77 sq mi) and fish score 50; the river's size within 500 m (0.3 mi) on a river of 100 km2 (39 sq mi) or more, a chain of 3 km (1.9 mi); a profile's points every 40 m (130 ft) | `scripts/creekprofiles.py:44`, `scripts/creekprofiles.py:46`, `scripts/creekprofiles.py:47`, `scripts/creekprofiles.py:49`, `scripts/creekprofiles.py:61`, `scripts/creekprofiles.py:68`, `scripts/creekprofiles.py:73`, `scripts/creekprofiles.py:76`, `scripts/creekprofiles.py:146`, `scripts/creekprofiles.py:318`, `scripts/creekprofiles.py:558`, `scripts/12_profiles.py:43`, `scripts/06_map.py:1365` | (this commit) |
| Swimming holes and falls also from OSM creek pools and unnamed swimming spots on a creek, Overture Maps places (strictly: a waterfall-category place named falls, cascade or waterfall within 150 m of an NHD creek and not by a lake, a swimming hole within 250 m of a creek; only where no other source has a fall within 1 km, a swimming hole within 300 m, or a fall of that name within 25 km), and Google Maps listings looked up by hand | | `scripts/02f_known_falls.py:400`, `scripts/02f_known_falls.py:408` | `dd31f7c` |
| A named NHD pond is kept under any map's smallest lake size; so are CT DEEP's stocked trout lakes, as PFBC's and NCWRC's are | 0.1 ha (a quarter acre) or more | `scripts/05d_lakes.py:55` | `dd31f7c` |
| The maps open with streams, drainages, the long trail, terrain shading, place and road labels and lakes; everything else off | | | 2026-11-20 |
| A stream popup's specs (the user, 2026-11-25): mean annual flow, NHDPlus V2's gauge-adjusted mean (QE_MA) of the reach's matched line scaled to its drainage as `05b_flow.py` scales the line's summer flows; velocity at that flow by NHDPlus's formula (Jobson 1996); slope, order, drainage; the lower end's elevation (DEM at the reach's lowest cell); below a dam on the California maps the gauge's mean or none (cardflow.py). "Similar streams" highlights the reaches like it, among those the filters keep | flow within x/÷ 2, at most x 1.2 the line's drainage when scaling; slope x/÷ 1.5 (±0.3 points at least); lower end ±750 ft; "wider": x/÷ 3, x/÷ 2 (±0.5), ±1,500 ft | `scripts/streamspecs.py:24`, `scripts/map_specs.js` | (this commit) |
| The stream filters' mean-flow slider (the user, 2026-11-25): the least and the most mean annual flow shown, on the flow the popups' specs line shows; a reach with no flow figure passes no flow limit | any, 0.5, 1, 3, 5, 10, 15, 25, 50, 100, any (cfs) | `scripts/map_filter.js` | (this commit) |
| A download times out, is retried, and falls back to the last good copy with a dated note; a failed download step is retried once, then stops its area | 15 s to connect; a host out after 3 failures in a row | `scripts/netfetch.py:45`, `scripts/netfetch.py:47` | `8321c1d` |
| Every download falls back offline: an empty answer is kept as a last good copy too (02d's USFS closed roads and trails, missing in some box on 9 of the 12 maps; 05_score's OSM names; 05d's GBIF table); 05d's PAD-US copy, whose box follows the lakes, is kept under a name of its own and cut to the box asked; a lidar window every survey has a gap in is remembered, so no lidar tile is read twice | | `scripts/02d_trails.py:70`, `scripts/geomatch.py:17`, `scripts/lakelidar.py:121`, `scripts/netfetch.py:337` | 2026-11-23 (no rebuild needed) |
| A layer read from a saved copy is named in the legends' one line with the copy's day ("⚠ As of Nov 23: fires, land and iNaturalist", one line on a phone; the 2D and 3D legends, and on the phone map under each area for its gauges, closures and trout records); the gauges' label says "as of" for "live". Found from the "(as of ...)" the steps write into the source wording; lakes, trails, roads and falls carry none and keep their NOTE in the log | | `scripts/06_map.py:1847` | 2026-11-24 |
| The site is a web app that keeps maps on the phone: every library comes from the site's `lib/` (no CDN); "Save for offline" stores an area's files (by its `offline.json`, written at publish, whose version tells a saved copy it is out of date), the USGS topo tiles and AWS terrain tiles; Esri and OpenTopoMap tiles are never kept; with no connection the maps switch to the saved topo and our terrain shading; the shared libraries are kept per version (a saved map runs the versions it was saved with, every other page the site's); the offline test ends by itself, with a bar on every page while it is on | topo: the whole area to zoom 13 at most, a view to zoom 16; terrain: zoom 10 / 12; offline test 15 min | `scripts/weblib.py`, `scripts/web/offline.js:35`, `scripts/web/sw.js` | 2026-12-02 (libraries, test) |
| Offline made easy (the user's choices on the offline plan, 2026-11-30): in a Safari tab on an iPhone saving first shows how to put the app on the Home Screen; the app opens at the last map; "Get ready for offline" saves a map whole with its topo, or past the limit the view on the screen, and goes on at the next opening if the app was closed half-way; "Test offline now" checks it as with no connection; the view you stop on and the area around you are kept by themselves, those used longest ago going first; a saved map updates itself up to a size; the sheet's line, the menu and the start page say what is saved; GPX/KML for Gaia GPS and onX, map PDFs, USGS imagery for a saved view; Keep screen on | Get ready: whole map + topo to zoom 13 + terrain to 10 under 250 MB, else the view to zoom 15; kept by itself: 10 x 10 mi to zoom 15 after 8 s still at zoom 11+, up to 300 MB, 3 around you, at most 8 an hour; updates by themselves up to 20 MB; exports: creeks fish 55+ by default, 1,000 items and 4 MB a file | `scripts/web/offline.js` (BIG, AUTO, KEEP_*), `scripts/web/lib/streams/export.js`, `scripts/web/lib/streams/mappdf.js`, `scripts/map_tools.js`, `scripts/map_gauges.js` | (this batch) |
| A USGS gauge's popup shows its latest flow, gauge height and water temperature, asked of the USGS Water Data API by the visitor's browser with no key, and how the flow compares with the usual (the Statistics API's percentiles for the date); the phone keeps each reading and shows the newer of it and the build's with no connection; a saved area keeps its gauges' readings; My Waters (favourite gauges with an ideal flow and height range, green or red) is kept on the device only | a reading asked again after 5 min; a saved area's after 30 min; percentiles once a day; readings kept 60 days (the list's for good); after a 429, no request for 10 min | `scripts/map_gauges.js:35` | (this commit) |
| The site keeps an area's big files gzip-compressed as `<name>.gz` (the very bytes); the pages unpack them in the browser (`lib/streams/load.js`: DecompressionStream, else `inflate.js`), pages opened from disk run the plain files in `output/`; the 2D page's own script is `stream_map.js` and the 3D map's own layers `map3d_layers.js` | `map3d_data.js`, `stream_map.js`, `map3d_layers.js`, `routes_data.js`, `profiles_data.js`, `land_data.js`, `parcels_data.js`, `coverage_data.js` (`weblib.GZ`); gzip level 9 | `scripts/weblib.py` (`pack`, `GZ`), `scripts/web/lib/streams/load.js` | site-gzip |
| A break below a lake is drawn with the values of the creek that carries the most water among those that end equally near its start | within 1 m | `scripts/06_map.py` (`lake_creek`) | `83e9b26` (not yet built) |
| The map step still redraws the streams after the steps that compute them (clips at lake shores, draws through breaks, raises orders) | tables and map differ by about 5,500 mi | `scripts/06_map.py` | audit finding 6; map-step-repairs |

## 4. Sources and licences

| Source | Used for | Terms | Credited |
|---|---|---|---|
| USGS 3DEP, NHD, NHDPlus, GNIS; USGS gauges | terrain, streams, names, flows, drainage checks; the gauges' latest readings, fetched by the visitor's browser (provisional data) | public domain | credits page |
| USGS The National Map topo tiles (USGSTopo) | base map, and the base map saved for offline use | public domain | attribution line |
| AWS Terrain Tiles (Mapzen terrarium) | 3D terrain, and the terrain saved for offline use | open data; sources credited | 3D credits |
| Esri basemaps, OpenTopoMap | base maps and overlays online | not kept for offline use (their terms) | attribution line |
| Noto Sans (protomaps basemaps-assets glyphs) | 3D map labels, served from `lib/glyphs/` | SIL OFL 1.1 | `lib/LICENSES.txt` |
| OpenStreetMap | trails, roads, parking, falls, long trail, waterways (where a city has buried its creeks) | ODbL | attribution line |
| NLCD 2021 impervious cover (USGS, MRLC) | where a city has buried its creeks (`scripts/buried.py`) | public domain | |
| USGS National Digital Trails, USFS | trails, roads, trailheads | public domain | attribution line |
| The Nature Conservancy flow model | LA summer flow | | |
| PRISM | August air temperature | | |
| Sentinel-2 | channel greenness (LA) | | due: added with the next `06_map.py` change (user, 2026-11-22) |
| State fish agencies (CDFW, GA DNR, NCWRC, TWRA, VT F&W, CT DEEP, VA DWR, PFBC, NYSDEC and others named in each record), EBTJV / Trout Unlimited, iNaturalist, GBIF | trout records and designations | PFBC asks for credit | in each record's text |
| data.ny.gov (OPEN-NY) | New York lake and stocking records | free reuse | in text |
| NYSDEC ArcGIS layers | Adirondack trout waters, trout labels, stocking, DEC lands | no distribution outside DEC without permission | in text; the user asks DEC for permission and the pages stay up (2026-11-22) |
| NOAA ENC charts | Lake Champlain depths | redistribution with origin shown | in popups |
| Road closure feeds (`scripts/07_road_closures.py:835`) | closures, dated note | | tooltip |
| gawaterfalls.com; about 85 falls from other guide sites | known falls | no licence stated; kept as is (user, 2026-11-22) | line + popup |
| World Waterfall Database, nnywaterfalls.com | known falls | full use allowed (owners, per the user, 2026-11-22) | popup |
| Google Maps, Apple Maps | single points looked up by hand: Triple Buckets (Apple), 17 falls and swimming holes (Google, `data/known_falls_curated.csv`, since `dd31f7c`) | allowed: academic use (user, 2026-11-22) | popup |
| Overture Maps places (Overture Maps Foundation) | falls and swimming holes, by a strict rule (§3) | CDLA-Permissive-2.0; Foursquare's places Apache-2.0 | credits, with Foursquare's notice, on maps that show its places (since `dd31f7c`) |

## 5. Open items

| Item | Found | Owner | Needs | State |
|---|---|---|---|---|
| The map step draws what the pipeline computed (#7, phase 2) | audit finding 6 | map-step-repairs | the user's OK on its trial numbers | a 12-map trial on `70a8d76` (patch `0bdc85fa`), numbers about 10:15; then the user's OK |
| Small wrong labels: "order 7" on 520 lines, 3,601 dead lake links, 142 "-0 min" | audit finding 14 | map-step-repairs (in #7, or a phase 3) | | planned |
| Named creeks the floor's vote misses where the terrain's path runs 40-85 m off NHD's line, read by their name along the link; with it a name whose generic term is a ditch's or canal's reads as a canal's (The Zanja, Magazine Ditch, Main Ditch: 2.0 mi intended) | edges-and-floor | edges-and-floor | | patch `7a0556c9` on `70a8d76`; scratch build from `pub_9acd24d`, then prehandoff |
| Reach names and NHD classes read along the reach too, with the same big-river guards: Dunham Pond Brook's outlet reach was named and year-round until #6 (`9f6e867`, 06:02), not drawn 06:02-09:04, and is back unnamed and "usually flows" since `9acd24d` | `70a8d76` | edges-and-floor | | after the name test |
| Two unnamed creeks in the Fivemile River's drainage (NE Connecticut, 0.43 and 0.79 km²) read "seasonal" in place of "usually flows" since `70a8d76`: the borrowed-estimate floor takes what like unmapped creeks mostly read, and the new pond outlets tip that majority | `70a8d76` | flow-class | | fixed by typical-own `3934936c`, with #7 |
| Lake outlets not drawn since #6: the northern Star Mountain Pond's (High Peaks; its water forms no link in the new routing) and Bautista Creek below Hog Lake (LA; its link starts on an unmapped creek above the lake) | `a9919eb` | stream-burning, edges-and-floor | | listed exceptions |
| 79 drawn LA pieces (46 mi) on creeks NHD doesn't map read "mostly dry" where the maps said "NHD unmapped" before 2026-11-22: `05b_flow.py` must record which borrowed estimates came through a lake, another box or an off-map lake | `152b561` | flow-class | | with the next `05b_flow.py` rerun (#7) |
| Rice's Falls, four lake outlets and North Teton (#6's follow-ups) | stream-burning | stream-burning | | trial |
| The 650 ft cut below lakes for the five second-outlet lines | second-outlets | second-outlets | | patch ready; tested on #7's build |
| Popups at confluences list the creek's own trout label first (label order only; no score change) | tributaries-labeled-with | tributaries-labeled-with | user chose this (2026-11-22) | patch rebased on `83e9b26`; rides with #7 |
| Rules written for one place replaced by rules from the data, so a new area just works; with them a publish gate that refuses failed or mixed builds, and smaller pages | audit findings 9, 10, 12 | general-rules | user said yes (2026-11-22) | planned, one install at a time after #7 |
| Sentinel-2 credit line | audit finding 11 | | user, 2026-11-22 | with the next `06_map.py` change |
| "CA State Parks" on 178 New York trail pieces | audit finding 14 | general-rules | | planned (06_map) |
| Burn severity for the 2017-2022 fires the Forest Service layer no longer holds | score-evidence | none | the user's call | open |
| The cfs figure runs about 3x high on small Vermont creeks and 7x in Tallulah Gorge | audit finding 2 | none | | open |
| NYSDEC permission for its layers on the four Adirondack maps (hidden; pages stay up) | audit finding 11 | the overview drafts, the user sends | | open |
| The smallest lake to show (with counts); hosting beyond smaller pages; national gap-fillers | general-rules | the user | | later |
| Pieces a buried reach leaves touching no other drawn line (LA 68 mi, se_pa and north Georgia 3-4 mi each, measured on the live maps): lines just under 40 % impervious, and outfalls where a creek comes back to the surface; one that meets the same test at 25 % could go too | buried creeks | none | the user's call | open |
| Philadelphia's combined sewers take dry-weather flow to the treatment plants: summer flow of creeks below big sewersheds (Frankford Creek below the Wingohocking) is likely too high | buried creeks | none | | open |
| USGS WaterServices ends 2027-02-22 | | done: `11_context.py` and `02b` use api.waterdata.usgs.gov | | watch |

## 6. Standing checks (before every publish)

- `audit/scripts/run_all.sh <label> <maps folder> [tables folder]` on the live site (`publish/streams-site/docs`,
  the default) and on the new build (about 17 minutes each, completeness included); compare the two labels' tables.
  Labels made before the move (`live_c178411` and older) stay valid: the maps are the same files. For a routing change also compare
  `area_vs_gauges.csv` and `area_vs_nhdplus.csv` between them: a drawn-line check misses a river that keeps its line
  but loses drainage.
- `data/stream_burning/checks/` (`drawn_cmp.py`: miles new and gone; `drainage_moves.py`; `outlet_gaps.py`; ...).
- After a network drop: `grep -E "FAILED|RETRY|\(as of" data/late_*.log`, and look for a step running far past its
  usual time.
- Site size under 1 GB (`du -sh publish/streams-site/docs`; GitHub Pages' limit for a published site).
- Look at the rendered map for anything visual, at phone size too.

## 7. Building and publishing

- **Drivers** (`scripts/`, logs in `data/<driver>_<area>.log`): `run_base.sh` (DEM, NHD and OSM, hydrology, drops),
  `run_mid.sh` (reach scoring, flow, drainages, lakes, trails, access roads), `run_late.sh` (closures, approach
  times, sun, drive times, context, water temperature, the map, profiles), `run_rebuild_a.sh` (03 and 03b, the drops,
  then mid and late; `SKIP_03=1` starts at 03b, `SKIP_03B=1` at the drops), `run_drainage_refresh.sh`.
- **Where a change rebuilds from:** routing: 03 / 03b; reaches and the size floor: the drops (`SKIP_03B=1`); flow:
  05b; access: 07; score and labels: 06_map.
- **Trial builds** go in a scratch root (`data/stream_burning/harness/setup_clone.sh`, `chain_from04.sh`,
  `run_chain.sh`; `data/stream_burning/README.md`), launched by their literal scratchpad path. The project drivers
  write to the project: never use them for a trial.
- **The hydrology lock:** only one conditioning step (03, 03b) runs at a time across chains: `run_base.sh` and
  `run_rebuild_a.sh` take `data/.hydro.lock` through `scripts/hydrolock.sh`, which lets it go however the driver ends;
  after a `kill -9` the next chain takes it over once that driver and its step are gone (`b283368`).
- **The machine** (12 cores, 16 GB): one project rebuild (two streams) plus at most one or two scratch chains; check
  `sysctl vm.swapusage` first.
- **Installing:** a patch on main as it is then, by the session that wrote it, on the overview session's word; one
  commit per change, with this file's rows in it.
- **Publishing:** `scripts/publish_site.sh push` (since `194bb83`) commits the maps to `gh-pages` in
  `publish/streams-site` and pushes them. It refuses while a build runs (any `06_map.py` or `12_profiles.py` process
  counts). Never publish around it. Push `main` after each install commit, so the public code matches the maps. It
  also copies the web app (`sw.js`, `offline.js`, the manifest, `icons/`, `lib/`) and writes each area's
  `offline.json` last, from what the area's folder then holds, so a new per-area file is saved for offline use too,
  and the root's `offline.json` (the files there a saved area keeps). The build gate wants their code committed.
  Before the lists it packs each area's big files into `<name>.gz` (`weblib.py pack`, about 13 s for the 12 maps); it
  stops if a page still loads one of them with a plain `<script src>` (built before the change: rebuild the map
  step). The checks read a maps folder either way (`audit/scripts/sitefile.py`).
  A bad `sw.js` is fixed by publishing a new one (phones take it at their next page load with a connection); the kill
  switch is `scripts/web/sw-passthrough.js` published as `sw.js` (README, "Offline, as an app").
- **Learned on the move (2026-11-22):** pushing a `gh-pages` branch switched GitHub Pages on by itself, and the new
  repository's site at once took over alexanderswann.github.io/streams/, ahead of the personal site's `streams/`
  folder. Anything pushed to `gh-pages` is live.
