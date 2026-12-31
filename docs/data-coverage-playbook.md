# Data coverage playbook: how every source is found, read and checked

How the stream maps get every piece of public data for every state they cross. Use it for today's 34 states and for any
state or map added later. Started 2026-12-03 at the user's word: "record how this is being done as more states could be
added in the future, catalog EVERYTHING you are doing". Keep it current: edit it in the same commit as any change to
how sources are found, read or checked.

Units: the data and code are metric; the maps and every message to the user use feet, miles, square miles, acres and °F.

## 1. Why this exists (the user's words, 2026-12-02/03)

- "i asked for all stocking data to be added": Otter Creek (VT) showed brook trout only. The map read Vermont's 2021
  point layer, not the state's full 2026 stocking list with browns and rainbows.
- "those exist and should be accounted for": each state's per-river stocking reports had never been looked for.
- "everything, and i mean everything": state lidar (VT's own program), streams, insects, waterfalls, every kind of data.
- "why are you leaving out landowner data for certian states?": owner names came from a hand county list of 2026-11-25
  that no map added later extended.
- "you already had many issues with these hand built lists and given that is a known issue why would you not address
  it": fix the class of bug, not the next case.
- "it should be so clear when i say everything, that mean every piece of data for every single state no exceptions
  what so ever".
- "dont ask be about single data source changes now, create a list evaluate what is missing, and we will make one big
  upgrade at onace".

The common cause: each reader took the first product an agency published, coverage came from hand lists, and the
checks compared a map only with the sources it already read. So nothing showed what was absent.

## 2. Rules

1. **"Everything" means every data kind (section 3) for every state and county a map crosses.** Nothing is out of
   scope unless the user says so; the user's exclusions are listed in section 8.
2. **Coverage is derived, never hand-listed.** A map's states and counties come from its outline
   (`scripts/derive.py` `settings()`: `states`, counties as `11c_land.py` names them). Sources apply by state or
   location (`sources.covering()`), never by map name. A curated fact (a waterfall, a closure) is keyed by its location,
   so every map whose outline holds it picks it up. A state the outline reaches only across a boundary water, where
   the map stops at the state line (`clip_state`: New York in Lake Champlain for central_vt, New Jersey in the Delaware
   for se_pa), is an **edge state** (`edge_states` in area.json): its water data counts (stocking, regulations,
   surveys, species, lakes, access, flow, closures on the boundary water), its land data does not.
3. **Inventory before reading.** For each state and kind, list every product the agency publishes before choosing
   what to read: layers, reports, dated schedules, archives, APIs, PDFs, spreadsheets.
4. **Read the newest full product.** An older year, one layer of several, or "designations only" where per-water
   records exist counts as partial.
5. **Recall against every product in the inventory, not only the one read.** A source is "covered" only when its
   inventory row has been checked against the drawn map, with the misses named.
6. **Independent review.** The inventory and its second pass are done by a session that did not write the readers.
7. **One upgrade.** Data-source changes are held, built on one stack, tested together, and go live in one batch after
   the user's single go-ahead on the whole evaluated list. Sessions don't ask the user about single sources; they
   apply section 8's rules and log each choice.
8. **Public pages only.** Never past a CAPTCHA, Cloudflare/Incapsula check, login or bot block: record "blocked" and
   move on. No angler apps (Fishbrain stopped 2026-12-02). Google and Apple Maps only by hand, tagged (2026-11-22).

## 3. The data kinds (every one, for every state)

| # | Kind | What to look for | Read today by |
|---|---|---|---|
| 1 | Elevation and lidar | federal 3DEP (DEM, 1 m, point clouds), NOAA coastal/topobathy, **every state lidar program** (DEMs, point clouds, hydro-flattened, breaklines), newest flights | `lidarstore.py` (3DEP, NOAA only) |
| 2 | Streams and hydrography | NHD HR, NHDPlus V2/HR, WBD, state lidar-derived stream layers, flow-permanence studies, dams, diversions | `02_*`, `03_hydrology.py`, `03b_stitch.py` |
| 3 | Flow | USGS gauges, state gauge networks (CDEC...), flow models (TNC CA), Alaska drainage-plus-gauge fit | `02b_download_flow.py`, `flowlib.py`, `akflow.py` |
| 4a | Stocking | yearly list, **per-water reports with dates, counts, species**, schedules, archives, APIs | `troutdata.py`, `stocked.py` |
| 4b | Wild and designated water, regulations | wild trout classes, catch-and-release, Delayed Harvest, trophy, heritage, special regulations | `troutdata.py` |
| 4c | Fish surveys | agency electrofishing samples, NFHP, EPA NRSA, WQP fish | `troutdata.py` |
| 4d | Species (salmonids only) | GBIF all freshwater fish cut to salmonids, iNaturalist research grade, USGS datasets, museum records, state atlases, AWC (AK), critical habitat | `troutdata.py`, `troutspecies.py` |
| 5 | Insects and hatches | state benthic macroinvertebrate monitoring, EPA NRSA/WSA, MAPIT, regional compilations (Chesapeake Bay Program), hatch charts | `benthic.py` (MAPIT, WQP, PA DEP, VT DEC, Chesapeake Bay Program, CEDEN), `troutcal.py` (charts), trout calendar (`11b_calendar.py`) |
| 6 | Water temperature, quality, springs | USGS continuous, NS204 compilation, state and federal logger networks, WQP, PRISM/CHELSA air, groundwater, springs | `watertemp.py` |
| 7 | Lakes | depth maps, lake surveys, lake fish surveys, NLA, NOAA charts | `lakedata.py`, `lakesources.py`, `05d_lakes.py` |
| 8 | Waterfalls, swimming holes, barriers | GNIS, Wikidata, Overture, OSM, park and geological survey inventories, gazetteers, fish barrier and culvert layers (SARP/NABI, USFS AOP, state passage inventories, DOT culverts) | `02f_known_falls.py` (`agencyfalls.py`), `11g_barriers.py` (`barriers.py`), `05f_falls.py` |
| 9 | Access, trails, roads, closures | OSM, NDT, USFS (incl. MVUM), parks, fishing access and easements, state trails, parking, every 511/DOT and park/forest closure feed | `02d_trails.py`, `02e_access.py`, `07_road_closures.py` |
| 10 | Land and owners | PAD-US, state protected areas, land managers' pages, **owner-name parcel layers for every county**, county record links | `11c_land.py`, `11d_parcels.py`, `parcel_sources.csv`, `county_viewers.csv` |
| 11 | Fire, geology, soils, climate, snow, land cover | WFIGS/state perimeters, BAER, debris flow, SGMC (lower 48) with the finer state maps that pass the test under "Geology", state geology (AK), soils, snow, NLCD | `11_context.py`, `11f_bedrock.py` (`bedrock.py`, `geomaps.py`) |
| 12 | Everything else on the maps | cell coverage (FCC), base maps, place names, towns, ZIP codes | `11e_coverage.py`, `06_map.py` |

A new kind the user names goes into this table first, then into the inventory for every state.

The inventory and the coverage matrix use one `kind` word per row, finer than the groups above, so that a group read in
one kind can't hide a gap in another (a read stocking list doesn't cover the unread survey layer beside it):
1 elevation · 2 hydrography · 3 flow · 4a stocking · 4b designation · 4c survey · 4d species · 5 insects ·
6 temperature, waterquality, groundwater, springs · 7 lakes · 8 waterfalls, barrier · 9 access, trails, roads,
closures · 10 land, parcels · 11 fire, geology, soils, climate, snow, landcover, hazard (flood, debris flow, karst, dam layers), habitat (habitat, metrics and station-only surveys) · 12 other.
Fish kinds cover every species (section 8): a row says in `holds` whether it holds all species, salmonids only or
non-salmonids only.

