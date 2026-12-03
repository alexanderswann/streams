"""Study areas + shared settings.

An AREA (env var AREA, default "la") is one map: its own UTM zone, home point, ranges and data sources. Each area is
split into range boxes (env var REGION, default the area's first range) that meet edge to edge. Per-area data lives
in data/raw/<area>/<range>, data/derived/<area>/<range> and output/<area>/; files shared by an area's ranges in
data/raw/<area>/_shared; national downloads reused by every area (NHD HU4 GeoPackages, PRISM) in data/raw/_national.
"""
import os

RES = 10                      # m, USGS 3DEP 1/3 arc-second
TILE = 1500                   # px per download tile (large requests 500 on the server)
STREAM_KM2 = 0.25             # channel initiation (2,500 cells at 10 m): 03b_stitch.py's stream lines start here

# Per area: crs = NAD83 / UTM zone (EPSG code); home = drive-time origin; ranges = {key: dict(label, hu4, bbox)} with
# bbox in that zone's metres and hu4 the NHD 4-digit hydrologic units that cover the box. Boxes of one area must not
# overlap, or streams get drawn twice.
# sources = the data sources that exist only for that area (has("name") in the scripts); everything else is national:
#   cdfw_pad   CDFW Passage Assessment Database natural barriers (05_score.py)
#   tnc_flows  The Nature Conservancy's California Natural Flows model (02b_download_flow.py, 05b_flow.py)
#   late_summer_green  Sentinel-2 greenness along each channel in late summer (02g_greenness.py, 05b_flow.py), which
#              scoring.py uses to find creeks the flow model rates flowing that are bare, so near-certainly dry, in
#              summer. Only where summer drought browns the slopes: in the humid areas every channel is green then and
#              the rule changed nothing (measured 2026-11-20)
#   cdfw_trout CDFW trout surveys, stocking and Wild / Heritage Trout Waters (11_context.py)
#   cal_fire   CAL FIRE historic fire perimeters (11_context.py); elsewhere the national interagency history
#   cpad       California Protected Areas Database access (11_context.py); elsewhere PAD-US
#   cdec       CDEC gauges (11_context.py)
#   ca_closures  Caltrans + county road closures (07_road_closures.py)
#   pct        the Pacific Crest Trail layer (02c_pct.py)
#   la_trail_layers  NPS Santa Monica Mountains, State Parks and LA County Eaton Fire trail layers (02d, 02e)
#   ct_trout, vt_trout, va_trout, ga_trout, wy_trout, pa_trout, de_trout   each state's surveys, stocking and trout
#              waters (troutdata.py)
#   id_trout   Idaho Fish & Game's Yellowstone cutthroat trout streams, as StreamNet serves them (troutdata.py)
#   or_trout   Oregon Department of Fish and Wildlife's Fish Habitat Distribution, the trout species (troutdata.py)
#   wa_trout   Washington Department of Fish and Wildlife's statewide fish distribution (SWIFD), the trout species (troutdata.py)
#   nc_trout, tn_trout   North Carolina WRC's mountain trout waters; Tennessee WRA's stocking sites and fish samples
#   grsm_trout, ebci_trout   Great Smoky Mountains NP's trout distribution; the Cherokee tribal fishing zones
#   grsm_falls   Great Smoky Mountains NP's waterfalls layer (02f_known_falls.py)
#   tu_brook_trout   Trout Unlimited / EBTJV wild brook trout patches, Connecticut to Georgia (troutdata.py)
#   grte_roads, teton_county, gdot_511, ne_compass, vdot_511, blri_roads, id_511   current road closures (07_road_closures.py)
#   ncdot_tims, tdot_smartway, grsm_roads, cherokee_nf   the same for North Carolina DOT, Tennessee DOT, Great Smoky
#              Mountains National Park and the Cherokee National Forest (07_road_closures.py)
# long_trail = (name, OSM ref, regex on the OSM relation or way name) of the area's long-distance trail, drawn as its
#   own layer and left out of the ordinary trail labels (02c_pct.py, 06_map.py); None where there is none. A list of
#   such tuples where a map has more than one (2026-11-30, the user's "both" for western North Carolina: the
#   Mountains-to-Sea Trail and the Appalachian Trail): one layer named for all of them, each line and label with its own
#   trail's name.
# elev_band = (lo, hi, soft) in m for 05_score.py's first-pass score (None: no elevation term).
# min_relief = metres of relief within 1 km that count as "mountain terrain" for the trail, road and parking
#   filters (02d, 02e; default 100). Lower in gentle country, where the creeks are in hills, not mountains.
# artificial_path = the flow class of NHD artificial paths (river and lake centrelines): "other" in LA, where they
#   run through dry washes and reservoirs; "perennial" in wet country, where they are the rivers themselves.
# clip_state = the state an area stops at where its boxes reach past a state line (areaclip.py): central Vermont's
#   west edge is the New York line down the middle of Lake Champlain. Several states where the map covers more than
#   one: southeastern Pennsylvania keeps Pennsylvania, Delaware and Maryland and stops at the New Jersey line in the
#   Delaware River. The hydrology still runs on the whole boxes.
# water_temp_group = a name shared by areas that are one region cut into several maps (the four Adirondack maps): a map
#   whose own measured sites give no water-temperature fit with skill takes the fit on all the group's sites
#   (watertemp.py), where that fits its own sites.
# hidden = True: the area is built and its map stays where it is (website included), but nothing lists or links it:
#   not the map of all areas, the "Go to" menus or the one-file map (13_overview.py, 06_map.py, 14_portable.py).
# A new area needs only label, home and outline (2026-11-23): outline = (west, south, east, north) in degrees, or a
#   polygon file (any GDAL format, absolute or relative to the project). 00_area.py, the first step of run_base.sh,
#   works out what the entry leaves out and writes it to data/derived/<area>/_shared/area.json (derive.py): crs (the
#   UTM zone holding most of the outline), ranges (for now one box around the outline, at most 3,800 km2), each box's
#   hu4 (the WBD 4-digit units it meets), the states it reaches into, and sources (sources.py's coverage tests). A value
#   the entry gives by hand wins; 00_area.py prints how the worked-out one differs. An entry may give both an outline
#   file and its boxes (lexington_va): the map then stops at the outline (areaclip.py), and the states and sources
#   follow the outline. Boxes for a big outline: box_layout.py.
AREAS = {
    "la": dict(
        label="LA mountains", crs=26911,
        sources=("cdfw_pad", "tnc_flows", "cdfw_trout", "cal_fire", "cpad", "cdec", "ca_closures", "pct",
                 "la_trail_layers", "late_summer_green"),
        elev_band=(700, 2300, 400), artificial_path="other", minor_label="Minor front-range drainages",
        long_trail=("Pacific Crest Trail", "PCT", r"^PCT|Pacific Crest"),
        # ZIP 90404 (Santa Monica), approximate ZCTA centroid
        home=dict(label="90404 Santa Monica", lon=-118.4735, lat=34.0275),
        ranges={
            "san_gabriel": dict(label="San Gabriel Mountains", hu4=("1807", "1809"),
                                # Tujunga/La Cañada east to Lytle Creek; foothills north to Little Rock / Big Rock
                                bbox=(365000, 3778000, 450000, 3820000)),
            "santa_monica": dict(label="Santa Monica Mountains", hu4=("1807",),
                                 # Point Mugu east to Sepulveda Pass; coast north to the Simi Hills
                                 bbox=(320000, 3764000, 366000, 3782000)),
            "san_bernardino": dict(label="San Bernardino Mountains", hu4=("1807", "1809", "1810"),
                                   # Lytle Creek / Cajon Pass east to Whitewater; foothills north to Deep Creek /
                                   # Holcomb. The west edge meets the San Gabriel box, so Lytle Creek's canyon has no gap
                                   bbox=(450000, 3768000, 532000, 3803000)),
            # Los Padres front ranges, in three boxes that meet edge to edge (and the San Gabriels at x=365000)
            "sespe": dict(label="Sespe, Topatopa & Mt. Pinos", hu4=("1807", "1806", "1803"),
                          # Matilija / Ojai east to the Sespe gorge; Fillmore north to Mt. Pinos, Lockwood, Frazier Park
                          bbox=(275000, 3806000, 326000, 3867000)),
            "piru": dict(label="Piru Creek & Castaic", hu4=("1807", "1809", "1803"),
                         # Lake Piru and Castaic north to Pyramid Lake, Gorman and the Grapevine
                         bbox=(326000, 3807000, 365000, 3859000)),
            "sierra_pelona": dict(label="Sierra Pelona", hu4=("1807", "1809"),
                                  # Bouquet and San Francisquito canyons, Lake Hughes; north of the San Gabriel box
                                  bbox=(365000, 3820000, 383000, 3851000)),
            "san_jacinto": dict(label="San Jacinto Mountains", hu4=("1807", "1810"),
                                # Idyllwild, Fuller Ridge and Snow Creek east to the Palm Springs canyons
                                bbox=(511000, 3717000, 547000, 3757000)),
            "santa_ana_mtns": dict(label="Santa Ana Mountains", hu4=("1807",),
                                   # Black Star / Silverado south to Trabuco, Ortega and Tenaja; kept 4 km off the coast
                                   bbox=(435000, 3707000, 471000, 3752000)),
        }),

    # ---- New areas: boxes from lon/lat extents; HU4 codes checked against the national WBD on 2026-11-18.
    # Home points: each map's drive-time starting point, a ZIP's town centre (rural ZIPs span whole valleys).
    # Grown on 2026-11-19 (user: "expand the wyoming map to include all of GTNP, driggs, and alpine"). Grand Teton NP's
    # boundary (NPS) spans x 504.2-546.4 km and y 4820.6-4881.2 km; Driggs is at x 491.1 and Palisades Reservoir lies
    # west of Alpine. Outer edges sit where no lake of 8+ ha is cut and no named creek crosses more than once:
    # Yellowstone's boundary (y 4886.6) cuts Grassy Lake Reservoir, Winegar and Tanager lakes and runs along Calf and
    # Harebell creeks, so the top is y 4885 (1.6 km short of it, past Flagg Ranch and Huckleberry Hot Springs); x 548
    # clears the park's east side (Pacific Creek crosses once); x 476 crosses the Teton River and the Snake once each; the
    # Teton Valley box reaches y 4878 because Bitch Creek crosses x 495 at y 4870.0, the corner an edge there would make.
    # No big lake may lie across an edge between two boxes either (03b_stitch.py warns): each box's conditioning drains
    # the flat water its own way and the lake's water never reaches its dam. The first layout kept the old boxes' edges
    # (y 4856 and x 528 through Jackson Lake, x 495 through Palisades Reservoir), and the Snake below both dams started
    # again near nothing, so the boxes were laid out again: Jackson Lake, Jenny, String and Leigh lakes in one box down to
    # y 4842 (Jenny Lake ends at 4844.0, Bradley Lake at 4840.3), Palisades Reservoir in one box east to x 506. Not 503:
    # the Palisades box fills the reservoir's basin to its spill level (1,716.6 m), a flat that reaches up the Snake to
    # x 503.8, while the Hoback box, which can't see the dam, leaves those cells as they are; the river met the edge at
    # x 503 2 m lower on one side and ended there (3,619 km2). An edge must lie outside every such filled flat.
    # x 506 crosses no creek twice.
    "jackson": dict(
        label="Jackson Hole, Grand Teton & Teton Valley", crs=26912,
        sources=("wy_trout", "id_trout", "grte_roads", "teton_county", "id_511", "late_summer_green"),
        home=dict(label="83001 Jackson (town square; the ZIP spans the valley)", lon=-110.7624, lat=43.4799),
        ranges={
            "teton_snake": dict(label="Tetons & Snake River", hu4=("1704",),
                                # the Teton east slope south of Jenny Lake (Phelps, Taggart, Bradley lakes, Death and
                                # Granite canyons), Jackson Hole from Moose to Jackson, Teton Pass, the north Snake River Range
                                bbox=(495000, 4800000, 528000, 4842000)),
            "gros_ventre": dict(label="Gros Ventre", hu4=("1704",),
                                # Gros Ventre River and range, Slide Lake, Flat Creek headwaters
                                bbox=(528000, 4800000, 558000, 4842000)),
            "hoback": dict(label="Hoback & Snake River Canyon", hu4=("1704", "1404"),
                           # Hoback River (Granite, Cliff, Shoal creeks), Hoback Range, Snake River Canyon down to
                           # 4 km above Alpine, the lower Greys River
                           bbox=(506000, 4766000, 558000, 4800000)),
            "jackson_lake": dict(label="Jackson Lake, Jenny Lake & the northern Tetons", hu4=("1704",),
                                 # the north of Grand Teton NP: Jenny, String and Leigh lakes, Cascade Canyon, Jackson Lake
                                 # and its dam, Colter Bay, Signal Mountain, Moran, Oxbow Bend, Two Ocean and Emma Matilda
                                 # lakes, Pacific Creek's lower course, the northern Tetons (Webb Canyon, Owl and Berry
                                 # creeks, Bitch Creek's head), the Rockefeller Parkway, Polecat Creek
                                 bbox=(495000, 4842000, 548000, 4885000)),
            "buffalo_fork": dict(label="Buffalo Fork valley", hu4=("1704",),
                                 # the Buffalo Fork east of Moran, between the Jackson Lake box (whose east edge stays at
                                 # x 548) and the Gros Ventre box
                                 bbox=(548000, 4842000, 558000, 4856000)),
            "teton_valley": dict(label="Teton Valley, Idaho: Driggs, Victor & the Teton River", hu4=("1704",),
                                 # the Tetons' west slope in Idaho (Teton, Darby, Fox, Moose and Trail creeks), the Teton
                                 # River from Victor past Driggs and Tetonia to Badger and Bitch creeks, the Big Holes'
                                 # east side, Pine Creek Pass, Palisades Creek and the Snake below Palisades Dam to Irwin
                                 bbox=(476000, 4800000, 495000, 4878000)),
            "palisades": dict(label="Palisades Reservoir & Alpine", hu4=("1704",),
                              # the reservoir from Alpine to the dam, Alpine, the mouths of the Greys and Salt rivers,
                              # McCoy, Bear, Big Elk and Little Elk creeks
                              bbox=(476000, 4767000, 506000, 4800000)),
        }),
    "n_georgia": dict(
        label="North Georgia mountains", crs=26917,   # the west boxes reach ~1 degree past zone 17; error < 0.2%
        sources=("ga_trout", "tu_brook_trout", "gdot_511"),
        long_trail=("Appalachian Trail", "AT", r"Appalachian (National Scenic )?Trail"),
        home=dict(label="30305 Atlanta (Buckhead)", lon=-84.3850, lat=33.8317),
        ranges={
            "cohutta": dict(label="Cohutta, Conasauga & Jacks", hu4=("0315", "0602"),
                            bbox=(137000, 3815000, 193000, 3880000)),
            "blue_ridge": dict(label="Toccoa, Blue Ridge & Chattahoochee headwaters", hu4=("0602", "0313", "0315"),
                               bbox=(193000, 3815000, 252000, 3880000)),
            "rabun": dict(label="Rabun, Chattooga & Tallulah", hu4=("0306", "0313", "0601", "0602"),
                          bbox=(252000, 3815000, 309000, 3880000)),
            "hooch_tailwater": dict(label="Chattahoochee tailwater (Buford Dam to Atlanta)", hu4=("0313", "0307", "0315"),
                                    bbox=(177000, 3744000, 219000, 3790000)),
        }),
    "central_vt": dict(
        label="Central Vermont", crs=26918, sources=("vt_trout", "tu_brook_trout", "ne_compass"),
        long_trail=("Long Trail", "LT", r"^Long Trail\b"),
        home=dict(label="05753 Middlebury", lon=-73.1673, lat=44.0153),
        clip_state="VT",       # the map ends at the New York line in Lake Champlain (areaclip.py)
        ranges={
            # West edge moved from 640000 to 625000 on 2026-11-20 (user: "expand vermont all the way to the its eastern
            # border in the middle of lake champlain, dont expand north or south"). Between the boxes' south and north
            # edges the Vermont / New York line runs down the lake between x 625,145 (off Crown Point) and 635,795 (off
            # Burlington), so 625,000 takes in all of Vermont there; the New York shore it also takes in (about 300 km2,
            # Ticonderoga to Willsboro) is cut off at the line (clip_state). Adds the Champlain Valley from Orwell and
            # Shoreham through Addison, Vergennes, Ferrisburgh, Charlotte, Shelburne and Burlington to Colchester,
            # Milton, South Hero and Grand Isle, and Vermont's half of the lake. 625,000 is one DEM tile (15 km) west
            # of the old edge, so the tiles on disk keep their names.
            # North edge moved from 4937000 to 4950000 on 2026-11-19 (user: first "Jeffersonville, where the Brewster River
            # meets the Lamoille", y 4946327, then "move it" on to an edge that crosses neither the Lamoille, which
            # meanders up to y 4949320 near Fairfax, nor a reservoir: Green River Reservoir reaches y 4948941 and
            # Arrowhead Mountain Lake crosses 4949500). Adds the north side of Smugglers Notch, the whole Brewster River,
            # Morrisville, Hyde Park, Johnson, Jeffersonville, Cambridge and Fairfax.
            "stowe_lamoille": dict(label="Stowe & upper Lamoille", hu4=("0430",), bbox=(625000, 4913000, 705000, 4950000)),
            "mad_winooski": dict(label="Mad River, Winooski & New Haven River", hu4=("0430", "0108"), bbox=(625000, 4880000, 705000, 4913000)),
            "white_river": dict(label="Middlebury River, Breadloaf & White River", hu4=("0108", "0430"),
                                bbox=(625000, 4845000, 705000, 4880000)),
        }),
    "ne_ct": dict(
        label="Northeastern Connecticut", crs=26918,   # straddles the 18N / 19N line at 72 W
        min_relief=30,                                  # hills of 100-250 m: LA's 100 m test would drop most paths
        sources=("ct_trout", "tu_brook_trout"),
        home=dict(label="06281 Woodstock", lon=-71.9740, lat=41.9480),
        ranges={
            "natchaug": dict(label="Natchaug, Fenton & Willimantic", hu4=("0110", "0108"),
                             bbox=(719000, 4603000, 745000, 4661000)),
            "quinebaug": dict(label="Quinebaug, Five Mile & Moosup", hu4=("0110", "0109"),
                              bbox=(745000, 4603000, 772000, 4661000)),
        }),
    # Grown on 2026-11-30 to an oval around everything within a two-hour drive of Lexington, as one map (user: "i want to
    # keep one map", "start with 2 hours", "rivers as far away as the Jackson", then "i dont want it to be exactly 2
    # hours shape, make an oval that fits around the 2 hour shape and include everyting within it"). The outline
    # (data/outlines/lexington_va_oval.geojson, 49,351 km2: 77 % Virginia, 23 % West Virginia) is the smallest ellipse
    # holding every place within 120 minutes by OSRM drive times from the home (31,289 km2; the 0.1 x 0.125 degree grid
    # in data/outlines/lexington_va_drive_grid.npz), with Claytor and Philpott lakes taken in whole and Lake Anna (20 %
    # inside) left out (drive_outline.py ... oval). The map stops at the outline (areaclip.py); the hydrology runs on the
    # 21 boxes below (60,726 km2), laid over it in 34 km rows by box_layout.py: each reaches 3 km past the outline, none
    # is over 3,800 km2, no edge cuts a lake of 8 ha or more. The old map's two boxes (x 609-673 km, y 4,156-4,214 km)
    # lie inside craig_catawba, jackson_cowpasture, lexington_blue_ridge and anthony_bath.
    "lexington_va": dict(
        label="Lexington, Virginia", crs=26917, sources=("va_trout", "tu_brook_trout", "vdot_511", "blri_roads"),
        outline="data/outlines/lexington_va_oval.geojson",
        long_trail=("Appalachian Trail", "AT", r"Appalachian (National Scenic )?Trail"),
        home=dict(label="24450 Lexington", lon=-79.4428, lat=37.7840),
        ranges={
            "smith_river": dict(label="Smith River, Philpott Lake & Big Reed Island Creek",
                           bbox=(520000, 4064000, 598000, 4089000)),
            "banister": dict(label="Banister River, Sandy & Snow creeks",
                        bbox=(598000, 4064000, 676000, 4089000)),
            "new_river": dict(label="New River, Little River, Blacksburg & Claytor Lake",
                         bbox=(501000, 4089000, 579000, 4130000)),
            "roanoke_smith_mtn": dict(label="Roanoke, Smith Mountain Lake, Pigg & Blackwater rivers",
                                 bbox=(579000, 4089000, 662000, 4130000)),
            "staunton_river": dict(label="Leesville Lake, the Staunton (Roanoke) River & Falling River",
                              bbox=(662000, 4089000, 735000, 4130000)),
            "new_river_gorge": dict(label="New River at Pearisburg, Johns, Sinking & Indian creeks",
                               bbox=(494000, 4130000, 583000, 4168000)),
            "craig_catawba": dict(label="Craig & Catawba creeks, Buchanan, the James at Eagle Rock",
                             bbox=(583000, 4130000, 670000, 4168000)),
            "lynchburg_appomattox": dict(label="Lynchburg, the Appomattox, Willis & Slate rivers",
                                    bbox=(670000, 4130000, 761000, 4168000)),
            "greenbrier_lewisburg": dict(label="Lewisburg, the lower Greenbrier & Meadow River",
                                    bbox=(501000, 4168000, 565000, 4211000)),
            "jackson_cowpasture": dict(label="Covington, the Jackson & Cowpasture, Lake Moomaw, Potts & Dunlap creeks",
                                  bbox=(565000, 4168000, 635000, 4211000)),
            "lexington_blue_ridge": dict(label="Lexington, the Maury, South River, Pedlar, Tye & Rockfish",
                                    bbox=(635000, 4168000, 709000, 4211000)),
            "rivanna": dict(label="Charlottesville, the Rivanna, Hardware & South Anna",
                       bbox=(709000, 4168000, 777000, 4211000)),
            "anthony_bath": dict(label="Anthony Creek, Warm Springs & the upper Cowpasture",
                            bbox=(515000, 4211000, 649000, 4231000)),
            "staunton_middle_river": dict(label="Staunton, Waynesboro, the Middle River & North Anna",
                                     bbox=(649000, 4211000, 782000, 4231000)),
            "cranberry_williams": dict(label="Cranberry, Williams, Elk & Gauley heads, upper Greenbrier, Marlinton",
                                  bbox=(528000, 4231000, 594000, 4277000)),
            "bullpasture_south_branch": dict(label="Bullpasture, Monterey & the South Branch Potomac",
                                        bbox=(594000, 4231000, 656000, 4277000)),
            "harrisonburg_south_fork": dict(label="Harrisonburg, the North and South Fork Shenandoah heads, Dry River",
                                       bbox=(656000, 4231000, 719000, 4277000)),
            "rapidan": dict(label="The Rapidan, Robinson, Conway & Hazel rivers",
                       bbox=(719000, 4231000, 783000, 4277000)),
            "tygart_shavers": dict(label="Tygart Valley River, Shavers Fork & Glady Fork",
                              bbox=(575000, 4277000, 638000, 4319000)),
            "franklin_wv": dict(label="Franklin WV, the forks of the South Branch Potomac, Seneca Rocks",
                           bbox=(638000, 4277000, 700000, 4319000)),
            "north_fork_shenandoah": dict(label="North Fork Shenandoah, Front Royal & Passage Creek",
                                     bbox=(700000, 4277000, 769000, 4319000)),
        }),
    # Added 2026-11-19 for ZIP 19063 (Media, PA). Piedmont hills, suburbs and stocked creeks around Philadelphia, with a few
    # Class A wild brown trout streams (Valley Creek, Hay Creek, Sixpenny Creek). The west box reaches the Octoraro /
    # Conestoga headwaters (HU4 0205) and Big Elk Creek (0206), and south into northern Delaware (White Clay, Red Clay
    # and Pike creeks, Delaware's stocked trout streams).
    # Grown to the Delaware River on 2026-11-23 (user: "expand the PA map south and east to the delaware river", then,
    # with a screenshot from Wilmington to Chester, "make sure to include everything here west of the delaware river";
    # asked how far up the river, "all the way up"): everything west of the river from Wilmington Manor and Claymont up
    # past Chester and Philadelphia to Bristol, Morrisville and the map's north edge at Washington Crossing. New Jersey
    # stays off: the boxes are rectangles and reach across the river, and the map ends at the state line in it
    # (clip_state). Edges placed on NHD's named streams and waterbodies: the west box's new south edge (4,390.5 km; it
    # was 4,394) cuts no lake and lets White Clay Creek reach the Christina inside the map (the Christina itself loops
    # out and back across any line there); the north edge carried east clears the Neshaminy (which crosses 4,459 km
    # five times) and every lake; the east edge lies past Pennsylvania's last land at the Bordentown bend (523.5 km).
    "se_pa": dict(
        label="Southeastern Pennsylvania", crs=26918,
        min_relief=30,                                  # valleys 40-120 m deep: the 100 m test would drop most paths
        clip_state=("PA", "DE", "MD"),    # the map ends at the New Jersey line in the Delaware River (areaclip.py)
        sources=("pa_trout", "de_trout", "tu_brook_trout"),
        long_trail=("Horse-Shoe Trail", "HST", r"^Horse-?Shoe Trail"),
        home=dict(label="19063 Media", lon=-75.3880, lat=39.9172),
        ranges={
            "brandywine": dict(label="Brandywine, French Creek & White Clay", hu4=("0204", "0205", "0206"),
                               # Hay Creek and French Creek south through both Brandywine branches to White Clay Creek,
                               # the Christina and northern Delaware down to Wilmington Manor; Honey Brook / Morgantown
                               # east to West Chester
                               bbox=(418000, 4390500, 453000, 4461000)),
            "ridley_valley": dict(label="Ridley, Crum & Darby, Valley Creek & the Wissahickon", hu4=("0204",),
                                  # Media's creeks, Valley Forge, the lower Perkiomen and the Wissahickon; Chester and
                                  # the airport north to Schwenksville and Lansdale
                                  bbox=(453000, 4408000, 487000, 4461000)),
            "claymont": dict(label="Naamans & Shellpot creeks, Claymont, Marcus Hook & the Wilmington riverfront",
                             hu4=("0204",),
                             # Wilmington east of the Brandywine down to the Christina's mouth, Brandywine Hundred,
                             # Claymont and Marcus Hook to the river (the rest is river and New Jersey)
                             bbox=(453000, 4390500, 468000, 4408000)),
            "pennypack_neshaminy": dict(label="Pennypack, Tacony, Poquessing & Neshaminy creeks: Philadelphia to Morrisville",
                                        hu4=("0204",),
                                        # Philadelphia east of Broad Street from the Navy Yard to the Bucks County line,
                                        # Cheltenham, Abington and the Pennypack's head in Hatboro, and Bucks County from
                                        # Bensalem and Bristol up the river to Morrisville, Yardley and Washington
                                        # Crossing, with the Neshaminy from Chalfont down past Newtown and Tyler State Park
                                        bbox=(487000, 4414000, 524000, 4461000)),
        }),
    # Added 2026-11-19 ("add in smokey mountain NP and the surrounding areas as a new location too"). The whole of Great
    # Smoky Mountains National Park (its NPS boundary spans x 226.8-319.1 km, y 3923.7-3968.5 km in zone 17N) and the
    # trout country around it: Townsend, Wears Valley, Gatlinburg and Cosby on the Tennessee side; the Tellico, Bald
    # River and Citico Creek (Cherokee NF) to the south-west; Snowbird, Santeetlah, the Nantahala, Bryson City, Cherokee
    # and the Tuckasegee to the south; Cataloochee, Maggie Valley and Max Patch to the east. All of it is HU4 0601
    # except the Hiwassee side of the Unicoi and Snowbird mountains (0602). Drive times start from 30305 (Atlanta,
    # Buckhead), the user's answer when asked; the same home as North Georgia.
    # The outer edges were moved (by up to 6 km) so that no creek leaves the map and comes back in further down, where
    # it would start again from nothing: Waldens Creek (Wears Valley), Burningtown and Scott creeks (both stocked
    # trout water) and the Hiwassee are now inside or outside throughout. They also clear Cedar Cliff Lake on the
    # Tuckasegee. Tellico Lake still crosses the Tellico box's north edge (moving it below the lake would cut off the
    # lower half of Citico Creek); its dam is 30 km outside the map in any case.
    "smokies": dict(
        label="Great Smoky Mountains", crs=26917,
        sources=("nc_trout", "tn_trout", "grsm_trout", "ebci_trout", "tu_brook_trout", "grsm_falls",
                 "blri_roads", "ncdot_tims", "tdot_smartway", "grsm_roads", "cherokee_nf"),
        long_trail=("Appalachian Trail", "AT", r"Appalachian (National Scenic )?Trail"),
        home=dict(label="30305 Atlanta (Buckhead)", lon=-84.3850, lat=33.8317),
        ranges={
            "cades_cove": dict(label="Abrams Creek, Cades Cove, Little River & Twentymile", hu4=("0601",),
                               # Chilhowee and Calderwood east to Tremont and the Hazel Creek divide; Fontana Dam north
                               # past Walland and Wears Valley
                               bbox=(226000, 3922000, 262000, 3966000)),
            "le_conte": dict(label="Elkmont, Gatlinburg, Greenbrier, Deep Creek & the Oconaluftee", hu4=("0601",),
                             # Elkmont and Clingmans Dome east to Smokemont and Cherokee; Bryson City north to Pigeon Forge
                             bbox=(262000, 3922000, 298000, 3972000)),
            "cataloochee": dict(label="Raven Fork, Cosby, Big Creek, Cataloochee & Maggie Valley", hu4=("0601",),
                                # Straight Fork and Balsam Mountain east to Max Patch; Soco Gap and Waynesville north to
                                # Cosby and the Pigeon River gorge
                                bbox=(298000, 3922000, 324000, 3970000)),
            "tellico": dict(label="Tellico River, Bald River & Citico Creek", hu4=("0601", "0602"),
                            # Tellico Plains east to the North Carolina line; the Tellico headwaters north to Tellico Lake
                            bbox=(198000, 3901000, 226000, 3940000)),
            "snowbird": dict(label="Snowbird, Santeetlah & Joyce Kilmer", hu4=("0601", "0602"),
                             # the Snowbird backcountry, Santeetlah Creek and Lake, Robbinsville
                             bbox=(226000, 3901000, 250000, 3922000)),
            "nantahala": dict(label="Nantahala Lake, Gorge & Wesser", hu4=("0601", "0602"),
                              # the lake and its dam, the river below the powerhouse through the gorge to Wesser
                              bbox=(250000, 3886000, 272000, 3922000)),
            "tuckasegee": dict(label="Tuckasegee, Alarka & Dillsboro", hu4=("0601",),
                               # Bryson City's south side east through Dillsboro and Sylva to Cullowhee and Caney Fork;
                               # the east edge stops just short of Cedar Cliff Lake
                               bbox=(272000, 3898000, 308700, 3922000)),
        }),
    # ---- Built on the laptop (tools/worker/, WSL2) on e3eafdc and checked; moved here from NEW_AREAS on 2026-12-02
    # (the user's standing word: "Add when it passes").
    # The Blue Ridge escarpment from the Cullasaja Gorge, Highlands and Cashiers through Panthertown, Toxaway, Gorges
    # State Park, Pisgah, DuPont, Brevard, Saluda, the Green River and Hickory Nut Gorge, then north-east past Old Fort,
    # the Black Mountains, Linville Gorge, Wilson Creek and Grandfather to Boone, and on north to the Virginia line: western
    # Ashe with Jefferson and the South Fork New River's headwaters, the Tennessee line on the west. There it meets the
    # Lexington map's 3-hour oval (the user, 2026-11-30: "Stretch WNC north to meet"): the shared 25.5 km of edge is the
    # oval's own line, so the two touch without overlapping; re-fit this edge if that oval is redrawn. With the South
    # Carolina side (Jocassee Gorges, Table Rock, Caesars Head) and the South Mountains. 14,817 km2: NC 12,575, SC 2,028,
    # TN 214; 861 known falls. It meets the Smokies and North Georgia maps' boxes without overlapping them. Lake Jocassee
    # is inside whole and Lake Keowee outside: the two touch at Jocassee Dam (268 m), and the edge passes between them
    # there. Two long trails (the user, 2026-11-30: "both"): the Mountains-to-Sea Trail along the Parkway, and the
    # Appalachian Trail at the Roan.
    "w_nc": dict(
        label="Western North Carolina", outline="data/outlines/w_nc.geojson",
        # boxes from: .venv/bin/python scripts/box_layout.py data/outlines/w_nc.geojson 26917 28 32 38
        # (best: rows of 28 km, edge score 237.1; names from the NHD streams with the most length in each box)
        ranges={
            "saluda_tyger": dict(label="Upper Saluda, Tyger & Whitewater rivers, Jocassee Gorges",
                bbox=(268000, 3863000, 415000, 3883000)),
            "french_broad_head": dict(label="French Broad's headwaters, Davidson, Mills & Cullasaja rivers",
                bbox=(268000, 3883000, 356000, 3919000)),
            "green_pacolet": dict(label="Green, Pacolet & Hungry rivers, Saluda",
                bbox=(356000, 3883000, 439000, 3919000)),
            "swannanoa_broad": dict(label="Swannanoa, Broad & First Broad rivers, Hickory Nut Gorge",
                bbox=(305000, 3919000, 456000, 3942000)),
            "upper_catawba": dict(label="Upper Catawba, South Toe & Linville rivers, Black Mountains",
                bbox=(341000, 3942000, 456000, 3972000)),
            "toe_wilson": dict(label="North Toe & Cane rivers, Wilson Creek & Johns River",
                bbox=(365000, 3972000, 459000, 4001000)),
            "watauga_new": dict(label="Watauga & South Fork New rivers, Elk River, Boone",
                bbox=(380000, 4001000, 467000, 4029000)),
            "north_fork_new": dict(label="North Fork New River & Big Laurel Creek, western Ashe",
                bbox=(430000, 4029000, 465000, 4054000)),
        },
        long_trail=[("Mountains-to-Sea Trail", "MST", r"Mountains[- ]to[- ]Sea"),
                    ("Appalachian Trail", "AT", r"Appalachian (National Scenic )?Trail")],
        home=dict(label="30305 Atlanta (Buckhead)", lon=-84.3850, lat=33.8317)),
    # Kennedy Meadows to Mammoth: the Sierra from the Kern canyon above Kernville and Kennedy Meadows north through Sequoia
    # and Kings Canyon, the Kaweah forks (Three Rivers on the edge), the Tule forks, Pine Flat, Shaver, Huntington,
    # Mammoth Pool and Bass Lake, to Devils Postpile and Mammoth Lakes (37.72 N; June Lake, Crowley Lake and Yosemite out).
    # The east edge keeps to the foot of the range, 5 km or more from the Owens River and the Los Angeles Aqueduct; the
    # valley towns stay just outside. 15,934 km2, all California; 236 known falls.
    "s_sierra": dict(
        label="Southern Sierra Nevada", outline="data/outlines/s_sierra.geojson",
        # boxes from: .venv/bin/python scripts/box_layout.py data/outlines/s_sierra.geojson 26911 28 32 38
        # (best: rows of 28 km, edge score 221.5; names from the NHD streams with the most length in each box)
        ranges={
            "lower_kern": dict(label="Kern & South Fork Kern rivers, Deer & White rivers",
                bbox=(332000, 3958000, 409000, 3987000)),
            "tule_little_kern": dict(label="Tule River's forks, Little Kern & Fish Creek",
                bbox=(327000, 3987000, 409000, 4017000)),
            "kaweah_south": dict(label="South & East Fork Kaweah, Golden Trout Creek",
                bbox=(322000, 4017000, 404000, 4042000)),
            "kaweah_north": dict(label="Kaweah's Marble, Middle & North forks, upper Kern",
                bbox=(305000, 4042000, 403000, 4065000)),
            "kings_south": dict(label="Kings & South Fork Kings rivers, Bubbs Creek",
                bbox=(285000, 4065000, 394000, 4091000)),
            "kings_north": dict(label="North & Middle Fork Kings, Dinkey Creek, Evolution",
                bbox=(285000, 4091000, 386000, 4120000)),
            "san_joaquin_west": dict(label="San Joaquin River, Big, Kaiser & Chiquito creeks",
                bbox=(260000, 4120000, 318000, 4155000)),
            "mono_piute": dict(label="South Fork San Joaquin, Mono, Piute & McGee creeks",
                bbox=(318000, 4120000, 377000, 4155000)),
            "middle_fork_sj": dict(label="Middle Fork San Joaquin, Mammoth & Hot creeks",
                bbox=(286000, 4155000, 343000, 4176000)),
        },
        long_trail=("Pacific Crest Trail", "PCT", r"^PCT|Pacific Crest"),
        home=dict(label="90404 Santa Monica", lon=-118.4735, lat=34.0275)),
    # Mount Shasta, the McCloud, Burney, Hat Creek and Lassen: Weed, Mount Shasta, Dunsmuir, Castle Crags and the upper
    # Sacramento; the McCloud; Burney Falls, Lake Britton and the Pit; Fall River Mills, Hat Creek and Old Station;
    # Lassen Volcanic NP, Mineral, Battle, Mill and Deer creeks. Shasta Lake (3.7 km or more from the edge), Redding,
    # Whiskeytown and Lake Almanor stay out. 10,021 km2, all California; 66 known falls. The second northern California
    # map: built after feather_yuba.
    "shasta_lassen": dict(
        label="Mount Shasta, McCloud & Lassen", outline="data/outlines/shasta_lassen.geojson",
        # boxes from: .venv/bin/python scripts/box_layout.py data/outlines/shasta_lassen.geojson 26910 28 32 38
        # (best: rows of 38 km, edge score 141.6; names from the NHD streams with the most length in each box)
        ranges={
            "deer_mill": dict(label="Deer, Mill & Antelope creeks",
                bbox=(589000, 4433000, 651000, 4465000)),
            "battle_cow": dict(label="Battle & Cow creeks, Lassen's west side",
                bbox=(578000, 4465000, 651000, 4507000)),
            "mccloud_upper_sac": dict(label="McCloud & upper Sacramento rivers, Castle Crags",
                bbox=(534000, 4507000, 592000, 4569000)),
            "pit_burney_hat": dict(label="Pit River, Burney, Hat Creek & Fall River",
                bbox=(592000, 4507000, 651000, 4569000)),
            "shasta_north": dict(label="Mount Shasta's north side: Ash, Mud & Wagon creeks",
                bbox=(536000, 4569000, 601000, 4596000)),
        },
        long_trail=("Pacific Crest Trail", "PCT", r"^PCT|Pacific Crest"),
        home=dict(label="90404 Santa Monica", lon=-118.4735, lat=34.0275)),
    # The Columbia River Gorge on both banks (Camas and Troutdale to Hood River and Mosier; Stevenson, Carson, the Wind
    # and Little White Salmon in Washington), Mount Hood and the Hood River valley, the Sandy, Clackamas and Molalla,
    # Silver Falls and the Little North Santiam, the North Santiam with Detroit Lake, the South Santiam above Sweet Home
    # with Green Peter and Foster, and the McKenzie from Vida to Clear Lake; the edge follows the Cascade crest. Portland,
    # Salem, the Willamette Valley floor and Eugene stay out. 17,154 km2: OR 14,800, WA 2,354; 415 known falls.
    "or_cascades": dict(
        label="Columbia Gorge & the Oregon Cascades", outline="data/outlines/or_cascades.geojson",
        # boxes from: .venv/bin/python scripts/box_layout.py data/outlines/or_cascades.geojson 26910 28 32 38
        # (best: rows of 32 km, edge score 1,014.8; names from the NHD streams with the most length in each box)
        ranges={
            "mckenzie": dict(label="McKenzie River, Horse & Quartz creeks",
                bbox=(547000, 4866000, 605000, 4900000)),
            "south_santiam": dict(label="South & Middle Santiam, Quartzville Creek",
                bbox=(516000, 4900000, 566000, 4942000)),
            "santiam_pass": dict(label="North Santiam headwaters & Santiam Pass",
                bbox=(566000, 4900000, 617000, 4942000)),
            "north_santiam": dict(label="North Santiam, Little North Santiam & Breitenbush",
                bbox=(515000, 4942000, 618000, 4967000)),
            "molalla_clackamas": dict(label="Molalla, Abiqua & upper Clackamas",
                bbox=(514000, 4967000, 617000, 4994000)),
            "clackamas_salmon": dict(label="Clackamas, Salmon & White rivers, Eagle Creek",
                bbox=(516000, 4994000, 632000, 5024000)),
            "sandy_hood": dict(label="Sandy, Bull Run & Hood rivers",
                bbox=(536000, 5024000, 632000, 5049000)),
            "gorge_wa": dict(label="Columbia Gorge: Washougal, Wind & White Salmon rivers",
                bbox=(537000, 5049000, 632000, 5087000)),
        },
        long_trail=("Pacific Crest Trail", "PCT", r"^PCT|Pacific Crest"),
        home=dict(label="97205 Portland (downtown)", lon=-122.6866, lat=45.5190)),
    # ---- Built on the laptop (tools/worker/, WSL2) and checked; moved here from NEW_AREAS on 2026-12-02 (the user's
    # standing word: "Add when it passes").
    # The Feather, Yuba and American rivers, Chico to Truckee: Big Chico and Butte creeks, Lake Oroville (whole, with the
    # Thermalito pools), Feather Falls, the Middle Fork Feather, the Lakes Basin, the North, Middle and South Yuba, the Bear,
    # the American's forks from Auburn up to the crest west of Lake Tahoe, the Rubicon and the South Fork at Coloma. Folsom
    # Lake, Lake Tahoe, Sierra Valley and Lake Davis stay out. 15,346 km2, all California; 64 known falls, 11 swimming
    # holes (the most of any part of northern California).
    "feather_yuba": dict(
        label="Feather, Yuba & American rivers", outline="data/outlines/feather_yuba.geojson",
        # boxes from: .venv/bin/python scripts/box_layout.py data/outlines/feather_yuba.geojson 26910 28 32 38
        # (best: rows of 28 km, edge score 229.5; names from the NHD streams with the most length in each box)
        ranges={
            "south_fork_american": dict(label="South Fork American River, Weber & Silver creeks",
                bbox=(672000, 4280000, 744000, 4302000)),
            "rubicon_middle_fork": dict(label="Rubicon, Middle Fork American & Bear rivers",
                bbox=(627000, 4302000, 745000, 4330000)),
            "north_fork_american": dict(label="North Fork American River, Deer Creek & the lower Yuba",
                bbox=(611000, 4330000, 744000, 4352000)),
            "feather_oroville": dict(label="Feather River's forks, Lake Oroville & the Honcut creeks",
                bbox=(593000, 4352000, 669000, 4402000)),
            "yuba_forks": dict(label="North, Middle & South Yuba rivers, Canyon Creek",
                bbox=(669000, 4352000, 744000, 4402000)),
            "middle_fork_feather": dict(label="Middle Fork Feather, Big Chico & Butte creeks",
                bbox=(596000, 4402000, 725000, 4428000)),
        },
        long_trail=("Pacific Crest Trail", "PCT", r"^PCT|Pacific Crest"),
        home=dict(label="90404 Santa Monica", lon=-118.4735, lat=34.0275)),
    # ---- Built on the laptop (tools/worker/, WSL2) and checked; moved here from NEW_AREAS on 2026-12-03 (the user's
    # standing word: "Add when it passes").
    # Central Pennsylvania's limestone and freestone trout country (the user, 2026-12-02: "spruce creek in PA and rock run
    # in loyal sock PA", then "i want one map but i want a larger area around spruce creek and a larger area around rock
    # run", then "fill in this gap" and "add in this cluster of good streams", and "Driftwood Branch,Bennett
    # Branch,Sinnemahoning Portage,Genesee headwaters"): 48 whole HUC10 watersheds (WBD), so the edge follows the divides,
    # clipped to Pennsylvania where the Genesee leaves for New York. Around Spruce Creek: the Little Juniata, Shaver,
    # Standing Stone, Kishacoquillas, the Frankstown Branch below Hollidaysburg (Canoe Creek), the Juniata below
    # Huntingdon with Raystown Lake and Great Trough Creek (the gap between them filled), Moshannon Creek (Black
    # Moshannon); State College's Spring Creek, Penns, Fishing, Beech, Buffalo and White Deer creeks and the West Branch
    # from Lock Haven to Muncy; around Rock Run (Lycoming Creek, Loyalsock State Forest): Lycoming, Loyalsock and Muncy
    # creeks, all of Pine Creek with its gorge (Babb, Marsh, the West Branch), Kettle Creek with Kettle Creek SP and lower
    # Kettle Creek (Paddy and Cooks runs), the Sinnemahoning: the First Fork, Driftwood Branch, Bennett Branch (Parker
    # Dam), Sinnemahoning Portage and Sinnemahoning Creek (Wykoff Run), the Genesee River's headwaters, Young Womans
    # Creek, and Fishing and Huntington creeks with Ricketts Glen. Left out for little trout water: Altoona's Beaverdam
    # and upper Frankstown branches. 20,142 km2 (7,777 sq mi); 2,145 mi of PFBC Class A wild trout streams; 32 named falls
    # (GNIS; 23 at Ricketts Glen)
    "central_pa": dict(
        label="Central Pennsylvania: Spruce Creek to Rock Run & Ricketts Glen", outline="data/outlines/central_pa.geojson",
        crs=26918,
        # boxes from: .venv/bin/python scripts/box_layout.py data/outlines/central_pa.geojson 26918 28 32 38
        # (best: rows of 32 km, edge score 321.2; names from the NHD streams with the most length in each box)
        ranges={
            "raystown_juniata": dict(label="Raystown Lake, Great Trough Creek & the Juniata below Huntingdon",
                bbox=(211000, 4441000, 277000, 4482000)),
            "little_juniata": dict(label="Spruce Creek, Little Juniata, Frankstown Branch, Standing Stone & Kishacoquillas creeks",
                bbox=(203000, 4482000, 296000, 4508000)),
            "penns_spring": dict(label="Penns, Spring & Sinking creeks, State College",
                bbox=(206000, 4508000, 353000, 4531000)),
            "moshannon_bennett": dict(label="Moshannon & Black Moshannon, the Bennett Branch, Parker Dam & Beech Creek",
                bbox=(186000, 4531000, 260000, 4574000)),
            "fishing_white_deer": dict(label="Fishing, Bald Eagle, Buffalo & White Deer creeks, the West Branch at Lock Haven",
                bbox=(260000, 4531000, 335000, 4574000)),
            "muncy_huntington": dict(label="Muncy, Fishing & Huntington creeks, Ricketts Glen, the West Branch at Williamsport",
                bbox=(335000, 4531000, 409000, 4574000)),
            "kettle_sinnemahoning": dict(label="Kettle Creek, the Driftwood, Bennett & First Fork Sinnemahoning",
                bbox=(189000, 4574000, 299000, 4608000)),
            "loyalsock_lycoming": dict(label="Loyalsock & Lycoming creeks, Rock Run, Mill & Muncy creeks",
                bbox=(299000, 4574000, 410000, 4608000)),
            "portage_upper_kettle": dict(label="Sinnemahoning Portage, Freeman Run, the West Branch of Pine Creek & Lyman Run",
                bbox=(207000, 4608000, 294000, 4631000)),
            "pine_creek_gorge": dict(label="Pine Creek gorge, Babb, Marsh & Stony Fork creeks",
                bbox=(294000, 4608000, 381000, 4631000)),
            "upper_pine_genesee": dict(label="Upper Pine Creek & the Genesee River's headwaters",
                bbox=(252000, 4631000, 314000, 4657000)),
        },
        long_trail=[("Mid-State Trail", "MST", r"^Mid[- ]State Trail"),
                    ("Loyalsock Trail", "LT", r"^Loyalsock Trail")],
        home=dict(label="19063 Media", lon=-75.3880, lat=39.9172)),
}

