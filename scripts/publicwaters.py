"""The stretches of trout water a state's fish agency lists for the public, for 11h_public.py (the user, 2026-12-28, asked
for the parts DWR's website shows as public access to be outlined). One entry of SOURCES per state: its layer,
and a reader that says, from the layer's own fields and nothing else, what the agency says of a stretch.

What a list says and what it does not. Virginia DWR's layer (the one its own trout map draws, 251 lines) is "for public
use"; part of it is private land whose owners let people fish October 1 to June 15 by agreement, the open parts are
those with DWR's diamond "Stocked Trout Water" signs, and signs win over the line. Its special-regulation lines give the
rules of a water, not a right to be there (the Jackson below Gathright Dam: owners have won trespass cases). So:
  kind  "stocked"  listed for the public (put and take, delayed harvest)
        "permit"   open to people who hold a permit: a landowner permit (free), a fee area's daily one, a youth water
        "rules"    special rules only: public where the land records show public land on a bank, else unsure
DWR's other copy of the layer (HUB_Layers/DWR_Stocked_Trout_Reaches) adds 118 wild trout lines, "not necessarily public
fishing waters" in DWR's words: they are not read. DWR's own maps of a section's closed parts are in access_maps.geojson.

Other states publish the same kind of thing (not built; each needs its own reader and its terms checked):
  PA  PFBC's stocked trout reaches and public fishing easements (the easements are on the land layer: accessareas.py)
  NY  DEC's Public Fishing Rights (its parking areas are on the map: accesspoints.py)
  NC  NCWRC's Public Mountain Trout Waters           CT  DEEP's trout management areas and leased streams
  VT  Fish & Wildlife's streambank access            TN, GA  stocked trout streams, mostly on public land
  WV  WVDNR's stocked streams (a list of stockings, no word on access)
"""
import difflib, html, re

UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
VA_LAYER = "https://services.dwr.virginia.gov/arcgis/rest/services/Projects/TroutApp/FeatureServer/1"
VA_MAP = "https://dwr.virginia.gov/fishing/trout-fishing-map/"
VA_RULES = "https://dwr.virginia.gov/fishing/trout/special-regulation-trout-waters/"
VA_PERMIT = "https://dwr.virginia.gov/fishing/trout/landowner-permits/"
VA_GUIDE = "https://dwr.virginia.gov/fishing/trout/"
VA_CATCH = "https://dwr.virginia.gov/fishing/trout/catchable-trout-stocking-program/"


def clean(v):
    v = re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else ""
    return v or None


def text_of(page):
    """a page's words, one paragraph a line"""
    m = re.search(r"(?s)<main.*?</main>", page)
    s = re.sub(r"(?s)<(script|style|nav|footer).*?</\1>", " ", m.group(0) if m else page)
    s = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"</(p|li|tr|h\d|div)>|<br ?/?>", "\n", s)))
    return re.sub(r"\s*\n\s*", "\n", re.sub(r"[ \t\xa0]+", " ", s))


def core(name):
    """a water's name for comparing: 'Buffalo River, NF' and 'North Fork Buffalo River' are one, a bracket says which part"""
    s = (name or "").lower().replace("’", "'").replace("'", "")
    s = re.sub(r"\((?![^)]*\bfork\b)[^)]*\)", " ", s)           # ("Moormans River (South Fork)": there it is the name)
    s = re.sub(r"\bnf\b", "north fork", re.sub(r"\bsf\b", "south fork", s))
    return frozenset(re.findall(r"[a-z]+", s)) - {"tailwater", "upper", "lower", "the", "saint", "st"}


OTHER = {"north", "south", "east", "west", "middle", "little"}      # a word one name has and the other lacks: two waters
KINDS = {"creek", "run", "branch", "river", "brook"}


def same_water(a, b):
    a, b = core(a), core(b)
    return bool(a and b) and (a <= b or b <= a) and not OTHER & (a ^ b)


def like_water(a, b, kind=False):
    """the same name, or nearly: another spelling ("Holliday", "Holiday"), and with kind another word for a creek where the
    name has two of its own ("Slate Lick Run", "Slate Lick Branch"; "Dry Run" is not "Dry River"). Only for two lines that already lie together: near spellings alone are not one water"""
    if same_water(a, b):
        return True
    a, b = core(a), core(b)
    if (OTHER | {"fork"} | (set() if kind and len(a - KINDS) > 1 else KINDS)) & (a ^ b):
        return False
    a, b = sorted(a - KINDS), sorted(b - KINDS)
    return bool(a) and len(a) == len(b) and all(x[0] == y[0] and difflib.SequenceMatcher(None, x, y).ratio() >= 0.75 for x, y in zip(a, b))


def va_page_permits(page):
    """{(water, county)} of DWR's special-regulation page marked with its "*": a permit is needed"""
    return {(m.group(1).strip(), c.strip()) for m in re.finditer(r"(?m)^\s*\*\s*([A-Z][\w .’'/-]+?) \(([^)]*?) Count(?:y|ies)\)", text_of(page))
            for c in re.split(r",| and ", m.group(2)) if c.strip()}


