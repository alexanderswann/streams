"""The form of the kept fishing-rules table (2026-12-29; docs/fishing-rules-parked.md). The user decided that fishing regulations come later
and are only kept track of now, so this checks the table alone: every rule says where it is from, in the source's words, what it closes and
how well it is placed; and no step, page, score or publish check reads it."""
import csv, glob, os, re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
with open(f"{ROOT}/data/seed/rules/rules.csv", newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
COLS = ["state", "zone", "water", "county", "basin", "stretch", "rule", "plain", "closed", "season", "year", "book", "link", "number", "placed", "why", "maps", "miles"]
assert list(rows[0]) == COLS, list(rows[0])
assert all(None not in r and None not in r.values() for r in rows), "a row with more or fewer fields"

# ---- each rule: whose, what, which year's book, where to read it
for r in rows:
    assert re.fullmatch(r"[A-Z]{2}", r["state"]) and (r["water"] or r["stretch"]) and r["rule"] and r["book"], r
    assert re.fullmatch(r"20[12]\d", r["year"]) and r["link"].startswith("https://"), r
    assert r["closed"] in ("all year", "from-to", "part", "no", "not known"), r["closed"]
    assert (r["closed"] != "from-to") or r["season"] or "losed" in r["plain"], r
    assert r["closed"] in ("no", "not known") or re.search(r"(?i)closed", r["plain"]), r        # a closure's plain words say so
    assert not re.search(r"(?i)^closed(?: to (?:all )?fishing)?(?: all year| year-round)?[. ]*$", r["rule"]) or r["closed"] == "all year", r
# ---- a booklet's species lists, licence notes and tips are no water's name (Idaho's reader took 18 of them for waters)
import sys
sys.path.insert(0, f"{ROOT}/tools")
import fishrules_books as fb
W = lambda w: (fb.clean(dict(water=w, stretch="")) or {}).get("water")
assert max(len(r["water"]) for r in rows) <= 400, max((len(r["water"]), r["water"][:80]) for r in rows)      # (California's law words are the longest)
assert not [r for r in rows if r["state"] in ("ID", "OR") and "Idaho Fishing" in r["book"] and not W(r["water"])], "a line of the booklet's other text"
assert W("Henrys Fork (Snake River, North Fork) (see map on page 42)") == "Henrys Fork (Snake River, North Fork)"
assert W("Teton River tributaries (includes Bitch, Badger and Trail creeks)") and W("Dawson Lake - Electric motors only Fernan Lake") == "Fernan Lake"
assert not W("Tiger Muskie") and not W("Photo courtesy of an angler at Lake Lowell") and not W("Licenses purchased online for any lake must be printed")
KEY = COLS[:7] + ["year", "book", "number"]
assert len({tuple(r[k] for k in KEY) for r in rows}) == len(rows), "a rule twice"

# ---- how well it is placed: on a map with its miles, or not placed with the reason
PLACED = {"on the state's own line", "the whole creek", "between the landmarks its words give", "somewhere on this creek: its stretch could not be placed",
          "a creek of this name, which one could not be told", "not placed"}
for r in rows:
    assert r["placed"] in PLACED, r["placed"]
    assert (r["placed"] == "not placed") == (not r["maps"]) and float(r["miles"]) >= 0, r
    assert r["maps"] or r["why"], r

# ---- every state of the maps that publishes rules by water is there; the two that are not are named in the note
note = open(f"{ROOT}/docs/fishing-rules-parked.md", encoding="utf-8").read()
have = {r["state"] for r in rows}
assert have >= {"CA", "OR", "WA", "ID", "WY", "PA", "MD", "DE", "VT", "CT", "RI", "NC", "TN", "GA", "SC", "VA", "WV"}, have
assert not have & {"MA", "NY"} and "Massachusetts" in note and "New York" in note

# ---- no person in it (an agency's public number in a rule's words may stay)
assert not [r for r in rows if re.search(r"[\w.]+@[\w.]+\.\w", " ".join(r.values()))], "an e-mail address"

# ---- parked: nothing that builds, scores, draws or publishes a map reads it
for f in glob.glob(f"{ROOT}/scripts/**/*", recursive=True) + glob.glob(f"{ROOT}/*.sh"):
    if f.endswith((".py", ".js", ".sh")):
        s = open(f, encoding="utf-8", errors="replace").read()
        assert not re.search(r"\bfishrules\b|seed/rules", s), f"{f} reads the parked rules"
print(f"ok: {len(rows)} rules of {len(have)} states")