# ---- Archived areas (2026-11-30). The user: "archive everything to do with the Adirondacks for now, i dont want them
# taking up space on our 1GB that can be used for other things. in all future builds dont do any testing or anything
# else to do with the adirondacks". Their entries are kept as they were, outside AREAS: every step, driver, check and
# page reads AREAS, so nothing builds, tests, lists or publishes them, and AREA=<one of them> stops below with a message.
# Their data and maps were moved to the external drive. To bring one back, move its entry into AREAS (and its data
# back from the drive).
ARCHIVED_AREAS = {
    # ---- The Adirondack Park, added 2026-11-19 ("add in the adirondacks park as a new location too"): the whole park
    # inside the Blue Line (OSM relation 1695394 from the Adirondack Park Agency: 23,560 km2, x 474.2-635.8 km,
    # y 4766.7-4970.1 km in zone 18N). One map of it would be about 150 MB (over GitHub's 100 MB file limit and too
    # heavy for a phone), so it is four areas, one map each, linked by the "Go to" menus. Each map's hydrology ends at
    # its edge, so the lines between them (and the outer edges) were placed to cut no lake of 1 km2 or more and to cross
    # each river and named creek once (a lake cut there drains out through the edge; a creek that leaves and comes back
    # starts again from nothing): Long Lake, the Raquette from Long Lake past its bend at Axton to Tupper Lake,
    # Stillwater, Raquette and Blue Mountain lakes are in the northwest map, the Saranac lakes in the High Peaks map,
    # Indian Lake and the Hudson below Newcomb in the southeast, the Black River from Forestport to Lyons Falls in the
    # southwest. Left as they are: Round Pond (0.9 km2, by Long Lake) and Square Pond (0.9 km2, St. Regis Canoe Area)
    # lie across a line between maps, and a few creeks leave and come back near outer edges outside the park (the
    # Salmon at Plattsburgh, the Little River, Halfway Brook, Kennyetto Creek). Boxes inside one map may cut lakes:
    # 03b routes them as one surface. The scripts that placed the lines are described in MULTI_AREA_LOG.md.
    # Drive times start from 05753 Middlebury, the user's nearest home (Central Vermont's), as the Smokies start from
    # Atlanta. Sources: NYSDEC trout streams, trout (T) / (TS) water classes and fishing access (ny_trout), the brook
    # trout patches, and the Forest Preserve's wilderness, primitive and canoe areas, where bikes aren't allowed
    # (nys_forest_preserve). Long trail: the Northville-Placid Trail. Road closures: 511NY needs a key, so none.
    # Hidden since 2026-11-20 (user: "hide the adks on the map for now dont get rid of the code or delete anything just
    # hide anywhere it is displayed on the website"): the four maps are kept, built and published as before, but no
    # page lists or links them. Take hidden=True out of all four to show them again.
    "adk_high_peaks": dict(
        label="Adirondacks: High Peaks & Lake Placid", crs=26918, hidden=True, water_temp_group="adirondack",
        min_relief=50,     # the Champlain valley and the northern plains are gentle; the peaks pass any test
        sources=("ny_trout", "tu_brook_trout", "nys_forest_preserve"),
        long_trail=("Northville-Placid Trail", "NPT", r"^Northville.?Placid"),
        home=dict(label="05753 Middlebury", lon=-73.1673, lat=44.0153),
        ranges={
            "high_peaks": dict(label="High Peaks, Keene Valley, Newcomb & the Cold River", hu4=("0202", "0429", "0430"),
                               bbox=(556800, 4866100, 610500, 4898000)),
            "boquet": dict(label="Boquet, Elizabethtown, Moriah & Port Henry", hu4=("0202", "0430"),
                           bbox=(610500, 4866100, 637500, 4898000)),
            "saranac": dict(label="Saranac Lakes, Lake Placid, Keene & Jay", hu4=("0429", "0430"),
                            bbox=(550400, 4898000, 609400, 4914000)),
            "wilmington": dict(label="St. Regis Lakes, Whiteface, Wilmington & Au Sable Forks", hu4=("0429", "0430"),
                               bbox=(544400, 4914000, 609400, 4938000)),
            "champlain": dict(label="Ausable Chasm, Keeseville, Willsboro & Westport", hu4=("0430",),
                              bbox=(609400, 4898000, 637500, 4944700)),
            "chateaugay": dict(label="Meacham, Loon Lake, the Chateaugay Lakes & Chazy Lake", hu4=("0429", "0430"),
                               bbox=(544400, 4938000, 609400, 4971500)),
        }),
    "adk_northwest": dict(
        label="Adirondacks: Long Lake, Tupper & Cranberry", crs=26918, min_relief=50, hidden=True, water_temp_group="adirondack",
        sources=("ny_trout", "tu_brook_trout", "nys_forest_preserve"),
        long_trail=("Northville-Placid Trail", "NPT", r"^Northville.?Placid"),
        home=dict(label="05753 Middlebury", lon=-73.1673, lat=44.0153),
        ranges={
            "beaver": dict(label="Stillwater, Beaver River, Cranberry Lake & Five Ponds", hu4=("0414", "0429"),
                           bbox=(471600, 4850200, 522000, 4898000)),
            "long_lake": dict(label="Raquette Lake, Blue Mountain Lake, Long Lake & Little Tupper",
                              hu4=("0202", "0414", "0429", "0430"), bbox=(522000, 4848800, 556800, 4898000)),
            "tupper": dict(label="Tupper Lake's north side, Piercefield, Massawepie & Newton Falls", hu4=("0429", "0430"),
                           bbox=(481000, 4898000, 550400, 4914000)),
            "st_regis": dict(label="Carry Falls, the Raquette reservoirs & the St. Regis", hu4=("0429",),
                             bbox=(491000, 4914000, 544400, 4934000)),
            "lake_ozonia": dict(label="Lake Ozonia, the Deer and Little Salmon rivers", hu4=("0429",),
                                bbox=(505600, 4934000, 544400, 4960000)),
        }),
    "adk_southwest": dict(
        label="Adirondacks: Old Forge & West Canada Lakes", crs=26918, min_relief=50, hidden=True, water_temp_group="adirondack",
        sources=("ny_trout", "tu_brook_trout", "nys_forest_preserve"),
        long_trail=("Northville-Placid Trail", "NPT", r"^Northville.?Placid"),
        home=dict(label="05753 Middlebury", lon=-73.1673, lat=44.0153),
        ranges={
            "moose": dict(label="Old Forge, the Fulton Chain, Moose River Plains & Lyons Falls",
                          hu4=("0202", "0414", "0429"), bbox=(463000, 4812700, 522000, 4850200)),
            "west_canada_lakes": dict(label="West Canada Lakes, Cedar Lakes & Sagamore", hu4=("0202", "0414", "0429"),
                                      bbox=(522000, 4818000, 539300, 4848800)),
            "west_canada": dict(label="West Canada Creek, Hinckley & Forestport", hu4=("0202", "0414"),
                                bbox=(479800, 4775500, 522000, 4812700)),
            "speculator": dict(label="Piseco, Speculator, Caroga & the West Branch Sacandaga", hu4=("0202", "0414"),
                               bbox=(522000, 4765000, 556400, 4818000)),
        }),
    "adk_southeast": dict(
        label="Adirondacks: Hudson, Indian Lake & Lake George", crs=26918, min_relief=50, hidden=True, water_temp_group="adirondack",
        sources=("ny_trout", "tu_brook_trout", "nys_forest_preserve"),
        long_trail=("Northville-Placid Trail", "NPT", r"^Northville.?Placid"),
        home=dict(label="05753 Middlebury", lon=-73.1673, lat=44.0153),
        ranges={
            "indian_lake": dict(label="Indian Lake, Cedar River, North Creek & Gore Mountain", hu4=("0202", "0429"),
                                bbox=(539300, 4818000, 594000, 4848800)),
            "minerva": dict(label="Hudson Gorge, Minerva & the Essex Chain", hu4=("0202",),
                            bbox=(556800, 4848800, 594000, 4866100)),
            "siamese": dict(label="Siamese Ponds, Wells & Stony Creek", hu4=("0202",),
                            bbox=(556400, 4800000, 594000, 4818000)),
            "sacandaga": dict(label="Great Sacandaga Lake, Northville & Lake Luzerne", hu4=("0202", "0430"),
                              bbox=(556400, 4766800, 605000, 4800000)),
            "lake_george": dict(label="Lake George, Schroon Lake, Brant Lake & Pharaoh", hu4=("0202", "0430"),
                                bbox=(594000, 4800000, 640500, 4866100)),
        }),
}

