#!/usr/bin/env python3
"""The rows of data/fish_surveys_documents.csv (scripts/fishdocs.py) that come out of saved files, written again from those files:

  fish_documents.py --src FOLDER SOURCE_ID [SOURCE_ID ...] [--out CSV]
  fish_documents.py --placed FILE [FILE ...] [--out CSV]

FOLDER holds one folder a source, its name starting with the source's id, with the source's own files inside. The rows of
the sources named are replaced in the table; every other row stays as it is (other rows are typed in from documents by
hand and reviewed). Nothing in the files is run; people's names in them (crews, editors) are not read. A site gets a
place only where its own description fixes it, with the reason in how_placed; the others keep the document's words in
landmarks.

--placed joins files of rows already taken out of documents and set on their creeks: the table's columns, and the
placing's own, which are not kept (our_sid, our_score, map: the piece of our map; sure: "likely" is said in how_placed). A document's authors go from its title.
The rows of the documents a file names are replaced, so a file joined again after a correction leaves nothing old behind. A
document is known by its own id (fishdocs.document_ids: one link, one id; a source_id that covers several is split, and a table
where one still does is refused), so no other document's rows go. Files that share a source are named together, and a survey
two of them hold stays once (one_set). The rows before and after are printed, document by document where some went.
"""
import argparse
import collections
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "scripts")]
import accessdb


def _file(src, sid, pattern):
    got = sorted(glob.glob(f"{glob.escape(src)}/{sid}*/**/{pattern}", recursive=True))
    if not got:
        raise SystemExit(f"{sid}: no {pattern} under {src}/{sid}*")
    return got[0]


# ---- CDFW's Red Bluff office: electrofishing in Mill, Deer and Antelope Creeks, 1994-2002 (the state's open data, CC BY 4.0).
# Its protocol names the sites: "Deer Creek: Ponderosa Way, A-Line or Red Bridge; Mill Creek: Black Rock, Hole-in-the-Ground"
RED_BLUFF = {
    "Deer Creek A-Line (Brg., Trl. Hd.)": ("Deer Creek", 40.1639, -121.5966, "the A Line's bridge: the one road bridge over Deer Creek "
                                           "between Ponderosa Way and Highway 32 (USFS road 27N08, OpenStreetMap)"),
    "Deer Creek Ponderosa Way (G. Pl.)": ("Deer Creek", 40.0704, -121.7043, "Ponderosa Way's crossing: Deer Creek (USGS NHD) between the "
                                          "trailheads on its north and south sides"),
    "Deer Creek Hwy-32 Bridge": ("Deer Creek", 40.1728, -121.5561, "Highway 32's Red Bridge over Deer Creek, the protocol's third site "
                                 "(OpenStreetMap)"),
    "Deer Creek at Upper Falls Pool": ("Deer Creek", 40.2024, -121.5132, "the pool below upper Deer Creek Falls (OpenStreetMap)"),
    "Deer Creek-Beaver Creek confluence": ("Deer Creek", 40.0811, -121.6912, "where Beaver Creek joins Deer Creek (USGS NHD)"),
    "Mill Creek Black Rock": ("Mill Creek", 40.1836, -121.7111, "Mill Creek at Black Rock, where Ponderosa Way crosses it (USGS GNIS, NHD)"),
    "Mill Creek Hole in Ground": ("Mill Creek", 40.3096, -121.56, "Mill Creek at Hole in the Ground Campground (USGS GNIS, NHD)"),
    "Antelope Creek (up) Paynes Place": ("Antelope Creek", 40.2334, -121.8778, "Antelope Creek at Payne Place (USGS GNIS, NHD)"),
    # their own words don't fix these
    "Antelope Creek (low) Facht Place": ("Antelope Creek", None, None, ""),
    "Deer Creek A-Line/HWY 32 BR.": ("Deer Creek", None, None, ""), "Deer Creek at Vina Dam": ("Deer Creek", None, None, ""),
    "Deer Creek at canyon mouth": ("Deer Creek", None, None, ""), "Mill Creek at Ward Dam": ("Mill Creek", None, None, ""),
    "Beegum Creek Hwy-36 Bridge": ("Beegum Creek", None, None, ""), "Clear Creek - Need Camp": ("Clear Creek", None, None, "")}
