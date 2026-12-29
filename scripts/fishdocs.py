"""Fish surveys taken out of documents and files (reports, spreadsheets, old databases), one reviewed table in the
repository: data/fish_surveys_documents.csv (the user, 2026-12-29: "we should be using all of the available data in some
way"). One row is one species in one survey: at one place, in one year. troutdata._documents turns it into the maps' records by the
rules every survey follows; nothing here changes a score.

Columns:
  source_id       the document's own id: the inventory's row it belongs to ("CA-dcf2f886"), with the document's after a slash where the row
                  covers several ("CA-602e6f55/exhibit-e-3fa2c1"), or "new:" and a word of its own. One id is one document (one link):
                  tools/fish_documents.py replaces a document's rows by its id (document_ids)
  water           the stream's or lake's name; state (two letters), county (one, no "County"; may be blank)
  lat, lon        where the survey was, only where its own description fixes it; both blank otherwise, and then
  landmarks       says where in the document's words ("Facht Place"); a row needs a place or landmarks. A row with no place
                  is no survey record on a creek: its species are stored at the water where its name is one water's, and
                  the row is listed in survey_unplaced.csv
  year            the survey's year
  species         one species' name; or "any trout" / "any fish", with found "no", for a survey that found none (a survey
                  with no trout only where its method took every fish: every_fish())
                  ("trout species": trout were found, which kind the document doesn't say)
  count, fish_per_mile    numbers, blank where the document gives none
  wild_or_stocked wild, stocked, or blank (the document doesn't say)
  found           yes or no. No beside a species' name speaks for that species alone, never for trout
  method          electrofishing, snorkel, DNA, trap, creel ... ("DNA" is no survey of fish: a line of its own on the card)
  surveyor        the agency or company, never a person
  title, link, page       the document, its https address, the page or table the row is from
  how_placed      how lat and lon were found; required beside them

read() refuses a table with a bad row and says which (problems())."""
import hashlib
import re
import pandas as pd
from config import ROOT

TABLE = f"{ROOT}/data/fish_surveys_documents.csv"
COLS = ["source_id", "water", "state", "county", "lat", "lon", "landmarks", "year", "species", "count", "fish_per_mile",
        "wild_or_stocked", "found", "method", "surveyor", "title", "link", "page", "how_placed"]
NUMBERS = ["lat", "lon", "year", "count", "fish_per_mile"]
ANY = {"any trout", "any fish"}
KEY = ["source_id", "water", "lat", "lon", "landmarks", "year", "species", "wild_or_stocked", "found", "method"]


def _of_link(link):
    """A document's own words for an id, from its link alone: the file's name and six letters of the link's hash."""
    word = re.sub(r"[^a-z0-9]+", "-", re.sub(r"\.\w{2,4}$", "", str(link).rstrip("/").split("/")[-1]).lower()).strip("-")[-24:].strip("-")
    return f"{word}-{hashlib.sha1(str(link).encode()).hexdigest()[:6]}"


def document_ids(t):
    """t's source_id with an id a document: an id that stands for several documents (links) gets each one's own after a slash, and
    "new", a file's word for a document the inventory does not know, becomes "new:" and the document's own (23 documents had
    shared it, and a join of one would have deleted the others' rows; 2026-12-29)."""
    row, own = t.source_id.str.split("/").str[0], t.link.map({x: _of_link(x) for x in t.link.unique()})
    many = t.link.groupby(row).transform("nunique").gt(1) | t.source_id.str.contains("/").groupby(row).transform("any")
    return ("new:" + own).where(row.eq("new"), t.source_id.where(~many, row + "/" + own))