# ---- New areas (2026-11-30): outlines the user approved, not built yet. Their entries wait here, outside AREAS: every
# step, driver, check and page reads AREAS, and none of them has a map yet. AREA=<one of them> builds it (below it joins
# AREAS for that build); once its first build is checked, its entry moves into AREAS like the others. Each outline
# (data/outlines/<key>.geojson) holds the most known falls, swimming holes and trout water for a map of sensible size;
# no edge cuts a lake or reservoir of 0.5 km2 or more, and the big rivers cross the edges rather than run along them
# (the proposals, with pictures and counts: new-areas/ in the overview session's notes). The user's answers, relayed by
# the overview session: Western NC and the southern Sierra "Full maps" (a small test box first: tests/new_areas.json);
# northern California "Both, as two maps" (the Feather–Yuba–American foothills now, Shasta–Lassen later); Oregon "Add
# the McKenzie", keeping the Washington side of the Gorge. Homes: the overview's defaults, which the user may change.
# The outlines are 10,000-17,000 km2: past what one box holds (derive.py's MAX_BOX_KM2), so their range boxes come from
# box_layout.py, as Lexington's do, before the first build. w_nc, s_sierra, shasta_lassen and or_cascades moved into
# AREAS on 2026-12-02, their first builds checked, and feather_yuba after them the same day;
# central_pa on 2026-12-03 (built on the laptop): none waits here now.
NEW_AREAS = {
    # The western Kenai Peninsula (the user, 2026-12-02: "i also want to add another location around the town of soldatna
    # in AK", "Kenai + Kasilof + south"; docs/alaska-soldotna.md): 17 whole HUC10 watersheds, so the edge follows the
    # divides: the Kenai River basin, the Kasilof with Tustumena Lake, and the Ninilchik, Deep Creek and Anchor rivers.
    # 9,217 km2 (3,559 sq mi). The first Alaska map: derive.py's in_alaska() and the sources it names. No long trail:
    # OpenStreetMap has no route relation for the Resurrection Pass Trail (2026-12-03). Home: the user's "Soldotna"
    "kenai": dict(
        label="Kenai Peninsula: Soldotna, the Kenai & Kasilof", outline="data/outlines/kenai.geojson", crs=26905,
        # boxes from: .venv/bin/python scripts/box_layout.py data/outlines/kenai.geojson 26905 28 32 38
        # (best: rows of 28 km, edge score 191.4; names from the NHD streams with the most length in each box)
        ranges={
            "anchor": dict(label="Anchor River & its North Fork", bbox=(560000, 6612000, 606000, 6633000)),
            "deep_creek": dict(label="Deep Creek & Clam Creek", bbox=(563000, 6633000, 674000, 6657000)),
            "kasilof_tustumena": dict(label="Kasilof River, Tustumena Lake, Crooked Creek & the Ninilchik",
                bbox=(569000, 6657000, 646000, 6691000)),
            "killey_snow": dict(label="Killey River, Benjamin Creek & the South Fork Snow River",
                bbox=(646000, 6657000, 723000, 6691000)),
            "lower_kenai": dict(label="Lower Kenai River, Soldotna, Funny River & Skilak Lake",
                bbox=(587000, 6691000, 659000, 6718000)),
            "upper_kenai": dict(label="Upper Kenai River, Kenai Lake, Russian River & Quartz Creek",
                bbox=(659000, 6691000, 731000, 6718000)),
            "moose_quartz": dict(label="Moose River, Juneau Creek & the northern drainages",
                bbox=(588000, 6718000, 731000, 6744000)),
        },
        home=dict(label="99669 Soldotna", lon=-151.0583, lat=60.4878)),
}

