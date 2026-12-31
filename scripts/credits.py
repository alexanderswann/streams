"""Where the maps' data come from: the credits page (credits.html at the site root), and the check that every download
has an entry.

SOURCES is the one list of sources: what each is, what the maps use it for, who publishes it, its licence or terms and
the credit it asks for, the maps it covers, and the web addresses it is read from. 13_overview.py writes the page with
write() beside the map of all areas (output/credits.html; publish_site.sh copies it to the site root); the maps' one-line
credits link to it (06_map.py, 14_portable.py), as do the map of all areas and the creek profiles. When a step starts
reading a new source, add it here; the build names any that is missing:
  unlisted()  web addresses written in scripts/ (the downloads, which all go through netfetch.py, and the pages' map
              tiles) that no source's `hosts` and no LINKS entry cover. 13_overview.py prints a NOTE for each, and
              audit/scripts/credits_hosts.py lists them and fails
  guides()    the waterfall guides named in data/known_falls_curated*.csv, with the points each gave; a guide not in
              GUIDES is listed with no terms, and gets a NOTE too
Terms are as each publisher's own pages state them (read on TERMS_READ); where they state none, the entry says so.
Maps: "all", or forms worked out for each map, never its name (2026-12-03): "src:<key>" (a source its outline's
coverage gives it, area.json), "st:<XX>[,<YY>]" (it reaches into one of those states), "bath:<survey>" (a lake depth
survey that covers it), "acc:<label>" (its built access points name that source, parking_trailheads.gpkg),
"pts:<files>" (a site of those files under data/raw lies in its outline), "lakedata" (a lake report's record lies in
it, lakedata.py), "cty:<Name County, ST>;..." (it reaches into one of those counties), "out:<area>" (that map's built
output read the source: the parcel layers, from parcels_data.js), "hu4:<NNNN>[,<NNNN>]" (it reaches into one of those
HUC4 basins), "box:<w,s,e,n>" (its outline meets the extent the reader is limited to) or "cfg:<key>" (a config.py
setting it has). Hidden areas (config.py hidden=True) and the sources only they use are left off the page, as everywhere
else on the site; they come back with the flag. So are archived areas (config.py's
ARCHIVED_AREAS: the Adirondacks since 2026-11-30) and the sources only they use.
"""
import csv
import datetime as dt, fnmatch, glob, html, os, re
import numpy as np, pandas as pd
from config import AREAS, ROOT, worked_out
from flowlib import GREEN_YEARS     # the late summers of Sentinel-2 greenness (02g_greenness.py)
from accesspoints import LEFT_OUT as _ACC_OUT     # access sources left out for their terms (accesspoints.py)
_acc = lambda key, text: "" if key in _ACC_OUT else text
# where a map here has the "Where you can fish" layers (11h_public.py)
_pub = lambda text: text if glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "output", "*", "public_core.js")) else ""

HERE = os.path.dirname(os.path.abspath(__file__))
TERMS_READ = dt.date(2026, 11, 24)      # when the publishers' terms pages were read for the entries below
RAW = f"{ROOT}/data/raw"

USGS_TERMS = "https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits"
NPS_TERMS = "https://www.nps.gov/aboutus/disclaimer.htm"
USFS_TERMS = "https://data.fs.usda.gov/geodata/edw/datasets.php"
ODBL = "https://opendatacommons.org/licenses/odbl/1-0/"
CC_BY = "https://creativecommons.org/licenses/by/4.0/"
CC_BY_SA = "https://creativecommons.org/licenses/by-sa/4.0/"
PUBLIC_USGS = "Public domain: USGS data may be used freely, and USGS asks to be credited."
VT_RULE_URL = "https://legislature.vermont.gov/statutes/section/10APPENDIX/002/00122"
GOV_NO_TERMS = "Published by a federal agency; its pages state no licence, only a disclaimer."
NPS_PUBLIC = "Generally public domain (NPS); a citation of the Park Service as the source is appreciated."
NONE_STATED = "No licence or terms stated on the data's own pages."

GROUPS = [
    ("streams", "Streams, drainages and creek profiles",
     "The stream lines and their names, sizes and colours, the drainage outlines, the drops found in the terrain and "
     "the creek profiles."),
    ("flow", "Summer flow", "Which creeks run in summer: the flow classes (year-round, usually flows, seasonal...), "
     "the flow figures and the gauges."),
    ("temp", "Water temperature, shade and heat", "The summer water-temperature estimate, the shade on each creek and "
     "the heat limit in the fish score."),
    ("trout", "Trout waters and trout records", "Designated and documented trout water, and the surveys, stocking and "
     "sightings named in the popups. The fish score draws on these and on most of the sections here."),
    ("hatches", "Hatches and what to fish with", "The trout calendar's hatches and its flies, spin lures and baits for "
     "each half-month: the insects' seasons, the water temperatures they hatch at, and the patterns and sizes anglers "
     "use."),
    ("lakes", "Lakes, depths and lake access", "Lake outlines, levels, depth contours, fish and the ways onto them."),
    ("falls", "Waterfalls and swimming holes", "The known falls and swimming holes; the drops the terrain shows are "
     "under Streams."),
    ("trails", "Trails, roads, parking and fishing access", "Trails and fire roads, mountain bike access, the long trail, "
     "roads and parking, and the agencies' fishing access sites and boat ramps."),
    ("closures", "Road closures and approach times", "Closed roads, and the drive and walk times to each creek."),
    ("fires", "Fires", "Fire perimeters, burn severity and debris-flow hazard."),
    ("land", "Land, access and protected habitat", "Who owns the land, where public access is restricted, wilderness, "
     "and critical habitat."),
    ("cell", "Cell coverage", "Where each mobile carrier reports 4G or 5G signal outdoors, to know where to save a "
     "map before heading out."),
    ("geology", "Bedrock", "The rock under the creeks and their watersheds: the Bedrock layer and the stream popups' "
     "Bedrock and Drains lines."),
    ("base", "Base maps, terrain and place labels", "The maps under the data: light gray, topographic and satellite "
     "views, terrain shading, the 3D terrain and the place and road labels."),
    ("software", "Software", "The code that draws the maps (not data, listed for its licences). The site serves its "
     "own copy of each, with its licence, so a map saved on a phone works with no connection."),
]


def _span(years):
    """2022–2024 for years that run on, else 2021, 2023."""
    y = sorted(years)
    return f"{y[0]}–{y[-1]}" if len(y) > 1 and y == list(range(y[0], y[-1] + 1)) else ", ".join(map(str, y))


def _years(years):
    y = [str(v) for v in sorted(years)]
    return y[0] if len(y) == 1 else ", ".join(y[:-1]) + " and " + y[-1]


def S(key, group, name, by, url, what, use, maps, terms, terms_url=None, credit=None, note=None, hosts=(), also=(),
      accessed=(), odbl=False, bysa=False):
    """odbl: the source is under the ODbL, so what the maps make from it is offered under the ODbL too (_odbl()).
    bysa: the same for a source under CC BY-SA 4.0 (_ccbysa())."""
    return dict(key=key, group=group, name=name, by=by, url=url, what=what, use=use, maps=maps, terms=terms,
                terms_url=terms_url, credit=credit, note=note, hosts=tuple(hosts), also=tuple(also),
                accessed=tuple(accessed), odbl=odbl, bysa=bysa)


def _documents():
    """The documents of data/fish_surveys_documents.csv, for the credits: "title (who surveyed, ...)" each."""
    t = pd.read_csv(f"{ROOT}/data/fish_surveys_documents.csv", usecols=["title", "surveyor"], dtype=str).drop_duplicates()
    return "; ".join(f"{a} ({', '.join(sorted(b))})" for a, b in t.groupby("title").surveyor) + "."


def _land_rules():
    """Whose pages data/access_rules.csv quotes on permits, passes and rules of a piece of land, for the credits: each name once."""
    t = pd.read_csv(f"{ROOT}/data/access_rules.csv", usecols=["source", "land"], dtype=str).dropna(subset=["land"])
    return "; ".join(sorted({x.split(",")[0].strip() for x in t.source}))


def _hatch_charts():
    """The hatch charts of data/hatch_chart_list.csv, for the credits: whose, and of which rivers."""
    by = {}
    for c in csv.DictReader(open(f"{ROOT}/data/hatch_chart_list.csv", newline="")):
        by.setdefault(c["source"], {})[c["river"] or "their region"] = c["url"]
    return "; ".join(f"{k} ({', '.join(sorted(v))})" for k, v in sorted(by.items())) + "."


# The user's decisions on sources' terms, so that no later session asks again:
# - 2026-11-25 (relayed word for word by the overview session):
#   - Esri's base maps: "Keep as is" (licensed under Esri's Master License Agreement; drawn with no account or key).
#   - ODbL: "Add the ODbL notice". The data the maps make from OpenStreetMap, and LA's flow figures made from TNC's
#     California Natural Flows Database, are offered under the ODbL (_odbl(): the page's "Data shared under the ODbL").
#   - Trail Finder, The Outbound, komoot and freearenas.com (Lareau Swim Hole, Darby Wind Cave Falls, Wigwam Falls, the
#     Jennings Creek swimming holes): "Keep them", credited and linked as before.
#   - California State Parks: "Keep + credit": named in LA's one-line map credits (06_map.py's LBL["credits"]).
#   - StreamNet: "Keep, and email IDFG": kept and credited; the user writes to Idaho Fish and Game and StreamNet.
#   - NYSDEC (the hidden Adirondack maps): unchanged while the user's own request to DEC is pending.
# - 2026-11-26, the fishing access layer's sources (relayed word for word by the overview session):
#   - Virginia DWR ("available by permission", cited as DWR asks): "Keep and credit".
#   - MassGIS (Office of Fishing and Boating Access sites): "Keep and credit (Recommended)".
#   - Vermont Fish & Wildlife's fishing access areas (CC BY-SA 4.0): "Keep, add the CC BY-SA notice (Recommended)".
#     The access layer's Vermont points and the access lines in Vermont lake popups are offered under CC BY-SA 4.0
#     (_ccbysa(): the page's "Data shared under CC BY-SA 4.0", like the ODbL one). accesspoints.LEFT_OUT stays empty.
# - 2026-11-22: the World Waterfall Database and nnywaterfalls.com consented; gawaterfalls.com and the guide sites with
#   no terms on record "Keep as is"; Google and Apple Maps places may be used, looked up by hand and named in each popup.
# - 2026-12-10: Vermont DEC's biomonitoring archive (CC BY-NC 4.0) is read under the user's academic, non-commercial
#   rule and credited with its licence (the overview session logged the choice).
STATE_USE = ("Read along each drawn creek as NHD's class is: where it maps a creek wetter than NHD does, it raises the "
             "creek's class (never lowers it); where it maps it drier, or flags fish, the popup says so and nothing "
             "changes.")
NAME_USE = ("Names for creeks that the federal register of names, NHD and OpenStreetMap leave without one, and, for a creek still "
            "without one, the hollow or canyon it lies in.")