## 4. Where to search, per state (the checklist)

For every state and every kind, search all of these, then do a second, adversarial pass that looks only for what the
first pass missed:

1. The agency's own site (fish and wildlife, environment/water quality, natural resources, geological survey, DOT,
   parks, forestry, GIS office), including its data, reports and publications pages.
2. The agency's ArcGIS Online org and Hub site, and its ArcGIS REST services directory (MapServer/FeatureServer lists).
3. The state open-data portal (Socrata `data.<state>.gov`, CKAN) and the state GIS clearinghouse (VCGI, PASDA, NC
   OneMap, CT ECO, MassGIS, NYS GIS, VGIN, MD iMAP, NJGIN, DOGAMI, WA DNR portal, IDL, WyGISC, AK DGGS, and the like).
4. University and research archives: EDI, ScienceBase, Dryad, Zenodo, Figshare, university library repositories.
5. Federal products covering the state: USGS, USFS, NPS, BLM, USFWS, NOAA, EPA, NRCS, BIA and tribal agencies.
6. The agency's document library for PDFs and spreadsheets (annual stocking reports, survey reports, schedules).
7. Every service in the agency's ArcGIS REST folders (list the folders, not only the services a search finds) and an
   ArcGIS Online item search by the agency's org id: most unread layers of 2026-12-03 were one folder over from a read one.
8. A date on every row: the newest data in it (a max of its date field) or the layer's edit date, so "newest" is checked,
   not assumed.