# Areas kept outside this file (2026-11-23): AREAS_FILE names a JSON file of more entries in the same form, for the
# new-area tests (new_area_test.sh), which build a place in a scratch copy without editing anything here. An entry
# there never replaces one here; nothing outside such a run sees it (publish_site.sh lists only the areas above).
if os.environ.get("AREAS_FILE"):
    import json as _json
    with open(os.environ["AREAS_FILE"]) as _f:
        for _k, _v in _json.load(_f).items():
            AREAS.setdefault(_k, _v)

AREA = os.environ.get("AREA", "la")
if AREA in ARCHIVED_AREAS:
    raise SystemExit(f"AREA={AREA}: archived since 2026-11-30 (config.py's ARCHIVED_AREAS, the user's word): nothing is "
                     "built, tested or published for it")
if AREA in NEW_AREAS and AREA not in AREAS:     # a new area's own build (see NEW_AREAS above)
    AREAS[AREA] = NEW_AREAS[AREA]
if AREA not in AREAS:
    raise SystemExit(f"AREA={AREA!r} is not one of {', '.join(AREAS)}")


def _worked_out(area):
    """What 00_area.py worked out for the area (data/derived/<area>/_shared/area.json); {} before it has run."""
    import json
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "derived", area, "_shared",
                     "area.json")
    try:
        with open(p) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


