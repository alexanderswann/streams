"""The card's "Water class" line in plain words. 11_context.py's state_class holds the states' classes as they write them ("Designated use CWF: cold
water fishes (PA DEP Chapter 93)"); no score reads it. The words changed here say the same thing without the code; a class not listed stays as it is."""
import re

SAY = [(re.compile(a), b) for a, b in (
    (r"Cold freshwater habitat, COLD \(Basin Plan\)", "Protected as cold-water habitat (California's Basin Plan)"),
    (r"Spawning, reproduction and early development, SPWN \(Basin Plan\)", "Protected for fish spawning (California's Basin Plan)"),
    (r"Cold-water aquatic life use \(WY DEQ\)", "Protected for cold-water fish and insects (WY DEQ)"),
    (r"Designated use CWF: cold water fishes \(PA DEP Chapter 93", "Protected for cold-water fish (PA DEP"),
    (r"Designated use HQ-TSF: high quality-trout stocking \(PA DEP Chapter 93", "High-quality water, protected for stocked trout (PA DEP"),
    (r"Designated use TSF: trout stocking \(PA DEP Chapter 93", "Protected for stocked trout (PA DEP"),
    (r"Existing use CWF \(PA DEP Chapter 93", "Protected for cold-water fish, by a later check of the creek (PA DEP"),
    (r"Trout resource protection watershed \(NCWRC\)", "In a watershed protected for trout (NCWRC)"),
    (r"Trout water, high likelihood \(WVDNR's trout distribution\)", "Trout likely (WVDNR's trout map)"),
    (r"Stockable trout water, class V\b", "Suited to stocked trout, class V"),
    (r"Trout put-grow-take water \(SC water class\)", "Stocked trout can live and grow here (SC water class)"),
    (r"Special fishing rules: CCR title 14, (\S+) \(CDFW\)", r"Special fishing rules apply: California's code, title 14, \1 (CDFW)"),
    (r"\b([A-Z][a-z]+ cutthroat|[A-Z][a-z]+) trout may spawn here from about (\w+ \d+), last fry out of the gravel by about (\w+ \d+)",
     r"\1 trout may spawn here from about \2; the fry leave the gravel by about \3"),
    (r", fishery an outstanding value", ", valued for its fish"),
    (r"\bclass Class (\w+) Natural River Area", r"class \1, natural river area"))]
NONE = re.compile(r"No trout present \(WGFD stream class\)")


def card(label, trout):
    """The line, or None. trout: the card tells of trout here (a find, or a designated trout water): the state's "no trout present" is then
    left out, as a card must not say both (South Fork Indian Creek: cutthroat in 2016)."""
    if not isinstance(label, str):
        return None
    out = "; ".join(x for x in re.split(r"; (?=[A-Z])", label) if not (trout and NONE.fullmatch(x)))
    for a, b in SAY:
        out = a.sub(b, out)
    return out or None
