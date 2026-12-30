"""Which trout species a trout record, a designated trout water or a lake's fish list names, for the maps' species
filter (the user, 2026-11-25: a "Species" choice beside the fish score and the drainage; "never imply a species the data
doesn't name"; 2026-11-30: "if graying exist in any of the lakes or streams put them as a filter here": Arctic grayling,
which Wyoming lists in a Jackson lake, joined the five).

named(text) reads the words the pipeline already writes and the popups show: a record's label (troutdata.py, CDFW's
surveys and iNaturalist's sightings in 11_context.py) or a water's designation. A species counts only where the text
names it:
  - "<kind> trout", one kind or a list of them: "wild brook trout (51)", "brown trout, rainbow trout",
    "rainbow, brook and brown trout", "(mixed brook/brown trout)", "(brook, rainbow trout)", "Coastal Rainbow Trout",
    "snake river fine-spotted cutthroat trout", "lake trout";
  - cutthroat by itself: Wyoming's "snake river cutthroat", "Native Snake River Cutthroat water"; grayling by itself
    (Wyoming's lake list: "Grayling");
  - counts before the kind (Pennsylvania's stocking: "(450 brown, 2,050 rainbow, 20 golden)");
  - Vermont's stocking codes: BKT, BNT, RBT, LAT (and BRT);
  - a scientific name, where iNaturalist gave no common one ("oncorhynchus mykiss irideus").
Not counted: a hybrid ("tiger trout", "splake", a cutbow), and Pennsylvania's "golden" (golden rainbow trout) as
anything but rainbow; steelhead, golden trout, bull trout, whitefish and salmon are none of the six (since 2026-12-02
each is its own species: below). "trout" alone
("stocked with trout") names no species. A water a source lists for wild brook trout (troutdata.py's wild_brook: a brook
trout patch, Vermont's catchments with wild brook trout or mixed wild trout) names brook trout: 11_context.py adds it.

All salmonids (the user, 2026-12-02: "yes add dolly Varden and Arctic char and add salmon, add salmon to all of the
other locations too if they have them", then "i want all all salmonids and char, including but not limited to ..."; the
user's answers: golden trout and steelhead their own choices, runs as kinds, brook and lake trout under Char, whitefish one
choice with its species as kinds and cisco its own): golden, steelhead, Gila, Apache and Mexican golden trout, bull
trout, Dolly Varden, Arctic char, Chinook, coho, sockeye, kokanee, pink, chum and Atlantic salmon, whitefish and cisco
joined the six (ADDED), read the same way, by their words or scientific names (_WORDS, _SCI):
  - golden trout is its own species here, not a rainbow (Pennsylvania's "golden rainbow" is a rainbow; Mexico's golden
    trout is mexgolden); redband trout is a rainbow; steelhead is not read as rainbow, nor rainbow as steelhead:
    iNaturalist and GBIF can't tell the two apart;
  - Oncorhynchus nerka is one species with a sea-run form (sockeye) and a lake form (kokanee): with neither word beside
    it, it reads as named()'s `nerka` (the caller's choice: 11_context.py and maplakes.py read sockeye where a water a
    source lists for sockeye is near, kokanee elsewhere).
A stream's or a place's name never counts ("Salmon River", "Chinook Creek", "Golden Trout Creek": a word followed by a
water's kind is a name), "salmon" alone names none, and "dolly varden" doesn't where the same text says bull trout
(Washington's SWIFD lists "Dolly Varden/ Bull Trout" together, and in Washington they are bull trout).
Kinds (KINDS, kinds()): the subspecies, the runs and the whitefish species a text names ("Snake River cutthroat",
"McCloud River redband trout", "spring Chinook", "mountain whitefish"), each under its species; named(with_kinds=True)
gives them too. A kind is only ever read from the words or the scientific name: never from where the water is.
None of these changes a score: they are for the species filter and the popups' "Species" line only.
"""
import re