WORKED_OUT = _worked_out(AREA)
A = dict(AREAS[AREA])
for _k in ("crs", "ranges"):
    if _k in A:
        continue
    if _k in WORKED_OUT:
        A[_k] = WORKED_OUT[_k]
    elif os.environ.get("AREA_SETUP"):      # 00_area.py itself, about to work them out: placeholders it doesn't read
        A[_k] = None if _k == "crs" else {AREA: dict(label=A["label"], hu4=(), bbox=(0, 0, 1, 1))}
    else:
        raise SystemExit(f"AREA={AREA}: config.py gives no {_k} and none is worked out yet: run 00_area.py first "
                         f"(run_base.sh does)")
if "ranges" not in AREAS[AREA]:
    A["ranges"] = {k: dict(label=r["label"], hu4=tuple(r.get("hu4", ())), bbox=tuple(r["bbox"]))
                   for k, r in A["ranges"].items()}
else:                                       # boxes laid by hand: a box without hu4 takes the worked-out one
    _dr = WORKED_OUT.get("ranges", {})
    if any("hu4" not in r for r in A["ranges"].values()):
        A["ranges"] = {k: (r if "hu4" in r else dict(r, hu4=tuple(_dr.get(k, {}).get("hu4", ()))))
                       for k, r in A["ranges"].items()}
