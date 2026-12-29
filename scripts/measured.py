"""How a card's figure is known: measured on this creek, or estimated. The one place for these words (the user, 2026-12-29:
"cards say measured or estimated", for the flow, the summer water temperature and the fish).

The rule, the same for all three:
  measured here            somebody gauged it, read it or caught fish on this stretch; what, by whom and when follow
  measured on this creek   ... elsewhere on the same creek, the place in the words that follow
  estimated from ...       nobody did, in the records the map holds: what the figure is worked out from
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


def flow_words(r, natural):
    """The first words of the card's flow row; natural: the map's flows are the model of natural flows (tnc_flows)."""
    k = flow(r)
    if k != GUESS:
        return k
    src = "a model of natural flow" if natural else "rainfall and this area's gauges"
    if _text(r, "low_from") == "map":
        src = src.replace(" and ", ", ") + " and flows USGS measured on creeks around here"
    return f"{GUESS} from {src}"


# ---- the summer water temperature ----
def temperature(r):
    """HERE, CREEK, GUESS, or NONE where the card gives no temperature. meas_*: the thermometer on the reach
    (watertemp.measured_on()); temp_here: a site the map's fit read stands on it (thermometers())."""
    if pd.isna(getattr(r, "water_aug", None)) or _text(r, "tailwater"):
        return NONE
    if pd.notna(getattr(r, "meas_c", None)) or pd.notna(getattr(r, "temp_here", None)):
        return HERE
    return GUESS


def temperature_words(r, how, degf, mi, summers=""):
    """How the reach's summer water temperature is known, for the brackets after the figure. how: how the map's estimate is
    made ("estimated from elevation and stream size, ± 3 °F"); summers: which summers the figure stands for."""
    if temperature(r) != HERE:
        return how
    made = re.sub(rf"^{GUESS}(?: for .*?)? from ", "", how).split(",")[0].split(";")[0]
    on = f"; put on {summers}" if summers else ""
    if pd.isna(getattr(r, "meas_c", None)):
        return f"{HERE}: about {degf(r.temp_here)} on July–August days; the figure goes by that and by {made}"
    n, y = int(r.meas_n), int(r.meas_summers)
    when = f"{y} summers, {int(r.meas_y0)}–{int(r.meas_y1)}" if y > 1 else f"summer {int(r.meas_y0)}"
    what = f"{n:,} {'day' if r.meas_logger else 'reading'}{'s' if n > 1 else ''}, {when}, {r.meas_by}"
    if r.meas_use:
        return f"{HERE}: {what}{on}"
    if pd.notna(getattr(r, "meas_logger_rel", None)):       # (a logger on the same river speaks for a stretch read by hand)
        return f"{HERE}: about {degf(r.meas_c)} from {what}; the figure goes by a logger {mi(r.meas_logger_km)} away on the same river, {r.meas_logger_by}{on}"
    return f"{HERE}: about {degf(r.meas_c)} from {what}{'' if r.meas_logger else ', too little to go by alone'}; the figure goes by {made}"


SIZE = 1.5                  # a site is on a reach of its line whose drainage is within this factor of the site's


def thermometers(s, near, detail):
    """Per reach of s the summer water temperature measured on it (C), as far as the map's fit keeps it: a measured site
    (near: watertemp.NEAR's table) on the reach's own NHDPlus line, of about its drainage; the figure without what it was
    corrected by (detail: watertemp.near_detail()) plus what the fit misses at the site. NaN: none. The biggest-weighted
    site of a line speaks. (watertemp.measured_on() places the sites themselves, with their years: meas_*, where it ran.)"""
    out = np.full(len(s), np.nan)
    if near is None or not len(near) or "comid" not in s or "water_aug" not in s:
        return out
    q = near.sort_values("rel", ascending=False)
    by = {c: list(zip(g.da_km2, g.miss)) for c, g in q.groupby(q.comid.astype("int64"))}
    km2 = (s.area_full_km2.fillna(s.area_km2) if "area_full_km2" in s else s.area_km2).to_numpy(float)
    wet, comid = pd.to_numeric(s.water_aug).to_numpy(float), pd.to_numeric(s.comid, errors="coerce").to_numpy(float)
    for i in np.flatnonzero(np.isfinite(comid) & np.isfinite(wet)):
        for da, miss in by.get(int(comid[i]), ()):
            if da > 0 and km2[i] > 0 and 1 / SIZE <= km2[i] / da <= SIZE:
                out[i] = wet[i] - detail[i] + miss
                break
    return out


# ---- the fish ----
def fish(r):
    """(CREEK or GUESS, the latest year an agency's survey found trout on this creek, the latest a survey found none):
    11_context.py's, of the creek's name and within 3 miles of the reach, else on the nearest reach."""
    found, none = _year(r, "trout_survey"), _year(r, "trout_absent")
    return GUESS if found is None and none is None else CREEK, found, none


def fish_words(r):
    """The first words of the card's trout row: every creek card has them, with a record or without."""
    k, found, none = fish(r)
    if k == CREEK and (none is None or found is not None and found >= none):
        return f"{CREEK}: a survey found trout in {found}"
    if k == CREEK:
        return f"{CREEK}: a survey found no trout in {none}" + (f", an earlier one found them in {found}" if found else "")
    seen, fed = _year(r, "trout_found"), _year(r, "trout_stocked")
    src = (f"trout seen or reported here ({seen})" if seen else f"stocking lists ({fed})" if fed else
           "maps and lists of trout water" if _text(r, "trout_water") or _text(r, "brook_water") else "its water, size, shade and slope")
    return f"{GUESS} from {src}: no fish survey of this creek in our records"


# ---- the few words beside the card's folded sections ----
def label(flow_known, temp_known):
    """The Water section's: "flow measured · temperature estimated"."""
    say = {HERE: "measured", CREEK: "measured", GUESS: "estimated"}
    a, b = say.get(flow_known), say.get(temp_known)
    if a and a == b:
        return f"flow and temperature {a}"
    return " · ".join(x for x in (f"flow {a}" if a else "", f"temperature {b}" if b else "") if x)


def fish_label(r):
    """The Trout section's."""
    k, found, none = fish(r)
    return ("estimated, no survey" if k != CREEK else f"measured, found {found}" if (found or 0) >= (none or 0) else
            f"measured, none found {none}")


COMMON = {"hw": label(GUESS, GUESS), "hf": "estimated, no survey"}       # what most reaches say: written once a page (LBL["known"])
