"""The trout calendar: when in the year a reach fishes best, by half-month (the 1st-15th and the 16th-end of each month).
Separate from the fish score, which stays as it is (scoring.py, map_score.js): the score says where, the calendar when.
Fishing conditions only: no legal seasons (the user's choice, 2026-11-24); the popup says to check the state's rules.

For each half-month h (0 = Jan 1-15 ... 23 = Dec 16-31) a reach gets
    100 x water temperature x flow x light x ice x clarity x oxygen x hatches
each part 0-1, the lowest named as the reason (the popup's words). The user chose the parts (2026-11-24): water
temperature, flow (runoff), sun and shade, and from their own list ice, water clarity, water quality (as dissolved
oxygen) and bugs (as hatches). Each comes from data the area has, the same way in every area:
  water   the half-month's water temperature against the trout's limits (THERMAL): the reach's Jul-Aug estimate
          (watertemp.py, the one the fish score uses, fx's third number) moved by the area's seasonal curve, fitted
          on the Water Quality Portal's dated readings (water_season()): T(h) = max(0.5, S + d[h] + k[h] (T_aug - S)),
          where S is the measured sites' mean Jul-Aug temperature, d[h] how far a site at S runs below its summer in
          half-month h, and k[h] how much of a site's summer warmth or coolness it keeps then. Checked on all 12 maps
          (2026-11-24, leave-one-out over the sites, every half-month): 1.8-3.0 C off, against 2.6-5.5 C for "all water
          alike" (k = 0) and 2.4-3.3 C for "a site keeps its summer difference all year" (k = 1); a k below 0 in winter
          (spring-fed water warmer then) was no better on any map. Wild brook trout water (fx flag b) is judged on
          brook trout's limits, other water on brown and rainbow trout's. A tailwater (fx flag w: a dam releasing from
          the bottom of its lake, tailwaters.py) is held within TAILWATER_C.
  flow    runoff and low water: the half-month's typical day against the reach's typical day of the year
          (flow_shapes(): each of the area's USGS gauges' median daily flow in that half-month over its median day,
          blended over the gauges by likeness of drainage area and distance). Runoff, snowmelt and spring rain over
          twice the typical day, scores less (FLOW); low water only where extreme, and never on a creek that flows
          every summer by its own evidence (the fish score's water term, fx's first number, at year-round), since the
          gauges' small creeks dry where it doesn't: a creek that may run dry is marked down by that same evidence in
          July-October (multiplied by its water term over the year-round value). A tailwater's flow is the dam's
          releases: no flow mark (the West Fork San Gabriel below Cogswell Dam read 0.04x, "very low water", from the
          area's drying creeks while it flows every summer).
  light   direct sun on the water (the terrain's horizon at 13 bearings, traced from the 10 m DEM as 10_sun.py does,
          and the tree canopy): in warm water a stream in full sun scores up to 0.30 less (bright, warming, fish hold
          deep); in cold water one with no sun up to 0.15 less (no midday warming). The same sun path gives the clock
          times of sun on the water, for the popup's time-of-day line.
  ice     the share of days the nearby USGS gauges record their flow as ice-affected (ice_shapes(): days flagged
          estimated or ice in the half-month, less the gauge's share in the months without ice, in the half-months
          whose typical water is ICE_C or colder), blended as the flow is. Every day iced over: x (1 - ICE_K). At
          8 C the southern Appalachians' ice counts: their typical January water is 5-8 C, but the high creeks ice
          over in the coldest weeks (the Smokies: 7 of 18 gauges, up to 22 % of days; Lexington 8 of 10, up to 24 %);
          LA's January water reads 11.5 C, and its gauges show no winter excess of flagged days.
  clarity the area's stream turbidity in the half-month (clarity_season(): the Water Quality Portal's dated readings,
          each site's median then, the median over the sites), against CLARITY. Snowmelt runoff around Jackson reads
          19-23 NTU in May and early June; north-eastern Connecticut's creeks read 1-2.4 NTU all year.
  oxygen  dissolved oxygen: the oxygen water holds at the reach's temperature and elevation (do_sat()) times the
          area's typical saturation in the half-month (oxygen_season(): the Water Quality Portal's readings paired with
          the temperature read at the same sampling), against OXY (trout need about 6 mg/L).
  hatches what there is for trout to eat: the larger of two curves (hatch_curves()), each the share of the area's
          iNaturalist records in the half-month over the year's share (against all records, so that people's own
          seasons cancel): at or above the year's share x 1, none x HATCH_LO.
          - Aquatic insects: mayflies, caddisflies and the big stoneflies (salmonflies, giant and golden stoneflies;
            STONE_TAXA). Around north-eastern Connecticut mayflies read 1.6-2.4x the year's share from mid-May into
            July, caddisflies 1.3-1.8x from June to September. The small winter stoneflies stay out: their records
            peak at 3-6x in February and March, on the snow when little else is out, which says little about feeding.
            Hatches follow the water's temperature, not the date, so each reach reads this curve later where its
            spring water runs colder than the area's typical site and earlier where warmer (hatch_shift()).
          - Terrestrials: ants, beetles and grasshoppers (TERR_TAXA), which fall in from the banks, mostly in summer
            when the aquatic insects are fewest: the mean of the three groups' curves, the area's as it is.
          An area with few records reads near 1 all year.
Spawning, information only (no part of the score; spawn()): for the trout the reach's records or designations name
(sp) and wild brook trout water, the half-months each spawns in on the reach's own water and how long its eggs stay
in the gravel, so the popup can say to watch for redds and not wade on them (the report's K5).
What to fish with, information only (no part of the score; FLY_* below, map_calendar.js fly(); the user's choice of
2026-12-02): in each half-month the hatches likely on the reach (FLY_GROUPS: each insect group's iNaturalist season
round the area at the reach's own timing, else the water temperature it hatches at; in the water it lives in) and a few
flies, spin lures and baits for them and for the water: the card's "Now" line and the calendar's half-months.
The trout-research report of 2026-11-30 (the overview's notes, trout-research.md: sections 4.2 and 5, K1-K6) weighed
each part against the literature; its sources for the parts added then are named where they are used below.
The page works all of it out from a few numbers per reach (map_calendar.js: cz, the horizon and, where it isn't the
map's, the time zone; with fx, a, el, x, y and sp) and the area's tables (LBL["cal"]), as map_score.js works out the fish
score's breakdown; calendar() below is the same sum in Python, for the checks.
"""
import os, re, json, math, datetime as dt
import numpy as np, pandas as pd
import hatchcharts

HALF = 24
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"     # one character = 0..63
AZ = list(range(60, 301, 20))                    # the bearings the horizon is kept at: the sun's path at 25-50 N
YEAR = 2027                                      # the year the half-months' dates are worked on

# ---- thermal limits (deg C -> 0..1), piecewise linear. From the U.S. Fish and Wildlife Service's habitat suitability
# index models (public domain): brook trout (Raleigh 1982, FWS/OBS-82/10.24) best at 11-16 C; brown trout (Raleigh et
# al. 1986, Biol. Rep. 82(10.124)) at 12-19 C; rainbow trout (Raleigh et al. 1984, FWS/OBS-82/10.60) at 12-18 C. The
# upper end follows the anglers' rule the agencies and Trout Unlimited give, to stop fishing for trout at 68 F (20 C):
# brook trout read poor there, brown and rainbow fair; the lower end, trout that barely feed in near-freezing water.
THERMAL = {"brook": [(0.5, 0.05), (4, 0.25), (7, 0.6), (10, 1.0), (16, 1.0), (18, 0.6), (20, 0.25), (21, 0.1), (22, 0.0)],
           "trout": [(0.5, 0.05), (4, 0.25), (7, 0.6), (10, 1.0), (18, 1.0), (20, 0.5), (21.5, 0.25), (23, 0.05), (24, 0.0)]}