# the maps' choices: the six of 2026-11-25/30 first (their order in the strings 11_context.py writes), then the rest
SPECIES = ("brook", "brown", "rainbow", "cutthroat", "lake", "grayling",
           "golden", "steelhead", "gila", "apache", "mexgolden", "bull", "dolly", "arcticchar",
           "chinook", "coho", "sockeye", "kokanee", "pink", "chum", "atlantic", "whitefish", "cisco")
# the filter's groups, in the order shown (map_filter.js: one row of buttons each)
GROUPS = (("Trout", ("rainbow", "golden", "steelhead", "cutthroat", "brown", "gila", "apache", "mexgolden")),
          ("Char", ("brook", "lake", "bull", "dolly", "arcticchar")),
          ("Salmon", ("chinook", "coho", "sockeye", "kokanee", "pink", "chum", "atlantic")),
          ("Grayling, whitefish", ("grayling", "whitefish", "cisco")))
# a museum's or a survey's record of one of these counts from this year on (an undated one not at all): the 1870s
# Chinook and bull trout of the McCloud, caught before Shasta Dam, say nothing of the river today (2026-12-02)
RECORDS_SINCE = 1990
# The species the map, popups, filters and scores read: the salmonids (trout, char, salmon, grayling, whitefish, cisco).
# Readers store every fish species they see (11_context.py's fish_evidence.gpkg); what is drawn or scored goes through
# SHOWN (the user, 2026-12-03: "i only want these and char in my map but still collect data on all fish if we want to
# change in the future"; docs/data-coverage-playbook.md, section 8). Widening the map later: SHOWN, or SPECIES, CODE
# and GROUPS, in this one file
SHOWN = frozenset(SPECIES)
ADDED = SPECIES[6:]     # the species added on 2026-12-02 (salmon, steelhead, char, golden trout, whitefish ...)
NAMES = {"brook": "brook trout", "brown": "brown trout", "rainbow": "rainbow trout", "cutthroat": "cutthroat trout",
         "lake": "lake trout", "grayling": "grayling", "golden": "golden trout", "steelhead": "steelhead",
         "gila": "Gila trout", "apache": "Apache trout", "mexgolden": "Mexican golden trout", "bull": "bull trout",
         "dolly": "Dolly Varden", "arcticchar": "Arctic char", "chinook": "Chinook salmon", "coho": "coho salmon",
         "sockeye": "sockeye salmon", "kokanee": "kokanee", "pink": "pink salmon", "chum": "chum salmon",
         "atlantic": "Atlantic salmon", "whitefish": "whitefish", "cisco": "cisco"}
# the pages' "sp": one letter each, unique ignoring case (a capital where a record names the species, the small letter
# where a designated water does). M, V and Z are free
CODE = {"brook": "B", "brown": "N", "rainbow": "R", "cutthroat": "C", "lake": "L", "grayling": "G", "golden": "F",
        "steelhead": "S", "gila": "I", "apache": "J", "mexgolden": "X", "bull": "T", "dolly": "D", "arcticchar": "H",
        "chinook": "K", "coho": "O", "sockeye": "Y", "kokanee": "E", "pink": "P", "chum": "U", "atlantic": "A",
        "whitefish": "W", "cisco": "Q"}
assert len({c.upper() for c in CODE.values()}) == len(CODE) == len(SPECIES) == len(NAMES)
assert sorted(x for _, g in GROUPS for x in g) == sorted(SPECIES)

# a word followed by a water's or a place's kind is a name ("Salmon River", "Chinook Creek", "Golden Trout Creek")
_NOT_NAME = r"(?!\s+(?:creek|river|brook|lake|lakes|pond|reservoir|run|fork|branch|bay|falls|hole|slough|canyon|" \
            r"springs?|cr|ck|r|trail|campground|park|road|rd|pass|peak|mountain|mtn|ridge|island|meadows?|basin|" \
            r"wilderness|camp)\b)"