def problems(t):
    """What is wrong with a table's rows, as "row 12: ..." (the file's line numbers); [] when nothing is."""
    miss, extra = [c for c in COLS if c not in t], [c for c in t if c not in COLS]
    if miss or extra:
        return [f"columns missing {miss}, unknown {extra}"]
    out = []
    num = {c: pd.to_numeric(t[c].replace("", None), errors="coerce") for c in NUMBERS}
    def bad(mask, why):
        out.extend((i, f"row {i + 2}: {why}") for i in t.index[mask])
    for c in NUMBERS:
        bad(num[c].isna() & t[c].ne(""), f"{c} is no number")
    for c in ("source_id", "water", "species", "surveyor", "title"):
        bad(t[c].eq(""), f"no {c}")
    bad(t.source_id.eq("new") | t.link.groupby(t.source_id).transform("nunique").gt(1), "a source_id that is not one document's own (document_ids)")
    bad(~t.state.str.fullmatch(r"[A-Z]{2}"), "state is not two letters")
    bad(~num["year"].between(1850, pd.Timestamp.today().year), "no year, or one that can't be")
    placed = num["lat"].notna() & num["lon"].notna()
    bad(num["lat"].notna() != num["lon"].notna(), "lat or lon alone")
    bad(placed & ~(num["lat"].between(17, 72) & num["lon"].between(-180, -64)), "lat, lon outside the United States")
    bad(placed & t.how_placed.eq(""), "a place without how_placed")
    bad(~placed & t.landmarks.eq(""), "neither a place nor landmarks")
    bad(~t.found.isin(["yes", "no"]), "found is neither yes nor no")
    bad(~t.wild_or_stocked.isin(["", "wild", "stocked"]), "wild_or_stocked is not wild, stocked or blank")
    bad(t.species.str.lower().isin(ANY) & t.found.ne("no"), "any trout / any fish is only for a survey that found none")
    bad(t.species.str.contains(r"[,/;&]| and "), "more than one species")
    bad((num["count"] > 0) & t.found.eq("no"), "a count beside found no")
    bad(~t.link.str.fullmatch(r"https://\S+"), "link is no https address")
    bad(t.duplicated(KEY, keep="first"), "the same survey and species twice")
    for c in ("title", "surveyor"):
        bad(t[c].map(without_authors).ne(t[c]), f"{c} names a document's authors")
    return [w for _, w in sorted(out)]


def read(path=TABLE):
    """The table, its numbers as numbers (NaN where blank), its words as text ("" where blank)."""
    t = pd.read_csv(path, dtype=str, keep_default_na=False)
    t = t.apply(lambda c: c.str.strip())
    why = problems(t)
    if why:
        raise ValueError(f"{path}: " + "; ".join(why[:12]) + (f" ... ({len(why)} in all)" if len(why) > 12 else ""))
    for c in NUMBERS:
        t[c] = pd.to_numeric(t[c].replace("", None), errors="coerce")
    return t


def rank(method):
    """How good a method's evidence is, the best first, where one place and year has several (the user's order,
    2026-12-29): 0 an estimate from two or more electrofishing passes, 1 another estimate (mark-recapture) or several passes, 2 one pass
    or electrofishing not further told, 3 a snorkel count, 4 another method or none told, 5 fish seen."""
    m = re.sub(r"\([^)]*\)", "", str(method)).lower()
    if "electrofish" in m:
        more = re.search(r"\bmulti-pass|\bpasses\b|\b(?:[2-9]|two|three|four|five)-pass", m) is not None
        return 0 if more and "estimate" in m else 1 if more or "estimate" in m else 2
    if re.search(r"mark-recapture|mark and recapture|population estimate|^(?:the plan's )?estimate\b", m):
        return 1
    return 3 if "snorkel" in m else 5 if re.search(r"\bseen\b|\blooked for\b|\bcamera\b|\bvisual\b", m) else 4


def every_fish(method):
    """Whether a method took every fish at its site, so that "any trout: no" is a survey with no trout: electrofishing,
    seining, poisoning, or a sample said to be of all fish. A count by eye, a trap, angling, tagging or a count of redds
    misses fish: its "no" is a line on the card (dna_none), never "no trout found"."""
    m = str(method).lower()
    if re.search(r"electrofish|\bsein(?:e|ing)\b|rotenone|poison", m):
        return True
    return not re.search(r"snorkel|\bseen\b|looked for|camera|visual|\bby eye\b|sonar|hook and line|angl|\btrap|redd|tagg|\bDNA\b", m, re.I) \
        and bool(re.search(r"\b(?:all|every) (?:fish|species)\b|\bfish (?:population |community )?(?:survey|sampl)|\bfish community|\bfish inventory|community sample", m))


_SAID = (r"(?:an? )?(?:fall |spring )?estimate|all sizes|from .*|no (?:fish|trout)\b.*|all (?:species|fish(?: caught)?)|kinds only|no count\b.*|not an estimate"
         r"|(?:every fish recorded: )?\d+ (?:other )?kinds?(?: of fish)?|every fish recorded|the surveys behind .*|.* found")