# A tailwater's water: the Chattahoochee 12 mi below Buford Dam (GA EPD, McGinnis Ferry Road, 582 readings) reads
# monthly medians of 8.3-13.1 C all year, against 7-24 C at Belton Bridge above Lake Lanier
TAILWATER_C = (8.0, 13.0)
# ---- flow: log10(typical day in the half-month / the reach's typical day of the year) -> 0..1. Full from 0.25x to
# 2x: late-summer low water in the East (0.2-0.5x the median day: 02b's gauges, 2026-11-24) is the usual state of a
# creek then, and a creek that may run dry is marked down by its own evidence (DRY); a snowmelt river runs about 2x its
# median day through July (Jackson's gauges: 2.3x in the second half of July) in its usual summer water. Runoff is
# marked down from there: 0.6 at 3.5x, 0.3 at 5x, 0.15 at 10x (Jackson's June peak, 5-6.5x)
FLOW = [(-2.0, 0.6), (-1.3, 0.85), (-0.6, 1.0), (0.3, 1.0), (0.544, 0.6), (0.7, 0.3), (1.0, 0.15)]
DRY = range(12, 20)                              # Jul 1 - Oct 31: 05b's dry season, the one the water term is measured in
YEAR_ROUND = 0.8575                              # flowlib.water_term's value from which a creek reads "year-round"
FLOW_SIG_LOG, FLOW_SIG_KM = 0.5, 60.0            # how gauges are blended: drainage likeness (log10) and distance
# ---- light: e = share of the day the water is in direct sun x (1 - 0.8 tree canopy), as the fish score's shade
WARM_C, COLD_C = 16.0, 8.0                       # from WARM_C up: 1 - 0.30 e; to COLD_C: 0.85 + 0.15 e; between, mixed
STEP_MIN = 10                                    # the day is walked in 10-minute steps, as 10_sun.py does
# ---- ice, clarity, oxygen, hatches
ICE_C = 8.0                                      # ice counts in half-months whose typical water (S + d) is this cold
ICE_K = 0.85                                     # iced every day: x 0.15
ICE_FROM = "2000-10-01"                          # the gauge records read for ice: water years 2001 on
CLARITY = [(5, 1.0), (10, 0.92), (25, 0.75), (50, 0.55), (100, 0.35)]   # turbidity, NTU -> 0..1
OXY = [(3.0, 0.0), (4.0, 0.2), (5.0, 0.5), (6.0, 0.85), (7.0, 1.0)]       # dissolved oxygen, mg/L -> 0..1
HATCH_LO = 0.85                                  # nothing to eat about: x 0.85; the year's share or more: x 1
HATCH_TAXA = "48011,62164"                       # iNaturalist: Ephemeroptera, Trichoptera (hatch_curves())
HATCH_PAD = 0.5                                  # deg around the area for the iNaturalist counts (more records)
# The big stoneflies: Pteronarcyidae (the salmonfly, the giant stoneflies) and Perlidae (golden stones), the West's
# biggest hatch: around Jackson from late June to mid July, climbing the river about 10-14 days an elevation band
# (Jackson Hole Fly Company 2026, "The Salmonfly Pilgrimage"), on the Deschutes from mid May into June (The Fly Fishing
# Place, Deschutes hatch chart). Added to the aquatic curve, and named in the popup in their season (STONE_SEASON x
# their year's share or more) where the area has STONE_MIN records of them.
STONE_TAXA = "47503,154347"
STONE_SEASON, STONE_MIN = 1.5, 30
# Terrestrials: ants (Formicidae), beetles (Coleoptera) and hoppers (Orthoptera: grasshoppers, crickets and katydids,
# as the report's author named them; grasshoppers alone, Acrididae, read within 0.07 of the same mean on five maps,
# 2026-11-30). In a forest stream they gave the
# fish 44 % of their year's energy, most of it in summer when aquatic prey is scarce (Nakano & Murakami 2001, PNAS
# 98:166-170); up to half a drift-feeding trout's year (Baxter, Fausch & Saunders 2005, Freshwater Biology 50:201-220);
# anglers put ants, beetles and hoppers at June-September everywhere (Mac Brown Fly Fish's Bryson City hatch report,
# MidCurrent, Jackson Hole Fly Company). Each group's curve counts the same (their mean): counted together, beetles'
# records (most of the three) set the curve, and they peak in May and June (north-eastern Connecticut: 1.8x their
# year's share in early June, 0.5x in early September), while hoppers peak in August and September (2.2x there in late
# August; 2.3x around Jackson in early September). The mean reads 1.1-1.3x from June into early September in
# north-eastern Connecticut, 1.0-1.3x from mid-May to November in the Smokies and 1.1-1.3x from mid-July to mid-October
# around Jackson (2026-11-30). The popup names them where the mean reads TERR_WORD or more, above the aquatic
# insects, and only the groups then in their own season (TERR_SEASON x their year's share or more): north Georgia's
# late November reads 0.96 with no group in season, and says nothing of them.
TERR_TAXA = {"ants": "47336", "beetles": "47208", "hoppers": "47651"}
TERR_WORD, TERR_SEASON = 0.8, 1.2
# Hatch timing on the reach's own water. Emergence follows water temperature: Hendricksons at about 50-54 F (MidCurrent,
# "How to fish the Hendrickson hatch"); salmonflies 2.8 days earlier per C of warming in the weeks before on the
# Madison, and spring-fed sites on the Henry's Fork weeks before snowmelt sites (Anderson et al. 2019, Ecosphere; Adams
# 2019). So a reach reads the area's aquatic curve as many half-months later (colder) or earlier (warmer) as its water's
# difference from the area's typical site takes the area's water to warm up (hatch_shift()): k[h] (T_aug - S) over the
# change of d then. The shift fades where the water warms less than HATCH_SHIFT[0] C a half-month (at summer's top; on
# the cooling side it is 0: the report's sketch moves the rising, spring side) and is held to HATCH_SHIFT[1].
HATCH_SHIFT = (0.5, 4.0)
# ---- spawning (spawn(); the popup's note, no part of the score). Brook and brown trout spawn in the fall as the water
# falls through about 48 -> 45 F (9 -> 7 C): brown trout move at 43-45 F and spawn at 45-48 F (Raleigh, Zuckerman &
# Nelson 1986, HSI models: brown trout, Biol. Rep. 82(10.124)); lake-spawning brook trout as the water falls below about
# 52 F (Blanchfield & Ridgway 1997, CJFAS 54:747-756). Where a reach's water doesn't fall to 48 F (LA's lowlands), and
# on a tailwater, whose water the dam holds (TAILWATER_C: below Buford it read Dec 16 - Jan 15 by the crossing), the HSI
# models' months: brook trout October-November, brown trout October-December. Their eggs stay in the gravel into
# the spring: brook trout fry come up in January-April (Raleigh 1982, HSI: brook trout, FWS/OBS-82/10.24).
SPAWN_FALL_C = (9.0, 7.0)
SPAWN_FALL_MONTHS = {"brook": (18, 21), "brown": (18, 23)}
EGGS_UNTIL = 7                                   # fall spawners' eggs: to April's end
# Rainbow trout spawn from January to July by place, in late winter in the Smokies (Raleigh, Hickman, Solomon & Nelson
# 1984, HSI: rainbow trout, FWS/OBS-82/10.60; Kanno et al. 2017, Freshwater Biology 62:868-879). The report found no
# temperature cue, so the window is our reading of "late winter to spring" on the reach's own water: from its winter
# low (or from 41 F, 5 C, where it runs colder) until it warms through 50 F (10 C), where its water reaches the trout's
# full range (THERMAL); water that never cools under 50 F (LA): from its coldest half-month. A season, not a fortnight:
# SPRING_MIN half-months at the least (a tailwater held near 50 F all winter warms through it in two weeks). Fry come
# up 45-75 days after spawning (Raleigh et al. 1984): eggs for EGGS_SPRING half-months after.
SPAWN_SPRING_C = (5.0, 10.0)
SPRING_MIN, EGGS_SPRING = 3, 4
# Cutthroat spawn after the peak of snowmelt, May-July (the report's table; its cues unverified): the CUTT_LEN
# half-months after the reach's flow peaks (its gauges' year, March-August) where it peaks at CUTT_PEAK x its typical
# day or more, else the rainbows' window.
CUTT_PEAK, CUTT_LEN = 1.5, 3
SPP = {"B": "brook", "N": "brown", "R": "rainbow", "C": "cutthroat"}
def sp_letters(p):
    """The trout a reach's "sp" names (recorded here or designated) and those reported nearby ("spn": 06_map.py,
    spread.py), as capital letters (map_calendar.js spLetters)."""
    return (re.sub(r"[^A-Z]", "", str(p.get("sp") or "").upper())
            + "".join(t.split(":")[0] for t in str(p.get("spn") or "").split(",") if t))   # the pages' sp letters (troutspecies.CODE)
# ---- low oxygen below dams (a note, no part of the score: the user's choice of 2026-11-30, "Buford fall oxygen
# note"). A bottom release can run low in oxygen in late summer and fall, before its lake turns over (TVA targets about
# 4 mg/L below its dams, EPA's 1-day minimum). The trout-research measurement (R8, 2026-11-30) found it only in the
# first miles below Buford Dam: the Chattahoochee at State Road 20, about 3 mi down, 2 of 4 September and 3 of 5
# October readings under 6 mg/L (lowest 5.0, 2000 and 2022); 12 mi down, 0-2 % under 6. So: a Water Quality Portal
# site (the oxygen readings 11b_calendar.py reads) with a month whose readings are at least OXY_LOW[1] under
# OXY_LOW[2] mg/L (OXY_LOW[0] readings or more, from OXY_LOW[4] years or more: a single season's campaign isn't
# enough, as Piru Creek's 6 readings of June 2013, 3 under 6) notes it on the tailwater reaches (fx flag w) of the
# river it lies on, within OXY_LOW[3] km of it and not below it (as high as the site's own reach, el): the water
# between the dam and the site, which runs at least as low. Below Blue Ridge Dam (1 of 5 October readings) and the Nantahala it finds none.
OXY_LOW = (4, 0.5, 6.0, 5.0, 2)
MIN_SITES = 4                                    # a WQP half-month with fewer sites takes its neighbours' values

