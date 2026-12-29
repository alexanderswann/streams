"""Fish surveys taken out of documents and files (reports, spreadsheets, old databases), one reviewed table in the
repository: data/fish_surveys_documents.csv (the user, 2026-12-29: "we should be using all of the available data in some
way"). One row is one species in one survey: at one place, in one year. troutdata._documents turns it into the maps' records by the
rules every survey follows; nothing here changes a score.

Columns:
  source_id       the inventory's row the document belongs to ("CA-dcf2f886")
  water           the stream's or lake's name; state (two letters), county (one, no "County"; may be blank)
  lat, lon        where the survey was, only where its own description fixes it; both blank otherwise, and then
  landmarks       says where in the document's words ("Facht Place"); a row needs a place or landmarks. A row with no place
                  is no survey record on a creek: its species are stored at the water where its name is one water's, and
                  the row is listed in survey_unplaced.csv
  year            the survey's year
  species         one species' name; or "any trout" / "any fish", with found "no", for a survey that took every fish and
                  found none
                  ("trout species": trout were found, which kind the document doesn't say)
  count, fish_per_mile    numbers, blank where the document gives none
  wild_or_stocked wild, stocked, or blank (the document doesn't say)
  found           yes or no. No beside a species' name speaks for that species alone, never for trout
  method          electrofishing, snorkel, DNA, trap, creel ... ("DNA" is no survey of fish: a line of its own on the card)
  surveyor        the agency or company, never a person
  title, link, page       the document, its https address, the page or table the row is from
  how_placed      how lat and lon were found; required beside them

read() refuses a table with a bad row and says which (problems())."""
import re
import pandas as pd
from config import ROOT

TABLE = f"{ROOT}/data/fish_surveys_documents.csv"
COLS = ["source_id", "water", "state", "county", "lat", "lon", "landmarks", "year", "species", "count", "fish_per_mile",
        "wild_or_stocked", "found", "method", "surveyor", "title", "link", "page", "how_placed"]
NUMBERS = ["lat", "lon", "year", "count", "fish_per_mile"]
ANY = {"any trout", "any fish"}
KEY = ["source_id", "water", "lat", "lon", "landmarks", "year", "species", "wild_or_stocked", "found", "method"]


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


def is_dna(method):
    return bool(re.search(r"(?i)\bDNA\b", str(method)))