_KIND = r"(?:brook|brown|rainbow|cutthroat|lake|tiger|golden|bull|redband|gila|apache)"
_LIST = re.compile(rf"(?i)\b({_KIND}(?:\s*(?:,|/|&|\band\b|\bor\b)\s*{_KIND})*)\s+trout\b{_NOT_NAME}")
_LIST_SP = {"redband": "rainbow"}          # the list words that name another key; tiger (a hybrid) names none
_COUNTED = re.compile(r"(?i)\b\d[\d,]*\s+(brook|brown|rainbow|lake)\b(?!\s+trout)")
_CUTT = re.compile(r"(?i)\bcutthroat\b")
_GRAY = re.compile(r"(?i)\bgrayling\b")
_VT = {"BKT": "brook", "BNT": "brown", "BRT": "brown", "RBT": "rainbow", "LAT": "lake", "LLS": "atlantic"}
_VT_RE = re.compile(r"\b(BKT|BNT|BRT|RBT|LAT|LLS)\b")
_SCI = {"salvelinus fontinalis": "brook", "salmo trutta": "brown", "oncorhynchus mykiss": "rainbow",
        "oncorhynchus clarkii": "cutthroat", "oncorhynchus clarki": "cutthroat", "oncorhynchus virginalis": "cutthroat",
        "oncorhynchus lewisi": "cutthroat", "oncorhynchus henshawi": "cutthroat", "oncorhynchus bouvieri": "cutthroat",
        "oncorhynchus stomias": "cutthroat", "oncorhynchus pleuriticus": "cutthroat", "oncorhynchus utah": "cutthroat",
        "oncorhynchus mykiss aguabonita": "golden", "oncorhynchus aguabonita": "golden",
        "oncorhynchus mykiss whitei": "golden", "oncorhynchus gilae apache": "apache", "oncorhynchus apache": "apache",
        "oncorhynchus gilae": "gila", "oncorhynchus chrysogaster": "mexgolden",
        "salvelinus namaycush": "lake", "salvelinus confluentus": "bull", "thymallus arcticus": "grayling",
        "salvelinus malma": "dolly", "salvelinus alpinus": "arcticchar", "oncorhynchus tshawytscha": "chinook",
        "oncorhynchus kisutch": "coho", "oncorhynchus gorbuscha": "pink", "oncorhynchus keta": "chum",
        "salmo salar": "atlantic", "oncorhynchus nerka": "nerka",
        "prosopium williamsoni": "whitefish", "prosopium cylindraceum": "whitefish", "prosopium coulterii": "whitefish",
        "prosopium abyssicola": "whitefish", "prosopium spilonotus": "whitefish", "coregonus clupeaformis": "whitefish",
        "coregonus pidschian": "whitefish",
        "prosopium gemmifer": "cisco", "coregonus artedi": "cisco"}
# the longest name first: a subspecies ("oncorhynchus mykiss aguabonita") before its species
_SCI_RE = re.compile(r"(?i)\b(" + "|".join(sorted(_SCI, key=len, reverse=True)) + r")\b")
_WORDS = (("chinook", r"chinook(?:\s+salmon)?|king\s+salmon"), ("coho", r"coho(?:\s+salmon)?|silver\s+salmon"),
          ("sockeye", r"sockeye(?:\s+salmon)?|red\s+salmon"), ("kokanee", r"kokanee(?:\s+salmon)?"),
          ("pink", r"pink\s+salmon|humpback\s+salmon"), ("chum", r"chum(?:\s+salmon)?|dog\s+salmon"),
          ("atlantic", r"atlantic\s+salmon|landlocked\s+(?:atlantic\s+)?salmon"),
          ("steelhead", r"steelhead(?:\s+trout)?"), ("dolly", r"dolly\s+varden"),
          ("arcticchar", r"arctic\s+charr?|sunapee\s+trout|taranets\s+charr?"),
          ("mexgolden", r"mexican\s+golden\s+trout"), ("whitefish", r"whitefish"), ("cisco", r"ciscoe?s?"))