SOURCES = [
    # ---- streams ----
    S("3dep", "streams", "3D Elevation Program (3DEP), 1/3 arc-second elevation", "U.S. Geological Survey",
      "https://www.usgs.gov/3d-elevation-program",
      "The national elevation model, about 33 ft (10 m) cells, from lidar and older surveys.",
      "Draws every stream: water is routed over this terrain, which gives each creek its path, drainage area, "
      "gradient and order, the drops and possible waterfalls, the creek profiles, the DEM colour relief, sun and "
      "shade on the water, and the walking times.",
      "all", PUBLIC_USGS, USGS_TERMS, "U.S. Geological Survey, 3D Elevation Program",
      hosts=("elevation.nationalmap.gov",), also=("temp", "closures")),
    S("nhd", "streams", "National Hydrography Dataset (NHD), high resolution", "U.S. Geological Survey",
      "https://www.usgs.gov/national-hydrography/national-hydrography-dataset",
      "The national map of streams, rivers, lakes, springs and their names (from GNIS), at 1:24,000 or finer.",
      "Creek names; which creeks NHD maps as year-round or part of the year; where the routing follows mapped "
      "channels and lake outlets; the size floor (named and year-round creeks are drawn smaller); lake outlines, "
      "names, inlets and outlets; springs; mapped waterfalls.",
      "all", PUBLIC_USGS, USGS_TERMS, "U.S. Geological Survey, National Hydrography Dataset",
      hosts=("prd-tnm.s3.amazonaws.com/StagedProducts/Hydrography",), also=("flow", "lakes", "falls")),
    S("usgs_springs", "streams", "USGS field-found springs and sinking creeks", "U.S. Geological Survey, with the University of Wyoming, Wyoming Game & Fish and the "
      "National Park Service", "https://doi.org/10.5066/P9VV9E9J",
      "Groundwater springs beside the upper Snake River (2021-2023), the springs of the western Smokies' dye traces (2017-2018) and of Shenandoah National Park "
      "(1995-2001), and the places where Tennessee's karst creeks lose all their water into the ground (https://doi.org/10.5066/F74F1PZJ).",
      "Points of the springs layer, beside NHD's.", ["src:wy_trout", "src:tn_trout", "src:va_trout"], PUBLIC_USGS, USGS_TERMS, "U.S. Geological Survey", hosts=("www.sciencebase.gov",)),
    S("nhdplus", "streams", "NHDPlus Version 2", "U.S. Environmental Protection Agency and U.S. Geological Survey",
      "https://www.epa.gov/waterdata/nhdplus-national-hydrography-dataset-plus",
      "The national stream network at 1:100,000 with drainage areas, routing and modelled mean monthly flows (EROM).",
      "The drainage that rivers bring in from beyond a map's edge, lake outlets, which arm a river's name follows, "
      "and outside California the summer flow estimate (EROM's mean flow, scaled by this area's gauges).",
      "all", "Public domain (USGS and EPA data); USGS asks to be credited.", USGS_TERMS,
      hosts=("dmap-data-commons-ow.s3.amazonaws.com", "dmap-data-commons-ow.s3.amazonaws.com/NHDPlusV21",), also=("flow",)),
    S("nhdplus_hr", "streams", "NHDPlus High Resolution (NHDPlus HR)", "U.S. Geological Survey",
      "https://www.usgs.gov/national-hydrography/nhdplus-high-resolution",
      "NHD's 1:24,000 stream network with its value-added attributes: each line's total drainage area and the "
      "minor arms of split channels, built on the 10 m elevation model enforced to NHD's lines.",
      "Where the routing over the terrain leaves a mapped channel (a road fill over a culvert, a floodplain channel "
      "the 10 m terrain loses), whether NHDPlus HR puts that water on the channel: only then is the channel cut into "
      "the terrain; minor arms of split channels are left as the terrain routes them.",
      "all", PUBLIC_USGS, USGS_TERMS, "U.S. Geological Survey, NHDPlus High Resolution",
      hosts=("hydro.nationalmap.gov/arcgis/rest/services/NHDPlus_HR",)),
    S("wbd", "streams", "Watershed Boundary Dataset (WBD)",
      "U.S. Geological Survey and USDA Natural Resources Conservation Service",
      "https://www.usgs.gov/national-hydrography/watershed-boundary-dataset",
      "The national map of hydrologic units, the land that drains to each part of the stream network, nested from "
      "large regions down to small watersheds.",
      "Which of NHD's downloads each map reads: NHD comes in 4-digit hydrologic units, and a map reads those whose "
      "outlines meet its boxes.",
      "all", PUBLIC_USGS, USGS_TERMS, "U.S. Geological Survey, Watershed Boundary Dataset",
      hosts=("hydro.nationalmap.gov/arcgis/rest/services/wbd",)),
    S("nlcd_impervious", "streams", "NLCD 2021 impervious cover, 30 m",
      "U.S. Geological Survey, served by the Multi-Resolution Land Characteristics Consortium (MRLC)",
      "https://www.mrlc.gov/",
      "The National Land Cover Database's share of each 30 m cell covered by roofs, roads and pavement, for 2021.",
      "Creeks a city has put in sewers: an unnamed line NHD doesn't map, through ground 40 % or more paved over, "
      "with hardly any open waterway along it and no trout water near, isn't drawn. Drawn all the same: the outlet "
      "NHD maps from a lake or pond of 2.5 acres or more, and a gap under 1,640 ft (500 m) with the creek drawn "
      "above and below.",
      "all", "Public domain (USGS data); MRLC's service states no fees and no access constraints. USGS asks to be "
      "credited.", USGS_TERMS, "U.S. Geological Survey, National Land Cover Database (NLCD) 2021",
      hosts=("www.mrlc.gov/geoserver/mrlc_download",)),
    # the states' own stream maps (statehydro.py, 2026-12-10): read along the reaches, raise a class, never lower it
    S("vt_vhd", "streams", "Vermont Hydrography Dataset, cartographic extract lines (VHDCARTO)",
      "Vermont Center for Geographic Information and Vermont Agency of Natural Resources",
      "https://geodata.vermont.gov/",
      "Vermont's 1:5,000 stream lines (the lines of NHD high resolution in Vermont), each classed perennial or "
      "intermittent by the USGS model of Vermont streams (Scientific Investigations Report 2006-5217).",
      STATE_USE,
      ["st:VT"], "Acknowledgment of the originating agencies is appreciated (VCGI's terms); no warranty.",
      "https://geodata.vermont.gov/", "Vermont Center for Geographic Information / Vermont Agency of Natural Resources",
      hosts=("hub.arcgis.com/api/download/v1/items",)),
    S("vt_ephemeral", "streams", "Vermont Ephemeral Drainage Network",
      "Vermont Agency of Natural Resources",
      "https://www.arcgis.com/home/item.html?id=3b0863d870654b8ab4a1b166e4076b0b",
      "Drainage lines that flow only during or just after rain, mapped across Vermont for the Municipal Roads General "
      "Permit.",
      STATE_USE + " Its call is stored on each reach and shown in the popup only where no map calls the creek "
      "intermittent or perennial.",
      ["st:VT"], NONE_STATED, None, "Vermont Agency of Natural Resources",
      hosts=("hub.arcgis.com/api/download/v1/items",)),
    S("va_dcr_perennial", "streams", "Perennial Streams (Chesapeake Bay watershed)",
      "Virginia Department of Conservation and Recreation",
      "https://www.dcr.virginia.gov/soil-and-water/",
      "Virginia's map of perennial and intermittent streams, by the Soil and Water Conservation Board's method.",
      STATE_USE, ["st:VA"], NONE_STATED, None, "Virginia Department of Conservation and Recreation"),
    S("odf_flow_line", "streams", "Statewide Flow Line (Private Forest Accord stream network)",
      "Oregon Department of Forestry",
      "https://www.oregon.gov/odf/working/pages/forestpracticesact.aspx",
      "Oregon's lidar-modelled stream network with fish presence (survey, model or assumed) and stream permanence.",
      STATE_USE + " Only the permanence a survey set is read (the rest is NHD's); its fish presence is shown in the "
      "popup only where a survey or the creek's physical features found it.",
      ["st:OR"], "ODF states no licence; its notes say the network has some conflation and stream-modelling "
      "errors.", None, "Oregon Department of Forestry", hosts=("www.arcgis.com/sharing/rest/content/items",)),
    S("blm_or_hydro", "streams", "BLM OR/WA Hydrography Flowline", "Bureau of Land Management, Oregon/Washington",
      "https://gbp-blm-egis.hub.arcgis.com/",
      "NHD high-resolution lines with BLM's flow regime (perennial, intermittent, ephemeral) and fish-bearing flags.",
      STATE_USE + " Its fish presence or absence is shown in the popup only where BLM verified it.", ["st:OR"],
      "Provided 'as is' by BLM; the user bears the risk of use (BLM's disclaimer).", None,
      "Bureau of Land Management, Oregon/Washington State Office"),
    S("nc_atlas", "streams", "North Carolina ATLAS Hydrography 2.1",
      "North Carolina Department of Transportation and Department of Environmental Quality",
      "https://www.ncdot.gov/",
      "North Carolina's lidar-derived streams, with the names and index numbers of its water quality classes.",
      NAME_USE, ["st:NC"], "NCDOT's disclaimer: no liability for errors; not a legal "
      "document.", None,
      "North Carolina Department of Transportation (ATLAS)"),
    S("pa_stream_names", "streams", "Stream sections (PAFishBoat) and Historic Streams", "Pennsylvania Fish and Boat Commission; Pennsylvania Department of "
      "Environmental Protection", "https://www.pasda.psu.edu/",
      "The commission's sections of streams and the department's stream network, with the streams' names.", NAME_USE, ["st:PA"],
      "No licence stated (checked 2026-12-29).", None,
      "Pennsylvania Fish and Boat Commission; Pennsylvania Department of Environmental Protection"),
    S("va_stream_names", "streams", "Predicted Background Conductivity; Wild Trout Streams; county stream lines", "U.S. Environmental Protection Agency; Virginia "
      "Department of Wildlife Resources; Albemarle County", "https://www.epa.gov/water-research/freshwater-explorer",
      "Stream lines with the streams' names.", NAME_USE, ["st:VA", "st:WV"], "No licence stated (checked 2026-12-29); EPA's are for exploring, "
      "not a regulation.", None,
      "U.S. EPA Freshwater Explorer (Olson, Wharton and Cormier); Virginia Department of Wildlife Resources; Albemarle County"),
    S("or_stream_names", "streams", "Pacific Northwest hydrography framework; NHD with LLID; Oregon's statewide flow lines", "Oregon Water Resources Department; "
      "Washington Department of Fish and Wildlife; Oregon State University", "https://www.oregon.gov/owrd/",
      "Stream lines with the streams' names.", NAME_USE, ["st:OR", "st:WA"], "No licence stated (checked 2026-12-29).", None,
      "Oregon Water Resources Department and US Geological Survey; WDFW Fish Program, Science Division; Oregon State University (Private Forest "
      "Accord flow lines)"),
    S("wy_stream_names", "streams", "Surface Water Inventory; StreamNet streams; 2020 305(b) streams", "Teton Conservation District; StreamNet; Idaho Department of "
      "Environmental Quality", "https://www.tetonconservation.org/",
      "Stream lines with the streams' names.", NAME_USE, ["st:WY", "st:ID"], "No licence stated (checked 2026-12-29).", None,
      "Teton Conservation District; StreamNet Project, Pacific States Marine Fisheries Commission, Portland, Oregon; (c) IDEQ GIS 2023"),
    S("ct_stream_names", "streams", "Connecticut Hydrography Set", "Connecticut Department of Energy and Environmental Protection",
      "https://deepmaps.ct.gov/", "The state's streams at 1:24,000 with their names.", NAME_USE, ["st:CT"], "CC0.",
      "https://creativecommons.org/publicdomain/zero/1.0/", "CT DEEP"),
    S("ca_stream_names", "streams", "Timber Harvest Hydrology", "California Department of Forestry and Fire Protection",
      "https://www.fire.ca.gov/", "The streams of the state's timber harvest plans, with their names and the canyons they lie in.",
      NAME_USE, ["st:CA"], "No licence stated; as it is, without warranty (checked 2026-12-29).", None,
      "Forest Practice GIS, California Department of Forestry and Fire Protection (CAL FIRE)"),
    S("sc_stream_names", "streams", "South Carolina 3D Hydrography lines with water classes (Watershed Atlas)", "South Carolina Department of Environmental Services",
      "https://des.sc.gov/", "The state's lidar-derived streams with their names.", NAME_USE, ["st:SC"], "No licence stated (checked 2026-12-29).", None,
      "South Carolina Department of Environmental Services"),
    S("tiger", "streams", "TIGER/Line state outlines (2024)", "U.S. Census Bureau",
      "https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.html",
      "The Census Bureau's boundaries of the states.",
      "Where a map stops at a state line: central Vermont at New York, in Lake Champlain; southeastern Pennsylvania "
      "at New Jersey, in the Delaware.", ["cfg:clip_state"],
      "No licence stated; the Census Bureau asks to be cited as the source.",
      "https://www.census.gov/about/policies/citation.html", "U.S. Census Bureau, TIGER/Line Shapefiles, 2024",
      hosts=("www2.census.gov",)),
    S("gazetteer", "streams", "Gazetteer Files (2024): places, county subdivisions, ZIP Code Tabulation Areas",
      "U.S. Census Bureau", "https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html",
      "The Census Bureau's lists of cities, towns, villages and other places, of county subdivisions (New England's "
      "towns, townships) and of ZIP Code Tabulation Areas, each with an interior point and its land area.",
      "The towns and ZIP codes the map search finds, in and near each map (a ZIP code named with its nearest place).",
      "all", "Public domain (a U.S. Government work); the Census Bureau asks to be cited as the source.",
      "https://www.census.gov/about/policies/citation.html", "U.S. Census Bureau, 2024 Gazetteer Files",
      hosts=("www2.census.gov/geo/docs/maps-data/data/gazetteer",), accessed=("_national/census_gazetteer/*.zip",)),
    S("tigerweb", "lakes", "TIGERweb counties and towns", "U.S. Census Bureau", "https://tigerweb.geo.census.gov/",
      "The Census Bureau's map service of counties and towns.",
      "The county of each piece of private land on the land-ownership layer, whose popup links to that county's parcel "
      "viewer; New York's lake stocking lists, which name a town, not a place: a record goes to the lake of its "
      "name in that town; and the states' stocking lists that name a stretch by its towns or county (Vermont, Idaho, "
      "California, Washington): the stretch goes on the stream of its name there.",
      "all", "No licence stated; the Census Bureau asks to be cited as the source.",
      "https://www.census.gov/about/policies/citation.html", "U.S. Census Bureau, TIGERweb",
      hosts=("tigerweb.geo.census.gov",), also=("land",)),

    # ---- summer flow ----
    S("tnc_flows", "flow", "California Natural Flows Database", "The Nature Conservancy",
      "https://rivers.codefornature.org/",
      "Modelled natural (unimpaired) monthly flow for every stream reach in California, 1950 to last month.",
      "The summer flow classes and the flow figures in LA's popups (July to October of recent years).",
      "src:tnc_flows",
      "Open Database License (ODbL): free to use with credit; a database made from it and shared publicly is to be "
      "offered under the ODbL too.", ODBL,
      "Zimmerman, J.K.H., D.M. Carlisle, J.T. May, K.R. Klausmeyer, T.E. Grantham, L.R. Brown and J.K. Howard. "
      "California Unimpaired Flows Database v2.1.2, 2023. The Nature Conservancy, San Francisco, CA. "
      "https://rivers.codefornature.org/",
      hosts=("flow-api.codefornature.org",), accessed=("la/_shared/flow/natural_flows.csv",), odbl=True),
    S("usgs_water", "flow", "Stream gauges (USGS Water Data APIs)", "U.S. Geological Survey",
      "https://waterdata.usgs.gov/",
      "Daily and current streamflow, gauge height and water temperature at USGS gauges, with the daily statistics "
      "for each date.",
      "Checks and scales the summer flow (outside California a year's gauge records scale NHDPlus's mean flows), "
      "marks creeks whose own gauge runs dry, and the gauges layer: today's reading against the usual for the date. "
      "A tap on a gauge asks USGS from your own browser for its latest flow, gauge height and water temperature "
      "(provisional data, subject to revision), for the popup, the trout calendar's \"now\" and My Waters, the "
      "gauges you follow (kept on your device only).",
      "all", "Public domain for the most part (USGS); USGS asks to be credited.", USGS_TERMS,
      "U.S. Geological Survey, Water Data for the Nation",
      hosts=("api.waterdata.usgs.gov", "waterdata.usgs.gov")),
    S("cdec", "flow", "California Data Exchange Center (CDEC)", "California Department of Water Resources",
      "https://cdec.water.ca.gov/",
      "California's real-time and historical river, reservoir and weather stations.",
      "The stations other operators than USGS run (PG&E, SCE, water agencies, DWR) in the gauges layer with their "
      "latest reading, and their daily flow or a dam's daily outflow since 2011 as a gauge record on the creek below "
      "(the share of summers it kept flowing).",
      "src:cdec", "No terms on CDEC's pages, which link the Department of Water Resources' Conditions of Use.",
      "https://water.ca.gov/Conditions-of-Use", hosts=("cdec.water.ca.gov",)),
    S("ca_stream_gages", "flow", "California Stream Gages inventory (StreamGages_v3c)",
      "California State Water Resources Control Board (SB 19 Stream Gaging Plan)",
      "https://gispublic.waterboards.ca.gov/portalserver/rest/services/Hosted/California_Stream_Gages_(View1)/FeatureServer/0",
      "Every stream gauge in California, by operator, with its status, drainage area and NHDPlus line.",
      "The list of CDEC stations on a map: the active ones measuring flow, their operator and drainage.",
      "src:cdec", "Published by a California state agency on its public GIS portal; no terms stated.", None,
      "California State Water Resources Control Board", hosts=("gispublic.waterboards.ca.gov",)),
    S("usace_cwms", "flow", "USACE Corps Water Management System Data API (CWMS)", "U.S. Army Corps of Engineers",
      "https://cwms-data.usace.army.mil/cwms-data/",
      "Water management data at Corps projects and the dams it reports for others: releases, pool levels, "
      "tailwater flow, stage and temperature.",
      "Dams' releases in the gauges layer, read live by your browser on a tap, and a dam's summer releases since 2011 "
      "as a gauge record on the river below it.",
      "all", "Public domain (a U.S. federal agency's work).", None, "U.S. Army Corps of Engineers, CWMS Data API",
      hosts=("cwms-data.usace.army.mil",)),
    S("usace_spk", "flow", "USACE Sacramento District Water Control Data System hourly reports", "U.S. Army Corps of Engineers",
      "https://www.spk-wc.usace.army.mil/fcgi-bin/hourly.py?report=pnf",
      "Hourly pool, outflow and downstream river readings at Pine Flat, Englebright, Isabella, Terminus and Success dams.",
      "Stored for later use; no score or map layer reads them.",
      ["st:CA"], "Public domain (a U.S. federal agency's work).", None, "U.S. Army Corps of Engineers, Sacramento District",
      hosts=("www.spk-wc.usace.army.mil",)),
    S("owrd_pods", "flow", "Water Rights: Points of Diversion", "Oregon Water Resources Department",
      "https://gis.wrd.state.or.us/server/rest/services/dynamic/Water_Rights_Query_Including_Muni_WGS84/MapServer",
      "Oregon's water rights at their points of diversion: source, use, rate and season.",
      "The rates of the rights that take water away from a creek (irrigation, towns, stock, industry), added up "
      "down the creek, to find where a gauge below a diversion tells how often the creek runs dry.",
      ["st:OR"], NONE_STATED, None, "Oregon Water Resources Department", hosts=("gis.wrd.state.or.us",)),
    S("calwatrs", "flow", "CalWATRS water rights: geospatial relationships", "California State Water Resources Control Board",
      "https://data.ca.gov/dataset/calwatrs",
      "California's water rights with their points of diversion, purposes of use and diversion rates.",
      "The rates of active rights that take water away from a creek, added up down the creek, to find where a "
      "gauge below a diversion tells how often the creek runs dry.",
      ["st:CA"], "Creative Commons Attribution 4.0 (CC BY 4.0), as data.ca.gov lists it.", None,
      "California State Water Resources Control Board, CalWATRS", hosts=("data.ca.gov",)),
    S("sc_streamstats", "flow", "USGS StreamStats batch points (South Carolina)", "South Carolina Department of Environmental Services",
      "https://gis.des.sc.gov/gisserver/rest/services/water/USGS_stream_stats/MapServer",
      "Points where StreamStats worked out a watershed for South Carolina, with its basin characteristics and "
      "regional-regression peak-flood flows (the 2 to 500 year floods).",
      "Stored with the flow data, along the creeks the points lie on; no score or map layer uses it yet.",
      ["st:SC"], NONE_STATED, None, "South Carolina Department of Environmental Services, USGS StreamStats",
      hosts=("gis.des.sc.gov",)),
    S("usgs_streamstats_nss", "flow", "StreamStats regression equations (National Streamflow Statistics)", "U.S. Geological Survey",
      "https://streamstats.usgs.gov/nssservices",
      "The regional regression equations each state's flood, low-flow, flow-duration, mean-flow and bankfull studies "
      "publish, and what the drainage-only ones give on each NHDPlus line (an estimate for an ungauged creek).",
      "Stored with the flow data; no score or map layer uses it.",
      ["all"], "U.S. Government work, public domain; the service has no robots.txt.", None,
      "U.S. Geological Survey, StreamStats", hosts=("streamstats.usgs.gov",)),
    S("owrd_streamcodes", "flow", "OWRD stream codes on the National Hydrography Dataset", "Oregon Water Resources Department",
      "https://gis.wrd.state.or.us/server/rest/services/hydro/Hydro_NHD_Streamcode_WGS84/MapServer/0",
      "The department's stream codes (the numbering of streams with water-right diversions) routed along NHD lines.",
      "Stored with the flow data, joined to NHDPlus lines; no score or map layer uses it.",
      ["st:OR"], NONE_STATED, None, "Oregon Water Resources Department", hosts=("gis.wrd.state.or.us",)),
    S("cdfw_flow_criteria", "flow", "Instream Flow Program watershed criteria map", "California Department of Fish and Wildlife",
      "https://www.wildlife.ca.gov/Conservation/Watersheds/Instream-Flow/Flow-Criteria-Map",
      "The HUC12 watersheds where the department has an instream flow study or watershed criteria report, with the report links.",
      "Stored with the flow data; no score or map layer uses it.",
      ["st:CA"], NONE_STATED, None, "California Department of Fish and Wildlife", hosts=("services2.arcgis.com",)),
    S("ca_sb19_gaging_plan", "flow", "Stream Gaging Plan (SB 19) data workbook", "California State Water Resources Control Board",
      "https://www.waterboards.ca.gov/waterrights/water_issues/programs/stream_gaging_plan/",
      "The plan's gauge-gap and priority tables for California's HUC12 watersheds (the data behind the GageGap tool).",
      "Stored with the flow data; no score or map layer uses it.",
      ["st:CA"], NONE_STATED, None, "California State Water Resources Control Board", hosts=("www.waterboards.ca.gov",)),
    S("chesco_streams", "flow", "Chester County hydrography network", "Chester County, Pennsylvania (GIS)",
      "https://services.arcgis.com/G4S1dGvn7PIgYd6Y/arcgis/rest/services/Named_Streams_Aug2025/FeatureServer",
      "The county's watercourse segments with their names, codes and stream orders.",
      "Stored with the flow data, joined to NHDPlus lines; no score or map layer uses it.",
      ["st:PA"], "A disclaimer of warranty and liability; no licence stated.", None,
      "Chester County and the Chester County Water Resources Authority", hosts=("services.arcgis.com",)),
    S("nhdplus_hr_erom", "flow", "NHDPlus High Resolution flow estimates", "U.S. Geological Survey",
      "https://www.usgs.gov/national-hydrography/nhdplus-high-resolution",
      "Mean-annual flow and velocity estimates on the 1:24,000 stream lines.",
      "Stored with the flow data, joined to NHDPlus lines; no score or map layer uses it.",
      ["all"], "U.S. Government work, public domain.", None, "U.S. Geological Survey",
      hosts=("prd-tnm.s3.amazonaws.com/StagedProducts/Hydrography/NHDPlusHR",)),
    S("nextgen_hydrofabric", "flow", "NextGen hydrofabric v2.2", "Lynker Spatial, for NOAA Office of Water Prediction",
      "https://lynker-spatial.s3.amazonaws.com/hydrofabric/v2.2/license.txt",
      "Modelled channel widths, slopes and roughness on the NHDPlus-based flow network.",
      "Stored for research with the flow data; not drawn or used in any score.",
      ["all"], "Creative Commons Attribution-NonCommercial-ShareAlike 4.0.", None, "Lynker Spatial / NOAA-OWP",
      hosts=("lynker-spatial.s3.amazonaws.com",)),
    S("wy_seo_gauges", "flow", "Wyoming State Engineer's Office stream and ditch stations", "Wyoming State Engineer's Office",
      "https://seoflow.wyo.gov/Data",
      "Daily summer discharge at the office's stream, ditch and reservoir-outlet stations.",
      "The low flow on Teton Creek's cards near Driggs, where the office carries on a gauge USGS began; the rest is stored.",
      ["st:WY"], NONE_STATED, None, "Wyoming State Engineer's Office", hosts=("seoflow.wyo.gov",)),
    S("srbc_withdrawals", "flow", "Water Application and Approval Viewer: approved projects",
      "Susquehanna River Basin Commission", "https://gis.srbc.gov/arcgis/rest/services/Mapping/wrp_staging/MapServer",
      "The Commission's approved water withdrawals in the Susquehanna basin, with their sources and quantities.",
      "Approved surface-water withdrawals (power plants left out), added up down the creek, to find where a gauge "
      "below a diversion tells how often the creek runs dry.",
      ["st:PA"], NONE_STATED, None, "Susquehanna River Basin Commission", hosts=("gis.srbc.gov",)),
    S("de_raritan_flood", "flow", "Flood Hazard Projections and Maps for the Delaware and Raritan Basins in the Northeast U.S.",
      "Princeton University", "https://zenodo.org/records/15032980",
      "Flood-frequency discharges (2 to 500 year) per NHDPlus reach from 100 climate-model ensemble members, 7 "
      "downscaling methods and 3 periods (1981-2014, 2033-2066, 2067-2100).",
      "Stored along the reaches (median and 10th/90th percentile over the members); no score or display uses them yet.",
      ["st:PA", "st:NJ", "st:DE", "st:NY"], "Creative Commons Attribution 4.0 (CC BY 4.0), as Zenodo lists it.", None,
      "Princeton University (Zenodo record 15032980)", hosts=("zenodo.org",)),
    # stream flow permanence: field observations and models, stored along the lines for validation (permanence.py; gap #12)
    S("flowper", "flow", "FLOwPER Database: streamflow permanence field observations (2019-2023 and the Pacific Crest Trail "
      "water report records)", "U.S. Geological Survey FLOwPER program, with its field partners",
      "https://www.sciencebase.gov/catalog/item/5edea67582ce7e579c6e5845",
      "Field observations of whether a stream channel was flowing, flowing in parts or dry, on a visit date.",
      "Stored along the creeks to check the maps' flow classes against what was seen on the ground; no class or score "
      "changes from it yet.", ["st:CA", "st:OR", "st:WY"], PUBLIC_USGS, USGS_TERMS,
      "U.S. Geological Survey, FLOwPER Database (USGS data releases)"),
    S("prosper_obs", "flow", "Streamflow Observation Points in the Pacific Northwest, 1977-2016", "U.S. Geological Survey",
      "https://www.sciencebase.gov/catalog/item/5a0f338de4b09af898d099b9",
      "24,316 wet or dry indicator values from agencies' surveys, with source and date.",
      "Stored along the creeks to check the maps' summer flow classes; no class or score changes from it yet.",
      ["st:OR", "st:WY"], PUBLIC_USGS, USGS_TERMS, "U.S. Geological Survey (PROSPER training data)",
      ),
    S("sdam_nese", "flow", "Streamflow Duration Assessment Method: Northeast and Southeast beta data",
      "U.S. Environmental Protection Agency and U.S. Army Corps of Engineers",
      "https://doi.org/10.23719/1528743",
      "Field visits that classed each stream reach as perennial, intermittent or ephemeral.",
      "Stored along the creeks to check the maps' flow classes; no class or score changes from it yet.",
      ["st:CT", "st:GA", "st:MA", "st:MD", "st:NC", "st:NY", "st:PA", "st:SC", "st:TN", "st:VA", "st:VT", "st:NJ", "st:WV"],
      "Published by a federal agency (EPA Science Inventory); the page states no licence.", None,
      "U.S. EPA and U.S. Army Corps of Engineers, SDAM beta data", hosts=("pasteur.epa.gov",)),
    S("owrd_misc_flows", "flow", "Surface Water Miscellaneous Measurements", "Oregon Water Resources Department",
      "https://gis.wrd.state.or.us/server/rest/services/dynamic/Surface_Water_Misc_Measurements_WGS84/FeatureServer",
      "OWRD's spot discharge measurements on streams and ditches, with date and flow.",
      "The usual late-summer low flow on the cards of the creeks measured; no class or score changes from it.",
      ["st:OR"], NONE_STATED, None, "Oregon Water Resources Department", hosts=()),
    S("spring_flows", "flow", "Springs with a flow on record", "Virginia DEQ, West Virginia DEP, Pennsylvania DCNR, Wyoming State "
      "Engineer's Office, California Geological Survey, U.S. Geological Survey", "https://www.waterqualitydata.us/",
      "Springs with the flow measured at them, listed for them, or allowed by a water right.",
      "Which creeks count as spring-fed where a card's late-summer low flow is estimated; no class or score changes from it.",
      ["st:VA", "st:WV", "st:PA", "st:WY", "st:CA", "st:OR", "st:TN", "st:NC", "st:GA"], NONE_STATED, None,
      "Virginia DEQ, West Virginia DEP, Pennsylvania DCNR, Wyoming State Engineer's Office, California Geological Survey, USGS", hosts=()),
    S("blm_or_discharge", "flow", "BLM Oregon water quality and quantity: stream discharge sample points",
      "Bureau of Land Management, Oregon State Office",
      "https://services1.arcgis.com/KbxwQRRfWyEYLgp4/arcgis/rest/services/BLM_OR_Water_Quality_and_Quantity_Stream_Discharge_Sample_Publication_Point_Hub/FeatureServer",
      "Dated discharge measurements at BLM stream sampling sites in Oregon.",
      "The usual late-summer low flow on the cards of the creeks measured and of those around them; no class or score "
      "changes from it.",
      ["st:OR"], "Provided by the BLM 'as is'; no licence stated.", None, "Bureau of Land Management", hosts=("services1.arcgis.com",)),
    S("odf_eof", "flow", "ODF concurred end-of-fish-use points (2024)", "Oregon Department of Forestry",
      "https://services1.arcgis.com/CD5mKowwN6nIaqd8/arcgis/rest/services/ODF_Concurred_EoFs_2024/FeatureServer",
      "Points where fish use ends on forest streams, with the stream's permanence class (perennial or seasonal).",
      "Stored along the creeks to check the maps' flow classes; no class or score changes from it yet.",
      ["st:OR"], NONE_STATED, None, "Oregon Department of Forestry GIS Unit", hosts=()),
    S("krew", "flow", "Kings River Experimental Watersheds: discharge", "USDA Forest Service, Pacific Southwest Research Station",
      "https://www.fs.usda.gov/rds/archive/catalog/RDS-2017-0037",
      "Daily discharge at 10 small gauged catchments on Providence and Bull creeks, 2003-2015.",
      "Stored: each gauge's dry-month zero-flow days per year, beside the creeks, to check small-creek flow classes.",
      ["st:CA"], "USFS Research Data Archive: no use restrictions stated beyond the citation.", None,
      "USDA Forest Service Research Data Archive (RDS-2017-0037)", hosts=("www.fs.usda.gov",)),
    S("headwater_flows", "flow", "Streamflow and stream temperature data from headwater streams of the northern Rocky Mountains",
      "U.S. Geological Survey, Northern Rocky Mountain Science Center",
      "https://www.sciencebase.gov/catalog/item/67cb11c8d34ed37377098326",
      "Stage-discharge streamflow and temperature at headwater stream sites, 2011-2023.",
      "Stored: each site's dry-month zero-flow days per year, beside the creeks, to check small-creek flow classes.",
      ["st:WY"], PUBLIC_USGS, USGS_TERMS, "U.S. Geological Survey (doi:10.5066/P1HQEFG4)", hosts=()),
    S("coweeta_flow", "flow", "Coweeta Hydrologic Laboratory: daily streamflow of 15 gauged watersheds",
      "USDA Forest Service Southern Research Station", "https://www.fs.usda.gov/rds/archive/catalog/RDS-2016-0025-2",
      "Daily flow at 15 weirs since the 1930s.", "Stored: each weir's dry-month zero-flow days per year; not shown.",
      ["st:NC"], "USFS Research Data Archive: no use restrictions stated beyond the citation.", None,
      "USDA Forest Service Research Data Archive (RDS-2016-0025-2)", hosts=("www.fs.usda.gov",)),
    S("uvm_river_sites", "flow", "River and Floodplain Hydrometeorological and Static Catchment Attributes",
      "University of Vermont", "https://zenodo.org/records/14553375", "Daily flow and water readings at 7 Vermont river sites.",
      "Stored: each site's dry-month zero-flow days per year; not shown.", ["st:VT"], "Published on Zenodo (record 14553375).",
      None, "University of Vermont (doi: Zenodo 14553375)", hosts=("zenodo.org",)),
    S("prob_permanence", "flow", "Probabilities of stream permanence (drainage-area look-up tables and 3DHP flowline estimates)",
      "U.S. Geological Survey (Archfield and others)", "https://www.sciencebase.gov/catalog/item/6961456bd4be02298529c5b0",
      "The yearly chance of at least 1 or 30 days of zero streamflow, by drainage area and, in the 3DHP release, per flowline.",
      "Stored along the creeks to check the maps' flow classes; no class or score changes from it yet.",
      "all", PUBLIC_USGS, USGS_TERMS, "U.S. Geological Survey (doi:10.5066/P1BNCITF)",
      hosts=("prd-tnm.s3.amazonaws.com", "3dhp.nationalmap.gov")),
    S("idwr_pods", "flow", "Water Right Points of Diversion, Season of Use and Hydromet station list",
      "Idaho Department of Water Resources",
      "https://gis.idwr.idaho.gov/hosting/rest/services/Allocation/WaterRightPods/FeatureServer",
      "Idaho's active licensed and decreed water rights at their points of diversion: source, uses, maximum rate "
      "(cfs), with the standard irrigation season of each place.",
      "The rates of the rights that take water away from a creek (irrigation, towns, stock, industry), added up "
      "down the creek, to find where a gauge below a diversion tells how often the creek runs dry.",
      ["st:ID"], NONE_STATED, None, "Idaho Department of Water Resources", hosts=("gis.idwr.idaho.gov",)),
    S("wa_ecology_wr", "flow", "Water Diversions on the NHD and Water Resources Explorer device points",
      "Washington State Department of Ecology",
      "https://gis.ecology.wa.gov/serverext/rest/services/Authoritative/WR/MapServer/1",
      "Surface-water points of diversion of Washington's water-right documents, with the NHD reach of each, "
      "purposes and quantities.",
      "The rates of the rights that take water away from a creek, added up down the creek, to find where a gauge "
      "below a diversion tells how often the creek runs dry.",
      ["st:WA"], NONE_STATED, None, "Washington State Department of Ecology, Geographic Water Information System",
      hosts=("gis.ecology.wa.gov",)),
    S("sc_des_withdrawals", "flow", "Surface Water Withdrawals (permits and registrations)",
      "South Carolina Department of Environmental Services",
      "https://gis.des.sc.gov/gisserver/rest/services/water/Water_Permits/MapServer",
      "South Carolina's permitted and registered surface-water intakes with their use, source water and monthly volume.",
      "The volumes of the intakes that take water out of a creek (towns, golf courses, industry, mining), added up "
      "down the creek, to find where a gauge below a diversion tells how often the creek runs dry.",
      ["st:SC"], NONE_STATED, None, "South Carolina Department of Environmental Services",
      hosts=("gis.des.sc.gov",)),
    S("calwatrs_reports", "flow", "CalWATRS annual reports and water rights (public_water_right)",
      "California State Water Resources Control Board",
      "https://services.arcgis.com/Wvy1i2QPQwOxNumH/arcgis/rest/services/annual_reports/FeatureServer/0",
      "What California's rights report diverting each month, and each right's face value and maximum rate.",
      "Kept beside the rights' rates: the July-October volumes the rights reported, to size what a diversion takes "
      "in summer.",
      ["st:CA"], NONE_STATED, None, "California State Water Resources Control Board, CalWATRS",
      hosts=("services.arcgis.com",)),
    S("ca_dam_datasets", "flow", "Water Rights Demand Analysis Methodology datasets",
      "California State Water Resources Control Board",
      "https://data.ca.gov/dataset/water-rights-demand-analysis-methodology-datasets",
      "The Board's cleaned water rights, points of diversion, use seasons and monthly diversions.",
      "Kept beside the rights read from CalWATRS, to check what they take in summer; no score uses them.",
      ["st:CA"], "Public domain, as data.ca.gov lists it.", None, "California State Water Resources Control Board",
      hosts=("publish.data.ca.gov",)),
    S("drbc_dockets", "flow", "Approved dockets (All_Docket)", "Delaware River Basin Commission",
      "https://services1.arcgis.com/HERT3Lrqxe0YUfxz/arcgis/rest/services/All_Docket/FeatureServer/0",
      "The Commission's approved projects (water withdrawals, discharges) at their locations, with docket numbers.",
      "Kept as a table of approved withdrawals along the Delaware basin's creeks; no quantity is in the layer, so no "
      "score uses it.",
      "hu4:0204", NONE_STATED, None, "Delaware River Basin Commission", hosts=("services1.arcgis.com",)),
    S("srbc_mitigation", "flow", "Consumptive-use mitigation projects", "Susquehanna River Basin Commission",
      "https://gis.srbc.gov/arcgis/rest/services/Mapping/CU_Mitigation/MapServer/0",
      "Reservoirs, quarries and mine discharges that release water to make up what consumptive users take, with the "
      "trigger gauge and the flow that sets each release off.",
      "Kept as a table of the low-flow releases on the Susquehanna basin's creeks; the release is a rule, not a "
      "measured flow, so no score uses it.",
      ["st:PA", "st:NY", "st:MD"], NONE_STATED, None, "Susquehanna River Basin Commission", hosts=("gis.srbc.gov",)),
    S("usbr_rise", "flow", "Reclamation Information Sharing Environment (RISE)", "U.S. Bureau of Reclamation",
      "https://data.usbr.gov/rise/api",
      "Daily flow, release, storage and reservoir level at Reclamation's dams and river stations.",
      "Reclamation's dam releases and river stations as gauge records on the river below (the share of summers it "
      "kept flowing), beside the Corps' and CDEC's.",
      "all", "Public domain (a U.S. federal agency's work); Reclamation asks that provisional data be read as such.",
      None, "U.S. Bureau of Reclamation, RISE", hosts=("data.usbr.gov",)),
    S("usbr_hydromet", "flow", "Hydromet daily data", "U.S. Bureau of Reclamation, Columbia-Pacific Northwest Region",
      "https://www.usbr.gov/pn/hydromet/",
      "Daily release, inflow, storage and canal diversion at Reclamation's reservoirs and stations in the Snake basin "
      "and the Oregon Cascades.",
      "Stored with the flow data; no score or map layer uses it.",
      ["st:WY", "st:ID", "st:OR"], "Public domain (a U.S. federal agency's work); the data are provisional.", None,
      "U.S. Bureau of Reclamation, Hydromet", hosts=("www.usbr.gov",)),
    S("noaa_nwps", "flow", "National Water Prediction Service API (NWPS)", "NOAA National Weather Service",
      "https://api.water.noaa.gov/nwps/v1/docs/",
      "The river gauges the Weather Service reads and forecasts for, with their latest stage and flow.",
      "The river and lake gauges that aren't USGS gauges in the gauges layer, read live by your browser on a tap.",
      "all", "Public domain (a U.S. federal agency's work).", None, "NOAA National Weather Service, NWPS",
      hosts=("water.noaa.gov", "api.water.noaa.gov",)),
    # (gaugenets.py, 2026-12-10: the networks of gauge_networks.csv)
    S("owrd_gauges", "flow", "Gaging stations and near-real-time hydrographics", "Oregon Water Resources Department",
      "https://apps.wrd.state.or.us/apps/sw/hydro_near_real_time/",
      "The department's own stream gauges (and its cooperators') with mean daily flow, water temperature and stage.",
      "Their summer flows since 2011 as gauge records on their creeks (the flow rules); temperature and stage are kept.",
      ["st:OR"], NONE_STATED, None, "Oregon Water Resources Department", hosts=("apps.wrd.state.or.us",)),
    S("ecology_flow", "flow", "River and stream flow monitoring network", "Washington Department of Ecology",
      "https://apps.ecology.wa.gov/ContinuousFlowAndWQ/",
      "Ecology's continuous flow stations with 15-minute discharge and stage by water year.",
      "Their summer flows since 2011 as gauge records on their creeks (the flow rules); stage is kept.",
      ["st:WA"], NONE_STATED, None, "Washington Department of Ecology", hosts=("apps.ecology.wa.gov",
      "gis.ecology.wa.gov")),
    S("dwr_wdl", "flow", "Water Data Library: continuous surface-water data", "California Department of Water Resources",
      "https://data.cnra.ca.gov/dataset/dwr-continuous-data-download-links",
      "DWR's continuous stations with daily-mean stream flow, stage and water temperature.",
      "Their summer flows since 2011 as gauge records on their creeks (the flow rules); temperature and stage are kept.",
      ["st:CA"], "No licence stated on data.cnra.ca.gov (State of California open data).", None,
      "California Department of Water Resources, Water Data Library",
      hosts=("data.cnra.ca.gov", "wdlstorageaccount.blob.core.windows.net")),
    S("noaa_hads", "flow", "Hydrometeorological Automated Data System (HADS)", "NOAA National Weather Service",
      "https://hads.ncep.noaa.gov/",
      "The data-collection platforms that relay river, pool and water-temperature readings by satellite, of every owner.",
      "The stations of owners other than USGS, with their last day of readings, kept for later use.",
      "all", "Public domain (a U.S. federal agency's work).", None, "NOAA National Weather Service, HADS",
      hosts=("hads.ncep.noaa.gov",)),
    S("sentinel2", "flow", "Copernicus Sentinel-2 imagery (Level-2A, from Earth Search on AWS)",
      "European Union, Copernicus programme (ESA); the copy on AWS by Element 84",
      "https://registry.opendata.aws/sentinel-2-l2a-cogs/",
      f"Satellite images at 10 m; the maps read their late-summer greenness (NDVI) in {_years(GREEN_YEARS)}.",
      "How green each channel stays in late summer, shown in each creek's popup on every map; a bare channel the "
      "flow model rates as flowing is marked near-certainly dry only in LA and Jackson, where summer drought browns the slopes.",
      "all",
      "Free, full and open use under EU law: it may be reproduced, shared, adapted and combined, with the notice "
      "below.", "https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice",
      f"Contains modified Copernicus Sentinel data {_span(GREEN_YEARS)}", hosts=("earth-search.aws.element84.com",)),

    # ---- water temperature, shade, heat ----
    S("prism", "temp", "PRISM climate normals, 1991–2020 (August mean air temperature, 800 m)",
      "PRISM Group, Oregon State University", "https://prism.oregonstate.edu/",
      "Long-term average air temperature on an 800 m grid.",
      "The summer water-temperature estimate (fitted to measured creeks with elevation), and the heat limit that "
      "marks down desert creeks hotter than any trout creek here.",
      "all", "Free to reproduce and distribute; PRISM keeps ownership and asks for the citation below.",
      "https://prism.oregonstate.edu/terms/", "PRISM Group, Oregon State University, https://prism.oregonstate.edu",
      hosts=("prism.oregonstate.edu",), accessed=("_national/prism_tmean_aug_us.zip",)),
    S("wqp", "temp", "Water Quality Portal",
      "National Water Quality Monitoring Council, with USGS and the U.S. Environmental Protection Agency",
      "https://www.waterqualitydata.us/",
      "Water measurements from USGS, EPA and many state, tribal and local agencies.",
      "The measured July–August water temperatures of stream sites that the water-temperature estimate is fitted "
      "to and checked against; and the stream-insect (benthic macroinvertebrate) samples of the states, the National "
      "Park Service and EPA's National Rivers and Streams Assessment, for which hatches live near each creek; and "
      "the pH readings of stream stations: shown on a creek's card, and creeks measured too acid for trout are marked "
      "down by them; and the "
      "fish community samples of the states (NC DEQ, GA EPD, NJDEP, Idaho DEQ, TDEC), EPA's National Rivers and "
      "Streams Assessment and the National Park Service: the trout, char, salmon and whitefish each found, for the "
      "species filter and the popup, and their trout records (trout found, or a sample of every fish with none); and the "
      "flows that state, federal and river-basin crews measured: the usual late-summer low flow on the cards of the "
      "creeks they measured and of those around them.",
      "all", "No licence stated on the portal's pages; it asks for the citation below.",
      "https://www.waterqualitydata.us/portal_userguide/",
      "Water Quality Portal. Washington (DC): National Water Quality Monitoring Council, United States Geological "
      "Survey (USGS), Environmental Protection Agency (EPA); 2021. https://doi.org/10.5066/P9QRKUVJ",
      hosts=("www.waterqualitydata.us",), also=("hatches",)),
    S("acis", "temp", "Applied Climate Information System (ACIS)", "NOAA Regional Climate Centers", "https://www.rcc-acis.org/", "PRISM's daily air temperatures, each summer since 1950, at the creeks.",
      "How warm each summer was beside the usual one, for the water-temperature estimate.", "all", "No terms stated by the service; the grids are PRISM's (see PRISM above).", hosts=("data.rcc-acis.org",)),
    S("attains", "temp", "ATTAINS: states' assessed and impaired waters", "U.S. Environmental Protection Agency, "
      "from the states' water quality assessments (Clean Water Act sections 303(d) and 305(b))",
      "https://www.epa.gov/waterdata/attains",
      "The waters each state assessed, with the causes it lists them as impaired for.",
      "The card's words on creeks a state lists as impaired because the water is too warm, low in oxygen, its pH too low or "
      "too high, or for metals or silt, where the state's own list (below) isn't read; words only, with no part in the "
      "fish score.", "all", GOV_NO_TERMS, "https://www.epa.gov/web-policies-and-procedures",
      "U.S. EPA, ATTAINS (Assessment, Total Maximum Daily Load Tracking and Implementation System)",
      hosts=("services.arcgis.com/cJ9YHowT8TU7DUyn",)),
    S("state_lists", "temp", "The states' own lists of impaired waters", "California State Water Resources Control Board; Oregon "
      "DEQ; Washington Department of Ecology; Vermont DEC; North Carolina DEQ; Pennsylvania DEP; Tennessee DEC",
      "https://www.epa.gov/tmdl/impaired-waters-and-tmdls-region",
      "Each state's newest list of waters that fail its standards, with the causes: California 2026, Oregon 2026, Washington's "
      "current one, Vermont 2024, North Carolina 2022, Pennsylvania 2026, Tennessee 2026 (which way a pH is off).",
      "The card's words on what a creek is listed for (waterlists.py); words only, with no part in the fish score.",
      ["st:CA", "st:OR", "st:WA", "st:VT", "st:NC", "st:PA", "st:TN"], "No licence stated on the services; state agencies' "
      "public data (checked 2026-12-29).", None, "The states' agencies as named",
      hosts=("gispublic.waterboards.ca.gov", "services.arcgis.com/uUvqNMGPm7axC2dD", "services.arcgis.com/6lCKYNJLvwTXqrmp",
             "anrmaps.vermont.gov", "services2.arcgis.com/kCu40SDxsCGcuUWO", "gis.dep.pa.gov",
             "services5.arcgis.com/bPacKTm9cauMXVfn")),
    S("usgs_temp", "temp", "USGS continuous water temperature (daily means)", "U.S. Geological Survey",
      "https://waterdata.usgs.gov/",
      "Water temperature logged every 15 minutes at USGS stream gauges, served as daily means by the Water Data API.",
      "The July–August temperatures of the gauged streams the water-temperature estimate is fitted to: a logger's "
      "summer, not one reading.",
      "all", "Public domain for the most part (USGS); USGS asks to be credited.", USGS_TERMS,
      "U.S. Geological Survey, Water Data for the Nation", hosts=("api.waterdata.usgs.gov",)),
    S("usgs_temp2024", "temp", "Compilation of multi-agency water temperature observations for U.S. streams, "
      "1894–2022", "U.S. Geological Survey (Oliver et al., 2024), from the US Forest Service's NorWeST, EcoSHEDS "
      "(USGS / UMass) and USGS records", "https://doi.org/10.5066/P9EMWZ35",
      "Daily stream temperatures from many agencies' loggers: in the West the NorWeST loggers of the national forests, "
      "state agencies, tribes and watershed councils; in the Northeast the EcoSHEDS loggers of Connecticut DEEP, "
      "Vermont Fish & Wildlife, volunteers and others.",
      "The July–August temperatures of logged streams the water-temperature estimate is fitted to (the maps show "
      "the estimate, not the loggers' records).",
      "all", "CC0 1.0 (public domain); the release asks that the original data providers be acknowledged.",
      "https://creativecommons.org/publicdomain/zero/1.0/",
      "Oliver, S.K., et al., 2024, Compilation of multi-agency water temperature observations for U.S. streams, "
      "1894-2022: U.S. Geological Survey data release, https://doi.org/10.5066/P9EMWZ35; with data from NorWeST "
      "(US Forest Service), EcoSHEDS (USGS / UMass Amherst) and their contributing agencies",
      hosts=("www.sciencebase.gov",), accessed=("_national/stream_temp_usgs2024/*.zip",)),
    S("shen2017", "temp", "Shenandoah National Park air and water temperature loggers, 2012–2016",
      "U.S. Geological Survey, Leetown Science Center (Johnson, Snyder & Hitt, 2017)",
      "https://doi.org/10.5066/F7B56H72",
      "Hourly water temperature at about 120 headwater sites in 17 Shenandoah watersheds.",
      "The July–August temperatures of Shenandoah's headwater creeks the water-temperature estimate is fitted to.",
      "pts:_national/stream_temp_shen2017/summer_sites.csv", "Public domain (USGS); USGS asks to be credited.", USGS_TERMS,
      "Johnson, Z.C., Snyder, C.D., and Hitt, N.P., 2017, Air-water temperature data for the study of groundwater "
      "influence on stream thermal regime: U.S. Geological Survey data release, https://doi.org/10.5066/F7B56H72",
      hosts=("www.sciencebase.gov",), accessed=("_national/stream_temp_shen2017/*.csv",)),
    S("ns204", "temp", "Southeast brook trout network: paired air and stream temperatures, 2010–2015",
      "U.S. Geological Survey and USDA Forest Service Southern Research Station (Valentine, Dolloff & Kanno, 2024)",
      "https://www.sciencebase.gov/catalog/item/635c2482d34ebe442504b33b",
      "Daily stream temperature at 204 loggers on brook trout streams from north Georgia to Pennsylvania.",
      "The July–August temperatures of brook trout headwaters the water-temperature estimate is fitted to.",
      "pts:_national/stream_temp_ns204/summer_sites.csv", "CC0 1.0 (public domain dedication).", USGS_TERMS,
      "Valentine, G.P., Dolloff, C.A., and Kanno, Y., 2024, Paired air and stream temperature measurements in the "
      "Southeastern United States from 2010 to 2015: U.S. Geological Survey data release",
      hosts=("www.sciencebase.gov",), accessed=("_national/stream_temp_ns204/*.csv",)),
    S("wtdb", "temp", "EcoSHEDS Water Temperature Database", "EcoSHEDS (USGS Eastern Ecological Science Center and "
      "UMass Amherst), from its contributing agencies and groups",
      "https://wtdb.ecosheds.org",
      "Daily stream temperatures of the Northeast's and Mid-Atlantic's loggers: Connecticut DEEP, Vermont Fish & "
      "Wildlife, NY DEC, Rhode Island DEM, Massachusetts, West Virginia DEP, the Forest Service, Trout Unlimited "
      "chapters, universities and watershed groups, to the summer just past.",
      "The July–August temperatures of logged streams the water-temperature estimate is fitted to (the maps show "
      "the estimate, not the loggers' records).",
      ["st:CT,MA,RI,VT,NY,PA,DE,MD,NJ,VA,WV"],
      "CC0 1.0 for the providers that accepted the database's agreement (VT Fish & Wildlife, NY DEC, NH Fish and "
      "Game, the Forest Service, Maine's agencies and others); the rest is public with no licence granted, and the "
      "export asks that those providers be contacted before their data is redistributed (the maps publish no logger "
      "records, only the estimate fitted to them).", "https://creativecommons.org/publicdomain/zero/1.0/",
      "EcoSHEDS Water Temperature Database (EcoSHEDS WTDB), https://wtdb.ecosheds.org, with water temperature data "
      "provided by its contributing agencies and groups", hosts=("wtdb.ecosheds.org",),
      accessed=("_national/stream_temp_wtdb/*",)),
    S("usace_temps", "temp", "Water temperatures below the Corps' dams", "U.S. Army Corps of Engineers",
      "https://cwms-data.usace.army.mil/cwms-data/",
      "The thermometers the Corps' districts keep at stream gauges below their dams (the Jackson River below Gathright Dam, hourly since 2011).",
      "The measured summer temperature on a creek's card at the thermometer, and of the water below a dam.", ["st:VA,WV"],
      "Public domain (a U.S. Government work).", None, "U.S. Army Corps of Engineers", hosts=("cwms-data.usace.army.mil",)),
    S("vt_streams", "temp", "Vermont EPSCoR Streams Project", "Vermont EPSCoR",
      "https://epscor.w3.uvm.edu/", "Stream temperatures read by hand at sites across Vermont, 2008 to 2019.",
      "Checks the water-temperature estimate on creeks it wasn't fitted to; read where no thermometer stands.", ["st:VT"],
      NONE_STATED, None, "Vermont EPSCoR Streams Project", hosts=("epscor.w3.uvm.edu",)),
    S("globe", "temp", "GLOBE stream water temperatures", "The GLOBE Program",
      "https://www.globe.gov/globe-data", "Single readings by schools at a few streams.", "As the Vermont Streams Project's readings.", ["st:VT,VA,WV,WY"],
      "Not read yet: the page of its data user guide gave our reader no text (2026-12-30).", None, "The GLOBE Program, www.globe.gov", hosts=("api.globe.gov",)),
    S("srbc_cim", "temp", "Continuous Instream Monitoring network", "Susquehanna River Basin Commission",
      "https://www.srbc.gov/continuous-instream-monitoring/",
      "Water temperature, pH, conductance and oxygen every 15 minutes at about 65 stations on Susquehanna basin "
      "streams, many of them trout streams, since 2010.",
      "The July–August temperatures of its stations the water-temperature estimate is fitted to.",
      ["st:PA"], NONE_STATED, None, "Susquehanna River Basin Commission, Continuous Instream Monitoring",
      hosts=("www.srbc.gov", "gis.srbc.gov")),
    S("cdec_temp", "temp", "California Data Exchange Center (CDEC): water temperature stations",
      "California Department of Water Resources and the operators that report to it (Reclamation, the Corps of "
      "Engineers, utilities, counties, irrigation districts)", "https://cdec.water.ca.gov/",
      "Hourly water temperature at river, canal and reservoir-release stations.",
      "The July–August temperatures of its stations the water-temperature estimate is fitted to (USGS gauges come "
      "from USGS itself).", ["st:CA"],
      "No terms on CDEC's pages, which link the Department of Water Resources' Conditions of Use.",
      "https://water.ca.gov/Conditions-of-Use", hosts=("cdec.water.ca.gov",)),
    S("ceden", "temp", "CEDEN water chemistry and habitat results (California Environmental Data Exchange Network)",
      "California State Water Resources Control Board, on the California Open Data Portal",
      "https://data.ca.gov/dataset/surface-water-chemistry-results",
      "Field and laboratory results of California's water quality programs, among them the water temperature read "
      "at each sampling visit, and the flow the survey crews measured.",
      "The July–August field water temperatures the water-temperature estimate is fitted to, beside the Water "
      "Quality Portal's; and the usual late-summer low flow on the cards of the creeks measured.", ["st:CA"],
      "No licence on the dataset's page (California Open Data Portal).", None,
      "California Environmental Data Exchange Network (CEDEN), State Water Resources Control Board",
      hosts=("data.ca.gov",)),
    S("tcc", "temp", "Tree canopy cover (NLCD TCC), latest year, 30 m", "USDA Forest Service",
      "https://data.fs.usda.gov/geodata/rastergateway/treecanopycover/",
      "The share of each 30 m cell under tree canopy, mapped from satellite imagery.",
      "Shade on each creek, with the terrain's own shade, in the fish score; the latest year, so recent fires show.",
      "all", GOV_NO_TERMS, USFS_TERMS, hosts=("imagery.geoplatform.gov",)),

    # ---- trout ----
    S("cdfw", "trout", "California Department of Fish and Wildlife (BIOS)",
      "California Department of Fish and Wildlife", "https://wildlife.ca.gov/Data/BIOS",
      "Designated Heritage and Wild Trout Waters, the Heritage and Wild Trout Program's surveys, and trout planting "
      "(stocking) locations; and its yearly Provisional Stocking Document (every water it plans to stock, with the "
      "species, size, program and months).",
      "Trout waters on the map, the surveys (trout found or not), the trout, char and salmon its high mountain lake "
      "surveys [ds102] caught or didn't, with how each looked (CDFW's, the Sierra Lakes Inventory Project's and Redwood "
      "Sciences Lab's, 1995 on: the lakes' fish), the lakes where it takes trout out for frogs [ds103], the last year's stocking and the species each water "
      "is stocked with in the popups and the "
      "fish score; the public boat launches of its fishing guide (California's boating facility survey) as official fishing access sites and boat ramps (the \"Fishing access & boat ramps\" layer, where routes may start).",
      "src:cdfw_trout", "CC BY 4.0: free to use with credit; BIOS's citation satisfies it.", CC_BY,
      "California Department of Fish and Wildlife, Biogeographic Information and Observation System (BIOS): "
      "Designated Heritage and Wild Trout Waters [ds1356], Planting Location [ds2897], Heritage and Wild Trout "
      "Program data. https://wildlife.ca.gov/Data/BIOS",
      hosts=("services2.arcgis.com/Uq9r85Potqm3MfRV", "wildlife.ca.gov", "nrm.dfg.ca.gov"), also=("trails",)),
    S("ct_deep", "trout", "Connecticut DEEP fisheries data",
      "Connecticut Department of Energy and Environmental Protection",
      "https://portal.ct.gov/deep/fishing",
      "Fish community samples (wild and stocked trout told apart), stocked streams and lakes, fisheries management "
      "areas (Wild Trout and Trout Management Areas), boat launches, and lake depth contours (1959–2002 surveys).",
      "Trout waters and records, the stocked trout lakes, lake access and lake depths; its boat launches as official fishing access sites and boat ramps (the \"Fishing access & boat ramps\" layer, where routes may start).",
      "src:ct_trout",
      "CC0 (no rights reserved) for the management areas, boat launches and depth contours; no licence stated on "
      "the fish samples and stocking layers.", "https://creativecommons.org/publicdomain/zero/1.0/", "CT DEEP",
      hosts=("services1.arcgis.com/FjPcSmEFuDYlIdKC", "portal.ct.gov", "www.ct.gov"), also=("lakes", "trails")),
    S("vt_anr", "trout", "Vermont Fish & Wildlife and Agency of Natural Resources",
      "Vermont Agency of Natural Resources", "https://vtfishandwildlife.com/",
      "Brook trout waters (catchments with wild brook trout), the stocking search (every stocked stretch, its towns, "
      "species and fish; every year since 2009 kept), the proposed stocking plan, the 2023 stocking stops and the 2021 "
      "stocking list, fishing access areas, "
      "special-regulation lakes, and lake soundings (bathymetry, compiled 2020).",
      "Trout waters and stocking records, lake access and rules, and lake depth contours" + _acc("vtfw", "; its fishing "
      "access areas as official fishing access sites and boat ramps (the \"Fishing access & boat ramps\" layer, where "
      "routes may start)") + ".",
      ["src:vt_trout"] + ([] if "vtfw" in _ACC_OUT else ["acc:Vermont F&W"]),
      "Fishing access areas: Creative Commons Attribution-ShareAlike 4.0 (Vermont Open Geodata Portal): free to use "
      "with credit, and what the maps make from them (the access lines in Vermont lake popups" + _acc("vtfw", " and the "
      "access points") + ") is shared under the same licence. No licence stated on the other layers.", CC_BY_SA,
      "Vermont Agency of Natural Resources, Fish & Wildlife Department",
      hosts=("anrmaps.vermont.gov", "vtfishandwildlife.com", "anrweb.vt.gov"), also=("lakes", "trails"), bysa=True),
    S("va_dwr", "trout", "Virginia Department of Wildlife Resources", "Virginia Department of Wildlife Resources",
      "https://dwr.virginia.gov/",
      "The cold-water stream survey (wild trout streams, classes I–IV), stocked trout reaches and lakes, the daily "
      "stocking archive since 2016, the catchable trout stocking plan, the monthly, pre-announced, youth-only and urban "
      "stocking lists, the warmwater stocking summaries and its alerts (kept), public fishing lakes, the Lake "
      "Robertson depth map, and the Fish and Wildlife Information Service's species observations (fish surveys, "
      "collection permits' reports and other records; rare species' sites withheld); its trout map's sections and "
      "its pages of special regulation and delayed harvest waters.",
      "Trout waters and stocking records, the trout species DWR's observations record (the species filter and the "
      "popup), the names of its river sections with where each runs (the map, the cards and the search), its surveys "
      "in the cards' fish history, lake access and boat rules, Lake Robertson's depth" + _acc("vadwr", "; its "
      "boating access locations as official fishing access sites and boat ramps (the \"Fishing access & boat ramps\" "
      "layer, where routes may start)") + _pub("; which stretches it lists for the public, its landowner-permit waters, its "
      "maps of four special-regulation waters' open and closed parts, and the access points on its river pages (the "
      "\"Where you can fish\" layers and the stream popups)") + ".",
      "src:va_trout",
      "DWR's GIS data disclaimer: its data \"are available by permission of the Virginia Department of Wildlife "
      "Resources\" and are to be cited as below; no licence stated.", "https://dwr.virginia.gov/gis/gis-data-disclaimer/",
      "Trout Stocked Streams. 2017. Virginia Department of Game and Inland Fisheries." + _acc("vadwr", " Boating Access "
      "Locations. 2026. Virginia Department of Wildlife Resources."),
      hosts=("services.dwr.virginia.gov", "dwr.virginia.gov"), also=("lakes", "trails")),
    S("ga_dnr", "trout", "Georgia DNR Wildlife Resources trout data", "Georgia Department of Natural Resources",
      "https://georgiawildlife.com/fishing/trout",
      "Designated trout streams, recently stocked streams and this year's standardized trout sampling, and the "
      "Wildlife Resources Division's water access points (boat ramps, bank fishing, canoe access) and its upper limits "
      "of navigability of Georgia's rivers.",
      "Trout waters and trout records; below a river's upper limit of navigability, the stream popups' navigable "
      "river line; the water access points as official fishing access sites and boat ramps (the \"Fishing access & boat ramps\" layer, where routes may start).", "src:ga_trout",
      NONE_STATED, "Georgia Department of Natural Resources, Wildlife Resources Division",
      hosts=("services6.arcgis.com/9QlSLDqa0P1cHLhu", "georgiawildlife.com", "gadnrwrd.maps.arcgis.com"), also=("trails",)),
    S("wgfd", "trout", "Wyoming Game and Fish fishing guides", "Wyoming Game and Fish Department",
      "https://wgfd.wyo.gov/fishing-boating",
      "The fishing guide's streams (ribbon classes and game fish) and lakes (game fish, class, depths), and the "
      "native cutthroat waters of the Cutt-Slam.",
      "Trout waters, wild brook trout water, and the fish, depths and access of Jackson's lakes; the fishing guide's "
      "boat ramps, the Public Access Areas and the float-fishing river access points as "
      "official fishing access sites and boat ramps (the \"Fishing access & boat ramps\" layer, where routes may start).",
      "src:wy_trout", "No licence stated; WGFD's geospatial data page gives a disclaimer only.",
      "https://wgfd.wyo.gov/geospatial-data", "Wyoming Game and Fish Department",
      hosts=("services6.arcgis.com/cWzdqIyxbijuhPLw", "wgfd.wyo.gov"), also=("lakes", "trails")),
    S("streamnet", "trout", "StreamNet fish distribution",
      "Pacific States Marine Fisheries Commission (StreamNet and CalFish); data from Idaho Department of Fish and Game, "
      "Oregon Department of Fish and Wildlife, Washington Department of Fish and Wildlife and California Department of "
      "Fish and Wildlife",
      "https://www.streamnet.org/",
      "Fish distribution by stream from the western states' agencies (the 2026-03-12 compilation for salmon and "
      "steelhead); the agencies' yearly counts of salmon, steelhead and trout (Fish Monitoring Time Series).",
      "Idaho Fish and Game's Yellowstone cutthroat trout streams on the Idaho side of the Jackson map; the Chinook, coho, "
      "sockeye, pink and chum salmon, kokanee, steelhead, golden trout, bull trout and mountain whitefish streams of the "
      "species filter on the California, Oregon and Washington maps, and the counts with their years there and in Idaho.",
      ["src:id_trout", "src:cdfw_trout", "src:or_trout", "src:wa_trout"],
      "No licence on the map service; StreamNet's data use agreements cover its data downloads.",
      "https://www.streamnet.org/resources/exchange-tools/data-agreements/",
      "StreamNet and CalFish, Pacific States Marine Fisheries Commission; data from the state fish and wildlife agencies",
      hosts=("gis.psmfc.org",)),
    S("odfw_fhd", "trout", "Oregon Fish Habitat Distribution", "Oregon Department of Fish and Wildlife",
      "https://nrimp.dfw.state.or.us/nrimp/default.aspx?pn=fishhabitatdistdata",
      "Where each fish species lives in Oregon's streams and lakes, by use (spawning, rearing, migration, resident) and "
      "by what each record rests on, compiled by ODFW with other state, federal and tribal agencies.",
      "Trout waters (rainbow, redband, cutthroat, bull, brook and brown trout) on the Oregon maps.", "src:or_trout",
      "The map service calls it \"Public fish habitat distribution data\", provided as is; no licence is stated, and the "
      "NRIMP site's footer reads \"All rights reserved\".", None,
      "Oregon Department of Fish and Wildlife, Oregon Fish Habitat Distribution",
      hosts=("nrimp.dfw.state.or.us",)),
    S("wdfw_swifd", "trout", "Washington fish distribution (SWIFD)", "Washington Department of Fish and Wildlife",
      "https://geodataservices.wdfw.wa.gov/arcgis/rest/services/MapServices/SWIFD/MapServer",
      "The Statewide Washington Integrated Fish Distribution: where each fish species is documented, presumed or "
      "potentially found in Washington's streams.",
      "Trout waters (rainbow, cutthroat, bull, brook and brown trout) on the Washington side of the maps.", "src:wa_trout",
      "No licence stated on the map service.", None, "Washington Department of Fish and Wildlife, SWIFD",
      hosts=("geodataservices.wdfw.wa.gov", "wdfw.wa.gov"), also=("trails",)),
    S("odfw_stocking", "trout", "Oregon trout stocking schedule and sites", "Oregon Department of Fish and Wildlife",
      "https://myodfw.com/fishing/species/trout/stocking-schedule",
      "ODFW's weekly trout stocking schedule (the legal, trophy and brood trout planned for each water and week) and "
      "its trout stocking sites, which ODFW keeps as four regional Google My Maps "
      "(https://myodfw.com/articles/trout-stocking-maps).",
      "Stocking records on the Oregon maps, and the stocked-trout score's season and stocking amount on Oregon's "
      "stocked streams.", "src:or_trout",
      "No licence is stated on the schedule page or the sites maps (checked 2026-12-01).", None,
      "Oregon Department of Fish and Wildlife, trout stocking schedule and stocking sites",
      hosts=("dfw.state.or.us/fish/hatchery", "myodfw.com", "www.google.com")),
    S("wdfw_plants", "trout", "Washington fish plants", "Washington Department of Fish and Wildlife",
      "https://data.wa.gov/d/6fex-3r7d",
      "Every fish release from Washington's hatcheries, with the place, date, species, life stage and number "
      "released (data.wa.gov, \"WDFW-Fish Plants\").",
      "The stocked-trout score's season and stocking amount on Washington streams stocked with catchable trout, and "
      "their species in the popups and the species filter.",
      "src:wa_trout", "No licence stated on the dataset (checked 2026-12-01).", None,
      "Washington Department of Fish and Wildlife, WDFW-Fish Plants (data.wa.gov)",
      hosts=("data.wa.gov",)),
    # (2026-12-03: the agencies' per-water stocking reports, the user's "have you found the specific stocking reports
    # for the different rivers? those exist and should be accounted for"; no licence is stated on any of them)
    S("wgfd_stocking", "trout", "Wyoming fish stocking report", "Wyoming Game and Fish Department",
      "https://wgfapps.wyo.gov/FishStock/FishStock",
      "Every stocking since 1985 by water, with the month, species or strain, number and average length.",
      "Stocked water, its season and stocking amount for the stocked-trout score, and the species stocked in the "
      "popups and the species filter.", "src:wy_trout", "No licence stated (checked 2026-12-03).", None,
      "Wyoming Game and Fish Department, Fish Stocking Report", hosts=("wgfapps.wyo.gov/fishstock",)),
    S("vadwr_daily", "trout", "Virginia daily trout stocking schedule", "Virginia Department of Wildlife Resources",
      "https://dwr.virginia.gov/fishing/trout-stocking-schedule/",
      "Each day's trout stockings since October 2016: the date, county, water and stretch, and the species stocked.",
      "Stocked water and its stocking dates for the stocked-trout score, the species stocked in the popups and "
      "the species filter, and every year's stockings in the cards' fish history.", "src:va_trout", "No licence stated (checked 2026-12-03).", None,
      "Virginia Department of Wildlife Resources, Daily Trout Stocking Schedule",
      hosts=("servicesdev.dwr.virginia.gov", "dwr.virginia.gov/fishing/trout-stocking-schedule",)),
    S("wvdnr", "trout", "West Virginia Division of Natural Resources", "West Virginia Division of Natural Resources",
      "https://wvdnr.gov/fishing/fish-stocking/",
      "Its trout distribution on NHDPlus reaches (verified and high-likelihood trout water), its stocked trout streams "
      "and coldwater regulations (the stretch stocked, how often, catch-and-release, fly-fishing only, delayed "
      "harvest), its daily list of the waters stocked each day (the public sheet behind its fish-stocking page), its "
      "public fishing access sites and its public fishing lake depth contours.",
      "Trout waters, stocked water and its stocking dates and season for the stocked-trout score" + _acc("wvdnr", "; its "
      "public fishing access sites as official fishing access sites and boat ramps (the \"Fishing access & boat ramps\" "
      "layer, where routes may start)") + "; the names of its stocked river sections and the cards' fish history; the "
      "depths of West Virginia's public fishing lakes.", "src:wv_trout",
      "WVDNR's terms for its GIS data (checked 2026-12-10): use and derivative products allowed with credit to the West "
      "Virginia Division of Natural Resources and a link to it; no exact copy of a whole dataset passed on; not an "
      "official WVDNR product, and no endorsement by WVDNR implied. Information may change: check current regulations "
      "and conditions with WVDNR (https://wvdnr.gov/).",
      "https://www.arcgis.com/home/item.html?id=6ece3d6f397c41c7ac44071b1e8307da",
      "West Virginia Division of Natural Resources (https://wvdnr.gov/)",
      hosts=("services9.arcgis.com/sqbkdxlkuqjulgtx", "wvdnr.gov", "www.arcgis.com/sharing/rest/content/items/217289890c2445c7bb3f7b22d5a2b0d5", "docs.google.com/spreadsheets/d/1jsvuo0wxsiupg0qppb_xgdqe4sqpp8krqxiyytckghy",
             "services6.arcgis.com/cgi8zn9oo7u9df6z/arcgis/rest/services/wv_nhd_troutdistribution")),
    S("masswildlife", "trout", "MassWildlife trout stocking report", "Massachusetts Division of Fisheries and Wildlife",
      "https://www.mass.gov/info-details/trout-stocking-report",
      "This season's trout stockings by water and town, with the species and the date (its stocking map's table), "
      "and its Coldwater Fisheries Resources (waters where coldwater fish reproduce).",
      "Stocked water and its stocking dates for the stocked-trout score, and the species stocked.", "src:ma_trout",
      "No licence stated; the map's layers carry a no-warranty disclaimer (checked 2026-12-03).", None,
      "MassWildlife, Trout Stocking Report; Coldwater Fisheries Resources (MassGIS)",
      hosts=("services1.arcgis.com/7ijyytjctkszs1lr", "arcgisserver.digital.mass.gov/arcgisserver/rest/services/agol/dfw_cfr")),
    S("ridem_trout", "trout", "RIDEM trout-stocked rivers", "Rhode Island Department of Environmental Management",
      "https://risegis.ri.gov/hosting/rest/services/RIDEM/surface_water/FeatureServer/0",
      "Rhode Island's rivers, with those it stocks with trout marked.",
      "Stocked water for the stocked-trout score.", "src:ri_trout", "No licence stated (checked 2026-12-03).", None,
      "Rhode Island Department of Environmental Management",
      hosts=("www.ri.gov/press", "risegis.ri.gov", "services2.arcgis.com/s8zzg9pg23jueexq")),   # (RIGIS's copy on ArcGIS Online, the fallback)
    S("md_dnr_stocking", "trout", "Maryland trout stocking", "Maryland Department of Natural Resources",
      "https://dnr.maryland.gov/fisheries/Pages/trout/stocking.aspx",
      "This year's trout stockings with the date, place, number and species, and the stocked places' lines; DNR's "
      "wild trout watersheds and trout management areas; MDE's designated uses (Use III natural trout, Use IV "
      "recreational trout waters).",
      "Stocked water, its stocking dates and amount for the stocked-trout score, and the species stocked.",
      "src:md_trout", "No licence stated (checked 2026-12-03).", None,
      "Maryland Department of Natural Resources; Maryland Department of the Environment (designated uses)",
      hosts=("dnr.maryland.gov/fisheries", "webapps02.dnr.state.md.us/dnrtroutstockingapi", "dnr.geodata.md.gov", "mde.geodata.md.gov",
             "services.arcgis.com/njfnhdsucentvyjw")),
    S("fws_hatcheries", "trout", "National fish hatcheries' pages", "U.S. Fish and Wildlife Service", "https://www.fws.gov/program/national-fish-hatchery-system",
      "Where the Chattahoochee Forest and Dale Hollow hatcheries say they stock trout, and the hatcheries' releases by state (2023).", "Stocked waters in Georgia and Tennessee that no state list names.", ["st:GA,TN"],
      "A U.S. Government work; no terms found on the pages.", hosts=("www.fws.gov/fish-hatchery", "www.fws.gov/page")),
    S("fpc", "trout", "Fish Passage Center hatchery releases", "Fish Passage Center (Columbia Basin)", "https://www.fpc.org/", "Releases of hatchery salmon and steelhead in the Columbia basin.",
      "Kept with the hatchery records; nothing is drawn from it.", ["st:WA,OR"], "No licence stated on the page.", hosts=("www.fpc.org",)),
    S("scdnr_stocking", "trout", "SCDNR weekly trout stocking summary", "South Carolina Department of Natural Resources",
      "https://www.dnr.sc.gov/fish/stocking/results.html",
      "The rivers and lakes stocked each day this week and last (kept a week a build), and the trout water classes "
      "(Trout Natural, Put-Grow-Take, Put-Take).",
      "Stocked water and its stocking dates for the stocked-trout score.", "src:sc_trout",
      "No licence stated (checked 2026-12-03).", None,
      "South Carolina Department of Natural Resources; SC Department of Environmental Services (water classes)",
      hosts=("hatcheries.dnr.sc.gov", "www.dnr.sc.gov/fish/stocking", "gis.des.sc.gov")),
    S("njfw_trout", "trout", "New Jersey trout waters", "New Jersey Department of Environmental Protection",
      "https://dep.nj.gov/njfw/fishing/freshwater/trout-stocking-information/",
      "Fish & Wildlife's wild trout streams, trout conservation and catch-and-release areas, trout-stocked streams and "
      "the season's stocking schedule (planned dates and numbers); NJDEP's trout production and maintenance water "
      "classes.", "Wild and designated trout water, stocked water and its stocking dates and amount.", "src:nj_trout",
      "NJDEP Data Distribution Agreement: no warranty, no duty to update (checked 2026-12-03).", None,
      "New Jersey Department of Environmental Protection, Division of Fish & Wildlife",
      hosts=("services1.arcgis.com/qwdnfrs7lkpq4g4q", "mapsdep.nj.gov")),
    S("mtfwp_stocking", "trout", "Montana fish stocking records", "Montana Fish, Wildlife & Parks",
      "https://myfwp.mt.gov/fishMT/plants/plantreport",
      "Every stocking since 1923 at its site, with the date, species and strain, number and size.",
      "Stocked water, its stocking dates and amount for the stocked-trout score, and the species stocked; every species kept.",
      "src:mt_trout", "Published for public use as is; credit Montana Fish, Wildlife & Parks and the data date (checked 2026-12-03).", None, "Montana Fish, Wildlife & Parks", hosts=("fwp.mt.gov", "myfwp.mt.gov", 'services3.arcgis.com/cdxz8r11ht0mgzg1',)),
    S("cpw_stocking", "trout", "Colorado trout stocking", "Colorado Parks and Wildlife",
      "https://cpw.state.co.us/activities/fishing/fishing-awards-and-records/fish-stocking-report",
      "The Fishing Atlas's fishing spots marked stocked, and the weekly trout stocking report.",
      "Stocked water, its stocking dates and amount for the stocked-trout score, and the species stocked; every species kept.",
      "src:co_trout", "No licence stated (checked 2026-12-03).", None, "Colorado Parks and Wildlife", hosts=('ndismaps.nrel.colostate.edu', 'cpw.state.co.us/activities/fishing')),
    S("udwr_stocking", "trout", "Utah fish stocking report", "Utah Division of Wildlife Resources",
      "https://dwrapps.utah.gov/fishstocking/Fish",
      "Every stocking by water and county, with the species, number, length and date (2002 on).",
      "Stocked water, its stocking dates and amount for the stocked-trout score, and the species stocked; every species kept.",
      "src:ut_trout", "No licence stated (checked 2026-12-03).", None, "Utah Division of Wildlife Resources", hosts=("dwrmapserv.utah.gov", 'dwrapps.utah.gov/fishstocking',)),
    S("ndow_stocking", "trout", "Nevada stocking updates", "Nevada Department of Wildlife",
      "https://www.ndow.org/get-outside/fishing-stocking-reports/",
      "Each water's stockings with the number, species, length and date.",
      "Stocked water, its stocking dates and amount for the stocked-trout score, and the species stocked; every species kept.",
      "src:nv_trout", "No licence stated (checked 2026-12-03).", None, "Nevada Department of Wildlife", hosts=("www.ndow.org/get-outside/fishing", 'www.ndow.org/wp-json/wp/v2/waters',)),
    S("nmdgf_streams", "trout", "New Mexico fishing streams", "New Mexico Department of Game and Fish",
      "https://wildlife.dgf.nm.gov/fishing/",
      "Fishing streams with their management: stocked (put-and-take, put-grow-and-take, supplemental) and wild.",
      "Stocked water, its stocking dates and amount for the stocked-trout score, and the species stocked; every species kept.",
      "src:nm_trout", "No licence stated (checked 2026-12-03).", None, "New Mexico Department of Game and Fish", hosts=('services2.arcgis.com/cjbw1bvhk4db3woa',)),
    S("azgfd_waters", "trout", "Arizona fishing waters", "Arizona Game and Fish Department",
      "https://www.azgfd.com/fishing-2/where-to-fish/",
      "Fishing waters, stocked or not, with the stocking in words.",
      "Stocked water, its stocking dates and amount for the stocked-trout score, and the species stocked; every species kept.",
      "src:az_trout", "No licence stated (checked 2026-12-03).", None, "Arizona Game and Fish Department", hosts=("content.govdelivery.com/accounts/azgfd", "docs.google.com/spreadsheets", 'utility.arcgis.com/usrsvcs/servers/a463165bec8d46a1927bcd8c3788aa19',)),
    S("nhfg_stocking", "trout", "New Hampshire stocking report", "New Hampshire Fish and Game Department",
      "https://www.wildlife.nh.gov/fishing-new-hampshire/stocking-report",
      "This season's stockings by water and town, with the date, species, age class and number.",
      "Stocked water, its stocking dates and amount for the stocked-trout score, and the species stocked; every species kept.",
      "src:nh_trout", "General reference only, not for legal use (checked 2026-12-03).", None, "New Hampshire Fish and Game Department", hosts=('services8.arcgis.com/hg1b9egwk1i5p300',)),
    S("kdfwr_stocking", "trout", "Kentucky fish stocking maps", "Kentucky Department of Fish and Wildlife Resources",
      "https://fw.ky.gov/Fish/Pages/Fish_Stocking.aspx",
      "Each stocking site with the year's number of each species (a map a year).",
      "Stocked water, its stocking dates and amount for the stocked-trout score, and the species stocked; every species kept.",
      "src:ky_trout", "No licence stated (checked 2026-12-03).", None, "Kentucky Department of Fish and Wildlife Resources", hosts=('www.google.com/maps/d/kml',)),
    S("adfg_aldat", "trout", "Alaska lake stocking", "Alaska Department of Fish and Game",
      "https://www.adfg.alaska.gov/SF_Lakes/",
      "The Alaska Lake Database's stocked lakes and each lake's stockings (date, species, length, number).",
      "Collected and kept (every species) for a map in the state; no map reads it yet.",
      "st:AK", "No licence stated (checked 2026-12-03).", None, "Alaska Department of Fish and Game, Alaska Lake Database",
      hosts=('www.adfg.alaska.gov/sf_lakes',)),
    S("adcnr_sipsey", "trout", "Sipsey Fork trout stocking", "Alabama Department of Conservation and Natural Resources",
      "https://www.outdooralabama.com/rivers-and-mobile-delta/sipsey-fork-below-smith-lake",
      "The monthly rainbow trout stocking schedule of the Sipsey Fork below Smith Dam.",
      "Collected and kept (every species) for a map in the state; no map reads it yet.",
      "st:AL", "No licence stated (checked 2026-12-03).", None, "Alabama Department of Conservation and Natural Resources",
      hosts=('www.outdooralabama.com/rivers-and-mobile-delta',)),
    S("dlnr_dar_trout", "trout", "Kōkeʻe trout season", "Hawaii Department of Land and Natural Resources, Division of Aquatic Resources",
      "https://dlnr.hawaii.gov/dar/",
      "The yearly posts on the rainbow trout stocked in Puʻu Lua Reservoir.",
      "Collected and kept (every species) for a map in the state; no map reads it yet.",
      "st:HI", "No licence stated (checked 2026-12-03).", None, "Hawaii DLNR Division of Aquatic Resources",
      hosts=('dlnr.hawaii.gov',)),
    S("nmdgf_weekly", "trout", "New Mexico weekly stocking reports", "New Mexico Department of Game and Fish",
      "https://wildlife.dgf.nm.gov/fishing/weekly-report/fish-stocking-archive/",
      "Every weekly stocking report since 2020: the water, species, length, pounds, number and date of each stocking.",
      "Collected and kept (every species) for a map in the state; no map reads it yet.",
      "st:NM", "No licence stated (checked 2026-12-03).", None, "New Mexico Department of Game and Fish",
      hosts=('wildlife.dgf.nm.gov',)),
    S("padep_ch93", "trout", "Pennsylvania Chapter 93 stream uses", "Pennsylvania Department of Environmental Protection",
      "https://www.dep.pa.gov/Business/Water/CleanWater/WaterQuality/Pages/default.aspx",
      "Chapter 93's designated uses of every stream (cold water fishes, high quality, exceptional value, trout "
      "stocking) and the existing uses DEP has evaluated, with the qualifier that earned them; the 98 streams given "
      "High Quality by the final rule of July 11, 2026 (56 Pa.B. 4034), which DEP's layer doesn't hold yet.",
      "Designated trout water: streams designated for cold water fishes or trout stocking, and their labels.",
      "src:pa_trout", "No licence stated (checked 2026-12-10); the rule's list: state regulation (Pennsylvania Bulletin, "
      "read 2026-12-25).", None, "Pennsylvania Department of Environmental Protection",
      hosts=("gis.dep.pa.gov", "www.pacodeandbulletin.gov")),
    S("wvdep_b2", "trout", "West Virginia designated trout use streams", "West Virginia Department of Environmental Protection",
      "https://dep.wv.gov/WWE/Programs/wqs/Pages/default.aspx",
      "The streams designated for trout use (Category B2 trout waters, 47CSR2), whole or in part.",
      "Designated trout water and its label.", "src:wv_trout", "No licence stated (checked 2026-12-10).", None,
      "West Virginia Department of Environmental Protection", hosts=("tagis.dep.wv.gov",)),
    S("gaepd_uses", "trout", "Georgia designated uses", "Georgia Environmental Protection Division",
      "https://epd.georgia.gov/",
      "Designated uses of every NHD stream line, with primary (self-sustaining) and secondary (stocked) trout streams.",
      "Primary trout streams as designated trout water; secondary trout streams as a water class (no score).",
      "src:ga_trout", "No licence stated (checked 2026-12-10).", None, "Georgia Environmental Protection Division", hosts=('services1.arcgis.com/p0dljwtoajhu8zq2',)),
    S("vadeq_trout", "trout", "Virginia water quality standards trout waters", "Virginia Department of Environmental Quality",
      "https://www.deq.virginia.gov/",
      "Class VI natural and class V stockable trout waters, and Exceptional State Waters (Tier III).",
      "Natural trout waters as designated trout water; stockable trout waters as a water class (no score).",
      "src:va_trout", "No licence stated (checked 2026-12-10).", None, "Virginia Department of Environmental Quality", hosts=('apps.deq.virginia.gov',)),
    S("ncdeq_tr", "trout", "North Carolina trout waters classification", "North Carolina Department of Environmental Quality",
      "https://www.deq.nc.gov/",
      "The Trout Waters (Tr) supplemental classification of streams, and the schedule of every classified stream (which side creeks "
      "have a class of their own).",
      "Designated trout water.",
      "src:nc_trout", "No licence stated (checked 2026-12-10).", None, "North Carolina Department of Environmental Quality", hosts=('services2.arcgis.com/kcu40sdxscgcuuwo',)),
    S("ordeq_fishuse", "trout", "Oregon fish use designations", "Oregon Department of Environmental Quality",
      "https://www.oregon.gov/deq/",
      "The water quality standards' fish uses of every NHD reach (bull trout spawning and rearing, redband and Lahontan cutthroat trout read).",
      "Designated trout water.",
      "src:or_trout", "No licence stated (checked 2026-12-10).", None, "Oregon Department of Environmental Quality", hosts=('services.arcgis.com/uuvqnmgpm7axc2dd',)),
    S("wdfw_rules", "trout", "Washington trout rules", "Washington Department of Fish and Wildlife",
      "https://wdfw.wa.gov/fishing/regulations",
      "The trout rules of the 2025-26 pamphlet by water: catch-and-release and selective gear waters read.",
      "Designated trout water.",
      "src:wa_trout", "No licence stated (checked 2026-12-10).", None, "Washington Department of Fish and Wildlife", hosts=('services.arcgis.com/rcya3vexsavbgudp',)),
    S("ca_basinplan", "trout", "California Basin Plan beneficial uses", "California State Water Resources Control Board and Regional Water Boards",
      "https://www.waterboards.ca.gov/",
      "Beneficial uses COLD (cold freshwater habitat) and SPWN (spawning) by water.",
      "Water classes (no score).",
      "src:cdfw_trout", "No licence stated (checked 2026-12-10).", None, "California Water Boards", hosts=('gispublic.waterboards.ca.gov',)),
    S("wydeq_uses", "trout", "Wyoming designated uses", "Wyoming Department of Environmental Quality",
      "https://deq.wyoming.gov/water-quality/",
      "Designated uses of Wyoming's waters (cold-water aquatic life read).",
      "A water class (no score).",
      "src:wy_trout", "No licence stated (checked 2026-12-10).", None, "Wyoming Department of Environmental Quality", hosts=('services6.arcgis.com/ttxlb6qyngssaruk',)),
    S("yct_assessment", "trout", "Yellowstone cutthroat trout range-wide assessment 2025", "Montana Fish, Wildlife & Parks, for the states' fish agencies",
      "https://fwp.mt.gov/",
      "Current Yellowstone cutthroat trout populations on streams, with their fish a mile and genetic status, and the other trout among them.",
      "Designated trout water; the other trout for the species filter only.",
      "src:wy_trout", "No licence stated (checked 2026-12-10).", None, "Montana Fish, Wildlife & Parks and the Yellowstone cutthroat trout assessment partners", hosts=('fwp-gis.mt.gov',)),
    S("oprd_scenic", "trout", "Oregon State Scenic Waterways", "Oregon Parks and Recreation Department",
      "https://www.oregon.gov/oprd/",
      "Centerlines of the state-designated scenic waterways.",
      "A water class (no score).",
      "src:or_trout", "No licence stated (checked 2026-12-10).", None, "Oregon Parks and Recreation Department", hosts=('maps.dsl.state.or.us',)),
    S("usfs_edna", "trout", "Aquatic eDNAtlas", "USDA Forest Service, Rocky Mountain Research Station",
      "https://www.fs.usda.gov/rm/boise/AWAE/projects/the-aquatic-eDNAtlas-project.html",
      "Water samples tested for the DNA of single species, with the date and whether it was found.",
      "A sighting record where a salmonid or char was found; where one was not, a line on the card (no score).",
      "src:edna", "No licence stated (checked 2026-12-10).", None, "USDA Forest Service Aquatic eDNAtlas (Rocky Mountain Research Station)", hosts=('apps.fs.usda.gov/fsgisx02',)),
    S("lct_populations", "trout", "Lahontan cutthroat trout populations", "Trout Unlimited and the Lahontan cutthroat trout range-wide data partners",
      "https://www.tu.org/",
      "Current Lahontan cutthroat trout populations on streams.",
      "Designated trout water.",
      "src:cdfw_trout", "No licence stated (checked 2026-12-10).", None, "Trout Unlimited and its Lahontan cutthroat trout data partners", hosts=('services1.arcgis.com/754bervmivq3rqsf8',)),
    S("cdfw_regs_map", "trout", "California mapped fishing regulations and spawning areas", "California Department of Fish and Wildlife",
      "https://wildlife.ca.gov/Regulations",
      "Mapped special regulation waters (CCR title 14, 7.50) and the spawning areas of Fish and Game Code 1505.",
      "Water classes (no score).",
      "src:cdfw_trout", "No licence stated (checked 2026-12-10).", None, "California Department of Fish and Wildlife", hosts=('services2.arcgis.com/uq9r85potqm3mfrv',)),
    S("ct_broodstock", "trout", "Connecticut broodstock Atlantic salmon sections", "Connecticut Department of Energy and Environmental Protection",
      "https://portal.ct.gov/deep/fishing",
      "Stocked sections for broodstock Atlantic salmon.",
      "A water class (no score).",
      "src:ct_trout", "No licence stated (checked 2026-12-10).", None, "Connecticut Department of Energy and Environmental Protection", hosts=('services1.arcgis.com/fjpcsmefudylidkc',)),
    S("nj_brook_zone", "trout", "New Jersey Brook Trout Conservation Zone", "New Jersey Division of Fish and Wildlife",
      "https://dep.nj.gov/njfw/",
      "The legal zone where brook trout are catch and release.",
      "A water class (no score).",
      "src:nj_trout", "No licence stated (checked 2026-12-10).", None, "New Jersey Division of Fish and Wildlife", hosts=("www.eregulations.com/newjersey", 'services1.arcgis.com/qwdnfrs7lkpq4g4q',)),
    S("tn_scenic", "trout", "Tennessee State Scenic Rivers", "Tennessee Department of Environment and Conservation",
      "https://www.tn.gov/environment/program-areas/rf-recreation-educational-services/natural-areas/tn-scenic-rivers.html",
      "The state-designated scenic river segments and their class.", "A water class (no score).",
      "src:wsr", "No licence stated (checked 2026-12-10).", None, "Tennessee Department of Environment and Conservation",
      hosts=('services5.arcgis.com/bpacktm9caumxvfn',)),
    S("ctdeep_daily", "trout", "CT DEEP current stocking report", "Connecticut Department of Energy and Environmental Protection",
      "https://portal.ct.gov/-/media/deep/fishing/weekly_reports/currentstockingreport.pdf",
      "This season's trout and salmon stockings by water and town, with the dates stocked (\"The Daily Cast\").",
      "Stocked water and its stocking dates for the stocked-trout score.", "src:ct_trout",
      "No licence stated (checked 2026-12-03).", None, "Connecticut DEEP Fisheries Division",
      hosts=("portal.ct.gov/-/media/deep/fishing/weekly_reports",)),
    S("ncwrc_schedule", "trout", "NCWRC trout stocking schedule", "North Carolina Wildlife Resources Commission",
      "https://ncpaws.org/PAWS/Fish/Stocking/Reports/RSReports.aspx?ReportType=Public",
      "This year's planned stocking day of each month for each Hatchery Supported water, by county.",
      "Stocked water and its stocking dates (planned) for the stocked-trout score.", "src:nc_trout",
      "No licence stated (checked 2026-12-03).", None, "North Carolina Wildlife Resources Commission",
      hosts=("files.nc.gov/nc-wildlife", "ncpaws.org/paws/fish/stocking",)),
    S("gawrd_weekly", "trout", "Georgia weekly trout stocking report", "Georgia Department of Natural Resources, Wildlife Resources Division",
      "https://georgiawildlife.com/fishing/trout",
      "Each week's trout stockings by date, county and water (kept a week a build).",
      "Stocked water and its stocking dates for the stocked-trout score.", "src:ga_trout",
      "No licence stated (checked 2026-12-03).", None, "Georgia DNR Wildlife Resources Division",
      hosts=("web.archive.org", "georgiawildlife.com/sites/default/files/wrd/pdf/trout",)),
    S("pfbc", "trout", "Pennsylvania Fish and Boat Commission", "Pennsylvania Fish and Boat Commission",
      "https://www.pa.gov/en/agencies/fishandboat.html",
      "Class A wild trout streams, streams with natural trout reproduction, trout special-regulation areas, "
      "stocked trout sections and lakes, the trout stocking schedule (each section's stocking dates, kept season by "
      "season), lake access points, lake regulations and boating rules, and its lake survey reports.",
      "Trout waters and stocking records, a stocked section's dates and season, the stocked trout lakes, lake access, "
      "rules and some lake depths and fish.",
      "src:pa_trout",
      "No licence stated on PFBC's map services. Its fishing and boating access areas (PASDA): free to use with credit "
      "to PFBC; a changed copy is to say how it was changed (the map keeps each site's name, water, kind, parking and "
      "page) and not suggest PFBC approved it.", "https://www.pasda.psu.edu/uci/DataSummary.aspx?dataset=984",
      "Pennsylvania Fish and Boat Commission (access areas reduced to the fields the map shows; not reviewed by PFBC)",
      hosts=("fbweb.pa.gov", "conservationexplorer.dcnr.pa.gov", "www.pa.gov", "www.pasda.psu.edu"), also=("lakes", "trails")),
    S("de_dnrec", "trout", "Delaware fishing access (FirstMap)",
      "Delaware Department of Natural Resources and Environmental Control",
      "https://firstmap.delaware.gov/",
      "Delaware's designated trout streams in New Castle County and their fly-fishing-only sections, and its fishing "
      "access sites (boat ramps, piers, canoe launches).",
      "Trout waters on the Delaware side of the southeastern Pennsylvania map; the fishing access sites as "
      "official fishing access sites and boat ramps (the \"Fishing access & boat ramps\" layer, where routes may start).", "src:de_trout",
      "No licence stated; the fishing access item gives an as-is disclaimer only.", None,
      "Delaware Department of Natural Resources and Environmental Control",
      hosts=("news.delaware.gov", "data.delaware.gov", "documents.dnrec.delaware.gov", "enterprise.firstmap.delaware.gov", "dnrec.delaware.gov", "services2.arcgis.com/JSw5FPLGACZknOZv"),
      also=("trails",)),
    S("ncwrc", "trout", "North Carolina Wildlife Resources Commission", "North Carolina Wildlife Resources Commission",
      "https://www.ncwildlife.gov/fishing/where-fish",
      "Public Mountain Trout Waters (streams and impoundments, by class), boating access areas and public fishing "
      "areas.",
      "Trout waters and their classes, trout lakes NHD lacks, and lake access; the boating access and public fishing "
      "areas as official fishing access sites and boat ramps (the \"Fishing access & boat ramps\" layer, where routes may start).",
      ["src:nc_trout", "acc:NCWRC"],
      "Boating and fishing areas: free and unrestricted use. Products from the trout waters should cite NCWRC as "
      "below.", None,
      "The source of the North Carolina Wildlife Resources Commission Public Mountain Trout Waters data is North "
      "Carolina Wildlife Resources Commission.",
      hosts=("services1.arcgis.com/YfqBAUM5nWR3yhGP", "www.ncwildlife.gov"), also=("lakes", "trails")),
    S("twra", "trout", "Tennessee Wildlife Resources Agency", "Tennessee Wildlife Resources Agency",
      "https://www.tn.gov/twra.html",
      "Trout stocking sites, wadeable-stream fish samples (1996–2022), brook trout genetics (2016), access sites "
      "and the Calderwood reciprocal fishing area.",
      "Trout records and lake access on the Tennessee side of the Smokies; its boat launches and fishing sites as "
      "official fishing access sites and boat ramps (the \"Fishing access & boat ramps\" layer, where routes may start).", "src:tn_trout",
      "Called \"a public resource of general information\" in TWRA's disclaimer; no licence stated.",
      hosts=("services3.arcgis.com/PWXNAH2YKmZY7lBq", "www.tn.gov"), also=("lakes", "trails")),
    S("grsm", "trout", "Great Smoky Mountains National Park GIS", "National Park Service",
      "https://www.nps.gov/grsm/",
      "The park's trout distribution by stream segment, its waterfalls and its roads.",
      "Trout records and wild brook trout water, the park's waterfalls, and the park roads closures are drawn along.",
      "src:grsm_trout",
      NPS_PUBLIC,
      NPS_TERMS, "National Park Service, Great Smoky Mountains National Park",
      hosts=("services1.arcgis.com/fBc8EJBxQRMcHlei",), also=("falls", "closures")),
    S("ebci", "trout", "Cherokee fishing zones", "Eastern Band of Cherokee Indians", "https://fishcherokee.com/",
      "The tribe's fishing zones: the Raven Fork trophy section and the stocked Enterprise Waters.",
      "Trout waters and the tribal permit each needs.", "src:ebci_trout", NONE_STATED,
      hosts=("fishcherokee.com", "services.arcgis.com/IT5YbezrAr6F9SXt",)),
    S("nysdec", "trout", "New York State DEC trout and lands layers",
      "New York State Department of Environmental Conservation", "https://dec.ny.gov/",
      "Trout stream reaches (wild, stocked), waters classed for trout (T) or trout spawning (TS), public fishing "
      "rights along trout streams, and DEC lands.",
      "Trout waters and records, fishing access, and the Forest Preserve units that close trails to bikes.",
      ["src:ny_trout", "src:nys_forest_preserve"],
      "DEC asks to be credited in products made from its data; its layers allow no secondary distribution of the "
      "data without its permission.", None, "New York State Department of Environmental Conservation",
      hosts=("services6.arcgis.com/DZHaqZm9cxOD4CWM",), also=("land",)),
    S("nydata", "trout", "data.ny.gov (Open NY)", "New York State; datasets by the Department of Environmental Conservation",
      "https://data.ny.gov/",
      "DEC's fish stocking lists since 2011, its recommended fishing lakes and ponds, points of interest on DEC "
      "lands, its boat launch list and the Public Fishing Rights parking areas.",
      "Lake stocking records, the lake fishing list and launches; the boat launches, fishing access sites, piers and "
      "fishing rights parking as official fishing access sites and boat ramps (the \"Fishing access & boat ramps\" layer, where routes may start).", ["st:NY"],
      "Open NY Terms of Use.", "https://data.ny.gov/dataset/OPEN-NY-Terms-Of-Use/77gx-ii52",
      hosts=("data.ny.gov", "dec.ny.gov"), also=("lakes", "trails")),
    S("tu_ebtjv", "trout", "Brook trout patches (EBTJV Eastern Salmonid Range Assessment)",
      "Eastern Brook Trout Joint Venture, and Trout Unlimited", "https://easternbrooktrout.org/",
      "The areas where the states' biologists expect wild brook trout, Maine to Georgia: the 2024 assessment (surveys "
      "through 2023), and Trout Unlimited's portfolio of the one before.",
      "\"Brook trout expected in this area\" on the cards, and the fish score's brook trout sizing.", "src:tu_brook_trout",
      "No licence stated on the map services; the assessment asks to be cited as: Eastern Brook Trout Joint Venture, 2026. "
      "EBTJV Eastern Salmonid Range Assessment: Data Sources and 2024 Dataset Summary.",
      None, "Trout Unlimited, Eastern Brook Trout Joint Venture",
      hosts=("services1.arcgis.com/754BERmVIq3RqSf8", "services.arcgis.com/kpMKjjLr8H1rZ4XO")),
    S("inat", "trout", "iNaturalist", "iNaturalist and its observers", "https://www.inaturalist.org/",
      "Wildlife sightings shared by the public, confirmed by other observers.",
      "Research-grade sightings of rainbow and brown trout (brook and cutthroat trout too in some areas) with an "
      "exact location, as trout records; and every verifiable sighting's week of the year, of mayflies, caddisflies, "
      "stoneflies, midges, ants, beetles and grasshoppers round each map, for the trout calendar's hatches and what to "
      "fish with (counts only).", "all", "iNaturalist's terms of use apply.",
      "https://www.inaturalist.org/pages/terms", hosts=("api.inaturalist.org",)),

    # ---- hatches and what to fish with (troutcal.py FLY_*; facts and pattern names, nothing copied) ----
    S("nc_hatch", "hatches", "North Carolina Hatch Chart",
      "North Carolina Wildlife Resources Commission and Trout Unlimited", "https://www.ncwildlife.gov/media/3078/download",
      "A month-by-month chart of the hatches on North Carolina's trout streams, with patterns and hook sizes (2019).",
      "The Southeast's hatches, their months and the flies and sizes for them, on the maps' calendars.", "all",
      "Cited for its facts; nothing reproduced."),
    S("knb_bmi", "hatches", "California benthic invertebrate counts, 1994–2016", "A. Simons and others (KNB data repository)", "https://knb.ecoinformatics.org/view/doi:10.5063/F10K26VR",
      "Insects and other small animals counted at 2,997 places on California's streams.", "Kept for the hatches of the California maps; nothing is drawn from it yet.", ["st:CA"],
      "CC0 1.0 (public domain dedication).", "https://creativecommons.org/publicdomain/zero/1.0/", hosts=("knb.ecoinformatics.org",)),
    S("namc", "hatches", "Aquatic invertebrate database (MAPIT)",
      "National Aquatic Monitoring Center (the Bug Lab), Utah State University and the Bureau of Land Management",
      "https://qanr.usu.edu/research/namc/database",
      "Stream-insect samples the lab processed or took in (the BLM's, the Forest Service's, EPA's, USGS's NAWQA and "
      "others'), each taxon with its family, genus, life stage and count, served by its MAPIT map's public feature "
      "service.", "Which hatches live near each creek (sites within 12 mi on water of about its size), and when "
      "caddis pupae are in the samples.", "all",
      "Public; the lab asks users to collaborate with it and acknowledge it before extensive use of the data.",
      "https://qanr.usu.edu/research/namc/database", hosts=("services1.arcgis.com/WTeo28TIuKuIFAJu",)),
    S("padep_bugs", "hatches", "Macroinvertebrate samples (Macro_Taxa)",
      "Pennsylvania Department of Environmental Protection, Bureau of Clean Water",
      "https://gis.dep.pa.gov/depgisprd/rest/services/StoryMaps/Macro_Taxa/MapServer",
      "DEP's stream-insect samples since 1991 (kick-net and multihabitat), each with its taxa, mostly to genus, and "
      "counts, served by its public map service.", "Which hatches live near each creek in Pennsylvania (sites within 12 mi "
      "on water of about its size), and which don't.", "st:PA",
      "No licence stated on the service; a state agency's public data.", hosts=("gis.dep.pa.gov",)),
    S("vtdec_bugs", "hatches", "Aquatic biomonitoring samples",
      "Vermont Department of Environmental Conservation, Watershed Management Division; published by the Vermont "
      "Center for Ecostudies", "https://ipt.vtatlasoflife.org/resource?r=vt_dec_aquatic",
      "DEC's insect samples 1981-2023 as a Darwin Core archive: each sample's taxa (genus or family) with counts, and "
      "how it was taken.", "Which hatches live near each creek in Vermont (its kick-net, Surber and sweep samples of "
      "streams; artificial substrates for presence only), and which don't.", "st:VT",
      "CC BY-NC 4.0: used for these non-commercial maps and credited (the user's academic-use rule, 2026-12-10).",
      "https://creativecommons.org/licenses/by-nc/4.0/", hosts=("ipt.vtatlasoflife.org",)),
    S("cbp_benthic", "hatches", "Nontidal benthic monitoring data",
      "Chesapeake Bay Program DataHub; compiled by the Interstate Commission on the Potomac River Basin from VA DEQ, "
      "WV DEP, PA DEP, the Susquehanna River Basin Commission, NY DEC, the National Park Service and others",
      "https://datahub.chesapeakebay.net/Home/LivingResources",
      "Stream-insect samples across the Chesapeake Bay's watershed since 1991, each with its taxa (genus or family) "
      "and counts, served by the DataHub's public API.", "Which hatches live near each creek in the bay's watershed, "
      "and which don't.", ["st:VA,WV,MD,PA,NY,DE,DC"],
      "No licence stated on the DataHub; the Chesapeake Bay Program publishes its monitoring data for public use.",
      hosts=("datahub.chesapeakebay.net",)),
    S("ceden_bugs", "hatches", "Surface Water - Benthic Macroinvertebrate Results (CEDEN)",
      "California State Water Resources Control Board (CEDEN: SWAMP, the Department of Fish and Wildlife's Aquatic "
      "Bioassessment Laboratory, the Forest Service and others)",
      "https://data.ca.gov/dataset/surface-water-benthic-macroinvertebrate-results",
      "California's stream-insect samples since 1994, each taxon with its family, genus, life stage and count, on the "
      "state's open data portal.", "Which hatches live near each creek in California, and which don't; caddis pupae "
      "for when they come off.", "st:CA", "No licence stated on the dataset's page (California's open data portal).",
      hosts=("data.ca.gov",)),
    S("river_charts", "hatches", "Hatch charts of trout rivers and their regions",
      "fly shops, magazines and Trout Unlimited, each named in the list", "https://bigyflyco.com/pages/penns-creek-pennsylvania-hatch-chart",
      "When each insect hatches on a river, or in a region, as its anglers publish it: 80 charts, read 2026-12-29.",
      "The hatches' seasons, moved by each creek's own water temperature; on a river with a chart of its own, that chart's "
      "months, with its source named in the popup.", "all", "Cited for their facts (insects and dates); no text or picture reproduced.",
      note=_hatch_charts()),
    S("orvis_hatch", "hatches", "Eastern hatch chart", "Orvis",
      "https://howtoflyfish.orvis.com/choosing-equipment/equipment-articles/471-eastern-hatch-chart",
      "The eastern mayfly, caddis and stonefly hatches with their months and hook sizes.",
      "The Northeast's hatch names and sizes.", "all", "Cited for its facts; nothing reproduced."),
    S("ffp_greys", "hatches", "Greys River, Wyoming hatch chart", "The Fly Fishing Place",
      "https://theflyfishingplace.com/pages/greys-river-wyoming-hatch-chart",
      "A western river's hatches by month (salmonflies, golden stones, PMDs, yellow sallies, mahogany duns, BWOs), with "
      "sizes.", "The West's hatch months and sizes, checked against the Jackson map's calendar.", "all",
      "Cited for its facts; nothing reproduced."),
    S("cutthroat_temps", "hatches", "Water temperatures and bug hatches", "Cutthroat Anglers (Silverthorne, Colorado)",
      "https://fishcolorado.com/blogs/cutthroat-anglers-blog/water-temperatures-and-bug-hatches-cutthroat-anglers",
      "The water temperatures at which the West's hatches come off: midges, blue-winged olives, caddis, salmonflies, "
      "green drakes and PMDs (2016).", "The hatches' water-temperature windows, and that a river falling back through a "
      "temperature doesn't bring back the hatches it passed.", "all", "Cited for its facts; nothing reproduced."),
    S("jhfc_salmonfly", "hatches", "The salmonfly pilgrimage", "Jackson Hole Fly Company",
      "https://jacksonholeflycompany.com/blogs/fly-fishing-tips/salmonfly-pilgrimage-chasing-hatch-up-elevation",
      "When salmonflies hatch around Jackson, by water temperature and elevation.",
      "The salmonflies' water temperatures and timing.", "all", "Cited for its facts; nothing reproduced."),
    S("midcurrent", "hatches", "Hendrickson and Pennsylvania green drake hatches", "MidCurrent",
      "https://midcurrent.com/v2/how-to-fish-the-hendrickson-hatch-timing-flies-and-techniques/",
      "The Hendrickson hatch's water temperature, and the green drake's timing on Pennsylvania's freestone streams.",
      "Those hatches' water temperatures and months.", "all", "Cited for its facts; nothing reproduced.",
      note="Also its \"Pennsylvania Green Drake hatch\": "
           "https://midcurrent.com/v2/pennsylvania-green-drake-hatch-timing-rivers-and-how-to-fish-it/"),
    S("idfg_stocking", "trout", "Idaho Fish and Game stocking records", "Idaho Department of Fish and Game",
      "https://idfg.idaho.gov/ifwis/fishingplanner/stocking",
      "Every fish IDFG has stocked since 1968: the water, its counties, species and strain, number, size and date "
      "(its Fishing Planner).",
      "Stocked streams of the last three years, with their species, in the popups, the species filter and the "
      "stocked-trout score.",
      "src:id_trout", "No licence stated.", None, "Idaho Department of Fish and Game, Fishing Planner stocking records",
      hosts=("idfg.idaho.gov",)),
    S("idfg_tips", "hatches", "Catch more trout with these time-tested tips", "Idaho Fish and Game",
      "https://idfg.idaho.gov/press/catch-more-trout-or-your-first-these-time-tested-tips",
      "Spin tackle and bait for trout: small inline spinners on rivers and streams, worms in spring.",
      "The spin lures' sizes and the baits.", "all", "Cited for its facts; nothing reproduced."),
    S("gadnr_trout", "hatches", "Trout fishing", "Georgia Department of Natural Resources, Wildlife Resources Division",
      "https://georgiawildlife.com/Fishing/Trout",
      "Light spinning tackle and the baits for trout, bumped along the bottom of pools.",
      "The baits and how they are fished.", "all", "Cited for its facts; nothing reproduced."),
    S("mdc_trout", "hatches", "Trout fishing tips", "Missouri Department of Conservation",
      "https://mdc.mo.gov/fishing/species/trout/trout-fishing-tips",
      "Hooks and weights for salmon eggs and other trout baits.", "The baits' hooks.", "all",
      "Cited for its facts; nothing reproduced."),

    # ---- lakes ----
    S("lidar", "lakes", "3DEP 1-meter lidar elevation", "U.S. Geological Survey",
      "https://www.usgs.gov/3d-elevation-program",
      "Lidar elevation models at 1 m, each from a dated survey; where those have no ground, the surveys' own "
      "elevation models (original product resolution) and, last, the surveys' point clouds (USGS 3DEP LiDAR Point "
      "Clouds, Entwine Point Tiles on AWS's Registry of Open Data), their ground points only.",
      "Lake outlines and water levels: lidar flattens a lake's surface, so its level cells are the shoreline on the "
      "survey date, and the date is shown. The creek lines traced on lidar, and the possible falls checked on the "
      "creeks' lidar (the point clouds made into a 2 m ground grid here).", "all", PUBLIC_USGS, USGS_TERMS,
      "U.S. Geological Survey, 3D Elevation Program",
      hosts=("tnmaccess.nationalmap.gov", "index.nationalmap.gov", "s3-us-west-2.amazonaws.com/usgs-lidar-public")),
    S("noaa_lidar", "lakes", "NOAA Coastal Lidar Data (Digital Coast elevation models)",
      "NOAA Office for Coastal Management",
      "https://coast.noaa.gov/digitalcoast/data/coastallidar.html",
      "Elevation models from state and federal lidar surveys collected by NOAA's Digital Coast (such as North "
      "Carolina's 2025 survey after Helene), read from NOAA's open data bucket on AWS.",
      "Only where USGS's lidar has no ground: the creek lines traced on lidar, and the possible falls checked on the "
      "creeks' lidar.", "all",
      "Open to the public and usable as desired; NOAA asks for credit for unaltered data, that modified data not be "
      "called original NOAA data, and no claim of NOAA's endorsement.",
      "https://registry.opendata.aws/noaa-coastal-lidar/",
      "NOAA Coastal Lidar Data, NOAA Office for Coastal Management, "
      "from https://registry.opendata.aws/noaa-coastal-lidar",
      note="Changed here: read at about 2 m, heights converted to metres, reprojected, used only where USGS's lidar "
           "has no ground. Not original NOAA data; not reviewed or endorsed by NOAA.",
      hosts=("noaa-nos-coastal-lidar-pds.s3.amazonaws.com",)),
    S("dogami_lidar", "streams", "Oregon lidar bare-earth mosaic", "Oregon Department of Geology and Mineral Industries",
      "https://www.oregon.gov/dogami/lidar/Pages/index.aspx",
      "DOGAMI's statewide mosaic of its lidar surveys' bare-earth models (about 3 ft cells), with USFS, ODF and "
      "county surveys that USGS's and NOAA's lists don't hold.",
      "Creek lines traced on lidar in Oregon, survey by survey, where it is the newest survey over a reach.",
      ["st:OR"], "Published openly by DOGAMI on its public map services; credited to DOGAMI as its pages ask.",
      "https://www.oregon.gov/dogami/lidar/Pages/index.aspx", "Oregon Department of Geology and Mineral Industries, "
      "lidar bare-earth mosaic", hosts=("gis.dogami.oregon.gov",)),
    S("psu_lidar", "streams", "Penn State and Philadelphia lidar on PASDA (Stone Valley 2020, University Park campus 2025, Philadelphia 2025)", "The Pennsylvania State University, via PASDA",
      "https://www.pasda.psu.edu/", "A 2020 leaf-off lidar DEM of Stone Valley Experimental Forest (1 m) and the 2025 classified lidar of the University Park campus area; the City of Philadelphia's 2025 3 ft lidar DEM.",
      "Creek lines near State College and Huntingdon traced on lidar where these are newer than the state surveys.", ["cty:Centre County, PA;Huntingdon County, PA;Philadelphia County, PA"],
      "Published openly for download on PASDA; credited to Penn State and PASDA.", "https://www.pasda.psu.edu/",
      "The Pennsylvania State University, lidar (Stone Valley 2020; University Park campus 2025), via PASDA",
      hosts=("www.pasda.psu.edu/download/stonevalley", "www.pasda.psu.edu/download/psu_opp", "www.pasda.psu.edu/download/phillyLiDAR")),
    S("ot_lidar", "streams", "OpenTopography lidar (Apple Fire 2020-22, Virginia Tech StREAM Lab drone surveys)",
      "OpenTopography; Riverside County Flood Control; Virginia Tech (Hession et al.)", "https://opentopography.org/",
      "Riverside County Flood Control's lidar over the Apple Fire area (CC BY 4.0) and Virginia Tech's drone lidar of Stroubles Creek.",
      "Creek lines traced on lidar where these are the newest survey over a reach.",
      ["cty:Riverside County, CA;Montgomery County, VA"],
      "Cite the dataset as OpenTopography's page gives it.", "https://doi.org/10.5069/G9NZ85W7",
      "Apple Fire lidar: Riverside County Flood Control (CC BY 4.0), distributed by OpenTopography; Virginia Tech StREAM Lab "
      "drone lidar: Hession, W. et al., distributed by OpenTopography (https://doi.org/10.5069/G9NZ85W7)",
      hosts=("opentopography.s3.sdsc.edu",)),
    S("dwr_lidar", "streams", "California DWR lidar elevation (Oroville 2015, State Water Project 2016)",
      "California Department of Water Resources", "https://gis.water.ca.gov/",
      "DWR's bare-earth lidar DEMs around Lake Oroville (2015) and along the State Water Project (2016), served by DWR.",
      "Creek lines traced on lidar where USGS and NOAA hold no ground.", ["st:CA"],
      "Published openly on DWR's public map services; DWR makes no warranty; credited to DWR.", "https://gis.water.ca.gov/",
      "California Department of Water Resources, lidar elevation", hosts=("gis.water.ca.gov",)),
    S("dggs_lidar", "streams", "Alaska DGGS lidar elevation (Homer 2019)", "Alaska Division of Geological & Geophysical Surveys",
      "https://dggs.alaska.gov/", "DGGS's 2019 bare-earth lidar DTM of the Homer area (about 1.6 ft cells).",
      "Creek lines traced on lidar on the Kenai map where it is newer than the other surveys.", ["st:AK"],
      "Published openly on DGGS's public map services; credited to DGGS.", "https://dggs.alaska.gov/",
      "Alaska Division of Geological & Geophysical Surveys, Homer 2019 lidar", hosts=("maps.dggs.alaska.gov",)),
    S("vcgi_uav_lidar", "streams", "UVM post-flood drone lidar (VCGI open data)", "University of Vermont Spatial Analysis Lab, via VCGI",
      "https://vcgi.vermont.gov/", "Drone lidar DEMs of flood and landslide sites after the 2023 and 2024 Vermont floods.",
      "Creek lines at those sites traced on the post-flood ground.", ["st:VT"],
      "Published openly on VCGI's open-data store; credited to UVM and VCGI.", "https://vcgi.vermont.gov/",
      "University of Vermont Spatial Analysis Lab / VCGI, post-flood UAS lidar", hosts=("vtopendata-prd.s3.us-east-2.amazonaws.com",)),
    S("nla", "lakes", "National Lakes Assessment (2007, 2012, 2017, 2022)", "U.S. Environmental Protection Agency",
      "https://www.epa.gov/national-aquatic-resource-surveys/nla",
      "A national survey of lakes, with a sonar depth at each lake's index site.",
      "Measured lake depths (a natural lake's deepest spot; a lower bound for a reservoir).", "all",
      "EPA geospatial data are public domain by default; EPA asks for the citation below.",
      "https://www.epa.gov/web-policies-and-procedures/epa-disclaimers",
      "U.S. Environmental Protection Agency. National Aquatic Resource Surveys. National Lakes Assessment 2007, "
      "2012, 2017 and 2022 (data and metadata files). "
      "https://www.epa.gov/national-aquatic-resource-surveys/data-national-aquatic-resource-surveys",
      hosts=("www.epa.gov",), accessed=("_national/nla/*",)),
    S("usgs_lakes", "lakes", "USGS lake surveys", "U.S. Geological Survey", "https://www.sciencebase.gov/",
      "The multibeam survey of Little Rock Reservoir (2022, doi:10.5066/P9BQW35E) and the sonar survey of Chambers "
      "Lake (2014).", "Depth contours and depths of those two lakes.", ["bath:usgs_little_rock", "bath:usgs_chambers"], PUBLIC_USGS, USGS_TERMS,
      "U.S. Geological Survey", hosts=("www.sciencebase.gov", "pubs.usgs.gov")),
    S("noaa_enc", "lakes", "NOAA electronic navigational charts 14781–14784",
      "NOAA Office of Coast Survey", "https://charts.noaa.gov/ENCs/ENCs.shtml",
      "The Lake Champlain charts, with about 12,000 soundings from the lake surveys of 1870–1939.",
      "Lake Champlain's depth contours, below low lake level (the charts' datum); not for navigation.",
      ["bath:noaa_champlain"],
      "May be used and redistributed without restriction, with NOAA's user agreement shown and NOAA named, so users "
      "know where the charts come from; copies are not official charts.",
      "https://charts.noaa.gov/ENCs/Agreement.shtml", "NOAA Office of Coast Survey, ENC charts 14781–14784",
      hosts=("charts.noaa.gov",)),
    S("dcnr", "lakes", "Pennsylvania DCNR state park lake data",
      "Pennsylvania Department of Conservation and Natural Resources", "https://www.dcnr.pa.gov/",
      "State park boat launches, the PA Geological Survey's depth maps of state park lakes (Marsh Creek, "
      "Hopewell, Scotts Run), and the Bureau of Forestry's waterways with publicly owned streambeds (Nav_waters, from "
      "DEP's Submerged Lands License Program list).",
      "Lake access and depth contours; the stream popups' public streambed line on the listed streams.",
      ["bath:dcnr_bands", "st:PA"], NONE_STATED,
      hosts=("www.gis.dcnr.pa.gov", "maps.dcnr.pa.gov")),
    S("tva", "lakes", "TVA recreation sites", "Tennessee Valley Authority", "https://www.tva.com/",
      "The Tennessee Valley Authority's boat ramps and recreation areas.",
      "Boat ramps on TVA's reservoirs: lake access, and official fishing access sites and boat ramps (the \"Fishing access & boat ramps\" layer, where routes may start).",
      ["acc:TVA"], NONE_STATED, hosts=("services.arcgis.com/w8auYAijfGK1Mydj", "www.tva.com"), also=("trails",)),
    S("lake_reports", "lakes", "Lake depths and fish surveys from reports",
      "National Park Service, Bureau of Reclamation, USGS, Virginia DWR, NCWRC, PA DCNR and PFBC, Georgia EPD, Portland State University, and published studies",
      "https://irma.nps.gov/DataStore/",
      "Figures read from reports no web service carries: Grand Teton's alpine lake surveys (NPS), sonar surveys of "
      "Jenny and Jackson Lakes (Larsen et al. 2016; McGlue et al. 2023), Reclamation's survey of Lake Arrowhead, "
      "Virginia DWR's lake pages, reports and maps, DCNR's depth maps, PFBC's lake surveys, Georgia EPD's report on Lake Burton, the Atlas of Oregon Lakes (Portland State University), USGS's Lakes of Oregon and North Carolina's reservoir reports.",
      "Lake depths and gill-net or trap-net fish records; each lake's popup names its report and links it.",
      "lakedata",
      "Figures read from each report and credited to it in the popup.",
      hosts=("irma.nps.gov", "par.nsf.gov", "data.usbr.gov", "dwr.virginia.gov", "epd.georgia.gov", "oregonlakesatlas.org")),
    S("closed_waters", "lakes", "Waters closed to the public", "City of Portland (Oregon), National Park Service, Greenville Water (South Carolina)",
      "https://www.portland.gov/code/21/100/020",
      "Portland's city code and the Water Bureau's map of the Bull Run Watershed; the park service's page of the Asheville Watershed; Greenville "
      "Water's page of its Table Rock and North Saluda watersheds.",
      "The creeks, lakes and falls inside them say \"closed to the public\" and link the source (data/closed_waters.geojson); no way in is given.",
      ["st:OR,NC,SC"], NONE_STATED, hosts=("www.portland.gov", "www.greenvillewater.com")),
    S("gbif", "lakes", "GBIF occurrence records", "Global Biodiversity Information Facility (GBIF.org)",
      "https://www.gbif.org/",
      "Species records from museums, agencies, surveys and iNaturalist, gathered into one index.",
      "Dated trout, salmon and char records at lakes, each popup naming the record's dataset; and the trout, char, "
      "salmon and grayling records along the streams (the state agencies' surveys GBIF serves, museum collections, "
      "iNaturalist sightings) for the species filter and the popup, which name each record's dataset; and the common "
      "names of the species the surveys name by their scientific names.", "all",
      "GBIF's data user agreement and each dataset's own licence apply (CC0, CC BY 4.0 or CC BY-NC 4.0: credited "
      "below and in each popup).", "https://www.gbif.org/terms/data-user",
      "GBIF.org occurrence records (the freshwater fish families; the maps show the salmonids); datasets as named in "
      "each popup",
      hosts=("api.gbif.org",)),
    S("fishes_vt", "trout", "Fishes of Vermont", "Vermont Fish & Wildlife Department and the Vermont Center for Ecostudies",
      "https://www.gbif.org/dataset/887ae40c-f895-45a9-8ce6-eba6f12c5371",
      "Vermont Fish & Wildlife's fish atlas records (Langdon, Ferguson and Cox's Fishes of Vermont), every species "
      "found at each site, published through GBIF.",
      "The trout, salmon and char recorded on Vermont's streams, for the species filter and the popup; no score "
      "reads them.", "src:vt_trout", "CC BY 4.0: free to use with credit.", CC_BY,
      "Fishes of Vermont. Vermont Center for Ecostudies, via GBIF.org", hosts=("api.gbif.org",)),
    S("maris", "trout", "MARIS (Multistate Aquatic Resources Information System)",
      "The state fish and wildlife agencies of MARIS (Pennsylvania Fish & Boat Commission, North Carolina WRC and DEQ, Tennessee WRA, Georgia DNR, "
      "West Virginia DEP, New York DEC, New Jersey DEP, Wyoming Game & Fish and others)", "https://www.sciencebase.gov/catalog/item/54998234e4b08b255be64e6e",
      "The state agencies' fish survey records to 2014, every species of a sample with its number, in the database's last release (USGS, December "
      "2014); GBIF's copy, whose points are cut off to about 0.7 mi, where that release does not say which creek.",
      "The trout, char and grayling the surveys found, since 1990: the fish score's trout and wild brook trout records and the popup, at the "
      "sample's own place or on the creek it names; the species filter.", "all", "Public domain (USGS data release); GBIF's copy CC BY 4.0, with credit.", CC_BY,
      "MARIS, the Multistate Aquatic Resources Information System, 2014; also via GBIF.org", hosts=("api.gbif.org", "www.sciencebase.gov")),
    S("cbay_fish", "trout", "Fish sampling in the Chesapeake Bay watershed, 25 agencies' (community metrics)",
      "U.S. Geological Survey, from the Pennsylvania Fish & Boat Commission, Susquehanna River Basin Commission, Pennsylvania DEP, Virginia DWR and DEQ, "
      "Shenandoah National Park, VCU, EPA and others", "https://doi.org/10.5066/P9D6JU4X",
      "20,674 stream fish samples, 1969–2019, each with its place, the number of kinds of trout and salmon in it and the share of them that is native.",
      "The samples since 1990 that found trout: brook trout, the only native one there, by name, any other as trout. The fish score's trout and wild brook "
      "trout records and the popup. A sample without trout is not read as one that found none.", "all", "Public domain (USGS data release).", None,
      "Community metrics from inter-agency compilation of inland fish sampling data within the Chesapeake Bay watershed. U.S. Geological Survey data release, "
      "https://doi.org/10.5066/P9D6JU4X", hosts=("www.sciencebase.gov",)),
    S("usgs_bkt", "trout", "Brook trout abundance in streams across southern Appalachia, 1958–2021",
      "U.S. Geological Survey (Eastern Ecological Science Center), from ten agencies and universities",
      "https://doi.org/10.5066/P9DQID6G",
      "7,939 brook trout samples (young of the year and adults per pass, zero catches included) by Shenandoah and Great "
      "Smoky Mountains National Parks, VA DWR, NCWRC, TWRA, GA DNR, SC DNR, Clemson and others.",
      "Wild brook trout records on the southern maps (the samples that caught brook trout since 1990): the popup, the "
      "species filter and the fish score's trout records; every sample in the cards' fish history.", "all", "Public domain (USGS data release).", None,
      "Brook trout abundance in streams across southern Appalachia 1958-2021. U.S. Geological Survey data release, "
      "https://doi.org/10.5066/P9DQID6G", hosts=("www.sciencebase.gov",)),
    S("edi_coweeta", "trout", "Coweeta LTER and Peeks Creek fish studies (EDI)",
      "Coweeta Long Term Ecological Research Program (University of Georgia) and the USDA Forest Service",
      "https://portal.edirepository.org/",
      "Fish community samples of the upper Little Tennessee basin's streams, 1984-2022: Coweeta Creek's assemblages, "
      "Coweeta's 100 m sites, 48 reaches of 2009-11, and Peeks Creek and six reference streams.",
      "The trout the samples found, for the species filter and the popup, and their trout records (trout found, or "
      "none in a sample of every fish).", "all", "knb-lter-cwt.3100.14: publicly available; edi.704.2: CC BY 4.0; knb-lter-cwt.3006.1: not specified; knb-lter-cwt.3047.13: publicly available", None,
      "Coweeta Long Term Ecological Research Program and J. Kirsch. 2014. A multi-scaled approach to evaluating the fish community structure within southern Appalachian streams, 2011 ver 14. Environmental Data Initiative. Package ID knb-lter-cwt.3100.14. McLarney, W.O., J.R. Meador, and J.P. Love. 2025. Fish and crayfish density and count data for Peeks Creek, Macon County, NC, USA 2005-2014, 2019, and 2022 following a catastrophic debris flow, as well as six reference streams ver 2. Environmental Data Initiative. https://doi.org/10.6073/pasta/cb283a0aed56b9d32fb41cb7b251ebfa. Coweeta Long Term Ecological Research Program and G.D. Grossman. 2003. Fish collections at Coweeta LTER 100 m stream sites from 1991 to 1998 ver 1. Environmental Data Initiative. Package ID knb-lter-cwt.3006.1. Coweeta Long Term Ecological Research Program and G.D. Grossman. 2007. Stream fish assemblage stability in a southern Appalachian stream at the Coweeta Hydrologic Laboratory from 1984 to 1995 ver 13. Environmental Data Initiative. Package ID knb-lter-cwt.3047.13.", hosts=()),
    S("edi_andrews", "trout", "H.J. Andrews Experimental Forest stream vertebrate studies (EDI)",
      "Andrews Forest Long Term Ecological Research Program (Oregon State University) and the USDA Forest Service",
      "https://andrewsforest.oregonstate.edu/",
      "Stream vertebrate samples (cutthroat trout, sculpins) in the Andrews Forest, 1987-2025, and the end-of-fish "
      "points: the upstream-most fish on Lookout, Mack and McRae Creeks.",
      "The trout the samples found (the species filter and the popup), their trout records, and the "
      "end-of-fish points, where a fish record stops spreading upstream.", "all", "knb-lter-and.5484.4: CC BY 4.0; knb-lter-and.4027.17: CC BY 4.0",
      "https://creativecommons.org/licenses/by/4.0/", "Johnson, S.L. and B.E. Penaluna. 2026. Aquatic vertebrate populations in streams throughout the HJ Andrews Experimental Forest, 2013 to 2019 ver 4. Environmental Data Initiative. https://doi.org/10.6073/pasta/d2c2b2579a2a5d9f3a441ff0127d0f28. Gregory, S.V. and I. Arismendi. 2026. Aquatic Vertebrate Population Study in Mack Creek, Andrews Experimental Forest, 1987 to present ver 17. Environmental Data Initiative. https://doi.org/10.6073/pasta/bea00de12cb82109fbb609a776dd5f74.", hosts=()),
    S("survey_files", "trout", "More agency fish surveys and monitoring reports (data/survey_sources.json, data/survey_pdf)",
      "Many state and federal agencies and universities (each listed in the data's own agency column and popups)",
      "https://github.com/alexanderswann/streams/blob/main/data/survey_sources.json",
      "About 140 agency and research fish surveys, creel and monitoring files, and the species tables read out of about 55 "
      "reports (all species stored).",
      "The trout, char, salmon, grayling and whitefish these record, for the species filter and the popup, and their "
      "trout records (found, or none in a sample of every fish); every species is stored.", "all",
      "Each source's own terms (public agency data; the licence is in each source's entry in data/survey_sources.json).",
      None, "Credited in each popup by the agency and survey name", hosts=()),
    S("fish_documents", "trout", "Fish surveys taken out of documents and files (data/fish_surveys_documents.csv)",
      "The agencies and companies that made them, each with its document",
      "https://github.com/alexanderswann/streams/blob/main/data/fish_surveys_documents.csv",
      "The surveys' places, years, species and counts, out of: " + _documents(),
      "Their trout records and the species they found (the popup, the species filter), by the rules every survey follows; "
      "old ones show with their year.", "all",
      "Public agency documents and data, and figures from the licence filings of water and power companies, public in FERC's eLibrary; California's open data portal: CC BY 4.0.", CC_BY,
      "Credited in each popup by the surveyor and the year", hosts=()),
    S("tn_trout_uses", "trout", "Tennessee's trout streams by its water quality rule", "Tennessee Department of Environment and Conservation",
      "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-0400-40-04-.10",
      "The naturally reproducing trout streams (NRTS) and trout streams (TS) of the use classifications for surface waters, Tenn. Comp. "
      "R. & Regs. 0400-40-04, read at Cornell's Legal Information Institute and drawn on NHD's creeks of their names.",
      "Naturally reproducing trout streams as designated trout water; the other trout streams as a water class (no score).",
      ["src:tn_trout"], "A state's published rule.", None, "Tennessee Department of Environment and Conservation", hosts=("law.cornell.edu",)),
    S("stream_ratings", "trout", "West Virginia's rating of its trout streams, 1975-80", "West Virginia Division of Natural Resources",
      "https://wvdnr.gov/wp-content/uploads/2022/04/Pub_TroutManagePlan_Appendix4_DNR.pdf",
      "Each of 163 streams rated for its water, fish and habitat, class I (native or wild trout) to IV (no trout for much "
      "of the year): Trout Management Plan 2022-2031, appendix 4.",
      "The \"Water class\" line of a creek's popup, with the rating's years; no score reads it.", ["src:wv_trout"],
      NONE_STATED, hosts=("wvdnr.gov/wp-content/uploads/2022/04",)),
    S("id_spawning", "trout", "Salmonid spawning in Idaho, geography and timing", "Idaho Department of Environmental Quality",
      "https://www.arcgis.com/home/item.html?id=6c437c1c843c4e85ab2ebc86427eabcf",
      "The streams each trout and salmon may spawn in, with the weeks its spawning starts and its last fry leave the gravel "
      "(2014; worked out from habitat, not surveyed).",
      "The \"Water class\" line of a creek's popup; no score reads it.", ["src:id_trout"],
      "No restriction stated; the department gives no warranty.", None,
      "Idaho DEQ, BioAnalysts Inc., Anchor QEA, StreamNet", hosts=("www.arcgis.com/sharing/rest/content/items/6c437c1c843c4e85ab2ebc86427eabcf",)),
    S("vt_master_angler", "trout", "Vermont's Master Angler program", "Vermont Fish & Wildlife Department",
      "https://anrweb.vt.gov/FWD/FW/MasterAnglerSearch.aspx",
      "Notable catches anglers entered since 2010: species, length, date, water and town. The anglers' names are not read.",
      "Trout sightings on the water's stretch in its town (the popup, the species filter, and the fish score as any dated "
      "sighting).", ["src:vt_trout"], NONE_STATED, hosts=("anrweb.vt.gov/fwd/fw/masteranglersearch",)),
    S("ga_trout_slam", "trout", "Georgia Trout Slam catches", "Georgia DNR, Wildlife Resources Division",
      "https://services6.arcgis.com/9QlSLDqa0P1cHLhu/arcgis/rest/services/Trout_Slam__view/FeatureServer/1",
      "The brook, brown and rainbow trout anglers entered for the Trout Slam, by water, county and year. The anglers' names are not asked for.",
      "Trout sightings on a creek its county names alone (the popup, the species filter, and the fish score as any dated sighting).",
      ["src:ga_trout"], NONE_STATED, hosts=("services6.arcgis.com/9QlSLDqa0P1cHLhu/arcgis/rest/services/Trout_Slam__view",)),
    S("blm_or_fish", "trout", "Fish distribution in Oregon and Washington", "Bureau of Land Management, Oregon/Washington",
      "https://gis.blm.gov/orarcgis/rest/services/Water/BLM_OR_Fish_Distribution/MapServer",
      "Stream lines by fish species, each marked verified, opinion or model.",
      "The lines where a biologist saw the fish, as trout water (the popup and the fish score, as Oregon's own habitat lines).",
      ["src:or_trout", "src:wa_trout"], "Public domain (U.S. government work).", None,
      "Bureau of Land Management, OR/WA State Office", hosts=("gis.blm.gov/orarcgis",)),
    S("twra_brook_restored", "trout", "Tennessee brook trout restorations", "Tennessee Wildlife Resources Agency",
      "https://services3.arcgis.com/PWXNAH2YKmZY7lBq/arcgis/rest/services/survey123_7cd2df92fab84761ac85f68266585a7e/FeatureServer/0",
      "42 creeks where brook trout were restored or strengthened since 1980: year, length, barrier, the trout taken out.",
      "Words on the creek's popup, and brook trout for the species filter; no score reads it.", ["src:tn_trout"], NONE_STATED,
      hosts=("services3.arcgis.com/PWXNAH2YKmZY7lBq",)),
    S("sfp", "trout", "Upper Snake and Teton River monitoring reports, 2023", "The Salmonfly Project", "https://salmonflyproject.org/reports/",
      "Which of ten kinds of stream insects were found at 15 sites on the Snake and the Teton in September 2023.",
      "Which flies live in the river (the calendar's hatches).", ["st:WY", "st:ID"], NONE_STATED, None, "The Salmonfly Project, Upper Snake and Teton River monitoring reports (2023)",
      hosts=("salmonflyproject.org",)),
    S("shen_fish", "trout", "Shenandoah National Park fisheries monitoring", "National Park Service, Shenandoah National Park",
      "https://irma.nps.gov/DataStore/Reference/Profile/2317445",
      "The park's electrofishing visits since 1982 at about 250 stream sites: every species found, brook trout measured "
      "one by one (the Aquatic Macroinvertebrate and Fisheries Monitoring database, 2026-03-09 export).",
      "The trout the park's samples found or didn't (the popup, the species filter and the fish score's trout records); "
      "every species is stored. Its stream-insect samples since 1986 (125 sites) say which flies live in a creek (the calendar's hatches).", "box:-78.85,38.15,-77.95,39.05", NPS_PUBLIC, NPS_TERMS,
      "National Park Service. 2026. SHEN Aquatic Macroinvertebrate and Fisheries Monitoring - Data Files. NPS DataStore "
      "Reference 2317445.", hosts=("irma.nps.gov",)),
    S("usgs_shen_valley", "trout", "Fish communities in Shenandoah Valley streams, 2021", "U.S. Geological Survey "
      "(Virginia Tech)", "https://doi.org/10.5066/P9WJ7ZT5",
      "Two-pass electrofishing at 30 Shenandoah Valley streams in 2021, every species with its count.",
      "The trout the samples found, for the species filter and the popup (presence only: the data give each site's "
      "stream and watershed, not its place, so it goes on that creek); every species is stored.", "box:-79.7,37.6,-77.6,39.7",
      PUBLIC_USGS, USGS_TERMS, "Fish communities in Shenandoah Valley streams, 2021. U.S. Geological Survey data release, "
      "https://doi.org/10.5066/P9WJ7ZT5", hosts=("www.sciencebase.gov",)),
    S("vfwd_historic", "trout", "Vermont Fish & Wildlife historic e-fishing sites", "Vermont Fish & Wildlife Department, "
      "hosted by the U.S. Fish and Wildlife Service's Lake Champlain office",
      "https://services.arcgis.com/QVENGdaPbd4LUkLV/arcgis/rest/services/VFWD_HistoricSites/FeatureServer/0",
      "Dated electrofishing records by species at VT F&W's historic sites.",
      "The trout recorded there, for the species filter and the popup (presence only); none lies inside a map today.",
      "all", GOV_NO_TERMS, None, "Vermont Fish & Wildlife Department, VFWD historic sites (USFWS ArcGIS Online)",
      hosts=("services.arcgis.com/QVENGdaPbd4LUkLV",)),
    S("nfhp_fish", "trout", "NFHP 2010 Community Fish Data", "National Fish Habitat Partnership and the U.S. Geological "
      "Survey", "https://www.sciencebase.gov/catalog/item/521519e0e4b06d85e095c50f",
      "19,974 whole-community electrofishing samples, 1990–2008, gathered from the states (Vermont Fish & Wildlife, "
      "NY DEC...), USGS's National Water-Quality Assessment, EPA's EMAP and REMAP surveys and others, every species "
      "with its count.",
      "The trout, char, salmon and whitefish the samples found, for the species filter and the popup, and their trout "
      "records (trout found, or none in a sample of every fish).", "all", "Public (USGS data release; open and non-proprietary).",
      None, "National Fish Habitat Partnership (NFHP) 2010 Community Fish Data. U.S. Geological Survey, ScienceBase",
      hosts=("www.sciencebase.gov",)),
    S("uw_species", "trout", "Stream Species Dataset (v1.1.3)", "University of Wyoming and the U.S. Geological Survey",
      "https://doi.org/10.5066/P13OGUSE",
      "Fish sampling events in Wyoming, Montana, eastern Idaho and the states around, 1800–2022, with the species "
      "recorded in each, compiled from Wyoming Game & Fish's RiverStation survey database, Montana FWP, the Forest "
      "Service and others.",
      "The trout, char, grayling and whitefish recorded on the Jackson map's streams and lakes, for the species filter "
      "and the popup (presence only); no score reads them.", "src:wy_trout", "CC0 1.0 (public domain).",
      "https://creativecommons.org/publicdomain/zero/1.0/",
      "Dataset of Species Presence Locations for 116 Freshwater Fish Species in Wyoming, Montana, and the Surrounding "
      "States from 1800 – 2022. U.S. Geological Survey data release, https://doi.org/10.5066/P13OGUSE",
      hosts=("www.sciencebase.gov",)),

    # ---- falls ----
    S("gnis", "falls", "Geographic Names Information System (GNIS)", "U.S. Geological Survey",
      "https://www.usgs.gov/tools/geographic-names-information-system-gnis",
      "The official names of US places and features, with positions; the current file and the 2021 archive.",
      "Named falls and rapids (also names since dropped from the current file); NHD's creek and lake names come "
      "from it too.", "all", PUBLIC_USGS, USGS_TERMS, "U.S. Geological Survey, Geographic Names Information System",
      hosts=("prd-tnm.s3.amazonaws.com/StagedProducts", "edits.nationalmap.gov"), also=("streams",)),
    S("wikidata", "falls", "Wikidata", "Wikimedia Foundation and Wikidata's editors", "https://www.wikidata.org/",
      "The free knowledge base behind Wikipedia.",
      "Waterfalls, cascades, rapids, swimming holes and plunge pools with coordinates, and their Wikipedia "
      "articles.", "all", "CC0: its data are free of rights.", "https://www.wikidata.org/wiki/Wikidata:Licensing",
      hosts=("query.wikidata.org", "www.wikidata.org")),
    S("cdfw_pad", "falls", "California Fish Passage Assessment Database",
      "California Department of Fish and Wildlife, with the Pacific States Marine Fisheries Commission",
      "https://wildlife.ca.gov/Data/BIOS",
      "An inventory of fish passage assessments: barriers, natural and built.",
      "Natural barriers (falls, cascades, chutes) as known falls, with their notes; every site (road crossings, dams, "
      "diversions) on the Fish barriers layer.", ["src:cdfw_pad", "st:CA"],
      "No licence stated on the layer.", None, "California Department of Fish and Wildlife, Passage Assessment "
      "Database [ds69]", hosts=("services2.arcgis.com/Uq9r85Potqm3MfRV",)),
    # the agencies' waterfall and barrier inventories (agencyfalls.py, barriers.py; part B of the data upgrade,
    # 2026-12-10). Licences as the layers and their pages state them, read 2026-12-10; Tennessee Landforms' CC BY-NC-SA
    # is fine for these non-commercial academic maps (logged with the overview, 2026-12-10) and is named with its credit
    S("sarp_nabi", "falls", "National Aquatic Barrier Inventory",
      "Southeast Aquatic Resources Partnership (SARP) and the U.S. Fish and Wildlife Service, with their partners",
      "https://aquaticbarriers.org/",
      "The national inventory of aquatic barriers: dams, surveyed road-stream crossings and waterfalls, merged from "
      "state, federal and partner inventories (USGS's waterfalls, WDFW's and ODFW's natural barriers, NC Wildlife "
      "Resources Commission field notes, the Forest Service's post-Helene surveys and others), each with its source.",
      "Waterfalls as known falls, with their drop heights and the source each came from (copies of the sources the "
      "maps read directly left out); dams and surveyed crossings on the Fish barriers layer and in the stream "
      "popups' \"Fish barrier downstream\" line.", "all",
      "No licence stated on the layers or the pages read; the inventory is published for public use by SARP and USFWS.",
      None, "Southeast Aquatic Resources Partnership and U.S. Fish and Wildlife Service, National Aquatic Barrier "
      "Inventory & Prioritization Tool (aquaticbarriers.org)", hosts=("tool.aquaticbarriers.org", "services.arcgis.com/QVENGdaPbd4LUkLV",),
      also=("trout",)),
    S("vt_dam_task", "falls", "Vermont dams removed in 2026", "Vermont Dam Task Force and the Vermont Natural Resources Council",
      "https://freevermontrivers.org/projects/", "The dams taken out in Vermont, a page on each.",
      "The dams taken out in 2026 that the inventories still show, as removed on the Fish barriers layer.", "st:VT",
      NONE_STATED, None, "Vermont Dam Task Force (freevermontrivers.org)", hosts=("freevermontrivers.org",), also=("trout",)),
    S("tu_sarp_lidar", "falls", "Lidar waterfalls of the Nantahala and Pisgah", "Trout Unlimited and SARP",
      "https://www.tu.org/", "Drops of 15 ft or more on larger creeks found in lidar, each looked at on imagery.",
      "Those with a waterfall seen on imagery as known falls (lidar's drop given, not as the fall's height).",
      "st:NC", "Shared for public use with credit to Trout Unlimited and SARP (the layer's sharing).", None,
      "Trout Unlimited and Southeast Aquatic Resources Partnership", hosts=("services.arcgis.com/QVENGdaPbd4LUkLV",)),
    S("odfw_fpb", "falls", "Oregon Fish Passage Barrier inventory", "Oregon Department of Fish and Wildlife",
      "https://nrimp.dfw.state.or.us/nrimp/default.aspx?pn=fishbarrierdata",
      "Oregon's fish passage barriers under the Oregon Fish Passage Barrier Data Standard, from ODFW, ODOT, BLM, "
      "the Forest Service, tribes and watershed councils.",
      "Natural falls and cascades as known falls, with their heights; the built barriers on the Fish barriers layer.",
      "st:OR", NONE_STATED, None, "Oregon Department of Fish and Wildlife, Oregon Fish Passage Barrier Data",
      hosts=("nrimp.dfw.state.or.us",), also=("trout",)),
    S("blm_or_fpb", "falls", "BLM Oregon/Washington fish passage barriers", "Bureau of Land Management, Oregon State Office",
      "https://gbp-blm-egis.hub.arcgis.com/",
      "Fish passage barriers on BLM land in Oregon and Washington (the same data standard).",
      "Waterfalls and cascades as known falls; culverts, dams and weirs on the Fish barriers layer.",
      ["st:OR", "st:WA"], GOV_NO_TERMS, None, "Bureau of Land Management",
      hosts=("services1.arcgis.com/KbxwQRRfWyEYLgp4",), also=("trout",)),
    S("tn_landforms", "falls", "Tennessee Landforms", "Tennessee Landforms (Tennessee Tech University)",
      "https://www.tnlandforms.com/",
      "A survey of Tennessee's natural features: waterfalls, arches, sinkholes, springs, with heights and access.",
      "Waterfalls as known falls, with their heights.", "st:TN",
      "CC BY-NC-SA 4.0: free for non-commercial use with credit, and what is made from it is shared alike.",
      "https://creativecommons.org/licenses/by-nc-sa/4.0/", "Tennessee Landforms, tnlandforms.com (CC BY-NC-SA 4.0)",
      hosts=("services8.arcgis.com/qJpn8feEWHB40aWm",)),
    S("usfs_aop", "falls", "Forest Service aquatic organism passage surveys", "USDA Forest Service",
      "https://data.fs.usda.gov/geodata/edw/datasets.php",
      "Field surveys of fish passage at road crossings, dams and natural features on the national forests.",
      "Surveyed waterfalls, cascades and chutes as known falls, with their heights; culverts and dams with their "
      "passability on the Fish barriers layer.", "all", GOV_NO_TERMS, USFS_TERMS, "USDA Forest Service, EDW",
      hosts=("apps.fs.usda.gov",), also=("trout",)),
    S("usgs_falls_v2", "falls", "USGS waterfalls and rapids V2.0", "U.S. Geological Survey (Martin, Tsang and Tingley)",
      "https://www.sciencebase.gov/catalog/item/5e8d2b5982cee42d13466001",
      "About 11,900 waterfalls and rapids of the conterminous United States linked to the National Hydrography Datasets, with fall type and the tallest drop for 4,700.",
      "Falls as known falls, with their heights (SARP's copy of this set carries none).", "all", GOV_NO_TERMS, None,
      "Martin, Tsang and Tingley, USGS, Waterfalls and Rapids in the Conterminous United States Linked to the National Hydrography Datasets V2.0", hosts=('www.sciencebase.gov',)),
    S("thrive_falls", "falls", "THRIVE region waterfalls", "University of Tennessee at Chattanooga",
      "https://www.utc.edu/",
      "Waterfalls of the 16-county Chattanooga THRIVE region (Tennessee, Georgia, Alabama), some with the height in the name.",
      "Falls as known falls.", ['st:TN', 'st:GA', 'st:AL'], NONE_STATED, None,
      "University of Tennessee at Chattanooga, THRIVE region waterfalls", hosts=('services.arcgis.com/UnTXoPXBYERF0OH6',)),
    S("nj_falls", "falls", "Natural waterfalls in New Jersey", "NJ Geological and Water Survey (NJDEP)",
      "https://dep.nj.gov/njgws/",
      "A statewide survey of natural waterfalls of 4 ft and more, with measured heights.",
      "Falls as known falls, with their heights.", "st:NJ", NONE_STATED, None,
      "New Jersey Geological and Water Survey, Natural Waterfalls in New Jersey", hosts=('services1.arcgis.com/QWdNfRs7lkPq4g4Q',)),
    S("wv_falls", "falls", "WV Atlas waterfalls", "West Virginia GIS Technical Center",
      "https://wvgis.wvu.edu/",
      "Waterfall points of the West Virginia Atlas.",
      "Falls as known falls.", "st:WV", NONE_STATED, None,
      "West Virginia GIS Technical Center, WV Atlas", hosts=('services.arcgis.com/xdbDcZrQnv51VAwh',)),
    S("wv_book", "falls", "West Virginia Waterfalls", "Falls listed by the guidebook of R. Hartigan, put on a web map by a WV DEP hydrologist (2018)",
      "https://www.arcgis.com/home/item.html?id=2496a33dfbe14d34982f4cff06c017d1",
      "The names and approximate places of 133 falls (no text or picture of the book).",
      "Falls the other lists don't have, as known falls.", "st:WV", NONE_STATED, None,
      "West Virginia Waterfalls (R. Hartigan)", hosts=("www.arcgis.com/sharing/rest/content/items/2496a33dfbe14d34982f4cff06c017d1",)),
    S("riverbrain", "falls", "RiverBrain", "RiverBrain and its paddlers", "https://riverbrain.com/",
      "Named whitewater rapids with their class and river.", "Rapids as known falls (kind rapids), each linked to its page.", "all", NONE_STATED, None,
      "RiverBrain", hosts=("riverbrain.com",)),
    S("pa_falls", "falls", "Pennsylvania waterfall lists", "Pennsylvania DCNR, Towson University and Sullivan County",
      "https://www.pa.gov/agencies/dcnr",
      "Waterfalls of the state parks and forests (DCNR's map tour), Ricketts Glen's falls with heights, Sullivan County's falls, and DCNR's geoheritage features.",
      "Falls as known falls.", "st:PA", NONE_STATED, None,
      "Pennsylvania DCNR; Towson University (Ricketts Glen falls); Sullivan County, PA", hosts=('services.arcgis.com/CPq7UDkBXVRqtgLR',)),
    S("tu_nc_barrier_survey", "falls", "2023 natural barrier survey (western NC)", "Trout Unlimited",
      "https://www.tu.org/",
      "Field-measured drops with pool depths on western North Carolina trout streams, summer 2023.",
      "Drops as known falls, with their measured heights.", "st:NC", NONE_STATED, None,
      "Trout Unlimited, 2023 Natural Barrier Survey", hosts=('services1.arcgis.com/754BERmVIq3RqSf8',)),
    S("vt_sga_falls", "falls", "Stream geomorphic assessment: field-mapped falls", "Vermont Agency of Natural Resources",
      "https://dec.vermont.gov/watershed/rivers",
      "Grade controls mapped in the field along Phase 2 stream geomorphic assessment reaches, among them waterfalls.",
      "Falls as known falls.", "st:VT", NONE_STATED, None,
      "Vermont Agency of Natural Resources, Stream Geomorphic Assessment Phase 2", hosts=('anrmaps.vermont.gov',)),
    S("mt_yct_barriers", "falls", "Yellowstone cutthroat barriers", "Montana Fish, Wildlife & Parks",
      "https://fwp.mt.gov/",
      "Barriers above Yellowstone cutthroat populations: falls, cascades, culverts, diversions.",
      "Falls and cascades as known falls.", ['st:MT', 'st:WY', 'st:ID'], NONE_STATED, None,
      "Montana Fish, Wildlife & Parks, Yellowstone cutthroat trout assessment", hosts=('fwp-gis.mt.gov',)),
    S("swimmingholes_list", "falls", "swimmingholes.org listings", "swimmingholes.org (an ArcGIS copy of its 2014 snapshot)",
      "https://services.arcgis.com/hRUr1F8lE8Jq2uJo/arcgis/rest/services/Swimming_holes_in_the_USA/FeatureServer/0",      # (the site itself closes on December 31, 2026)
      "A hand-kept guide to natural swimming holes, with position accuracy.",
      "Swimming holes as known falls and swimming holes.", "all", NONE_STATED, None,
      "swimmingholes.org listings", hosts=('services.arcgis.com/hRUr1F8lE8Jq2uJo',)),
    S("or_swim_holes", "falls", "Northwest Oregon swim holes", "Portland State University students",
      "https://www.pdx.edu/",
      "Swimming holes of northwest Oregon with ratings and access.",
      "Swimming holes.", "st:OR", NONE_STATED, None,
      "Portland State University, Northwest Oregon Swim Holes", hosts=('services2.arcgis.com/6Miy5NqQWjMYTGFY',)),
    S("va_access_points", "falls", "Virginia aquatic recreation access points", "Virginia Department of Conservation and Recreation",
      "https://www.dcr.virginia.gov/",
      "Fishing, swimming and boating access points of Virginia.",
      "Swimming access points as swimming holes.", "st:VA", NONE_STATED, None,
      "Virginia DCR, Aquatic recreation access points", hosts=('services1.arcgis.com/PxUNqSbaWFvFgHnJ',)),
    S("md_fish_blockage", "trout", "Maryland fish blockage locations", "Maryland Department of Natural Resources",
      "https://data.imap.maryland.gov/", "Dams, culverts and other structures that block fish, mapped by DNR.",
      "The Fish barriers layer on the Maryland side.", "st:MD", NONE_STATED, None, "Maryland DNR (MD iMAP)",
      hosts=("mdgeodata.md.gov",)),
    S("pa_breached_dams", "trout", "Historic and breached dams of Pennsylvania", "Pennsylvania Department of Environmental Protection",
      "https://www.pa.gov/agencies/dep", "Dams no longer operating, taken from old quadrangle maps with the dam safety inventory's attributes.",
      "The Fish barriers layer (breached ones, and those the state no longer finds, block nothing).", "st:PA", NONE_STATED, None,
      "Pennsylvania Department of Environmental Protection", hosts=("gis.dep.pa.gov",)),
    S("dam_registers", "trout", "State dam registers", "Virginia DCR, Connecticut DEEP, North Carolina DEQ, Georgia EPD, South Carolina DES, "
      "West Virginia DEP, Massachusetts Office of Dam Safety, Oregon WRD, California DWR, Idaho DWR and Pennsylvania DCNR",
      "https://www.dcr.virginia.gov/dam-safety-and-floodplains/",
      "The states' lists of dams with their names, heights and, in some, which are breached, removed or no dam at all.",
      "Dams on the Fish barriers layer and in the stream popups' \"Fish barrier downstream\" line (no owners' names).",
      "st:VA,CT,NC,GA,SC,WV,MA,OR,CA,ID,PA", NONE_STATED, None, "The state dam safety programs named above",
      hosts=("dsfmportal.dcr.virginia.gov",)),
    S("wdfw_fpb", "trout", "Washington Fish Passage Barrier inventory", "Washington Department of Fish and Wildlife",
      "https://wdfw.wa.gov/species-habitats/habitat-recovery/fish-passage",
      "Road crossings, dams and other instream structures and natural barriers, with their fish passage status, from "
      "WDFW's Fish Passage and Diversion Screening Inventory.",
      "The Fish barriers layer and the stream popups' \"Fish barrier downstream\" line on the Washington side.",
      "st:WA", NONE_STATED, None, "Washington Department of Fish and Wildlife, Fish Passage and Diversion Screening "
      "Inventory", hosts=("geodataservices.wdfw.wa.gov",)),
    S("massdot_culverts", "trout", "MassDOT culvert inventory", "Massachusetts Department of Transportation",
      "https://geo-massdot.opendata.arcgis.com/", "Culverts under state roads, with their shape and size.",
      "Culverts on the Fish barriers layer (passage not assessed) on the Massachusetts side.", "st:MA", NONE_STATED,
      None, "Massachusetts Department of Transportation", hosts=("gis.massdot.state.ma.us",)),
    S("ma_sxp", "trout", "Massachusetts Stream Crossings", "U.S. Geological Survey and the University of Massachusetts "
      "Amherst, with MassDEP", "https://www.usgs.gov/centers/new-england-water-science-center",
      "Road-stream crossings of the statewide culvert design tool, with their streams and roads.",
      "Road crossings on the Fish barriers layer (passage not assessed) on the Massachusetts side.", "st:MA",
      PUBLIC_USGS, USGS_TERMS, "U.S. Geological Survey and University of Massachusetts Amherst",
      hosts=("services.arcgis.com/v01gqwM5QqNysAAi",)),
    S("ma_der", "trout", "Restore Aquatic Connectivity for Flood Resilience",
      "Massachusetts Division of Ecological Restoration, with The Nature Conservancy",
      "https://www.mass.gov/orgs/division-of-ecological-restoration",
      "Dams and culverts whose removal or replacement would most help fish and lower flood risk.",
      "Those crossings and dams on the Fish barriers layer, flagged for restoration.", "st:MA", NONE_STATED, None,
      "Massachusetts Division of Ecological Restoration and The Nature Conservancy",
      hosts=("services1.arcgis.com/7iJyYTjCtKsZS1LR",)),
    S("ncdot_structures", "trout", "NCDOT structure inventory", "North Carolina Department of Transportation",
      "https://connect.ncdot.gov/resources/gis/", "Bridges, pipes and culverts under the state's roads.",
      "Pipes and culverts on the Fish barriers layer (passage not assessed) on the North Carolina side; bridges left "
      "out.", "st:NC", NONE_STATED, None, "North Carolina Department of Transportation",
      hosts=("gis11.services.ncdot.gov",)),
    S("overture", "falls", "Overture Maps places", "Overture Maps Foundation", "https://overturemaps.org/",
      "Open map data from Meta, Microsoft, Foursquare and others.",
      "By a strict rule only: a waterfall listing named falls, cascade or waterfall on a mapped creek, or a named "
      "swimming hole, where no other source has it.", "all",
      "Per provider: CDLA-Permissive-2.0 (most places), Apache-2.0 (Foursquare), CC0 (AllThePlaces).",
      "https://docs.overturemaps.org/attribution/",
      "Overture Maps Foundation, overturemaps.org; includes Foursquare data © 2024 Foursquare Labs, Inc. "
      "(Apache-2.0), transformed to the Overture schema",
      hosts=("stac.overturemaps.org", "overturemaps.org", "docs.overturemaps.org", "cdla.dev", "www.apache.org")),

    # ---- trails, roads, parking ----
    S("osm", "trails", "OpenStreetMap", "OpenStreetMap contributors (OpenStreetMap Foundation)",
      "https://www.openstreetmap.org/",
      "The free, editable map of the world, made by volunteers. Read from Geofabrik's daily extracts of each state "
      "(download.geofabrik.de).",
      "Trails and fire roads, the long trail (Pacific Crest, Appalachian, Long Trail, Horse-Shoe, "
      "Northville–Placid), roads, parking and road conditions, the road network for drive times, gated roads, "
      "stream names NHD lacks, lakes NHD misses, and waterfalls, rapids, creek pools and swimming holes.",
      "all",
      "Open Database License (ODbL): free to use with credit; a database made from it and shared publicly is to be "
      "offered under the ODbL too.", "https://www.openstreetmap.org/copyright",
      "© OpenStreetMap contributors; extracts by Geofabrik GmbH",
      hosts=("download.geofabrik.de", "overpass-api.de", "overpass.openstreetmap.fr", "www.openstreetmap.org"),
      also=("streams", "lakes", "falls", "closures"), odbl=True),
    S("usgs_trails", "trails", "National Digital Trails", "U.S. Geological Survey (The National Map)",
      "https://www.usgs.gov/national-digital-trails",
      "Official trails of the Forest Service, Park Service, state parks and counties in one layer.",
      "Official trail names, numbers, managers and allowed uses on OpenStreetMap's trails, and named official "
      "trails OpenStreetMap lacks (dotted: \"agency records only\").", "all", PUBLIC_USGS, USGS_TERMS,
      "U.S. Geological Survey, National Digital Trails", hosts=("partnerships.nationalmap.gov",)),
    S("usfs", "trails", "Forest Service roads, trails and recreation sites", "USDA Forest Service",
      "https://data.fs.usda.gov/geodata/edw/datasets.php",
      "National Forest System roads (open and closed to the public), Motor Vehicle Use Maps, system trails, "
      "trailheads and recreation sites, wilderness areas and land ownership.",
      "Gated fire roads open to walking, road classes and open dates, which trails allow bikes, trailheads, fishing "
      "and boating sites, no bikes in wilderness, and private land inside the forests.", "all", GOV_NO_TERMS, USFS_TERMS,
      "USDA Forest Service", hosts=("apps.fs.usda.gov", "www.fs.usda.gov"), also=("closures", "land")),
    S("csp", "trails", "California State Parks recreational routes", "California State Parks",
      "https://www.parks.ca.gov/?page_id=29682",
      "State Parks' trail routes with their allowed uses, and the Santa Monica Mountains trail inventory State Parks "
      "hosts; its parking lots, park entrances and off-highway-vehicle trailheads (the Santa Monica Mountains "
      "inventory's system trailheads among them).", "Which LA trails allow mountain bikes; trailheads and parking as "
      "route starts on the California maps.", ["st:CA"],
      "© California State Parks, all rights reserved: for free personal or public-sector use, credited to California "
      "State Parks, not to be sold or altered; commercial use needs its approval.",
      "https://www.parks.ca.gov/?page_id=29682", "California State Parks",
      note="Named in the LA map's credits line too.", hosts=("services2.arcgis.com/AhxrK3F6WM8ECvDi", "www.parks.ca.gov")),
    # ---- the agencies' trailheads, parking areas and access sites read from one table (accesstable.py, 2026-12-10) ----
    S("blm_rec", "trails", "BLM recreation sites and facilities", "Bureau of Land Management",
      "https://www.blm.gov/visit", "Recreation facilities (trailheads, day-use areas, boat launches) and the "
      "recreation sites where fishing is offered (from Recreation.gov's RIDB).",
      "Trailheads and parking areas as route starts (approach routes begin there and are named after them); boat launches and fishing sites as official access sites.", ["acc:BLM", "acc:BLM fishing sites"], "Public domain (a U.S. Government work); no restriction stated.", None, "Bureau of Land Management",
      hosts=("gis.blm.gov", "services1.arcgis.com/KbxwQRRfWyEYLgp4"), also=("land",)),
    S("fltfi", "trails", "Federal Lands Transportation Facility Inventory: parking areas",
      "Federal Highway Administration, Office of Federal Lands Highway", "https://highways.dot.gov/federal-lands",
      "The parking areas of all federal land agencies, with their public access and seasonal closure dates.",
      "Trailheads and parking areas as route starts (approach routes begin there and are named after them).", ["acc:FLTFI (FHWA)"], "Public domain (a U.S. Government work); no restriction stated.", None, "Federal Highway Administration, Federal Lands Highway",
      hosts=("services3.arcgis.com/9Ij3DUv1U3250Rno",)),
    S("usace_rec", "trails", "USACE recreation areas", "U.S. Army Corps of Engineers", "https://corpslakes.erdc.dren.mil/",
      "Day-use areas and land access points at the Corps' lakes.", "Trailheads and parking areas as route starts (approach routes begin there and are named after them).", ["acc:USACE"], "Public domain (a U.S. Government work); no restriction stated.", None,
      "U.S. Army Corps of Engineers", hosts=("services7.arcgis.com/n1YM8pTrFmm7L4hs", "services2.arcgis.com/sdTb0lsRURdKFejG"),
      also=("land",)),
    S("bor_mapland", "land", "Reclamation MAPLand Act easement areas", "Bureau of Reclamation",
      "https://www.usbr.gov/recreation/", "Public access easements across private land to Reclamation's lands and "
      "waters, published under the MAPLand Act.", "Access easements on the land layer.", "all",
      "Public domain (a U.S. Government work); no restriction stated.", None, "Bureau of Reclamation",
      hosts=("services1.arcgis.com/ixD30sld6F8MQ7V5",)),
    S("tn_rec_areas", "land", "Tennessee statewide recreation areas", "State of Tennessee, Strategic Technology "
      "Solutions GIS", "https://www.tn.gov/finance/sts-gis.html", "Parks and recreation areas of every level of "
      "government in Tennessee, with who manages them.", "Public recreation land on the land layer.",
      ["st:TN"], "No licence or terms stated on the data's own pages.", None,
      "State of Tennessee STS-GIS", hosts=("services1.arcgis.com/YuVBSS7Y1of2Qud1",)),
    S("ca_dwr_swp", "trails", "State Water Project recreation sites", "California Department of Water Resources",
      "https://water.ca.gov/What-We-Do/Recreation", "Recreation sites at the State Water Project's lakes (Oroville, "
      "Castaic, Pyramid ...).", "Trailheads and parking areas as route starts (approach routes begin there and are named after them).", ["acc:DWR State Water Project"], "No licence or terms stated on the data's own pages.", None,
      "California Department of Water Resources", hosts=("services.arcgis.com/aa38u6OgfNoCkTJ6",)),
    S("ca_coastal", "trails", "Coastal access locations", "California Coastal Commission",
      "https://www.coastal.ca.gov/YourCoast/", "Public coastal access points with parking.", "Trailheads and parking areas as route starts (approach routes begin there and are named after them) on the LA map's coast.",
      ["acc:CA Coastal Commission"], "A disclaimer and indemnification only (the item's licence text).", None, "California Coastal Commission",
      hosts=("services3.arcgis.com/5aaQCuq3e4GRvkFG",)),
    S("md_dnr_access", "trails", "Maryland public angler access sites", "Maryland Department of Natural Resources",
      "https://dnr.maryland.gov/fisheries/", "Public angler access sites (ramps, piers, soft launches, shore fishing).",
      "Official fishing access sites on se_pa's Maryland edge.", ["acc:Maryland DNR"], "No licence or terms stated on the data's own pages.", None,
      "Maryland Department of Natural Resources, Fishing and Boating Services", hosts=("services.arcgis.com/njFNhDsUCentVYJW",)),
    S("jackson_nc", "trails", "Jackson County trails and trailheads", "Jackson County, North Carolina, GIS",
      "https://gis.jacksonnc.org/", "The county's trailheads (Panthertown, Cashiers ...).", "Trailheads and parking areas as route starts (approach routes begin there and are named after them).", ["acc:Jackson County NC"],
      "No licence or terms stated on the data's own pages.", None, "Jackson County, NC, GIS", hosts=("gis.jacksonnc.org",)),
    S("oregon_rec", "trails", "Oregon's boating access, parks, state forests and Sno-Parks",
      "Oregon State Marine Board, Oregon Parks and Recreation Department, Oregon Department of Forestry, ODFW, ODOT",
      "https://www.oregon.gov/osmb/", "The Marine Board's boating access sites (ramps, hand launches, parking, open "
      "dates), the state parks' sites and day-use fee parks, the state forests' recreation facilities, ODFW's accessible "
      "angling sites and ODOT's Sno-Parks.", "Official boat ramps and launches; trailheads and parking areas as route starts (approach routes begin there and are named after them).", ["acc:ODF", "acc:ODFW", "acc:ODOT Sno-Parks", "acc:Oregon Parks", "acc:Oregon State Marine Board"],
      "No licence or terms stated on the data's own pages.", None, "Oregon State Marine Board; Oregon Parks and Recreation Department; Oregon Department of Forestry; "
      "Oregon Department of Fish and Wildlife; Oregon Department of Transportation",
      hosts=("services.arcgis.com/uUvqNMGPm7axC2dD",)),
    S("oregon_metro", "trails", "Metro parks access points", "Oregon Metro", "https://www.oregonmetro.gov/parks",
      "Access points of Metro's parks and natural areas.", "Trailheads and parking areas as route starts (approach routes begin there and are named after them).", ["acc:Oregon Metro"], "No licence or terms stated on the data's own pages.", None, "Oregon Metro",
      hosts=("services2.arcgis.com/McQ0OlIABe29rJJy",)),
    S("pgc", "trails", "Pennsylvania Game Commission infrastructure", "Pennsylvania Game Commission",
      "https://www.pgc.pa.gov/", "State Game Lands' parking areas, boat launches, "
      "gates and roads (open, open seasonally or closed to vehicles).",
      "Game-land parking as route starts; boat launches as official access sites; closed and seasonal gates and roads "
      "in the approach times.", ["acc:PGC"],
      "No licence stated; the Commission asks to be cited.", None, "Pennsylvania Game Commission",
      hosts=("services1.arcgis.com/k8yxvICm95iIFicb", "pgcmaps.pa.gov"), also=("closures",)),
    S("tn_parks", "trails", "Tennessee State Parks recreation assets", "Tennessee Department of Environment and "
      "Conservation, Bureau of Parks and Conservation", "https://tnstateparks.com/", "The state parks' trailheads, "
      "parking, paddling access and boat ramps.", "Trailheads and parking areas as route starts (approach routes begin there and are named after them); launches as official access sites.",
      ["acc:TN State Parks"], "No licence or terms stated on the data's own pages.", None, "Tennessee State Parks (TDEC)",
      hosts=("services5.arcgis.com/bPacKTm9cauMXVfn",)),
    S("va_dcr", "trails", "Virginia DCR trailheads, state park facilities and aquatic access",
      "Virginia Department of Conservation and Recreation", "https://www.dcr.virginia.gov/",
      "Virginia's statewide trailheads, the state parks' facilities, and DCR's 2021 compilation of aquatic recreation "
      "access points (fishing access among them).", "Trailheads and parking areas as route starts (approach routes begin there and are named after them); fishing access points as official access sites.",
      ["acc:Virginia DCR", "acc:Virginia State Parks"], "No licence or terms stated on the data's own pages.", None, "Virginia Department of Conservation and Recreation",
      hosts=("services1.arcgis.com/PxUNqSbaWFvFgHnJ",)),
    S("vrc", "trails", "Vermont River Conservancy projects", "Vermont River Conservancy", "https://www.vermontriverconservancy.org/",
      "The Conservancy's own list of its sites (read at every build): fishing, swimming and paddlers' access, and which are not open to the public.",
      "Official access sites on the Vermont map.", ["acc:Vermont River Conservancy"], "No licence or terms stated on the data's own pages.", None, "Vermont River Conservancy",
      hosts=("vermontriverconservancy.org", "services6.arcgis.com/euMyfvImpzojNGVz")),
    S("vt_towns", "trails", "Vermont Municipal Recreation Resources Database 2025", "University of Vermont",
      "https://services1.arcgis.com/YiULsZbgRKmBtdZN/arcgis/rest/services/Vermont_Municipal_Recreation_Resources_Database_2025_WFL1/FeatureServer",
      "The towns' places by the water and at their trails.", "Access sites and lots no agency lists, where free to all.", ["acc:Vermont towns"], NONE_STATED, None,
      "University of Vermont", hosts=("services1.arcgis.com/YiULsZbgRKmBtdZN",)),
    S("wa_rec", "trails", "Washington's recreation sites, boat launches and Sno-Parks",
      "Washington DNR, Department of Ecology, State Parks and Recreation Commission",
      "https://www.dnr.wa.gov/Recreation", "DNR's recreation sites (trailheads, day-use areas), Ecology's lake boat "
      "launches, the State Parks' parking areas, boat launches and Sno-Parks.",
      "Trailheads and parking areas as route starts (approach routes begin there and are named after them); boat launches as official access sites.", ["acc:WA DNR", "acc:WA Ecology", "acc:WA State Parks"], "Published as is (the items' disclaimers); no "
      "licence stated.", None, "Washington State Department of Natural Resources; Washington State Department of "
      "Ecology; Washington State Parks and Recreation Commission",
      hosts=("gis.dnr.wa.gov", "gis.ecology.wa.gov", "services5.arcgis.com/4LKAHwqnBooVDUlX")),
    S("wvdnr", "trails", "West Virginia public fishing access sites and parking areas",
      "West Virginia Division of Natural Resources", "https://wvdnr.gov/",
      "WVDNR's public fishing access sites (launches, piers, parking) and its wildlife management areas' parking.",
      "Official access sites and parking on lexington_va's West Virginia side.", ["acc:WVDNR"],
      "Free to use with credit to the West Virginia Division of Natural Resources and a link to its site; derived data "
      "only (an exact copy may not be passed on); not an official WVDNR product, and no endorsement.",
      "https://www.arcgis.com/home/item.html?id=6ece3d6f397c41c7ac44071b1e8307da",
      "West Virginia Division of Natural Resources (https://wvdnr.gov/)",
      note="Changed here: reduced to names, types, waters and parking, merged with other agencies' sites within 75 m.",
      hosts=("services9.arcgis.com/SQbkdxLkuQJuLGtx", "wvdnr.gov")),
    S("wvgis", "trails", "West Virginia trails points of interest", "West Virginia GIS Technical Center",
      "https://wvgis.wvu.edu/", "Trail parking and water access points.", "Trailheads and parking areas as route starts (approach routes begin there and are named after them).", ["acc:WV GIS Technical Center"], "No licence or terms stated on the data's own pages.", None,
      "WV GIS Technical Center", hosts=("services.wvgis.wvu.edu",)),
    S("nps_poi", "trails", "National Park Service points of interest", "National Park Service",
      "https://www.nps.gov/subjects/digital/nps-data-api.htm",
      "The parks' mapped points of interest (boat launches, canoe and kayak access, water access, trailheads, parking), "
      "the national parking-lot layer, the Smokies' and Grand Teton's parking areas, the Snake River's float landings "
      "and the Appalachian Trail's parking areas.",
      "The boat launches and water access as official fishing access sites and boat ramps (the \"Fishing access & boat "
      "ramps\" layer, where routes may start); trailheads and public parking as route starts.", ["acc:NPS"], NPS_PUBLIC,
      NPS_TERMS, "National Park Service", hosts=("mapservices.nps.gov", "www.nps.gov")),
    S("idfg", "trails", "Idaho Fish and Game fishing and boating access sites", "Idaho Department of Fish and Game",
      "https://data-idfggis.opendata.arcgis.com/",
      "IDFG's public fishing and boating access sites, with ramps and docks.",
      "The access sites in Idaho as "
      "official fishing access sites and boat ramps (the \"Fishing access & boat ramps\" layer, where routes may start).", ["acc:IDFG"],
      "No licence stated; a disclaimer leaves it to users to judge the data's fitness and releases IDFG from liability.",
      None, "Idaho Department of Fish and Game, IFWIS", hosts=("gisportal-idfg.idaho.gov", "idfg.idaho.gov")),
    S("scdnr", "trails", "South Carolina public water access", "South Carolina Department of Natural Resources",
      "https://data-scdnr.opendata.arcgis.com/",
      "SCDNR's public water access sites: boat ramps, paddle launches, piers and bank fishing.",
      "The access sites in South Carolina (the Chattooga, Tugaloo, Hartwell, Jocassee...) as "
      "official fishing access sites and boat ramps (the \"Fishing access & boat ramps\" layer, where routes may start).", ["acc:SCDNR"],
      "No licence stated; published \"to promote outdoor recreation\" with an as-is disclaimer.", None,
      "South Carolina Department of Natural Resources", hosts=("services.arcgis.com/acgZYxoN5Oj8pDLa", "www.dnr.sc.gov")),
    S("ma_ofba", "trails", "Massachusetts fishing and boating access sites (MassGIS)",
      "Massachusetts Office of Fishing and Boating Access; MassGIS",
      "https://www.mass.gov/orgs/office-of-fishing-and-boating-access",
      "The state's public fishing and boating access sites.",
      "The access sites in Massachusetts as "
      "official fishing access sites and boat ramps (the \"Fishing access & boat ramps\" layer, where routes may start).",
      [] if "maofba" in _ACC_OUT else ["acc:Massachusetts OFBA"],
      "No licence stated on the item; MassGIS describes its data as public records.", None,
      "MassGIS (Bureau of Geographic Information), Commonwealth of Massachusetts; Office of Fishing and Boating Access",
      hosts=("services1.arcgis.com/hGdibHYSPO59RG1h", "www.mass.gov")),
    S("rigis", "trails", "Rhode Island fishing and boating access (RIGIS)",
      "Rhode Island Department of Environmental Management; RIGIS", "https://www.rigis.org/",
      "Freshwater and saltwater fishing access, small-craft launches and trailer ramps.",
      "The freshwater sites in Rhode Island as "
      "official fishing access sites and boat ramps (the \"Fishing access & boat ramps\" layer, where routes may start).", ["acc:RIDEM"],
      "Provided as is; RIGIS asks that both RIGIS and the producer be acknowledged.", None,
      "RIGIS and the Rhode Island Department of Environmental Management",
      hosts=("services2.arcgis.com/S8zZg9pg23JUEexQ", "dem.ri.gov", "www.rigis.org",
             "services1.arcgis.com/HAt3zp2GOzn12Lxk")),

    # ---- closures and approach times ----
    S("caltrans", "closures", "Caltrans Lane Closure System", "California Department of Transportation",
      "https://cwwp2.dot.ca.gov/", "Current and planned closures on California's state highways.",
      "Closures on LA's mountain highways, routed along the road between their ends.", "src:ca_closures",
      "Public domain under Caltrans's Conditions of Use; free of charge.", "https://dot.ca.gov/conditions-of-use",
      hosts=("cwwp2.dot.ca.gov", "roads.dot.ca.gov")),
    S("ca_counties", "closures", "County road closures (Los Angeles, San Bernardino, Riverside, Ventura)",
      "LA County Public Works, San Bernardino County Public Works, Riverside County TLMA, Ventura County Public Works",
      "https://dpw.lacounty.gov/", "Each county's current road closures.", "Closed county roads in the LA mountains.",
      "src:ca_closures", "No licence stated on the feeds.",
      hosts=("dpw.gis.lacounty.gov", "services.arcgis.com/ZZ0KZXZVmgB1v555", "gis.countyofriverside.us",
             "services5.arcgis.com/LU8yNTyyh8FrdvWy")),
    S("eaton", "closures", "Eaton Fire impacted trails and roads", "County of Los Angeles",
      "https://egis-lacounty.hub.arcgis.com/",
      "The county's layer of trails and roads closed after the 2025 Eaton Fire, and its closure areas.",
      "Closed trails and roads, and the fire closure areas layer.", "src:la_trail_layers",
      "LA County's Enterprise GIS Terms of Use apply.", "https://egis-lacounty.hub.arcgis.com/pages/terms-of-use",
      hosts=("services.arcgis.com/RmCCgQtiZLDCtblq",)),
    S("wy_id_roads", "closures", "Teton County road closures and Idaho 511",
      "Teton County (Wyoming) Emergency Management; Idaho Transportation Department",
      "https://511.idaho.gov/", "Teton County's emergency road closures, and Idaho 511's work-zone feed.",
      "Closed roads around Jackson and on the Idaho side (Teton Valley, Palisades).", ["src:teton_county", "src:id_511"],
      "No terms stated on either feed's pages.",
      hosts=("services9.arcgis.com/6ukHJ1QHS9lvQoRO", "511.idaho.gov")),
    S("gdot", "closures", "Georgia 511 events", "Georgia Department of Transportation (published with GEMA/HS)",
      "https://511ga.org/", "Road incidents and closures across Georgia, refreshed every 15 minutes.",
      "Closed roads in the North Georgia mountains.", "src:gdot_511", "No licence stated on the layer.",
      hosts=("services1.arcgis.com/2iUE8l8JKrP2tygQ",)),
    # ---- the agencies' closures read from closuretable.py (2026-12-10) ----
    S("wzdx_more", "closures", "Work-zone feeds (WZDx): Delaware, Maryland, Washington",
      "Delaware DOT; Maryland DOT State Highway Administration; Washington State DOT",
      "https://datahub.transportation.gov/d/69qe-yiui", "The states' work zones in the national Work Zone Data Exchange "
      "format, with which lanes are closed; WSDOT's road alerts.", "Closed roads on se_pa's Delaware and Maryland edges "
      "and the Washington side of or_cascades.", ["st:DE,MD,WA"],
      "Published as open data (CC0) under the WZDx program.", None,
      "DelDOT; MDOT SHA; WSDOT", hosts=("wzdx.e-dot.com", "filter.ritis.org", "wzdx.wsdot.wa.gov", "data.wsdot.wa.gov")),
    S("county_closures_more", "closures", "County road closures (Inyo, Mono, Fresno; Clark County, WA)",
      "Inyo County; Mono County; Fresno County; Clark County, Washington",
      "https://www.inyocounty.us/", "The counties' current road closures and their reasons (winter closures, damage, "
      "construction).", "Closed roads on the Sierra maps and or_cascades.", ["cty:Inyo County, CA;Mono County, CA;Fresno County, CA;Clark County, WA"], "No licence or terms stated on the data's own pages.", None,
      "Inyo, Mono and Fresno Counties; Clark County, WA",
      hosts=("services.arcgis.com/0jRlQ17Qmni5zEMr", "services.arcgis.com/rQj5FcfuWPllzwY8", "gisprod10.co.fresno.ca.us",
             "gis.clark.wa.gov")),
    S("state_bridges", "closures", "The states' lists of closed bridges (Pennsylvania, Virginia, North Carolina, South Carolina)",
      "PennDOT; Virginia Department of Transportation; North Carolina Department of Transportation; South Carolina Department of Transportation",
      "https://gis.penndot.gov/paprojects/", "Each state's own list of its bridges with those closed to traffic; South Carolina's list of closed bridges to be replaced.",
      "Closed bridges in the approach times; a bridge its state has open isn't closed here, whatever the national list says.", ["st:PA,VA,NC,SC"], "No licence or terms stated on the data's own pages.", None,
      "PennDOT; VDOT; NCDOT; SCDOT", hosts=("gis.penndot.gov", "www.scdot.org")),
    S("closure_pages", "closures", "Road and trail closures on the agencies' own pages",
      "Plumas and Clackamas Counties; Oregon, Wyoming, West Virginia, Delaware and Maryland Departments of Transportation; Connecticut State Parks; North Carolina and Tennessee State Parks",
      "https://www.tripcheck.com/", "What the agencies' pages and public map files say is closed, with its dates and reason.", "Closed roads and trails, each quoted with its source and a link to its page.",
      ["st:CA,OR,WY,WV,DE,MD,CT,NC,TN"], "No licence stated on the pages read; North Carolina lets its texts be copied for non-commercial use with the source named.", "https://www.nc.gov/disclaimer-terms-use",
      "Plumas County; Clackamas County; ODOT TripCheck; WYDOT; WV DOH; DelDOT; MDOT CHART; CT DEEP; NC State Parks; Tennessee State Parks",
      hosts=("www.plumascounty.us", "www.clackamas.us", "www.tripcheck.com", "www.wyoroad.info", "wv511.org", "deldot.gov", "tmc.deldot.gov", "chart.maryland.gov", "ctparks.com", "www.ncparks.gov", "tnstateparks.com")),
    S("state_closures_more", "closures", "State closures and gates (Vermont, Oregon forests)",
      "Vermont Agency of Transportation; Oregon Department of Forestry",
      "https://maps.vtrans.vermont.gov/", "VTrans's highway segment closures, the Oregon state forests' road closures "
      "and gates.", "Closed roads and gates in the approach times.",
      ["st:VT,OR"], "No licence or terms stated on the data's own pages.", None,
      "VTrans; Oregon Department of Forestry",
      hosts=("maps.vtrans.vermont.gov", "gis.odf.oregon.gov")),
    S("nbi", "closures", "National Bridge Inventory", "Federal Highway Administration (via the Bureau of Transportation "
      "Statistics' NTAD)", "https://www.fhwa.dot.gov/bridge/nbi.cfm", "Every public road bridge with its condition and "
      "whether it is open, posted or closed (yearly).", "Bridges closed to all traffic over a creek or river, as road "
      "closures in the approach times; on the Fish barriers layer, which crossings are bridges and which culverts.", "all", "Public domain (a U.S. Government work); no restriction stated.", None,
      "FHWA National Bridge Inventory (BTS NTAD)", hosts=("services.arcgis.com/xOi1kZaI0eWDREZv",)),
    S("r06_orders", "closures", "Forest Service closure orders (Regions 4 and 6)", "USDA Forest Service",
      "https://www.fs.usda.gov/r06/alerts", "The forests' fire and other closure orders drawn as areas, with their "
      "order numbers and dates.", "The \"Closure orders\" layer.", ["st:OR,WY"], "Public domain (a U.S. Government work); no restriction stated.", None,
      "USDA Forest Service", hosts=("services1.arcgis.com/gGHDlz6USftL5Pau",)),
    S("road_lists", "closures", "State and agency road lists", "Vermont Agency of Transportation; Oregon Department of Forestry; Pennsylvania Game Commission; Pennsylvania DCNR, Bureau of State Parks",
      "https://geodata.vermont.gov", "Every road Vermont's towns and state class, with its class and surface; the Oregon Department of Forestry's road file (owner, blocked or open); the roads of "
      "Pennsylvania's game lands and state parks, with who may drive them.",
      "Which roads are public, private, not kept up or closed to cars, on the road cards and in the drives; game land and state park roads OpenStreetMap lacks.",
      ["st:VT", "st:OR", "st:PA"], "No licence stated in the layers' own descriptions.", None,
      "Vermont Agency of Transportation (VTrans); Oregon Department of Forestry; Pennsylvania Game Commission; Pennsylvania DCNR",
      hosts=("geodata.vermont.gov", "geo.maps.arcgis.com", "www.dcnr.pa.gov/StateParks")),
    S("ridb", "access", "Recreation Information Database (Recreation.gov)", "Recreation.gov for the federal land "
      "agencies", "https://ridb.recreation.gov/download",
      "The full export of the federal agencies' facilities (Forest Service, BLM, Park Service, Corps of Engineers, "
      "Reclamation and others), read monthly.", "Boat ramps, fishing sites, trailheads and day-use lots by the water as "
      "route starts and access points.", "all", "Public domain (a U.S. Government work); no restriction stated.", None,
      "Recreation.gov (RIDB)", hosts=("ridb.recreation.gov", "www.recreation.gov")),
    S("vt_closed_waters", "closures", "Vermont's seasonally closed waters", "Vermont Fish & Wildlife Department "
      "(10 V.S.A. App. 122, Vermont General Assembly)", VT_RULE_URL,
      "The rule's list of lakes and ponds closed to fishing outside the second Saturday in April to October 31.",
      "The seasonally closed line in those lakes' popups, matched by name inside each town's Census outline.",
      ["src:vt_trout"], "A state statute: public law, no restriction on its use.", None,
      "Vermont General Assembly", hosts=("legislature.vermont.gov",)),
    S("wilderness_all", "closures", "Wilderness areas of the United States", "Wilderness Connect (University of "
      "Montana) for the four federal wilderness agencies", "https://wilderness.net/",
      "The boundaries of every designated wilderness: Forest Service, National Park Service, BLM and Fish and Wildlife "
      "Service.", "Where bikes are kept out (the other agencies' wilderness, beside the Forest Service's own layer).",
      "all", "Public domain (a U.S. Government work); no restriction stated.", None, "Wilderness Connect, wilderness.net",
      hosts=("services1.arcgis.com/ERdCHt0sNM6dENSD",)),
    S("ne_compass", "closures", "New England Compass work zones", "Vermont Agency of Transportation (New England Compass)",
      "https://www.newenglandcompass.com/", "Work zones and road closures, seasonal ones included (Lincoln Gap, "
      "Smugglers Notch).", "Closed roads in central Vermont.", "src:ne_compass", "No terms found on its pages.",
      hosts=("api.dx.ne-compass.com",)),
    S("va511", "closures", "Virginia 511", "Virginia Department of Transportation", "https://511.vdot.virginia.gov/",
      "Road incidents and closures across Virginia.", "Closed roads around Lexington.", "src:vdot_511",
      "No terms found on its pages.", hosts=("data.511-atis-ttrip-prod.iteriscloud.com",)),
    S("ncdot_tdot", "closures", "North Carolina and Tennessee road events",
      "North Carolina Department of Transportation (DriveNC); Tennessee Department of Transportation (SmartWay)",
      "https://drivenc.gov/", "Each state's road incidents and closures.", "Closed roads around the Smokies.",
      ["src:ncdot_tims", "src:tdot_smartway"],
      "NCDOT: a disclaimer only, no licence; TDOT: no terms found on its pages.",
      hosts=("services.arcgis.com/NuWFvHYDMVmmxMeM", "spatial.tdot.tn.gov")),
    S("nps_roads", "closures", "National Park road status",
      "National Park Service: Grand Teton, Great Smoky Mountains, Blue Ridge Parkway", "https://www.nps.gov/",
      "The parks' road status layers, alerts and seasonal road pages, and the Parkway's mileposts.",
      "Closed park roads (Teton Park Road, the Smokies' seasonal roads, Parkway sections by milepost).",
      ["src:grte_roads", "src:grsm_roads", "src:blri_roads"],
      NPS_PUBLIC,
      NPS_TERMS, "National Park Service", hosts=("www.nps.gov", "services1.arcgis.com/fBc8EJBxQRMcHlei")),

    # ---- fires ----
    S("calfire", "fires", "California historic fire perimeters", "CAL FIRE Fire and Resource Assessment Program",
      "https://www.fire.ca.gov/",
      "Perimeters of California's fires, published once a year, with the Forest Service, BLM, NPS and USFWS.",
      "Fire perimeters since 2016 on LA's map and in the fish score.", "src:cal_fire",
      "No licence stated on the layer (a disclaimer).", None,
      "CAL FIRE Fire and Resource Assessment Program, with USDA Forest Service Region 5, BLM, NPS and USFWS",
      hosts=("services1.arcgis.com/jUJYIo9tSA7EHvfZ",)),
    S("nifc", "fires", "Interagency fire perimeters (history and this year, WFIGS)",
      "National Interagency Fire Center", "https://data-nifc.opendata.arcgis.com/",
      "Every agency's fire perimeters in one layer, and this year's perimeters as fires burn.",
      "Fire perimeters since 2016 outside California (the history layer, and WFIGS's all-years wildfires: the history "
      "isn't whole), and this year's everywhere.", "all",
      "No licence stated on the layers (a disclaimer only).", None,
      "National Interagency Fire Center", hosts=("services3.arcgis.com/T4QMspbfLg3qTGWY",)),
    S("usfs_fires", "fires", "Final fire perimeters (National Forest System)", "USDA Forest Service",
      "https://data.fs.usda.gov/geodata/edw/datasets.php",
      "The Forest Service's own final perimeters of the wildfires on and beside the national forests.",
      "The fires since 2016 that the lists of all agencies lack.", "all", GOV_NO_TERMS, USFS_TERMS,
      "USDA Forest Service", hosts=("apps.fs.usda.gov",)),
    S("mtbs", "fires", "Monitoring Trends in Burn Severity (MTBS)", "USDA Forest Service and U.S. Geological Survey", "https://www.mtbs.gov/",
      "The outline and the burn severity at 30 m of every fire of 500 acres and more in the East, 1,000 and more in the West, on any land.",
      "The fires since 2016 that the other lists lack, and the severity the cards give for fires from before 2020.", "all",
      GOV_NO_TERMS, None, "Monitoring Trends in Burn Severity Project (USDA Forest Service and U.S. Geological Survey)",
      hosts=("apps.fs.usda.gov", "imagery.geoplatform.gov/iipp/rest/services/Fire_Aviation")),
    S("baer", "fires", "Burned Area Emergency Response (BAER) soil burn severity", "USDA Forest Service",
      "https://burnseverity.cr.usgs.gov/baer/", "Soil burn severity maps made right after large fires (the live layer, and the raster archive since 2017).",
      "The burn severity of a reach's fires, in the fish score and on the cards, and the outline of a fire missing from the perimeter layers.",
      "all", GOV_NO_TERMS, USFS_TERMS, "USDA Forest Service, BAER",
      hosts=("apps.fs.usda.gov", "imagery.geoplatform.gov/iipp/rest/services/Fire_Aviation")),
    S("stored_layers", "context", "Stored context layers (kept along each reach, not drawn)", "Federal, state and local agencies",
      "https://github.com/alexanderswann/streams/blob/main/docs/data-coverage-playbook.md",
      "Fire, climate, snow, land cover, hazard and habitat layers from agency map services (data/stored_layers.csv), each read for the area and kept.",
      "Counted or sampled along every reach and kept for later; nothing from them is drawn or scored yet.",
      "all", "Each agency's own terms; the layers are public services, and none is redistributed.", None,
      "The agencies named in data/stored_layers.csv", hosts=('www.usbr.gov', 'www.ncei.noaa.gov', 'droughtmonitor.unl.edu', 'wcc.sc.egov.usda.gov', 'anrmaps.vermont.gov', 'apps.fs.usda.gov', 'arcgis.dvrpc.org', 'arcgisserver.digital.mass.gov', 'cteco.uconn.edu', 'data.oregon.gov', 'dnr.geodata.md.gov', 'egis.dot.ga.gov', 'egis.fire.ca.gov', 'enterprise.firstmap.delaware.gov', 'fwspublicservices.wim.usgs.gov', 'geodataservices.wdfw.wa.gov', 'gis.dcnr.pa.gov', 'gis.dnr.wa.gov', 'gis.dogami.oregon.gov', 'gis.idwr.idaho.gov', 'gis.odf.oregon.gov', 'gis.scdot.org', 'gis.srbc.gov', 'gis1.idl.idaho.gov', 'ic.imagery1.arcgis.com', 'image.gis.lacounty.gov', 'imagery.geoplatform.gov', 'lfps.usgs.gov', 'mapcase.deq.idaho.gov', 'maps.vcgi.vermont.gov', 'mapservices.pasda.psu.edu', 'mdgeodata.md.gov', 'ncfspublic.firesponse.com', 'services.arcgis.com', 'services.nconemap.gov', 'services.pasda.psu.edu', 'services.wvgis.wvu.edu', 'services.wygisc.org', 'services1.arcgis.com', 'services2.arcgis.com', 'services3.arcgis.com', 'services4.arcgis.com', 'services5.arcgis.com', 'services6.arcgis.com', 'services8.arcgis.com', 'services9.arcgis.com', 'tagis.dep.wv.gov', 'tiledimageservices.arcgis.com', 'tiles.arcgis.com', 'tnmap.tn.gov', 'utility.arcgis.com', 'vginmaps.vdem.virginia.gov', 'www.ifris.dof.virginia.gov')),
    S("usgs_dfh", "fires", "Post-fire debris-flow hazard assessments", "U.S. Geological Survey",
      "https://www.usgs.gov/programs/landslide-hazards/science/scientific-background",
      "Modelled likelihood and size of debris flows below recent burns.",
      "The debris-flow hazard below recent fires in the popups.", "all", PUBLIC_USGS, USGS_TERMS,
      "U.S. Geological Survey", hosts=("services.arcgis.com/v01gqwM5QqNysAAi",)),
    S("landfire_dist", "fires", "LANDFIRE Annual Disturbance (2020 on)", "LANDFIRE (USDA Forest Service and U.S. Department "
      "of the Interior), produced at USGS EROS", "https://doi.org/10.5066/P1XVKXRL",
      "Each year's disturbances at 30 m, with the burn severity of the wildfires (from MTBS, RAVG, BARC, the Park "
      "Service or LANDFIRE's own dNBR).",
      "The burn severity of a fire since 2020 that the Forest Service's BAER didn't map, in the fish score's burn term "
      "and the popups.", "all",
      "Public domain: CC0 1.0 (the products' metadata: \"no use constraints\").", "https://landfire.gov",
      "LANDFIRE, U.S. Department of the Interior and U.S. Department of Agriculture", hosts=("landfire.gov",)),

    # ---- land ----
    S("padus", "land", "Protected Areas Database of the United States (PAD-US) 4.1",
      "U.S. Geological Survey Gap Analysis Project", "https://www.usgs.gov/programs/gap-analysis-project/science/pad-us-data-overview",
      "Public lands, tribal land, land trusts' and other non-profits' land and conservation easements, with their "
      "owners, managers, designations and public access. Its easements come mostly from the National Conservation "
      "Easement Database (conservationeasement.us), which holds no landowner information and is kept in PAD-US since "
      "2025.",
      "The land-ownership layer (public, conservation or open, tribal and private land, with each holding's owner and "
      "manager); land with restricted or no public access (outside California); and the land and access around each "
      "lake.",
      "all", PUBLIC_USGS, USGS_TERMS, "U.S. Geological Survey (USGS) Gap Analysis Project (GAP), Protected Areas "
      "Database of the United States (PAD-US) 4.1, https://doi.org/10.5066/P96WBCHS",
      note="The land-ownership layer shows the names PAD-US gives, private owners' and easements' included.",
      hosts=("services.arcgis.com/v01gqwM5QqNysAAi",), also=("lakes",)),
    S("idl_nav", "land", "Idaho navigable waters and publicly accessible endowment land", "Idaho Department of Lands",
      "https://www.idl.idaho.gov/",
      "The public trust parcels of the rivers and lakes the Department holds navigable (Navigable Waters), and which "
      "state endowment land the public can legally reach.",
      "The stream popups' navigable water line on those rivers' reaches; endowment land's public access on the land "
      "layer.", ["st:ID"], NONE_STATED,
      "Idaho Department of Lands", hosts=("gis1.idl.idaho.gov", "services2.arcgis.com/1cvrwLhZRFh3okEF")),
    S("or_dsl", "land", "Oregon-owned waterways", "Oregon Department of State Lands",
      "https://www.oregon.gov/dsl/waterways/Pages/maps.aspx",
      "Waterways the State of Oregon owns: declared title-navigable by legislative, judicial or administrative "
      "proceedings, or tidal.", "The stream popups' state-owned waterway line on those reaches.", ["st:OR"],
      NONE_STATED, "Oregon Department of State Lands", hosts=("maps.dsl.state.or.us",)),
    S("land_contacts", "land", "Land managers' and land trusts' own web pages", "Each agency, tribe and non-profit named",
      "", "The website and main office phone each organization publishes on its own pages, read there by hand "
      "(scripts/land_contacts.csv, with the day each was read).",
      "Whom to ask about a piece of public, tribal or conservation land, in the land-ownership layer's popups.",
      "all", "Each organization's own public contact details, linked to its own pages; nothing is copied from them "
      "but a name, a web address and a phone number.", None, None, hosts=()),
    S("land_rules", "land", "Permits, passes and rules of public land", _land_rules(),
      "", "What each agency, park, tribe and land trust asks of visitors on its land, from its own web pages, read there by hand "
      "(data/access_rules.csv, with the page and the day each was read).",
      "The permit or pass on the cards of the land, its creeks and its places: a sentence in our words, with the page's link and the day it was read. "
      "Prices, seasons and catch limits are left to the page.",
      "all", "Each publisher's own public web page, linked; nothing is copied from them but the fact.", None, None, hosts=()),
    S("parcel_viewers", "land", "County and state parcel viewers (links only)", "Each county's assessor or GIS office, "
      "or its state", "", "The official online maps where a parcel's owner can be looked up "
      "(scripts/county_viewers.csv).",
      "The popups for private land link to the official parcel viewer of its county, at the spot where the viewer "
      "allows it: the owner's full record is there. The maps read nothing from these viewers.",
      "all", "Links only. Each viewer has its own terms; some restrict copying their data, which the maps don't do.",
      None, None, hosts=()),
    S("cpad", "land", "California Protected Areas Database (CPAD)",
      "CPAD (www.calands.org), served by the California Natural Resources Agency",
      "https://www.calands.org/", "California's parks and open space, with their public access.",
      "Land with restricted or no public access on LA's map.", "src:cpad",
      "No licence stated on the service, which credits CPAD as below.", None,
      "California Protected Areas Database (CPAD), www.calands.org", hosts=("gis.cnra.ca.gov",)),
    S("fws_ch", "land", "Critical habitat for threatened and endangered species", "U.S. Fish and Wildlife Service",
      "https://ecos.fws.gov/ecp/report/critical-habitat",
      "Designated critical habitat (not closure boundaries).",
      "Critical habitat of stream species (fish, mussels, stream amphibians) on the map and in the popups.", "all",
      "Use constraints: none (the layer); its files are not the legal source for the boundaries.",
      "https://www.fws.gov/disclaimer", "U.S. Fish and Wildlife Service",
      hosts=("services.arcgis.com/QVENGdaPbd4LUkLV",)),
    S("nmfs_ch", "land", "Salmon, steelhead and sturgeon critical habitat", "NOAA Fisheries",
      "https://www.fisheries.noaa.gov/",
      "Designated critical habitat of the salmon, steelhead, sturgeon and eulachon NOAA lists, by listed unit.",
      "Critical habitat of those river fish on the map and in the popups, where NOAA designated any (read on every map).",
      "all",
      "Public information that may be copied; NOAA asks for \"Courtesy: National Oceanic and Atmospheric "
      "Administration\".", "https://www.fisheries.noaa.gov/website-policies-and-disclaimers",
      "Courtesy: National Oceanic and Atmospheric Administration", hosts=("services2.arcgis.com/C8EMgrsFcRFL6LrL",)),
    S("nid", "temp", "National Inventory of Dams", "U.S. Army Corps of Engineers",
      "https://nid.sec.usace.army.mil/",
      "Every dam in the United States that meets the inventory's size or hazard criteria: location, height, storage.",
      "Which reservoirs are deep enough, and hold their water long enough, to release cold water: the tailwaters below them "
      "(the fish score's water temperature, flow class and warm-water gate). The dams' purposes: which lakes are water supply reservoirs. "
      "The high-hazard dams that people work: the cards' warning that the water can rise quickly below them.", "all",
      "Public information of the U.S. federal government.", "https://nid.sec.usace.army.mil/",
      hosts=("services2.arcgis.com/FiaPA4ga0iQKduv3",)),

    # ---- cell coverage ----
    S("fcc_bdc", "cell", "National Broadband Map: mobile broadband availability (Broadband Data Collection)",
      "Federal Communications Commission (FCC)", "https://broadbandmap.fcc.gov/",
      "Where each facilities-based mobile carrier reports 4G LTE and 5G-NR service, by state, twice a year, as the "
      "FCC's own hexagons (H3 resolution 9: 0.1 km2, about 1,100 ft across), a hexagon counted where its centre lies "
      "in the carrier's coverage. The carriers model it under the FCC's rules: 4G LTE at 5/1 Mbps and 5G-NR at 7/1 "
      "Mbps, each with a 90 % chance at the cell's edge and the cell half loaded, for a phone outdoors. A model, not a "
      "measurement.",
      "The Cell coverage layer: where each carrier, or any, reports 4G LTE or 5G outdoors, and each carrier's signal "
      "at a tapped spot. Read through the FCC's Public Data API, with an FCC account's API token.",
      "all", "The FCC's API Terms of Service: its data may be used to search, display and analyze, as is; content "
      "changed may not be presented as the FCC's own, so the layer says it is derived from FCC data (the hexagons "
      "outlined together, cut at the map's edge).",
      "https://www.fcc.gov/reports-research/developers/api-terms-service",
      "This product uses the FCC Data API but is not endorsed or certified by the FCC.",
      note="Networks most phones can't use are left out of the layer: Southern Linc, Southern Company's network for "
           "utilities and businesses (the FCC's data doesn't mark them, so they are named in 11e_coverage.py).",
      hosts=("bdc.fcc.gov/api/public/map", "broadbandmap.fcc.gov"), accessed=("_national/fcc_bdc/*.json.gz",)),
    S("vt_drive", "cell", "Mobile Wireless Drive Test, 2024/25: voice test totals", "Vermont Department of Public Service",
      "https://www.arcgis.com/home/item.html?id=b5a57ec08f0a44229aa8d1740cd0e3bb",
      "Test calls placed with ordinary phones on Vermont's roads, fall 2024 to summer 2025: how many worked, by carrier and "
      "hexagon about 0.6 mi across.",
      "The Cell coverage layer: the test calls made within a mile of a tapped spot, and how the calls came out where a carrier "
      "claims signal and where it doesn't.",
      ["st:VT"], "No warranty (Vermont Center for Geographic Information's disclaimer); no licence stated.", None,
      "Vermont Department of Public Service",
      hosts=("services3.arcgis.com/5tLOjexclC0TuD0h",), accessed=("_national/signal_tests/vt_*.csv.gz",)),
    S("cpuc_calspeed", "cell", "CalSPEED mobile broadband field test", "California Public Utilities Commission",
      "https://www.cpuc.ca.gov/industries-and-topics/internet-and-phone/broadband-mapping-program/mobile-broadband-testing",
      "A phone of each carrier tried at about 4,300 places in California, twice a year: whether a download finished, how fast. "
      "The newest round is read. It sends data and places no call, so it doesn't show whether a call would go through.",
      "The same as Vermont's, on the California maps: the data tests made within a mile of a tapped spot.",
      ["st:CA"], "Information on the commission's website is considered in the public domain, unless otherwise indicated.",
      "https://www.cpuc.ca.gov/about-cpuc/conditions-of-use", "California Public Utilities Commission (CalSPEED)",
      hosts=("www.cpuc.ca.gov",), accessed=("_national/signal_tests/ca_*.csv.gz",)),

    # ---- soils ----
    S("ssurgo", "geology", "Soil Survey Geographic Database (SSURGO), through Soil Data Access",
      "USDA Natural Resources Conservation Service", "https://sdmdataaccess.sc.egov.usda.gov/",
      "The national soil survey, county by county: each map unit's drainage class, hydrologic group, saturated "
      "conductivity, texture and water table.",
      "The \"Soil\" line in the stream popups.", "all",
      "Public domain (a U.S. Government work); NRCS asks to be credited.",
      "https://www.nrcs.usda.gov/resources/data-and-reports/soil-survey-geographic-database-ssurgo",
      "Soils: Soil Survey Staff, Natural Resources Conservation Service, USDA. Soil Survey Geographic (SSURGO) "
      "Database, https://sdmdataaccess.sc.egov.usda.gov/",
      note="Changed here: each reach takes the map unit under most of its line; outlines simplified by about 2 m.",
      hosts=("sdmdataaccess.sc.egov.usda.gov",), accessed=("_national/ssurgo/mukeys.csv",)),

    # ---- bedrock ----
    S("vadeq_springs", "geology", "Virginia springs and their measured flow", "Virginia Department of Environmental Quality",
      "https://geohub-vadeq.hub.arcgis.com/",
      "DEQ's spring database: 1,638 springs and the flow and temperature measured at them since 1928.",
      "The stream type on a creek's card: a spring creek is one whose measured springs give half or more of its late-summer flow. "
      "No score reads it.", "src:va_springs",
      "DEQ's terms of use (read 2026-12-28): its GIS information is in the public domain and may be copied; it suggests citing the source.",
      "https://geohub-vadeq.hub.arcgis.com/pages/terms-of-use",
      "Joel P. Maynard, Virginia Department of Environmental Quality, Groundwater Characterization Program",
      hosts=("services2.arcgis.com/sbxfmy5nfd6wmwcw",)),
    S("wvdep_springs", "geology", "West Virginia karst springs", "West Virginia Department of Environmental Protection",
      "https://tagis.dep.wv.gov/", "204 karst springs with their flow, most from the state geological survey's Springs of West Virginia.",
      "The stream type on a creek's card, as Virginia's springs. No score reads it.", "src:wv_springs",
      "No licence stated (checked 2026-12-28).", None, "West Virginia Department of Environmental Protection",
      hosts=("tagis.dep.wv.gov/arcgis/rest/services/wrpa_web_gis",)),
    S("wvges_springs", "geology", "Springs of West Virginia: flow and temperature", "West Virginia Geological and Economic Survey",
      "https://www.wvgs.wvnet.edu/springs", "1,204 springs, 821 with the flow measured at them (its date, its amount) and 614 with a temperature, 1911 to 1999.",
      "The stream type on a creek's card, as Virginia's springs: the late-summer flow, where it was measured then. No score reads it.", "src:wv_springs",
      "\"Permission to reproduce this material is granted if acknowledgement is given to the West Virginia Geological and Economic Survey.\"", None,
      "West Virginia Geological and Economic Survey", note="Changed here: the measurements of a day are one; no spring's name is kept.", hosts=("www.wvgs.wvnet.edu",)),
    S("sgmc", "geology", "State Geologic Map Compilation (SGMC), ver. 1.1", "U.S. Geological Survey",
      "https://doi.org/10.5066/F7WH2N65",
      "One seamless map of the 48 state geologic maps (1:50,000 to 1:1,000,000), each unit with its rocks. Horton, "
      "J.D., 2017, The State Geologic Map Compilation (SGMC) geodatabase of the conterminous United States (ver. 1.1, "
      "August 2017): U.S. Geological Survey data release; methods in USGS Data Series 1052.",
      "The Bedrock layer, and in the stream popups the rock under each reach and the share of its watershed on "
      "limestone or dolomite.", "all",
      "Public domain (a U.S. Government work); USGS asks that it be acknowledged, that changes be described and that "
      "nothing made from it be said to be approved or endorsed by USGS.",
      "https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits",
      "Bedrock: U.S. Geological Survey, State Geologic Map Compilation (Horton, 2017), "
      "https://doi.org/10.5066/F7WH2N65",
      note="Changed here: the units' rocks are grouped into six classes (limestone, dolomite and marble; mixed, with "
           "limestone; sandstone and shale; granite, gneiss and schist; volcanic; sand, gravel and clay), a unit with "
           "limestone only as a minor rock shown as its main rock; outlines simplified by 20 m and cut to each map; the "
           "watershed shares worked out on the maps' own drainage grids. Not reviewed or endorsed by USGS.",
      hosts=("www.sciencebase.gov", "doi.org/10.5066/f7wh2n65"), accessed=("_national/sgmc/*.gdb",)),
    S("va_carbonate", "geology", "Carbonate Rock of Virginia", "Virginia Energy, Geology and Mineral Resources",
      "https://www.energy.virginia.gov/gis/rest/services/DGMR/CarbonateRock/MapServer",
      "Where Virginia's limestone and dolomite is, in three classes (carbonate, mixed, minor), from the state's 2021 "
      "geologic map, 1:250,000.",
      "In Virginia, the limestone of the Bedrock layer and of the stream popups' Bedrock and Drains lines, in place of "
      "the national compilation's.", "st:VA", "No licence stated (checked 2026-12-29).", None,
      "Virginia Energy, Geology and Mineral Resources",
      note="Changed here: laid over the national compilation's units; its minor class isn't counted as limestone.",
      hosts=("www.energy.virginia.gov/gis/rest/services/dgmr/carbonaterock",)),
    S("grsm_geology", "geology", "Geologic map of the Great Smoky Mountains National Park region", "U.S. Geological Survey",
      "https://pubs.usgs.gov/of/2005/1225/",
      "The rock units of the park and the valleys around it, Tennessee and North Carolina, 1:100,000. Southworth, S., "
      "Schultz, A., and Denenny, D., 2005, U.S. Geological Survey Open-File Report 2005-1225.",
      "Around the park, the limestone of the Bedrock layer and of the stream popups' Bedrock and Drains lines, in place "
      "of the national compilation's.", "box:-84.0,35.37,-83.0,35.88", PUBLIC_USGS, USGS_TERMS,
      "U.S. Geological Survey, Open-File Report 2005-1225",
      note="Changed here: its units grouped into limestone, limestone with other rocks, and the rest.",
      hosts=("pubs.usgs.gov/of/2005/1225",), accessed=("_national/geomaps/tn_grsm.zip",)),

    # ---- base maps ----
    S("esri", "base", "Esri basemaps: World Light Gray (base and labels), World Hillshade, World Imagery", "Esri",
      "https://www.esri.com/",
      "Esri's online map layers.",
      "The light gray map the maps open on, the place and road labels, the 2D terrain shading and the satellite "
      "view.", "all", "Licensed under Esri's Master License Agreement, as each layer's own page says.",
      "https://www.esri.com/en-us/legal/terms/full-master-agreement",
      "Light gray and labels: Esri, HERE, Garmin, © OpenStreetMap contributors, and the GIS User Community. "
      "Imagery: Esri, Vantor, Earthstar Geographics, and the GIS User Community. Hillshade: Esri, Vantor, Airbus DS, "
      "USGS, NGA, NASA, CGIAR, N Robinson, NCEAS, NLS, OS, NMA, Geodatastyrelsen, Rijkswaterstaat, GSA, Geoland, "
      "FEMA, Intermap, and the GIS user community.", hosts=("server.arcgisonline.com",)),
    S("usgs_topo", "base", "USGS Topo base map", "U.S. Geological Survey (The National Map)",
      "https://www.usgs.gov/programs/national-geospatial-program/national-map",
      "The National Map's topographic base map.",
      "The \"USGS Topo\" base map choice, and the base map a phone keeps for use with no connection.", "all", PUBLIC_USGS,
      USGS_TERMS, "USGS The National Map", hosts=("basemap.nationalmap.gov",)),
    S("usgs_imagery", "base", "USGS imagery base map", "U.S. Department of Agriculture (NAIP) and U.S. Geological Survey (The National Map)",
      "https://www.usgs.gov/programs/national-geospatial-program/national-map",
      "The National Map's orthoimagery: USDA National Agriculture Imagery Program aerial photos.",
      "The satellite choice with no connection, where a phone saved a view with satellite.", "all",
      "Public domain: U.S. Government aerial imagery (USDA NAIP), served by the USGS, which asks to be credited.",
      USGS_TERMS, "USDA, USGS The National Map: Orthoimagery",
      hosts=("basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly",)),
    S("opentopomap", "base", "OpenTopoMap", "OpenTopoMap", "https://opentopomap.org/about",
      "A topographic map drawn from OpenStreetMap and SRTM elevation.", "The \"OpenTopoMap\" base map choice (2D).",
      "all", "CC BY-SA 3.0, with the credit below.", "https://creativecommons.org/licenses/by-sa/3.0/",
      "Map data: © OpenStreetMap contributors, SRTM | Map display: © OpenTopoMap (CC-BY-SA)",
      hosts=("*.tile.opentopomap.org", "opentopomap.org")),
    S("terrain_tiles", "base", "Terrain Tiles on AWS", "Mapzen / Tilezen, hosted by the AWS Open Data Program",
      "https://registry.opendata.aws/terrain-tiles/",
      "Elevation tiles of the world, built from the USGS 3DEP, SRTM and GMTED2010 and NOAA's ETOPO1.",
      "The 3D maps' terrain and their terrain shading (a phone keeps them at a low zoom for use with no connection).",
      "all",
      "Each source's own terms (the USGS data are public domain); the tiles ask for the credit below.",
      "https://github.com/tilezen/joerd/blob/master/docs/attribution.md",
      "United States 3DEP (formerly NED) and global GMTED2010 and SRTM terrain data courtesy of the U.S. Geological "
      "Survey; global ETOPO1 terrain data U.S. National Oceanic and Atmospheric Administration",
      hosts=("s3.amazonaws.com/elevation-tiles-prod",)),
    S("fonts", "base", "Noto Sans map fonts (Protomaps basemap assets)", "Protomaps",
      "https://github.com/protomaps/basemaps-assets", "Font glyphs for vector map labels.",
      "The lettering of the maps' labels.", "all", "SIL Open Font License.",
      "https://github.com/protomaps/basemaps-assets", hosts=("protomaps.github.io",)),

    # ---- software ----
    S("maplibre", "software", "MapLibre GL JS", "MapLibre contributors", "https://maplibre.org/",
      "The JavaScript library of every map here.", "Draws the maps and their terrain.", "all", "BSD 3-Clause.",
      "https://github.com/maplibre/maplibre-gl-js/blob/main/LICENSE.txt", hosts=("unpkg.com/maplibre-gl@*",)),
    S("plotly_pako", "software", "plotly.js and pako", "Plotly, Inc.; Vitaly Puzrin and Andrei Tuputcyn",
      "https://plotly.com/javascript/",
      "plotly.js draws the creek profiles' charts; pako unpacks the one-file map's data.",
      "The creek profiles and the one-file map.", "all", "Both MIT.",
      "https://github.com/plotly/plotly.js/blob/master/LICENSE",
      hosts=("cdn.jsdelivr.net/npm/plotly.js-dist-min@*", "cdn.jsdelivr.net/npm/pako@*")),
]


