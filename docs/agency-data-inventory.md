# Agency data inventory: every public data product, 34 states (2026-12-10)

`data/agency_inventory.csv` lists every public data product found for the maps' data kinds (playbook section 3) in
AL AK AZ CA CO CT DE GA HI ID KY ME MD MA MS MT NV NH NJ NM NY NC OH OR PA RI SC TN UT VT VA WA WV WY, plus federal,
tribal and university publishers (state `US`). One row per product and kind, with the playbook's columns (section 4).
The coverage matrix (`audit/scripts/coverage_matrix.py`) holds every map to it. This page has the numbers, the short
ranked list of the biggest unread sources, the state-by-kind grid with the stop rule, the choices logged, and what is
still open.

## How it was built

1. **Hand research** (2026-12-03 and 2026-12-10). 30 research agents in wave 1 and 21 continuation agents in wave 2
   followed the playbook checklist, state by state and kind by kind. Their notes are in the overview's notes folder,
   `inventory/inv/*.md`; AGENT-STATUS.md lists where each one stopped. 6,205 rows.
2. **Other sessions' tables folded in.** Parcels: one row per county, from the parcel session's county decisions.
   Products read or handed in by the stocking, fish-survey, lidar and hand-list sessions. 23 read claims settled
   against the code or the patches (`overrides.csv`).
3. **Machine catalog pass, the independent second pass.** Scripts listed every dataset in the catalogs:
   - ArcGIS REST directories of 137 agency servers: 164,000 layers;
   - every public item of 138 agency ArcGIS Online orgs, with the layers of their hosted services: 731,000 rows;
   - ArcGIS Online searched by 75 data-kind terms within each state's box;
   - 22 Socrata state portals (18,000) and 6 CKAN portals (Virginia, California, California Natural Resources, Hawaii, Alaska EPSCoR, AmeriGEOSS);
   - ScienceBase (56,000), Zenodo (7,500) and Dryad (1,600).

   Machines dropped what the inventory already held: the same service, item id, Socrata or ScienceBase id, DOI, URL
   or product name. They also dropped non-data items, county, city and private publishers, and tile-by-tile copies
   of national products, and folded copies of one product together: 220,000 candidates became 17,902 lines. A cheap
   model kept 4,700 of those lines as data products from the catalog's own words; 7,189 rows were added in v3, and
   the listings still running then added 317 more.
4. **Gap sizing.** Every open row has its maps and the drawn creek miles of the states it covers in `gap_size`
   (from `cell_miles_all.csv`), and an owner. The ranked list below is sized from the research agents' own measures
   (miles, reaches and counts in the map boxes), not from a formula: the formula in `evaluate.py` over-ranks broad
   national products and is kept only for the long list (`gaps_ranked.csv` in the notes folder).