RED_BLUFF_SAME = {"Deer Creek at Beaver Creek": "Deer Creek-Beaver Creek confluence", "Beaver Creek Confluence": "Deer Creek-Beaver Creek confluence",
                  "BEEGUM CREEK 36HWY BRIDGE": "Beegum Creek Hwy-36 Bridge", "Beegum Creek Bridge": "Beegum Creek Hwy-36 Bridge"}
RED_BLUFF_FISH = {"RAITRO": "rainbow trout", "BRWTRO": "brown trout", "BROTRO": "brook trout", "CHISAL": "Chinook salmon",
                  "SCUSPP": "sculpin species", "LAMSPP": "lamprey species", "CALROA": "California roach", "SACSUC": "Sacramento sucker",
                  "SACSUK": "Sacramento sucker", "SPEDAC": "speckled dace", "RIFSCU": "riffle sculpin", "SACPIK": "Sacramento pikeminnow",
                  "HARDHE": "hardhead", "PACLAM": "Pacific lamprey", "GRESUN": "green sunfish", "PRISCU": "prickly sculpin",
                  "SMABAS": "smallmouth bass"}
def red_bluff(src, sid):
    db = accessdb.AccessDB(_file(src, sid, "ELECTROFISHING Data Final.mdb"))
    n = collections.Counter()
    for r in db.table("FISH INFORMATION"):
        site = (r["Location"] or "").strip()
        code = (r["Species"] or "").split()[0]         # (one cell holds its code four times)
        n[RED_BLUFF_SAME.get(site, site), r["Date"].year, RED_BLUFF_FISH[code]] += r["Count"] or 1
    for (site, year, fish), k in sorted(n.items()):
        water, lat, lon, how = RED_BLUFF[site]
        yield dict(water=water, state="CA", county="" if water in ("Beegum Creek", "Clear Creek") else "Tehama", lat=lat, lon=lon,
                   landmarks=site, year=year, species=fish, count=int(round(k)), found="yes", method="electrofishing", surveyor="CDFW",
                   title="Historical electrofishing monitoring, Red Bluff fisheries: Antelope, Mill and Deer creeks",
                   link="https://data.ca.gov/dataset/historical-electrofishing-monitoring-red-bluff-fisheries-antelope-mill-and-deer-creeks",
                   page="ELECTROFISHING Data Final.mdb, FISH INFORMATION", how_placed=how)


# ---- Piru Creek between Pyramid Dam and Lake Piru, 2018: DWR and LADWP's study 4.1.3 for the dam's federal licence. Water
# samples for DNA at 60 stations "every 500 meters" down from the dam, and electrofishing at three sites. The stations'
# places are the study's distances laid on Piru Creek's own line (USGS NHD, dam at the National Inventory of Dams' place):
# its river miles (18.42 to Lake Piru) and the line's (18.75) differ by 2 %
PIRU = dict(water="Piru Creek", state="CA", year=2018, surveyor="California DWR and LADWP", title="Pyramid Reach Fish Populations "
            "study (South SWP Hydropower, FERC project 2426)", link="https://data.ca.gov/dataset/sswp-pyramid-reach-fish-populations")