def va_page_notices(page):
    """[(paragraph, removed)] of the trout guide's "Important Notices": a water named in one gets a line that says so, with the
    page (its words are not copied: they change); removed: DWR has taken the water off its program (then its line is not
    shown as public)"""
    t = text_of(page)
    a = t.find("Important Notices")
    b = t.find("Virginia contains over", a)
    return [(p, bool(re.search(r"(?i)permanently removed", p))) for p in t[a:b].split("\n")[1:] if len(p) > 60] if 0 <= a < b else []


def va(r, permits, notices):
    """what DWR says of one line: dict(kind, name, title, text, rules, url, link, notice, season)"""
    name, county = clean(r.get("Waterbody")), clean(r.get("County"))
    des, note = clean(r.get("Designation")) or "", clean(r.get("Notes"))
    # (the page's permit waters are special-regulation waters: a stocked stretch of the same river is not one of them)
    need = bool(re.search(r"(?i)permit", note or "")) or des == "SR" and any(same_water(name, w) and county and county in c for w, c in permits)
    out = dict(name=name, county=county, rules=None, notice=None, season=False, removed=False, url=VA_MAP, link="DWR's trout map")
    if need:
        out.update(kind="permit", title="Open with a free landowner permit",
                   text="This is private land. Get the permit from Virginia DWR before you go and carry it.", url=VA_PERMIT,
                   link="Get the permit (DWR)")
        if not re.search(r"(?i)landowner", note or "landowner"):
            out.update(title="Open with a permit", text="Virginia DWR says a permit is needed here.", url=VA_RULES, link="DWR's rules")
    elif des == "FF":
        out.update(kind="permit", title="Fee fishing area", text="Virginia DWR lists it for the public. A daily fee permit is needed "
                   "in the fee season.", url="https://dwr.virginia.gov/fishing/trout/fee-fishing-areas/", link="Dates and fee (DWR)")
    elif des == "YTH":
        out.update(kind="permit", title="Kids' trout water in spring", text="Only people 15 and under may fish here April 1 to June 15.",
                   url="https://dwr.virginia.gov/fishing/trout/youth-only-stocked-trout-program/", link="DWR's youth waters")
    elif des in ("PNT", "DH"):
        out.update(kind="stocked", season=True, title="Virginia DWR lists this as open to the public",
                   text="Stocked trout water. The open parts have DWR's diamond \"Stocked Trout Water\" signs.")
        if des == "DH":
            out["rules"] = "October 1 to May 31: artificial lures only, and all trout go back (delayed harvest)"
            out.update(url="https://dwr.virginia.gov/fishing/trout/delayed-harvest-waters/", link="DWR's delayed harvest waters")
    else:
        out.update(kind="rules", title="Special trout rules here", text="Virginia DWR's list gives the rules, not who may use the banks.",
                   url=VA_RULES, link="DWR's rules")
    # the layer's own note, where it is a rule (a size, a limit, a season), in plain spacing
    if note and re.search(r"(?i)minimum|limit|release|fly|season|license", note):
        n = re.sub(r"(?i)\s*(Wild trout ?(stream)? ?\(no stockings\)\.?|Requires a? ?written landowner permit\.?|Feefishing takes.*|^Dam - )", "", note)
        n = re.sub(r"\.\s*\.", ".", n.replace("”", '"')).strip(" .")
        out["rules"] = "; ".join(x for x in (out["rules"], n or None) if x) or None
    for p, removed in notices:
        if core(name) <= core(p) and county and re.search(rf"\b{re.escape(county)}\b", p):
            out["notice"], out["removed"] = "Virginia DWR has a notice out for this water: read it before you go.", out["removed"] or removed
            out["nurl"] = VA_GUIDE
    return out


def va_read(get, page):
    """[(shapely line in lon/lat, what DWR says)]: get(url, fields) the layer's features, page(url) a page's HTML"""
    permits, notices = va_page_permits(page(VA_RULES)), va_page_notices(page(VA_GUIDE))
    g = get(VA_LAYER, "Waterbody,County,StockSched,Designation,Notes")
    recs = g.drop(columns="geometry").to_dict("records")
    # where the layer itself notes which stretch of a water needs the permit, its other stretches don't (the South River's
    # catch and release water in Waynesboro, below the permit water): the page's list is for the waters it says nothing of
    said = [r for r in recs if re.search(r"(?i)permit", clean(r.get("Notes")) or "")]
    permits = {(w, c) for w, c in permits if not any(same_water(r["Waterbody"], w) and (clean(r.get("County")) or "-") in c for r in said)}
    return [(geom, va(r, permits, notices)) for geom, r in zip(g.geometry.values, recs)]


SOURCES = {"VA": dict(agency="Virginia DWR", full="Virginia Department of Wildlife Resources", read=va_read, map=VA_MAP)}
