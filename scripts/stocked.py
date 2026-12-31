"""The stocked-trout score, beside the fish score (the user, 2026-12-01: "Second score + toggle"). The fish score
(scoring.py) stays as it is and is the wild-trout score: summer water, shade, gradient and remoteness, for wild trout
the year round. Stocked and delayed-harvest water is mostly roadside, summer-warm and fished from October to June, and
scores low there. This score rates it for what it is: water an agency stocks, in the months it is stocked and fished.

    stocked = 100 x flow_s x (0.35 temp_s + 0.20 length + 0.25 size + 0.20 wading) x DH x amount x burn,   capped at 100

  qualifies  only a reach with stocking or delayed-harvest evidence (11_context.py's stock_prog): on an agency's
             stocked line along half or more of it (its stocked sections, hatchery-supported and delayed-harvest
             classes, heavily stocked streams), or named by one of its stocking sites (TWRA's, CDFW's plants,
             Vermont's list, ODFW's sites). Every other reach has no stocked score (null), whatever its fish score
  season     the half-months the reach is stocked and fished (season()): a delayed-harvest section's catch-and-release
             window (DH, by state: the one legal season the maps show, the user's "DH windows only"); else the
             months its agency stocks it: the agency's published schedule for its programme (PROGRAMS), with the
             weeks of its own dated records where the source has them (CT DEEP's and GA DNR's last stocking); in
             California CDFW's own plants of the last 12 months alone, in Oregon and Washington the weeks of ODFW's
             schedule and WDFW's plants of the year alone; each with HOLD half-months after the last stocking (stocked fish are mostly caught or gone within
             weeks)
  temp_s     the water temperature in that season: the mean over its half-months of the trout calendar's thermal
             credit (troutcal.py: the reach's July-August estimate moved by the area's measured seasonal curve), on
             the curve for rainbow and brown trout, which are what the agencies stock. Not July-August's
  length     how long the season is: its half-months over SEASON_FULL (8 months), at most 1. A delayed-harvest
             section fishes from October to June; Pennsylvania's stocked water mostly from April into June
  flow_s     the water in that season: the mean of the calendar's flow parts (runoff and very low water, the dry
             months of a creek that may run dry, ice). A multiplier, as the fish score's water term is
  size       drainage, log scale, 1 km^2 -> 0, 50+ km^2 -> 1, as the fish score's (not sized for brook trout)
  wading     gradient best 0.5-5 % (runs and pools where stocked fish hold, which an angler can wade), nothing 8 points
             past; and on a big river (mean flow WADE_Q[0] cfs and up) less, to WADE_FLOOR at WADE_Q[1] cfs
  DH         x DH_BONUS on a delayed-harvest section: stocked more heavily, and catch-and-release keeps the fish there
  amount     where the state publishes its counts, x 0.85-1.15 by trout stocked per mile a year (AMOUNT); x 1 elsewhere
  burn       the fish score's burn term, as it is
No remoteness term and no access bonus (the user, "Neutral"): fish are put where people can reach them, so roadside
costs nothing, and remoteness stays a plus only for wild water. No warm-water or heat gate: the season's own
temperature stands for them. Nothing here changes the fish score.
The pages work the score out from a short string per reach (sx, parts()), as map_score.js does the fish score's, and
06_map.py checks every reach's string comes to its score.
"""
import datetime as dt
import math, re
import numpy as np, pandas as pd, geopandas as gpd, shapely
import statestreams, troutcal

HALF = troutcal.HALF
RUNNING = r"(?i)\b(?:brook|river|creek|stream|run|branch|fork|outlet|prong)\b"     # a stream's name (troutdata.RUNNING)
DH_BONUS = 1.2
HOLD = 2                        # half-months stocked fish count as there after the last stocking
WADE_GRAD = (0.5, 5.0, 8.0)     # best from, best to, soft (points past either end to nothing)
WADE_Q, WADE_FLOOR = (300.0, 3000.0), 0.5
WEIGHTS = (0.35, 0.20, 0.25, 0.20)    # temp_s, season length, size, wading
SEASON_FULL = 16                # half-months of season for full credit: 8 months
OUT_OF_SEASON = 0.35            # the "When" colours outside the season: holdover fish only
# Stocking amount (the user, 2026-12-01: "Fish counts where published"): where the state publishes how many trout it
# stocks on a water (PFBC's sections, Vermont's stocking search), x AMOUNT[2] at AMOUNT[0] fish per mile a year or
# fewer to x AMOUNT[3] at AMOUNT[1] or more, on a log scale; x 1 at their geometric middle. Where no count is
# published, x 1: no reach is marked down for missing data. The ends: the 10th and 90th percentiles of fish per mile,
# by miles, over the counted stocked reaches of the maps that have counts (2026-12-01: se_pa 168 mi, PFBC's planned
# 2026 allocations, median 1,050 a mile; ne_ct 234 mi, CT DEEP's actual 2025 stockings, median 420; central_vt 147 mi,
# Vermont's actual 2026 stockings, median 272): 170 and 1,551; x 1 at about 510 a mile, their geometric middle
AMOUNT = (170.0, 1550.0, 0.85, 1.15)
# a count is spread over a mile at least: a stocked water is fished along about that much, though a source's line for
# it can be shorter (CT DEEP's Choate Brook: 355 trout on 0.12 mi of line would read 2,900 a mile)
FISH_MIN_MI = 1.0