def _parcel_used():
    """{source key: the maps whose built parcels_data.js took names from it} (11d_parcels.py writes the key with each
    source since 2026-12-03): a statewide row ("*, NC") is credited on every map it served, with no list kept by hand"""
    import json
    used = {}
    for a in AREAS:
        p = os.path.join(ROOT, "output", a, "parcels_data.js")
        try:
            P = json.loads(open(p).read().split("=", 1)[1].rstrip().rstrip(";"))
        except (OSError, ValueError, IndexError):
            continue
        for s in P.get("src") or []:
            if len(s) > 5 and s[5]:
                used.setdefault(s[5], set()).add(a)
    return used


def _parcel_layers():
    """One entry per official parcel layer 11d_parcels.py reads for owners' names (scripts/parcel_sources.csv); its maps:
    every map whose built parcels_data.js took names from it (never a list kept by hand)"""
    import parcelsrc
    rows = parcelsrc.sources()
    used = _parcel_used()
    where = lambda u: re.sub(r"^https?://", "", u).split("/rest/")[0] if u else ""       # host and service folder
    return [S("parcels_" + r["key"], "land", f"{r['name']} (owners' names)", r["publisher"], r["terms"] or r["url"],
              "Parcel outlines with their owners' names, as the publisher gives them" +
              (f", as of {r['as_of']}" if r["as_of"] else "") + ".",
              "The owners' names of the private parcels beside the map's streams and lakes, in the land-ownership "
              "layer, where each popup names this source and its date. On private land farther from the water, a tap asks the "
              "publisher's service for the owner's name at that one spot, and nothing of it is kept. Never a mailing address, phone or e-mail.",
              tuple("out:" + k for k in sorted(used.get(r["key"], ()))), (r["licence"][:1].upper() + r["licence"][1:]).replace("[DATE]", "the day each map was built") + ".",
              r["terms"] or None, f"{r['publisher']}, {r['name']}",
              hosts=tuple(h for h in (where(r["url"]), where(r["table"])) if h))
            for r in rows]


