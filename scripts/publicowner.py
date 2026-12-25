"""Whether a parcel's owner is a public body, from the owner's name as the county or state publishes it (2026-12-25).

11c_land.py draws as private all land PAD-US doesn't list, and PAD-US lacks many parcels of towns, counties, school
districts and authorities: "Montgomery County", "Schwenksville Borough" and a county's "Board of Education" were drawn
and worded as private land. 11d_parcels.py asks is_public() of every parcel it keeps, and map_land.js then draws and
words the parcel as public land whose access isn't recorded.

The rule reads the form of a government's name, never a list of owners or places, so it holds for a new map:
  UNIT      "City of X", "X Town of", "Borough of X", "State of <a state>": the whole name, or with an office after it
  X UNIT    "X Township", "X Borough": the name ends in the unit's word, with one to three words before it. "X County",
            "X City", "X Town" and "City X" only where X is one of the map's counties or the same map's parcels name that
            place in the UNIT form too: "Town" is a surname, and firms and clubs end their names in a county's
  BODIES    school districts and boards, boards of supervisors and commissioners, authorities, special districts,
            departments, the federal agencies and the state commissions
A word of a firm, a church, a club, a trust or a family anywhere in the name says no (PRIVATE: "Town & Country LLC",
"City Bank", "Tinsel Town Inc", "County Line Church"), and so does a second owner who isn't a public office (OFFICE).
Where the name leaves a doubt the parcel stays private: land wrongly shown as public sends someone onto private ground,
land wrongly shown as private only sends them to ask. So state universities, volunteer fire companies, conservancies
and "Smith Co" (a county or a company) stay as they were."""
import json, re, sys

from landnames import EASEMENT