# ---- what to fish with (map_calendar.js fly(): the card's "Now" line and each half-month's lines; no part of any
# score). The user, 2026-12-02: "i really like the info about what could be good to fish, can we add more info about
# that?", choosing "What to fish with": the hatches and likely flies and lures for the season and the water type. On a
# reach in a half-month, fly() names the hatches likely on and a few flies, spin lures and baits, from these tables:
#  - FLY_GROUPS: the insect groups anglers name as hatches (iNaturalist taxa), each with the water it lives in (hab:
#    drainage area km2 and gradient % ranges, None for no bound; a river from FLY_C big km2 has riffles whatever its
#    gradient, which is small), a weight (which first when several are on; wc: in water under FLY_C dry) and its
#    named hatches by side of the continent (E, W: east or west of FLY_WEST_LON, as hatch guides split them; * both),
#    each with the water temperature it comes off at (C; ph: r while the water warms, f while it cools, s while it
#    warms and through the summer top, * any time) and
#    its flies: nymph, emerger, dry (null where anglers fish none). Of a group's hatches timed by the
#    water, the first whose window holds the reach's names it; "c" at a row's end: named only where the river's own chart lists it.
#  - When: by the hatch charts on file, for each hatch at least hatchcharts.MIN_FAMILIES of them list on the map's side of the
#    continent: its first and last half-month there, moved by the reach's own spring water (hatchcharts.windows()); on a river
#    with a chart of its own, that chart's months (river_charts()). An outside check of 2026-12-29 found a main hatch of the
#    rivers' own charts on our card in a same month in 61 % of cases; held against the 80 charts with whole rivers held back
#    (tools/hatch_check.py), the water windows below did so in 63 %, the charts' seasons in 89 %. Two shops' charts of one
#    river agree in 69 %. A half-month either side of a season is on where the area's samples hold the group's pupae then.
#    For the hatches with too few charts, and the midges, as before, by
#    the group's iNaturalist records by week in a box FLY_PAD deg round the area (fly_curves()), read at the
#    reach's own timing (hatch_shift(), as the aquatic curve is), on where they reach their year's share and half their
#    peak, the water within FLY_SLACK C of the hatch's window; where the box has fewer than FLY_TIMED records (most of
#    the West's groups) or they hardly have a season (peak under FLY_PEAK x the year's share: blue-winged olives, whose
#    records come mostly from summer lights, not from their spring and fall hatches), and for the groups timed by the
#    water alone (t), the water temperature: in the window. t 1: the midges and BWOs; t "E": in the East (the maps'
#    side, F.west) the early-spring hatches whose families' records are mostly summer adults at porch lights
#    (Heptageniidae's Stenacron and Maccaffertium, the summer Ephemerella, Leptophlebia, the caddis), which put Quill
#    Gordons and Hendricksons 2-4 weeks after the hatch charts or left them out (the data inventory, 2026-12-03: CT, VT,
#    PA, Shenandoah NP, GSMNP charts; the West's timing of these groups stays the records', as no western chart was
#    checked); with the water, the median first half-month on the maps' reaches (2026-12-10) is Quill Gordons Apr 1 and
#    Hendricksons Apr 1 on the Connecticut map (CT charts: Mar 15-Apr 30, Apr 1-May 15), Quill Gordons Mar 16 on the
#    southeast Pennsylvania and Virginia maps (Shenandoah NP: mid March-mid April), Hendricksons Apr 1 in the Smokies
#    (GSMNP: from late March); their windows' low ends are set to meet those charts (Hendricksons 50 F, MidCurrent's). A
#    tailwater's spring and fall hatches come off only where its water as it would be without the dam reaches the
#    hatch's lowest temperature too (map_calendar.js fly(): the winter water the dam holds at TAIL's floor starts no
#    spring hatch in January and keeps no fall one all winter; its summer-long hatches, the sulphurs late April to
#    October, as the South Holston's and Watauga's charts have them). Either way a hatch that comes as the water warms
#    (ph r) or cools (f) is named only then, and not on the reach's summer top (within FLY_TOP C of its warmest), where
#    only summer-long hatches (*) come off: a river that falls back through a temperature doesn't bring back the hatches
#    it passed (Cutthroat Anglers 2016), and a cold mountain creek's summer is not spring. A group with fewer than
#    FLY_PRESENT records in the box is not there (no Isonychia or fall Pycnopsyche caddis around Jackson).
# Water temperatures: midges hatch in almost any water above freezing, steadily from about 42 F; blue-winged olives at
# 46-56 F in spring and again in fall; the first caddis at about 56 F; salmonflies with the water in the mid 50s; green
# drakes from about 58 F; PMDs with the day's peak near 60 F (Cutthroat Anglers, "Water Temperatures and Bug Hatches",
# 2016, daily highs: the calendar's water is a half-month's mean, a few degrees lower); salmonfly nymphs move from about
# 50 F and come off at 55-58 F (Jackson Hole Fly Company 2026); Hendricksons at about 50-54 F (MidCurrent).
# Months, sizes and patterns: the North Carolina Hatch Chart (NC Wildlife Resources Commission and Trout Unlimited,
# 2019: midges, BWOs and early black stoneflies in winter; Quill Gordons and Blue Quills in late March; Hendricksons,
# March Browns, giant stoneflies and black and mottled brown caddis in April; sulphurs, light Cahills, green sedges in
# May-June; yellow and golden stoneflies and the dun variant, Isonychia, in summer; terrestrials June-September), the
# Orvis Eastern Hatch Chart (the Northeast's sizes) and The Fly Fishing Place's Greys River, Wyoming, hatch chart (inside
# the Jackson map: salmonflies #2-6 and golden stones #6-10 in June, PMDs #16-18 and yellow sallies, then mahogany duns
# and BWOs in the fall). Pennsylvania green drakes (Ephemera guttulata) come in mid May to early June on freestones
# (MidCurrent); Hex and white flies (Ephoron) come off soft beds of big slow rivers and lakes; Tricos, white millers and
# Callibaetis on slow, weedy water.
FLY_PAD, FLY_PRESENT, FLY_TIMED, FLY_PEAK, FLY_SLACK, FLY_TOP, FLY_WEST_LON = 2.0, 3, 40, 1.5, 1.0, 1.0, -100.0
FLY_GROUPS = [
    # key, iNaturalist taxa, weight, hab [area min, area max, gradient min, gradient max], hatches
    # midges hatch all year (the North Carolina chart lists them in every month), the main hatch in cold water
    dict(k="midges", taxa="53275", sx=[], w=0.25, wc=0.6, t=1, hab=[None, None, None, None], v=[
        ["*", 0.5, 30, "*", "midges", "#18-24", "#20 Zebra Midge", "#20 midge pupa", "#20 Griffith's Gnat"]]),
    dict(k="bwo", taxa="48009", sx=["Baetidae"], w=0.8, t=1, hab=[None, None, None, None], v=[
        ["*", 5.5, 12.5, "*", "BWOs", "#18-22", "#18 Pheasant Tail", "#18 BWO emerger", "#20 Parachute BWO"]]),
    dict(k="winterstones", taxa="172900,173394", sx=["Capniidae", "Taeniopterygidae"], w=0.55, hab=[None, None, 0.3, None], v=[
        ["*", 3, 10, "*", "little black stoneflies", "#16-18", "#16 black stonefly nymph", None,
         "#18 black Elk Hair Caddis"]]),
    dict(k="quills", taxa="81975", sx=["Leptophlebiidae"], w=0.6, t="E", hab=[None, None, None, 6], v=[
        ["E", 7.5, 12, "r", "Blue Quills", "#16-18", "#18 Pheasant Tail", None, "#18 Blue Quill"],
        ["E", 12, 19, "f", "Mahogany Duns", "#16-18", "#18 Pheasant Tail", None, "#16 Mahogany Dun"],
        ["W", 7, 14, "f", "Mahogany Duns", "#16", "#16 Pheasant Tail", None, "#16 Mahogany Dun"]]),
    dict(k="heptageniidae", taxa="48006", sx=["Heptageniidae"], w=0.85, t="E", hab=[None, None, 0.5, None], v=[
        ["E", 11, 14.5, "r", "March Browns", "#10-12", "#12 March Brown nymph", "#12 March Brown emerger",
         "#12 March Brown"],
        ["E", 12.5, 22, "s", "light Cahills", "#14-18", "#14 Hare's Ear", "#14 Cahill emerger", "#14 Light Cahill"],
        # the West's summer clingers (pale evening duns, Heptagenia and its kin; Epeorus and Rhithrogena have groups below)
        ["W", 11, 18, "s", "Cahills", "#14-16", "#14 Hare's Ear", "#14 Cahill emerger", "#14 Light Cahill"]]),
    dict(k="ephemerella", taxa="123602", sx=["g:Ephemerella"], w=0.9, t="E", hab=[None, None, 0.3, None], v=[
        ["E", 10, 13, "r", "Hendricksons", "#14", "#14 Hendrickson nymph", "#14 Hendrickson emerger", "#14 Red Quill"],
        ["E", 12.5, 20, "s", "sulphurs", "#14-18", "#16 Pheasant Tail", "#16 sulphur emerger", "#16 Sulphur Parachute"],
        ["W", 10, 17, "s", "PMDs", "#16-18", "#16 PMD nymph", "#16 PMD emerger", "#16 PMD Sparkle Dun"]]),
    dict(k="drunella", taxa="173719", sx=["g:Drunella"], w=0.9, hab=[10, None, 0.5, None], v=[
        ["E", 16, 19, "r", "large BWOs", "#14-16", "#14 olive Pheasant Tail", None, "#14 Parachute BWO"],
        ["W", 11, 13.5, "r", "green drakes", "#10-12", "#10 green drake nymph", "#10 green drake emerger",
         "#10 Green Drake"],
        ["W", 13.5, 17, "s", "Flavs", "#14-16", "#14 Pheasant Tail", "#14 Flav emerger", "#14 Flav"]]),
    dict(k="ephemera", taxa="173672", sx=["g:Ephemera"], w=0.95, hab=[20, None, None, 2], v=[
        ["E", 13, 18, "r", "green drakes", "#8-10", "#10 green drake nymph", "#10 green drake emerger",
         "#10 Green Drake"],
        # the East's brown and yellow drakes are the same genus, so a sample can't say which: named only where a hatch chart of
        # the river itself lists them ("c")
        ["E", 15, 18, "r", "brown drakes", "#10-12", "#10 brown drake nymph", "#10 brown drake emerger",
         "#10 Brown Drake", "c"],
        ["E", 17, 21, "r", "yellow drakes", "#10-12", "#10 Hare's Ear", None, "#12 Yellow Drake", "c"],
        ["W", 13, 18, "r", "brown drakes", "#10-12", "#10 brown drake nymph", "#10 brown drake emerger",
         "#10 Brown Drake"]]),
    dict(k="isonychia", taxa="177635", sx=["g:Isonychia"], w=0.8, hab=[30, None, None, 4], v=[
        ["E", 15, 23, "*", "Isonychia", "#10-12", "#12 Isonychia nymph", None, "#12 Slate Drake"]]),
    dict(k="trico", taxa="172898", sx=["g:Tricorythodes"], w=0.75, hab=[50, None, None, 1], v=[
        ["*", 16, 24, "*", "Tricos", "#22-24", "#22 Pheasant Tail", None, "#22 Trico spinner"]]),
    dict(k="hex", taxa="51112", sx=["g:Hexagenia"], w=0.9, hab=[300, None, None, 0.3], v=[
        ["*", 17, 25, "r", "Hex", "#6-8", "#6 Hex nymph", "#6 Hex emerger", "#6 Hex dun"]]),
    dict(k="whitefly", taxa="81983", sx=["g:Ephoron"], w=0.8, hab=[1000, None, None, 0.3], v=[
        ["E", 20, 27, "*", "white flies", "#12-14", None, None, "#12 White Wulff"]]),
    dict(k="callibaetis", taxa="174572", sx=["g:Callibaetis"], w=0.6, hab=[None, 300, None, 0.3], v=[
        ["*", 13, 22, "*", "Callibaetis", "#14-16", "#16 Callibaetis nymph", "#16 Callibaetis emerger",
         "#16 Parachute Adams"]]),
    dict(k="grannom", taxa="172761,174228,172831", sx=["Brachycentridae", "Glossosomatidae", "g:Chimarra"], w=0.8, t="E", hab=[None, None, 0.3, None], v=[
        ["E", 10, 14.5, "r", "black caddis", "#14-16", "#16 caddis pupa", "#16 Sparkle Pupa", "#16 dark Elk Hair Caddis"],
        ["W", 8, 13, "r", "black caddis", "#14-16", "#16 caddis pupa", "#16 Sparkle Pupa",
         "#16 dark Elk Hair Caddis"]]),
    dict(k="caddis", taxa="62163", sx=["Hydropsychidae"], w=0.8, hab=[10, None, 0.3, None], v=[
        ["*", 12, 22, "*", "tan caddis", "#12-16", "#14 caddis larva", "#14 Sparkle Pupa", "#14 Elk Hair Caddis"]]),
    dict(k="greensedge", taxa="91754", sx=["g:Rhyacophila"], w=0.5, hab=[None, None, 1, None], v=[
        ["*", 10, 16, "r", "green sedges", "#14-16", "#14 green rock worm", "#14 green Sparkle Pupa",
         "#14 light Elk Hair Caddis"]]),
    dict(k="fallcaddis", taxa="211801", sx=["g:Pycnopsyche"], w=0.75, hab=[None, 300, None, None], v=[
        ["E", 8, 16, "f", "fall caddis", "#8-10", "#10 cased caddis", "#10 caddis pupa", "#10 brown Elk Hair Caddis"]]),
    dict(k="octcaddis", taxa="173897", sx=["g:Dicosmoecus"], w=0.8, hab=[30, None, 0.5, None], v=[
        ["W", 6, 13, "f", "October caddis", "#8-10", "#8 October caddis pupa", None, "#8 orange Stimulator"]]),
    dict(k="whitemiller", taxa="176822", sx=["g:Nectopsyche"], w=0.6, hab=[100, None, None, 1], v=[
        ["E", 18, 26, "*", "white millers", "#12-14", "#14 caddis pupa", None, "#14 white caddis"]]),
    dict(k="sallies", taxa="85690,177636", sx=["Chloroperlidae", "g:Isoperla"], w=0.7, hab=[None, None, 0.5, None], v=[
        ["*", 10, 18, "s", "yellow sallies", "#14-16", "#14 Hare's Ear", None, "#14 Yellow Sally"]]),
    dict(k="goldens", taxa="154347", sx=["Perlidae"], w=0.9, hab=[None, None, 0.5, None], v=[
        ["*", 11, 18, "r", "golden stones", "#6-10", "#8 golden stone nymph", None, "#8 Stimulator"]]),
    dict(k="salmonflies", taxa="47503", sx=["Pteronarcyidae"], w=1.0, hab=[30, None, 0.5, None], v=[
        ["W", 10, 15, "r", "salmonflies", "#4-6", "#6 Pat's Rubber Legs", None, "#4 foam salmonfly"],
        ["E", 9, 15, "r", "giant stoneflies", "#4-8", "#6 black stonefly nymph", None, "#6 Stimulator"]]),
    # added 2026-12-29 (an outside check found them missing), each with the genus the samples name, so the tick is that insect's
    # own and not its family's: at the end, as a sample's bits are the groups' places here (31 groups at most)
    dict(k="epeorus", taxa="173578", sx=["g:Epeorus"], w=0.85, t="E", hab=[None, None, 0.5, None], v=[
        ["E", 8.5, 11.5, "r", "Quill Gordons", "#12-14", "#12 Hare's Ear", "#12 Quill Gordon wet fly", "#12 Quill Gordon"],
        ["W", 11, 17, "s", "Pink Alberts", "#14-16", "#14 Pheasant Tail", "#14 Cahill emerger", "#16 Pink Albert"]]),
    dict(k="rhithrogena", taxa="211724", sx=["g:Rhithrogena"], w=0.8, t="W", hab=[10, None, 0.3, None], v=[
        ["W", 6, 11, "r", "March Browns", "#12-14", "#14 March Brown nymph", "#14 March Brown emerger", "#14 March Brown"]]),
    dict(k="siphlonurus", taxa="211528", sx=["g:Siphlonurus"], w=0.7, hab=[30, None, None, 1], v=[
        ["W", 12, 17, "s", "gray drakes", "#10-12", "#12 gray drake nymph", None, "#12 Gray Drake spinner"]]),
    dict(k="skwala", taxa="211508", sx=["g:Skwala"], w=0.8, t="W", hab=[50, None, 0.2, None], v=[
        ["W", 5, 11, "r", "Skwalas", "#8-12", "#10 olive stonefly nymph", None, "#10 olive Stimulator"]]),
    dict(k="goldendrake", taxa="123605", sx=["Potamanthidae"], w=0.7, hab=[50, None, None, 1], v=[
        ["E", 18, 23, "s", "golden drakes", "#10-12", "#10 Hare's Ear", None, "#10 Golden Drake"]]),
    dict(k="eurylophella", taxa="176412", sx=["g:Eurylophella"], w=0.5, t="E", hab=[None, None, None, 3], v=[
        ["E", 13, 16.5, "r", "chocolate duns", "#16", "#16 Pheasant Tail", None, "#16 Chocolate Dun"]]),
    dict(k="hecuba", taxa="178859", sx=["g:Timpanoga"], w=0.7, hab=[50, None, 0.2, None], v=[
        ["W", 9, 16, "f", "hecubas", "#8-12", "#10 olive Hare's Ear", None, "#10 hecuba dun"]]),
]
# The terrestrials (TERR_TAXA's groups, in their own season) and the flies for the water and the season, whatever is
# hatching: streamers in high or cold water and for big browns at dusk; a worm in high water; an egg where trout spawn
# (spawn()) or salmon run; a scud on tailwaters and limestone water; attractor dries in summer pocket water and for
# brook and cutthroat trout; a searching nymph. Spin, by the creek's size (drainage km2): 1/32-1/16 oz on small
# streams, 1/16-1/8 oz on bigger ones (Idaho Fish and Game: inline spinners #00-#1 on rivers and streams; Mepps and
# Panther Martin sizes), a size up and bright in high water, slow near the bottom in cold water. Bait, where the water's
# rules allow it (the maps show no regulations): worms all year (Idaho Fish and Game: the best spring bait), salmon
# eggs in the fall and winter, crickets or hoppers in late summer, bumped along the bottom of pools (Georgia DNR;
# Missouri Department of Conservation: a #10-16 hook for eggs).
# Insect samples near the reach (benthic.py; the user's "Yes, add them", 2026-12-02, and "yes, start part B on all 20
# gaps", 2026-12-10): the National Aquatic Monitoring Center's ("the Bug Lab", Utah State University) and the Water
# Quality Portal's stream samples (the states', the Park Service's, EPA's National Rivers and Streams Assessment), and
# where a map reaches into their states PA DEP's, Vermont DEC's, the Chesapeake Bay Program's (VA DEQ, WV DEP, SRBC
# and others) and California's CEDEN, each group by its families and genera (sx; midges are in every sample and the
# Portal names them by genera this table doesn't list, so they go by the water alone). Sites within FLY_SAMPLE km km
# of the reach, on water of about its size (drainage within dex decades; a site off the drawn streams counts by
# distance alone): a group found there is there, before any iNaturalist count; a group none of them holds, in absent or more of
# their whole-community samples and in so many that hardly all would have missed it (p; FLY_MISS) (kick nets, Surbers, composites: not drift nets, artificial substrates or qualitative
# picks, which show only what is there; and not a sample that names the family of a one-genus group without its
# genera) is not, whatever the region's records; with fewer samples the region's records decide as before. Where a group's pupae are in pupae or more of the area's samples, a half-month whose samples held
# them (a half-month either side, at the reach's own timing) has it on, whatever the records or the water say: the
# samples are mostly summer's (agencies sample in their summer index periods), so their pupae add half-months and
# never take any away.
# A group found in a sample on the creek itself lives there, whatever its hab says (hab is a rule of thumb from the
# hatch guides: slow limestone water with a gradient under its floor holds sulphurs and Cahills all the same): a site on a
# reach of the creek's name (benthic.py leaves out a name two creeks near each other have), or within near[0] km on water of
# the same drainage (within near[1] decades). Each hatch the card names says in how many of the samples that could tell
# its insect was found and how far the nearest of those is (until 2026-12-29 one line counted all samples, whichever
# insect they held).
# The creek's own samples go before those near it (checked on the 14 maps' own samples, places whose creek has samples elsewhere too):
#  - missed by absent or more of the creek's own (and by chance only in p of cases), an insect isn't there where under near_p of
#    the samples near hold it, or where its own are sure or more: where a third of those near do, 5 misses leave it 1 in 4 at the
#    creek's next place, 11 or more 1 in 8;
#  - found near in a share under few of what a creek that has it shows (own, FLY_MISS), of fewn samples or more: such a creek
#    holds it itself in 1 case of 8 (a share of 12 %: half; of 35 %: 8 in 10), so it isn't named; under stray of that in the
#    creek's own samples: a stray;
#  - found near in many of them or more (of fewn samples): there, whatever hab says. The rule of thumb adds little to what the
#    samples on like water say: where 35 % or more of those near hold an insect, one on the creek itself does in 72 % of cases
#    where hab fits in the East and in 63 % where it doesn't (the West: 77 and 63).
FLY_SAMPLE = dict(km=20.0, dex=1.0, absent=3, p=0.05, near_p=0.2, sure=11, few=0.08, fewn=20, many=0.2, stray=0.03, pupae=6, near=[2.0, 0.1])
# How large a share of the samples hold an insect that a sample at another place of the same creek holds, and of those near it on
# other creeks (all 14 maps' samples, by side, 2026-12-29); sample_miss() makes each map's own from its samples. 0: under 5 % of
# all samples hold it (it lives where nets don't go, or in few creeks), so only one near that does puts it on a card, not the
# region's records. None: a miss says nothing: the Tricos, tiny until summer, are on the charts of 4 of 7 eastern rivers whose
# samples miss them, the fall caddis, in leaf packs, of 2 of 4 (the other groups: 3 of 55).
FLY_MISS = dict(
    E=dict(bwo=[0.84, 0.77], winterstones=[0.38, 0.31], quills=[0.66, 0.58], heptageniidae=[0.88, 0.81],
           ephemerella=[0.68, 0.57], drunella=[0.47, 0.37], ephemera=[0.21, 0.14], isonychia=[0.63, 0.47], trico=None, hex=0, whitefly=0, callibaetis=0, grannom=[0.7, 0.63], caddis=[0.94, 0.9], greensedge=[0.65, 0.58],
           fallcaddis=None, octcaddis=0, whitemiller=0, sallies=[0.69, 0.59], goldens=[0.75, 0.66],
           salmonflies=[0.55, 0.48], epeorus=[0.73, 0.63], rhithrogena=[0.45, 0.29], siphlonurus=0, skwala=0,
           goldendrake=0, eurylophella=[0.38, 0.32], hecuba=0),
    W=dict(bwo=[0.95, 0.91], winterstones=[0.34, 0.25], quills=[0.72, 0.68], heptageniidae=[0.81, 0.77],
           ephemerella=[0.58, 0.48], drunella=[0.83, 0.78], ephemera=0, isonychia=0, trico=[0.55, 0.39], hex=0,
           whitefly=0, callibaetis=[0.25, 0.17], grannom=[0.82, 0.75], caddis=[0.82, 0.74], greensedge=[0.83, 0.77],
           fallcaddis=0, octcaddis=[0.24, 0.1], whitemiller=0, sallies=[0.8, 0.78], goldens=[0.79, 0.7],
           salmonflies=[0.46, 0.33], epeorus=[0.8, 0.71], rhithrogena=[0.7, 0.59], siphlonurus=0, skwala=[0.48, 0.36],
           goldendrake=0, eurylophella=0, hecuba=0))
