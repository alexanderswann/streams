"""What the land layer says of a holding, as rules on the record's own fields and names (2026-12-30; 11c_land.py asks it of every
holding, 11d_parcels.py of an easement's holder; no network, no list of places).

The worst error of this layer is a card that invites somebody onto land where they may not go, so
  - military land (military()) is never "public land" and never open, whatever a source's access field says of it. PAD-US's
    Department of Defense boundaries, land whose owner or manager is the Department of Defense, a service, the National Guard or a
    state's military department, and land designated military. The Army Corps of Engineers' lakes and recreation areas aren't
    military: PAD-US gives them the Corps' own code or name;
  - tribal land never says "open": the tribe's rules apply;
  - land a source files under a local government though its owner is a club, an association or a firm by its own name, or that is
    a members' club by the holding's name (not_public(), club()), is that owner's: ask first. A golf course says so (golf());
  - where two sources say different things of one piece, careful() keeps the more careful word and names both.
The access codes are PAD-US's (OA open, RA restricted, UK not recorded, XA closed) and this layer's own: M military, T tribal,
C a club's, an association's or a firm's, G a golf course, H open to hunters only, L a lake's own popup says it."""
import re

import publicowner
from landnames import place_name

# ---- military land ----
CORPS = re.compile(r"(?i)\bcorps? of eng|\barmy corps?\b")
FORCES = re.compile(r"(?i)\bnational guard\b|\bmilitary (?:dep\w*|division|affairs|board|reservation)\b|"
                    r"\bdep\w*\.? of (?:the )?(?:defen[cs]e|military|air force|navy)\b|^defen[cs]e department|"
                    r"\b(?:u\.? ?s\.?|united states) (?:air force|navy|marine corps|space force)\b|^(?:navy|air force|marine corps)$")


def military(feat, own=None, mang=None, loc_own=None, loc_mang=None, des=None):
    """Whether a holding is military land. feat: Fee, Easement or Proclamation; own, mang: PAD-US's agency codes; loc_own, loc_mang:
    the names; des: the designation code. An easement is its owner's land, so there only the owner counts, not who holds it."""
    if feat == "Easement":
        mang, loc_mang, des = None, None, None
    names = [x for x in (loc_own, loc_mang) if isinstance(x, str)]
    if "USACE" in (own, mang) or any(CORPS.search(x) for x in names):
        return des == "MIL"
    return "DOD" in (own, mang) or des == "MIL" or any(FORCES.search(x) for x in names)


# ---- clubs, associations and firms among the local governments' land ----
_SPORT = (r"swim\w*|tennis|racquet|country|golf|yacht|boat\w*|gun|rod|hunt\w*|fish\w*|anglers?|sports?m[ae]n\W*s?|shooting|beagle|"
          r"saddle|polo|riding|ski|athletic|field")
CLUB = re.compile(rf"(?i)\b(?:{_SPORT})\b.*\bclub\b(?:,? inc\.?)?$|\bswim\w* (?:assn|association)\.?$")
GOLF = re.compile(r"(?i)\bgolf (?:courses?|club|links|center|complex)\b|\bgolf$|\blinks$")
FIRM = re.compile(r"(?i)\b(?:l\.?l\.?c|l\.?l\.?p|l\.? ?p|inc|incorporated|corp|ltd|limited|partners|partnership|condo\w*|club|assn|assoc|"
                  r"associations?|associates|compan(?:y|ies)|co|group|school of|church)\b\.?")
# (a body's own form at the front of the name goes before a firm's word in it: "City of Sweet Home", "Corporation of Sevierville")
BODY = re.compile(r"(?i)^(?:city|town|township|borough|village|county|state|commonwealth|corporation) of\b|\b(?:authority|district|"
                  r"commission|department|dept|bureau|agency)\b|\bco (?:board|comm\w*|parks?|schools?|government|recreation|water)\b|"
                  r"^[a-z' .]+ (?:county|township|borough|city)\b(?!.*\b(?:llc|inc|club|assn|assoc|association)\b)")
GOOD = re.compile(r"(?i)\b(?:conservanc\w+|land trust|foundation|society|museum|wildlife|nature|greenway|audubon)\b")


def not_public(owner):
    """Whether an owner filed as a government is a club, an association or a firm by its own name ("EMPORIUM COUNTRY CLUB INC")."""
    o = owner if isinstance(owner, str) else ""
    return bool(FIRM.search(o)) and not BODY.search(o) and not GOOD.search(o) and not publicowner.is_public(o)


