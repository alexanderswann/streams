# Routing census

Where the terrain routing takes a creek's water off NHD HR's channel, counted per map. Read-only: nothing under the
root is written.

    python departures.py <root> <area> census/<area>.csv
    python dep_detail.py <root> <area> census/<area>.csv census/<area>_detail.csv
    python census_sum.py            # reads census/*_detail.csv in the current folder, writes census/significant.csv

`<root>` is a tree with that build's `data/derived/<area>`, `data/raw/<area>`, `data/raw/_national` (NHD HU4) and
`output/<area>/streams_drawn.gpkg`. A place counts when 1 km2 or more leaves NHD's network for 150 m or more. The
first census (12 maps, November 2026) found 2,764 places.