FLY_MISS_N = 20                                # places: how far the side's share holds a map's own
# On eastern limestone water (the reach's "dr") under half as many samples hold these as elsewhere (2,500-3,800 against
# 9,000-11,700 samples on the 8 eastern maps: Epeorus 18 % against 61 %, the yellow sallies 17 against 54); there only a sample
# on the creek itself, or its own chart, puts them on a card. In the West the samples on limestone are too few to say. Below
# dams: the hatches seldom on the eastern tailwaters' charts (hatchcharts.scarce_below_dams()), by the same rule.
FLY_LIMESTONE = dict(E=["winterstones", "drunella", "greensedge", "fallcaddis", "sallies", "salmonflies", "epeorus", "rhithrogena",
                        "eurylophella"], W=[])
FLY_END = 0.3                                  # a hatch's rank at the ends of its season, against 1 in its middle (ranks())
# The hatches a half-month's card names, at most; the midges, which hatch all year, only while fewer than FLY_SHOW - 1 others are
# on (an outside check, 2026-12-29: 19 of 138 of the rivers' own main hatches were on in the right month but fourth or
# later of three, often behind the midges).
FLY_SHOW = 4
FLY_TERR = {"ants": "#16 black ant", "beetles": "#14 foam beetle", "hoppers": "#10 foam hopper"}
FLY_MORE = dict(streamer=["#10 olive Woolly Bugger", "#6 sculpin streamer"], worm="#12 San Juan worm", egg="#14 egg",
                scud="#16 scud", attractor=["#14 Parachute Adams", "#12 Stimulator", "#14 Royal Wulff"],
                nymph=["#16 Pheasant Tail", "#10 Pat's Rubber Legs"])
FLY_SPIN = [[30, "1/32-1/16-oz inline spinner"], [600, "1/16-1/8-oz spinner or small spoon"],
            [None, "1/8-1/4-oz spoon or spinner"]]
FLY_C = dict(cold=7.0, nymph=8.0, dry=11.0, warm=19.0, high=1.8, big=300.0, name=0.3)   # C; flow x typical day; km2;
# name: the card names a hatch whose weight x season reaches it (summer midges don't crowd out the terrestrials)

# ---- time zones, for the clock times only: each state's standard offset (h) and daylight saving time; states the
# zone line crosses by a rough line (a reach near it may read an hour off)
STATE_TZ = {**{s: -5 for s in "CT DE DC GA ME MD MA NH NJ NY NC OH PA RI SC VT VA WV".split()},
            **{s: -6 for s in "AL AR IL IA LA MN MS MO OK WI".split()},
            **{s: -7 for s in "CO MT NM UT WY".split()}, **{s: -8 for s in "CA NV WA".split()},
            "AK": -9, "HI": -10, "AZ": -7, "ID": -7, "TN": -5, "KY": -5, "IN": -5, "FL": -5, "MI": -5,
            "ND": -6, "SD": -6, "NE": -6, "KS": -6, "TX": -6, "OR": -8}
NO_DST = {"AZ", "HI"}


def tz_of(st, lon, lat):
    """(standard UTC offset, observes daylight saving time) at a place in state st."""
    off = STATE_TZ.get(st, round(lon / 15))
    off = {"ID": -8 if lat > 45.6 else off, "TN": -6 if lon < -85.2 else off, "KY": -6 if lon < -85.6 else off,
           "IN": -6 if lon < -86.8 and (lat > 41.0 or lat < 38.3) else off, "FL": -6 if lon < -85.0 else off,
           "MI": -6 if lon < -87.6 and lat > 45.0 else off, "ND": -7 if lon < -101.3 and lat < 47.0 else off,
           "SD": -7 if lon < -100.5 else off, "NE": -7 if lon < -101.3 else off, "KS": -7 if lon < -101.5 else off,
           "TX": -7 if lon < -104.9 else off, "OR": -7 if lon > -117.7 and lat < 44.5 else off}.get(st, off)
    return off, st not in NO_DST


ZONES = {(-5, True): "America/New_York", (-6, True): "America/Chicago", (-7, True): "America/Denver", (-7, False): "America/Phoenix",
         (-8, True): "America/Los_Angeles", (-9, True): "America/Anchorage", (-10, False): "Pacific/Honolulu"}


def zone_of(states, lon, lat):
    """The time zone's name for an area reaching into `states` around a point: the zone most of those states keep there."""
    z = [ZONES[t] for t in (tz_of(s, lon, lat) for s in states) if t in ZONES]
    return max(sorted(set(z)), key=z.count) if z else "UTC"