def club(unit):
    """Whether a holding is a sports or members' club by its name ("Aronimink Swim Club"; not "Civic Club Playground")."""
    return isinstance(unit, str) and bool(CLUB.search(unit.strip())) and not golf(unit) and not re.match(r"(?i)(?:former|old)\b", unit)


def golf(unit):
    return isinstance(unit, str) and bool(GOLF.search(unit.strip())) and not re.search(r"(?i)\bdis[ck] golf\b", unit)


# ---- names as a card writes them ----
KEEP = {"LLC", "LLP", "LP", "INC", "LTD", "II", "III", "IV", "USA", "US", "DEEP", "DEP", "DNR", "DCNR", "DCR", "DEC", "DEM", "USDA", "NRCS",
        "TVA", "TWRA", "TNC", "VOF", "VHCB", "WADNR", "WDFW", "SPRC", "RIDEM", "HOA", "WMA", "WLA", "YMCA", "YWCA", "BSA", "VFW", "PA", "CA",
        "VA", "GA", "WA", "OR", "ID", "RI", "DE", "MA", "AK", "VAAFM", "SE", "NE", "PECO", "UVM", "UGI"}
SMALL = {"OF", "THE", "AND", "FOR", "IN", "AT", "ON", "TO", "BY", "A"}
UNITS = r"city|town|township|borough|village|county|state|commonwealth|municipality"
INVERTED = re.compile(rf"(?i)^(.+?)(?:\s*,\s*|\s+)(?:the\s+)?({UNITS}) of(?: the)?(?:\s*-\s*(.+))?$")
STATE_FULL = {"CT": "Connecticut", "PA": "Pennsylvania", "VT": "Vermont", "VA": "Virginia", "WV": "West Virginia", "DE": "Delaware",
              "RI": "Rhode Island", "MA": "Massachusetts", "MD": "Maryland", "NJ": "New Jersey", "NC": "North Carolina",
              "SC": "South Carolina", "GA": "Georgia", "TN": "Tennessee", "NY": "New York", "OR": "Oregon", "WA": "Washington",
              "CA": "California", "ID": "Idaho", "WY": "Wyoming", "NH": "New Hampshire", "ME": "Maine"}
OFFICES = r"Dep\w*|Division|Div|Bureau|Agency|Fish|Game|Historical|Wildlife|Forests?|State Parks|Commission"


def pretty(n):
    """A name written in capitals, as a name is written ("CITY OF HOOD RIVER"); any other as it is."""
    if n.upper() != n or not re.search(r"[A-Z]{4}", n):
        return n

    def word(m):
        w = m.group(0)
        if w in KEEP or (len(w) > 1 and not re.search(r"[AEIOUY]", w)):
            return w
        if w in SMALL and m.start() > 0:
            return w.lower()
        return re.sub(r"^Mc([a-z])", lambda k: "Mc" + k.group(1).upper(), w.capitalize())
    return re.sub(r"[A-Z]+(?:'[A-Z]+)?", word, n)


def owner_name(x, state=""):
    """An owner's, a manager's or a holder's name as a card writes it: "THOMPSON, TOWN OF" -> "Town of Thompson"; "Los Angeles - Department
    of Parks and Recreation, County of" -> "County of Los Angeles, Department of Parks and Recreation"; "VA Dept of Forestry" -> "Virginia
    Department of Forestry"; "Berks County, PA" -> "Berks County" on a holding in Pennsylvania."""
    n = pretty(re.sub(r"\s+", " ", str(x or "")).strip(" ,;"))
    m = INVERTED.match(n)
    if m and not re.search(rf"(?i)^(?:{UNITS}) of\b", n):
        place, dept = (m.group(1).split(" - ", 1) + [""])[:2]
        head = place if re.search(rf"(?i)\b{m.group(2)}\b", place) and m.group(2).lower() == "county" else f"{m.group(2).capitalize()} of {place}"
        n = head + "".join(f", {d}" for d in (dept, m.group(3)) if d)
    m = re.match(rf"([A-Z]{{2}}) (?={OFFICES})", n)
    if m and m.group(1) in STATE_FULL:
        n = f"{STATE_FULL[m.group(1)]} {n[3:]}"
    n = re.sub(r"\bDept\b\.?", "Department", n)
    if state and re.search(rf"(?i)\b(?:county|city|town|township|borough|board), {state}$", n):
        n = n[:-4]
    return n