PIRU_MILES = 18.42
def piru(src, sid):
    """The stations' results, from the laboratory's table ("Piru_Creek_eDNA_Repo", the text of its PDF saved beside it
    as .txt): a station has two filters, and its species was found if either has it (the study's own count: rainbow
    trout at 59 of 60)."""
    import re
    import geopandas as gpd
    import shapely
    from shapely.geometry import Point
    text = open(_file(src, sid, "Piru_Creek_eDNA_Repo*.txt")).read()
    hit = collections.defaultdict(lambda: [False] * 3)
    for m in re.finditer(r"^\s*\d+\s+PC_(\d+)(?:[AB]|_[12])\s+(\+|ND)\s+(\+|ND)\s+(\+|ND)\s*$", text, re.M):
        k = int(m.group(1))
        hit[k] = [a or b == "+" for a, b in zip(hit[k], m.groups()[1:])]
    if sorted(hit) != list(range(1, 61)):
        raise SystemExit(f"{sid}: stations {sorted(hit)} read, not 1 to 60")
    nhd = os.environ.get("NHD_1807") or os.path.join(HERE, "..", "data", "raw", "_national", "NHD_H_1807_HU4_GPKG.gpkg")
    g = gpd.read_file(nhd, layer="NHDFlowline", bbox=(-118.95, 34.40, -118.6, 34.75), columns=["gnis_name"]).to_crs(26911)
    line = shapely.line_merge(g[g.gnis_name.eq("Piru Creek")].geometry.union_all())
    pt = lambda lat, lon: gpd.GeoSeries([Point(lon, lat)], crs=4326).to_crs(26911).iloc[0]
    if line.project(pt(34.64, -118.76)) > line.project(pt(34.48, -118.75)):
        line = shapely.reverse(line)
    top = line.project(pt(34.6443, -118.7645))
    w = gpd.read_file(nhd, layer="NHDWaterbody", bbox=(-118.95, 34.40, -118.6, 34.75)).to_crs(26911)
    lake = shapely.get_coordinates(line.intersection(w[w.gnis_name.eq("Lake Piru")].geometry.union_all()))
    scale = (min(line.project(Point(p)) for p in lake) - top) / (PIRU_MILES * 1609.344)
    def at(metres):
        p = gpd.GeoSeries([line.interpolate(top + metres * scale)], crs=26911).to_crs(4326).iloc[0]
        return dict(lat=round(p.y, 5), lon=round(p.x, 5))
    for k, got in sorted(hit.items()):
        for name, yes in zip(("sucker species", "rainbow trout", "arroyo chub"), got):
            if yes or name == "rainbow trout":
                yield dict(PIRU, **at(500 * (k - 1)), county="", species=name, found="yes" if yes else "no",
                           landmarks=f"station PC_{k}, {(k - 1) * 0.3107:.1f} mi below Pyramid Dam", method="DNA", page="Genidaqs report, table 1",
                           how_placed="the station's distance below Pyramid Dam along Piru Creek (USGS NHD)")
    sites = (("about 1 mile below Pyramid Dam", at(1609), "one mile below Pyramid Dam along Piru Creek (USGS NHD)", "Los Angeles",
              (("rainbow trout", 78, 786), ("largemouth bass", 49, 498), ("prickly sculpin", 10, 96))),
             ("below Frenchman's Flat", dict(lat=34.61696, lon=-118.74525), "Piru Creek at Frenchmans Flat (USGS GNIS, NHD); the site was within a "
              "mile below it", "Los Angeles", (("rainbow trout", 47, 406), ("sucker species", 81, 646))),
             ("above Blue Point Campground; no fish caught or seen, 650 ft above and below it too", dict(lat=34.53022, lon=-118.75662),
              "Piru Creek at Blue Point Campground (USGS GNIS, NHD)", "Ventura", (("any fish", None, None),)))
    for where, place, how, county, fish in sites:
        for name, n, mile in fish:
            yield dict(PIRU, **place, county=county, landmarks=where, species=name, count=n, fish_per_mile=mile, found="yes" if n else "no",
                       method="electrofishing", page="field results and data summary, July 2019, table 3", how_placed=how)


