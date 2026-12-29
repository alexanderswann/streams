"""How a card's figure is known: measured on this creek, or estimated. The one place for these words (the user, 2026-12-29:
"cards say measured or estimated", for the flow, the summer water temperature and the fish).

The rule, the same for all three:
  measured here            somebody gauged it, read it or caught fish on this stretch; what, by whom and when follow
  measured on this creek   ... elsewhere on the same creek; where the place is known, how far follows
  estimated from ...       nobody did near the stretch, in the records the map holds: what the figure is worked out from
A stretch with a measurement of its own never reads "estimated", and one without never reads "measured here". A sighting, a
stocking list or a state's list of trout waters is no measurement of the fish. The words are the first part of their row
(the rows' parts stand between " · "); label() says the same in two or three words beside the card's folded sections.

06_map.py calls it with a reach's row, after cardflow.py and handflow.py; nothing here reads a file or changes a figure.
"""
import re
import numpy as np, pandas as pd

HERE, CREEK, GUESS, NONE = "measured here", "measured on this creek", "estimated", ""
AWAY = re.compile(r"\d mi (?:up|down) this creek")          # handflow.words(): the place it tells of is off the stretch
GAUGED = ("gauge", "hand", "short", "stat")                 # handflow.py's low_from: the figure goes by a place measured


def _text(r, c):
    v = getattr(r, c, None)
    return v if isinstance(v, str) else ""


def _year(r, c):
    v = pd.to_numeric(getattr(r, c, None), errors="coerce")
    return int(v) if pd.notna(v) else None


# ---- the flow ----
def flow(r):
    """HERE, CREEK, GUESS, or NONE where the card gives no flow figure."""
    if _text(r, "water_class") == "reservoir" or _text(r, "flow_from") == "dam":
        return NONE
    note = _text(r, "low_note")
    if note:                                                # handflow.py: what USGS found on this stretch, or up or down the creek
        return CREEK if AWAY.search(note) else HERE
    if _text(r, "flow_from") == "gauge" or _text(r, "gauge_name") and pd.notna(getattr(r, "gauge_share", None)):
        return CREEK                                        # its creek's gauge (05b_flow.py: at most 4 km away, about its drainage)
    if getattr(r, "water_by_gauge", None) == True and pd.notna(getattr(r, "div_share", None)):
        return CREEK                                        # the gauge below the diversion the stretch lies below
    return GUESS if pd.notna(getattr(r, "low_cfs", None)) else NONE


def told(r):
    """Whether the row's own words tell of the measurement flow() goes by: a gauge of the creek is told of only where its
    record gave the figure or the class."""
    return bool(_text(r, "low_note") or _text(r, "flow_from") == "gauge" or _text(r, "water_rule") == "gauge"
                or getattr(r, "water_by_gauge", None) == True)


def flow_words(r, natural, gauge):
    """The first words of the card's flow row; natural: the map's flows are the model of natural flows (tnc_flows); gauge:
    06_map.py's name for the creek's gauge (gauge_words())."""
    k = flow(r)
    if k in (HERE, CREEK) and not told(r):
        return (f"{k}: {gauge(r)} kept flowing {r.gauge_share:.0%} of summers in {r.gauge_years}; the low flow told here is "
                f"the flow model's")
    if k != GUESS:
        return k
    src = "a model of natural flow" if natural else "rainfall and this area's gauges"
    if _text(r, "low_from") == "map":
        src = src.replace(" and ", ", ") + " and flows USGS measured on creeks around here"
    return f"{GUESS} from {src}"


# ---- the summer water temperature ----
def temperature(r):
    """HERE, CREEK, GUESS, or NONE where the card gives no temperature. meas_*: the thermometer on the reach
    (watertemp.measured_on()); temp_site: a site the map's fit read stands on its creek's line (thermometers())."""
    if pd.isna(getattr(r, "water_aug", None)) or _text(r, "tailwater"):
        return NONE
    if pd.notna(getattr(r, "meas_c", None)):
        return HERE
    return CREEK if getattr(r, "temp_site", False) == True else GUESS


def temperature_words(r, how, degf, mi, summers=""):
    """How the reach's summer water temperature is known, for the brackets after the figure. how: how the map's estimate is
    made ("estimated from elevation and stream size, ± 3 °F"); summers: which summers the figure stands for."""
    k = temperature(r)
    if k not in (HERE, CREEK):
        return how
    made = re.sub(rf"^{GUESS}(?: for .*?)? from ", "", how).split(",")[0].split(";")[0]
    on = f"; put on {summers}" if summers else ""
    if k == CREEK:
        return f"{CREEK}: the figure goes by that and by {made}"
    n, y = int(r.meas_n), int(r.meas_summers)
    when = f"{y} summers, {int(r.meas_y0)}–{int(r.meas_y1)}" if y > 1 else f"summer {int(r.meas_y0)}"
    what = f"{n:,} {'day' if r.meas_logger else 'reading'}{'s' if n > 1 else ''}, {when}, {r.meas_by}"
    if r.meas_use:
        return f"{HERE}: {what}{on}"
    if pd.notna(getattr(r, "meas_logger_rel", None)):       # (a logger on the same river speaks for a stretch read by hand)
        return f"{HERE}: about {degf(r.meas_c)} from {what}; the figure goes by a logger {mi(r.meas_logger_km)} away on the same river, {r.meas_logger_by}{on}"
    return f"{HERE}: about {degf(r.meas_c)} from {what}{'' if r.meas_logger else ', too little to go by alone'}; the figure goes by {made}"


