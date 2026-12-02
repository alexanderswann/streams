# Alaska map: Soldotna and the Kenai Peninsula — brief for the build session (2026-12-02)

You are starting this with none of the earlier context, so everything you need is here. The decisions that are made
are marked **user's choice**; the others are yours, or are open questions for the user.

## What the user asked for
- The user, word for word: "i also want to add another location around the town of soldatna in AK", then "yes start
  it but on the other laptop", with the extent "Kenai + Kasilof + south".
- So: a new map in this project (the trout, waterfall and swimming-hole maps in `~/Fishing`) for the western Kenai
  Peninsula around Soldotna, built on the Windows laptop (WSL2 Ubuntu, `~/Fishing`, `tools/worker/`). Maps reach the
  Mac through `tools/worker/push_map.sh`, and the overview session installs and publishes them.
- Questions for the user go through the overview session, not to the user directly.

## The extent (user's choice: "Kenai + Kasilof + south")
Seventeen whole WBD HUC10 watersheds, so the outline's edge follows the drainage divides and no river flows in across
it. Together they make **one polygon, 9,214 km² (3,558 sq mi)**:
- **Kenai River basin, 5,549 km²**: 1902030209 Snow River, 0210 Trail River, 0211 Quartz Creek, 0212 Upper Kenai River
  (Kenai Lake, Cooper Landing), 0213 Skilak River, 0214 Middle Kenai River (Skilak Lake), 0215 Killey River, 0216 Moose
  River, 0217 Funny River, 0218 Lower Kenai River (Soldotna, Kenai).
- **Kasilof and Tustumena, 2,176 km²**: 1902030101 Tustumena Glacier, 0102 Indian Creek, 0103 Tustumena Lake,
  0104 Kasilof River.
- **South, 1,489 km²**: 1902030105 Ninilchik River, 0106 Deep Creek, 0107 Anchor River.
- Left out: 0108 Stariski Creek–Frontal Cook Inlet. It is coastal, it makes the outline two pieces, and it holds no
  named river.
- HUC10 shapes come from `https://hydro.nationalmap.gov/arcgis/rest/services/wbd/MapServer/5` (`huc10 LIKE '190203%'`;
  ask with `maxAllowableOffset`, since the full shapes time out). Write the union as `data/outlines/kenai.geojson`
  (lon/lat, one Feature with `properties.area`), like the other outlines.
- Tustumena Lake (about 300 km²) and Kenai and Skilak lakes are inside, whole. The Harding Icefield edge is ice: the
  Tustumena Glacier unit is mostly glacier, and 00_area/03 should treat it as land with no streams.
- CRS: NAD83 / UTM 5N, **EPSG 26905** (`derive.utm_epsg` gives it once the guard below is lifted).
- Boxes: `.venv/bin/python scripts/box_layout.py data/outlines/kenai.geojson 26905 28 32 38` prints the `ranges` for
  config.py (at most 3,800 km² a box). It needs NHD HU4 1902 in `data/raw/_national`. Name each box from its biggest
  named streams.