# ---- the Yellowstone cutthroat assessment's database (StreamNet's copy): its dated estimates and genetic samples, each
# for one population (a set of stream lines), none for a point: the middle of the population's longest line, where the
# whole population is no longer than YCT_KM; else no place, the population's waters in landmarks
YCT_KM = 19.3          # 12 mi
YCT_HOW = {1: "3-pass removal", 2: "2-pass removal", 3: "relative abundance", 4: "mark-recapture", 5: "spawning trap count"}
def yct_estimates(src, sid):
    import gzip
    import json
    import re
    from shapely.geometry import shape
    db = accessdb.AccessDB(_file(src, sid, "Range-WideYCTDatabase.mdb"))
    pops = collections.defaultdict(list)
    for r in list(gzip.open(_file(src, sid, "*current_populations.geojsonl.gz"), "rt"))[1:]:     # the 2025 lines, by population
        r = json.loads(r)
        pops[r["properties"]["CURPOPID"]].append((r["properties"]["Shape__Length"], (r["properties"]["GNIS_NAME"] or "").strip(), shape(r["geometry"])))
    def row(pop, year, **kw):
        lines = pops[pop]
        km = sum(x[0] for x in lines) / 1000
        _, name, g = max(lines, key=lambda x: x[0])
        names = sorted({x[1] for x in lines if x[1]})
        mid = g.interpolate(0.5, normalized=True) if g.geom_type == "LineString" else max(g.geoms, key=lambda x: x.length).interpolate(0.5, normalized=True)
        place = dict(lat=round(mid.y, 5), lon=round(mid.x, 5), how_placed=f"the middle of its population's longest line ({km * 0.6214:.1f} mi of streams)") \
            if km <= YCT_KM else {}
        state = "MT" if g.representative_point().y > 45.001 else "WY" if mid.x > -111.05 else "ID"
        return dict(water=name or (names or ["unnamed stream"])[0], state=state, county="", year=year, species="Yellowstone cutthroat trout",
                    landmarks=f"population {pop}: " + (", ".join(names) or "no named stream"), surveyor="the states' fish agencies",
                    title="Range-wide Yellowstone cutthroat trout assessment database", link="https://app.streamnet.org/datastore_search_classic.cfm?id=804",
                    **place, **kw)
    best = {}
    for e in db.table("CurPop_PopEst"):
        y = re.search(r"/(\d{2}|\d{4})$", str(e["SampleDate"] or "").strip())
        n = re.match(r"([\d.,]+)\s*(/mile)?$", str(e["Number"] or "").strip())
        if e["CurPopID"] not in pops or not y or not n:
            continue
        year, k = int(y.group(1)) + (2000 if len(y.group(1)) == 2 else 0), float(n.group(1).replace(",", ""))
        best[e["CurPopID"], year, YCT_HOW.get(e["MethodID"], "")] = max((k, n.group(2)), best.get((e["CurPopID"], year, YCT_HOW.get(e["MethodID"], "")), (-1, None)))
    for (pop, year, how), (k, mile) in sorted(best.items()):
        yield row(pop, year, found="yes" if k else "no", method=how, page="table CurPop_PopEst",
                  **({"fish_per_mile": k} if mile else {"count": k} if k else {}))
    fish = collections.Counter()
    for e in db.table("CurPop_Genetics"):
        if e["CurPopID"] in pops and e["CollectionDate"]:
            fish[e["CurPopID"], e["CollectionDate"].year] += e["NoFishSampled"] or 0
    for (pop, year), k in sorted(fish.items()):
        if k:
            yield row(pop, year, found="yes", method="genetic sample", count=k, page="table CurPop_Genetics")


