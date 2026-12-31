"""How a card's figure is known: measured on this creek, or estimated. The one place for these words (the user, 2026-12-29:
"cards say measured or estimated", for the flow, the summer water temperature and the fish).

The rule, the same for all three:
  measured here            somebody gauged it, read it or caught fish on this stretch; what, by whom and when follow
  measured on this creek   ... elsewhere on the same creek; where the place is known, how far follows
  estimated from ...       nobody did near the stretch, in the records the map holds: what the figure is worked out from
A stretch with a measurement of its own never reads "estimated", and one without never reads "measured here". (An old gauge
that found its creek dry is no measurement of the figure beside it: handflow.once_dry(). That card reads "estimated".) A sighting, a
stocking list or a state's list of trout waters is no measurement of the fish. The words are the first part of their row
(the rows' parts stand between " · "); label() says the same in two or three words beside the card's folded sections.

06_map.py calls it with a reach's row, after cardflow.py and handflow.py; nothing here changes a figure or a score.
"""
import re
import numpy as np, pandas as pd

HERE, CREEK, GUESS, NONE = "measured here", "measured on this creek", "estimated", ""
AWAY = re.compile(r"\d mi (?:up|down) this creek")          # handflow.words(): the place it tells of is off the stretch
ONCE_DRY = re.compile(r"^a gauge (?:here|[\d.]+ mi (?:up|down) this creek) measured almost no water in late summer, \d{4}(?: to \d{4})?"
                      r"(; today's creek may be far smaller than this estimate)?(?:; )?")         # handflow.once_dry()
GAUGED = ("gauge", "hand", "short", "state", "stat")        # handflow.py's low_from: the figure goes by a place measured


def _text(r, c):
    v = getattr(r, c, None)
    return v if isinstance(v, str) else ""


def _year(r, c):
    v = pd.to_numeric(getattr(r, c, None), errors="coerce")
    return int(v) if pd.notna(v) else None


# ---- the flow ----
def _measured_note(r):
    """handflow.py's words for what was measured, without those on an old gauge that found the creek dry."""
    return ONCE_DRY.sub("", _text(r, "low_note"))


def may_be_less(note):
    """Whether a card's flow note says that the creek may be far smaller than the estimate."""
    m = ONCE_DRY.match(note) if isinstance(note, str) else None
    return bool(m and m[1])


def flow(r):
    """HERE, CREEK, GUESS, or NONE where the card gives no flow figure."""
    if _text(r, "water_class") == "reservoir" or _text(r, "flow_from") in ("dam", "canal"):       # (canalwater.py)
        return NONE
    note = _measured_note(r)
    if note:                                                # handflow.py: what was found on this stretch, or up or down the creek
        return CREEK if AWAY.search(note) else HERE
    if _text(r, "flow_from") == "gauge" or _text(r, "gauge_name") and pd.notna(getattr(r, "gauge_share", None)):
        return CREEK                                        # its creek's gauge (05b_flow.py: at most 4 km away, about its drainage)
    if getattr(r, "water_by_gauge", None) == True and pd.notna(getattr(r, "div_share", None)):
        return CREEK                                        # the gauge below the diversion the stretch lies below
    return GUESS if pd.notna(getattr(r, "low_cfs", None)) else NONE