def says(method, species):
    """A method's words for the card: (its name, what else must be known about its numbers, as a list). The numbers read as
    counts of every trout unless something is said ("trout over 6 in only", "brown and rainbow trout together"), so
    "all sizes", "all species", "estimate", "no count", "no fish caught" (the card says so itself), the unit a figure was worked out
    from ("from fish per 100 m"), figures by metric area ("3.0 per 100 m2") and what stands in brackets are left in the
    table. The species filter reads the kinds a card's words name (troutspecies.named): a part naming a
    trout not among the survey's own species is left out too."""
    import troutspecies
    m = re.sub(r"\s*\([^)]*\)", "", str(method)).strip()
    m = re.sub(r"(?i)^the (?:park|state|agency|plan|report)'s ", "", m)
    m = re.sub(r"\b(brook|brown|rainbow), (?=[^;]*\btogether)", "\\1\0", m)      # ("brown, rainbow and brook trout together": one part)
    gear = re.match(r"(?:(?!electrofish)[^;:])*?, [^;:,]*electrofishing", m)          # ("nets, traps and electrofishing": one name)
    if gear and "electrofish" not in m.split(",")[0] and "snorkel" not in m.split(",")[0]:
        m = gear.group().replace(", ", "\0") + m[gear.end():]
    m = re.sub(r"\b([A-Z][a-z]+ \d{1,2}), (?=\d{4}\b)", "\\1\0", m)       # (a date, "July 15, 2021", and ", which found none" are one part)
    first, *more = [x.strip().replace("\0", ", ") for x in re.split(r"[;,]\s+(?!which\b)", m)] if m else ["survey"]
    if ": " in first:           # ("one-pass electrofishing of 300 ft: fish caught": what follows is about its numbers)
        first, rest = first.split(": ", 1)
        more = [rest] + more
    more = [re.sub(r":\s.*\bper 100 m2?$", "", x) for x in more]
    more = [re.sub(r": no (?:fish|trout)$", "", x) for x in more]
    own = set().union(*(troutspecies.named(x) for x in species)) if len(species) else set()
    out = [re.sub(r"^estimate of (?:the )?", "", x) for x in more if not re.fullmatch(_SAID, x) and not re.search(r"\d ?(?:m2|m|km|cm|ha)\b", x)]
    return first or "survey", [x for x in dict.fromkeys(out) if x and troutspecies.named(x) <= own]


def is_sighting(method):
    """Whether fish were only seen, by people there for something else or from the bank ("fish seen during a frog survey"):
    a sighting, no survey of fish (one by eye, "visual survey", or a snorkel count is one)."""
    m = str(method).lower()
    return bool(re.search(r"\bseen\b|\bby eye\b|\blooked for\b", m)) and not re.search(
        r"electrofish|snorkel|\bsein|\bnets?\b|\btrap|hook and line|\brod\b|redd|spawning|visual survey|camera|field survey|survey crew|fish survey|shocker|\btagged\b|by hand", m)


def is_passing(method):
    """Whether the fish were taken or counted on their way past, by a trap, a weir, a ladder or a camera, or as adults come to spawn:
    for steelhead, fish of the sea."""
    m = str(method).lower()
    return "electrofish" not in m and bool(re.search(r"\btrap|\bweir\b|\bladders?\b|camera|sonar|\bfish going up\b|\badults?\b|\bredds?\b|\bsmolts?\b|to sea\b", m))


def is_list(method):
    """Whether a row is from a list of waters and what lives in them, no survey ("the park's list of brook trout water", a
    biologist's account of a creek), or tells of a survey whose year nobody gives: a line on the card with the document's
    year; no year of trout found, no survey."""
    return bool(re.search(r"(?i)\b(?:check)?list of|\bknown to live\b|\bnamed for comparison\b|\bclosed to fishing\b|\bno survey\b(?! date or place given$)|\baccount\b|\bon the national park's map\b|\bpublished in that year\b|^present\b(?!.*\bsurvey)", str(method)))


_MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December|Spring|Summer|Fall|Autumn|Winter"
_AUTHOR = rf"(?!(?:{_MONTHS})\b)[A-Z][a-z][A-Za-z'-]*"
_CITED = rf"{_AUTHOR}(?:, {_AUTHOR})*(?:,? and [A-Z][a-z][A-Za-z'-]*)?(?: and others| et al\.?)?"


def agency(text):
    """A surveyor's name without how or when it surveyed: "U.S. Geological Survey, mark-recapture electrofishing each fall"."""
    text = re.sub(r",\s(?:[^,]*\b(?:electrofish\w*|surveyed|snorkel\w*|hook and line)\b|\d).*$", "", without_authors(text))
    text = re.sub(r"(\bUniversity\b[^()]*) \([A-Z][a-z]+\)", r"\1", text)           # (whose study it was)
    return re.sub(r"^distribution study, | (?:redd surveys?|study)$", "", text)