9. For the kinds the Water Quality Portal also carries (insects, fish, water quality): the agency's own service or
   archive as well. The Portal's copy can be old or partial: PA DEP's insect samples there reach 122 central_pa sites
   against 5,060 in DEP's own service; CEDEN's copy stops in 2019; VA DEQ and WV DEP send none (the Chesapeake Bay
   Program's DataHub holds them). Read both; benthic.py joins the copies of one sample.

Research runs write each row as it is found, and on any stop a "WHERE I AM" note (done, half done, next URLs in order),
so a run cut short (credits ran out on 2026-12-03) resumes where it stopped.

Each product found becomes one row in `data/agency_inventory.csv`:

| column | meaning |
|---|---|
| id | the row's stable name (`<state>-<8 hex>`, a hash of state, county, kind, url, product; never changed once written): what status hand-backs refer to |
| state | two letters; US for a federal or national product |
| county | for a county-level product (parcels): the county as 11c_land.py names it; else empty |
| agency | the publisher |
| kind | one of section 3's kind words |
| group | section 3's number (1 … 12) |
| product | the agency's name for it |
| url | the page or service |
| format | FeatureServer, MapServer, ImageServer, COG, LAZ, API, CSV, XLSX, PDF, HTML table, HTML form, app-only, request-only |
| holds | dates, counts, species (all / salmonids only / non-salmonids only), geometry, years covered, licence |
| covers | for a US or multi-state row: "all", state codes, or map names; empty = the row's own state, whole |
| automatable | yes, partial (parsing, name matching), no (request, login, app-only), blocked |
| read_by_pipeline | yes (the newest full product, and a score, a card or a check uses it), partial (older, a subset, a fallback), no, in-progress (read and only kept, or in a patch) |
| status | read; open (not read: a gap); needs_user; catalogued (a state or area no map covers yet, or shown to have nothing on any map); duplicate or superseded, with evidence; none found (looked for in the places the row names: a record of a search, which can't say that nobody publishes it). The section "No skips" below is the rule; "none published", "terms forbid", "blocked" and "user skipped" are the old words and settle nothing on a row a map covers |
| evidence | duplicate / superseded: what was compared, and the numbers (counts, miles, areas, dates); needs_user: the exact URL, what to fill in or click, what to ask for, the inbox folder, what it adds; read: the reader |
| gap_size | what reading it would change: miles, reaches, sites, waters, maps |
| maps | the maps it has something on, as our readers or the server count it ("(its box)": counted in the box round the map only); "none" with the reason; "not counted (its state or area reaches ...)" where nobody has looked; "(as ID)" on a copy |
| effort | S (one service or file with coordinates), M (joins, parsing, name matching), L (PDFs, requests, new processing) |
| owner | the session that owns the row's kind (`OWNER_OF` in `coverage_matrix.py`); it hands back statuses, never edits the CSV |
| checked | what was verified and how; for read_by_pipeline yes/partial the script:line that reads it |

The human-readable summary is `docs/agency-data-inventory.md`.

## 5. Checks that stop gaps from coming back

- **Coverage matrix** (`audit/scripts/coverage_matrix.py`, in `run_all.sh`): every map (AREAS and NEW_AREAS) ×
  every state it crosses (and every county, for parcels) × every kind word. A cell fails when any product covering it
  is not read in full and is not settled by an allowed status (needs_user with its request on the row; duplicate or
  superseded with evidence), or when no product covers it at all; so one read product can't hide an unread newer or
  fuller one beside it (parcels keep parcelsrc's "download only"). Edge states gate only for the water kinds.
  **Every row a map covers is also judged on its own** and counted per owner (read, stored, needs_user, reasoned, in a patch,
  open, not allowed, no evidence, no request): any row not read or settled fails. "stored" is read and kept but used by no
  score, card or check: not done, counted apart, and no reason to stop a build. Tables: `coverage_matrix.csv` (one
  row per cell), `coverage_rows.csv` (the failing rows, with owner and maps) and `coverage_matrix.md` (the grid, the
  open rows per owner, the failing cells). `COVERAGE_GATE=report` prints the same tables without failing the run (for
  runs before the one upgrade lands).
- **Status hand-backs** (`audit/scripts/inventory_merge.py`): owners never edit `data/agency_inventory.csv`. Each hands
  back `id,status,read_by_pipeline,kind,evidence,by` CSVs; the merge applies only the allowed statuses, rejects the rest
  with the reason (rejects go back to the owner), moves a row's owner with its kind, and `--sweep` makes every open row
  no map covers `catalogued` (and re-opens a catalogued row a map now covers: run it whenever the maps change).
- **What a row says is held against our own files (2026-12-29)** (`audit/scripts/inventory_claims.py`, in `run_all.sh`).
  An outside audit found 230 wrong claims in samples of the list; each was one of a kind that can be looked for in every
  row: "no map" beside a count on a map, "read" for what only lies in the store, a source with nothing on any map, a
  false 0, a pointer to a row's place in the list or to another copy, two rows for one address, "waiting for the user"
  when only our own network was down, another state's code. The proof is what we have: the row's words, the readers'
  records, the code that names the address, the maps' outlines. It fails on any row it can prove wrong; `--list DIR`
  writes them, `--fix` puts them right and keeps the old words. After new reading, in this order: `inventory_settle.py`,
  `inventory_merge.py`, `inventory_places.py` (which map has how much of each row: `audit/inventory/places.csv`),
  `inventory_claims.py --fix`. A reader that only stores is on its `KEEPERS` list; `tests/test_inventory_claims.py` fails
  the day a scoring, drawing or checking step opens what it keeps. The 230 one by one: `audit/inventory/claims_20261229.csv`.
- **A name is not a place:** a report's water is placed in the town or county the report gives and, where the state maps
  its sections, on the section; two creeks of one name there are not told apart, so neither gets the record, and the
  log and `stocking_recall.py` name it (`troutdata._dated`, `_section_of`, `_one_creek`; `tests/test_dated_same_name.py`).
- **No stocking list is only kept (2026-12-29).** A list a reader saves (`stock_events`, `stock_plans`) needs a line in
  `stocklists.RULES`: the reader of its waters, or the reason it names none; `troutdata._settle` then shows, places or explains every
  water (name in its county or town; the state's designated part, else "somewhere on this creek"; a year, never a made-up date). A
  town's own stocking goes in `data/seed/<state>/town_stocking.csv`. A code or class the state has not explained is printed, never
  taken as stocked (Virginia's "WT" is wild trout, not a frequency), and a layer that names no year is no word on this year.
  `tests/test_stock_lists_placed.py` fails on a list with no rule.
- **A stocking counts where its line lies (2026-12-29).** `stocked.marked` is the one test for the card's year, the species and the
  stocked score. A reader hands `_ev` and `_stocked` the line or section, and `somewhere=True` where it only knows the creek. Two
  creeks of one name in a county: the one by a known site, else neither. `stock_where` tells "here", "part" and "creek" apart,
  `stock_until` the last year of a water no newer list has. `stockcheck.py` counts listed waters and miles by state on every build
  and the publish gate refuses a map out of range (`tests/test_stocking_extent.py`).
- **Recall checks per product:** `stocking_recall.py` holds each map to every stocking list and per-water report;
  `completeness.sh` to falls, swimming holes, lakes and streams references. Each new kind gets its recall check.
- **New-area test:** a made-up area crossing several states must get every kind of source from its config entry
  alone. Any hand edit it needs is a failure.
- **No map names outside `config.py`:** a grep check over `scripts/` and data files keyed by map.

**Answers that leave things out without saying so (2026-12-24).** An ArcGIS ImageServer opens at most `maxMosaicImageCount`
rasters a request (20 on most). `getSamples` returns no row for a point on any other raster, and no error: Connecticut's imagery
gave 42 of 400 points where 359 have a value. Compare the number of answers with the number of points, ask again for the
rest, and where more rasters than the limit lie over the same ground (yearly maps) ask raster group by raster group. An
`exportImage` has the same limit: lock the raster or keep the box small. `stored.sample_image()` does this; use it.

## 6. Adding a state or a map (checklist)

1. Add the outline and config entry (`config.py` `NEW_AREAS`; boxes from `box_layout.py`). Add no `sources=` tuple:
   sources come from the outline's states.
2. Run the inventory (section 4) for any state not yet in `data/agency_inventory.csv`, both passes.
3. Write or extend readers for every open row the map crosses. Each reader is keyed by state or location.
4. Owner-name parcel layers and county record links for every new county, under the user's parcel rule (section 8).
5. Build in a scratch clone; run `run_all.sh` with the coverage matrix and recall checks; hand in with prehandoff.
6. The overview reviews the gate rows, promotes, publishes, checks the map at phone size, and updates the tracker.

## 7. How the work is organized now (2026-12-03)

| Role | Session | Scope |
|---|---|---|
| Overview | local_e3cdfffb | installs, builds, gates, publishes; keeps this playbook, the tracker and the one-upgrade list |
| Independent inventory + coverage matrix | local_7e054c05 (max effort) | sections 3-5 for 34 states: AL, AK, AZ, CA, CO, CT, DE, GA, HI, ID, KY, ME, MD, MA, MS, MT, NV, NH, NJ, NM, NY, NC, OH, OR, PA, RI, SC, TN, UT, VT, VA, WA, WV, WY |
| Stocking, missing states, wild/designated | local_17ba4524 | stocking v4, spread v4, stocking-not-wild, per-water stocking, WV/NJ/MD/MA/RI/SC sources, derived `sources=` |
| Species sources | local_88f34843 | GBIF salmonids, USGS sets, VAFWIS, UW Wyoming, CDFW lakes, NFHP, WQP, EDI |
| Owner names | local_5625d74f | parcel layers and county links for every county |
| Lidar | local_adabe3da | state lidar programs, newest-survey ranking, point-count check |
| Hand-list removal | local_c8779bfa | every hand list in code and data; the new-area test |
| Alaska | this Mac (branch `alaska-kenai`); the laptop builds frozen branches only | glacier flows, Alaska water temperature, Dolly Varden, lidar |

Open requests and the proof that closes each: the private tracker page
https://claude.ai/artifact/PZVQMWYPYHfrgHwLqEzYyk, updated at every status report.

## 8. The user's standing content rules

- Fish species: **the maps show salmonids only**: trout, char (incl. Dolly Varden, Arctic char), salmon, grayling,
  whitefish, cisco ("i want all all salmonids and char"; "only add the fish I have mentioned", 2026-12-03). **But collect
  and keep every fish species** in the stored data ("i only want these and char in my map but still collect data on
  all fish if we want to change in the future", 2026-12-03). Readers download and store all species. The cut to
  salmonids happens only where the map, popups, filters and scores read the data, through one constant (the shown
  species list), so widening it later needs no new download or reader.
- **Brook trout are a char, and must never get lost because of it** ("brook trout are technically a char but dont
  forget abou them", 2026-12-03). Records are matched by species (Salvelinus fontinalis), never by genus alone: a
  Salvelinus record without a species is "char", never brook trout, and a brook trout record is always brook trout.
  The other chars are kept by species too: lake trout, bull trout, Dolly Varden, Arctic char. Brook trout keep their
  own filter button, their EBTJV patches, the wild brook trout sizing (`brook_size`) and their popup name, even though
  `troutspecies.py` groups them under Char. Hybrids are kept as such: tiger trout (brown × brook) and splake
  (brook × lake). Every reader's hand-in shows brook trout miles per map before and after.
- **An area where a fish is expected is no record of it, and no designation (2026-12-29).** EBTJV's brook trout patches
  (`brookpatches.py`) are catchments with a survey and those upstream of one, which take its answer over; Vermont's
  layer gives most catchments a year that is their downstream neighbour's (`catch_cnt` above 1). The cards say what it
  is, how old its data are and "no brook trout record from this creek" where we hold none. A new edition is measured against our own
  surveys, those made after its data apart, before the score reads it (`scoring.BROOK_PATCHES`).
- **No coordinates is no reason to drop a record (2026-12-29).** Look for the other way its source says the place: an
  NHDPlus line's number (`nhdline.py`), a site's number in a second table, the Northwest's stream number (LLID), a
  water's name with its state and county (`surveyfiles.unplaced`, `troutdata._place_by_name`). A record placed by a line counts for that
  line; one placed by a name is presence only. A reader that leaves rows out for want of a place prints how many
  (`surveyfiles._rows`): 1,090 southern Appalachian brook trout samples and all but 8 rows of EPA's 2018-19 rivers survey
  were lost without a word.
- **What a source is decides where it goes (2026-12-29):** a rating of long ago or a map of possible spawning streams is
  words on the card with its year (`troutdata._class_waters`; `data/stream_ratings.csv` for ratings out of documents); an angler's
  catch known by water and town is a sighting on the creek's stretch in that town (`troutdata._catch_place`), never on
  another creek of the name. Read no angler's name, even where the page prints it.
- **A service's lines and its yearly values can be two tables (2026-12-29).** StreamNet's trend lines came in with no year; the
  205,162 yearly counts stand in table 5 of the same service, joined by `TrendID`. Read every table a service lists, not its
  map layers alone; a species with no year beside a source that has years is the sign.
- **A survey of a lake is not one of its creek, and a stocked fish is no wild one (2026-12-29).** Say in a survey file's entry when its
  sites are lakes (`all_lake`), and keep the source's own words for a fish's origin ("Brown Trout, Stocked"): the readers do the
  rest. A layer with a reader of its own in `troutdata.py` never gets an entry in `survey_sources.json` besides
  (`tests/test_lake_surveys.py`): CDFW's high-lakes layer had both, and the second put the lakes' "no trout" on creeks.
- **Coordinates to two decimals: cut off or rounded? Measure it (2026-12-29).** A place printed as 40.51, -77.30 is either rounded
  (the water around the point) or cut off (the square north-west of it): half a mile's difference, and another creek. MARIS and
  USGS's NAS cut off. `audit/scripts/gbif_cutoff.py` tells: a dataset's survey squares hold a creek most often where the record
  really was. Run it when a new dataset on that grid comes in, and add it to `gbiffish.CUT_OFF` only on its own numbers.
- **USGS's Nonindigenous Aquatic Species (NAS) records: GBIF has every one, NAS's own service has the creek's name and the fish's
  status (2026-12-29).** Nearly five in six of its trout are MARIS's surveys, cut off at 0.01 degree with no creek named: no better there than in
  GBIF's copy. `scripts/nasfish.py` reads the others, and only those USGS calls "Accurate": of 243 such trout on five maps
  GBIF has all 243 and gives none more than 600 ft of doubt (the ones it marks as good to 1 to 3 mi only are not among them). Its "stocked" is
  a word on how the fish came to the state, so most brown trout there are stocked fish; a book's or atlas's year is the book's.
- **A source without years is no survey of a year (2026-12-29).** Pennsylvania's fish occurrence database (1975-95 as a whole) and
  such go on the species line with their span in the name, never into the 10-year window. A shapefile with no datum: try NAD27 and NAD83
  and keep the one whose sites lie nearer the drawn creeks (NAD27: half of them within 50 ft).
- **A data set of GBIF's can be a state's own survey list (2026-12-29).** Fishes of Vermont is: exact places, the brook in `locality`. Say so in
  `data/survey_record_is.csv` ("gbif:" and the data set's name) and its trout are finds as any agency's; museums' and sightings are not.
- **Surveys in documents go into one table (2026-12-29):** `data/fish_surveys_documents.csv`, one row a species, place and
  year, read by every map (`scripts/fishdocs.py` holds the columns' meaning and refuses a bad row;
  `troutdata._documents` makes the records). A place is given only where the document's own words fix it, and
  `how_placed` says how; the rest keep the document's words in `landmarks` and are listed as unplaced. No people's
  names. Rows that come out of saved files are written by `tools/fish_documents.py` (it reads Access files with
  `tools/accessdb.py`); a source whose terms ask for permission first is held there (`HELD`) until its owners say yes.
  Files of rows somebody placed by hand join with `tools/fish_documents.py --placed FILE ...` (California's 2,197 rows from
  the dams' licence filings; run again, it replaces the rows of the documents the file names, and prints the rows before and after; `sure` = likely is said in `how_placed`).
  One id is one document (one link): a row of the inventory that covers a whole filing gets each document's own after a slash
  (`fishdocs.document_ids`), and a table where an id stands for two is refused (23 documents had shared the id "new": joining one of
  them again would have deleted the others' rows). Name all the files that share a source in one command: a survey two files hold is kept once.
  So is one survey told by two documents (the same creek, year, species, gear and agency within 0.3 mi, no count or the same one:
  `fishdocs.told_once`). An account of a creek, or a survey whose year nobody gives, is a list, not a survey (`fishdocs.is_list`).
- **A name is a creek only in its own county (2026-12-29).** A row with no coordinates is looked up by its water's name inside its own
  county, else its own state's part of the map, never beyond (`troutdata._place_by_name`); so write the county whenever the document
  gives it. Without one, a name the document itself uses in several counties is not placed. "Unnamed tributary of Lost Bottom Creek" is a
  record of the tributary, never of Lost Bottom Creek (`waternames.side_stream`).
- **A survey that names its creek and not its place is that creek's (2026-12-30).** Where the creek is at most 3.1 mi from end to end it is
  a find like any other; on a longer one it is on every reach's card with its year and "place on this creek not given", and in no score
  (`troutdata.ON_CREEK`, `_on_creeks`). It takes only the room the surveys made here leave (`finds.told`). The creek is known by the
  state's own stream number (Idaho's LLID), by its county, or by a name that is one stream's in the state (the federal register).
- **A reader that finds no rows in a file says so (2026-12-30).** Virginia's 2023 warmwater summary is a scan with no text: its empty list was
  kept for good and nobody knew. A scan is read by eye into `data/seed/<state>/`, checked against a total the scan prints.
- **A park's own fish list is a check, not a survey (2026-12-30).** `audit/scripts/park_fish.py` (in `run_all.sh`) holds each national park's list
  (NPSpecies) against the maps' records inside it: a kind the list lacks may be a wrong name or place, one we have no record of is a gap.
- **A record speaks for its own water only (2026-12-29).** A find goes 3.1 mi along its creek, but stops at a survey of the same year or
  later that found none (`finds.py`: Rock Run, Pennsylvania, has brook trout above a mine's drainage and no fish below it); DNA beside
  nets that caught nothing, and a catch known by its town alone, are told on the card and never scored. When a reader brings a new kind of
  record, decide which of these it is before it counts.
- **Say what a new source's records are (2026-12-29).** A source whose samples did not take every fish gets a row in
  `data/survey_record_is.csv` (key, is, who, how, why): "find" where its people caught, counted or saw the fish there that year, "catch"
  for anglers' creels, "no" with the reason for a map, a list, a goal or fish passing a dam. Without a row its trout are stored and read by
  no card, and the test fails (`tests/test_finds_kept.py`). After a build read `context/trout_finds_left.csv`: every stored find of trout
  on a drawn creek that no card names, with its reason. Check that a new source's points lie on creeks of the names it gives (Georgia
  DNR's samples all lay where the forms were filled in: `no_place`). Never give a watershed's name (HUC12) as a source's `water_field`.
- **A document's survey with no trout is shown, not scored (2026-12-29).** "any trout: no" by a method that took every fish stands on
  the card with its year and in `trout_none`; `trout_absent`, which the score reads, stays the survey programs' own until the user
  decides. "No young trout" says nothing about trout.
- **Say what a count counts (2026-12-29).** An estimate of the trout over 6 in is no count of all trout, and a snorkel count in one
  pool is no estimate of a creek. The card says it after the species ("trout over 6 in only"), and where one place and year has
  several methods the best speaks (`fishdocs.rank`: multi-pass estimate, one pass, snorkel, fish seen) and the others are only named.
  Keep a trout's name out of such words unless the survey found it: the species filter reads the card's words.
- **Read a source's own status column before its lines (2026-12-29).** A layer of populations can hold those that are
  gone (the Yellowstone cutthroat assessment's "No Longer Present"): they are left out, never drawn as current. Editors'
  and surveyors' names in its columns are never read.
- **What a DNA test says (2026-12-29).** A water sample is tested for one species at a time. Its DNA found is a record of
  the species. Not found speaks for that one species at that place, never for trout: it is kept apart
  (`troutdata.dna_none()`, `context/dna_not_found.gpkg`) and shows on the card with its year ("DNA test for brook trout:
  not found, 2020"). It never counts as "no trout found", is no point on the map, and no score reads it. The same goes
  for any survey that looked for one species only. The eDNAtlas (USFS) is read from every species' own location layers
  (`troutdata.edna_layers`: the NHDPlusV2 layer and the NHDPlusHR one, the species taken from the service's own layer
  list), one sample once although both services hold it.
  DNA drifts down from the creeks above, so a find raises a score only in a stream of 20 sq mi or less, tested there
  (`finds.adrift`, with the nets it was measured against); in a bigger one it is a line on the card.
- **A few brook trout make no brook trout creek (2026-12-29).** Write every trout's number, not the brook trout's alone: a survey
  with counts sizes its creek for brook trout only where they are half of the wild trout or more (`troutdata.BROOK_SHARE`, read
  from the card's line by `brook_share`).
- **A state's class is for the creek it names (2026-12-29).** A designation or water class counts on a reach of that creek (its
  name, or its line along the reach), not on a side creek or a river its line only touches, however short the reach at the
  mouth is cut (`classscope.py`, `scraps`). Where the list
  speaks for side creeks, say so in `data/class_scope.csv` with the rule's own words, where they stand and the day they were
  read; words on one water go to `_waters(text=)`. A new list has no row: the log says so (`classscope.unsaid`), so read its rule.
  A schedule of the creeks with another class (North Carolina's) goes to `_listed`; a class that says "no trout" is not
  overruled by another creek's.
- Owner names: official layers whose terms allow reuse, or that publish owner names openly with no reuse terms stated.
  Never a layer whose terms restrict or forbid it (Cobb, Fulton, Bedford, Berks, Lancaster counties, Philadelphia's
  licence), never a data broker. Private individuals' contact only through links to county records.
- Delaware's tentative stocking schedule PDF: skipped ("Skip Delaware", 2026-12-03). Delaware's other data is in scope.
- Fishbrain and angler apps: stopped ("stop pulling fishbrain for now and focus on real studies and observations").
- Google and Apple Maps places: allowed by hand, tagged with their source; no sweeps.
- Every source and its licence goes on the credits page (`credits.py`).

## 9. The one-upgrade process

1. The inventory and coverage matrix are complete for every state, with a gap size and owner on every open row.
2. The overview turns them into one evaluated list for the user: what each gap changes on the maps, effort, and
   which patches are built.
3. The user gives one go-ahead on the whole list.
4. All data patches are stacked and rebased together. Base first: hand-list removal and derived sources, then the
   readers. One prehandoff runs on every map.
5. One batch: rebuild from the earliest step any patch needs, on every map. Gate rows get a reason for every judged
   move. Then promote, publish, check at phone size, and update the tracker and this playbook.

## 10. How a change goes live (the overview's routine)

1. A session hands in a patch with its md5, commit message and prehandoff. The overview checks the md5 and runs
   `git apply --check` on main.
2. Install on main with the session's message: `git apply`, then commit ending with the Co-Authored-By line.
3. Rebuild in a scratch clone (`scripts/baseline.sh clone`). Sync scripts from main (`git archive main scripts`) and
   gitlink before the batch, then run `tools/overview/batch.sh <from-step> maps`.
4. Read every gate row. FAIL stops the batch; JUDGE needs a written reason for each move.
5. Then:
   - `run_promote.sh check` and `promote --label`;
   - `tools/overview/publish_when_free.sh` (never around the publish guard or the B9 gate);
   - `baseline.sh make pub_<site>`;
   - check the live site from `publish/streams-site/docs` and on a phone-size screen;
   - back up to the external drive.
6. Report to the user in PT with imperial units, and update the tracker.

## 11. Operating rules (the user, 2026-12-03)

"write a rule so none of these fuck ups happen again, dont forget about stuff on the laptop dont forget about other
things, the other laptop is your slave it should be making no decsions of its own you tell it what to do and it does
it, no more questions coming up over therer they will all run through you".

1. Check before stating: every status comes from the files, logs, branches or live site at that moment.
2. One tracker holds every request and every piece of work in progress, the laptop's included; an item closes only
   with its proof on the live maps.
3. Before every status report, sweep:
   - the batch logs and build slots;
   - the laptop's inbox, branches and last message;
   - every linked session;
   - the tracker.
4. The laptop decides nothing: it builds exactly what the overview sends (`tools/worker/README.md`, "The worker
   decides nothing") and sends every question, failure or choice to the overview.
5. "Everything" means every data kind for every state and county; coverage is derived, never hand-listed.
6. When a kind of bug repeats, remove the pattern everywhere and add a check that fails on it.
7. All heavy builds run on the laptop (the user, 2026-12-10): any build that starts before 06_map, any lidar step, any
   multi-map test or prehandoff build, the data upgrade's full rebuild, and Alaska. Sessions push a frozen
   `worker-build-<sha>` branch and ask the overview, which orders the laptop one build at a time. The Mac keeps code,
   checks, 06_map/06p-only rebuilds and publishes.
8. No bulk queries to shared public services (2026-12-10: the public Overpass servers banned or refused this network
   after research agents ran large OSM queries on top of the builds' own). Research and counting read local extracts
   (Geofabrik .osm.pbf) or downloaded files; builds read OSM from local extracts. A refusal is never retried or routed
   around: use the saved copy and report it.

## Geology: which map of a state is read (2026-12-29)

SGMC (the state maps joined, 1:50,000 to 1:1,000,000) is read everywhere. A finer or newer map of a state goes over it
(`scripts/geomaps.py`, one entry in `LAYERS`) when the creeks say it is better, not because its scale is finer:

1. Look first whether SGMC already carries the same map (its REF_ID and the map's own year and scale). Vermont's,
   Pennsylvania's, Tennessee's, Wyoming's, Georgia's and the Carolinas' statewide maps are SGMC's own source: nothing to gain.
2. Run `11f_bedrock.py` with and without the map, then `audit/scripts/limestone_check.py <map> --against <the output
   without it>`: the limestone share of each watershed against measured alkalinity, creeks left out in turn. It goes in
   when the miss falls and the range of the difference stays under 0. For a new state, first add its stations to
   `data/alkalinity_stations.csv.gz` (Water Quality Portal: alkalinity, all years).
3. Then the water temperature: the limestone credit's own leave-one-out numbers in `water_temp_fit.json` may not get worse.

A map that says where the state's limestone is (classes, or units with a rock name) is enough: SGMC keeps the units' names.
Water that comes in from outside a map brings the rock of the watershed units above it (WBDHU12 in the NHD files), and a
share is written only where the rock of 80 % of the watershed is known: an empty share means unknown, never "no limestone".

## Waterfalls and swimming holes with a rule (2026-12-29)

A place that is private, closed or no place to swim says so first on its card (`scripts/placerules.py`, read by
`06_map.py`). For a new state or map:

- a guide or agency with a field for the owner, for closing or for swimming is read by that field, not only for its
  points; what it says goes into `data/falls_rules.csv` (or a file of its own, `data/falls_rules_<source>.csv`), a row a
  place, with its page and the day it was read. A city or park that bans swimming in all its water is one outline in
  `data/falls_rules_areas.geojson`.
- a place closed for a time gets `since` and a short `ask_days`; only the managing agency's own page or data puts it in.
  `audit/scripts/falls_rules.py` (part of `run_all.sh`) lists what is due; `--ask` asks the Forest Service's list.
- the words of the notes are read by `from_note()`. Every word it learns gets a line in `tests/test_place_rules.py`, with
  the sentence that must not set it off.
- check a new source's "private" against PAD-US's public land before it goes in: that found a neighbour's note on four
  Georgia falls and a 2006 survey's "possibly private" on National Park Service land.

## What a fall's source says, and what it doesn't (2026-12-30)

`scripts/fallnotes.py`, read by `06_map.py`, says what a source's figure or name is worth. For a new list of falls:

- is its "height" a height? Compare it with lidar's drop at the same falls: `audit/scripts/falls_rules.py` prints it for
  every list and marks one that most likely wrote lengths. Read the survey's remarks, then put it into
  `agencyfalls.LENGTHS`: the Forest Service's survey after Helene wrote how far a stretch of cascades runs (1,640 ft).
- is its "name" a name? A survey's code ("MF44.9a", "Reach RM 1.24") or remark ("Excessive Gradient") goes into the small
  print, and the fall is "Falls, unnamed" (a riffle or a steep stretch that stops fish: "Barrier to fish, unnamed"). A new kind of code gets a line in `tests/test_fall_notes.py`, with a real name
  that looks like it and must stay.
- does it say how exact its points are? An approximate place says so on its card.
- a guide's field that is no rule (the swimming skill it asks for) goes into the `also` column of its `falls_rules_*.csv`.

## Access sites, trailheads and parking: what their agencies say of them (2026-12-30)

A state's layer of ramps or parking lots is read for more than its points. `scripts/accesswords.py` holds one entry a
layer (`layer(source, states, url, name fields, function, fields)`); `11c_land.py` runs them at every build and
`scripts/accesssites.py` puts their words on the cards. For a new source:

- read the whole field list and the domains, not a sample: is there a status, a reason, a season, hours, a fee, a permit,
  an owner? Codes come as codes ("CT", 6): the domain in the layer's own description gives their words.
- is every point of the list a place built for the public? A plan of future sites (`drop`) and a list whose points are
  only stretches of a stocked creek (`made`) stood on the maps as walk-in access.
- does the agency have a page of closures, alerts or news beside the layer? It outranks the layer: a table goes into
  `PAGES`, a few sentences go into `data/access_rules.csv`, a row a place, with the page and the day it was read. A
  creek's own rule (a landowner permit, a posted stretch) goes there too, with the creek's name.
- whose is the site? An agency's own name goes into `WHO` (and `OWN` where every site on the list is its own), so that its
  card says so where the ground around is private. A private person's name is never written: `body()` keeps the names of
  public bodies, companies and trusts only.
- nobody said anything of a place: nothing is written. "No closure" is no answer.
- `audit/scripts/access_says.py` (part of `run_all.sh`) checks the built maps and lists the rows due to be read again.

## Sources only a person can open (the user, 2026-12-10)

A source behind a CAPTCHA, a sign-up, a request form, an emailed data request, a key or a paid
order is never skipped. Record it with status `needs_user`, plus: the exact URL, what to fill in
or click, what to ask for (layer, years, area), where the file should be put when it arrives
(`/Users/mac/fishing-inbox/user-fetched/<state>/<source>/`), and what it would add to the maps.
The overview lists every `needs_user` row on the tracker for the user to work through.
Never solve a CAPTCHA, sign up, or send a request yourself.

## No skips (the user, 2026-12-10: "everything means EVERY FUCKING THING, EVERY SOURCE EVERYTHING")

"No map value" is never a reason. Every source is read and stored along the reaches and lakes;
the map shows only what has a use, the rest is kept for later (as with all fish species).
Allowed statuses: read; needs_user (CAPTCHA, form, request, key, order); catalogued (state or area
no map covers yet, read when one does; or shown to have nothing on any map); none found (a search); duplicate or superseded ONLY with evidence on the row
(what was compared, and the numbers). PDF-only is read (tables extracted). The inventory merge
rejects any other status.

## robots.txt (2026-12-15)

The user: "dont worry about the robots.txt". A general robots.txt Disallow doesn't stop a read. Still never done:
reading with Claude's agents a host that refuses them by name (www.sciencebase.gov and others: `User-agent:
Claude-User` / `ClaudeBot` / `Claude-Web` / `anthropic-ai` with `Disallow: /`), writing a script to get around such a
refusal, or getting past a ban, a sign-in or a CAPTCHA. Those sources are needs_user, with the URL.
   OSM in the pipeline: every step's Overpass query is answered by `osmlocal.query(q)` from Geofabrik's state extracts
   (`osmsource.py`: the states a query's box reaches, from Geofabrik's own outlines; downloaded through netfetch, kept
   current with the daily change files, the last good copy kept). Research uses the same call. A new query must stay
   inside the Overpass subset osmlocal reads and the tags its STORE keeps (it raises Unsupported otherwise: add the
   tag to STORE, bump STORE_VERSION). `audit/scripts/osmlocal_diff.py` checks the answers against saved copies.

ScienceBase (2026-12-29): `tools/sciencebase/get.py` fetches the items of `tools/sciencebase/items.csv` with USGS's own client.
The user starts it, no Claude session does: the site lets ordinary programs in and names Claude's agents as not allowed. Put a new
item's row in items.csv; the files arrive in `~/fishing-inbox/user-fetched/sciencebase/<item id>/`, listed in `files.csv` there.

A gap row (a search found no source at all) is `catalogued` with evidence starting "no published source found:" followed by
the places checked, each with its URL and date; it is a recorded reason for its coverage cell.

A complete catalogue listing (every entry of a catalogue, paged to its end for stated queries) is recorded as a `catalogued` row whose evidence starts "fully listed:" with the queries, counts, URL and date; it is the recorded end of that catalogue for the cell. Used for open-ended kinds where searching does not converge.

## Where the public can fish (2026-12-28, a prototype on lexington_va)

`11h_public.py` says which banks are public land (from the land layer and the counties' parcels already on the map:
`publicbanks.py`), which stretches a state lists for the public (`publicwaters.py`, one reader per state: Virginia so far; the
other states known to publish the like are in its docstring) and which parking and pull-offs by a creek the map's points
lack (`pulloffs.py`). An agency's access map that is only a picture is read once by hand-set colours
(`tools/access/read_access_maps.py`, with `geopdf.py` for GeoPDFs) into `scripts/access_maps.geojson`; the points its web
pages list go into `scripts/access_points_read.csv`. Both name the page and the day they were read: read them again when the
agency changes the page. A stretch is public only where an agency says so or the land data shows it; rules for a water are not
a right to be there, a stocked water is not by itself public, and where sources disagree the closed one wins.
The step is not in the drivers yet: run it by hand after 06_map.py and before 06p_pages.py.
