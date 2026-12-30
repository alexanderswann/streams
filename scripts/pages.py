"""The two map pages of an area, stream_map_3d.html and stream_map.html (the 3D page, flat), from the page code in
scripts/ and nothing of the map's data but its name (config.AREA_TITLE) and whether it has a cell coverage layer (coverage_data.js
beside the pages).
06p_pages.py writes them, after 06_map.py has made the map's data and tiles (the user, 2026-12-02: split the map step so
a page-only change goes live in minutes, not after the hour 06_map takes): 06_map.py wrote them at its end until then,
and these are the same bytes. PAGE_FILES are the scripts/ files the pages are made of (tools/test_site/plan.py: a
change to these alone needs 06p_pages, not 06_map)."""
import html, os, re
import troutcal      # map_calendar.js at the end of both pages (troutcal.add_to_pages)
import weblib        # the pages' libraries from the site's lib/, and the web app's tags (weblib.head, weblib.localize)

HERE = os.path.dirname(os.path.abspath(__file__))
HEAD_JS = ["map_filter.js", "map_specs.js", "map_gauges.js"]          # in <head>: the filters, specs, live gauges
BODY_JS = ["map_score.js", "layer_order.js", "map_routes.js", "map_places.js", "map_trails.js", "map_land.js", "map_tools.js",
           "map_search.js",                                            # the map search (names.js: tiles.py)
           "map_shell.js"]                                             # the layout, phone first (the user's option A)
PAGE_FILES = ["map3d.html"] + HEAD_JS + BODY_JS + ["map_calendar.js", "map_coverage.js"]


def _page_file(f):
    return score_js() if f == "map_score.js" else open(os.path.join(HERE, f)).read()


def score_js(rivers=None):
    """map_score.js as the pages carry it: without the lines between "// <rivers" and "// rivers>" while scoring.RIVER_SCORE is "off"."""
    if rivers is None:
        import scoring
        rivers = scoring.RIVER_SCORE != "off"
    t = open(os.path.join(HERE, "map_score.js")).read()
    return t if rivers else re.sub(r"(?ms)^ *// <rivers\n.*?^ *// rivers>\n", "", t)


def write(map_out, title):
    """stream_map_3d.html and stream_map.html into map_out, titled title ("Smokies streams"). Returns their paths."""
    page3d = _page_file("map3d.html")
    # the map's name in the page itself: every map read "LA mountain streams · 3D" until its data had loaded, and so did
    # a link's preview, a search result and a bookmark made before then (2026-12-25)
    named = html.escape(title) + " · 3D"
    assert page3d.count("<!--area--> · 3D") == 2, "map3d.html must hold <!--area--> · 3D twice: its title and its heading"
    page3d = page3d.replace("<!--area--> · 3D", named)
    assert page3d.count("</head>") == 1, "map3d.html must have one </head>"
    page3d = page3d.replace("</head>", "<script>" + _page_file("map_filter.js") + "</script>\n<script>"   # the stream filters,
                            + _page_file("map_specs.js") + "</script>\n</head>")          # the specs and similar streams
    page3d = page3d.replace("</head>", "<script>" + _page_file("map_gauges.js") + "</script>\n</head>")   # live gauges
    tag3d = f'<script src="../{weblib.LOADER}"></script>'
    assert page3d.count(tag3d) == 1, "map3d.html must load lib/streams/load.js once"
    assert page3d.count('StreamsLoad(["map3d_core.js"]') == 1, "map3d.html must run map3d_core.js (tiles.py)"
    assert page3d.count("<!--webapp-->") == 1, "map3d.html must hold <!--webapp--> once (weblib.head goes there)"
    page3d = weblib.localize(page3d.replace("<!--webapp-->", weblib.head("../")), "../")
    p3, p2 = f"{map_out}/stream_map_3d.html", f"{map_out}/stream_map.html"
    with open(p3, "w") as f:
        f.write(page3d.replace(tag3d, tag3d + "".join("\n<script>" + _page_file(j) + "</script>" for j in BODY_JS)))
    # the trout calendar on both pages, after map_score.js (troutcal.py, map_calendar.js): on the 3D page here, which
    # the 2D page is made from below
    if os.path.exists(p2):
        os.remove(p2)
    troutcal.add_to_pages(map_out)
    # the cell coverage layer on the 3D page, before its own script reads it (map3d.html: cellMaplibre, cellSpot,
    # cellNote), where 11e_coverage.py made one (06_map.py's LBL.cell: coverage_data.js beside the pages)
    if os.path.exists(f"{map_out}/coverage_data.js"):
        js = _page_file("map_coverage.js")
        assert "</script" not in js.lower(), "map_coverage.js must not close its <script>"
        with open(p3) as f:
            h = f.read()
        with open(p3, "w") as f:
            f.write(h.replace(tag3d, tag3d + "\n<script>" + js + "</script>", 1))
    # the 2D map: the 3D page as it now stands (its calendar and cell coverage in), flat (map3d.html: window.MAP_FLAT)
    with open(p3) as f:
        h = f.read()
    assert h.count(tag3d) == 1
    with open(p2, "w") as f:
        f.write(h.replace(f">{named}<", f">{html.escape(title)} · 2D<").replace(tag3d, "<script>window.MAP_FLAT = 1;</script>\n" + tag3d, 1))
    return p3, p2