# half-month of a date: 0 = Jan 1-15 ... 23 = Dec 16-31
hm = lambda m, d: 2 * (m - 1) + (1 if d >= 16 else 0)


def span(a, b):
    """The half-months from a to b, round the year."""
    out, h = [], a
    while True:
        out.append(h)
        if h == b:
            return out
        h = (h + 1) % HALF


# ---- delayed harvest, by state: its catch-and-release window (first and last half-month, as the rule's dates fall)
# and the rule in the state's words. From each agency's 2025-2026 regulations (stocked-score.md in the overview's
# notes lists the pages); the one legal season the maps show (the user, 2026-12-01). TWRA's stocking sites carry their
# own window ("Catch-and-release season is Oct. 1 - Feb. 28"), read by dh_window()
DH = {
    "NC": dict(win=(hm(10, 1), hm(6, 1)), dates="Oct 1 to the Friday before the first Saturday in June",
               rules="catch and release, single-hook artificial lures only, no bait; on the first Saturday in June "
                     "anglers under 16 only, 6 am to noon; then hatchery-supported rules (NCWRC)"),
    "GA": dict(win=(hm(11, 1), hm(5, 14)), dates="Nov 1 to May 14",
               rules="catch and release, single-hook artificial lures only (GA DNR)"),
    "SC": dict(win=(hm(11, 1), hm(5, 14)), dates="Nov 1 to May 14",
               rules="catch and release, single-hook artificial lures only (SCDNR)"),
    "VA": dict(win=(hm(10, 1), hm(5, 31)), dates="Oct 1 to May 31",
               rules="catch and release, artificial lures only; trout may be kept June 1 to Sept 30 (VA DWR)"),
    "PA": dict(win=(hm(9, 1), hm(6, 14)), dates="the day after Labor Day to June 14",
               rules="catch and release, artificial lures and flies only; from June 15 to Labor Day 3 trout a day may "
                     "be kept; open all year (PFBC)"),
    "TN": dict(win=(hm(10, 1), hm(2, 28)), dates="Oct 1 to Feb 28",
               rules="catch and release, artificial lures only, no bait (TWRA)"),
}
# ---- when each programme is stocked (first and last half-month), from the agencies' published schedules (2025-2026;
# the pages are in stocked-score.md in the overview's notes), where the source has no dates of its own. prog is
# 11_context.py's stock_prog: "<state>:<programme>" or "<state>"
PROGRAMS = {
    "NC:HS": (hm(3, 1), hm(7, 15)),       # hatchery supported: March to June, some into July
    "NC:DH": (hm(10, 1), hm(5, 31)),      # delayed harvest: Oct, Nov, Mar, Apr, May (the DH window stands)
    "EBCI": (hm(3, 16), hm(11, 30)),      # Cherokee's Enterprise Waters: the tribal season, stocked through it
    "TN:seasonal": (hm(3, 1), hm(9, 30)),
    "TN:winter": (hm(12, 1), hm(2, 28)),
    "GA:stocked": (hm(3, 1), hm(10, 31)),  # "begins in March and continues through October"
    "GA:DH": (hm(11, 1), hm(5, 14)),
    "VA:stocked": (hm(10, 1), hm(5, 31)),  # October to May
    "VA:DH": (hm(10, 1), hm(5, 31)),
    "PA:stocked": (hm(3, 1), hm(5, 31)),   # late February to the opener, in-season April and May
    "PA:DH": (hm(3, 1), hm(5, 31)),
    "DE": (hm(3, 16), hm(4, 30)),          # April, before and after the opener
    "CT": (hm(3, 1), hm(5, 15)),           # late February to mid-May
    "VT": (hm(4, 1), hm(5, 31)),           # spring
}       # (California: CDFW's own plants of the last 12 months, by water; Oregon and Washington: the weeks ODFW's schedule
        # and WDFW's plants give, troutdata.py: no programme)


def dh_window(state, text=None):
    """(first, last half-month, dates in words, rules) of a delayed-harvest section in `state`; the source's own
    window where it gives one ("Catch-and-release season is Oct. 1 - Feb. 28"); None where the state has none."""
    d = DH.get(state)
    if isinstance(text, str):
        m = re.search(r"(\w{3})\w*\.? (\d+)\s*[-–]\s*(\w{3})\w*\.? (\d+)", text)
        if m:
            mon = lambda s: ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"].index(s.lower()) + 1
            a, b = hm(mon(m.group(1)), int(m.group(2))), hm(mon(m.group(3)), int(m.group(4)))
            return a, b, f"{m.group(1)} {int(m.group(2))} to {m.group(3)} {int(m.group(4))}", (d or {}).get("rules", "catch and release")
    return None if d is None else (*d["win"], d["dates"], d["rules"])


