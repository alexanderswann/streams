"""The agencies' trout stocking lists, read as lists: which waters each one says were stocked, where, and when.

troutdata.py downloads many more stocking lists than its per-water reports (yearly lists, plans, programme lists, press
releases, pages). Until 2026-12-29 each state's _more() only kept them ("kept, not placed"): Georgia's 2026 list alone
named streams the map did not show as stocked. Here every list kept is one of
  a reader   read(kept rows) -> one row a listed water: water, where (the list's words), counties or towns, year, date (only where
             the list gives one), species, number, code, stocks (what its words say of the stocking)
  a reason   why it adds no stocked trout water: it names none, its fish are no trout, or its waters are placed elsewhere
RULES says which, by state and source. A list with neither is a fault: rows() reports it (UNKNOWN) and the test fails
(tests/test_stock_lists_placed.py): no stocking list may be kept without being placed or explained.

troutdata.settle() places what rows() gives and writes the outcome of each listed water (stock_lists()).
"""
import re
import numpy as np
import pandas as pd
import waternames

SEASONS = 3                 # lists of the last this many seasons are read for their waters (troutdata.STOCK_YEARS)
UNKNOWN = "no rule says how this list is read"
COLS = ["state", "source", "full", "year", "date", "water", "where", "counties", "towns", "species", "number", "code", "stocks", "geometry"]

KEPT = ["state", "source", "year", "water", "where", "place", "date", "species", "number", "program", "window", "flags", "status"]        # what a kept row may say

_TROUT = re.compile(r"(?i)\btrout\b|\b(?:rainbow|brown|brook|golden|tiger|cutthroat|cutbow|splake)s?\b|\b(?:RBT|BNT|BKT|BRT|RT|TT)\b")
_MON = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def _s(v):
    return "" if v is None or (isinstance(v, float) and np.isnan(v)) else str(v).strip()


def counties(text):
    """The counties a list's words name: "Rabun County", "Forsyth, County", "Roanoke Co.", "Augusta/Rockingham Co.", "City of Norton"."""
    t, out = _s(text), []
    for m in re.finditer(r"City of ([A-Z][\w' ]+)", t):
        out.append(m.group(1).strip())
    for m in re.finditer(r"((?:[A-Z][\w.'’-]*)(?:\s+(?:and\s+)?[A-Z][\w.'’-]*)*(?:\s*(?:/|&|, | and )\s*[A-Z][\w.'’-]*(?:\s+[A-Z][\w.'’-]*)*)*),?\s+(?:Count(?:y|ies)|Co\.)", t):
        out += [x.strip() for x in re.split(r"\s*(?:/|&|, | and )\s*", m.group(1)) if x.strip()]
    return list(dict.fromkeys(out))


def _split_towns(text):
    return [x.strip() for x in re.split(r"\s*(?:,\s*(?:&|and)?|&|/|\band\b)\s*", re.sub(r"\([^)]*\)", " ", _s(text))) if x.strip()]


def _row(water, where="", year=None, date="", counties=(), towns=(), species="trout", number=np.nan, code="", stocks="", geometry=None):
    return dict(water=_s(water), where=_s(where) or _s(water), year=year, date=_s(date), counties=list(counties), towns=list(towns),
                species=_s(species), number=number, code=_s(code), stocks=_s(stocks), geometry=geometry)


def _num(v):
    return pd.to_numeric(str(v).replace(",", ""), errors="coerce")


def _year(v):
    v = pd.to_numeric(str(v)[:4], errors="coerce")
    return int(v) if pd.notna(v) else None


def fields(text):
    """A layer row kept as "field=value; ..." as a dict (troutdata._gen_arcgis)."""
    return {k: v for k, _, v in (x.partition("=") for x in _s(text).split("; ")) if _}


# ---- readers: a source's kept rows (stock_events or stock_plans, in the order kept) -> listed waters ----
def as_kept(g):
    """Rows that say the water, its county (or town) and its year in their own columns."""
    out = []
    for r in g.itertuples():
        w, d = _s(r.where), _s(getattr(r, "date", ""))
        d = d if re.match(r"\d{4}(?:-\d\d)*$", d) else ""
        cs = counties(_s(getattr(r, "place", "")) or w)
        out.append(_row(r.water, _s(r.water), _year(d or r.year), d if len(d) >= 7 else "", cs, species=_s(r.species) or "trout",
                        number=_num(getattr(r, "number", "")), stocks=_s(getattr(r, "program", ""))))
    return out


