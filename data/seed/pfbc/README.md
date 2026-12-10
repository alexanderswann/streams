# PFBC trout stocking schedule, 2026 season (seed)

Pennsylvania Fish and Boat Commission's trout stocking schedule (fbweb.pa.gov/TroutStocking): every stocking of the
2026 season in all 67 counties, read 2026-12-10 one county per request, a few seconds apart. Public agency data, no
licence stated; credited in credits.py (pfbc).

PFBC shows only the current season and replaces it each spring. troutdata.py's `_pfbc_dated()` reads the live
schedule first and keeps each year's last read in netfetch's cache. It falls back to this file only when a county's
2026 schedule can be read neither live nor from that cache, for example on a new machine after PFBC has replaced the
season.

Columns: county, water, section (PFBC's section number), week (1: a "week of" date), date (YYYY-MM-DD), species, meet
(meeting place), hatchery, regulation, upper / lower (the section's limits), upper_ll / lower_ll ("lat,lon").
