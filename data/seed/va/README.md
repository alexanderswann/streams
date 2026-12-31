# Virginia DWR's 2026 Catchable Trout Stocking Plan (seed)

The plan's list of designated stocked trout waters by county with each water's category (A: stocked 8 times Oct 1 to
May 31; B: 5 times to May 15; C: 3 times to Apr 30; CR catch and release, 3 times; DH delayed harvest, 3 times; U
urban, 5 times Nov 1 to Apr 15; + stocked outside the fee-fishing season) and flags (* National Forest water, (NSF)
one less stocking, (H) Heritage Day, ** fee-fishing section). Read from
https://dwr.virginia.gov/wp-content/uploads/media/catchable-trout-stocking-plan.pdf (2026 Freshwater Fishing &
Boating guide, 2 pages) on 2026-12-10 by troutdata._va_plan_rows. Public agency data, no licence stated; credited in
credits.py (va_dwr). troutdata._va_more reads the live PDF first and falls back to this file only when it can't.

# DWR's fingerling waters named in its Stocked Trout Management Plan (seed)

fingerling_waters_2026.csv: the three permit streams the Virginia Stocked Trout Management Plan (2026-2031), page 12, names as
receiving fingerling trout (https://dwr.virginia.gov/wp-content/uploads/media/Virginia-Stocked-Trout-Management-Plan.pdf, read
2026-12-29). The plan has no table of waters: its page 9 is a map of points, and its other fingerling waters are on a map alone.
DWR's reaches layer names more of them in its notes ("Fingerlings stocked once a year in spring"). Read by troutdata._va: a
special regulation alone does not say a reach is stocked.

warmwater_stocking_2023.csv: Virginia DWR's 2023 Warmwater Stocking Summary (dwr.virginia.gov/wp-content/uploads/media/2023-Warmwater-Stocking-Summary.pdf),
a scan with no text in it, read by eye on 2026-12-30: 260 stockings, none of them trout. Check: its walleye add up to the total it prints (2,075,274).
Left out: fish given to a university and surplus fish. A date printed as a range or cut off at the edge is its last day.