def with_words(g):
    """as_kept, where the row's words tell the stretch too ("Rabun County; Tallulah River (Lower)")."""
    out = as_kept(g)
    for x, r in zip(out, g.itertuples()):
        x["where"] = _s(r.where).split("; ")[-1]
    return out


def with_line(g):
    """as_kept, each row with the section's own words and line (a town's own stocking: data/seed/<state>/town_stocking.csv)."""
    out = as_kept(g)
    for x, r in zip(out, g.itertuples()):
        x["where"], x["geometry"] = _s(r.where), getattr(r, "geometry", None)
    return out


def ct_annual(g):
    """CT DEEP's annual report: its tables "Name | Town | numbers ... | Total", a name or a town running on to the next line."""
    out, on, last = [], False, None
    y = _year(g.year.iloc[0])
    for l in map(_s, g["where"]):
        if re.search(r"^(?:Rivers, Streams, and Brooks|Lakes and Ponds Trout) Summary$", l):
            on, last = True, None
            continue
        if re.search(r"^(?:Other Fish Stocked|Atlantic Salmon Adults|Northern Pike)", l):
            on = False
        if not on:
            continue
        c = [x.strip() for x in l.split("|")]
        n = [x for x in c if re.fullmatch(r"[\d,]+", x)]
        if len(n) >= 9 and len(c) >= len(n) + 2:
            nums = [int(x.replace(",", "")) for x in n]
            last = _row(c[0], c[0], y, towns=[c[1]], number=nums[-1], stocks="stocked with trout in the year's report")
            last["_t"], last["_open"] = c[1], [c[0].count("(") > c[0].count(")"), c[1].endswith(",") or c[1] in ("New", "East", "North", "South", "West")]
            out.append(last)
        elif last is not None and not n and len(c) <= 2 and not re.search(r"\(\d+\)|^Name$|headers|^\(Y\)|Areas$|Streams$|Waters$", l):
            for i, x in enumerate(c if len(c) == 2 else [l]):          # a name's or a town's second line
                name = last["_open"][0] or re.match(r"^(?:Branch|E\. Branch|W\. Branch|Park\)|Pond\))", x) if len(c) == 1 else i == 0
                if name:
                    last["water"] = last["where"] = f"{last['water']} {x}"
                    last["_open"][0] = last["water"].count("(") > last["water"].count(")")
                else:
                    last["_t"] = f"{last['_t']} {x}"
        elif re.search(r"\(\d+\)|Areas$|Streams$", l):
            last = None
    for r in out:
        r["towns"] = _split_towns(r.pop("_t"))
        r.pop("_open")
        r["water"] = re.sub(r"\s*,\s*including .*$", "", r["water"])
    return out


def ct_maps(g):
    """CT DEEP's list of trout stocking maps: "Hop Brook, Middlebury, Naugatuck", "Bigelow Brook, Union/Ashford"."""
    out, on = [], False
    for l, y in zip(map(_s, g["where"]), g.year):
        if "select a stocking map" in l:
            on = True
        elif on and (m := re.match(r"^(.*?\b(?:Brook|River|Creek|Pond|Lake|Reservoir|Stream|Rivers)\b(?:\s*\([^)]*\))?),\s*(.+)$", l)):
            for w in re.split(r"\s+and\s+(?=[A-Z])", re.sub(r"\s*\([^)]*\)", "", m.group(1))):
                out.append(_row(w, m.group(1), _year(y), towns=_split_towns(m.group(2)), stocks="on CT DEEP's trout stocking maps"))
    return out


def ma_waters(g):
    """MassWildlife's trout-stocked waterbodies: the water, its town and the season it is stocked in."""
    out = []
    for r in g.itertuples():
        f = fields(r.where)
        town = f.get("Town_1") or _s(r.where).split(";")[0]
        season = _s(getattr(r, "window", "")) or f.get("Season", "")
        w = re.sub(r"\s*\((?:\d+|" + re.escape(town) + r")\)\s*$", "", _s(r.water), flags=re.I)
        out.append(_row(w, _s(r.water), _year(r.year), towns=[town.title()], stocks=f"on MassWildlife's list of trout-stocked waters ({season.lower() or 'season not said'})"))
    return out


def ma_view(g):
    """MassWildlife's planned waterbodies: "Quinapoxet River - Holden", their first stocking of the season."""
    out = []
    for r in g.itertuples():
        w = re.sub(r"\s+-\s+[^-]*$", "", _s(r.water))
        town = _s(r.where).rsplit(" - ", 1)[-1] if " - " in _s(r.where) else _s(r.where)
        out.append(_row(w, _s(r.water), _year(r.date), _s(r.date), towns=[town], species=_s(r.species)))
    return out