SIZE = 1.5                  # a site is on a reach of its line whose drainage is within this factor of the site's


def thermometers(s, near):
    """Bool per reach of s: a site whose summer water temperature the map's fit read (near: watertemp.NEAR's table, or None)
    is on the reach's own NHDPlus line (between two confluences) and of about its drainage. The table has neither the place
    nor the years, so the card says "on this creek" and no more; watertemp.measured_on() has both (meas_*, where it ran)."""
    out = np.zeros(len(s), bool)
    if near is None or not len(near) or "comid" not in s:
        return out
    by = near.groupby(near.comid.astype("int64")).da_km2.apply(np.array).to_dict()
    km2 = (s.area_full_km2.fillna(s.area_km2) if "area_full_km2" in s else s.area_km2).to_numpy(float)
    comid = pd.to_numeric(s.comid, errors="coerce").to_numpy(float)
    for i in np.flatnonzero(np.isfinite(comid) & (km2 > 0)):
        da = by.get(int(comid[i]))
        out[i] = da is not None and bool(((km2[i] / SIZE <= da) & (da <= km2[i] * SIZE)).any())
    return out


# ---- the fish ----
DNA = re.compile(r"(?:^| · )(?:eDNA sample (\d{4})|DNA test for [^·]*?: found, (\d{4}))")      # troutdata.py's labels, in trout_ev
FED = re.compile(r"stocked trout caught in (\d{4}):")                              # ... a sample of stocked trout alone
TEST = re.compile(r"^(.+?) for (.+?): not found, (\d{4})")                              # troutdata.dna_words(), in dna_none
SAMPLE = re.compile(r"\b(?:survey|sample) \d{4}|electrofish", re.I)                    # what only a measured creek's records say


def fish(r):
    """(CREEK or GUESS, the row's first words, the few beside the section's name). An agency's survey on this creek
    (11_context.py: of its name and within 3 miles of the reach, else on the nearest reach) speaks first, the latest year
    of one that found trout (trout_survey) against that of one that found none (trout_absent; trout_none, a document's
    too); then a sample of stocked trout alone; then trout's DNA in its water; then a test or count that didn't find its kind (dna_none)."""
    found, none = _year(r, "trout_survey"), max((y for y in (_year(r, "trout_absent"), _year(r, "trout_none")) if y), default=None)
    if found and found >= (none or 0):
        return CREEK, f"a survey found trout in {found}", f"measured, found {found}"
    if none:
        return CREEK, f"a survey found no trout in {none}" + (f", an earlier one found them in {found}" if found else ""), f"measured, none found {none}"
    fed = [int(y) for y in FED.findall(_text(r, "trout_ev"))]
    if fed:
        return CREEK, f"a survey found stocked trout alone in {max(fed)}", f"measured, stocked trout {max(fed)}"
    dna = [int(a or b) for a, b in DNA.findall(_text(r, "trout_ev"))]
    if dna:
        return CREEK, f"trout DNA was in its water in {max(dna)}", f"measured, DNA found {max(dna)}"
    t = TEST.match(_text(r, "dna_none"))
    if t:
        how = t[1] if t[1].startswith("DNA") else t[1][0].lower() + t[1][1:]
        return CREEK, f"a {how} found no {t[2].replace(' and ', ' or ')} in {t[3]}", f"measured, {how} {t[3]}"
    seen, fed = _year(r, "trout_found"), _year(r, "trout_stocked")
    src = (f"trout seen on this creek ({seen})" if seen else f"stocking lists ({fed})" if fed else
           "maps and lists of trout water" if _text(r, "trout_water") or _text(r, "brook_water") else "its water, size, shade and slope")
    return GUESS, f"{src}: no fish survey of this creek near here in our records", "estimated, no survey"


def fish_words(r):
    """The first words of the card's trout row: every creek card has them, with a record or without."""
    k, said, _ = fish(r)
    return f"{k}: {said}" if k == CREEK else f"{k} from {said}"


FIRST = re.compile(r"^(?:measured on this creek: |estimated from )[^·]*(?:· |$)")


def records(tr):
    """A card's trout row without its first words: its records alone, for what reads them (creekfacts.proof(), as export.js
    does). Read with them, "no fish survey of this creek near here (2026)" is a survey that found none in 2026."""
    return FIRST.sub("", tr or "")


def fish_label(r):
    """The Trout section's."""
    return fish(r)[2]


def fish_missed(r):
    """Whether the card would say "no fish survey" beside a record of one: a kind of record fish() doesn't know (06_map.py
    prints how many)."""
    return fish(r)[0] == GUESS and bool(SAMPLE.search(_text(r, "trout_ev")))


# ---- the few words beside the card's folded sections ----
def label(flow_known, temp_known):
    """The Water section's: "summer flow measured · temp. estimated". (Summer: today's flow, over it on the card, may be
    an estimate on a creek whose summer low was measured.)"""
    say = {HERE: "measured", CREEK: "measured", GUESS: "estimated"}
    a, b = say.get(flow_known), say.get(temp_known)
    if a and a == b:
        return f"summer flow and temperature {a}"
    return " · ".join(x for x in (f"summer flow {a}" if a else "", (f"temp. {b}" if a else f"summer temperature {b}") if b else "") if x)


COMMON = {"hw": label(GUESS, GUESS), "hf": "estimated, no survey"}       # what most reaches say: written once a page (LBL["known"])
