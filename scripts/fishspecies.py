"""Fish species names as the surveys write them, and the one rule for which species the maps show (the species
session's module of 2026-12-02, scratchpad rb8).

The user, 2026-12-03: "i only want these and char in my map but still collect data on all fish if we want to change in
the future" (docs/data-coverage-playbook.md, section 8). Every reader downloads and stores every fish species
(troutdata.fish(), gbiffish.py: context/fish_evidence.gpkg); the maps, popups, filters and scores read only the species
troutspecies.SHOWN names (the one shown-species list), through shown(). Widening it later needs no new download or
reader.

  shown(n)      True for a species the maps show (troutspecies.shown)
  name(raw)     a survey's species name as the map writes it: "Brown Trout, Wild" -> "brown trout", "Trout, brook" ->
                "brook trout", "Lepomis macrochirus" stays as given in lower case; None for what isn't a fish
                (crayfish, salamanders, "no fish")
  is_trout(n)   a salmon, trout, char, grayling or whitefish (troutspecies.py's species): what a trout record is about
"""
import re

_TROUT = re.compile(r"(?i)\btrout\b(?![\s-]*perch)|salmon|\bchar\b|charr|grayling|whitefish|cisco|kokanee|steelhead|dolly varden|"
                    r"chinook|\bcoho\b|sockeye|\bchum\b|pink salmon|\bredband\b|cutthroat|"
                    r"inconnu|splake|tiger trout|\bOncorhynchus|\bSalmo\b|\bSalvelinus|\bThymallus|\bProsopium|\bCoregonus")
_NOT_FISH = re.compile(r"(?i)crayfish|crawfish|salamander|frog|tadpole|turtle|newt|mussel|clam|snail(?! bullhead| darter)|crab|shrimp|"
                       r"hellbender|mudpuppy|siren\b|cambarus|faxonius|orconectes|procambarus|^no fish|^none\b|^unknown|^unidentified|^n/?a$|^nan$|^$")


def name(raw):
    """The species' name as the map writes it (see the module doc); None for what isn't a fish."""
    s = re.sub(r"[\s_]+", " ", str(raw or "")).strip()          # ("rainbow_trout": a column's name)
    s = re.sub(r",\s*(?:wild|stocked|hatchery|adult|juvenile|young of year|yoy|sea run|sea-run)\b.*$", "", s, flags=re.I)
    s = re.sub(r"\s*\((?:wild|stocked|hatchery|adult|juvenile|yoy)\)\s*$", "", s, flags=re.I)
    if _NOT_FISH.search(s):
        return None
    s = re.sub(r"(?i)^o\.\s*mykiss$", "rainbow trout / steelhead (O. mykiss)", s)       # (the Feather River's snorkel counts)
    # a list's inverted name ("Dace, blacknose": VA DWR's) the right way round
    m = re.fullmatch(r"([^,]+),\s*([^,]+)", s)
    if m:
        s = f"{m.group(2)} {m.group(1)}"
    return s.lower()


def with_origin(raw):
    """name(), with a stocked fish told apart where the source does: "Brown Trout, Stocked" is "stocked brown trout" and
    "brown trout - hatchery" is "hatchery brown trout" (troutdata._catch: a sample of these alone shows no wild trout)."""
    n, m = name(raw), re.search(r"(?i)\b(stocked|hatchery)\b", str(raw or ""))
    if n is None or not m:
        return n
    n = re.sub(r"\s*(?:-\s*)?\b(?:stocked|hatchery)\b\s*", " ", n).strip()
    return f"{m.group(1).lower()} {n}" if n else None


def is_trout(n):
    """A salmon, trout, char, grayling or whitefish: troutspecies.py's species, not this module's (a trout-perch,
    Percopsis, is none)."""
    return bool(_TROUT.search(str(n)))


def shown(n):
    """True for a species the maps show (troutspecies.SHOWN, the one shown-species list)."""
    import troutspecies
    return n is not None and bool(troutspecies.shown(n))