SOURCES += _parcel_layers()


def _arcgis_layers():
    """One entry per publisher of the ArcGIS layers arcgislayers.py reads (scripts/arcgis_layers.csv): gauges, instream
    flow lines, flow classes, channel inventories ... stored along the reaches (gap #12, 2026-12-10); no score uses them."""
    import csv
    path = os.path.join(HERE, "arcgis_layers.csv")
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(ln for ln in f if not ln.startswith("#")))
    by = {}
    for r in rows:
        by.setdefault(r["by"], []).append(r)
    host = lambda u: re.sub(r"^https?://", "", u).split("/rest/")[0] if u else ""
    out = []
    for i, (who, rs) in enumerate(by.items()):
        names = list(dict.fromkeys(r["name"] for r in rs))
        terms = list(dict.fromkeys(r["terms"].split(";")[0].strip() for r in rs))
        out.append(S("arcgis_" + re.sub(r"\W+", "_", who.lower())[:40], "flow", "; ".join(names[:3]) + (" and more" if len(names) > 3 else ""),
                     who, rs[0]["service"].rsplit("/rest/", 1)[0],
                     "Map layers of the publisher's ArcGIS service: " + "; ".join(names) + ".",
                     "Stored along the streams (each feature joined to its NHDPlus line) in the map's data; no score or "
                     "display uses them yet.",
                     sorted({"st:" + r["state"] for r in rs if r["state"] != "US"}), "; ".join(terms)[:300] + ".", None, who,
                     hosts=tuple(dict.fromkeys(h for h in (host(r["service"]) for r in rs) if h))))
    return out