# ---- Lassen Volcanic National Park, June-July 2021 (NPS, public domain): the park's search for places a frog could be
# brought back to: at 50 sites a walk along the bank and a water sample, tested for rainbow, brook and brown trout (the
# frog's predators). The tables hold what was found; a kind of trout a site's sample has no row for was tested for and not
# found (the inventory's own count: trout "not detected" at 12 of its frog sites). "Salmonidae": trout seen, no kind told
LAVO_FISH = {"Oncorhynchus mykiss": "rainbow trout", "Salvelinus fontinalis": "brook trout", "Salmo trutta": "brown trout"}
def lassen(src, sid):
    import re
    import pandas as pd
    o = pd.read_csv(_file(src, sid, "*Occurrence.csv"), encoding="utf-8-sig", dtype=str)
    e = pd.read_csv(_file(src, sid, "*SurveyEvents.csv"), encoding="utf-8-sig", dtype=str)
    e = e[e.samplingProtocol.str.contains("eDNA")]
    o = o.assign(fish=[next((n for k, n in LAVO_FISH.items() if str(s).startswith(k)), "trout species" if s == "Salmonidae" else None)
                       for s in o.scientificName]).dropna(subset=["fish"])
    if e.eventID.duplicated().any() or not set(o.eventID) <= set(e.eventID):
        raise SystemExit(f"{sid}: its sites don't fit its finds")
    for r in e.itertuples():
        got, water = set(o.fish[o.eventID == r.eventID]), str(r.waterFeatureName)
        if not re.search("[a-z]{3}", water) or water in ("nan", "Unnamed"):          # (some hold the map's code for a stream, "46006")
            water = "unnamed " + ("pond" if "pond" in r.habitatDescription else "lake" if r.habitatDescription == "lake" else "stream")
        place = dict(water=re.sub(r"(?<=Lake) \d$", "", water), state="CA", county=r.county, lat=round(float(r.verbatimLatitude), 5),
                     lon=round(float(r.verbatimLongitude), 5), landmarks=f"site {r.eventID}", year=int(r.startDateTime[:4]), surveyor="NPS",
                     title="Cascades Frog and eDNA Inventory at Lassen Volcanic National Park, 2021",
                     link="https://irma.nps.gov/DataStore/Reference/Profile/2299791", how_placed="the inventory's own coordinates")
        for n in LAVO_FISH.values():
            yield dict(place, species=n, found="yes" if n in got else "no", method="DNA", page="Occurrence and SurveyEvents tables")
        if "trout species" in got:
            yield dict(place, species="trout species", found="yes", method="visual survey", page="Occurrence and SurveyEvents tables")


# ---- the points the US Forest Service trained its model of the upper limit of cutthroat trout on (UPRLIMET, 2017): the
# last trout found going up a creek, by a crew. MS: the creek itself; T4.1: a tributary without a name
def upper_limit(src, sid):
    import datetime
    import gzip
    import json
    import re
    for f in json.load(gzip.open(_file(src, sid, "*upper_limit_training_points*.gz"), "rt"))["features"]:
        p, (lon, lat) = f["properties"], f["geometry"]["coordinates"][:2]
        creek, own = f"{p['Stream'].strip()} Creek", re.search(r"\((.+ Creek)\)", p["Trib"])
        yield dict(water=creek if p["Trib"].strip() == "MS" else own[1] if own else "unnamed stream", state="OR", county="", lat=round(lat, 5), lon=round(lon, 5),
                   landmarks=creek + ("" if p["Trib"].strip() == "MS" else f", tributary {p['Trib'].strip()}") + ": the last trout found going up",
                   year=datetime.datetime.fromtimestamp(p["Date"] / 1000, datetime.timezone.utc).year, species="cutthroat trout", found="yes", surveyor="USFS",
                   title="Upper limit of cutthroat trout (UPRLIMET): training points, 2017",
                   link="https://services1.arcgis.com/gGHDlz6USftL5Pau/arcgis/rest/services/UPRLIMET_Web/FeatureServer/1", page="layer 1",
                   how_placed="the layer's own point")