def dh_words(state, text=None):
    """The popup's words for a delayed-harvest section: "Delayed harvest Oct 1 to the first Saturday in June: catch and
    release, ..."; None where the state has no window."""
    w = dh_window(state, text)
    return None if w is None else f"Delayed harvest {w[2]}: {w[3]}"


def sx_season(sx):
    """The half-months of the season an sx string gives (its fifth field: runs "ab,cd" of troutcal.CHARS letters)."""
    t = (sx or "").split(" ")
    if len(t) < 6 or not t[5]:
        return set()
    out = set()
    for r in t[5].split(","):
        out.update(span(troutcal.CHARS.index(r[0]), troutcal.CHARS.index(r[1])))
    return out


def when_values(ss, sx, cal):
    """The "When" colours' values of a stocked reach, per half-month (tiles.py hs): ss x the trout calendar's score
    then, x OUT_OF_SEASON outside its season (holdover fish only); None without a calendar. map3d.html reads them as it
    reads the fish score's (hm)."""
    if ss is None or not cal:
        return None
    inn = sx_season(sx)
    return [int(math.floor(ss * c["score"] / 100 * (1.0 if h in inn else OUT_OF_SEASON) + 0.5)) for h, c in enumerate(cal)]


def season(prog, dh_state=None, dh_text=None, dated=None):
    """The reach's season (sorted half-months) and how it was set: "dh" (the window); "programme" (PROGRAMS, with the
    half-months of its own stocking dates in `dated`); "dated" (those dates alone: no programme, CDFW's plants); each
    stocking with HOLD half-months after it. ([], None) where none is known."""
    if dh_state:
        w = dh_window(dh_state, dh_text)
        if w:
            return sorted(span(w[0], w[1])), "dh"
    hs = set()
    for h in dated or ():
        hs.update(span(h, (h + HOLD) % HALF))
    p = PROGRAMS.get(prog) or PROGRAMS.get(str(prog).split(":")[0])
    if p:       # (the source's last stocking adds its weeks to the programme's months, where they fall outside them)
        hs.update(span(p[0], (p[1] + HOLD) % HALF))
    return (sorted(hs), "programme" if p else "dated") if hs else ([], None)


