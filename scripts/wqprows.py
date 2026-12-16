"""The Water Quality Portal's result rows (narrowResult) as readings, the one rule every reader of them uses
(watertemp.measured_sites, troutcal's seasons).

A Portal row is either a single reading or a statistic a provider computed from a logger's record. Statistic rows say so
in StatisticalBaseCode and ResultTimeBasisText, and two things about them differ from single readings:

- What they are. A day's mean or median stands for the day; a day's maximum or minimum, a 7-day average of daily
  maxima (Oregon DEQ's 7DADM), a range ("Delta"), a mode or the mean over a whole record does not, and taken as
  readings they pull a site's summer median up or down: in or_cascades 44,000 of the 79,000 July-August rows read
  before this rule were daily maxima, minima or 7-day statistics (Oregon DEQ, Warm Springs). Kept: means and medians
  (KEEP_STATS) over a day, a day's 24 hours, a month or no stated span; not over a week or the period of record
  (DROP_BASIS). A day's geometric mean (Warm Springs, 15,493 site-days in or_cascades with no other mean) is kept
  too: over a day's swing of a few degrees it sits within about 0.1 C (0.2 F) of the arithmetic mean.
- Which day. A provider that loads a logger's deployment as one activity dates every row by the deployment's start
  (ActivityStartDate) and the row's own day by AnalysisStartDate: CT DEEP's daily means in ne_ct (143,669 rows, 751
  deployments of about 140 days), where 38,382 rows of 319 sites fall in July-August by their own day and only 2,631
  by the deployment's start, 1,762 of those 2,631 days in September to June (630 in September, 336 in October,
  362 in December to February). A statistic row is dated by AnalysisStartDate where
  there is one, else by ActivityStartDate (Oregon DEQ's, Warm Springs' and the Park Service's rows, one activity a day).

A day's mean holds the whole day, so the daytime window that single readings are kept in (07:00-18:00, the target's
"daytime", watertemp.py) does not apply to it: Oregon's daily means are stamped 00:00, and the window dropped 23,941 of
them.
"""
import numpy as np, pandas as pd

KEEP_STATS = {"mean", "median", "daily geometric mean", "geometric mean"}
DROP_BASIS = {"7 day", "periodofrec", "period of record"}
DAY_HOURS = (7, 18)


def readings(res, units=None, lo=None, hi=None, fahrenheit=False, daytime=False):
    """res (narrowResult rows) as readings: v (the value; with fahrenheit, 'deg F' rows to C), date (the day measured),
    hour (the activity's start hour, NaN when none) and stat (True: a provider's mean or median). Rows that are other
    statistics are dropped; with daytime, single readings outside DAY_HOURS too (a missing hour is kept). units: the
    unit codes kept (lower case); lo/hi: the value range kept (after the conversion)."""
    r = res.copy()
    r["v"] = pd.to_numeric(r.ResultMeasureValue, errors="coerce")
    u = r["ResultMeasure/MeasureUnitCode"].astype(str).str.strip().str.lower()
    if fahrenheit:
        r.loc[u.eq("deg f"), "v"] = (r.v - 32) * 5 / 9
    if units is not None:
        r, u = r[u.isin(units)], u[u.isin(units)]
    code = (r["StatisticalBaseCode"] if "StatisticalBaseCode" in r else pd.Series(np.nan, index=r.index))
    basis = (r["ResultTimeBasisText"] if "ResultTimeBasisText" in r else pd.Series(np.nan, index=r.index))
    code, basis = code.astype("string").str.strip().str.lower(), basis.astype("string").str.strip().str.lower()
    stat = code.notna() & code.ne("")
    keep = ~stat | (code.isin(KEEP_STATS) & ~basis.fillna("").isin(DROP_BASIS))
    day = pd.to_datetime(r.ActivityStartDate, errors="coerce")
    if "AnalysisStartDate" in r:
        own = pd.to_datetime(r.AnalysisStartDate, errors="coerce")
        day = day.where(~stat | own.isna(), own)
    r["date"], r["stat"] = day, stat.to_numpy(bool)
    r["hour"] = pd.to_numeric(r["ActivityStartTime/Time"].astype(str).str[:2], errors="coerce") \
        if "ActivityStartTime/Time" in r else np.nan
    if daytime:
        keep &= r.stat | r.hour.between(*DAY_HOURS) | r.hour.isna()
    r = r[keep.to_numpy(bool) & r.date.notna() & r.v.notna()]
    if lo is not None:
        r = r[r.v.between(lo, hi)]
    return r