def told(r):
    """Whether the row's own words tell of the measurement flow() goes by: a gauge of the creek is told of only where its
    record gave the figure or the class."""
    return bool(_measured_note(r) or _text(r, "flow_from") == "gauge" or _text(r, "water_rule") == "gauge"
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
    if _text(r, "low_from") in ("map", "like"):         # (handflow.py: by the places around, or half by what all maps' taught)
        src = src.replace(" and ", ", ") + " and flows measured on creeks " + ("like it" if _text(r, "low_from") == "like" else "around here")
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


OLD = 2005                  # a logger's record that ended before this year is said to be old


def temperature_words(r, how, degf, mi, summers=""):
    """How the reach's summer water temperature is known, for the brackets after the figure. how: how the map's estimate is
    made ("estimated from elevation and stream size, ± 3 °F"); summers: which summers the figure stands for."""
    k = temperature(r)
    if k != HERE and _text(r, "tail_why"):                  # (tailwaters.py: the water below a dam)
        return (f"below {_text(r, 'below_res')}, " + ("whose dam releases cold water; it warms on its way down; " if r.tail_gain <= -1 else "by the thermometers there; ")
                + _text(r, "tail_why"))
    if k not in (HERE, CREEK):
        return how
    made = re.sub(rf"^{GUESS}(?: for .*?)? from ", "", how).split(",")[0].split(";")[0]
    on = f"; put on {summers}" if summers else ""
    if k == CREEK:
        return f"{CREEK}: the figure goes by that and by {made}"
    n, y = int(r.meas_n), int(r.meas_summers)
    when = f"{y} summers, {int(r.meas_y0)}–{int(r.meas_y1)}" if y > 1 else f"{'one summer only,' if r.meas_logger else 'summer'} {int(r.meas_y0)}"
    when += ", none since" if r.meas_logger and r.meas_y1 < OLD else ""
    what = f"{n:,} {'day' if r.meas_logger else 'reading'}{'s' if n > 1 else ''}, {when}, {r.meas_by}"
    if pd.notna(getattr(r, "meas_read", None)):             # (WATER_SUMMERS off: a logger's stretch, watertemp.loggers())
        k = float(r.meas_rel)                               # (watertemp._logger_weight(): an old record, or one summer, says less)
        part = (f"; the figure is {k:.0%} this and {1 - k:.0%} the map's estimate, as the record is {'old' if k < .85 else 'short'}"
                if min(abs(r.water_aug - r.meas_c), abs(r.water_aug - r.meas_read)) * 1.8 >= 1 else "")
        return f"{HERE}: {degf(r.meas_read)} over {what}{on}{part}"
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


_OF_SEA = re.compile(r"(?i)salmon\b|steelhead|mykiss|salmonid|trout fry|sockeye|kokanee")       # names_trout() leaves these out: no resident trout
_HYBRID = re.compile(r"(?i)\b(?:tiger trout|splake)\b")                                         # ... and these: a stocked fish


def _who(kind, label, record_is):
    """The surveyor of a stored record's kind, as its card's own lines name it; "" where the kind is only a file's name."""
    k = re.sub(r" survey(?: record)?$", "", kind)
    said = record_is(k.replace(" ", "_"))["who"]
    if not said and k == kind:                       # ("VAFWIS observation": the label has the agency)
        k = re.sub(r"(?: fish record| record)?(?: \d{4})?$", "", str(label or ""))
    k = said or re.sub(r"\s*\([^)]*\)", "", k)
    return "" if re.match(r"[a-z\d]", k) or "_" in k else k


def surveyed(s, fe):
    """Per reach of s (sid, name; metric) what the stored fish records of its creek within 3 miles say (fe: 11_context.py's
    fish_evidence, every species of every agency's survey, in s's CRS), a dict or None: found (a survey with trout: the latest), fed (with
    stocked trout alone), none (one that took every fish and had no trout, within a mile), other (records that name other fish), each
    (year, who, miles), list (who: records of trout that give no year), and creek (_on_creek: a survey that says which creek and not where). trout_survey has only the surveys that are trout records: until
    2026-12-29 Virginia DWR's were none, and 6,438 stretches of the Lexington map said "no fish survey of this creek near here"
    beside them (Mossy Creek: brown trout in 1994, 2014 and 2025). Which kinds are surveys: troutdata.why_no_find(), the maps' own list;
    a sighting, a museum's fish, a map of fish waters and a report that names no place are none. A lake's are the lake's."""
    import finds, surveyfiles, troutdata
    out = np.full(len(s), None, object)
    if fe is None or not len(fe) or not len(s):
        return out
    fe = fe[fe.geometry.notna() & ~fe.geometry.is_empty & ~fe.water.map(troutdata.lake_name).astype(bool)]
    _on_creek(s, fe[fe.kind.eq(troutdata.ON_CREEK) & fe.species.map(lambda x: troutdata.names_trout(x) and not troutdata._catch(x)[1]).astype(bool)], out)
    no = {k: troutdata.why_no_find(k) for k in fe.kind.unique()}
    catch = {k for k in no if surveyfiles.record_is(re.sub(r" survey record$", "", k).replace(" ", "_"))["is"] == "catch"}
    sp = fe.species.fillna("").astype(str).str.replace(r"\s*\([^)]*(?:\)|$)", "", regex=True)
    trout = sp.map(troutdata.names_trout).to_numpy(bool)
    year = pd.to_numeric(fe.year, errors="coerce").to_numpy(float)
    dated = fe.kind.map(lambda k: no[k] is None and k not in catch).to_numpy(bool) & np.isfinite(year)
    listed = ~np.isfinite(year) & trout & ~fe.kind.str.startswith(("GBIF", "report table")).to_numpy(bool)
    on = dated | listed
    fe, sp, trout, year, dated = fe[on], sp[on], trout[on], year[on], dated[on]
    if not len(fe):
        return out
    fed = np.where(trout, sp.map(lambda x: troutdata._catch(x)[1]), sp.str.contains(_HYBRID)).astype(bool)
    full = fe.full.fillna(False).astype(bool).to_numpy()
    sea = sp.str.contains(_OF_SEA).to_numpy(bool)
    who = {k: _who(k, l, surveyfiles.record_is) for k, l in fe.groupby("kind").label.first().items()}
    r, e, m = finds.near_creek(s, fe)
    h = pd.DataFrame(dict(r=r, e=e, mi=m / 1609.344, year=year[e]))
    what = np.select([~dated, fed, trout, full, sea], ["list", "fed", "found", "none", "sea"], "other")[e]
    h["what"] = np.where((what == "none") & (m > finds.ALONG_M), "other", what)
    h = h.sort_values(["year", "mi"], ascending=[False, True], kind="stable").drop_duplicates(["r", "what"])
    kind = fe.kind.to_numpy()
    for i, w, k, y, d in zip(h.r, h.what, h.e, h.year, h.mi):
        if out[i] is None:
            out[i] = {}
        out[i][w] = who[kind[k]] if w == "list" else (int(y), who[kind[k]], float(d))
    return out


def _on_creek(s, fe, out):
    """Into out (surveyed's): the latest survey with trout that names the reach's creek and no place on it (troutdata.ON_CREEK; fe: those
    records, points along the creek): creek (year, who)."""
    import finds
    if not len(fe):
        return
    r, e, _ = finds.near_creek(s, fe)
    who = fe.label.str.replace(r" survey \d{4}.*$", "", regex=True).to_numpy(object)
    year = pd.to_numeric(fe.year, errors="coerce").to_numpy(float)
    for i, k in zip(r, e):
        if np.isfinite(year[k]) and year[k] > ((out[i] or {}).get("creek") or (0,))[0]:
            out[i] = {**(out[i] or {}), "creek": (int(year[k]), who[k])}


def _at(near):
    """" (VA DWR, 1.2 miles away)": who made a survey and where; near: its (year, who, miles)."""
    off = "on this stretch" if near[2] < .06 else f"{near[2]:.1f} mi away"
    return f" ({', '.join(x for x in (near[1], off) if x)})"


def fish(r):
    """(CREEK or GUESS, the row's first words, the few beside the section's name). An agency's survey on this creek
    (11_context.py: of its name and within 3 miles of the reach, else on the nearest reach; the stored records': r.near, surveyed())
    speaks first, the latest year of one that found trout (trout_survey) against that of one that found none (trout_absent;
    trout_none, a document's too); then a sample of stocked trout alone; then trout's DNA in its water; then a test or count that
    didn't find its kind (dna_none). Else an estimate, which says that there is no survey only where the map holds none."""
    near = getattr(r, "near", None)
    near = near if isinstance(near, dict) else {}
    found, none = _year(r, "trout_survey"), max((y for y in (_year(r, "trout_absent"), _year(r, "trout_none")) if y), default=None)
    at = at_none = ""
    if near.get("found") and near["found"][0] > (found or 0):
        found, at = near["found"][0], _at(near["found"])
    if near.get("none") and near["none"][0] > (none or 0):
        none, at_none = near["none"][0], _at(near["none"])
    # (a later survey of the creek that gives no place on it is told beside them, and never in their stead)
    later = near.get("creek") if near.get("creek", (0,))[0] > max(found or 0, none or 0) else None
    too = f"; one of {later[0]} found them on this creek, the place not given ({later[1]})" if later else ""
    if found and found >= (none or 0):
        return CREEK, f"a survey found trout in {found}{at}{too}", f"measured, found {later[0] if later else found}"
    if none:
        return (CREEK, f"a survey found no trout in {none}{at_none}" + (f", an earlier one found them in {found}{at}" if found else "")
                + too.replace("found them", "found trout"), f"measured, none found {none}")
    if later:
        return CREEK, f"a survey found trout on this creek in {later[0]}, the place not given ({later[1]})", f"measured, found {later[0]}"
    fed = {int(y): "" for y in FED.findall(_text(r, "trout_ev"))}
    if near.get("fed") and near["fed"][0] > max(fed, default=0):
        fed = {near["fed"][0]: _at(near["fed"])}
    if fed:
        return CREEK, f"a survey found stocked trout alone in {max(fed)}{fed[max(fed)]}", f"measured, stocked trout {max(fed)}"
    dna = [int(a or b) for a, b in DNA.findall(_text(r, "trout_ev"))]
    if dna:
        return CREEK, f"trout DNA was in its water in {max(dna)}", f"measured, DNA found {max(dna)}"
    t = TEST.match(_text(r, "dna_none"))
    if t:
        how = t[1] if t[1].startswith("DNA") else t[1][0].lower() + t[1][1:]
        return CREEK, f"a {how} found no {t[2].replace(' and ', ' or ')} in {t[3]}", f"measured, {how} {t[3]}"
    seen, fed = _year(r, "trout_found"), _year(r, "trout_stocked")
    lists = f"{near['list'] or 'an agency'}'s records of trout on this creek" if "list" in near else ""
    src = (f"trout seen on this creek ({seen})" if seen else f"stocking lists ({fed})" if fed else f"{lists}, which give no year" if lists else
           "maps and lists of trout water" if _text(r, "trout_water") or _text(r, "brook_water") else "its water, size, shade and slope")
    last = max((near[k] for k in ("other", "sea") if k in near), default=None)
    if last:
        sea = "sea" in near
        return (GUESS, f"{src}: the {'dated ' if lists else ''}fish records of this creek near here name {'salmon or steelhead but ' if sea else ''}no {'resident ' if sea else ''}trout, "
                       f"the latest of {last[0]}{_at(last)}", f"estimated, {'salmon' if sea else 'other fish'} found {last[0]}")
    if lists:
        return GUESS, src if src.startswith(lists) else f"{src} and {lists}, which give no year", "estimated, trout on record"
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
def label(flow_known, temp_known, less=False):
    """The Water section's: "summer flow measured · temp. estimated". (Summer: today's flow, over it on the card, may be
    an estimate on a creek whose summer low was measured.) less: may_be_less(), told before the section is opened."""
    say = {HERE: "measured", CREEK: "measured", GUESS: "estimated"}
    a, b = say.get(flow_known), say.get(temp_known)
    if a and less:
        a += ", may be far less"
    if a and a == b:
        return f"summer flow and temperature {a}"
    return " · ".join(x for x in (f"summer flow {a}" if a else "", (f"temp. {b}" if a else f"summer temperature {b}") if b else "") if x)


COMMON = {"hw": label(GUESS, GUESS), "hf": "estimated, no survey"}       # what most reaches say: written once a page (LBL["known"])