5. **Adversarial pass (v4, 2026-12-10)**, state by state, in two parts:
   - *Every catalog row opened.* Scripts fetched each row's own catalog metadata (title, description, fields,
     dates, licence) from ArcGIS, Socrata, CKAN, ScienceBase, Zenodo and Dryad, one request at a time per host.
     A cheap model then judged every row against the state's hand rows: 8,156 judged; kept 2,235 (48 of high
     map value), duplicate 3,211, superseded 404, blocked 6, dropped 2,300. Dropped rows are logged with their
     reason in the notes folder (`catalog/dropped_v4.csv`, 2,296 rows: single-site studies, copies of national
     products, off-topic, coast and ocean, amphibians, reptiles and mammals). 401 rows judged before their metadata
     arrived were judged again once it did (about 140 verdicts changed). Kept rows are marked in `checked` ("v4
     judge: catalog metadata read, kept (map value ...)").
   - *Every grown or empty cell hunted.* For each state x kind cell where the catalog pass had found more, or that
     had no rows (660 cells), an agent searched for products neither pass had: the agencies' own data pages and
     document libraries, APIs outside the catalogs, state clearinghouses, university and federal products. They
     added 672 products and 188 "none found" rows (each after at least two relevant pages). When web search
     ran out, the 20 cells still unsearched were hunted by opening agency pages and catalog search APIs (16 gained
     products, 4 ended "none found"). Their rows are marked "v4 adversarial pass".

Totals: **18,557 rows**. Status: open 2,158, catalogued 5,931, duplicate 2,533, superseded 330,
read 5,220 (used by the pipeline 1,057, only kept or in a patch 4,163), needs_user 1,421, none found 920; old reason words still on rows:
blocked 21, terms forbid 23, user skipped 0. Every row has an `id` and its kind's owner.

## States the 14 maps cross (from the outlines)

| map | states |
|---|---|
| central_pa | PA |
| central_vt | VT, NY (edge: Lake Champlain) |
| feather_yuba, la, s_sierra, shasta_lassen | CA |
| jackson | ID, WY |
| lexington_va | VA, WV |
| n_georgia | GA, NC, SC, TN |
| ne_ct | CT, MA, RI |
| or_cascades | OR, WA |
| se_pa | PA, DE, MD, NJ (edge: the Delaware) |
| smokies | NC, TN |
| w_nc | NC, SC, TN |

Map states (20): CA CT DE GA ID MA MD NC NJ (edge) NY (edge) OR PA RI SC TN VA VT WA WV WY. No map yet (14): AL AK
AZ CO HI KY ME MS MT NH NM NV OH UT (Alaska's Kenai work is on its own branch).

## Coverage matrix on this inventory

1,089 cells (14 maps x their states x 30 kinds, edge states for the water kinds only): 837 read, 75 partial,
177 missing; **768 fail**. Of 13,271 rows a map covers, **2,463 fail** (not read and not settled by an allowed status): 2,144 open,
0 duplicate or superseded with no numbers on the row, 317 in a patch not installed, 3,616 read and kept but used by no score, card or check (not failing, not done), 2 with an old reason word.
1288 wait on the user (needs_user).

### Owners and status hand-backs

Owners hand back `id,status,read_by_pipeline,kind,evidence,by` CSVs into the notes folder's `inventory/status/`;
`audit/scripts/inventory_merge.py` merges them and rejects what the playbook does not allow. Merged: lidar, lakes/geology/soils,
state-hydro, flow, water temperature, survey, insects, falls, stored-layer and wave-3 hand-ins, hunt passes 4 to 9 and the duplicate check. Rows a map covers, by owner:

| owner | rows a map covers | read | stored | needs_user | reasoned | in a patch | open | not allowed | no evidence | no request | failing |
|---|---|---|---|---|---|---|---|---|---|---|---|
| data-inventory (local_e7cd8538) | 214 | 10 | 59 | 2 | 77 | 2 | 63 | 1 | 0 | 0 | 66 |
| edges-and-floor (local_07c3c7ba) | 399 | 18 | 152 | 30 | 163 | 25 | 11 | 0 | 0 | 0 | 36 |
| falls-finder-v2 (local_dc4164e9) | 433 | 42 | 150 | 32 | 145 | 24 | 40 | 0 | 0 | 0 | 64 |
| flow (local_34b893c2) | 653 | 25 | 107 | 72 | 238 | 81 | 130 | 0 | 0 | 0 | 211 |
| hidden-rules-audit (local_c8779bfa) | 897 | 56 | 250 | 83 | 313 | 35 | 160 | 0 | 0 | 0 | 195 |
| lidar (local_adabe3da) | 377 | 36 | 16 | 27 | 212 | 25 | 61 | 0 | 0 | 0 | 86 |
| owner-names (local_5625d74f) | 548 | 29 | 223 | 12 | 228 | 4 | 51 | 1 | 0 | 0 | 56 |
| research-trout-habitat (local_74755ad9) | 3921 | 11 | 863 | 297 | 1936 | 36 | 778 | 0 | 0 | 0 | 814 |
| salmon-species (local_17ba4524) | 1230 | 110 | 526 | 198 | 329 | 10 | 57 | 0 | 0 | 0 | 67 |
| species-sources (local_88f34843) | 522 | 43 | 61 | 111 | 124 | 38 | 145 | 0 | 0 | 0 | 183 |
| stocked-score (local_550c1ba1) | 235 | 115 | 0 | 24 | 59 | 5 | 32 | 0 | 0 | 0 | 37 |
| trails-roads (local_bdf05ec2) | 1495 | 159 | 521 | 140 | 570 | 17 | 88 | 0 | 0 | 0 | 105 |
| trout-calendar (local_aa33eb5d) | 378 | 32 | 151 | 85 | 56 | 6 | 48 | 0 | 0 | 0 | 54 |
| watertemp-better (local_79984549) | 1969 | 31 | 537 | 175 | 737 | 9 | 480 | 0 | 0 | 0 | 489 |
| **all** | 13271 | 717 | 3616 | 1288 | 5187 | 317 | 2144 | 2 | 0 | 0 | 2463 |

## The biggest unread sources, ranked by how much they would change the maps

Sizes are the agents' measured counts in today's map boxes (imperial). Rows 16-22 come from the v4 pass: their
sizes are the publishers' own counts, not measured in the boxes (no counting queries against shared services,
per the rule of 2026-12-10).

| # | source(s) | what changes | maps | effort | owner |
|---|---|---|---|---|---|
| 1 | **Newer lidar the pipeline cannot see.** Bugs: `lidarstore.py:750` reads a failed NOAA STAC request as "no collection" (w_nc's list holds 76 of ~498 collections); `lakelidar.py:111` + `lidarstore.py:842` exact-name unit match; STAC end dates; gap-fill order puts the 5 m SLR mosaic first. Sources behind them: NC post-Helene 2025 QL1, GA Helene D25, VA_Central_D24, CT 2023 QL1, DOGAMI 3 ft DTM | creek lines, gradients, falls and pools traced from 2013-17 surveys or none: w_nc 8,026 mi + smokies 1,626 mi, n_georgia 6,933 mi, lexington_va 6,522 mi (plus 9,023 reaches with no lidar), ne_ct 1,852 mi, or_cascades 3,736 mi with no lidar today | w_nc smokies n_georgia lexington_va ne_ct or_cascades | S (bugs), M | lidar (local_adabe3da) |
| 2 | **Pennsylvania thermal class, wild-trout lists, fishless chemistry.** PA DEP Chapter 93 uses (222,617 reaches), PFBC "Streams Being Considered for Wild Trout" (386 surveyed wild streams on no list in central_pa), PFBC's own Class A layer (newer than the DCNR copy), PASDA natural-reproduction tributaries, acid mine drainage (1,895 stations under pH 5; 9,493 mine-drainage + 3,986 acid-deposition impaired reaches) | fish score and labels on 12,298 mi of central_pa and se_pa: cold-water class on every reach, wild water added, dead AMD streams marked down | central_pa se_pa (lexington_va, smokies for acid) | S | salmon-species (local_17ba4524), watertemp-better (local_79984549) |
| 3 | **West Virginia has no WV source on lexington_va.** WVDNR Stocked Trout Streams and Coldwater Regulations (705 mi, 203 mi catch-and-release), WVDEP B2 trout use (2,901 mi), WVDNR daily stocking sheet (2,877 events), access sites (bug: `accesspoints.py:16` misreads the licence; 111 sites + 134 parking lots), 31 lakes with 27,552 depth contours | designations, stocking, access and lakes on 6,468 mi of drawn WV creek | lexington_va | S | salmon-species |
| 4 | **Water-temperature reader bugs.** `watertemp.py:200/205` dates CT DEEP daily means by deployment start (30,164 true July-August days at 224 sites dropped in ne_ct, non-summer rows kept as summer); the 07-18 hour filter drops daily-mean stations (198 or_cascades sites) | thermal term of the fish score | ne_ct or_cascades | S | watertemp-better |
| 5 | **Fires 2020-2025 outside California, with severity.** `11_context.py:127` reads a history layer with 342 perimeters for 2020-24 (14,755 for 2015-19); WFIGS all-years fills them (or_cascades 56 fires of 10+ acres incl. the 2020 Labor Day fires, w_nc 46, lexington_va 39, smokies 35); `scoring.py:208` needs severity, so pair with LANDFIRE Annual Disturbance + BAER | burn term on every reach in those fires | or_cascades w_nc lexington_va smokies (+ n_georgia, jackson) | S | research-trout-habitat (local_74755ad9) |
| 6 | **State cold-water and trout designations not read.** OR DEQ uses + spawning (113,824 reaches), NC DEQ thermal classes (82,882 WNC segments), GA EPD primary vs secondary trout (4,219 mi reproducing vs 4,828 mi stocked-only on n_georgia), WY DEQ cold-water use (13,095 jackson lines), CA Basin Plan COLD/SPWN, VA DEQ Class V/VI (12,991 lines), SC classes; bug `config.py:164` (n_georgia's hand list skips nc_trout/tn_trout) | designated-water term and labels | or_cascades w_nc smokies n_georgia jackson lexington_va, all CA maps | S | salmon-species |
| 7 | **Lidar-derived stream networks and flow permanence.** VT VHDCARTO (2,870 mi of central_vt creek intermittent where NHD says perennial), VA DCR Perennial Streams 2025, Chesapeake Bay hyper-resolution hydrography (77% of central_pa), ODF Statewide Flow Line (fish-bearing, perennial/seasonal), NC ATLAS (2.1x NHD length), BLM OR/WA | which creeks are drawn and whether they hold water (under the "never show a wet creek as dry" rule) | central_vt lexington_va central_pa or_cascades w_nc smokies | M | edges-and-floor (local_07c3c7ba), sharper creek lines |
| 8 | **Barriers and waterfalls.** SARP barrier inventory (16,404 in lexington_va; ne_ct 1,188 dams + 693 crossings; only NID read), SARP/NACC waterfalls (~2,550 falls not on the maps), ODFW passage barriers (727 named falls with heights, 430 new), SARP/TU Nantahala lidar drops (1,317 confirmed falls), TN Landforms (1,124 falls with heights; CC BY-NC-SA), USFS AOP (386 natural falls) | barrier term, falls and swimming layers | lexington_va ne_ct or_cascades w_nc smokies n_georgia, CA maps | S | falls-finder-v2 (local_dc4164e9) |
| 9 | **Shade from 1 m canopy.** Meta/WRI 1 m canopy height (state 1 m: VT 0.5 m 2022, VA), VCGI daylight grid, OR DEQ Heat Source shade (73,858 nodes) | shade is 35% of the thermal term; read today from 30 m NLCD | all 14 | M | watertemp-better |
| 10 | **Aquatic insects.** PA DEP Macro_Taxa (5,060 central_pa sites vs 122 read), NAMC's newer service (bug `benthic.py:29`; +12,816 samples, or_cascades +697), VT DEC biomonitoring (4,760 samples vs 27; CC BY-NC), Chesapeake Bay benthic API (~4,800 VA/WV), CEDEN since 2020; hatch timing runs 2-4 weeks late (`11b_calendar.py:151`) | trout calendar and hatch popups | central_pa se_pa or_cascades central_vt lexington_va, CA maps | S | trout-calendar (local_aa33eb5d) |
| 11 | **Dated stocking still unread.** PFBC dated schedule (current season only: it vanishes each spring, collect now), WGFD FishStock 1985-2026, MD DNR (nothing from Maryland read on se_pa), VA DWR dated archive (~717 events a season; also fixes 116 VA "WT" reaches marked stocked, `troutdata.py:484`) | stocked score and stocking popups | central_pa se_pa jackson lexington_va | M | salmon-species, stocked-score (local_550c1ba1) |
| 12 | **Releases and non-USGS gauges.** TVA (14 dams), Duke Energy, USACE CWMS, SRBC (52 projects); CDEC operator gauges (92) and canal diversions; NWPS stage gauges (~110); diversions outside LA (OWRD 6,153 consumptive PODs, CalWATRS) | tailwater flows, live flow popups, diversion rule beyond LA | smokies w_nc lexington_va central_pa or_cascades jackson, CA maps | S-M | flow model owner |
| 13 | **Public access.** PA DCNR navigable waters (1,827 mi of public streambed in central_pa, 330 mi in se_pa), MAPLand Act easements (~3,400 in the boxes), trailheads as route starts (VA DCR 1,669) | where fishing is legal, route starts | central_pa se_pa, all 14 | S | access owner |
| 14 | **Closures.** USFS orders in the West (or_cascades 2,285 closed lines + 201 areas), keyless DOT feeds for se_pa/central_pa/ne_ct (none read today), SC 511, game-land and WMA gates (PGC 4,062 closed + 1,780 gates; VA WMA 95 roads + 65 gates; WV 2,601) | approach times and routes | or_cascades se_pa central_pa ne_ct w_nc n_georgia lexington_va | S | missing-trails-roads (local_bdf05ec2) |
| 15 | **More temperature loggers.** EcoSHEDS (central_vt 189 vs 92 read), SRBC continuous monitoring (~30 central_pa trout streams), CEDEN/CDEC/WDL summer stations (294 in the CA boxes), Willamette loggers (788 sites) + airborne TIR, CT DEEP cold-water sites (172) | measured temperatures replace modelled ones | central_vt central_pa or_cascades ne_ct, CA maps | S-M | watertemp-better |
| 16 | **State trout and cold-water designations the v4 pass found.** WGFD Blue and Red Ribbon stream lists (jackson); WDFW trout rules layer (IFC 2025) and WA DNR Forest Practices stream temperature classes (or_cascades, WA side); OPRD State Scenic Waterway courses and adjacent land (or_cascades); Georgia catch-and-release and delayed-harvest rule waters (n_georgia); Delaware designated trout reaches with fly-only sections (7 streams, se_pa); VA DEQ Exceptional State Waters (Tier III, 30 waterways, lexington_va); PA DEP Chapter 93 redesignation of 98 streams to HQ/EV (rulemaking 7-583, central_pa se_pa); NC basin plans' Tr/HQW/ORW reclassifications (w_nc smokies) | designated-water term and labels | jackson or_cascades n_georgia se_pa lexington_va central_pa w_nc smokies | S | salmon-species (local_17ba4524) |
| 17 | **Thermal class and measured temperature, more states.** MassGIS/UMass stream temperature and thermal habitat classes per stream, with 2090 predictions (ne_ct, MA side); CT DEEP summer thermal thresholds of fish-community change (the cut points for ne_ct); Yosemite Hydroclimate Network stream temperature and flow (s_sierra); Upper Deschutes Watershed Council loggers on Whychus Creek (or_cascades); SRBC continuous monitoring at DCNR sites (report 348, central_pa) | thermal term of the fish score | ne_ct s_sierra or_cascades central_pa | S-M | watertemp-better (local_79984549) |
| 18 | **State barrier and crossing inventories.** WDFW Fish Passage Barrier Inventory geodatabase (barrier status per crossing, or_cascades WA side); MassDOT culverts and the UMass/USGS Massachusetts stream crossings (2026-09, ne_ct); NCDOT structure points incl. pipes and culverts (w_nc smokies n_georgia); CDFW fisheries inventory and stream habitat layers (CA maps); Upper Greenbrier culvert removals (lexington_va) | barrier term | or_cascades ne_ct w_nc smokies n_georgia lexington_va, CA maps | S | falls-finder-v2 (local_dc4164e9) |
| 19 | **Access layers not read.** Vermont Fishing Access Areas database (central_vt); Maryland Water Access Guide and water access sites (se_pa); MassGIS fishing and boating access (2025-04, ne_ct); WGFD Walk-In Fishing areas and access layers (jackson); WDFW shore fishing sites (or_cascades); Idaho boat ramps (jackson); PGC parking areas (central_pa se_pa); NYSDEC stocked-trout-stream access verification (central_vt, NY edge) | where fishing is legal, route starts | central_vt se_pa ne_ct jackson or_cascades central_pa | S | access owner |
| 20 | **Lidar stream lines and flow permanence, more states.** PAHD lidar 1:2,400 streams (DCNR, central_pa se_pa); Vermont ephemeral drainage network (MRGP, central_vt); ODF hydrography with seasonal and perennial classes (or_cascades); Oregon DSL wetland-inventory stream lines; Perennial Streams of Idaho (jackson); WVDEP drainage area and harmonic-mean flow per segment (lexington_va) | which creeks are drawn and whether they hold water | central_pa se_pa central_vt or_cascades jackson lexington_va | M | edges-and-floor (local_07c3c7ba) |
| 21 | **More stocking lists and history.** CT DEEP annual stocking reports 2016-2024 (ne_ct); Maryland DNR recently stocked locations (se_pa); Georgia stocking frequencies 2024-2025 (n_georgia); NYSDEC 2024 stocking points (central_vt, NY edge) | stocked score and stocking popups | ne_ct se_pa n_georgia central_vt | S | stocked-score (local_550c1ba1) |
| 22 | **More fish surveys.** Maryland MBSS Round 5 (2021 on, statewide random sites; the raw data's terms are a known limit), TWRA biodiversity field monitoring sites (smokies w_nc), Monongahela NF aquatic inventory 2024 (lexington_va), PFBC per-stream Class A survey reports (central_pa), WY DEQ sampled streams (jackson) | wild-trout evidence in the fish score | se_pa smokies w_nc lexington_va central_pa jackson | M | salmon-species |

Smaller verified bugs, each S: Vermont "No Trout" catchments read as trout water (`troutdata.py:388`, 14
catchments); Kenai's land layer draws Census statistical areas as tribal land (`11c_land.py`); no lake-depth adapter
for Oregon or Alaska (~43 Cascade lakes); `derive.py:55` stops outlines outside the lower 48 (Hawaii cannot be mapped).

The catalog rows the v4 judges kept are open rows in the inventory; 48 were judged of high map value (they change
scores, lines or labels on many streams), and those on map states are folded into rows 16-22. By kind, the most kept
are water quality (220), species (206), hydrography (173), land (159) and groundwater (142). One licence to settle
first: a third-party copy of NYSDEC's categorized trout reaches (DEC's own copy is "terms forbid").

## State by kind: the stop rule

The grid has the best read state of the hand-found products: **R** read in full, **p** partly read or in a patch,
**o** found and not read, **x** a recorded reason only (none published, blocked, terms forbid), **c** catalog rows
only, **-** nothing. **+** means the v4 pass (the third, independent one: its hunters searched every cell the
catalog pass had grown or that was empty) still found products, so the cell is **not done** by the stop rule.
A cell without **+** is done: the last independent pass added nothing.

| state | map | elevation | hydrography | flow | stocking | designation | survey | species | insects | temperature | waterquality | groundwater | springs | lakes | waterfalls | barrier | access | trails | roads | closures | land | parcels | fire | geology | soils | climate | snow | landcover | other |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AL |  | R | R+ | R | p | o | p | p+ | -+ | x | c+ | c+ | x | R+ | o | p | o+ | p+ | o | p | o+ | o | R+ | p+ | o | R | o | R | c+ |
| AK |  | p+ | p+ | R+ | o | p | o+ | p | p | R | p+ | o+ | o | o+ | R | o | R+ | p | o+ | o | R+ | p | o | o+ | o | p | o | o | c+ |
| AZ |  | R | o | o | o | o+ | o | R | R | R | p | o | R | o | p | o | o | p+ | o+ | p+ | o+ | o | R | R+ | o | p | o | R | c+ |
| CA | map | R+ | o+ | R+ | p | p+ | p+ | p | R+ | R+ | p+ | o+ | o+ | p+ | R | p+ | R+ | p | o | R | p+ | p | R+ | R | o+ | o+ | o+ | o+ | c |
| CO |  | R | o+ | o | p | o+ | o | p+ | R | R | p | o | R | o+ | p | o | o+ | p+ | o+ | p | o+ | o | R+ | R | o+ | p | o+ | R | c+ |
| CT | map | R+ | o+ | o | R+ | p+ | R+ | p+ | R | p+ | p+ | o | o | R+ | p+ | o+ | R+ | p+ | o | o+ | p+ | R | o+ | R+ | o | o+ | o | o+ | c+ |
| DE | map | R | R+ | R | o+ | R+ | o | p | p | p | o+ | o+ | o | o+ | o | o | p+ | p+ | o+ | o | o+ | p | o | p+ | o | o+ | o | o+ | c+ |
| GA | map | R | o | o | R+ | p+ | p+ | p+ | R | R | p+ | o+ | o | p+ | p | o | R | o | o | R | p+ | R | o+ | R | o | o | o | o | c+ |
| HI |  | o+ | o+ | o+ | p | o+ | p | p+ | x | c+ | c+ | c+ | c+ | o | o | p+ | o+ | p+ | o+ | p | o+ | o | R | o+ | o+ | o | x | o+ | c+ |
| ID | map | R+ | o+ | p+ | p+ | o+ | p+ | p+ | p | p | o+ | o+ | o | o | o | o | R+ | o+ | o+ | R+ | p+ | R | o | R+ | o+ | o+ | o+ | o+ | c+ |
| KY |  | R+ | R+ | R+ | p | o+ | p | R+ | c | x | c+ | c+ | o+ | R+ | p | p | o+ | p+ | o+ | p | p+ | o | R | p+ | o+ | R | o | R+ | c |
| ME |  | R | R | R | o | o | o+ | R | p | R+ | p | o+ | o | R+ | o | p+ | o+ | o+ | o | R | p+ | o | R | p+ | o | R | o | R+ | c+ |
| MD | map | R+ | R+ | o | p+ | o+ | o+ | p+ | R | p+ | p+ | o+ | o | o+ | o | o | o+ | p+ | o+ | o+ | o+ | o | o | R | o | o | o | o | c+ |
| MA | map | R+ | o+ | o | p+ | p | o | p+ | o | p+ | o | o+ | o | o | o | o+ | p+ | o+ | o | o | p+ | R | o | R+ | o+ | o | o | o+ | c+ |
| MS |  | p+ | R+ | R | o | o | p+ | R | -+ | -+ | c+ | c+ | x | R+ | o | p+ | o+ | o | o+ | p | o+ | o | R | p+ | o+ | R+ | o | R | c+ |
| MT |  | R | R | o+ | p | o+ | o | R | R | R | p | o | R | o | p | o+ | o+ | p | o | p | o+ | o | R+ | R+ | o | p | o | R | c+ |
| NV |  | R | o+ | o+ | p | o+ | o | R+ | R+ | R+ | p+ | o+ | R+ | o+ | o | o+ | o | p+ | o+ | p | o+ | o | R | R | o | p+ | o | R | -+ |
| NH |  | R | R | R+ | p | o | p | R | -+ | c+ | c+ | c+ | -+ | R | o | p+ | o | R+ | o | R | p+ | o | R | p | o | R | o+ | R | -+ |
| NJ | edge | R+ | o+ | o+ | o | o | p+ | p+ | R | p | o+ | o+ | o | o+ | o | o | o+ | p | o | o | o | o | o | R | o+ | o | o | o+ | c+ |
| NM |  | R | o+ | o+ | p | p+ | o | R+ | R | R | p | o+ | R | o | p | o+ | o+ | p | o+ | p | o+ | o | R | p | o | p+ | o | R | c+ |
| NY | edge | R | o+ | o | R | R | o+ | o+ | p+ | R | o+ | o+ | o | R | p | o | R+ | p+ | o+ | o+ | o+ | R | o | p+ | o | o | o | o+ | c+ |
| NC | map | R | o+ | o+ | p | R+ | p+ | p | R | R | p+ | o | o | p+ | p | o+ | R+ | p+ | o | R | p+ | R | o | R+ | o+ | o | o | o+ | c |
| OH |  | R | o | R+ | o | o+ | p+ | R | c | x | c+ | c | o | R+ | o | p | o+ | p+ | o | o | p+ | o | R | p+ | o | R | o | R+ | c+ |
| OR | map | p | R+ | p+ | R | o+ | p | p | R | R+ | o+ | o+ | R+ | o+ | o | p+ | p+ | o+ | o | o+ | p+ | p | o | o | o | o+ | o | o+ | c+ |
| PA | map | R | o+ | p+ | R+ | p+ | p+ | p | R+ | p+ | o+ | o+ | o | R | o | p | p+ | p+ | o | o | p+ | R | o | R+ | o | o | o | o | c+ |
| RI | map | R | o | o | p | o | o | o | o | p | o | o | o | o | o | o | p+ | o | o | o | p | o | o | R | o | o | o | o | -+ |
| SC | map | R+ | o+ | o+ | p | p | p | p | o | R+ | p | o+ | o | o+ | o | o | p | o | o | o | p+ | p | o | R+ | o | o+ | o | o+ | c+ |
| TN | map | R+ | o+ | o+ | p | p+ | p+ | R+ | R | R+ | p+ | o+ | o+ | o+ | o | o | R+ | R+ | o+ | R+ | o | p | o | R | o | o+ | o | o+ | c+ |
| UT |  | R+ | o+ | o+ | p | o+ | o | R | R | R | p+ | o+ | R+ | o+ | p | o+ | o | p+ | o | p | o+ | o | R+ | R+ | o | p+ | o | R | -+ |
| VT | map | R | R+ | R+ | p | R | o+ | p+ | o | p+ | o+ | o+ | o | R+ | p | o+ | p+ | p+ | o+ | R+ | o+ | R | o+ | R | o+ | o+ | o+ | o+ | -+ |
| VA | map | R | o | o | p | p | p | p | o | R | p | o | o | R | p | o | R | p | o | R | p | R | o | p | o | o | o | o | c |
| WA | map | R | R+ | o | p | o | o | p+ | p | p+ | p+ | o | o | o | o | o+ | p+ | p | o+ | o | o+ | p | o+ | o+ | o | o+ | o | o+ | c+ |
| WV | map | R+ | o | o+ | p | o+ | o+ | p+ | o | R+ | p+ | o+ | o | o | o | p+ | o | p+ | o+ | p | p+ | p | o | p+ | o | o | o+ | o+ | c |
| WY | map | R+ | o+ | p | p | p+ | o+ | p+ | R | R | o+ | o | o | R | o | o | R+ | o+ | o+ | R | o+ | R | o | p+ | o | o+ | o | o+ | -+ |

Totals: 501 cells done, 451 cells where the v4 pass still found more (275 on map states, 137 of those in the water
kinds), none empty. By the strict rule the 451 cells need a fourth pass. Of the hunters' 672 new products, 469 are
layers, APIs or data files, 83 reports and 120 web pages; the map-changing ones on the map states are in rows 16-22
above.

## Choices logged (no single-source questions to the user)

- **No angler apps.** Fishbrain is "user skipped" (playbook rule 8: angler apps stopped 2026-12-02).
- **Overpass.** No queries to public Overpass after the overview's rule of 2026-12-10. The wave-2 gate counts
  (OSM `barrier=gate`) were made before the rule; any recount reads Geofabrik extracts locally.
- **Catalog APIs** were read one request at a time per host, at least 1 s apart, results cached. catalog.data.gov
  answered 429 and EDI (PASTA) answered 403: both stopped and logged as blocked; data.gov's federal holdings are
  partly reached through ScienceBase and the agencies' own ArcGIS servers.
- **National products by tile** (US Topo sheets, NHD by HU-8, 3DEP tiles) are not listed per tile: the national row
  stands for them.
- **Parcels** come from the parcel session's county table (236 counties under the 14 maps and Kenai: 139 included,
  97 excluded with reasons). Its 38 "yes" rows are counties already in main's `parcel_sources.csv`.
- **Settled read claims** (`overrides.csv`, 26 rows): the stocking readers in the held per-water patch are
  "in-progress"; Maine's stocking report is blocked (CloudFront refuses scripts); Maryland MBSS raw data is "terms
  forbid"; VCGI's 2023 DEM is a duplicate of 3DEP VT_Statewide_A23; NOAA's 5 m SLR DEM is superseded (coarser than
  the cell limit); LARIAC is partial (the county copy is restricted; LA's 2023 lidar comes through 3DEP); USFS EDW
  recreation sites are read; NAMC is partial (a newer service holds more).
- **v4 judging.** The judges read each catalog row's own metadata; they opened a page only when the metadata was
  missing and the title suggested map value. A verdict covers every row of the state with the same URL and kind.
- **Web search ran out** during the v4 hunt (the allowance is per session). Hunters then worked by opening agency
  pages and catalog search APIs (ArcGIS Hub, Socrata, CKAN). "None found" needs at least two relevant pages opened.
- **Sources that are not agencies.** One row from a GPS app was removed (no angler or trail apps). Two rows seen only
  in a news or blog report say so in `holds`. University, LTER, watershed-council and utility rows are kept as
  research or water-manager sources.
- **The agency-org layer listing stopped early.** Every public item of the 251 ArcGIS Online orgs is listed; the
  expansion of hosted services into their layers stopped at 12,768 of 235,385 services (about 9 hours more, on
  the same hosts as the metadata fetch). The items stand for their layers.
- **Hosts stopped or blocked in v4** (first refusal, 403, CAPTCHA or repeated timeouts; logged, never retried):
  mass.gov, wildlife.nh.gov, des.nh.gov, nh.gov, nrcs.usda.gov, sciencebase.gov (403), azgfd.com,
  dnr.colorado.gov, maine.gov, dec.alaska.gov, tdeconline.tn.gov, data.usgs.gov, apps.fs.usda.gov,
  dem.ri.gov, idahogeology.org, orsanco.org, uknowledge.uky.edu (403), research.idwr.idaho.gov (403),
  nysm.nysed.gov (TLS); WA DNR's Fire, Recreation and Public_Lidar folders need a token; the Delaware, South
  Carolina and Nevada hub search APIs refused (401); Dryad and some state ArcGIS servers timed out.
- **Licences to check before reading:** TN Landforms falls (CC BY-NC-SA), VT DEC biomonitoring (CC BY-NC), World
  Waterfall Database (by consent). These apply the user's academic-use rule; nothing is read past a block.

## Limits of this inventory

- **Catalog rows are judged from metadata, not from the data.** A kept row's dates and contents are the
  publisher's words; nobody has downloaded the data behind it.
- **Listings:** all finished and folded in, except the layer expansion of hosted services (see the choices).
- **No-map states are shallower.** The hand pass covered every kind there in less depth. The catalog pass listed
  them the same way as the map states.
- **Stop rule not met everywhere.** The v4 pass still found products in 451 cells (**+**); every cell was
  searched.

## Files

- `data/agency_inventory.csv`: this inventory (playbook columns; `gap_size` and `owner` on every open row).
- Notes folder `inventory/`: `WORK-STATE.md` (how it was made, step by step), `AGENT-STATUS.md`, `inv/*.md` (each
  agent's sources and top gaps), `tierA_candidates.csv` (every sized finding, 143 rows), `catalog/` (listing scripts,
  spec, prefilter/reduce/chunk/build scripts, raw listings gzipped, `dropped_v4.csv`), `gaps_ranked.csv` (the
  long list), `adv/` (the v4 briefs and scripts).