_RI_NOTE = r"\s*(?:\|\s*)?\d\s*:\s*(?:Wheelchair [Aa]ccessible|Children only(?: during specified times)?|Fly fishing only)"


def ri_page(g):
    """RIDEM's trout waters: its table "Name | Location" and the dated updates ("Trout stocking update:", a date, "Wood River (...), Exeter")."""
    out, when, y = [], None, _year(g.year.iloc[0])
    for r in g.itertuples():
        l = _s(r.where)
        if _s(r.program) == "table row":
            n, _, t = re.sub(_RI_NOTE, "", l).rpartition("|")
            if n and n.strip() != "Name":
                for w in re.split(r"\s*(?:&|\band\b)\s*(?=Ponds?\b)", n.strip()):
                    w = n.split("&")[0].split(" and ")[0].strip() + " Pond" if re.fullmatch(r"Ponds?", w.strip()) else w.strip()
                    out.append(_row(re.sub(r"\s*\(.*?\)", "", w).split(",")[0], n.strip(), y, towns=_split_towns(t), stocks="on RIDEM's list of trout-stocked waters"))
            continue
        d = pd.to_datetime(l, format="%B %d, %Y", errors="coerce") if re.fullmatch(r"[A-Z][a-z]+ \d{1,2}, \d{4}", l) else pd.NaT
        if pd.notna(d):
            when = d
        elif re.search(r"^Published|^Trout stocking update|^View the latest|Fish Stocked|to be Stocked|to Stock", l):
            when = None if not l.startswith("Trout stocking update") else when
        elif when is not None and (m := re.match(r"^(.+?(?:\([^)]*\))?),\s*([^()]+)$", l)):
            out.append(_row(re.sub(r"\s*\(.*?\)", "", m.group(1)), m.group(1), when.year, f"{when:%Y-%m-%d}", towns=_split_towns(m.group(2)), stocks="RIDEM's stocking update"))
    return out


def vt_kept(g):
    """Vermont's stocking search: the towns in `place` (a year kept before 2026-12-29 has them in its words where it gave no stretch). It
    gives a stocking twice, as planned and as released: the plan's number of fish counts only where nothing is said to be released there
    that year (2026-12-31: the upper Middlebury River's 865 fish and the 1,800 planned were 2,665)."""
    out = []
    at = lambda r: (_s(r.water), _s(r.where), _year(r.date))
    done = {at(r) for r in g.itertuples() if _s(getattr(r, "status", "")) == "actual"}
    for r in g.itertuples():
        place = _s(getattr(r, "place", "")) or _s(r.where)
        out.append(_row(r.water, _s(r.water) + (f" ({_s(r.where)})" if _s(getattr(r, "place", "")) and _s(r.where) != place else ""), _year(r.date),
                        _s(r.date) if len(_s(r.date)) >= 7 else "", towns=[x.strip() for x in re.split(r"[-,/]", place) if x.strip()], species=_s(r.species),
                        number=np.nan if _s(getattr(r, "status", "")) == "planned" and at(r) in done else _num(r.number)))
    return out


def md_named(g):
    """Maryland's locations: the water, a dash or bracket and the place on it ("Patapsco River, Avalon", "Catoctin Creek(Doubs Meadow)")."""
    out = as_kept(g)
    for x, r in zip(out, g.itertuples()):
        w = _s(r.water)
        x["where"] = w
        x["water"] = re.sub(r"\s*(?:[-(].*|,\s*(?!(?:north|south|east|west|upper|lower)\s+(?:fork|branch)).*)$", "", w, flags=re.I)
        if (m := re.search(r"closure/regulation (.*?);", _s(r.where))) and re.search(r"(?i)d\.?\s*h\.?", m.group(1)):
            x["code"] = "DH"
    return out


def pa_sections(g):
    """PFBC's sections: "section 2, Chester County" with the year's allocation; or a layer row ("WtrName=...; SecNum=...; County=...").
    The year is the one the list's own name says, where it says one."""
    out, y = [], re.search(r"20\d\d", g.source.iloc[0])
    for r in g.itertuples():
        if "nursery" in _s(r.program):       # (where clubs raise trout)
            continue
        f = fields(r.where) if "=" in _s(r.where) else {}
        w = re.sub(r"\s*-\s*\"?Do Not Eat.*$", "", f.get("WtrName") or f.get("Wtrname") or f.get("GNIS_NAME") or _s(r.water))
        sec = f.get("SecNum") or (re.search(r"section (\d+)", _s(r.where)) or [None, ""])[1]
        cs = [f["County"]] if f.get("County") else counties(_s(r.where).split(", ")[1] if _s(r.where).startswith("section") and ", " in _s(r.where) else _s(r.where).split(",")[0])
        n = re.match(r"(\d+) adults", _s(r.species))
        if w and not (n and int(n.group(1)) == 0):
            out.append(_row(w, w + (f" (section {sec})" if sec and sec != "0" else ""), int(y.group(0)) if y else _year(r.year), counties=cs, number=float(n.group(1)) if n else np.nan,
                            stocks="on PFBC's list of stocked trout waters", geometry=getattr(r, "geometry", None)))
    return out