# ---- CDFW's Central Valley angler survey, 2009-2016 (public domain, data.ca.gov): the trout and salmon anglers caught, kept
# or let go, by river section and month, worked out from interviews. A section is a stretch of river, no site: its fish
# are for its river, by name. Fish with a clipped fin (hatchery origin) are the river's own hatcheries' and left out
CREEL_FISH = {"RainbowTroutNaturalOrigin": ("rainbow trout", "wild"), "RainbowTroutUnknownOrigin": ("rainbow trout", ""),
              "SteelheadNaturalOrigin": ("steelhead", "wild"), "SteelheadUnknownOrigin": ("steelhead", ""), "ChinookSalmon": ("Chinook salmon", "")}
def creel(src, sid):
    import csv
    rows = lambda name: list(csv.reader(open(_file(src, sid, name), encoding="latin-1")))
    about = {r[0]: r for r in rows("SurveySectionDescriptions.csv")[1:]}
    n = collections.Counter()
    for key, fish in CREEL_FISH.items():
        for part in ("Harvest", "Released"):
            if not glob.glob(f"{glob.escape(src)}/{sid}*/**/{key}_AnglerCatch_{part}.csv", recursive=True):
                continue
            head, *body = rows(f"{key}_AnglerCatch_{part}.csv")
            for r in body:
                for section, v in zip(head[2:], r[2:]):
                    v = v.replace(",", "").strip()
                    if v.isdigit() and int(v):
                        n[section.strip(), int(r[1]), fish] += int(v)
    for (section, year, (fish, origin)), k in sorted(n.items()):
        _, river, words = about[section][:3]
        if river != "Delta":
            yield dict(water=f"{river} River", state="CA", county="", landmarks=f"section {section}: {words.rstrip('.')}", year=year, species=fish,
                       count=k, wild_or_stocked=origin, found="yes", method="creel (anglers' catch, estimated from interviews)", surveyor="CDFW",
                       title="Central Valley Angler Survey database", link="https://data.ca.gov/dataset/central-valley-angler-survey-database",
                       page="AnglerCatch tables, by section and month")


SOURCES = {"CA-dcf2f886": red_bluff, "CA-cd140fcb": piru, "CA-7c77e66c": lassen, "OR-740bf5a0": upper_limit, "CA-3a296ec7": creel,
           "US-a3534992": yct_estimates}
# sources whose terms ask for a yes before their data is published: never into the repository's table without one
HELD = {"US-a3534992": "its terms: \"If you wish to use any data for published work contact the individual data provider(s) for permission\""}


# ---- West Virginia DNR's rating of its trout streams, 1975-80 (its Trout Management Plan 2022-2031, appendix 4): eight
# measures a stream, a total and a class. Two totals carry a footnote's number run on to them ("174": 17, note 4)
def wv_ratings(src, sid):
    import re
    from pypdf import PdfReader
    text = "\n".join(p.extract_text() for p in PdfReader(_file(src, sid, "*Appendix4*.pdf")).pages[4:9])
    # (letters the page sets apart)
    def tidy(s):
        for a, b in (("LIttle", "Little"), ("R iver", "River"), ("Tygar t", "Tygart"), ("Kanawh a", "Kanawha"), ("Sectio n", "Section")):
            s = s.replace(a, b)
        return re.sub(r"\s+", " ", s).strip()
    counties = r"(?:Barbour|Berkeley|Boone|Buckhannon|Clay|Fayette|Grant|Greenbrier|Hampshire|Hancock|Hardy|Jefferson|Lewis|Logan|" \
               r"Marion|Marshall|McDowell|Mercer|Mineral|Monongalia|Monroe|Morgan|Nicholas|Ohio|Pendleton|Pocahontas|Preston|Raleigh|" \
               r"Randolph|Summers|Taylor|Tucker|Upshur|Wayne|Webster|Wetzel|Wyoming)"
    n = 0
    for line in text.splitlines():
        m = re.match(rf"\*?(.+?) ({counties}(?:(?:, | & ){counties})*) +(\d+) (I|II|III|IV) *$", tidy(line))
        if not m:
            continue
        n += 1
        water, part = re.match(r"(.+?)(?: \((.+)\))?$", m[1]).groups()
        # "Upshur & Buckhannon": Buckhannon is Upshur County's town
        yield dict(state="WV", water=water, part=part or "", county="/".join(c for c in re.split(", | & ", m[2]) if c != "Buckhannon"),
                   rating=int(m[3][:2]), rated_class=m[4], years="1975-80", agency="WV DNR",
                   title="West Virginia Trout Management Plan 2022-2031, appendix 4, table 3: trout streams classified",
                   link="https://wvdnr.gov/wp-content/uploads/2022/04/Pub_TroutManagePlan_Appendix4_DNR.pdf")
    if n != 163:
        raise SystemExit(f"{sid}: {n} rated streams read, not 163")