## Config entry (in `scripts/config.py`, `NEW_AREAS`)
Copy the form of the other new areas there (`w_nc`, `or_cascades`, …): `label`, `outline`, `crs=26905`, the
box_layout comment and `ranges`, `long_trail`, `home`.
- `label`: e.g. "Kenai Peninsula: Soldotna, the Kenai & Kasilof".
- `long_trail`: none is obvious. Check OSM for the Resurrection Pass Trail (Cooper Landing to Hope; it crosses the
  Kenai basin's east side) and use it if OSM has it as a route relation. Otherwise leave it out, if config allows.
- `home`: **open question for the user.** Anchorage is the likely answer (about 150 mi to Soldotna), e.g.
  `home=dict(label="99501 Anchorage (downtown)", lon=-149.8949, lat=61.2181)`. Ask through the overview before the
  first full build. A test build can use Anchorage.
- `sources`: worked out by `00_area.py` from `scripts/sources.py` (states and boxes). Add `ak_trout` there with
  `states=("AK",)`.

## Source by source (checked live 2026-12-02, at Soldotna)
### Works as it is
| Source | Notes |
|---|---|
| NHD HR | HU4 1902 is staged: `NHD_H_1902_HU4_GPKG.zip`, 1.1 GB (02_download_vectors.py) |
| 3DEP elevation | 01_download_dem.py's ImageServer export returns real heights. TNM has 1/3 arc-second (2012) and 5 m IfSAR DTMs (AK_IFSAR-Kenai_2015) |
| WBD, GNIS | National; `DomesticNames_AK_Text.zip` is staged |
| OSM, Wikidata, Overture, iNaturalist, GBIF, National Digital Trails | National or global |
| USGS gauges and daily water temperature | 5 active gauges in the area (Kenai River at Soldotna among them), 6 daily-temperature sites |
| Water Quality Portal temperatures | 124 stream sites since 2000, so watertemp's fit (25 sites needed) has enough |
| NIFC and BAER fires | Alaska's perimeters are in NIFC (5 since 2016, including the 2019 Swan Lake fire) |
| PAD-US | 70 public-access units (Kenai NWR, Chugach NF, state lands) |
| USFS EDW | Chugach NF, Seward Ranger District |
| Critical habitat, FCC coverage, base maps, terrain tiles, TIGER/gazetteer | National |

### Must change (the work)
1. **derive.py refuses Alaska.** `scripts/derive.py:55` raises "the outline reaches outside the lower 48: Alaska and
   Hawaii need their own elevation, flow and climate sources (not built yet)". Lift it for AK once items 2–5 are in, or
   gate them by state. *About ½ day.*
2. **NHDPlus V2 has nothing in Alaska.** `scripts/02b_download_flow.py:75` reads `wmadata:nhdflowline_network` (0
   features at Soldotna). 02b and 05b take from it: mean flows (EROM), the drainage rivers bring in at the map's edges,
   lake outlets, and which arm a river's name follows. Options:
   - (a) NHDPlus HR, which exists for the Kenai (TNM lists 12 HU8 products; not at the HU4 staging path). Check whether
     its Alaska VAA carries EROM flows.
   - (b) flows from the DEM drainage, scaled by the gauges.
   Because the outline follows the divides, nothing flows in at the edges, so the edge drainage isn't needed. *1½–2 days.*
3. **PRISM normals are lower 48 only.** `scripts/watertemp.py:137` reads `prism_tmean_us_30s_202008_avg_30y` (August
   mean air, 800 m). It feeds the water-temperature fit, the heat gate and the trout calendar (monthly normals). Use
   Daymet (1 km, covers Alaska; build monthly normals) or the PRISM-based Alaska normals (1981–2010, 771 m) from UAF's
   SNAP. Keep `air_tif()`'s interface. *About 1 day.*
4. **Tree canopy covers only Southeast Alaska.** `scripts/11_context.py:596` reads
   `USFS_EDW_NLCD_TCC_CONUS`; the same server has only `USFS_EDW_NLCD_TCC_SEAK` for Alaska, which doesn't reach the
   Kenai. Shade is part of the fish score. Use a global tree-cover or canopy-height layer, or NLCD Alaska 2016 land
   cover as forest or not. *½–1 day.*
5. **Trout and char data: a new `ak_trout` adapter in `scripts/troutdata.py`.**
   - Source: ADF&G's Anadromous Waters Catalog 2026, from
     `https://www.adfg.alaska.gov/sf/SARR/AWC/index.cfm?ADFG=maps.dataFiles`. Use `/static-sf/AWC/GDB/2026GDB_scn.zip`
     (Southcentral) or `2026GDB_statewide.zip`. The ArcGIS Online copy (AWC_Points_and_Streams) covers Southeast Alaska
     only, so don't use it.
   - Stream lines with species (Dolly Varden, steelhead/rainbow, coho, sockeye, chinook, …): turn them into trout-water
     designations, as `_or()` and `_wa()` do.
   - Resident rainbow trout aren't in the AWC, which is anadromous fish only. iNaturalist, GBIF and the gauges' sites
     help.
   - `scripts/troutspecies.py:24` has `SPECIES = ("brook", "brown", "rainbow", "cutthroat", "lake", "grayling")`. Dolly
     Varden and Arctic char need a place there. Ask the user, through the overview, whether char is its own filter
     choice.
   - Add `ak_trout` to `scripts/sources.py` (states AK) and to `scripts/credits.py`. *About 1 day.*

### Skip cleanly (guards; about ½ day in all)
- **Lidar** (`scripts/lidarstore.py`, `05d_lakes.py`'s lake levels, `05e_trace_lines.py`): no lidar DEM here, only the
  2008 Kenai point clouds (115 LAS tiles). 05e then keeps today's lines and 05d uses NHD's lakes. Check that both say
  so in a NOTE and don't stop.
- **NLCD impervious** (`scripts/buried.py:52`, MRLC WCS, for buried city creeks): no Alaska coverage there. Skip the
  step for AK.
- **SGMC bedrock** (`scripts/bedrock.py:41`): lower 48 only. Skip the layer and the limestone credit, or later add
  USGS's Geologic Map of Alaska (SIM 3340).
- **Stocked score**: ADF&G stocks lakes here, not streams, so it stays empty. Fine.
- **Road closures**: there is no Alaska 511 adapter. Fine.

## Order of work
1. Outline and config entry (above); `00_area` with the derive guard lifted for AK, so `area.json` lists HU4 1902 and
   the sources.
2. Adapters 2–5 and the guards.
3. A test box of about 1,000 km² (400 sq mi) around Soldotna and the lower Kenai, the Moose and Funny rivers:
   `scripts/new_area_test.sh`, or a one-box `ranges`. Read the step logs (`data/{base,mid,late}_<area>.log`).
4. The full map with `tools/worker/build_map.sh kenai`. It is about the size of North Georgia's map, so roughly 6 h.
   Its build check writes `audit/tables/build_kenai/PREHANDOFF.md`.
5. Hand in to the overview: the patch(es) on main with md5 and a commit message carrying the PREHANDOFF line, and the
   map pushed with `push_map.sh`.

## Project rules you must keep (from the user and the overview)
- Every download goes through `scripts/netfetch.py` (time limits, last good copy).
- No one-off fixes for one place: data-derived rules that a new area just picks up.
- Never build or test the archived Adirondack maps (adk_*).
- Imperial units in everything the user reads: °F, ft, mi, sq mi, acres. Data stays metric.
- Hand-ins: a patch, its md5 and a commit message with the PREHANDOFF line, sent to the overview. The overview commits,
  installs and publishes.
- The fish score's curves are tuned on lower-48 trout water. On the test box, check how a cold, glacial, salmon river
  like the Kenai scores, and bring what you find to the overview before changing scoring.

## Estimate
Adapters and guards, about 6–8 working days of session time; then the test box; then a full build of about 6 h.

## Hand-in route from the laptop (overview, 2026-12-02)
The laptop can't push to GitHub. Send `git format-patch` files plus a `SHA256SUMS` into the Mac's inbox:
`rsync -a --protocol=29 -e "ssh -i ~/.ssh/fishing_mac" <files> mac@192.168.1.72:handins/alaska/`, then message the
overview with the md5s and commit messages. Maps still come with `push_map.sh`. The Mac's disk is tight: code only in
handins/, and a map push only when the overview says the inbox has room.