def mid_date(h, year=YEAR):
    return dt.date(year, h // 2 + 1, 8 if h % 2 == 0 else 23)


def half_of(dates):
    """The half-month (0..23) of each date (a pandas datetime Series)."""
    return (dates.dt.month - 1) * 2 + (dates.dt.day > 15).astype(int)


def _fill_smooth(vals, n, min_n, log=False):
    """24 values: those with fewer than min_n behind them take their neighbours' (round the year), then one pass of a
    1-2-1 smoothing round the year; in logs where log."""
    a = np.array(vals, float)
    a[np.asarray(n) < min_n] = np.nan
    if np.isnan(a).all():
        return [None] * HALF
    if log:
        a = np.log(np.clip(a, 1e-3, None))
    idx = np.flatnonzero(~np.isnan(a))
    a = np.interp(np.arange(HALF), np.r_[idx - HALF, idx, idx + HALF], np.r_[a[idx], a[idx], a[idx]])
    a = (np.roll(a, 1) + 2 * a + np.roll(a, -1)) / 4
    return list(np.exp(a) if log else a)


def _wqp(res, units=None, lo=None, hi=None):
    """WQP narrowResult rows with value v, date, half-month h and site key (co-located stations one site, as
    watertemp.measured_sites() reads them); units: the unit codes kept (lower case). Single readings and the
    providers' daily means, each on the day it was measured (wqprows.py)."""
    import wqprows
    r = wqprows.readings(res, units=units, lo=lo, hi=hi)
    r["h"] = half_of(r.date)
    return r


# ---- the water temperature's year: the area's curve from the Water Quality Portal's dated readings ----
def water_season(res, st, summer_months=(7, 8), min_pairs=6):
    """{S, d[24], k[24], n[24]}: from the readings (WQP narrowResult rows) of sites with a Jul-Aug median, as
    watertemp.measured_sites() reads them (wqprows.py: daytime readings and daily means, co-located stations one site). For each half-month, over the
    sites read then too: (the site's median then - its Jul-Aug median) = d + (k - 1) (its Jul-Aug median - S), least
    squares; k kept to 0..1. Half-months with fewer than min_pairs such sites take their neighbours' values; then
    one pass of a 1-2-1 smoothing round the year."""
    import wqprows
    r = wqprows.readings(res, fahrenheit=True, daytime=True, lo=0, hi=40)
    r = r.join(st[["LatitudeMeasure", "LongitudeMeasure"]], on="MonitoringLocationIdentifier")
    r["key"] = r.LatitudeMeasure.round(3).astype(str) + "," + r.LongitudeMeasure.round(3).astype(str)
    r["h"] = half_of(r.date)
    med = r.groupby(["key", "h"]).v.median().unstack()
    summer = r[r.date.dt.month.isin(summer_months)].groupby("key").v.median()
    S_all = summer.reindex(med.index)
    S = float(summer.mean())
    d, k, n = np.full(HALF, np.nan), np.full(HALF, np.nan), np.zeros(HALF, int)
    for h in range(HALF):
        if h not in med:
            continue
        ok = med[h].notna() & S_all.notna()
        n[h] = int(ok.sum())
        if n[h] < min_pairs:
            continue
        x, y = (S_all[ok] - S).to_numpy(float), (med[h][ok] - S_all[ok]).to_numpy(float)
        A = np.c_[np.ones_like(x), x]
        (d_, e_), *_ = np.linalg.lstsq(A, y, rcond=None)
        d[h], k[h] = d_, min(max(1 + e_, 0.0), 1.0)
    for arr in (d, k):                           # gaps: from the nearest half-months on either side, round the year
        if np.isnan(arr).all():
            continue
        idx = np.flatnonzero(~np.isnan(arr))
        xs = np.r_[idx - HALF, idx, idx + HALF]
        arr[:] = np.interp(np.arange(HALF), xs, np.r_[arr[idx], arr[idx], arr[idx]])
    sm = lambda a: (np.roll(a, 1) + 2 * a + np.roll(a, -1)) / 4
    return dict(S=round(S, 2), d=[round(float(v), 2) for v in sm(d)], k=[round(float(v), 3) for v in sm(k)],
                n=[int(v) for v in n])


# ---- the same with watertemp.py's SUMMERS on (2026-12-29): the loggers' whole years beside the Portal's readings, and how
# much colder or warmer than the map's typical site the half-month's own normal air is at a place. A creek high up warms
# in June, not in April, and a coast stays mild all winter, which its July-August warmth alone doesn't say. The page needs
# nothing new of a reach: the air normal is read off its elevation, longitude and latitude (a plane fitted on the map's
# sites; at hidden sites as good as PRISM's own cell to 0.1 F), so `air` holds three figures a half-month:
#   T(h) = S + d[h] + k[h] (T_aug - S) + air.c[h] . (el / 1000 - air.at[0], lon - air.at[1], lat - air.at[2])
SEASON_GAIN = 0.01      # the share the hidden sites' error must fall by (as watertemp.PART_GAIN)
SEASON_MIN = 30         # sites a half-month needs for the air part (else 0 there)


def site_seasons(res, st, loggers=None):
    """(P, S, places): each site's median water temperature by half-month (P, sites x 24), its July-August median (S) and
    its lat, lon: the Portal's sites as water_season() reads them, and the loggers' (tempsites.half_months())."""
    import wqprows
    r = wqprows.readings(res, fahrenheit=True, daytime=True, lo=0, hi=40)
    r = r.join(st[["LatitudeMeasure", "LongitudeMeasure"]], on="MonitoringLocationIdentifier")
    r["key"] = r.LatitudeMeasure.round(3).astype(str) + "," + r.LongitudeMeasure.round(3).astype(str)
    r["h"] = half_of(r.date)
    P = r.groupby(["key", "h"]).v.median().unstack().reindex(columns=range(HALF))
    S = r[r.date.dt.month.isin([7, 8])].groupby("key").v.median().reindex(P.index)
    at = r.groupby("key")[["LatitudeMeasure", "LongitudeMeasure"]].first().reindex(P.index).set_axis(["lat", "lon"], axis=1)
    if loggers is not None and len(loggers):
        lg = loggers.set_index("id")
        Q = lg[[str(h) for h in range(HALF)]].set_axis(range(HALF), axis=1).astype(float)
        P, S, at = pd.concat([P, Q]), pd.concat([S, lg.summer.astype(float)]), pd.concat([at, lg[["lat", "lon"]]])
    ok = S.notna() & at.notna().all(axis=1)
    return P[ok], S[ok], at[ok]


def _season(P, S, Z=None, min_pairs=6):
    """water_season()'s least squares on P (sites x 24) and S (arrays); Z (sites x 24): each site's air normal of the
    half-month less its mean over the sites, one more term where SEASON_MIN sites have readings. -> (S, d, k, b)"""
    s0, sm = float(S.mean()), lambda a: (np.roll(a, 1) + 2 * a + np.roll(a, -1)) / 4
    d, k, b = np.full(HALF, np.nan), np.full(HALF, np.nan), np.full(HALF, np.nan)
    for h in range(HALF):
        ok = np.isfinite(P[:, h])
        if ok.sum() < min_pairs:
            continue
        x, y = S[ok] - s0, P[ok, h] - S[ok]
        air = Z is not None and ok.sum() >= SEASON_MIN
        X = np.c_[np.ones_like(x), x, Z[ok, h]] if air else np.c_[np.ones_like(x), x]
        c = np.linalg.lstsq(X, y, rcond=None)[0]
        k[h] = min(max(1 + c[1], 0.0), 1.0)
        if air and k[h] != 1 + c[1]:                 # k held at its end: the other two fitted again beside it
            c2 = np.linalg.lstsq(X[:, [0, 2]], y - (k[h] - 1) * x, rcond=None)[0]
            c = np.array([c2[0], k[h] - 1, c2[1]])
        d[h], b[h] = c[0], c[2] if air else 0.0
    for a in (d, k, b):
        i = np.flatnonzero(~np.isnan(a))
        if len(i):
            a[:] = np.interp(np.arange(HALF), np.r_[i - HALF, i, i + HALF], np.r_[a[i], a[i], a[i]])
    return s0, sm(d), sm(k), sm(b)


def _planes(air, X):
    """The 24 half-months' air normals (air: sites x 24) read off place (X: sites x elevation km, lon, lat): the
    coefficients (24 x 3) round the sites' mean place."""
    return np.linalg.lstsq(X - X.mean(0), air - air.mean(0), rcond=None)[0].T


def season_predict(f, S, X):
    """The water of sites with July-August temperature S at places X by half-month, from a _fit_season() result."""
    s0, d, k, c, x0 = f
    return np.maximum(s0 + d + np.outer(S - s0, k) + ((X - x0) @ c.T if c is not None else 0.0), 0.5)


def _fit_season(P, S, X=None, air=None):
    if air is None:
        s0, d, k, _ = _season(P, S)
        return s0, d, k, None, None
    c = _planes(air, X)
    s0, d, k, b = _season(P, S, (X - X.mean(0)) @ c.T)
    return s0, d, k, c * b[:, None], X.mean(0)


def water_year(on, off):
    """on() (water_season_on with its inputs), or off() where one of them can't be had: no copy of PRISM's months or of the
    loggers' half-months, and no network. The step goes on and names what is missing."""
    import netfetch
    try:
        return on()
    except (OSError, ValueError, RuntimeError) as e:
        netfetch.note(f"the water's year goes by the Portal's readings alone, as with WATER_SUMMERS off: {netfetch._short(e)}")
        return off()


def water_season_on(res, st, loggers, air_at, elev_at, groups):
    """water_season() from the Portal's sites and the loggers', with the air part where hidden sites gain by it. air_at,
    elev_at: functions of (lat, lon) giving the 24 air normals (C) and the elevation (m); groups: a function of
    (lat, lon) giving the labels of what is left out together, one array a test (whole creeks, 25-mile squares). Each
    step (loggers, then air) is taken only where the error at the hidden sites, July and August aside, falls by
    SEASON_GAIN or more in every test. `test_f`: those errors in F."""
    P, S, at = site_seasons(res, st, loggers)
    el, air = np.asarray(elev_at(at.lat, at.lon), float), np.asarray(air_at(at.lat, at.lon), float)
    ok = np.isfinite(el) & np.isfinite(air).all(1)
    P, S, at, air = P[ok].to_numpy(float), S[ok].to_numpy(float), at[ok], air[ok]
    X = np.c_[el[ok] / 1000, at.lon, at.lat]
    portal = ~at.index.isin(set(loggers["id"])) if loggers is not None and len(loggers) else np.ones(len(S), bool)
    off_summer = [h for h in range(HALF) if h not in (12, 13, 14, 15)]
    seen = np.isfinite(P[:, off_summer])

    def error(lg, place):
        out = []
        for g in groups(at.lat, at.lon):
            e = np.full((len(S), len(off_summer)), np.nan)
            for v in np.unique(g):
                te = g == v
                tr = ~te if lg else ~te & portal
                if tr.sum() < 20:
                    tr = ~te
                f = _fit_season(P[tr], S[tr], X[tr], air[tr] if place else None)
                e[te] = (season_predict(f, S[te], X[te]) - P[te])[:, off_summer]
            out.append(float(np.sqrt(np.mean(np.clip(e[seen], -8, 8) ** 2))))
        return out
    use, now, log = dict(loggers=False, air=False), error(False, False), []
    for part in use:
        if part == "loggers" and portal.all():
            continue
        new = error(**{"lg": True if part == "loggers" else use["loggers"], "place": part == "air"})
        take = all(b <= a * (1 - SEASON_GAIN) for a, b in zip(now, new))
        log.append([part, *(round(v * 1.8, 2) for v in now), *(round(v * 1.8, 2) for v in new), bool(take)])
        if take:
            use[part], now = True, new
    tr = np.ones(len(S), bool) if use["loggers"] else portal
    f = _fit_season(P[tr], S[tr], X[tr], air[tr] if use["air"] else None)
    out = dict(S=round(f[0], 2), d=[round(float(v), 2) for v in f[1]], k=[round(float(v), 3) for v in f[2]],
               n=[int(v) for v in np.isfinite(P[tr]).sum(0)], test_f=log)
    if use["air"]:
        out["air"] = dict(at=[round(float(v), 4) for v in f[4]], c=[[round(float(v), 3) for v in row] for row in f[3]])
    return out


def air_part(ws, el, lon, lat, h):
    """C the half-month's own normal air moves a reach's water there by (water_season_on); 0 without it."""
    a = ws.get("air")
    if not a:
        return 0.0
    c, at = a["c"][h], a["at"]
    return c[0] * (el / 1000 - at[0]) + c[1] * (lon - at[1]) + c[2] * (lat - at[2])


# ---- the flow's year and its ice: each USGS gauge's typical day by half-month ----
def flow_shapes(daily, sites, first_year=1991, min_years=10):
    """[[log10 km2, lat, lon, [24 ratios], site_no], ...]: per gauge with min_years+ of daily values (since first_year
    where it has that many there, else its whole record), the median day of each half-month over the median day of
    the year (the mean day where the median day is 0)."""
    daily = daily.assign(date=pd.to_datetime(daily.date))
    out = []
    for g in sites.itertuples():
        t = daily[daily.site_no.astype(str) == str(g.site_no)]
        rec = t[t.date.dt.year >= first_year]
        if rec.date.dt.year.nunique() < min_years:
            rec = t
        if rec.date.dt.year.nunique() < min_years or not np.isfinite(g.drain_area_va) or g.drain_area_va <= 0:
            continue
        h = half_of(rec.date)
        by = rec.groupby(h).cfs.median().reindex(range(HALF))
        base = rec.cfs.median()
        base = base if base > 0 else rec.cfs.mean()
        if not base > 0 or by.isna().any():
            continue
        out.append([round(math.log10(g.drain_area_va * 2.589988), 3), round(g.geometry.y, 4), round(g.geometry.x, 4),
                    [round(float(v), 3) for v in (by / base).clip(lower=0.001)], str(g.site_no)])
    return out


def ice_shapes(est, water, min_years=5):
    """Per gauge (est: {site_no: DataFrame of date, est (1 where the day's flow is flagged estimated or ice)}), the
    share of days ice-affected in each half-month: its flagged share then less its share in the half-months without
    ice (equipment, revisions), in the half-months whose typical water (water_season's S + d) is ICE_C or colder; 0 in
    the others. None for a gauge with fewer than min_years of flags. USGS marks a day estimated when ice spoils the
    stage-discharge relation, the usual case in winter: Vermont's Mad River near Moretown reads 81-94 % of its
    January and February days so, 3 % in summer; the Arroyo Seco above Pasadena shows no winter excess."""
    cold = [water["S"] + water["d"][h] <= ICE_C for h in range(HALF)]
    out = {}
    for site, t in est.items():
        if t is None or t.empty or pd.to_datetime(t.date).dt.year.nunique() < min_years:
            out[site] = None
            continue
        d = pd.to_datetime(t.date)
        share = t.est.groupby(half_of(d)).mean().reindex(range(HALF))
        warm = share[[not c for c in cold]].dropna()
        base = float(warm.mean()) if len(warm) else 0.0
        out[site] = [round(float(min(max(v - base, 0.0), 1.0)), 2) if c and pd.notna(v) else 0.0
                     for v, c in zip(share.values, cold)]
    return out


# ---- clarity, oxygen and hatches: the area's year from dated records ----
def clarity_season(res):
    """{ntu[24], n[24]}: the area's stream turbidity by half-month: each site's median in the half-month (NTU and the
    like; JTU, an old candle scale, left out), the median over the sites (MIN_SITES or more, else the neighbours')."""
    if res is None or "ResultMeasureValue" not in res:
        return dict(ntu=[None] * HALF, n=[0] * HALF)
    r = _wqp(res, units={"ntu", "fnu", "ntru", "ftu", "fnru", "fbu", "fbru"}, lo=0, hi=5000)
    if r.empty:
        return dict(ntu=[None] * HALF, n=[0] * HALF)
    sm = r.groupby(["MonitoringLocationIdentifier", "h"]).v.median().reset_index()
    by = sm.groupby("h").v
    n = by.size().reindex(range(HALF)).fillna(0).astype(int).tolist()
    ntu = _fill_smooth(by.median().reindex(range(HALF)).values, n, MIN_SITES, log=True)
    return dict(ntu=[None if v is None else round(float(v), 1) for v in ntu], n=n)


def do_sat(T, el):
    """Dissolved oxygen at saturation (mg/L) in fresh water at T C and el m: Benson and Krause's equation (APHA
    Standard Methods 4500-O) at 1 atm, times the air pressure at that height (barometric, scale height 8,434 m)."""
    K = T + 273.15
    ln = -139.34411 + 1.575701e5 / K - 6.642308e7 / K ** 2 + 1.2438e10 / K ** 3 - 8.621949e11 / K ** 4
    return math.exp(ln) * math.exp(-max(el, 0.0) / 8434.0)


def oxygen_season(do_res, temp_res, elev):
    """{sat[24], n[24]}: the area's typical oxygen saturation by half-month: each dissolved-oxygen reading (mg/L) over
    do_sat() at the water temperature read at the same sampling (ActivityIdentifier) and the site's elevation
    (elev: {MonitoringLocationIdentifier: m}); each site's median in the half-month, the median over the sites."""
    if do_res is None or "ResultMeasureValue" not in do_res or "ActivityIdentifier" not in temp_res:
        return dict(sat=[None] * HALF, n=[0] * HALF)
    d = _wqp(do_res, units={"mg/l"}, lo=0, hi=25)
    t = _wqp(temp_res, lo=-5, hi=100)
    if d.empty or t.empty:
        return dict(sat=[None] * HALF, n=[0] * HALF)
    t.loc[t["ResultMeasure/MeasureUnitCode"] == "deg F", "v"] = (t.v - 32) * 5 / 9
    # paired by sampling and day: a logger's deployment is one activity of many days (wqprows.py)
    t = t[t.v.between(0, 35)].groupby(["ActivityIdentifier", "date"]).v.median().rename("T")
    d = d.join(t, on=["ActivityIdentifier", "date"]).assign(
        el=lambda x: x.MonitoringLocationIdentifier.map(elev).fillna(0.0)).dropna(subset=["T"])
    if d.empty:
        return dict(sat=[None] * HALF, n=[0] * HALF)
    d["sat"] = [v / do_sat(T, e) for v, T, e in zip(d.v, d["T"], d.el)]
    d = d[d.sat.between(0.05, 2.0)]                                    # (a reading in % or a unit slip)
    sm = d.groupby(["MonitoringLocationIdentifier", "h"]).sat.median().reset_index()
    by = sm.groupby("h").sat
    n = by.size().reindex(range(HALF)).fillna(0).astype(int).tolist()
    sat = _fill_smooth(by.median().reindex(range(HALF)).values, n, MIN_SITES)
    return dict(sat=[None if v is None else round(float(v), 3) for v in sat], n=n)


def _weeks(counts, year=YEAR):
    """iNaturalist's counts by week of the year ({"1": n, ...}; None: none) in half-months, by each week's middle day."""
    h = [min(HALF - 1, (lambda d_: (d_.month - 1) * 2 + (d_.day > 15))(dt.date(year, 1, 1) + dt.timedelta(days=7 * w + 3)))
         for w in range(53)]
    return np.bincount(h, [float((counts or {}).get(str(w + 1), 0)) for w in range(53)], HALF)


def _rel(A, L):
    """The half-month's share of these records (A) over the year's share, among all records (L), with 10 records'
    worth of the year's share added (a half-month with few records reads near the year's), then one pass of a 1-2-1
    smoothing round the year; None x 24 where there are none."""
    if A.sum() == 0 or L.sum() == 0:
        return [None] * HALF
    rbar = A.sum() / L.sum()
    rel = (A + 10) / (rbar * L + 10)
    rel = (np.roll(rel, 1) + 2 * rel + np.roll(rel, -1)) / 4
    return [round(float(v), 3) for v in rel]


def hatch_curves(aq, allobs, stone=None, terr=None):
    """{rel[24], n[24], st: {rel, n}, terr: {rel, n, g}}: from iNaturalist's records by week of the year in the area's
    box (aq: mayflies and caddisflies, HATCH_TAXA; stone: the big stoneflies, STONE_TAXA; terr: {group: records} for
    TERR_TAXA's ants, beetles and grasshoppers; allobs: all verifiable records). rel, n: the aquatic insects (aq and
    stone together); st: the big stoneflies alone (for the words); terr: the mean of the groups' curves (g, each),
    with their records together (n), where any came."""
    L, S = _weeks(allobs), _weeks(stone)
    A = _weeks(aq) + S
    out = dict(rel=_rel(A, L), n=[int(v) for v in A], st=dict(rel=_rel(S, L), n=[int(v) for v in S]))
    g = {k: _rel(_weeks(v), L) for k, v in (terr or {}).items() if v is not None}
    g = {k: r for k, r in g.items() if r[0] is not None}
    if g:
        out["terr"] = dict(rel=[round(sum(r[h] for r in g.values()) / len(g), 3) for h in range(HALF)],
                           n=[int(v) for v in sum(_weeks(terr[k]) for k in g)], g=g)
    return out


def fly_curves(groups, allobs, west):
    """The part of LBL["cal"]["fly"] 11b_calendar.py measures: each FLY_GROUPS group's records by week in the box
    FLY_PAD deg round the area ({key: records}, None where they couldn't be had: the group is left out) as rel (its
    share by half-month over the year's share among all records there, allobs: _rel()) and n (its records there); west:
    the area lies west of FLY_WEST_LON (the hatches' names and windows by side)."""
    L = _weeks(allobs)
    g = {}
    for k, v in groups.items():
        if v is not None:
            w = _weeks(v)
            g[k] = dict(n=int(w.sum()), rel=_rel(w, L))
    return dict(west=bool(west), g=g)


def sample_miss(smp, prior):
    """{group: [own, near] or 0 or None} (FLY_MISS): how large a share of the samples on a creek hold an insect that a sample at
    another place on the creek holds (own), and of those near it on other creeks (near), in this map's own samples: agencies
    sample at one season (Connecticut's fall kicks hold the spring mayflies a third as often as Pennsylvania's), so what a
    miss says differs by map. Held toward the side's own (prior) as by FLY_MISS_N places."""
    S = [r + [None] * (9 - len(r)) for r in smp["sites"]]
    keys = [g["k"] for g in FLY_GROUPS][:smp.get("groups", 22)]
    if not S or "names" not in smp:
        return prior
    hit, able = np.zeros((len(S), len(keys))), np.zeros((len(S), len(keys)))
    for j, r in enumerate(S):
        n, full, k = r[4], r[4] if r[5] is None else r[5], 0
        for i in range(len(keys)):
            if r[3] >> i & 1:
                hit[j, i] = r[7][k] if r[7] else n
                k += 1
            able[j, i] = max(hit[j, i], full - sum(c for m, c in (r[6] or []) if m >> i & 1))
    x, y = np.array([r[0] for r in S]), np.array([r[1] for r in S])
    la = np.array([np.nan if r[2] is None else math.log10(max(r[2], 0.1)) for r in S])
    nm = np.array([-1 if r[8] is None else r[8] for r in S])
    got = np.zeros((2, 2, len(keys)))
    for j in range(len(S)):
        d = 111.2 * np.hypot(y - y[j], (x - x[j]) * math.cos(math.radians(y[j])))
        like = (d <= FLY_SAMPLE["km"]) & ~(np.abs(la - la[j]) > FLY_SAMPLE["dex"])
        like[j] = False
        own = like & (nm == nm[j]) & (nm[j] >= 0)
        for q, w in enumerate((own, like & ~own)):
            if w.any():
                n = able[w].sum(0)
                on = (hit[j] > 0) & (n > 0)
                got[q, 0] += on * hit[w].sum(0) / np.maximum(n, 1)
                got[q, 1] += on
    N = FLY_MISS_N
    return {k: p if not p else [round(float((got[q, 0, keys.index(k)] + N * p[q]) / (got[q, 1, keys.index(k)] + N)), 2) for q in (0, 1)]
            if k in keys else p for k, p in prior.items()}


def fly_table(fly, charts=None):
    """LBL["cal"]["fly"]: fly_curves()'s part with the rules map_calendar.js fly() reads (None: no fly lines). fly["area"]: the
    map, for its own rivers' hatch charts; charts: hatchcharts.charts(), all when None."""
    if fly is None:
        return None
    side = "W" if fly.get("west") else "E"
    win, pw = hatchcharts.windows(side == "W", charts), hatchcharts.ranks(side == "W", charts)
    smp = fly.get("samples")
    if smp:
        fly = dict(fly, samples=None, smp=dict(FLY_SAMPLE, miss=sample_miss(smp, FLY_MISS[side]), lime=FLY_LIMESTONE[side], dam=hatchcharts.scarce_below_dams(side == "W", charts), sites=smp["sites"], names=smp.get("names", []), pu=smp["pupae"]))
    # s: the samples were read for this group (a summary saved before a group was added says nothing of it: FLY_GROUPS grows
    # at its end only, as the samples' bits are its places)
    looked = smp.get("groups", 22) if smp else 0
    return dict({k: v for k, v in fly.items() if k not in ("samples", "area")},
                groups=[dict({k: g[k] for k in ("k", "w", "wc", "t", "hab", "v") if k in g}, s=int(bool(g["sx"]) and i < looked))
                        for i, g in enumerate(FLY_GROUPS)],
                pres=FLY_PRESENT, timed=FLY_TIMED, peak=FLY_PEAK, slack=FLY_SLACK, top=FLY_TOP, show=FLY_SHOW, terr=FLY_TERR,
                more=FLY_MORE, spin=FLY_SPIN, c=FLY_C, win=win, pw=pw, end=FLY_END, s0=hatchcharts.S0, smax=hatchcharts.S_MAX,
                charts=hatchcharts.river_charts(fly.get("area"), charts))


# ---- the horizon along each reach ----
def horizon_codes(z, transform, xs, ys, n_az=36, ray_m=3000, ray_step=30, res=10.0, eye=1.0):
    """For points (xs, ys, in the DEM's CRS; each reach's PTS points one after another, see 11b_calendar.py) the
    horizon's elevation angle (deg) in n_az bearings, as 10_sun.horizon() traces it."""
    inv = ~transform
    c, r = inv * (np.asarray(xs), np.asarray(ys))
    H, W = z.shape
    r0, c0 = np.clip(r.astype(int), 0, H - 1), np.clip(c.astype(int), 0, W - 1)
    z0 = z[r0, c0] + eye
    d = np.arange(ray_step, ray_m + 1, ray_step, dtype="float32")
    out = np.zeros((len(r0), n_az), "float32")
    for k, a in enumerate(np.radians(np.arange(0, 360, 360 / n_az))):
        rr = np.rint(r0[:, None] - np.cos(a) * d / res).astype(int)
        cc = np.rint(c0[:, None] + np.sin(a) * d / res).astype(int)
        ok = (rr >= 0) & (rr < H) & (cc >= 0) & (cc < W)
        zz = np.where(ok, z[np.clip(rr, 0, H - 1), np.clip(cc, 0, W - 1)], np.nan)
        ang = np.arctan((zz - z0[:, None]) / d)
        out[:, k] = np.nan_to_num(np.nanmax(np.where(np.isnan(ang), -np.pi / 2, ang), axis=1), nan=0)
    return np.degrees(out)


def pack_horizon(hz):
    """A reach's horizon (its points x 36 bearings, deg) as len(AZ) characters: the mean over its points, at each bearing
    of AZ as 1/4, 1/2, 1/4 of the bearings 10 deg to either side and itself, whole degrees 0..63."""
    m = hz.mean(axis=0)
    out = []
    for a in AZ:
        i = a // 10
        v = 0.25 * m[(i - 1) % 36] + 0.5 * m[i % 36] + 0.25 * m[(i + 1) % 36]
        out.append(CHARS[int(min(max(round(v), 0), 63))])
    return "".join(out)


def pack(horizon, tz, tz0):
    """A reach's cz: its horizon's characters, then its time zone's offset (CHARS[offset + 12]) where it isn't the
    map's (tz0)."""
    return horizon + ("" if tz == tz0 else CHARS[tz + 12])


# ---- the sum, as map_calendar.js works it out ----
def _lin(pts, x):
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def _dst(d):
    """US daylight saving time on day d: from the 2nd Sunday in March to the 1st Sunday in November."""
    a = dt.date(d.year, 3, 1)
    a += dt.timedelta(days=(6 - a.weekday()) % 7 + 7)
    b = dt.date(d.year, 11, 1)
    b += dt.timedelta(days=(6 - b.weekday()) % 7)
    return a <= d < b


_PATHS = {}


def sun_path(h, lat, year=YEAR):
    """The sun on half-month h's middle day at latitude lat, rounded to 0.1 deg (so a map's reaches share a few paths):
    (steps above the horizon as (minute of solar time, altitude, azimuth), the number of them, the equation of time
    in minutes, daylight saving time). NOAA's solar position formulas (the fractional year's Fourier series)."""
    la = math.floor(lat * 10 + 0.5) / 10
    key = (h, la, year)
    if key in _PATHS:
        return _PATHS[key]
    d = mid_date(h, year)
    n = d.timetuple().tm_yday
    g = 2 * math.pi / 365 * (n - 1)
    eot = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g)
                    - 0.040849 * math.sin(2 * g))
    dec = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
           + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    phi = math.radians(la)
    steps = []
    for i in range(0, 24 * 60, STEP_MIN):
        t = i / 60 + STEP_MIN / 120                # the middle of the step, solar time
        ha = math.radians((t - 12) * 15)
        alt = math.degrees(math.asin(math.sin(phi) * math.sin(dec) + math.cos(phi) * math.cos(dec) * math.cos(ha)))
        if alt <= 0:
            continue
        az = (math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(phi) - math.tan(dec) * math.cos(phi))) + 180) % 360
        steps.append((i + STEP_MIN / 2, alt, az))
    _PATHS[key] = (steps, len(steps), eot, _dst(d))
    return _PATHS[key]