RATINGS = {"WV-4bfd23ae": wv_ratings}          # an agency's dated ratings of its streams: data/stream_ratings.csv (troutdata._rated)


PLACING = ["our_sid", "our_score", "sure", "map"]
def placed(paths):
    """The rows of files of placed surveys, in the table's columns."""
    import pandas as pd
    import fishdocs
    out = []
    for p in paths:
        t = pd.read_csv(p, dtype=str, keep_default_na=False).apply(lambda c: c.str.strip())
        miss, odd = [c for c in fishdocs.COLS if c not in t], [c for c in t if c not in fishdocs.COLS + PLACING]
        if miss or odd:
            raise SystemExit(f"{p}: columns missing {miss}, unknown {odd}")
        own = sorted(set(t.source_id) & {*SOURCES, *HELD})
        if own:
            raise SystemExit(f"{p}: {own} are written from their own files (--src)")
        if "sure" in t:
            bad = sorted(set(t.sure[t.lat.ne("")]) - {"yes", "likely"})
            if bad:
                raise SystemExit(f"{p}: sure is {bad} on placed rows (yes or likely)")
            t["how_placed"] = t.how_placed.where(~(t.sure.eq("likely") & t.lat.ne("") & ~t.how_placed.str.startswith("likely")), "likely: " + t.how_placed)
        t["source_id"] = t.source_id.where(t.source_id.ne("new"), fishdocs.document_ids(t))
        t["title"], t["surveyor"] = t.title.map(fishdocs.without_authors), t.surveyor.map(fishdocs.agency)
        out.append(t[fishdocs.COLS])
    return one_set(out)


def one_set(tables):
    """The files' rows, a survey that two files hold (one source, water and year, at one place: within half a mile, or in
    the same words) kept once, from the file that places it better: placed, then likely, then in words only; the file
    named first where they are equal. A species told in words only goes where another file places it. Rows of one file are never held against each other."""
    import math
    import pandas as pd
    t = pd.concat([x.assign(_f=i) for i, x in enumerate(tables)], ignore_index=True)
    t["_g"] = t.lat.eq("") * 1 + t.how_placed.str.startswith("likely") * 1 + t.lat.eq("") * 1        # 0 placed, 1 likely, 2 in words
    def near(a, b):
        if a.lat and b.lat:
            la, lo, la2, lo2 = map(float, (a.lat, a.lon, b.lat, b.lon))
            return math.hypot((la - la2) * 111.2, (lo - lo2) * 111.2 * math.cos(math.radians(la))) <= 0.8
        return bool(a.landmarks) and a.landmarks.lower() == b.landmarks.lower()
    drop = set()
    for _, g in t.groupby([t.source_id, t.water.str.lower(), t.year]):
        if g._f.nunique() < 2:
            continue
        kept = []
        for (f, *_), s in sorted(g.groupby(["_f", "lat", "lon", "landmarks"]), key=lambda k: (k[1]._g.iat[0], k[0][0])):
            a = s.iloc[0]
            if any(b._f != f and near(a, b) for b in kept):
                drop |= {*s.index}
            else:
                kept.append(a)
    for _, g in t.drop(index=sorted(drop)).groupby([t.source_id, t.water.str.lower(), t.year, t.species]):        # told in words only here, placed there
        drop |= {i for i, a in g[g.lat.eq("")].iterrows() if (g.lat.ne("") & g._f.ne(a._f)).any()}
    if drop:
        print(f"{len(drop)} rows of surveys another file places as well or better left out")
    return t.drop(index=sorted(drop)).drop(columns=["_f", "_g"]).reset_index(drop=True)