def pa_undated(g):
    """PFBC's map layers that name no year: their lakes and ponds. Their stream sections are not read: a layer that says no year is
    no word on this year where PFBC's dated sections say it (Left Branch Young Womans Creek: on 2024's and 2025's, not 2026's)."""
    g = g[g.program.astype(str).str.contains("lake or pond")]
    return pa_sections(g) if len(g) else []


def pa_fingerling(g):
    """PFBC's fingerling trout stockings: a section of a river, its date; the county in `place` (none in a year kept before)."""
    out = as_kept(g)
    for x, r in zip(out, g.itertuples()):
        x["where"] = f"{_s(r.water)} ({re.sub(r':.*?; from ', ': ', _s(r.where)).strip(' ,:')})"
        x["stocks"], x["geometry"] = "fingerling trout, to grow in the river", getattr(r, "geometry", None)
    return out


def va_plan(g):
    """DWR's stocking plan: the water and its county (or city), its category (A, B, C, CR, DH, U, +)."""
    out = []
    for r in g.itertuples():
        place = re.sub(r"(?i)\s+(?:county|city)$", "", _s(r.where))
        out.append(_row(re.sub(r"\s*\(.*?\)", "", _s(r.water)), _s(r.water), _year(r.year), counties=[place], code=_s(r.program).replace("category ", ""),
                        stocks=f"on DWR's stocking plan, {_s(r.window)}" if _s(r.window) else "on DWR's stocking plan"))
    return out


# What DWR's codes say of a reach of its "Stocked Trout Reaches". Its plan's categories (troutdata._VA_CAT: how often a water is stocked),
# the fee fishing areas ("trout are stocked 4 times per week") and the youth waters ("stocked 3 times annually") are stocked;
# WT is wild trout water ("no stockings", its notes); SR says only that a special regulation holds there
VA_STOCKED_CODES = frozenset(("A", "B", "C", "CR", "DH", "U", "+", "FF", "YTH"))
def va_kind(sched, designation, notes="", dated=False, fingerling=False):
    """Is a water of DWR's layer stocked: "stocked"; "fingerling" (small trout put in to grow: DWR's notes or its plan say so);
    "wild" (wild trout water it doesn't stock); "rule" (a special regulation, and no stocking of the last seasons, no fingerlings:
    not taken as stocked); "unknown" (codes no rule here knows: printed, not taken as stocked). dated: DWR's daily schedule has
    a stocking of the last seasons on it."""
    c = sched or {"PNT": "A", "SR": "SR", "WT": "WT"}.get(designation, designation)      # (no code: what its designation says)
    if c in VA_STOCKED_CODES:
        return "stocked"
    if c == "WT":
        return "wild"
    if fingerling or re.search(r"(?i)fingerlings?\s+(?:are\s+)?stocked|stock(?:ed)?\s+(?:with\s+)?fingerling", notes):
        return "fingerling"
    return "stocked" if dated else "rule" if c == "SR" else "unknown"


def va_layer(g):
    """DWR's stocked trout reaches as a service's rows: those DWR stocks (va_kind). Its species flags are no word of stocking: on the
    others they name the wild fish."""
    out = []
    for r in g.itertuples():
        f = fields(r.where)
        kind = va_kind(f.get("StockSched", "").strip(), f.get("Designation", "").strip(), f.get("Notes", ""))
        if f.get("Waterbody") and kind in ("stocked", "fingerling") and (f.get("County") or f.get("COUNTY")):
            w = f["Waterbody"]
            out.append(_row(re.sub(r"\s*\(.*?\)", "", w), w, _year(r.year), counties=[f.get("County") or f.get("COUNTY")], code=f.get("StockSched", ""),
                            stocks="on DWR's map of stocked trout waters"))
    return out