def sun_day(h, lat, lon, hz, tz, dst=True, year=YEAR):
    """(hours of direct sun on the water, first and last minute of it in local clock time or None, day length in
    hours) on half-month h's middle day; hz = the horizon at AZ (deg), tz the standard UTC offset."""
    steps, up, eot, dst_ = sun_path(h, lat, year)
    pts = list(zip(AZ, hz))
    lit, first, last = 0, None, None
    for m, alt, az in steps:
        hzv = hz[0] if az <= AZ[0] else hz[-1] if az >= AZ[-1] else _lin(pts, az)
        if alt > hzv:
            lit += 1
            first = m if first is None else first
            last = m
    to_clock = lambda m: None if m is None else m - eot - 4 * (lon - 15 * tz) + (60 if dst and dst_ else 0)
    return lit * STEP_MIN / 60, to_clock(first), to_clock(last), up * STEP_MIN / 60


def prep(p, tab):
    """What calendar() reads off a reach (p as the page has it: fx, a, el, x, y, cz) and the area's tables; None for a
    reach the calendar can't be worked out for (no horizon, no fx, or neither a water temperature nor a tailwater)."""
    n = len(tab["az"])
    cz = p.get("cz")
    if not isinstance(cz, str) or len(cz) < n:
        return None
    t = (p.get("fx") or "").split(" ")
    if len(t) < 8:
        return None
    num = lambda v: None if v in (None, "", "-") else float(v)
    flags = t[8:]
    W, wt, cp, tw = num(t[0]), num(t[2]), num(t[3]), "w" in flags
    if wt is None and not tw:
        return None
    tz = CHARS.index(cz[n]) - 12 if len(cz) > n else tab["tz"]
    la = math.log10(max(p["a"], 0.01))
    wsum, acc, isum, iacc = 0.0, [0.0] * HALF, 0.0, [0.0] * HALF
    for g in tab["gauges"]:
        dkm = 111.2 * math.hypot(p["y"] - g[1], (p["x"] - g[2]) * math.cos(math.radians(p["y"])))
        w = math.exp(-0.5 * ((la - g[0]) / tab["sig"][0]) ** 2 - 0.5 * (dkm / tab["sig"][1]) ** 2)
        wsum += w
        for h in range(HALF):
            acc[h] += w * math.log10(g[3][h])
        if g[5] is not None:
            isum += w
            for h in range(HALF):
                iacc[h] += w * g[5][h]
    return dict(W=W, wt=wt, cp=cp, tw=tw, brook="b" in flags, canopy=min(max((cp or 0.0) / 100, 0.0), 1.0),
                hz=[CHARS.index(ch) for ch in cz[:n]], tz=tz, el=p.get("el") or 0.0,
                lr=[a / wsum if wsum > 0 else 0.0 for a in acc], ice=[a / isum if isum > 0 else 0.0 for a in iacc])