def without_authors(text):
    """A title or surveyor without the authors cited in it: "(Goetz, 1997)" is "(1997)", "(Lennon and Parker)" goes. No
    people's names stand in the table."""
    text = re.sub(rf"\s*\((?:{_CITED},? \d{{4}}[a-z]?, )*(?:{_CITED}),? (\d{{4}})[a-z]?\)", r" (\1)", str(text))
    return re.sub(rf"\s*\({_AUTHOR}(?:, {_AUTHOR})*(?:,? and [A-Z][a-z][A-Za-z'-]*|, {_AUTHOR})\)", "", text)


# agencies' names as the cards write them (a phone's width: "California Dept. of Fish and Wildlife, Heritage and Wild Trout Program
# electrofishing 2013" took two lines before its first fish); the table keeps the name in full
_DEPT = r"Dep(?:t\.|artment) of "
_SHORT = [(rf"California {_DEPT}Fish and (?:Game|Wildlife)", "CDFW"), (rf"California {_DEPT}Water Resources", "California DWR"),
          (rf"Oregon {_DEPT}Fish and Wildlife", "ODFW"), (rf"Washington {_DEPT}Fish and Wildlife", "WDFW"),
          (rf"Idaho (?:{_DEPT})?Fish and Game", "IDFG"), (r"Wyoming Game and Fish(?: Dep(?:t\.|artment))?", "WGFD"),
          (r"Pennsylvania Fish and Boat Commission", "PFBC"), (r"North Carolina Wildlife Resources Commission", "NCWRC"),
          (rf"Virginia {_DEPT}Game and Inland Fisheries", "Virginia DGIF"), (r"Vermont Fish (?:and|&) Wildlife Department", "VT Fish & Wildlife"),
          (r"(?:U\.S\. )?Fish and Wildlife Service", "USFWS"), (r"(?:U\.S\. )?Forest Service", "USFS"), (r"U\.S\. Geological Survey", "USGS"),
          (r"(?:U\.S\. )?National Park Service", "NPS"), (r"Tennessee Valley Authority", "TVA"),
          (r"Tennessee Wildlife Resources Agency", "TWRA"), (r"Susquehanna River Basin Commission", "SRBC"),
          (rf"Pennsylvania {_DEPT}Environmental Protection", "PA DEP"), (rf"West Virginia {_DEPT}Environmental Protection", "WVDEP"),
          (rf"West Virginia {_DEPT}Natural Resources", "WVDNR"), (rf"Georgia (?:{_DEPT}Natural Resources|DNR)", "GA DNR")]


def short(who):
    """A surveyor's name as the card writes it: an agency by its usual letters, without the office that did the work."""
    who = who.replace("United States ", "U.S. ")
    for name, letters in _SHORT:
        who = re.sub(rf"(?:\bthe )?\b{name}", letters, who)
    return re.sub(r"\b(CDFW|ODFW|WDFW|USFWS|USFS|USGS|NPS|GA DNR), [^,;()]*\b(?:Program|Region|Center|Network|District|Division|Section|[Oo]ffice)$", r"\1", who)


def told_once(t):
    """The rows of t (a table as read as text) that tell again, from another document, of a survey a row beside them holds:
    the same water, year, species and answer within 0.3 miles by the same kind of gear, an agency in both, and no count
    or the same one. The row with the count stays; else the first. Two surveyors' rows, or two counts, are two surveys."""
    import numpy as np
    gear = lambda m: (re.search(r"electrofish|snorkel|sein|trap|redd|gene|DNA|list|map", m, re.I) or [""])[0].lower()
    who = lambda s: {x for x in re.split(r"\s*(?:,|;|\band\b|\bwith\b|\bfor\b|\(|\)|\bsurveys\b|\bstudy crew\b)\s*", short(s)) if x}
    x = t[t.lat.ne("")]
    x = x.assign(_w=x.water.str.lower().str.replace(r"\(.*?\)", "", regex=True).str.strip(), _m=x.method.map(gear))
    drop = []
    for _, g in x.groupby(["_w", "year", "species", "found", "_m"]):
        if g.source_id.nunique() < 2:
            continue
        kept = []
        for i, r in sorted(g.iterrows(), key=lambda k: k[1]["count"] == ""):
            la, lo = float(r.lat), float(r.lon)
            again = any(q.source_id != r.source_id and r["count"] in ("", q["count"]) and who(q.surveyor) & who(r.surveyor)
                        and np.hypot((la - float(q.lat)) * 69.1, (lo - float(q.lon)) * 69.1 * np.cos(np.radians(la))) <= 0.3 for q in kept)
            drop.append(i) if again else kept.append(r)
    return sorted(drop)


def is_dna(method):
    return bool(re.search(r"(?i)\bDNA\b", str(method)))
