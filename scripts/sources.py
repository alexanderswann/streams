"""The data sources that exist only for some places, and where each one covers (2026-11-23).

Every other source the pipeline reads is national (3DEP, NHD, NHDPlus, WBD, PRISM, WQP, NLCD, Sentinel-2, NIFC, PAD-US,
OSM, iNaturalist, GBIF, GNIS by state). A source here is on for an area when the area's outline meets its coverage:
  states  the area reaches into one of these states (derive.states: the TIGER state outlines, a sliver of 0.1 km2 counts)
  boxes   and, where given, the outline meets one of these lon/lat rectangles (w, s, e, n): a park, a county, a forest,
          a trail corridor or one lake. They are rough and drawn generously: a source switched on where it has
          nothing finds nothing, one switched off loses its data. The source registry (B13) replaces them with the
          units' own outlines.
  dry_summer  and the area's median July-September precipitation (PRISM normals, derive.summer_precip_mm) is under
          DRY_SUMMER_MM: late_summer_green, Sentinel-2's late-summer greenness, which finds creeks the flow model
          rates flowing that are bare, so near-certainly dry, in summer. Only where summer drought browns the slopes:
          in the humid areas every channel is green then and the test changed nothing (measured 2026-11-20). The 13
          maps of 2026-12-03 split at 4.2 in (Jackson) and 12.4 in (Lexington, central Vermont, NE Connecticut); an
          area outside PRISM's grid (Alaska) runs the test
00_area.py works out each area's list (derive.sources) and writes it to data/derived/<area>/_shared/area.json; config.py
reads every area's sources from there. No area lists them by hand: until 2026-12-03 the 12 maps of 2026-11-22 kept
their typed lists and the per-area tables in HAND (the states whose GNIS falls 02f reads, the depth-survey adapters, the
states whose lake lists lakesources.py reads), so north Georgia's North Carolina and Tennessee slivers never got those
states' trout data or lake lists.
"""