# a name that names no one, beside 11c_land.py's GENERIC: a kind of owner, not an owner
NO_ONE = re.compile(r"(?i)^(?:land trusts?|county ?/ ?local government|local(?: government)?|joint(?: ownership|-use)?|joint owners|multiple owners|public|"
                    r"unknown .*|unnamed(?: site)?|a (?:non-profit|city or town|county|local government|federal agency)|u\.?s\.? federal government|government|municipal|e)$")
# an office that runs land from afar isn't the name of a piece of it
OFFICE_UNIT = re.compile(r"(?i)\bfield office\b|\bdistrict office\b|\bregional office\b")
# a record filed as owned land whose own name says it is a right on somebody else's ("NC Land and Water Fund Conservation Agreement")
RIGHT_ON = re.compile(r"(?i)\b(?:easements?|conservation agreement|deed restrict\w*|preservation restriction)\b")
# an easement's owner field that only says the kind of its holder ("STAT", "JNT", "Local"): PAD-US has no owner there
TYPE_WORD = re.compile(r"(?i)^(?:stat|state|loc|local|jnt|joint|fed|federal|us|dist|ngo|pvt|private|trib|unk|unkl|unknown|none|"
                       r"non-?governmental organization|(?:city|county|state|federal|local|joint|other|unknown)\b.*\b(?:land|government|ownership|owner)|joint owners?)?$")
OWNED_BY = re.compile(r"(?i)\s*\(owned by ([^)]+)\)")


def unit_name(x):
    """A holding's name as a card writes it, and the owner it gives itself: ("Yale-Myers Forest", "Yale University")."""
    n = re.sub(r"\s+", " ", str(x or "")).strip()
    if OFFICE_UNIT.search(n):
        return "", ""
    m = OWNED_BY.search(n)
    return (pretty(OWNED_BY.sub("", n).strip()) if m else pretty(n)), (m.group(1).strip() if m else "")


# ---- two sources' words on one piece ----
ORDER = {"XA": 0, "RA": 1, "OA": 2, "UK": 3}


def careful(said):
    """What one piece says of its access, from [(code, source), ...], the holding's own words first, then what other official records of the same
    ground say. Returns (code, source, other): the more careful of the codes that say anything, whose it is, and (code, source) of a record
    that says something else, or None. A record that says nothing (UK) never outvotes one that does."""
    says = [s for s in said if s[0] in ("XA", "RA", "OA")]
    if not says:
        return "UK", (said[0][1] if said else None), None
    best = min(says, key=lambda s: ORDER[s[0]])
    other = next((s for s in says if s[0] != best[0]), None)
    return best[0], best[1], other


def unit_key(name, owner):
    """Two records' spellings of one holding under one owner: "Airline State Park Trail (North Trail)" and "... (Northern Section)" stay two."""
    n = re.sub(r"[^a-z0-9]+", " ", str(name or "").lower()).strip()
    return (n, re.sub(r"[^a-z0-9]+", " ", str(owner or "").lower()).strip()) if n else None


def owns_under(own_type, owner, holder, holder_type, des=None):
    """Does an easement's record name a public body, a tribe or a land trust as the owner of the land under it? Not by the owner's type
    alone: on most records that is the holder's (a county's farm easement on private land: "JNT", "STAT"), and nobody holds an easement on
    his own land."""
    o = re.sub(r"\s+", " ", owner or "").strip()
    if TYPE_WORD.match(o) or NO_ONE.match(o):
        return False
    key = lambda x: re.sub(r"[^a-z]", "", re.sub(r"(?i)\b(?:us|u\.s\.|usda|the|of|department|dept)\b", "", x or "").lower())
    return not (key(o) == key(holder) or own_type == "FED" and holder_type == "FED")


# what kind of right it is, by PAD-US's designation; an agency's own layer says it itself (accessareas.py, right)
RIGHTS = {"CONE": "a conservation easement", "AGRE": "a farm easement", "FORE": "a forest easement", "HCAE": "a historic easement",
          "RANE": "a ranch easement", "RECE": "a recreation or education easement"}


def right_words(des, said=None):
    """"a conservation easement" only where the record says so, else its own kind, else "an easement"."""
    return said if isinstance(said, str) and said else RIGHTS.get(des if isinstance(des, str) else "", "an easement")


def easement_name(name):
    """The name of an easement as a parcel's card may print it: a place's, never a person's (landnames.py)."""
    return place_name(name) or ""