def main():
    import pandas as pd
    import fishdocs
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--src")
    a.add_argument("--placed", nargs="+", metavar="FILE", help="files of rows already placed, to join")
    a.add_argument("--out", default=fishdocs.TABLE)
    a.add_argument("source", nargs="*", metavar="SOURCE_ID", help="written from its own files: " + ", ".join(sorted([*SOURCES, *RATINGS])))
    a.add_argument("--permitted", action="store_true", help="the data's owners said yes to publishing it (HELD)")
    a, usage = a.parse_args(), a
    if bool(a.source) == bool(a.placed) or bool(a.source) != bool(a.src) or not {*a.source} <= {*SOURCES, *RATINGS}:
        usage.error("either --src FOLDER and the sources to write, or --placed FILE ...")
    for s in [s for s in a.source if s in RATINGS]:
        out = os.path.join(HERE, "..", "data", "stream_ratings.csv") if a.out == fishdocs.TABLE else a.out
        new = pd.DataFrame([dict(source_id=s, **r) for r in RATINGS[s](a.src, s)])
        old = pd.read_csv(out, dtype=str, keep_default_na=False) if os.path.exists(out) else new[:0]
        pd.concat([old[old.source_id != s], new]).to_csv(out, index=False)
        print(f"{s}: {len(new)} rated streams")
        a.source.remove(s)
    if not a.source and not a.placed:
        return
    held = [s for s in a.source if s in HELD]
    if held and not a.permitted and os.path.realpath(a.out) == os.path.realpath(fishdocs.TABLE):
        raise SystemExit("\n".join(f"{s} is held: {HELD[s]}. Name another --out, or --permitted once they said yes" for s in held))
    old = pd.read_csv(a.out, dtype=str, keep_default_na=False) if os.path.exists(a.out) else pd.DataFrame(columns=fishdocs.COLS)
    if a.placed:
        new = placed(a.placed)
    else:
        new = [dict(source_id=s, **r) for s in a.source for r in SOURCES[s](a.src, s)]
        new = pd.DataFrame(new).reindex(columns=fishdocs.COLS)
        new = new.astype(object).where(new.notna(), "")
        for c in ("count", "fish_per_mile", "year"):
            new[c] = [str(int(v)) if v != "" else "" for v in new[c]]
    both = pd.concat([old, new.astype(str)], ignore_index=True)
    both["source_id"] = fishdocs.document_ids(both)
    old, new = both[:len(old)], both[len(old):]
    went = old.source_id.str.split("/").str[0].isin(a.source) | old.source_id.isin(set(new.source_id))      # (--src writes all of a source)
    t = pd.concat([old[~went], new], ignore_index=True)
    again = fishdocs.told_once(t)
    if again:
        print(f"{len(again)} rows tell of a survey another document's row holds: left out ({', '.join(sorted(set(t.source_id[again])))})")
        t = t.drop(index=again).reset_index(drop=True)
    why = fishdocs.problems(t)
    if why:
        raise SystemExit("\n".join(why))
    was, now = old.source_id.value_counts(), t.source_id.value_counts()
    print(f"{len(old)} rows of {len(was)} documents before, {len(t)} of {len(now)} after")
    for s, n in was.items():
        if now.get(s, 0) < n:
            print(f"  fewer rows: {s}: {n} -> {now.get(s, 0)}")
    t.to_csv(a.out, index=False)
    print(t.groupby("source_id").agg(rows=("water", "size"), placed=("lat", lambda v: int(v.ne("").sum()))).to_string())


if __name__ == "__main__":
    main()