def low_oxygen_sites(do_res, do_st, reaches):
    """[[lon, lat, river, el, site, first year, last year, [[month, readings, under OXY_LOW[2], lowest], ...]], ...]:
    the Water Quality Portal's dissolved-oxygen sites (do_res: readings, do_st: their stations) with a month whose
    readings are at least OXY_LOW[1] under OXY_LOW[2] mg/L (OXY_LOW[0] readings or more, from OXY_LOW[4] years or more),
    each with the named reach it
    lies on (reaches: name, elev_m and geometry in the area's CRS; the nearest within 300 m). See OXY_LOW."""
    import geopandas as gpd
    if do_res is None or "ResultMeasureValue" not in do_res or do_st is None or not len(do_st) or reaches is None:
        return []
    d = _wqp(do_res, units={"mg/l"}, lo=0, hi=25)
    if d.empty:
        return []
    nmin, share, lim, _, ymin = OXY_LOW
    d["m"], d["y"] = d.date.dt.month, d.date.dt.year
    g = d.groupby(["MonitoringLocationIdentifier", "m"])
    t = pd.DataFrame({"n": g.v.size(), "low": g.v.apply(lambda x: int((x < lim).sum())), "lo": g.v.min(),
                      "ny": g.y.nunique()}).reset_index()
    t = t[(t.n >= nmin) & (t.ny >= ymin) & (t.low >= share * t.n)]
    st = do_st.drop_duplicates("MonitoringLocationIdentifier").set_index("MonitoringLocationIdentifier")
    t = t[t.MonitoringLocationIdentifier.isin(st.index)]
    if t.empty:
        return []
    ids = sorted(t.MonitoringLocationIdentifier.unique())
    lat = pd.to_numeric(st.loc[ids, "LatitudeMeasure"], errors="coerce").to_numpy()
    lon = pd.to_numeric(st.loc[ids, "LongitudeMeasure"], errors="coerce").to_numpy()
    pts = gpd.GeoDataFrame({"id": ids, "lat": lat, "lon": lon}, geometry=gpd.points_from_xy(lon, lat), crs=4326)
    pts = pts[np.isfinite(lat) & np.isfinite(lon)].to_crs(reaches.crs)
    named = reaches[reaches["name"].notna() & (reaches["name"].astype(str) != "")][["name", "elev_m", "geometry"]]
    j = gpd.sjoin_nearest(pts, named, max_distance=300, distance_col="dm").sort_values(["id", "dm"]).drop_duplicates("id")
    yr = d.groupby("MonitoringLocationIdentifier").date.agg(["min", "max"])
    out = []
    for r in j.itertuples():
        if not np.isfinite(r.elev_m):
            continue
        u = t[t.MonitoringLocationIdentifier == r.id].sort_values("m")
        out.append([round(float(r.lon), 5), round(float(r.lat), 5), str(r.name), int(round(float(r.elev_m))),   # (as the pages' el)
                    str(st.loc[r.id].get("MonitoringLocationName", r.id)), int(yr.loc[r.id, "min"].year),
                    int(yr.loc[r.id, "max"].year), [[int(x.m), int(x.n), int(x.low), round(float(x.lo), 1)] for x in u.itertuples()]])
    return out