SOURCES += _arcgis_layers()
# the same gap's sources published as files (flowfiles.py)
SOURCES += [
    S("bpa_streamflow", "flow", "Historical streamflow data: modified and no-regulation flows", "Bonneville Power Administration",
      "https://www.bpa.gov/energy-and-services/power/historical-streamflow-data",
      "Columbia basin river flows with today's irrigation and without the dams' regulation, at control points.",
      "Stored with the streams' data for the control points inside a map; no score or display uses them yet.",
      ["st:OR", "st:WA", "st:ID", "st:WY"], "A U.S. federal agency's published data; no licence stated.", None,
      "Bonneville Power Administration", hosts=("www.bpa.gov/-/media/Aep/power/historical-streamflow-reports",)),
]
def _table_sources():
    """One entry per publisher of the PDF reports and web pages tables.py reads (scripts/table_sources.csv, mode read)."""
    import csv
    path = os.path.join(HERE, "table_sources.csv")
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(ln for ln in f if not ln.startswith("#")) if r["mode"] == "read"]
    by = {}
    for r in rows:
        by.setdefault(r["publisher"], []).append(r)
    out = []
    for pub, rs in by.items():
        scopes = sorted({("all" if x == "all" else "st:" + x) for r in rs for x in r["scope"].split(";") if x != "none"})
        if not scopes:
            continue
        pubdom = any(r["terms"].startswith("Federal agency work") for r in rs)
        out.append(S("tables_" + re.sub(r"\W+", "_", pub.lower()).strip("_"), "flow",
                     f"Reports and pages with tables: {'; '.join(r['name'] for r in rs[:3])}" + (" and more" if len(rs) > 3 else ""),
                     pub, rs[0]["url"],
                     "Tables published only in PDF reports or web pages (" + ", ".join(r["name"] for r in rs[:2]) + "), stored whole.",
                     "Stored with the stream and gauge data and joined to gauges and reaches by number, position and name; "
                     "no score or display uses them yet.",
                     scopes if "all" not in scopes else "all",
                     "Public domain (a U.S. federal agency's work)." if pubdom else NONE_STATED, None, pub,
                     hosts=tuple(sorted({re.sub(r"^https?://", "", r["url"]).split("/")[0] for r in rs}))))
    return out