STATE_NAMES = ("alabama alaska arizona arkansas california colorado connecticut delaware florida georgia hawaii idaho illinois "
               "indiana iowa kansas kentucky louisiana maine maryland massachusetts michigan minnesota mississippi missouri "
               "montana nebraska nevada ohio oklahoma oregon pennsylvania tennessee texas utah vermont virginia washington "
               "wisconsin wyoming penna mass conn tenn penn").upper().split() + [
    "NEW HAMPSHIRE", "NEW JERSEY", "NEW MEXICO", "NEW YORK", "NORTH CAROLINA", "NORTH DAKOTA", "RHODE ISLAND",
    "SOUTH CAROLINA", "SOUTH DAKOTA", "WEST VIRGINIA", "N CAROLINA", "S CAROLINA", "W VIRGINIA", "W VA", "N C", "S C", "N Y",
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY"]
ST = "(?:" + "|".join(sorted(STATE_NAMES, key=len, reverse=True)) + ")"
UNIT = r"(?:CITY|TOWN|TOWNSHIP|TWP|BOROUGH|BORO|COUNTY|MUNICIPALITY)"
# a firm, a church, a club, a trust, a family: never a public body, whatever else the name says
PRIVATE = re.compile(
    r"\b(LLC|L L C|LC|INC|INCORPORATED|CORP|CORPORATION|LTD|LIMITED|LP|L P|LLP|PLLC|PC|COMPANY|COMPANIES|BANK|BANKERS|"
    r"CREDIT UNION|FUND|FUNDS|RETIREMENT|PENSION|EMPLOYEES|CHURCH|CHAPEL|MINISTR\w+|BAPTIST|METHODIST|LUTHERAN|CATHOLIC|"
    r"DIOCESE|PRESBYTER\w+|CHRISTIAN|TEMPLE|GRACE|TRUST|TRUSTEES?|TRS?|ESTATES?|HEIRS|ASSOCIATIONS?|ASSOCIATES|ASSN|"
    r"ASSOC|CLUB|PARTNERS|PARTNERSHIP|PROPERTIES|PROPERTY|HOMES?|HOMEOWNERS|HOA|POA|CONDO\w*|TOWNHOMES?|TOWNHOUSES?|"
    r"APARTMENTS?|FOUNDATION|SOCIETY|VOLUNTEER|VOL|RESCUE|FARMS?|ENTERPRISES?|HOLDINGS?|INVESTMENTS?|INVESTORS|REALTY|"
    r"DEVELOPERS|BUILDERS|RENTALS?|LEASING|MOTORS?|MARKET|CATTLE|TIMBER|LUMBER|RAILROAD|RAILWAY|HABITAT|HOSPITAL|"
    r"COOPERATIVE|CO ?OP|ELECTRIC|LODGE|LEGION|VFW|GRANGE|YMCA|CONSERVANCY|ALLIANCE|LEAGUE|JR|SR|ET ?AL|ET ?UX|ET ?VIR|"
    r"ADVISORY|LIFE|SURVIVOR\w*|DBA|GROUP|SERVICES|SYSTEMS|SOLUTIONS|VENTURES?|HUNTING|SPORTSMEN\S*|STEEL|GYPSUM|PIPE)\b")
STATE_OF = re.compile(rf"^(?:STATE|COMMONWEALTH|COMM?|COM) OF {ST}\b|^{ST} (?:STATE|COMMONWEALTH) OF\b|"
                      rf"^{ST} COMMONWEALTH$|^STATE {ST}$")
UNIT_OF = re.compile(rf"^{UNIT} OF [A-Z]+\b|^[A-Z' ]+ {UNIT} OF(?: THE)?$")
ENDS = re.compile(r"^((?:[A-Z']+ ){0,2}[A-Z']+) (TOWNSHIP|TWP|BOROUGH)$")
WEAK = re.compile(r"^((?:[A-Z']+ ){0,2}[A-Z']+) (?:COUNTY|CITY|TOWN|BORO)$|^(?:CITY|COUNTY|BOROUGH|TOWNSHIP) ((?:[A-Z']+ ){0,2}[A-Z']+)$")
FEDERAL = re.compile(
    r"^(?:UNITED STATES|U ?S)(?: OF AMERICA| OF AMER| AMERICA| ?A| GOVERNMENT| GOVT)?$|^UNITED STATES OF AMERICA\b|"
    r"\b(?:UNITED STATES|U ?S A?|USA) (?:\w+ )?(?:DEPT|DEPARTMENT|FOREST|POSTAL|ARMY|NAVY|GOVERNMENT|GOVT|BUREAU|FISH)\b|"
    r"^(?:U ?S ?A? )?(?:NATIONAL )?(?:FOREST SERVICE|PARK SERVICE)$|\bCORPS OF ENGINEERS\b|^BUREAU OF (?:LAND|RECLAMATION|INDIAN)")
BODY = re.compile(
    r"\bSCHO?O?L? (?:DISTRICT|DIST|BOARD|BD)\b|\b(?:BOARD|BD) OF (?:& )?(?:EDUCATION|EDUC|ED|SUPERVISORS|SUPV\w*|SUPRS|"
    r"COMMISSIONERS|COUNTY COMM\w*|PUBLIC \w+|TRANSPORTATION)\b|\b(?:COUNTY|TOWNSHIP|TWP) (?:SUPERVISORS|COMMISSIONERS)$|"
    r"\b(?:COUNTY|CITY|CO|PUBLIC) SCHOOLS?$|\bCOUNTY COMMISSION(?:ERS)?\b|"
    r"\bAUTHORITY\b|^PORT OF [A-Z]+|"
    # ("Auth" is a surname too: only beside a body's word)
    r"\b(?:SERVICE|SEWER|SEWAGE|WATER|HOUSING|DEVT?|DEVELOPMENT|REDEVELOPMENT|MUN\w*|IPL|UTILITY|AIRPORT|TRANS\w*|PORT|JOINT|"
    r"SCHOOL|DIST|STATE|TWP|TOWNSHIP|BOROUGH|BORO|CITY|COUNTY|WASTE|COLLEGE|MAINT|FAC|RENEWAL|PARKING|SANIT\w+|REGIONAL|GENERAL|"
    r"RAIL) AUTH\b|\bAUTH (?:OF|REGIONAL)\b|\bPUBLIC (?:SERVICE|UTILITY|WATER|WORKS) (?:DISTRICT|DIST)\b|"
    r"\b(?:WATER|SEWER|SEWERAGE|SANITARY|SANITATION|FIRE|PARKS?|RECREATION|CONSERVATION|IRRIGATION|UTILITY|UTILITIES|PORT|"
    r"CEMETERY|TRANSIT|TRANSPORTATION|LIBRARY|DRAINAGE|FLOOD CONTROL|SERVICES?|METROPOLITAN|TAX|WASTE|PROTECTION) "
    r"(?:DISTRICT|DIST)\b|^(?:[A-Z']+ ){1,4}DISTRICT(?: NO)?(?: \d+)?$|"
    r"\b(?:DEPT|DEPARTMENT) OF (?:TRANS\w*|HIGHWAYS?|HWYS?|NATURAL|CONSERVATION|ENVIRON\w*|FISH|GAME|FOREST\w*|PARKS|PUBLIC|"
    r"AGRICULTURE|CORRECTION\w*|LANDS?|WILDLIFE|INTERIOR|ADMIN\w*|GENERAL|MILITARY|MENTAL|WATER|INLAND)\b|"
    r"\bAGENCY OF (?:TRANS\w*|NATURAL|HUMAN)\b|\b(?:GAME|TURNPIKE|HIGHWAY|WILDLIFE RESOURCES|BOAT|FISH) COMMISSION\b|"
    rf"\b(?:STATE|{ST}) (?:HIGHWAY|HWY|ROAD) (?:COMM\w*|DEPT|DEPARTMENT|ADMINISTRATION)\b")
# what may stand after "&" beside a public body: its own office, or another public body
OFFICE = re.compile(r"\b(OFFICES?|CLERK\S*|MANAGER\S*|DEPT|DEPARTMENT|AGENCY|DIVISION|BUREAU|BOARD|EDUCATION|SCHOOLS?|WORKS|"
                    r"RECREATION|PARKS?|SEWER|WATER|SANITA\w+|REDEVELOPMENT|ECONOMIC|TRANSIT|WILDLIFE|GAME|BOAT|FISH|FORESTRY|TREASURER|SELECTMEN|SELECTBOARD|ATTORNEY|"
                    r"FINANCE|HOUSING|TRANSPORTATION|HIGHWAYS?|GARAGE|MUNICIPAL|LANDFILL|LIBRARY|AIRPORT|COURTHOUSE|HALL|"
                    r"REAL ESTATE|RIGHT OF WAY|GROUNDS|RESOURCES|SUPERVISORS|COMMISSION|COMMISSIONERS|UTILITIES|PLANNING|"
                    r"PURCHASING|PUBLIC|AUTHORITY|STATE|COUNTY|CITY|TOWN|TOWNSHIP|BOROUGH)\b")


# an owner field that runs on into the next ("West Goshen" & "Sewer Authority", "Dept" & "of Transportation"): one name
RUN_ON = re.compile(r" & (?=OF )| & (?=(?:(?:SCHOOL|SEWER|SEWAGE|WATER|HOUSING|MUNICIPAL|SERVICE|COUNTY|REFUSE|UTILITY|FACILITY|"
                    r"INDUSTRIAL|TRANSPORTATION|PUBLIC|AIRPORT|JOINT|AREA) )*(?:DISTRICT|DIST|AUTHORITY|AUTH)$)")
LAST_STATE = re.compile(rf"(?<=[A-Z]{{3}})(?: OF)? {ST}$")          # "Augusta County of Virginia", "DeKalb County, GA"


def norm(name):
    """The name in capitals without its punctuation, one name to a run-on field."""
    n = re.sub(r"[^A-Z0-9&' ]", " ", str(name or "").upper().replace(".", "")).replace(" AND ", " & ")
    n = re.sub(r"^(?:THE )?(?:GOVERNMENT (?=STATE|U ?S|UNITED))?| THE$", "", re.sub(r"\s+", " ", n).strip())
    return RUN_ON.sub(" ", n)


def _one(n, places):
    """One owner, or the whole name, in a government's form (norm()'s spelling)."""
    if STATE_OF.search(n) or UNIT_OF.search(n) or ENDS.match(n) or FEDERAL.search(n) or BODY.search(n):
        return True
    m = WEAK.match(LAST_STATE.sub("", n))
    return bool(m) and (m.group(1) or m.group(2)) in places


def places(names, counties=()):
    """The places the names give in a government's own form ("City of X", "X Town of", "X Borough"), and the map's
    counties: what WEAK's "X Town" and "City X" are held against."""
    out = {norm(c.split(",")[0]).removesuffix(" COUNTY").removesuffix(" CITY") for c in counties}
    for x in names:
        for n in () if PRIVATE.search(norm(x)) else norm(x).split(" & "):
            m = re.match(rf"^{UNIT} OF ([A-Z' ]+)$|^([A-Z' ]+) {UNIT} OF(?: THE)?$", n) or ENDS.match(n)
            if m:
                out.add(LAST_STATE.sub("", next(filter(None, m.groups()))))
    return out


def is_public(name, places=frozenset()):
    """True where the owner's name is a public body's (the whole name: a second owner beside it has to be one too)."""
    n = norm(name)
    if not n or PRIVATE.search(n.replace("REAL ESTATE", "")) or EASEMENT.search(str(name)):
        return False
    parts = n.split(" & ")                 # two owners, or one name's own "&" ("Water & Sewer Authority")
    ok = [_one(p, places) for p in parts]
    return (any(ok) or _one(n, places)) and all(o or OFFICE.search(p) for o, p in zip(ok, parts))


def mark(P):
    """11d_parcels.py's PARCELS with a 1 at the end of each public body's parcel (its 7th value); returns their number."""
    known = places(P["s"], P.get("yn") or ())
    pub = [is_public(s, known) for s in P["s"]]
    for f in P["f"]:
        f[6:] = [1] if pub[f[3]] else []
    return sum(pub[f[3]] for f in P["f"])


if __name__ == "__main__":      # publicowner.py <parcels_data.js>: mark a file built before this rule, nothing fetched
    for path in sys.argv[1:]:
        P = json.loads(open(path, encoding="utf-8").read().split("=", 1)[1].rstrip().rstrip(";"))
        n = mark(P)
        with open(path, "w", encoding="utf-8") as out:
            out.write("window.PARCELS=" + json.dumps(P, separators=(",", ":"), ensure_ascii=False) + ";\n")
        print(f"{path}: {n:,} of {len(P['f']):,} parcels are a public body's")