_SALMON_RE = [(k, re.compile(rf"(?i)\b(?:{w})\b{_NOT_NAME}")) for k, w in _WORDS]
_BULL = re.compile(r"(?i)\bbull\s+trout\b")
_GOLDEN_RAINBOW = re.compile(r"(?i)\bgolden\s+rainbow\b")     # Pennsylvania's and Virginia's stocked golden rainbows
_EAGLE_LAKE = re.compile(r"(?i)\beagle\s+lake\s+trout\b")       # California's Eagle Lake trout: a rainbow, not a lake trout


# ---- kinds: the subspecies, runs and the species within a group the data names (the user, 2026-12-02: "all salmonids
# and char, including but not limited to ..."; a kind gets a choice only where a source on the map names it, and none is
# implied by a range). id: (its species, the name the popups show, its scientific name, the words that name it)
KINDS = {
    "cri": ("rainbow", "coastal rainbow", "O. mykiss irideus", r"coast(?:al)?\s+rainbow|mykiss\s+irideus"),
    "rbc": ("rainbow", "Columbia River redband", "O. mykiss gairdneri", r"columbia(?:\s+river)?\s+(?:basin\s+)?redband|mykiss\s+gairdneri"),
    "rbg": ("rainbow", "Great Basin redband", "O. mykiss newberrii", r"great\s+basin\s+redband|mykiss\s+newberrii"),
    "rbs": ("rainbow", "McCloud River (Sacramento) redband", "O. mykiss stonei",
            r"(?:mccloud|sacramento)(?:\s+river)?\s+redband|mykiss\s+stonei"),
    "rbh": ("rainbow", "Sheepheaven redband", "O. mykiss ssp.", r"sheepheaven\s+(?:creek\s+)?redband"),
    "elr": ("rainbow", "Eagle Lake rainbow", "O. mykiss aquilarum", r"eagle\s+lake\s+(?:rainbow\s+)?trout|mykiss\s+aquilarum"),
    "krr": ("rainbow", "Kern River rainbow", "O. mykiss gilberti", r"kern\s+river\s+rainbow|mykiss\s+gilberti"),
    "rbd": ("rainbow", "redband", "O. mykiss ssp.", r"redband"),
    "mxr": ("rainbow", "rainbow trout of Mexico", "O. mykiss ssp.", r"rainbow\s+trout\s+of\s+mexico|mexican\s+rainbow"),
    "gsk": ("golden", "California golden (South Fork Kern)", "O. mykiss aguabonita",
            r"california\s+golden\s+trout|south\s+fork\s+kern\s+golden|mykiss\s+aguabonita|oncorhynchus\s+aguabonita"),
    "glk": ("golden", "Little Kern golden", "O. mykiss whitei", r"little\s+kern(?:\s+river)?\s+golden|mykiss\s+whitei"),
    "sts": ("steelhead", "summer run", "", r"summer(?:[\s-]+run)?\s+steelhead|steelhead,?\s+summer"),
    "stw": ("steelhead", "winter run", "", r"winter(?:[\s-]+run)?\s+steelhead|steelhead,?\s+winter"),
    "cks": ("chinook", "spring run", "", r"spring(?:[\s-]+run)?\s+chinook"),
    "ckm": ("chinook", "summer run", "", r"summer(?:[\s-]+run)?\s+chinook"),
    "ckf": ("chinook", "fall run", "", r"fall(?:[\s-]+run)?\s+chinook"),
    "ckw": ("chinook", "winter run", "", r"winter(?:[\s-]+run)?\s+chinook"),
    "cct": ("cutthroat", "coastal", "O. clarkii clarkii", r"coast(?:al)?\s+cutthroat|clarkii?\s+clarkii?"),
    "wct": ("cutthroat", "westslope", "O. clarkii lewisi", r"westslope|oncorhynchus\s+(?:clarkii?\s+)?lewisi"),
    "yct": ("cutthroat", "Yellowstone", "O. clarkii bouvieri", r"yellowstone\s+cutthroat|bouvieri"),
    "snc": ("cutthroat", "Snake River finespotted", "O. clarkii behnkei",
            r"snake\s+river\s+(?:fine[\s-]?spotted\s+)?cutthroat|fine[\s-]?spotted\s+cutthroat|behnkei"),
    "bct": ("cutthroat", "Bonneville", "O. clarkii utah", r"bonneville\s+cutthroat|(?:clarkii?|virginalis)\s+utah"),
    "crc": ("cutthroat", "Colorado River", "O. clarkii pleuriticus", r"colorado\s+river\s+cutthroat|pleuriticus"),
    "gbc": ("cutthroat", "greenback", "O. clarkii stomias", r"greenback\s+cutthroat|stomias"),
    "yfc": ("cutthroat", "yellowfin", "O. clarkii macdonaldi", r"yellowfin\s+cutthroat|macdonaldi"),
    # (Oncorhynchus virginalis alone is the Rocky Mountain cutthroat species of the 2022 revision, not Rio Grande's)
    "rgc": ("cutthroat", "Rio Grande", "O. clarkii virginalis", r"rio\s+grande\s+cutthroat|(?:clarkii?|virginalis)\s+virginalis"),
    "lct": ("cutthroat", "Lahontan", "O. clarkii henshawi", r"lahontan\s+cutthroat|henshawi"),
    "pct": ("cutthroat", "Paiute", "O. clarkii seleniris", r"paiute\s+cutthroat|seleniris"),
    "alc": ("cutthroat", "Alvord", "O. clarkii alvordensis", r"alvord\s+cutthroat|alvordensis"),
    "whc": ("cutthroat", "Whitehorse Basin", "O. clarkii ssp.", r"whitehorse(?:\s+basin)?\s+cutthroat"),
    "hct": ("cutthroat", "Humboldt", "O. clarkii ssp.", r"humboldt\s+cutthroat"),
    "tar": ("arcticchar", "Taranets char", "S. alpinus taranetzi", r"taranets|taranetzi"),
    "sun": ("arcticchar", "Sunapee trout", "S. alpinus oquassa", r"sunapee|oquassa"),
    "mwf": ("whitefish", "mountain whitefish", "Prosopium williamsoni", r"mountain\s+whitefish|prosopium\s+williamsoni"),
    "lwf": ("whitefish", "lake whitefish", "Coregonus clupeaformis", r"lake\s+whitefish|coregonus\s+clupeaformis"),
    "blw": ("whitefish", "Bear Lake whitefish", "Prosopium abyssicola", r"bear\s+lake\s+whitefish|prosopium\s+abyssicola"),
    "bwf": ("whitefish", "Bonneville whitefish", "Prosopium spilonotus", r"bonneville\s+whitefish|prosopium\s+spilonotus"),
    "hwf": ("whitefish", "humpback whitefish", "Coregonus pidschian", r"humpback\s+whitefish|coregonus\s+pidschian"),
    "rwf": ("whitefish", "round whitefish", "Prosopium cylindraceum", r"round\s+whitefish|prosopium\s+cylindraceum"),
    "bci": ("cisco", "Bonneville cisco", "Prosopium gemmifer", r"bonneville\s+cisco|prosopium\s+gemmifer"),
}
assert not set(KINDS) & set(SPECIES) and all(len(k) == 3 and v[0] in SPECIES for k, v in KINDS.items())
_KIND_RE = [(k, re.compile(rf"(?i)\b(?:{v[3]})\b")) for k, v in KINDS.items()]
_REDBAND_NAMED = {"rbc", "rbg", "rbs", "rbh"}