def va_dates(g):
    """DWR's planned stockings of the months ahead and its youth waters: the water, its words, its county or city or town."""
    out = []
    for r in g.itertuples():
        w = _s(r.where)
        cs, towns = counties(_s(getattr(r, "place", ""))) or counties(w), []
        for m in re.findall(r"\(([^)]*)\)", w):
            if not cs and (c := re.sub(r"(?i)\s+city$", "", m)) and re.fullmatch(r"[A-Z][\w.' ]+", c) and c != "City":
                towns = [c]
        body = re.sub(r"\s*\((?:[^)]*\bCo\.|[^)]*City|Pending[^)]*)\)|\s*\[[^\]]*\]", "", w).split("), ")[0]
        name = re.split(r"\s*[–(]|\s-\s", body)[0].strip()
        out.append(_row(name, body, _year(r.date), _s(r.date), counties=cs, towns=towns, code="DH" if re.search(r"\bDH\b", w) else ""))
    return out


def va_urban(g):
    return [_row(r.water, r.water, _year(r.year), towns=[_s(r.where)], stocks="an urban programme water of DWR's") for r in g.itertuples()]


def wv_gold(g):
    """WVDNR's Gold Rush: the waters stocked with golden rainbow trout in two weeks of spring, by name alone."""
    return [_row(re.sub(r"\s*\(.*?\)", "", _s(r.water)), re.sub(r"\s*\((?:[\w ]*State (?:Park|Forest)|State Forest)\)", "", _s(r.water)), _year(r.year), species="golden rainbow trout",
                 stocks=f"stocked in the Gold Rush, the week of {_s(r.window)}") for r in g.itertuples()]