if "sources" not in A:
    A["sources"] = tuple(WORKED_OUT.get("sources", ()))
# the states the area reaches into (derive.states; only clip_state's where the area stops at a state line); () until
# 00_area.py has run. The 12 maps of 2026-11-22 keep their own per-area tables (sources.HAND) until B2.
AREA_STATES = tuple(WORKED_OUT.get("states", ()))
AREA_LABEL = A["label"]
EPSG = A["crs"]
CRS = f"EPSG:{EPSG}"
HOME = A["home"]
REGIONS = A["ranges"]
SOURCES = frozenset(A.get("sources", ()))
ELEV_BAND = A.get("elev_band")
ARTIFICIAL_PATH = A.get("artificial_path", "perennial")
MIN_RELIEF_M = A.get("min_relief", 100)
# the long-distance trails: LONG_TRAILS a list of (name, ref, pattern), empty where there is none (an AREAS_FILE entry's
# one trail comes as a JSON list of three strings); LONG_TRAIL the first of them, or None; LONG_TRAIL_NAME the layer's
# name (the names joined with " & " where there are several)
_lt = A.get("long_trail")
LONG_TRAILS = ([] if not _lt else [tuple(_lt)] if isinstance(_lt[0], str) else [tuple(t) for t in _lt])
LONG_TRAIL = LONG_TRAILS[0] if LONG_TRAILS else None
LONG_TRAIL_NAME = " & ".join(t[0] for t in LONG_TRAILS) if LONG_TRAILS else None
# the group name for basins too small to be named drainages (05c_drainages.py, 06_map.py)
MINOR = A.get("minor_label", "Minor drainages")