def kinds(text):
    """The kinds of KINDS a text names (a set): a subspecies, a run, a whitefish species. A redband the text places
    (Columbia, Great Basin, McCloud, Sheepheaven) is that one, not "redband" as well."""
    if not isinstance(text, str) or not text:
        return set()
    out = {k for k, r in _KIND_RE if r.search(text)}
    if out & _REDBAND_NAMED:
        out.discard("rbd")
    return out


def named(text, nerka="sockeye", with_kinds=False):
    """The species of SPECIES a record's label or a water's designation names (a set; empty when it names none).
    nerka: what Oncorhynchus nerka by its scientific name alone reads as ("sockeye" or "kokanee"; module doc).
    with_kinds: the kinds it names as well (kinds(); each also names its species)."""
    if not isinstance(text, str) or not text:
        return set()
    # a hybrid's cross code names its parents, not its species: Wyoming's "TIGER TROUT (BKT X BNT)" is a tiger trout
    # (2026-12-03); a Temiscamie cross or strain is a brook trout (Wyoming's "BROOK X TEMISCAMIE", "TEMISCAMIE BROOK")
    text = re.sub(r"\(\s*[A-Za-z]{2,4}\s*[xX]\s*[A-Za-z]{2,4}\s*\)", "", text)
    out = {"brook"} if re.search(r"(?i)\btemiscamie\b", text) else set()
    for m in _LIST.finditer(text):
        out |= {_LIST_SP.get(w.lower(), w.lower()) for w in re.findall(rf"(?i){_KIND}", m.group(1))}
    out |= {m.group(1).lower() for m in _COUNTED.finditer(text)}
    if _CUTT.search(text):
        out.add("cutthroat")
    if _GRAY.search(text):
        out.add("grayling")
    out |= {_VT[m.group(1)] for m in _VT_RE.finditer(text)}
    out |= {_SCI[m.group(1).lower()] for m in _SCI_RE.finditer(text)}
    out |= {k for k, r in _SALMON_RE if r.search(text)}
    if "dolly" in out and _BULL.search(text):    # Washington's "Dolly Varden/ Bull Trout": bull trout there
        out.discard("dolly")
    if "mexgolden" in out or _GOLDEN_RAINBOW.search(text) and not re.search(r"(?i)\bgolden\s+trout\b", text):
        out.discard("golden")                    # Mexico's golden trout, or a golden rainbow (a rainbow trout)
    if "lake" in out and _EAGLE_LAKE.search(text) and not re.search(r"(?i)(?<!eagle )\blake\s+trout\b",
                                                                     _EAGLE_LAKE.sub("", text)):
        out.discard("lake")                      # CDFW's "Eagle Lake Trout" (2026-12-02), unless lake trout too
    if "nerka" in out:                           # the scientific name: sockeye or kokanee, unless a word says which
        out.discard("nerka")
        if not out & {"sockeye", "kokanee"}:
            out.add(nerka)
    out &= set(SPECIES)
    if with_kinds:
        k_ = kinds(text)
        out |= k_ | {KINDS[k][0] for k in k_}
    return out


# trout native to each state's streams, in named()'s words
_EAST = ("brook",)
NATIVE = {**{k: _EAST for k in ("ME", "NH", "VT", "MA", "CT", "RI", "NY", "NJ", "PA", "DE", "MD", "VA", "WV", "NC", "SC",
                                "GA", "TN", "KY", "OH", "AL")},
          "CA": ("rainbow", "golden", "cutthroat", "bull"), "OR": ("rainbow", "cutthroat", "bull"),
          "WA": ("rainbow", "cutthroat", "bull"), "ID": ("cutthroat", "rbd", "bull"),
          "WY": ("cutthroat",), "MT": ("cutthroat", "bull"),
          "AK": ("rainbow", "cutthroat", "dolly", "lake", "arcticchar")}


def native(states):
    """The trout and char native to the streams of these states, as named(with_kinds=True) writes them (Idaho's rainbows: the redband alone)."""
    return {w for st in states for w in NATIVE.get(st, ())}


def ordered(spp):
    """Species in the maps' order, then the kinds in KINDS' order."""
    return [s for s in SPECIES if s in spp] + [k for k in KINDS if k in spp]


def shown(text):
    """The species of SHOWN a text names (named()): what the maps may draw from a stored record of any fish."""
    return named(text) & SHOWN