# ---- area-specific sources: name -> what it is, the steps that read it, its coverage ----
_EBTJV = ("ME", "NH", "VT", "MA", "CT", "RI", "NY", "NJ", "PA", "DE", "MD", "VA", "WV", "NC", "SC", "GA", "TN", "KY", "OH")
SOURCES = {
    "cdfw_pad": dict(what="CDFW Passage Assessment Database natural barriers", steps="05_score", states=("CA",)),
    "tnc_flows": dict(what="The Nature Conservancy's California Natural Flows model", steps="02b, 05b", states=("CA",)),
    # (cdfw_trout, or_trout, wa_trout and id_trout also switch on StreamNet's salmon and steelhead streams, which
    # CalFish and the three agencies compile: troutdata.py's _streamnet, for the species filter)
    "cdfw_trout": dict(what="CDFW trout surveys, stocking and Wild / Heritage Trout Waters", steps="11_context",
                       states=("CA",)),
    "cal_fire": dict(what="CAL FIRE historic fire perimeters", steps="11_context", states=("CA",)),
    "cpad": dict(what="California Protected Areas Database access", steps="11_context", states=("CA",)),
    "cdec": dict(what="CDEC gauges", steps="11_context", states=("CA",)),
    "ca_closures": dict(what="Caltrans and county road closures", steps="07_road_closures", states=("CA",)),
    "pct": dict(what="the Pacific Crest Trail layer (no step tests it: 02c_pct.py runs where config gives long_trail)",
                steps="", states=("CA", "OR", "WA")),
    "la_trail_layers": dict(what="NPS Santa Monica Mountains, State Parks and LA County Eaton Fire trail layers",
                            steps="02d, 02e", states=("CA",), boxes=((-119.10, 33.70, -117.60, 34.85),)),
    "late_summer_green": dict(what="Sentinel-2 greenness along each channel in late summer", steps="02g, 05b",
                              dry_summer=True),
    "ct_trout": dict(what="Connecticut DEEP trout surveys, stocking and trout waters", steps="troutdata", states=("CT",)),
    "vt_trout": dict(what="Vermont F&W trout data and Master Angler catches", steps="troutdata", states=("VT",)),
    "va_trout": dict(what="Virginia DWR trout data", steps="troutdata", states=("VA",)),
    "ga_trout": dict(what="Georgia DNR trout data", steps="troutdata", states=("GA",)),
    "wy_trout": dict(what="Wyoming Game & Fish trout data", steps="troutdata", states=("WY",)),
    "pa_trout": dict(what="PFBC trout data", steps="troutdata", states=("PA",)),
    "de_trout": dict(what="Delaware DNREC trout data", steps="troutdata", states=("DE",)),
    # (2026-12-03: the states the maps reach into whose stocking no source read; each agency's per-water stocking)
    "wv_trout": dict(what="WVDNR's trout distribution, stocked trout streams, daily stocking list and 1975-80 stream rating", steps="troutdata", states=("WV",)),
    "va_springs": dict(what="Virginia DEQ's springs and the flow measured at them (the cards' stream type)", steps="12b_facts", states=("VA",)),
    "wv_springs": dict(what="West Virginia DEP's karst springs with their flow (the cards' stream type)", steps="12b_facts", states=("WV",)),
    "ma_trout": dict(what="MassWildlife's coldwater fisheries resources and trout stocking report", steps="troutdata", states=("MA",)),
    "ri_trout": dict(what="RIDEM's trout-stocked rivers", steps="troutdata", states=("RI",)),
    "md_trout": dict(what="Maryland's trout waters (MDE uses, DNR wild trout watersheds and areas) and stockings", steps="troutdata", states=("MD",)),
    "sc_trout": dict(what="SCDNR's weekly trout stocking summary and SC's trout water classes", steps="troutdata",
                     states=("SC",)),
    "nj_trout": dict(what="NJ Fish & Wildlife's wild trout streams, trout water classes and stocking", steps="troutdata",
                     states=("NJ",)),
    "mt_trout": dict(what="Montana FWP's fish stocking records", steps="troutdata", states=("MT",)),
    "ut_trout": dict(what="Utah DWR's fish stocking report", steps="troutdata", states=("UT",)),
    "nv_trout": dict(what="NDOW's stocking updates", steps="troutdata", states=("NV",)),
    "nm_trout": dict(what="NMDGF's stocked and wild fishing streams", steps="troutdata", states=("NM",)),
    "az_trout": dict(what="AZGFD's stocked fishing waters", steps="troutdata", states=("AZ",)),
    "nh_trout": dict(what="NH Fish and Game's stocking report", steps="troutdata", states=("NH",)),
    "ky_trout": dict(what="KDFWR's fish stocking maps", steps="troutdata", states=("KY",)),
    "co_trout": dict(what="CPW's Fishing Atlas stocked waters and weekly trout stocking report", steps="troutdata",
                     states=("CO",)),
    "id_trout": dict(what="Idaho Fish & Game's Yellowstone cutthroat trout streams (StreamNet), Idaho DEQ's spawning streams", steps="troutdata",
                     states=("ID",)),
    "nc_trout": dict(what="North Carolina WRC's mountain trout waters", steps="troutdata", states=("NC",)),
    "tn_trout": dict(what="Tennessee WRA's stocking sites and fish samples", steps="troutdata", states=("TN",)),
    "ny_trout": dict(what="New York DEC trout streams and classes", steps="troutdata", states=("NY",),
                     terms="DEC ArcGIS: secondary distribution not allowed; the user asked DEC for permission "
                           "(2026-11-22), the Adirondack pages keep the layers meanwhile"),
    # Great Smoky Mountains National Park (83.04-84.02 W, 35.43-35.79 N)
    "grsm_trout": dict(what="Great Smoky Mountains NP's trout distribution", steps="troutdata",
                       boxes=((-84.05, 35.40, -83.00, 35.82),)),
    "grsm_falls": dict(what="Great Smoky Mountains NP's waterfalls layer", steps="02f",
                       boxes=((-84.05, 35.40, -83.00, 35.82),)),
    "grsm_roads": dict(what="Great Smoky Mountains NP road closures", steps="07_road_closures",
                       boxes=((-84.05, 35.40, -83.00, 35.82),)),
    # the Qualla Boundary at Cherokee and the Snowbird tract
    "ebci_trout": dict(what="the Eastern Band of Cherokee's tribal fishing zones", steps="troutdata", states=("NC",),
                       boxes=((-83.45, 35.38, -83.15, 35.62), (-83.92, 35.26, -83.76, 35.38))),
    "or_trout": dict(what="Oregon Department of Fish and Wildlife's Fish Habitat Distribution (the trout species)",
                     steps="troutdata", states=("OR",)),
    "wa_trout": dict(what="Washington Department of Fish and Wildlife's statewide fish distribution (SWIFD), the trout species",
                     steps="troutdata", states=("WA",)),
    "edna": dict(what="USFS Aquatic eDNAtlas (eDNA samples: each salmonid and char found or not)", steps="troutdata",
                 states=tuple("AL AZ AR CA CO CT DE FL GA ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY "
                              "NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split())),
    "wsr": dict(what="National Wild and Scenic River segments, and the scenic rivers of South Carolina and Tennessee", steps="troutdata",
                states=("CA", "OR", "WA", "ID", "WY", "AK", "SC", "TN")),
    "tu_brook_trout": dict(what="EBTJV's brook trout patches of 2024, and Trout Unlimited's of the edition before (the eastern brook trout's range)",
                           steps="troutdata", states=_EBTJV),
    # Grand Teton National Park; Teton County, Wyoming
    "grte_roads": dict(what="Grand Teton NP road status", steps="07_road_closures", states=("WY",),
                       boxes=((-110.97, 43.52, -110.40, 44.12),)),
    "teton_county": dict(what="Teton County, Wyoming road closures", steps="07_road_closures", states=("WY",),
                         boxes=((-111.06, 43.20, -109.90, 44.67),)),
    "gdot_511": dict(what="Georgia DOT 511 closures", steps="07_road_closures", states=("GA",)),
    "vdot_511": dict(what="Virginia DOT 511 closures", steps="07_road_closures", states=("VA",)),
    "id_511": dict(what="Idaho 511 closures", steps="07_road_closures", states=("ID",)),
    "ncdot_tims": dict(what="North Carolina DOT TIMS closures", steps="07_road_closures", states=("NC",)),
    "tdot_smartway": dict(what="Tennessee DOT SmartWay closures", steps="07_road_closures", states=("TN",)),
    "ne_compass": dict(what="New England Compass (511) closures for Maine, New Hampshire and Vermont",
                       steps="07_road_closures", states=("ME", "NH", "VT")),
    # the Blue Ridge Parkway, Rockfish Gap to Cherokee: its Virginia and North Carolina stretches
    "blri_roads": dict(what="Blue Ridge Parkway closures (milepost sections)", steps="07_road_closures",
                       boxes=((-80.95, 36.54, -78.80, 38.06), (-83.36, 35.40, -80.88, 36.62))),
    # the Cherokee National Forest, Tennessee's side of the southern Appalachians
    "cherokee_nf": dict(what="Cherokee National Forest road closures", steps="07_road_closures", states=("TN",),
                        boxes=((-85.00, 34.98, -81.65, 36.62),)),
    # New York's Forest Preserve: the Adirondack and Catskill parks
    "nys_forest_preserve": dict(what="New York DEC lands (Forest Preserve, no-bike areas)", steps="geomatch",
                                states=("NY",), boxes=((-75.45, 43.00, -73.25, 44.90), (-74.80, 41.75, -74.00, 42.40)),
                                terms="DEC ArcGIS: secondary distribution not allowed; the user asked DEC for permission "
                                      "(2026-11-22)"),
}

# ---- lake depth surveys read by lake_bathymetry.py, by the adapter's name ----
BATHYMETRY = {
    "ct_contours": dict(what="Connecticut DEEP lake depth contours", states=("CT",)),
    "vt_soundings": dict(what="Vermont DEC lake soundings", states=("VT",)),
    "noaa_champlain": dict(what="NOAA chart soundings of Lake Champlain", boxes=((-73.46, 43.53, -73.04, 45.10),)),
    "usgs_little_rock": dict(what="USGS survey of Little Rock Reservoir (LA)", boxes=((-118.06, 34.46, -117.98, 34.50),)),
    "dcnr_bands": dict(what="Pennsylvania DCNR depth bands", states=("PA",)),
    "usgs_chambers": dict(what="USGS survey of Chambers Lake (PA)", boxes=((-75.88, 40.01, -75.82, 40.05),)),
    "wv_contours": dict(what="WVDNR public fishing lake depth contours (sonar, 2011-2024)", states=("WV",)),
}
import lakelayers                    # the states' own depth-survey layers (ArcGIS), one adapter each
BATHYMETRY.update(lakelayers.COVERAGE)
import geomaps                       # the states' finer geologic maps (bedrock.py lays them over SGMC)
GEOLOGY = geomaps.COVERAGE

# ---- the states whose own lake lists lakesources.py reads (access, rules, designations; listed trout lakes) ----
LAKE_LISTS = {"CT": "CT DEEP boat launches, management areas, lake rules and stocked trout lakes",
              "VT": "Vermont F&W lake access and rules",
              "VA": "Virginia DWR public fishing lakes",
              "PA": "PFBC lake access, rules and stocked lakes",
              "NY": "New York's lake lists on data.ny.gov (stocking, fishing guide, facilities)",
              "NC": "NCWRC boating access, public fishing areas and mountain trout impoundments; with Tennessee's",
              "TN": "TWRA access sites, TVA ramps and the NC-TN reciprocal licence; with North Carolina's",
              "GA": "Georgia DNR public fishing lakes, trout-water rules and Public Fishing Area ponds",
              "MA": "MassWildlife fishing sites and DCR water-supply reservoir fishing rules",
              "WV": "WV DNR public fishing lakes (stocking, species, advisories)",
              "ID": "IDFG family fishing waters",
              "WY": "WGFD fishing-guide lakes (game fish, depth)",
              "OR": "ODFW fish distribution in lakes (trout and kokanee)",
              "WA": "WDFW lowland lakes by trout species"}

DRY_SUMMER_MM = 200.0     # 7.9 in of July-September precipitation (PRISM normal, the area's median): a dry late summer


def _meets(entry, states, boxes_hit, summer_mm=None):
    if entry.get("dry_summer") and summer_mm is not None and summer_mm >= DRY_SUMMER_MM:
        return False
    if "states" in entry and not set(entry["states"]) & set(states):
        return False
    if "boxes" in entry and not boxes_hit(entry["boxes"]):
        return False
    return True


def covering(table, states, boxes_hit, summer_mm=None):
    """The names in `table` (SOURCES or BATHYMETRY) whose coverage the area meets, in the table's order.
    states: the area's states; boxes_hit(boxes) -> True when the area's outline meets one of the lon/lat boxes;
    summer_mm: its median July-September precipitation (None: unknown, as outside PRISM's grid)."""
    return tuple(n for n, e in table.items() if _meets(e, states, boxes_hit, summer_mm))