def has(source):
    """True if this area has the named area-specific data source (see AREAS)."""
    return source in SOURCES


REGION = os.environ.get("REGION", next(iter(REGIONS)))
if REGION not in REGIONS:
    raise SystemExit(f"REGION={REGION!r} is not a range of AREA={AREA} ({', '.join(REGIONS)})")
LABEL = REGIONS[REGION]["label"]
HU4 = REGIONS[REGION]["hu4"]
XMIN, YMIN, XMAX, YMAX = REGIONS[REGION]["bbox"]

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NATIONAL = f"{ROOT}/data/raw/_national"         # NHD HU4 downloads, PRISM: reused by every area
RAW_ROOT = f"{ROOT}/data/raw/{AREA}"
DERIVED_ROOT = f"{ROOT}/data/derived/{AREA}"
SHARED = f"{RAW_ROOT}/_shared"                  # shared by this area's ranges (trails, roads, flow, wilderness, ...)
SHARED_DERIVED = f"{DERIVED_ROOT}/_shared"
MAP_OUT = f"{ROOT}/output/{AREA}"               # combined map + exports


def raw_dir(r):
    return f"{RAW_ROOT}/{r}"


def derived_dir(r):
    return f"{DERIVED_ROOT}/{r}"


def out_dir(r):
    return f"{MAP_OUT}/{r}"


RAW, DERIVED, OUT = raw_dir(REGION), derived_dir(REGION), out_dir(REGION)
for d in (NATIONAL, SHARED, SHARED_DERIVED, RAW, DERIVED, OUT):
    os.makedirs(d, exist_ok=True)

# Every pipeline step records, when it ends, which committed code made which of the area's files (build_stamp.py:
# output/<area>/build_stamp.json, which the publish gate reads); nothing it does changes what the step makes
import build_stamp as _build_stamp
_build_stamp.start(AREA, os.environ.get("REGION"))