SOURCES += _table_sources()

def _flow_stats():
    """One entry per publisher of the flow statistics, model output, data releases and forecasts flowstats.py reads
    (scripts/flow_stats.csv, gap #12, 2026-12-10): stored along the reaches and gauges; no score or display uses them."""
    import csv
    path = os.path.join(HERE, "flow_stats.csv")
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(ln for ln in f if not ln.startswith("#")))
    by = {}
    for r in rows:
        by.setdefault(r["by"], []).append(r)
    host = lambda u: re.sub(r"^https?://", "", u).split("/")[0] if u else ""
    out = []
    for who, rs in by.items():
        names = list(dict.fromkeys(r["name"] for r in rs if not r["name"].startswith("(same")))
        terms = list(dict.fromkeys(r["terms"].split(";")[0].strip() for r in rs if r["terms"]))
        maps = sorted({"st:" + s for r in rs for s in r["state"].split("|") if s != "US"}) if all(r["state"] != "US" for r in rs) else ["all"]
        out.append(S("flowstats_" + re.sub(r"\W+", "_", who.lower())[:40], "flow", "; ".join(names[:3]) + (" and more" if len(names) > 3 else ""),
                     who, rs[0]["url"], "Flow statistics, modelled flows, data releases or forecasts: " + "; ".join(names) + ".",
                     "Stored along the reaches and gauges in the map's data; no score or display uses them yet.",
                     maps, "; ".join(terms)[:300] + ".", None, who,
                     hosts=tuple(dict.fromkeys([h for h in (host(r["url"]) for r in rs) if h] + [
                         h for r in rs for h in {"github_rdata": ("raw.githubusercontent.com",), "nwrfc": ("api.water.noaa.gov",),
                                                 "cnrfc": ("api.water.noaa.gov",), "nwm_meta": (
                             "noaa-nwm-retrospective-3-0-pds.s3.amazonaws.com", "noaa-nwm-pds.s3.amazonaws.com")}.get(r["kind"], ())]))))
    return out