def oxy_notes(p, tab):
    """The low-oxygen notes on a reach (p as the page has it): the indexes of tab["oxylow"]'s sites it takes, being a
    tailwater reach (fx flag w) of the site's river, within OXY_LOW[3] km of it and not below it (el). See OXY_LOW."""
    P = prep(p, tab)
    sites = tab.get("oxylow") or []
    if P is None or not P["tw"] or not sites:
        return []
    out = []
    for i, s in enumerate(sites):
        if p.get("n") != s[2] or (p.get("el") or 0.0) < s[3]:
            continue
        if 111.2 * math.hypot(p["y"] - s[1], (p["x"] - s[0]) * math.cos(math.radians(p["y"]))) <= tab["oxy_low"][3]:
            out.append(i)
    return out


def _at(curve, x):
    """A curve of 24 half-months, round the year, read at x (half-months, fractional: between the half-months' values)."""
    i = math.floor(x)
    f = x - i
    a, b = curve[i % HALF], curve[(i + 1) % HALF]
    return a + (b - a) * f


def hatch_shift(ws, wt, h, tab, air=0.0):
    """How many half-months later (+) or earlier (-) a reach's aquatic hatches come than the area's, in half-month h:
    its water's difference from the area's typical site then, k[h] (wt - S) (and air_part()), over the area's warming then (the change
    of d across the half-months either side, halved), faded as that warming falls under HATCH_SHIFT[0] C a half-month
    (0 while the water cools) and held to HATCH_SHIFT[1]. See HATCH_SHIFT."""
    r = (ws["d"][(h + 1) % HALF] - ws["d"][(h - 1) % HALF]) / 2
    if r <= 0:
        return 0.0
    r0, cap = tab["hshift"]
    s = -(ws["k"][h] * (wt - ws["S"]) + air) * r / (r * r + r0 * r0)
    return min(max(s, -cap), cap)


def half(P, p, tab, h):
    """One half-month of a reach (P = prep(p, tab)): its score 0..100 and its parts."""
    ws = tab["water"]
    base = ws["S"] if P["wt"] is None else P["wt"]
    air = air_part(ws, P["el"], p["x"], p["y"], h)
    T = max(0.5, ws["S"] + ws["d"][h] + ws["k"][h] * (base - ws["S"]) + air)
    if P["tw"]:
        T = min(max(T, tab["tail"][0]), tab["tail"][1])
    sT = _lin(tab["thermal"]["brook" if P["brook"] else "trout"], T)
    lr = P["lr"][h]
    yr = P["W"] is not None and P["W"] >= tab["year_round"]
    # a tailwater's flow is the dam's releases, not the area's natural year; a creek that flows every summer by its
    # own evidence (the fish score's water term) takes no low-water mark from the gauges' smaller, drier creeks
    sQ = 1.0 if P["tw"] or (lr < 0 and yr) else _lin(tab["flow"], lr)
    dry = min(1.0, P["W"] / tab["year_round"]) if (P["W"] is not None and tab["dry"][0] <= h < tab["dry"][1]) else 1.0
    sun, first, last, day = sun_day(h, p["y"], p["x"], P["hz"], P["tz"], tab["dst"])
    e = (sun / day if day > 0 else 0.0) * (1 - 0.8 * P["canopy"])
    warm, cold = 1 - 0.30 * e, 0.85 + 0.15 * e
    f = min(max((T - tab["light"][1]) / (tab["light"][0] - tab["light"][1]), 0.0), 1.0)
    sL = cold + (warm - cold) * f
    ice = P["ice"][h]
    sI = 1 - tab["ice_k"] * ice
    ntu = tab["clarity"]["ntu"][h]
    sC = 1.0 if ntu is None else _lin(tab["clar"], ntu)
    sat = tab["oxygen"]["sat"][h]
    do = None if sat is None else do_sat(T, P["el"]) * sat
    sO = 1.0 if do is None else _lin(tab["oxy"], do)
    # what there is to eat: the aquatic insects' curve read at the reach's own timing (a tailwater's water is the dam's:
    # the area's timing), the terrestrials' as it is, the larger of the two (HATCH_TAXA, STONE_TAXA, TERR_TAXA)
    hc = tab["hatch"]
    sh = 0.0 if P["tw"] or P["wt"] is None else hatch_shift(ws, P["wt"], h, tab, air)
    relA = None if hc["rel"][0] is None else _at(hc["rel"], h - sh)
    st, te = hc.get("st"), hc.get("terr")
    relS = None if not st or st["rel"][0] is None else _at(st["rel"], h - sh)
    relT = None if not te or te["rel"][0] is None else te["rel"][h]
    rel = max([v for v in (relA, relT) if v is not None], default=None)
    sB = 1.0 if rel is None else tab["hatch_lo"] + (1 - tab["hatch_lo"]) * min(max(rel, 0.0), 1.0)
    x = 100 * sT * sQ * dry * sL * sI * sC * sO * sB
    return dict(h=h, T=T, sT=sT, ratio=10 ** lr, sQ=sQ, dry=dry, yr=yr, sun=sun, first=first, last=last, day=day, e=e, sL=sL,
                ice=ice, sI=sI, ntu=ntu, sC=sC, do=do, sO=sO, rel=rel, relA=relA, relS=relS, relT=relT, sh=sh, sB=sB,
                score=int(math.floor(x + 0.5)))


def calendar(p, tab):
    """The 24 half-months of one reach (p as the page has it), tab = LBL["cal"]; None where prep() gives none."""
    P = prep(p, tab)
    return None if P is None else [half(P, p, tab, h) for h in range(HALF)]


def _cross(T, start, level, down):
    """When (in half-months from half-month start's middle, within a year; fractional) the curve T first crosses level
    going down (down) or up, read straight between the half-months' values; None where it doesn't."""
    for i in range(start, start + HALF):
        a, b = T[i % HALF], T[(i + 1) % HALF]
        if (a > level >= b) if down else (a < level <= b):
            return i + (a - level) / (a - b)
    return None


def spawn(p, tab, cal=None):
    """The reach's spawning windows (information only): [[species, first, last, the last half-month its eggs are in
    the gravel], ...] in the order brook, brown, rainbow, cutthroat, half-months round the year; [] where the reach
    names no trout. Species: those its sp names (a record or a designation) and wild brook trout water (fx flag b).
    See SPAWN_FALL_C, SPAWN_SPRING_C and CUTT_PEAK."""
    P = prep(p, tab)
    if P is None:
        return []
    sw = tab.get("spawn")
    sp = {sw["spp"][c] for c in sp_letters(p) if c in sw["spp"]} if sw else set()
    if P["brook"]:
        sp.add("brook")
    if not sw or not sp:
        return []
    cal = cal or calendar(p, tab)
    T = [c["T"] for c in cal]
    hot = cold = 0
    for h in range(1, HALF):
        if T[h] > T[hot]:
            hot = h
        if T[h] < T[cold]:
            cold = h
    hm = lambda t: int(math.floor(t + 0.5)) % HALF

    def spring():                       # rainbows: from the winter low (or 5 C) to 10 C, warming; spring_min at the least
        lo, hi = sw["spring"]
        t0 = _cross(T, cold, lo, False) if T[cold] < lo else None
        a = cold if t0 is None else hm(t0)
        t1 = None if T[cold] >= hi else _cross(T, cold, hi, False)
        b = a if t1 is None else hm(t1)
        return a, b if (b - a) % HALF + 1 >= sw["spring_min"] else (a + sw["spring_min"] - 1) % HALF

    out = []
    t9 = _cross(T, hot, sw["fall"][0], True)
    t7 = None if t9 is None else _cross(T, int(math.floor(t9)), sw["fall"][1], True)
    for k in ("brook", "brown"):
        if k in sp:
            a, b = sw["fall_months"][k] if t9 is None or P["tw"] else (hm(t9), (hm(t9) + 1) % HALF if t7 is None else hm(t7))
            out.append([k, a, b, sw["eggs"]])
    if "rainbow" in sp:
        a, b = spring()
        out.append(["rainbow", a, b, (b + sw["eggs_spring"]) % HALF])
    if "cutthroat" in sp:
        pk = 4
        for h in range(5, 16):
            if P["lr"][h] > P["lr"][pk]:
                pk = h
        a, b = ((pk + 1) % HALF, (pk + sw["cutt_len"]) % HALF) if cal[pk]["ratio"] >= sw["cutt"] else spring()
        out.append(["cutthroat", a, b, (b + sw["eggs_spring"]) % HALF])
    return out


def table(water, gauges, ice, clarity, oxygen, hatch, tz, dst, oxylow=None, fly=None):
    """LBL["cal"]: the area's tables, as map_calendar.js reads them. gauges: flow_shapes()'s, each with its ice
    shares (ice_shapes(), by site) appended; oxylow: low_oxygen_sites()'s; fly: fly_curves()'s."""
    return dict(water=water, gauges=[g + [ice.get(g[4])] for g in gauges], clarity=clarity, oxygen=oxygen, hatch=hatch,
                oxylow=oxylow or [], oxy_low=list(OXY_LOW),
                tz=tz, dst=dst, thermal=THERMAL, flow=FLOW, dry=[DRY.start, DRY.stop], year_round=YEAR_ROUND,
                tail=list(TAILWATER_C), sig=[FLOW_SIG_LOG, FLOW_SIG_KM], light=[WARM_C, COLD_C], ice_k=ICE_K,
                clar=CLARITY, oxy=OXY, hatch_lo=HATCH_LO, az=AZ, year=YEAR, step=STEP_MIN,
                hshift=list(HATCH_SHIFT), stone=[STONE_SEASON, STONE_MIN], terr_word=[TERR_WORD, TERR_SEASON],
                spawn=dict(fall=list(SPAWN_FALL_C), fall_months={k: list(v) for k, v in SPAWN_FALL_MONTHS.items()},
                           eggs=EGGS_UNTIL, spring=list(SPAWN_SPRING_C), spring_min=SPRING_MIN, eggs_spring=EGGS_SPRING,
                           cutt=CUTT_PEAK, cutt_len=CUTT_LEN, spp=SPP),
                fly=fly_table(fly))


# ---- the map step (06_map.py) ----
def page_props(sids, regions, map_out):
    """(cz for each drawn reach, the area's tables for LBL["cal"]) from 11b_calendar.py's files; a piece 06_map.py adds
    for drawing ("<sid>+<n>") takes its reach's. (Nones, None) where 11b_calendar.py hasn't run."""
    p = f"{map_out}/calendar.json"
    if not os.path.exists(p):
        return [None] * len(sids), None
    cz = {}
    for r in regions:
        f = f"{map_out}/{r}/calendar_streams.csv"
        if os.path.exists(f):
            t = pd.read_csv(f, dtype=str, keep_default_na=False)
            cz.update(zip(t.sid, t.cz))
    return [cz.get(str(s).split("+")[0]) for s in sids], json.load(open(p))


def same_summers(cal, setting):
    """Stops where the calendar's tables (calendar.json) were made with another WATER_SUMMERS than this step runs with: the
    water of the card and of the calendar would mean different summers."""
    was = (cal or {}).get("water_summers", "off")
    if cal and was != setting:
        raise SystemExit(f"calendar.json was made with WATER_SUMMERS {was!r}, this step runs with it {setting!r}: run 11b_calendar.py again")


def add_to_pages(map_out):
    """map_calendar.js at the end of both map pages (stream_map.html, stream_map_3d.html), after map_score.js, whose
    fish score line in the stream popups it adds the calendar to."""
    js = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "map_calendar.js")).read()
    assert "</script" not in js.lower(), "map_calendar.js must not close its <script>"
    for f in ("stream_map.html", "stream_map_3d.html"):
        path = f"{map_out}/{f}"
        if not os.path.exists(path):
            continue
        h = open(path).read()
        i = h.rfind("</body>")
        assert i > 0, f"{f}: no </body>"
        with open(path, "w") as out:
            out.write(h[:i] + "<script>" + js + "</script>\n" + h[i:])