def tn_lines(g):
    """TWRA's schedules kept as text: "4 | Buffalo Creek | 08/28/2025" (region, water, date) and "Hickman | Cane Creek | ●..." (county, water)."""
    out, y = [], _year(g.year.iloc[0])
    for l in map(_s, g["where"]):
        if (m := re.search(r"\((20\d\d)(?:-(20\d\d))?\)", l)) and "Trout Stocking" in l:
            y = int(m.group(2) or m.group(1))
        c = [x.strip() for x in l.split("|")]
        if len(c) >= 3 and re.fullmatch(r"\d", c[0]) and (m := re.fullmatch(r"(\d\d)/(\d\d)/(\d{4})", c[-1])):
            out.append(_row(c[1], c[1], int(m.group(3)), f"{m.group(3)}-{m.group(1)}-{m.group(2)}"))
        elif len(c) >= 6 and (m := re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", c[0])):          # the winter programme: date, day, water, town, county
            out.append(_row(c[2], c[2], int(m.group(3)), f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}", counties=[c[4]]))
        elif len(c) >= 3 and re.fullmatch(r"[A-Z][A-Za-z ]+", c[0]) and any(re.fullmatch(r"●|DH", x) for x in c[2:]):
            w = re.sub(r"(?:DH|\*+\w?|[A-Z])$", "", c[1]) if re.search(r"[a-z*](?:DH|G|W)$|\*", c[1]) else c[1]
            out.append(_row(w, w, y, counties=[c[0]], code="DH" if "DH" in c[1:] or c[1].endswith("DH") else "", stocks="on TWRA's schedule"))
    return out


def tn_report(g):
    """TWRA's schedule and report tables: "Hiwassee River Tw", its county, programme and date."""
    out = as_kept(g)
    for x, r in zip(out, g.itertuples()):
        x["water"] = re.sub(r"(?i)\s+(?:tw|tailwaters?)$", "", x["water"])
        x["where"] = re.sub(r"(?i)\btw$", "Tailwater", _s(r.water))
        x["code"] = "DH" if "delayed harvest" in _s(r.where).lower() else ""
        if re.search(r"(?i)\bweekly\b", _s(r.where)):
            x["stocks"] = "stocked weekly"
        if re.search(r"(?i);\s*(?:ponds|lakes)", _s(r.where)):
            x["lake"] = True
    return out


def tn_tail(g):
    """TWRA's trout tailwaters: the river below its dam."""
    return [_row(r.water, f"{_s(r.water)} ({_s(r.where)})", _year(r.year), species=_s(r.species), stocks=f"a trout tailwater of TWRA's, {_s(r.window)}") for r in g.itertuples()]


def nc_place(g):
    out = as_kept(g)
    for x in out:
        x["code"] = "DH"
    return out


def ca_layer(g):
    """CDFW's planting locations by week (ds2897): the water, its county, the week it was planted, its point."""
    out = []
    for r in g.itertuples():
        f = fields(r.where)
        if _TROUT.search(f.get("FishType", "")) and f.get("WeekOfPlantStart"):
            out.append(_row(r.water, r.water, _year(f["WeekOfPlantStart"]), f["WeekOfPlantStart"], counties=_split_towns(f.get("Counties", "")), species=f["FishType"],
                            stocks="planted by CDFW"))
    return out


_OR_RELEASE = re.compile(r"^(?P<a>[A-Z][A-Z0-9 .,'&/()#-]+?) \| (?P<sp>RAINBOW|CUTTHROAT|BROOK|BROWN|TIGER TROUT|REDBAND|LAHONTAN)[A-Z ]*\| ")


def or_report(g):
    """ODFW's propagation report, its table of resident trout released by water: "ROCKPILE LK | CUTTHROAT | 139T | FALL RIVER | 629 | 0 | 0 | 629 | 2"
    (fingerling, legal, adult, all, pounds)."""
    out, y = [], None
    for l in map(_s, g["where"]):
        if y is None and (m := re.search(r"(?i)annual report\D*(20)\s*\|?\s*(\d\d)", l)):
            y = int(m.group(1) + m.group(2))
        m = _OR_RELEASE.match(l)
        n = re.findall(r"(?<=\| )[\d,]+(?= \||$)", l)
        if m and len(n) >= 4:
            v = [int(x.replace(",", "")) for x in n]
            if v[-2] > 0:
                out.append(_row(waternames.in_full(m.group("a"), True), m.group("a"), y or 2025, species=m.group("sp").lower() + " trout", number=v[-2], stocks="released there by ODFW in the year"))
    return out


def de_streams(g):
    """DNREC's schedule: its numbered streams ("3 | Pike Creek | Route 72 to bridge at Route 2") and ponds."""
    t, y = " ".join(map(_s, g["where"])), _year(g.year.iloc[0])
    return [_row(w, w, y, counties=["New Castle"], stocks="on DNREC's schedule") for w in
            ("Beaver Run", "Christina Creek", "Mill Creek", "Pike Creek", "Red Clay Creek", "White Clay Creek", "Wilson Run") if all(p in t for p in w.split()[:1])]


def de_news(g):
    """DNREC's news posts titled "Trout Stocked in White Clay Creek ...": the post's year."""
    out = []
    for r in g.itertuples():
        if m := re.search(r"(?i)(?:trout )?stock(?:ed|ing|s trout) in (White Clay Creek)", _s(r.where)[:140]):
            out.append(_row(m.group(1), m.group(1), _year(r.year), counties=["New Castle"], stocks="in DNREC's news"))
    return out


def nj_lakes(g):
    out = as_kept(g)
    for x in out:
        x["lake"] = True
    return out


def ny_kept(g):
    """DEC's stocking lists: the water, "town, County County"; the month."""
    out = []
    for r in g.itertuples():
        w = _s(r.where)
        out.append(_row(r.water, r.water, _year(r.date), _s(r.date) if len(_s(r.date)) >= 7 else "", counties=counties(w), towns=[w.split(",")[0]] if "," in w else [],
                        species=_s(r.species), number=_num(r.number)))
    return out


def id_kept(g):
    """IDFG's records: a water, its county and drainage ("Teton; Teton River; ...")."""
    out = []
    for r in g.itertuples():
        out.append(_row(r.water, r.water, _year(r.date), _s(r.date), counties=[x.strip() for x in _s(r.where).split(";")[0].split(",") if x.strip()], species=_s(r.species),
                        number=_num(r.number)))
    return out


# ---- which list is read how: (state, words of the source's name) -> (reader, whether it is a season's whole list) or a reason ----
TEXT = "a page or a document's text that lists no stocked waters"
HATCHERY = "hatcheries, no stocked water"
FISH = "no trout: warm-water or other fish"
PLACED = "placed from the source itself: "
RULES = [
    ("CT", r"annual stocking report", ct_annual, True),
    ("CT", r"trout stocking maps", ct_maps, False),
    ("CT", r"stocking sites \(stops\)", "a table of truck stops that gives no year and no town: the waters stocked are read from the yearly and the current report"),
    ("CT", r"stocking survey \(spring 2021\)", as_kept, False),
    ("CT", r"current stocking report", PLACED + "_ct_dated"),
    ("MA", r"trout stocking waterbodies|waterbody centroids", ma_waters, True),
    ("MA", r"joined view|kept season after season", ma_view, False),
    ("MA", r"trout stocking report \(per water\)", PLACED + "_ma"),
    ("MA", r"installations", HATCHERY),
    ("RI", r"designated trout waters page", ri_page, True),
    ("RI", r"stocking points \(2020\)|stocked river segments", as_kept, False),
    ("RI", r"press release", TEXT),
    ("VT", r"stocking search", vt_kept, True),
    ("VT", r"proposed stocking plan", vt_kept, False),
    ("VT", r"2023 stocking stops", "2023's stops, whose waters and towns are in Vermont's stocking search of that year"),
    ("VT", r"stocking schedule page", "the page the proposed stocking plan is read from"),
    ("VT", r"stocking locations \(2021", "2021's points: placed from the source itself where the search places nothing (_vt)"),
    ("PA", r"TroutStocked(?:Sections_)?\d{4}$|trout stocked sections 2024|stocked trout water bodies|stocked waters \(2023\)|PASDA archive", pa_sections, False),
    ("PA", r"fingerling", pa_fingerling, False),
    ("PA", r"PFBC map services", pa_undated, False),
    ("PA", r"stocked trout waters \(flowing\)", "a copy of PFBC's sections that names no year: the sections are read for 2024, 2025 and this year"),
    ("PA", r"PFBC's stocking schedule", PLACED + "_pfbc_dated, on PFBC's stocked sections"),
    ("PA", r"warmwater|wwsummary", FISH),
    ("PA", r"hatcheries", HATCHERY),
    ("PA", r"changes|factsheet|notice of stocking", TEXT),
    ("PA", r"best fishing waters", "PFBC's best waters by fish, no stocking list"),
    ("DE", r"tentative trout stocking schedule", de_streams, True),
    ("DE", r"news", de_news, False),
    ("DE", r"stocking program page|licences", TEXT),
    ("MD", r"monthly stocking schedule|stocking page \(waters", md_named, True),
    ("MD", r"bulletins? ?\(|activities", md_named, False),
    ("MD", r"trout stockings \(per water\)", PLACED + "_md"),
    ("MD", r"fisheries management areas", "DNR's managed waters: placed from the source itself (_md_waters)"),
    ("MD", r"put-and-take summary", "a creel survey of the schedule's own waters"),
    ("MD", r"hatcher(?:ies|y)", HATCHERY),
    ("MD", r"GovDelivery stocking bulletin$", "the bulletins' whole text: their waters are read from it (stocking bulletins)"),
    ("VA", r"catchable trout stocking plan", va_plan, True),
    ("VA", r"stocked trout reaches|managed trout streams|stocked trout lakes|stocked trout reaches and points|trout app layers", va_layer, False),
    ("VA", r"monthly trout|pre-announced|youth-only stocked trout waters", va_dates, False),
    ("VA", r"youth-only stocked trout program", "the youth-only waters' programme: their dates are read (youth-only stocked trout waters)"),
    ("VA", r"urban program", va_urban, False),
    ("VA", r"daily stocking schedule \(per water\)", PLACED + "_va_dated"),
    ("VA", r"[Ww]armwater|walleye", FISH),
    ("VA", r"hatcheries|WMA features", HATCHERY),
    ("VA", r"fingerling stocking program|annual report", TEXT),
    ("WV", r"Gold Rush", wv_gold, False),
    ("WV", r"weekly stocking post", "WVDNR's posts run the week's waters together and are kept cut short: the same stockings are on its daily list since January 2025, " + PLACED + "_wv"),
    ("WV", r"daily stocking list \(per water\)", PLACED + "_wv"),
    ("WV", r"hatcheries", HATCHERY),
    ("WV", r"warmwater plan", FISH),
    ("WV", r"regulations", TEXT),
    ("TN", r"^City of .*'s trout stocking$", with_line, False),
    ("TN", r"trout stocking schedule|trout stocking report", tn_report, False),
    ("TN", r"Trout-Stocking-Schedule-Complete|Coldwater-Trout|Trout_Stocking-Report|winter-trout-schedule", tn_lines, False),
    ("TN", r"tailwater trout", tn_tail, False),
    ("TN", r"stocked trout sites \(March 2016\)", as_kept, False),
    ("TN", r"warmwater|gar|sturgeon", FISH),
    ("TN", r"[Hh]atcher|NFH", HATCHERY),
    ("NC", r"trout stocking schedule \(per water", PLACED + "_nc_dated"),
    ("NC", r"delayed harvest schedule", nc_place, False),
    ("NC", r"winter trout", as_kept, False),
    ("NC", r"warmwater", FISH),
    ("NC", r"hatcheries", HATCHERY),
    ("NC", r"stocking page", TEXT),
    ("NC", r"Primary Stocking Locations", "the Cherokee's stocking points on Bunches Creek and Raven Fork, the Enterprise Waters: placed from the tribe's own zones (_ebci)"),
    ("SC", r"per water", PLACED + "_sc"),
    ("SC", r"stocking summary", "the page the weekly summary is read from: " + PLACED + "_sc"),
    ("SC", r"Walhalla", TEXT),
    ("GA", r"trout stocking frequencies", as_kept, True),
    ("GA", r"Internet Archive copies", with_words, False),
    ("GA", r"weekly stocking reports \(per water\)", PLACED + "_ga_dated"),
    ("GA", r"hatchery points|NFH|2023 state aquatic", HATCHERY),
    ("GA", r"walleye", FISH),
    ("NJ", r"lakes, ponds", nj_lakes, False),
    ("NJ", r"stocking schedule \(per water", PLACED + "_nj"),
    ("NJ", r"eRegulations|trout layer", TEXT),
    ("NY", r"spring trout stocking list|stocking lists, actual", ny_kept, False),
    ("NY", r"hatcheries", HATCHERY),
    ("NY", r"page|PDF|table|brook trout ponds", TEXT),
    ("CA", r"ds2897", ca_layer, False),
    ("CA", r"ds778", "the lakes and streams of ds2897 as shapes, with no name in the layer: their waters are read by name from ds2897"),
    ("CA", r"anadromous|translocation", FISH),
    ("CA", r"hatcheries", HATCHERY),
    ("CA", r"data page", TEXT),
    ("OR", r"propagation annual report", or_report, False),
    ("OR", r"Lakes 360", "mountain lakes ODFW stocks from the air: lakes, on the lake cards by name (lakesources.py)"),
    ("OR", r"[Hh]atcher", HATCHERY),
    ("OR", r"fishing report", TEXT),
    ("WA", r"adult plants|[Hh]atcher", "salmon and steelhead of the Cowlitz hatchery, and hatcheries: no trout stocked for a stream's anglers"),
    ("WA", r"catchable trout plant reports page", "the page of WDFW's plants: " + PLACED + "_wdfw_plants"),
    ("KY", r"stocking maps", PLACED + "_ky"),
    ("KY", r"catfish", FISH),
    ("ID", r"stocking \(all records\)", id_kept, False),
    ("ID", r"IDFG's stocking records", PLACED + "_idfg_stocking"),
    ("ID", r"hatcheries", HATCHERY),
    ("ID", r"page|highlights", TEXT),
    ("WY", r"per water", PLACED + "_wgfd_stocking"),
    ("WY", r"hatchery", HATCHERY),
    ("WY", r"news page", TEXT),
]


def rule(state, source):
    """(reader, None, whether it is a season's whole list) or (None, the reason, False) for a kept list; the reason UNKNOWN where no rule names it."""
    for r in RULES:
        if r[0] == state and re.search(r[1], source):
            return (r[2], None, r[3]) if callable(r[2]) else (None, r[2], False)
    return None, UNKNOWN, False


def rows(events, plans, today):
    """(every listed trout water of the last SEASONS seasons, one row a water and list (COLS); the lists that add none, with the reason:
    state, source, n, why). today: "YYYY-MM-DD". A stocking still to come is no stocking yet: its water is on this year's list, with no date."""
    out, none, this_year = [], [], int(today[:4])
    for kept in (events, plans):
        if not len(kept):
            continue
        kept = kept.reindex(columns=list(dict.fromkeys([*kept.columns, *KEPT])))        # (a map where no source gives a column has none)
        for (st, src), g in kept.groupby([kept.state.astype(str), kept.source.astype(str)], sort=False):
            fn, why, full = rule(st, src)
            if fn is None:
                none.append(dict(state=st, source=src, n=len(g), why=why))
                continue
            got = [dict(x, state=st, source=src, full=full) for x in fn(g) if x["water"]]
            for x in got:
                if x["year"] and (x["year"] > this_year or x["date"][:10] > today):
                    x.update(year=min(x["year"], this_year), date="", stocks=x["stocks"] or "on its schedule for the months ahead")
            new = [x for x in got if x["year"] and x["year"] > this_year - SEASONS and (not x["species"] or _TROUT.search(x["species"]))]
            if not new:
                none.append(dict(state=st, source=src, n=len(g), why=f"older than the last {SEASONS} seasons" if got and max(x["year"] or 0 for x in got) <= this_year - SEASONS
                                 else FISH if got else "no listed water could be read from it"))
            out += new
    t = pd.DataFrame(out) if out else pd.DataFrame(columns=COLS)
    return t, pd.DataFrame(none, columns=["state", "source", "n", "why"])