SOURCES += _flow_stats()


def _rights_sources():
    """One entry per publisher of the withdrawal, diversion and water-right layers rights.py reads (scripts/
    rights_sources.csv): intakes, measured diversions, instream-flow rights, flow classes ... stored along the streams
    (gap #12, 2026-12-10); no score uses them. Sources not read (a robots.txt or a form forbids a program) get no entry."""
    import csv
    path = os.path.join(HERE, "rights_sources.csv")
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(ln for ln in f if not ln.startswith("#")) if r["method"] != "needs_user"]
    by = {}
    for r in rows:
        by.setdefault(r["by"], []).append(r)
    host = lambda u: re.sub(r"^https?://", "", u).split("/")[0] if u else ""
    out = []
    for who, rs in by.items():
        names = list(dict.fromkeys(r["name"] for r in rs))
        terms = list(dict.fromkeys(r["terms"].split(";")[0].strip() for r in rs))
        out.append(S("rights_" + re.sub(r"\W+", "_", who.lower())[:40], "flow", "; ".join(names[:3]) + (" and more" if len(names) > 3 else ""),
                     who, rs[0]["url"].split("?")[0].rsplit("/rest/", 1)[0], "Withdrawal, diversion and water-right data of the publisher: " + "; ".join(names) + ".",
                     "Stored along the streams (each feature joined to its NHDPlus line) in the map's data; no score or "
                     "display uses them yet.",
                     sorted({"st:" + r["state"] for r in rs if r["state"] != "US"}), "; ".join(terms)[:300] + ".", None, who,
                     hosts=tuple(dict.fromkeys(h for h in (host(r["url"]) for r in rs) if h))))
    return out