def runs_text(hs):
    """'Oct 1–Jun 15' style words for a set of half-months (its runs round the year)."""
    if not hs:
        return ""
    on = [h in set(hs) for h in range(HALF)]
    if all(on):
        return "all year"
    start = next(h for h in range(HALF) if on[h] and not on[(h - 1) % HALF])
    out, h = [], start
    for _ in range(HALF):
        if on[h] and not on[(h - 1) % HALF]:
            a = h
        if on[h] and not on[(h + 1) % HALF]:
            out.append((a, h))
        h = (h + 1) % HALF
    MON, LAST = troutcal.MON, [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    w = lambda h, end: f"{MON[h // 2]} {(LAST[h // 2] if h % 2 else 15) if end else (16 if h % 2 else 1)}"
    return ", ".join(f"{w(a, False)}–{w(b, True)}" for a, b in out)


def band(x, lo, hi, soft):
    return min(max(1 - max(max(lo - x, x - hi), 0.0) / soft, 0.0), 1.0)


def wading(gr, q):
    g = band(gr, *WADE_GRAD)
    if q is None or not np.isfinite(q) or q <= WADE_Q[0]:
        return g
    f = min(max(math.log10(q / WADE_Q[0]) / math.log10(WADE_Q[1] / WADE_Q[0]), 0.0), 1.0)
    return g * (1 - (1 - WADE_FLOOR) * f)


def in_season(p, tab, hs):
    """(temp_s, flow_s, mean water temperature C) over the season's half-months, from the trout calendar's own parts
    (troutcal.half on the page's record p); None where the calendar can't be worked out for the reach."""
    P = troutcal.prep(p, tab)
    if P is None or not hs:
        return None
    curve = tab["thermal"]["trout"]
    tt, ff, TT = [], [], []
    for h in hs:
        c = troutcal.half(P, p, tab, h)
        tt.append(troutcal._lin(curve, c["T"]))
        ff.append(c["sQ"] * c["dry"] * c["sI"])
        TT.append(c["T"])
    return sum(tt) / len(tt), sum(ff) / len(ff), sum(TT) / len(TT)


def length(n):
    return min(n / SEASON_FULL, 1.0)


def amount(pm):
    """The stocking-amount factor from trout stocked per mile a year (None or NaN: no count published, 1)."""
    if pm is None or not np.isfinite(pm) or pm <= 0:
        return 1.0
    f = (math.log10(pm) - math.log10(AMOUNT[0])) / (math.log10(AMOUNT[1]) - math.log10(AMOUNT[0]))
    return AMOUNT[2] + (AMOUNT[3] - AMOUNT[2]) * min(max(f, 0.0), 1.0)


def combine(Q, Tm, Ln, S, Wd, dh, B, F=1.0):
    """The score as the page works it out (map_score.js ssParts), before rounding."""
    x = 100 * Q * (WEIGHTS[0] * Tm + WEIGHTS[1] * Ln + WEIGHTS[2] * S + WEIGHTS[3] * Wd) * (DH_BONUS if dh else 1.0) * F * B
    return min(max(x, 0.0), 100.0)


def _dec(v, d=None):
    t = repr(float(v)) if d is None else f"{v:.{d}f}"
    if "." in t and "e" not in t:
        t = t.rstrip("0").rstrip(".")
    t = "0" if t in ("", "-0") else t
    return t.replace("0.", ".", 1) if t.startswith(("0.", "-0.")) else t


def parts(Q, Tm, S, Wd, Tc, hs, how, dh, B, score, F=1.0):
    """sx: the stocked score's terms for the page (map_score.js ssParts), space-separated: flow_s, temp_s, size,
    wading, the season's mean water temperature (C, one decimal), the season as runs of half-months ("18-10", "4-17";
    troutcal.CHARS letters), how it was set (d dh, r dated records, p programme); flags D (delayed harvest), F<the
    stocking-amount factor> (where a count is published) and B<burn>.
    The four terms carry three decimals, or more where that takes the page's sum off the score; None where none does."""
    on = [h in set(hs) for h in range(HALF)]
    runs = []
    if all(on):
        runs = [(0, HALF - 1)]
    else:
        for h in range(HALF):
            if on[h] and not on[(h - 1) % HALF]:
                e = h
                while on[(e + 1) % HALF]:
                    e = (e + 1) % HALF
                runs.append((h, e))
    ch = troutcal.CHARS
    head = [f"{Tc:.1f}", ",".join(ch[a] + ch[b] for a, b in runs), {"dh": "d", "dated": "r", "programme": "p"}[how]]
    for d in (3, 4, 5, 6, 8, None):
        q_, t_, s_, w_ = (_dec(v, d) for v in (Q, Tm, S, Wd))
        fl = (["D"] if dh else []) + ([f"F{_dec(F, d)}"] if F != 1 else []) + ([f"B{_dec(B, d)}"] if B != 1 else [])
        b_ = float(fl[-1][1:]) if B != 1 else 1.0
        f_ = float(next(x for x in fl if x[0] == "F")[1:]) if F != 1 else 1.0
        if round(combine(float(q_), float(t_), length(len(hs)), float(s_), float(w_), dh, b_, f_)) == score:
            return " ".join([q_, t_, s_, w_] + head + fl)
    return None


def score_reaches(props, s_show, tab):
    """For each drawn reach (props: the pages' records; s_show: its rows, with stock_prog etc. from 11_context.py and
    the fish score's t_big, t_burn): (ss, sx, sw, _) lists: the stocked score (None where the reach doesn't qualify
    or the calendar can't be worked out), its terms string and its season's half-months (the "When" values are
    tiles.py's: when_values). tab = LBL["cal"]."""
    n = len(props)
    ss, sx, sw, hsv = [None] * n, [None] * n, [None] * n, [None] * n
    if tab is None or "stock_prog" not in s_show:
        return ss, sx, sw, hsv
    prog = s_show["stock_prog"].to_numpy(object)
    dh_st = s_show["stock_dh"].to_numpy(object) if "stock_dh" in s_show else np.full(n, None, object)
    dh_tx = s_show["stock_dh_text"].to_numpy(object) if "stock_dh_text" in s_show else np.full(n, None, object)
    dated = s_show["stock_h"].to_numpy(object) if "stock_h" in s_show else np.full(n, None, object)
    big = pd.to_numeric(s_show["t_big"], errors="coerce").to_numpy(float)
    fpm = pd.to_numeric(s_show["stock_fish_pm"], errors="coerce").to_numpy(float) if "stock_fish_pm" in s_show \
        else np.full(n, np.nan)
    burn = pd.to_numeric(s_show["t_burn"], errors="coerce").fillna(1.0).to_numpy(float)
    recs = props.to_dict("records")
    for i in range(n):
        if not isinstance(prog[i], str) or not prog[i]:
            continue
        dh = isinstance(dh_st[i], str) and bool(dh_st[i])
        dhs = [troutcal.CHARS.index(c) for c in dated[i]] if isinstance(dated[i], str) and dated[i] else None
        hs, how = season(prog[i], dh_st[i] if dh else None, dh_tx[i] if dh else None, dhs)
        p = recs[i]
        r = in_season(p, tab, hs)
        if r is None:
            continue
        Tm, Q, Tc = r
        S = min(max(math.log10(max(big[i], 1e-9)) / math.log10(50), 0.0), 1.0) if np.isfinite(big[i]) else 0.0
        q = p.get("q")
        Wd = wading(float(p["gr"]), None if q is None or (isinstance(q, float) and math.isnan(q)) else float(q))
        F = amount(fpm[i])
        x = combine(Q, Tm, length(len(hs)), S, Wd, dh, burn[i], F)
        sc = int(np.round(x))          # numpy's round (half to even), as the page's rint
        st = parts(Q, Tm, S, Wd, Tc, hs, how, dh, burn[i], sc, F)
        if st is None:
            continue
        ss[i], sx[i], sw[i] = sc, st, hs
    return ss, sx, sw, hsv


# ---- which reaches are stocked (11_context.py) ----
STOCK_SHARE = 0.5      # of a reach's line a stocked line must lie along (within STOCK_M) for the reach to be stocked
STOCK_OWN_SHARE = 0.25  # ... or this much where the stocked line names the reach's own creek (same_water)
STOCK_M = 30.0          # read this far from the stocked lines (themselves buffered 25 m: troutdata._stocked)
STOCK_PT_M = 3000.0     # a stocking site counts for its creek, by name, this far along it
STOCK_LEFT_SHARE = 0.25 # a line that marks no reach by these: the reaches of its creek's name that hold this much of what the line covers
STOCK_LEFT_M = 150.0    # ... where it covers this much of them in all (less is a line that crosses a mouth)
STOCK_OTHER_SHARE = 0.8 # a line none of whose name is drawn there: the one creek that holds this much of what it lies along, under the map's name for it
WHOLE_SHARE = 0.75     # from this much of a reach's line up the record is the whole reach's; less is "part of this stretch"
SAME_CREEK_M = 150.0   # lines of one name closer than this are one creek (a point's record stays on the creek nearest it)


def marked(s, rec, same_water, norm, CRS):
    """Which reaches a set of stocking records marks: the one test behind the card's stocking year, the species a stocking names
    (11_context.py's trout_attrs) and the stocked score (attrs), so that they agree (2026-12-29: the card's records were each
    one point, carried to every reach of the creek's name within 5 km; Virginia's 318 stocked miles showed as 872).
    rec: Name, geometry (a stocked line, buffered, an area, or a site's point) and, where the records are of several years,
    year; somewhere: the line is the creek its list names, the list doesn't say where on it.
    A line marks a reach it lies along over STOCK_SHARE of its length, or STOCK_OWN_SHARE where it names the reach's own creek;
    lines are taken together, the newest year's first (a reach is a year's where the lines of that year and later pass). A
    named reach reads only lines of its own name: one named otherwise is a tributary at its mouth, not the stocked water
    (Rottenwood Creek's last reach beside the Chattahoochee's delayed-harvest line). An unnamed reach goes by the share alone.
    A line that marks nothing so, short on long reaches, still marks its creek: the reaches of its name that hold STOCK_LEFT_SHARE
    of what it covers, as "part" (Peters Mill Creek's 1.2 miles on reaches of 5.9 and 3.1).
    A line that still marks nothing and lies along no creek of its name lies on a water the map names otherwise (the state's
    Pads Creek is NHD's South Fork Pads Creek, its North Fork South Branch NHD's North Fork South Branch Potomac River): it marks
    the reaches it lies along over STOCK_SHARE of the one creek that holds STOCK_OTHER_SHARE of what it lies along.
    A point marks its creek within STOCK_PT_M, by name, and only the creek nearest it (two Deer Creeks), else the nearest reach
    within 300 m and its creek within 1.5 km.
    Reaches lying in a lake are left out. Returns (i, k, share, where), i the reach's row in s, k the record's index label, where
    "here" (the record's line lies along the reach), "part" (along less than WHOLE_SHARE of it) or "creek" (somewhere on this
    creek: a site near by, or a list that says no more)."""
    s = s.reset_index(drop=True)
    names = s["name"] if "name" in s else pd.Series(None, index=s.index, dtype=object)
    lake = s["in_lake"].fillna(False).astype(bool).to_numpy() if "in_lake" in s else np.zeros(len(s), bool)
    if "water_class" in s:
        lake = lake | s["water_class"].astype(str).eq("reservoir").to_numpy()
    out, pt = [], rec.geom_type.eq("Point").to_numpy()
    some = rec["somewhere"].fillna(False).astype(bool) if "somewhere" in rec else pd.Series(False, index=rec.index)
    year = pd.to_numeric(rec["year"], errors="coerce").fillna(0) if "year" in rec else pd.Series(0, index=rec.index)
    line = rec[~pt]
    if len(line):
        zone = line.geometry.buffer(STOCK_M)
        reach = gpd.GeoDataFrame({"i": np.arange(len(s))}, geometry=s.geometry.values, crs=s.crs)
        j = gpd.sjoin(reach[~lake], gpd.GeoDataFrame({"k": zone.index}, geometry=zone.values, crs=CRS), predicate="intersects")
        # a line named for no stream (GA DNR's "Morgan Falls T.W.", "Blue Ridge T.W.") takes the name of the creek it
        # lies along most (the named reaches it covers, by length), so that creek's reaches read it by name
        called = line.Name.fillna("").astype(str).copy()
        stream_ = called.str.contains(RUNNING)
        if (~stream_).any():
            nm_ = gpd.GeoDataFrame({"n": names.values}, geometry=s.geometry.values, crs=s.crs)
            nm_ = nm_[nm_.n.notna() & nm_.n.astype(str).ne("") & ~lake]
            for k in line.index[~stream_]:
                near = nm_[nm_.intersects(zone.at[k])]
                if len(near):
                    by = near.geometry.intersection(zone.at[k]).length.groupby(near.n.values).sum()
                    called.at[k] = by.idxmax()
                    stream_.at[k] = True
        left = {}       # line -> {reach: metres of it the line covers}, on the reaches of the line's own creek
        for i, g_ in j.groupby("i"):
            ln, ks = s.geometry.iat[i], np.sort(g_.k.unique())      # (two lines that lie along it alike: always the first read, not the join's order)
            own = [k for k in ks if same_water(names.iat[i], called.at[k])]
            if isinstance(names.iat[i], str) and names.iat[i]:
                ks = np.array([k for k in own if stream_.at[k]])
                if not len(ks):
                    continue
                own = [k for k in own if k in ks]
            L = max(ln.length, 1e-9)
            share = lambda kk: ln.intersection(shapely.union_all(zone.loc[kk].values)).length / L if len(kk) else 0.0
            for y in sorted(set(year[ks]), reverse=True):
                kk, oo = [k for k in ks if year.at[k] >= y], [k for k in own if year.at[k] >= y]
                sh = share(kk)
                if sh >= STOCK_SHARE - 1e-9 or (oo and share(oo) >= STOCK_OWN_SHARE - 1e-9):
                    for k in kk:
                        if year.at[k] == y:
                            out.append((i, k, round(sh, 2), "creek" if some.at[k] else "here" if sh >= WHOLE_SHARE else "part"))
            for k in own:
                left.setdefault(k, {})[i] = ln.intersection(zone.at[k]).length
        # a listed water is never left without a mark because its line is short on long reaches (2026-12-30); the newest year's lines first
        for y in sorted({year.at[k] for k in left}, reverse=True):
            has = {i for i, *_ in out}
            for k, m_ in left.items():
                if year.at[k] != y or has & set(m_) or sum(m_.values()) < STOCK_LEFT_M:
                    continue
                out += [(i, k, round(v / max(s.geometry.iat[i].length, 1e-9), 2), "creek" if some.at[k] else "part")
                        for i, v in m_.items() if v >= STOCK_LEFT_SHARE * sum(m_.values())]
        # a line on a water the map names otherwise (2026-12-30: 34 miles on seven waters of lexington_va), the newest year's first
        has, done = {i for i, *_ in out}, {k for i, k, *_ in out if isinstance(names.iat[i], str) and names.iat[i]}      # (a nameless side arm alone is no mark of the creek)
        rest = {k: g_.i.unique() for k, g_ in j.groupby("k") if k not in done and stream_.at[k] and sum(left.get(k, {}).values()) < STOCK_LEFT_M}
        for y in sorted({year.at[k] for k in rest}, reverse=True):
            new = []
            for k, at in rest.items():
                if year.at[k] != y:
                    continue
                m = pd.DataFrame({"i": np.sort(at)})
                m["m"] = [s.geometry.iat[i].intersection(zone.at[k]).length for i in m.i]
                m["sh"] = m.m / [max(s.geometry.iat[i].length, 1e-9) for i in m.i]
                m["n"] = [names.iat[i] if isinstance(names.iat[i], str) else "" for i in m.i]
                m = m[m.sh >= STOCK_SHARE - 1e-9]
                by = m[m.n.ne("")].groupby("n").m.sum()
                if not len(by) or by.max() < max(STOCK_LEFT_M, STOCK_OTHER_SHARE * m.m.sum()):
                    continue
                m = m[m.n.eq(by.idxmax())]
                if not has & set(m.i):
                    new += [(i, k, round(sh, 2), "creek" if some.at[k] else "here" if sh >= WHOLE_SHARE else "part") for i, sh in zip(m.i, m.sh)]
            out += new
            has |= {i for i, *_ in new}
    pts = rec[pt]
    if len(pts):
        given = statestreams.given(s)      # (a name from a state's lines alone: first as if the reach had none, then statestreams.lands)
        called, names = names, names.where(~given)
        nm = names.fillna("").map(norm)
        for k, e in pts.iterrows():
            at = s.sindex.query(e.geometry, predicate="dwithin", distance=STOCK_PT_M)
            at = np.sort(at[~lake[at]])
            if not len(at):
                continue
            d, own = s.geometry.iloc[at].distance(e.geometry), None
            same = np.array([same_water(names.iat[a], e.Name) for a in at], dtype=bool)
            if same.any():
                own = d[same]
                if len(own) > 1:                    # (the creek of the name nearest the site, not another of the name near by)
                    parts = shapely.get_parts(shapely.union_all(shapely.buffer(s.geometry.loc[own.index].values, SAME_CREEK_M)))
                    if len(parts) > 1:
                        its = min(parts, key=lambda p_: s.geometry.loc[own.index][s.geometry.loc[own.index].intersects(p_)].distance(e.geometry).min())
                        own = own[s.geometry.loc[own.index].intersects(its)]
            else:
                j_ = d.idxmin()
                if d[j_] <= 300:
                    own = d[(d <= 1500) & (nm.loc[d.index] == nm[j_])] if nm[j_] else d.loc[[j_]]
            sel = None if own is None else np.isin(at, own.index)
            sel = statestreams.lands(s.geometry.values[at], d, given[at] & np.array([statestreams.one_creek(called.iat[a], e.Name) for a in at], dtype=bool),
                                     sel if same.any() else None, sel)
            out += [(i, k, 0.0, "creek") for i in at[sel]] if sel is not None else []
    return pd.DataFrame(out, columns=["i", "k", "share", "where"])


def together(names, points, apart=10_000):
    """A number for each group of sites of one name that lie within `apart` m of one another: two waters of one name are two."""
    names, out = pd.Series(list(names)), {}
    pts = gpd.GeoSeries(list(points))
    for n_, i_ in names.groupby(names).groups.items():
        zone = shapely.get_parts(shapely.union_all(shapely.buffer(pts.loc[i_].values, apart / 2)))
        out.update({k: int(np.argmin([z.distance(pts[k]) for z in zone])) for k in i_})
    return [out.get(k, 0) for k in range(len(names))]


WHERE_RANK = {"here": 0, "part": 1, "creek": 2}
SOMEWHERE = "somewhere on this creek"
def where_words(where, share):
    """The card's words for a record that is not the whole reach's: "" for one that is."""
    return {"part": f"part of this stretch only, about {max(int(round(20 * share)) * 5, 5)}% of it", "creek": SOMEWHERE}.get(where, "")


def now_or_until(cs, year=None):
    """A reach's stocking, now or until when: cs with trout_attrs' and attrs' columns. stock_until: the last year a list or a
    report has its water, where no newer one does (it has no stocked water of today: attrs). Its card says so, and the reach
    is not stocked now. stock_where: attrs', else the last record's. A reach stocked now has its stocking year (trout_stocked) in any
    case, from the note's own year where it names one: a class of stocked streams (Georgia's "heavily stocked") is no dated record."""
    year = year or dt.date.today().year
    col = lambda c: cs[c] if c in cs else pd.Series(None, index=cs.index, dtype=object)
    last, now = pd.to_numeric(col("stocked_listed"), errors="coerce"), col("stock_prog").notna()
    cs["stock_until"] = last.where(~now & (last < year))
    cs["stock_where"] = col("stock_where").where(now, col("stocked_where"))
    said = pd.to_numeric(col("stock_note").astype("string").str.extract(r"\b(20\d\d)\b", expand=False), errors="coerce").fillna(year).clip(upper=year)
    had = pd.to_numeric(col("trout_stocked"), errors="coerce")
    cs["trout_stocked"] = had.where(~now, had.fillna(said.astype(float)))
    ev = col("trout_ev")
    cs["trout_ev"] = [f"stocked until {int(y_)}, on no list since" + (f" · {e_}" if isinstance(e_, str) and e_ else "") if y_ == y_ else e_
                      for y_, e_ in zip(cs.stock_until, ev)]
    return cs.drop(columns=[c for c in ("stocked_where", "stocked_listed") if c in cs])


def attrs(s, stock_w, same_water, norm, CRS):
    """Per reach (11_context.py's stock_attrs, with its name matching same_water and norm): stock_prog (the programme:
    "<state>:<programme>", stocked.PROGRAMS), stock_note (the agency's words), stock_where ("here", "part", "creek": marked),
    stock_dh (the state, on a delayed-harvest section), stock_dh_text (the source's own window, TWRA's), stock_h (the
    half-months its own records say it was stocked: CDFW's plants, CT DEEP's and GA DNR's last stocking). Which reaches a
    stocked line (an agency's stocked section or class) or site counts for: marked. A delayed-harvest line counts the same way
    on its own (a hatchery-supported river with a delayed-harvest section in it is delayed harvest only along the section).
    Nothing here changes the fish score."""
    cols = ["stock_prog", "stock_note", "stock_where", "stock_dh", "stock_dh_text", "stock_h", "stock_fish", "stock_fish_year",
            "stock_fish_kind", "stock_fish_pm", "stock_next", "stock_notice"]
    out = pd.DataFrame({"sid": s.sid.values, **{c: pd.Series([None] * len(s), dtype=object) for c in cols}})
    if not len(stock_w):
        return out
    s = s.reset_index(drop=True)
    names = s["name"] if "name" in s else pd.Series(None, index=s.index, dtype=object)
    st = stock_w.reset_index(drop=True)
    st["state"] = st.prog.str.split(":").str[0]
    hs_ = st["hs"] if "hs" in st else pd.Series(None, index=st.index, dtype=object)
    last_ = pd.to_datetime(st["last"], errors="coerce")
    # the half-months a source's own dates give: CDFW's plants (all of them), CT's and GA's last stocking
    st["dated"] = [h if isinstance(h, str) and h else (troutcal.CHARS[2 * (d.month - 1) + (d.day >= 16)] if pd.notna(d) else None)
                   for h, d in zip(hs_, last_)]
    got = {}        # reach row -> (priority, row of st, delayed harvest, where, share)
    hit = marked(s, st, same_water, norm, CRS)
    isline = ~st.point.astype(bool)
    dh_only = marked(s, st[isline & st.dh.astype(bool)], same_water, norm, CRS) if (isline & st.dh.astype(bool)).any() else hit[:0]
    dh_at = set(dh_only.i)
    zone = st.geometry[isline].buffer(STOCK_M)
    for i, g_ in hit[hit.k.map(isline).astype(bool)].groupby("i") if len(hit) else []:
        ln, ks = s.geometry.iat[i], list(g_.k)
        L = max(ln.length, 1e-9)
        own = [k for k in ks if same_water(names.iat[i], st.Name.at[k])]
        dh_ = [k for k in ks if st.dh.at[k]]
        dho = [k for k in dh_ if k in own]
        is_dh = bool(dh_) and i in dh_at
        pool = (dho or dh_) if is_dh else ([k for k in own if not st.dh.at[k]] or [k for k in ks if not st.dh.at[k]] or list(ks))
        # its own creek's line first; then a line from a report with its own dates (its latest stocking first)
        # where it lies along the reach as an own line must: an agency's dated daily report is not hidden behind
        # its undated list of stocked streams (lexington_va 2026-12-18: 10 VA and 16 WV stretches lost their
        # dates); then a line that says where before one that doesn't; then the longest along it
        def rank(k_):
            ov = ln.intersection(zone.at[k_]).length
            d_ = last_.at[k_]
            dated = pd.notna(d_) and ov / L >= STOCK_OWN_SHARE - 1e-9
            return (k_ in own, dated, d_ if dated else pd.Timestamp.min, bool(g_["where"][g_.k.eq(k_)].ne("creek").any()), ov)
        k = max(pool, key=rank)
        # where: as the best placed of its records says (a creek's dated report on the state's own stocked line is there)
        w_ = min(g_["where"], key=WHERE_RANK.get)
        got[i] = (0, k, is_dh, w_, float(g_.share.max()))
    for i, k in hit.loc[~hit.k.map(isline).astype(bool), ["i", "k"]].itertuples(index=False) if len(hit) else []:
        # (CDFW's own plants of the last 12 months stand for a reach before its stocking plan's line: their
        # dates and words, where they reach it; the plan holds the rest of its water, 2026-12-03)
        e = st.loc[k]
        if (i not in got or got[i][0] > 0 and bool(e.dh) and not got[i][2]
                or got[i][0] == 0 and st.prog.at[got[i][1]] == "CA:plan" and e.prog == "CA"):
            got[i] = (1, k, bool(e.dh), "creek", 0.0)
    # fish per mile: a count over the miles its source gives (PFBC's section), else over the reaches its water's
    # records (fish_key) are read on here, as the map draws them
    fk = st["fish_key"] if "fish_key" in st else pd.Series(None, index=st.index, dtype=object)
    L_ = {}
    for i, (_, k, *_) in got.items():
        if isinstance(fk.at[k], str):
            L_[fk.at[k]] = L_.get(fk.at[k], 0.0) + s.geometry.iat[i].length / 1609.344
    for i, (pri, k, is_dh, w_, sh_) in got.items():
        r = st.loc[k]
        n_ = pd.to_numeric(r.get("fish"), errors="coerce")
        if isinstance(fk.at[k], str) and pd.notna(n_) and n_ > 0:
            mi_ = pd.to_numeric(r.get("fish_mi"), errors="coerce")
            mi_ = mi_ if pd.notna(mi_) and mi_ > 0 else L_.get(fk.at[k], 0.0)
            if mi_ > 0:
                out.iat[i, out.columns.get_loc("stock_fish")] = int(n_)
                out.iat[i, out.columns.get_loc("stock_fish_year")] = int(r.fish_year) if pd.notna(r.fish_year) else None
                out.iat[i, out.columns.get_loc("stock_fish_kind")] = r.fish_kind
                out.iat[i, out.columns.get_loc("stock_fish_pm")] = round(float(n_) / max(mi_, FISH_MIN_MI), 1)
        out.iat[i, out.columns.get_loc("stock_prog")] = r.prog
        more_ = where_words(w_, sh_)
        out.iat[i, out.columns.get_loc("stock_note")] = r.note + (f"; {more_}" if more_ and more_ not in str(r.note) and "somewhere on" not in str(r.note) else "")
        out.iat[i, out.columns.get_loc("stock_where")] = w_
        out.iat[i, out.columns.get_loc("stock_next")] = r.get("nxt") if isinstance(r.get("nxt"), str) else None
        out.iat[i, out.columns.get_loc("stock_notice")] = r.get("ntc") if isinstance(r.get("ntc"), str) else None
        out.iat[i, out.columns.get_loc("stock_dh")] = r.state if is_dh else None
        out.iat[i, out.columns.get_loc("stock_dh_text")] = r.dh_text if is_dh and isinstance(r.dh_text, str) else None
        out.iat[i, out.columns.get_loc("stock_h")] = r.dated
    return out