SOURCES += _rights_sources()


def _land_layers():
    """One entry per extra boundary layer 11c_land.py reads beside PAD-US (scripts/land_sources.csv); its maps: those whose
    built land_data.js names it in its source line (never a list kept by hand)"""
    import json, landsrc
    heads = {}
    for a in AREAS:
        try:
            t = open(os.path.join(ROOT, "output", a, "land_data.js")).read(4000)
            heads[a] = json.loads('"' + re.search(r'"src":"((?:[^"\\]|\\.)*)"', t).group(1) + '"')
        except (OSError, AttributeError, ValueError):
            continue
    where = lambda u: re.sub(r"^https?://", "", u).split("/rest/")[0] if u else ""
    return [S("land_" + r["key"], "land", f"{r['name']} (land holdings)", r["publisher"], r["terms"] or r["url"],
              "Land boundaries with their owner or holder, access and name, as the publisher gives them" +
              (f", {r['as_of']}" if r["as_of"] else "") + ".",
              "Land the land-ownership layer would otherwise draw as plain private: where PAD-US has no holding, this "
              "layer's easements and agency lands, with their holders' names and public access.",
              tuple("out:" + a for a, h in sorted(heads.items()) if r["name"] in h),
              r["licence"][:1].upper() + r["licence"][1:] + ".", r["terms"] or None, f"{r['publisher']}, {r['name']}",
              hosts=(where(r["url"]),))
            for r in landsrc.sources()]


SOURCES += _land_layers()

# The waterfall guides of data/known_falls_curated*.csv, by the name their `source` column gives (several joined by
# " · "). card: a source with its own entry above, not repeated in the guides' list.
GUIDES = {
    "OpenStreetMap": dict(card="osm"), "USGS GNIS": dict(card="gnis"), "USGS GNIS (locale)": dict(card="gnis"),
    "Overture Maps": dict(card="overture"), "Great Smoky Mountains NP": dict(card="grsm"),
    "World Waterfall Database": dict(url="https://www.worldwaterfalldatabase.com/",
                                     terms="Used with its owners' consent."),
    "nnywaterfalls.com (David J. Schryver)": dict(url="https://nnywaterfalls.com/",
                                                  terms="Used with its owner's consent."),
    "gawaterfalls.com (Mark Ozboyd)": dict(url="https://www.gawaterfalls.com/",
                                           terms="No licence stated for its list; each fall links its page."),
    "New England Waterfalls": dict(url="https://www.newenglandwaterfalls.com/", by="Greg Parsons",
                                   terms="Its site's notice covers its photographs (not used here); none for its "
                                         "text."),
    "SGM waterfall list (Chester et al. 1999)": dict(url="https://www.tchester.org/sgm/lists/waterfalls.html",
                                                     by="Tom Chester, Jane Strong and Paul Ayers",
                                                     terms="Free to reproduce with credit to the list."),
    "Vermont waterfall inventory (1985)": dict(by="Vermont Agency of Natural Resources, 1985–88 survey",
                                               terms=NONE_STATED),
    "Vermont River Conservancy": dict(url="https://vermontriverconservancy.org/", terms=NONE_STATED),
    "RiverBrain": dict(url="https://riverbrain.com/", terms=NONE_STATED),
    "ncwaterfalls.com": dict(url="https://ncwaterfalls.com/", terms=NONE_STATED),
    "Waterfall Hero": dict(url="https://waterfallhero.blogspot.com/", terms=NONE_STATED),
    # these four: their sites' terms restrict reuse or couldn't be read; kept, credited and linked ("Keep them", the
    # user, 2026-11-25)
    "Trail Finder": dict(url="https://www.trailfinder.info/", by="Upper Valley Trails Alliance",
                         terms_url="https://www.trailfinder.info/terms"),
    "The Outbound": dict(url="https://theoutbound.com/", terms_url="https://theoutbound.com/terms"),
    "komoot": dict(url="https://www.komoot.com/", terms_url="https://www.komoot.com/terms-of-service"),
    "freearenas.com": dict(url="https://freearenas.com/"),
    "Caltech Adventure Hikes guide": dict(by="Caltech Library"),
    "W&L Outing Club": dict(by="Washington and Lee University"),
    "Richmond Land Trust": dict(by="the gorge preserve's owner, named with Apple Maps"),
    "NPS Chattahoochee River NRA map": dict(url="https://www.nps.gov/chat/", by="National Park Service",
                                            terms=NPS_PUBLIC),
    "Blue Ridge Parkway": dict(url="https://www.nps.gov/blri/", by="National Park Service",
                               terms=NPS_PUBLIC),
    "USFS Cherokee NF": dict(url="https://www.fs.usda.gov/cherokee", by="USDA Forest Service", terms=GOV_NO_TERMS),
    "Google Maps": dict(url="https://www.google.com/maps", terms="Single places looked up by hand; each such point "
                        "names Google Maps in its popup."),
    "Apple Maps": dict(url="https://maps.apple.com/", terms="Single places looked up by hand; each such point names "
                       "Apple Maps in its popup."),
}

# Web addresses in scripts/ that are no data source: links in popups and credits, the site itself, placeholders
LINKS = {
    # stocking reports that refuse automated reading or don't answer: stock_collect.py logs each try, reads none
    "www.azgfd.com": "AZGFD's stocking schedule (a Cloudflare challenge: logged, not read)",
    "www.maine.gov/ifw": "MDIFW's stocking report PDFs (refused to scripts: logged, not read)",
    "fw.ky.gov": "KDFWR's dated trout pages (403 to scripts: logged, not read)",
    "ohiodnr.gov": "ODNR's trout stocking pages (no answer from here: retried and logged)",
    "data.ohio.gov": "Ohio's fish stocking records (no answer from here: retried and logged)",
    "alexanderswann.github.io": "the site itself", "github.com": "the site's repository (publish_site.sh)",
    "511.vdot.virginia.gov": "Virginia 511's page, on a closure's card", "511ga.org": "Georgia 511's page, on a closure's card", "drivenc.gov": "DriveNC, on a closure's card",
    "smartway.tn.gov": "TDOT SmartWay, on a closure's card", "newengland511.org": "New England 511, on a closure's card",
    "www.fhwa.dot.gov": "the National Bridge Inventory's page, on a closure's card",
    "trails.lacounty.gov": "LA County Parks' map of the fire closures, on their card", "www.usgs.gov/programs/gap-analysis-project": "PAD-US's page, on the cards of closed land",
    "www.worldwaterfalldatabase.com/waterfall": "a fall's own page at the World Waterfall Database (GUIDES)", "schemas.openxmlformats.org": "XML namespaces of .xlsx files",
    "irmaservices.nps.gov": "the National Park Service's catalog of reports (IRMA), asked for a report's files", "cn.dataone.org": "DataONE's catalog of data sets, asked for a data set's files",
    "[*][*].pdf": "a PDF whose address a list gives (troutdata.py)", "[*]/[*]": "a data portal whose address the inventory's row gives (stored.py)",
    "www.google.com": "Google Maps links in popups", "maps.apple.com": "Apple Maps directions links (map_shell.js)",
    "*.wikipedia.org": "Wikipedia links in falls popups",
    "creativecommons.org": "licence links in the credits", "www.w3.org": "XML namespaces", "www.topografix.com": "the GPX namespace",
    "example.invalid": "a placeholder (06_map.py)", "127.0.0.1": "a closed port for offline tests (netfetch.py)",
}


# ---- the check ----
_URL = re.compile(r"""(?:https?|ftp)://[^\s"'`<>()\\]+""")


def _addr(url):
    """'host/path' of a URL as written in the code: no scheme or port, lower case (addresses() has made each {template}
    a *)."""
    host, _, path = url.split("://", 1)[1].partition("/")
    return (host.split(":")[0] + "/" + path).rstrip("/").lower()


def _covers(pattern, addr):
    p = pattern.lower().rstrip("/")
    return fnmatch.fnmatchcase(addr, p) or fnmatch.fnmatchcase(addr, p + "/*")


def addresses(folder=HERE):
    """[(address, file, line)] for every web address written in the scripts and page files of `folder` (not this
    file, which names them all)."""
    out = []
    for p in sorted(glob.glob(os.path.join(folder, "*"))):
        if not p.endswith((".py", ".js", ".html", ".sh", ".css")) or os.path.basename(p) == "credits.py":
            continue
        with open(p, encoding="utf-8", errors="replace") as f:
            for i, line in enumerate(f, 1):
                line = re.sub(r"\$?\{[^{}]*\}", "*", line)        # {z}, ${key}, an f-string's {wp.group(1)}
                out += [(_addr(m.group(0)), os.path.basename(p), i) for m in _URL.finditer(line)]
    return out


def unlisted(folder=HERE):
    """[(address, 'file:line')] of the web addresses no source and no LINKS entry covers, the first place each is
    written."""
    pats = [h for s in SOURCES for h in s["hosts"]] + list(LINKS)
    seen = {}
    for a, f, i in addresses(folder):
        if a not in seen and not any(_covers(p, a) for p in pats):
            seen[a] = f"{f}:{i}"
    return sorted(seen.items())


# ---- the page ----
def _visible():
    return [k for k, v in AREAS.items() if not v.get("hidden")]


def _bounds(k):
    """An area's outline bounds in lon/lat (area.json), or None."""
    b = worked_out(k).get("outline_ll")
    return tuple(b) if b else None


def _inside(k, lon, lat):
    """Whether each lon/lat lies in an area's outline bounds (all False for an area not worked out yet)."""
    import numpy as np
    b = _bounds(k)
    if b is None:
        return np.zeros(np.shape(lon), bool) if np.ndim(lon) else False
    return (lon >= b[0]) & (lon <= b[2]) & (lat >= b[1]) & (lat <= b[3])


_CTY = None


def _geoids(names):
    """5-digit GEOIDs of counties named "Name County, ST" (Connecticut: "... Planning Region, CT"), as TIGER/Line 2024
    names them (derive.COUNTIES_ZIP); a "*, ST" row: every county of the state."""
    global _CTY
    if _CTY is None:
        import geopandas as gpd, derive
        c = gpd.read_file(f"zip://{derive._download(derive.COUNTIES_ZIP, derive.COUNTIES_URL)}",
                          columns=["GEOID", "NAMELSAD", "STATEFP"], ignore_geometry=True)
        st = gpd.read_file(f"zip://{derive._download(derive.STATES_ZIP, derive.STATES_URL)}",
                           columns=["STATEFP", "STUSPS"], ignore_geometry=True)
        _CTY = c.merge(st, on="STATEFP")
    out = set()
    for nm in (x.strip() for x in names.split(";") if x.strip()):
        name, _, st = nm.rpartition(",")
        st, name = st.strip(), name.strip()
        hit = _CTY[(_CTY.STUSPS == st) & ((name == "*") | (_CTY.NAMELSAD.str.lower() == name.lower()))]
        out |= set(hit.GEOID)
    return out


def _acc_labels(k):
    """The access-point sources a map's built access layer names (02e_access.py's parking_trailheads.gpkg `source`)."""
    p = f"{RAW}/{k}/_shared/parking_trailheads.gpkg"
    if not os.path.exists(p):
        return set()
    import geopandas as gpd
    src = gpd.read_file(p, columns=["source"], ignore_geometry=True).source.dropna()
    return set(x.strip() for v in src for x in str(v).split(","))


def _lake_records():
    import lakedata
    return [d for t_ in (lakedata.DEPTHS, lakedata.SURVEYS) for d in (sum(t_.values(), []) if isinstance(t_, dict) else t_)]


def areas_of(s):
    """The visible areas a source covers, in config.py's order. Never a list of maps typed in (2026-12-03): each form
    is worked out from the maps' outlines and what their builds read (module docstring)."""
    want = ["all"] if s["maps"] == "all" else ([s["maps"]] if isinstance(s["maps"], str) else list(s["maps"]))
    keys = []
    for w in want:
        kind, _, arg = w.partition(":")
        if w == "all":
            keys += list(AREAS)
        elif kind == "src":
            keys += [k for k in AREAS if arg in worked_out(k).get("sources", ())]
        elif kind == "st":
            keys += [k for k in AREAS if set(arg.split(",")) & set(worked_out(k).get("states", ()))]
        elif kind == "bath":
            keys += [k for k in AREAS if arg in worked_out(k).get("bathymetry", ())]
        elif kind == "acc":
            keys += [k for k in AREAS if arg in _acc_labels(k)]
        elif kind == "pts":
            files = glob.glob(f"{RAW}/{arg}")
            pts = pd.concat([pd.read_csv(p_, usecols=["lat", "lon"]) for p_ in files]) if files else None
            keys += [k for k in AREAS if pts is not None and bool(np.any(_inside(k, pts.lon.values, pts.lat.values)))]
        elif kind == "lakedata":
            import lakedepth
            with open(lakedepth.TABLE, newline="", encoding="utf-8") as f:
                at = [(float(d["lon"]), float(d["lat"])) for d in csv.DictReader(f)]
            at += [d["at"] for d in _lake_records() if d.get("crs", 4326) == 4326]
            keys += [k for k in AREAS if any(_inside(k, x, y) for x, y in at)]
        elif kind == "cty":
            want_c = _geoids(arg)
            keys += [k for k in AREAS if want_c & set(worked_out(k).get("counties", ()))]
        elif kind == "out":
            keys += [arg] if arg in AREAS else []      # the map's built output read the source (parcels_data.js)
        elif kind == "tbl":
            keys += [k for k in AREAS if set(arg.split(";")) & _acc_labels(k)]
        elif kind == "hu4":     # a map whose box reaches into one of those HUC4 basins (area.json's ranges)
            keys += [k for k in AREAS if set(arg.split(",")) & {h for r in worked_out(k).get("ranges", {}).values()
                                                                  for h in r.get("hu4", ())}]
        elif kind == "box":     # a map whose outline meets the reader's own extent (troutdata.py's *_EXTENT)
            w_, s_, e_, n_ = map(float, arg.split(","))
            keys += [k for k in AREAS if (b := _bounds(k)) and not (b[2] < w_ or b[0] > e_ or b[3] < s_ or b[1] > n_)]
        elif kind == "cfg":
            keys += [k for k, v in AREAS.items() if v.get(arg)]
        else:
            raise ValueError(f"credits.py: {s['key']}: maps {w!r} is not a derived form (no map names, 2026-12-03)")
    vis = _visible()
    return [k for k in AREAS if k in keys and k in vis]


def guides(visible_only=True):
    """[(name, points)] of the curated lists' sources, most points first: the rows whose point lies on a map shown (or
    on any map), by location (no row names its map since 2026-12-03)."""
    rows = []
    keys = _visible() if visible_only else list(AREAS)
    for p in sorted(glob.glob(f"{ROOT}/data/known_falls_curated*.csv")):
        t = pd.read_csv(p, dtype=str, keep_default_na=False)
        lon, lat = pd.to_numeric(t.lon, errors="coerce"), pd.to_numeric(t.lat, errors="coerce")
        on = pd.Series(False, index=t.index)
        for k in keys:
            on |= pd.Series(_inside(k, lon.values, lat.values), index=t.index).fillna(False)
        rows.append(t[on])
    if not rows:
        return []
    src = pd.concat(rows).source.replace("", None).dropna().str.split(" · ").explode().str.strip()
    return list(src[src != ""].value_counts().items())


def _accessed(s):
    paths = [p for g in s["accessed"] for p in glob.glob(f"{RAW}/{g}")]
    return dt.date.fromtimestamp(max(os.path.getmtime(p) for p in paths)) if paths else None


def _text(t):
    """Escaped text with its web addresses as links."""
    out, last = [], 0
    for m in re.finditer(r"https?://[^\s<>\"]+[^\s<>\".,;:)]", t or ""):
        out += [html.escape(t[last:m.start()]), f'<a href="{html.escape(m.group(0))}">{html.escape(m.group(0))}</a>']
        last = m.end()
    return "".join(out) + html.escape((t or "")[last:])


def _day(d):
    return f"{d:%b} {d.day}, {d.year}"


def _maps(keys):
    if keys == _visible():
        return "All maps"
    return " · ".join(f'<a href="{k}/stream_map.html">{html.escape(AREAS[k]["label"])}</a>' for k in keys)


def _short_maps(keys):
    if keys == _visible():
        return "All maps"
    return " · ".join(AREAS[k]["label"] for k in keys) if len(keys) <= 2 else f"{len(keys)} maps"


def _entry(key, name, sub, rows):
    """One source: its name, publisher and maps always shown; the rest on a tap (a <details>)."""
    dl = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows)
    return (f'<details class="src" id="{key}"><summary><span class="nm">{html.escape(name)}</span>'
            f'<span class="sm">{html.escape(sub)}</span></summary><dl>{dl}</dl></details>')


def _card(s, keys):
    host = re.sub(r"^https?://(www\.)?", "", s["url"]).split("/")[0]
    rows = ([("Web", f'<a href="{html.escape(s["url"])}">{html.escape(host)}</a>')] if s["url"] else []) + [
        ("What it is", _text(s["what"])), ("On the maps", _text(s["use"]))]     # (no single address: each its own)
    if s["group"] != "software":
        rows.append(("Maps", _maps(keys)))
    terms = _text(s["terms"]) + (f' <a href="{html.escape(s["terms_url"])}">Terms</a>' if s["terms_url"] else "")
    rows.append(("Licence", terms))
    credit = s["credit"]
    when = _accessed(s)
    if credit or when:
        rows.append(("Credit", _text(credit or "") + (f" (downloaded {_day(when)})" if when else "")))
    if s["note"]:
        rows.append(("Note", _text(s["note"])))
    if s["odbl"]:
        rows.append(("Note", 'What the maps make from it is offered under the ODbL too: '
                             '<a href="#odbl">Data shared under the ODbL</a>.'))
    if s["bysa"]:
        rows.append(("Note", 'What the maps make from it is offered under CC BY-SA 4.0 too: '
                             '<a href="#ccbysa">Data shared under CC BY-SA 4.0</a>.'))
    sub = s["by"] if s["group"] == "software" else f'{s["by"]} · {_short_maps(keys)}'
    return _entry(s["key"], s["name"], sub, rows)


def _guides_card(found):
    items = []
    for name, n in found:
        g = GUIDES.get(name)
        if g is None:
            items.append(f"<li>{html.escape(name)}: {n} point{'s' * (n != 1)}</li>")
            continue
        if g.get("card"):
            continue
        by = f" ({html.escape(g['by'])})" if g.get("by") else ""
        terms = " ".join(t for t in (_text(g.get("terms", "")), f'<a href="{html.escape(g["terms_url"])}">Its terms</a>'
                                     if g.get("terms_url") else "") if t)
        label = (f'<a href="{html.escape(g["url"])}">{html.escape(name)}</a>' if g.get("url") else html.escape(name))
        items.append(f'<li>{label}{by}: {n} point{"s" * (n != 1)}.{" " + terms if terms else ""}</li>')
    if not items:
        return ""
    return (f'<details class="src" id="guides"><summary><span class="nm">Waterfall and swimming-hole guides</span>'
            f'<span class="sm">{len(items)} guidebooks, inventories and guide sites, each credited and linked in its '
            f'points\' popups</span></summary><ul class="guides">{"".join(items)}</ul></details>')


CSS = """
:root { color-scheme: light dark; --bg: #f5f4f1; --card: #fff; --ink: #1d1d1f; --muted: #5d5c58; --line: #e2e0db;
        --accent: #0b5cad; }
@media (prefers-color-scheme: dark) { :root { --bg: #121211; --card: #1c1c1b; --ink: #f0efec; --muted: #aaa9a3;
        --line: #2f2f2c; --accent: #79b0ff; } }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 15px/1.45 -apple-system, system-ui, sans-serif; }
main { max-width: 760px; margin: 0 auto; padding: 12px 14px 40px; }
a { color: var(--accent); }
.top { display: flex; justify-content: space-between; align-items: center; font-size: 14px; }
#all { font: inherit; font-size: 13px; color: var(--accent); background: var(--card); border: 1px solid var(--line);
       border-radius: 999px; padding: 3px 10px; }
h1 { font-size: 22px; line-height: 1.2; margin: 10px 0 6px; }
.lede { color: var(--muted); margin: 0 0 10px; }
nav { display: flex; flex-wrap: wrap; gap: 6px; margin: 10px 0 2px; }
nav a { background: var(--card); border: 1px solid var(--line); border-radius: 999px; padding: 4px 10px;
        font-size: 13px; text-decoration: none; color: var(--ink); }
h2 { font-size: 18px; margin: 24px 0 2px; scroll-margin-top: 8px; }
.gi { color: var(--muted); font-size: 14px; margin: 0 0 6px; }
.src { background: var(--card); border: 1px solid var(--line); border-radius: 12px; margin: 6px 0; scroll-margin-top: 8px; }
.src summary { list-style: none; cursor: pointer; padding: 9px 30px 9px 12px; position: relative; }
.src summary::-webkit-details-marker { display: none; }
.src summary::after { content: "›"; position: absolute; right: 12px; top: 8px; font-size: 20px; color: var(--muted);
                      transition: transform .15s; }
.src[open] summary::after { transform: rotate(90deg); }
.nm { display: block; font-weight: 600; line-height: 1.3; }
.sm { display: block; color: var(--muted); font-size: 13px; margin-top: 1px; }
.src dl, .src .guides { margin: 0; padding: 0 12px 10px; }
dl { display: grid; grid-template-columns: 6.6em 1fr; gap: 4px 10px; font-size: 14px; }
dt { color: var(--muted); font-size: 12.5px; padding-top: 1px; }
dd { margin: 0; overflow-wrap: anywhere; }
@media (max-width: 480px) {      /* a phone: each row one paragraph, its label leading */
  dl { display: block; } dt { display: inline; font-size: 13px; } dt::after { content: ": "; }
  dd { display: inline; } dd::after { content: ""; display: block; margin-bottom: 5px; } }
.guides { padding-left: 30px !important; font-size: 14px; }
.guides li { margin: 4px 0; overflow-wrap: anywhere; }
.also { color: var(--muted); font-size: 13.5px; margin: 6px 0 0; }
.notice { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 10px 12px;
          font-size: 14px; margin: 6px 0; overflow-wrap: anywhere; }
footer { color: var(--muted); font-size: 13px; margin-top: 28px; }
"""

# "Open all" / "Close all", and a link to an entry (#osm, the "also used here" links) opens it
JS = """
const ds = [...document.querySelectorAll("details.src")], all = document.getElementById("all");
all.onclick = () => { const o = ds.some(d => !d.open); ds.forEach(d => d.open = o); all.textContent = o ? "Close all" : "Open all"; };
const go = () => { const t = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (t && t.tagName === "DETAILS") { t.open = true; t.scrollIntoView(); } };
addEventListener("hashchange", go); go();
"""


def _odbl():
    """The page's ODbL notice (the user's "Add the ODbL notice", 2026-11-25): the data the maps make from a source under
    the ODbL (OpenStreetMap; LA's flows from TNC's database) are offered under the ODbL too, as its share-alike asks. They
    are in the files each map loads, the vector tiles beside the map (tiles.py: map.pmtiles, and detail.pmtiles for what
    the popups say; the page named map3d_data.js until 2026-12-25, a link that had led nowhere since the site keeps that
    file packed, 2026-11-25, and which the site no longer has). "" when no map shown uses such a source."""
    used = {s["key"]: s for s in SOURCES if s["odbl"] and areas_of(s)}
    if not used:
        return ""
    made = []
    if "osm" in used:
        made.append("the trails, roads and parking on these maps, and the other features they take from OpenStreetMap "
                    "(the long trails, gated roads, some lakes, falls, swimming holes and creek names), are made from "
                    "OpenStreetMap")
    if "tnc_flows" in used:
        maps = " and ".join(AREAS[k]["label"] for k in areas_of(used["tnc_flows"]))
        made.append(f"the summer flow figures on the {html.escape(maps)} map are made from The Nature Conservancy's "
                    "California Natural Flows Database")
    for k, s in used.items():
        if k not in ("osm", "tnc_flows"):
            made.append(f"the data the maps make from {html.escape(s['name'])} ({html.escape(s['by'])})")
    first = _visible()[0]
    text = "; ".join(made)
    return ('<h2 id="odbl">Data shared under the ODbL</h2><p class="notice">' + text[0].upper() + text[1:]
            + f'. Those sources are under the <a href="{ODBL}">Open Database License (ODbL) 1.0</a>, so these maps offer '
            "the data they made from them under the ODbL too: free to copy, share and adapt under that licence, with "
            "credit to their sources. The data are in the files each map loads, its vector tiles in the map's folder: "
            "map.pmtiles, and detail.pmtiles for what the popups say (for "
            f'example <a href="{first}/map.pmtiles">{first}/map.pmtiles</a>).</p>')


def _ccbysa():
    """The page's CC BY-SA notice (the user's "Keep, add the CC BY-SA notice", 2026-11-26), like _odbl(): what the maps
    make from a source under CC BY-SA 4.0 (Vermont Fish & Wildlife's fishing access areas: the "Fishing access & boat
    ramps" layer's Vermont points, unless accesspoints.LEFT_OUT holds "vtfw", and the access lines in Vermont lake
    popups) is offered under CC BY-SA 4.0 too, as its share-alike asks. The access points are in map.pmtiles, the lake
    popups in detail.pmtiles (tiles.py). "" when no map shown uses such a source."""
    used = {s["key"]: s for s in SOURCES if s["bysa"] and areas_of(s)}
    if not used:
        return ""
    made, files = [], {}
    for k, s in used.items():
        if k == "vt_anr":
            what = (["the Vermont points of the \"Fishing access & boat ramps\" layer"] if "vtfw" not in _ACC_OUT else [])
            what.append("the \"Fishing access area\" lines in the popups of Vermont lakes")
            made.append(" and ".join(what) + " are made from Vermont Fish & Wildlife's fishing access areas (Vermont "
                        "Agency of Natural Resources)")
            if "vtfw" not in _ACC_OUT:
                files["map.pmtiles"] = "the access points"
            files["detail.pmtiles"] = "the lake popups"
        else:
            made.append(f"the data the maps make from {s['name']} ({s['by']})")
            files.setdefault("map.pmtiles", "the map's layers")
    first = areas_of(next(iter(used.values())))[0]
    text = html.escape("; ".join(made))
    where = "; ".join(f"{html.escape(v)} in {html.escape(f)}" for f, v in files.items())
    eg = next(iter(files)).split(" ")[0]
    return ('<h2 id="ccbysa">Data shared under CC BY-SA 4.0</h2><p class="notice">' + text[0].upper() + text[1:]
            + f'. That source is under the <a href="{CC_BY_SA}">Creative Commons Attribution-ShareAlike 4.0 licence '
            "(CC BY-SA 4.0)</a>, so these maps offer what they made from it under CC BY-SA 4.0 too: free to copy, share "
            "and adapt, with credit to the source (its card on this page gives the credit line), as long as what you make from it is shared "
            f"under the same licence. The data are in the files each map loads, in the map's folder ({where}; for "
            f'example <a href="{first}/{eg}">{first}/{eg}</a>).</p>')


def _hazards():
    """What the maps warn of, and what they don't, for the page's head. The maps with a debris-flow warning now: by their own tables
    (11_context.py's debris_flow), as the Geological Survey assesses only some burns and a warning ends a few years after its fire."""
    has = []
    for k in _visible():
        p = f"{ROOT}/output/{k}/stream_reaches_ranked.csv"
        if os.path.exists(p) and "debris_flow" in pd.read_csv(p, nrows=0).columns:
            if pd.read_csv(p, usecols=["debris_flow"], low_memory=False).debris_flow.notna().any():
                has.append(k)
    now = f" (now on {_maps(has)})" if has else ""
    return ("The cards warn of closed roads and land, recent fires, dams whose releases can raise the water, and debris flows below the "
            f"recent burns the U.S. Geological Survey has assessed{now}. No map checks landslides, rockfall, floods or avalanches: "
            "a card with no warning doesn't mean there is no danger.")


def page():
    groups, toc = [], []
    for g, title, intro in GROUPS:
        body = [_card(s, k) for s, k in ((s, areas_of(s)) for s in SOURCES if s["group"] == g) if k]
        if g == "falls":
            body.append(_guides_card(guides()))
        also = [s for s in SOURCES if g in s["also"] and areas_of(s)]
        if also:
            body.append('<p class="also">Also used here: ' + ", ".join(
                f'<a href="#{s["key"]}">{html.escape(s["name"])}</a>' for s in also) + "</p>")
        if not any(body):
            continue
        toc.append(f'<a href="#{g}">{html.escape(title)}</a>')
        groups.append(f'<h2 id="{g}">{html.escape(title)}</h2><p class="gi">{html.escape(intro)}</p>' + "".join(body))
    odbl = _odbl()
    if odbl:
        toc.append('<a href="#odbl">Data shared under the ODbL</a>')
        groups.append(odbl)
    bysa = _ccbysa()
    if bysa:
        toc.append('<a href="#ccbysa">Data shared under CC BY-SA 4.0</a>')
        groups.append(bysa)
    n = len(_visible())
    n = "one two three four five six seven eight nine ten eleven twelve".split()[n - 1] if 0 < n <= 12 else n
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Stream maps: where the data comes from</title>
<meta name="description" content="Every source the stream maps use: what it is, what the maps use it for, who publishes it, its licence and the credit it asks for.">
<style>{CSS}</style></head>
<body><main>
<div class="top"><a href="index.html">← All maps</a><button id="all" type="button">Open all</button></div>
<h1>Where the data comes from</h1>
<p class="lede">The {n} stream maps are built from public data, a few agencies' own layers and some guidebooks. Here is
every source, grouped by what you see on the map. Tap a source for what it is, what the maps use it for, who publishes
it, its licence or terms, the credit it asks for and the maps it covers. Each map's credits line links here.</p>
<p class="lede" id="hazards"><b>Hazards.</b> {_hazards()}</p>
<nav>{"".join(toc)}</nav>
{"".join(groups)}
<footer>Updated {_day(dt.date.today())}. Licences and terms as each publisher's own pages stated them on
{_day(TERMS_READ)}; where they state none, the entry says so.</footer>
</main><script>{JS}</script></body></html>
"""


def write(path):
    """Writes the page; prints what it holds and a NOTE for any download address or guide with no entry."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(page())
    shown = [s for s in SOURCES if areas_of(s)]
    print(f"{path}: {len(shown)} of {len(SOURCES)} sources on {len(_visible())} maps "
          f"({len(SOURCES) - len(shown)} only on hidden or archived maps)")
    for a, where in unlisted():
        print(f"NOTE: no credits entry (credits.py) for {a} ({where})")
    for name, n in guides(visible_only=False):
        if name not in GUIDES:
            print(f"NOTE: the waterfall guide {name!r} ({n} points) has no entry in credits.py's GUIDES")
