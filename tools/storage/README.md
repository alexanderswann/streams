# Smaller storage (stages 1 to 4), 2026-12-16

The user approved stages 1 to 4 on 2026-12-03 ("Yes, go ahead"); the two optional steps (dropping hike_minutes, lossy
LERC for the lake lidar) were not approved and are not here. Everything below is lossless: every map reads the same
numbers as before.

## What changes

| stage | what | how | code that changes |
|---|---|---|---|
| 1 | raw elevation tiles and mosaics | ZSTD + floating-point predictor (`scripts/storage.py`) | `01_download_dem.py` writes them so; `convert_grids.py dem_tiles dem_10m` converts what is on disk |
| 1 | NHD's HU4 zips | moved to `/Volumes/Extreme/Claude/Fishing/archive/nhd_hu4_zips` | `02_download_vectors.py` reads the GeoPackage when it is there; `move_nhd_zips.py` |
| 1 | NLCD impervious (stored as served, uncompressed) | APFS compression (Mac) | none: `apfs_compress.py nlcd` |
| 2 | dem_cond (float64), dem_filled, hike_minutes | ZSTD + floating-point predictor | `03_hydrology.py`, `08_hike.py`; `convert_grids.py dem_cond dem_filled hike_minutes` |
| 3 | download caches, store, flow tables, OSM cells, range GeoPackages, national .gdb | APFS compression (Mac): same bytes, no reader changes | none: `apfs_compress.py` |
| 4 | NHD's HU4 GeoPackages | trimmed to the 7 layers the code reads (`scripts/nhdtrim.py`), then APFS compression | `02_download_vectors.py` trims a new download; `audit/scripts/nhd_layers_kept.py` fails when code names a dropped layer |

Stage 3 was planned as gzip in code (about 15 readers and writers to change). APFS compression saves the same
(measured in 64 KB pieces as APFS stores them, within 1 % of gzip) with no code change and the same bytes, so no map
can move. It is Mac-only; the Linux build machine has the room.

## Savings, measured 2026-12-16

Sizes are the project's files now; ratios from samples read in memory (2048 x 2048 windows of 3 files per grid family,
30 whole tiles, 10 to 12 files per table family; no copies on the Mac). Sizes in GB (decimal).

| stage | family | GB now | kept share | GB saved |
|---|---|---|---|---|
| 1 | dem_tiles (1,460 files) | 11.04 | 0.53 | 5.2 |
| 1 | dem_10m (103) | 8.04 | 0.68 | 2.6 |
| 1 | NHD HU4 zips (40) to the external drive | 7.28 | 0 | 7.3 |
| 1 | nlcd_impervious (102) | 0.60 | 0.12 | 0.5 |
| 2 | dem_cond (103, float64) | 8.87 | 0.70 | 2.7 |
| 2 | dem_filled (103) | 7.93 | 0.69 | 2.5 |
| 2 | hike_minutes (103) | 8.67 | 0.79 | 1.8 |
| 3 | caches: json, geojson, csv (513) | 3.87 | 0.35 | 2.5 |
| 3 | store GeoJSON (164) | 3.07 | 0.27 | 2.2 |
| 3 | OSM cells pickles (161) | 3.55 | 0.40 | 2.1 |
| 3 | flow: nf_batches, natural_flows, daily gauges | 2.56 | 0.23 | 2.0 |
| 3 | range GeoPackages (327) | 2.28 | 0.57 | 1.0 |
| 3 | national .gdb tables (sgmc, state hydro) | 2.01 | 0.56 | 0.9 |
| 3 | bathymetry CSV (3) | 0.47 | 0.19 | 0.4 |
| 4 | NHD HU4 GeoPackages (40): trim | 18.31 | 0.74 | 4.7 |
| 4 | the trimmed ones: APFS compression | 13.63 | 0.44 | 7.6 |
| | **all** | **102** | | **about 46** |

No gain, so left as they are: area_km2 (the predictor doubles it), flowdir, fill_depth, NDVI (int16, already deflate),
the lake lidar (lossless gains 1 %; lossy LERC not approved), output/ (rewritten by every build).

Not "half-size grids": every derived float grid is already float32, and dem_cond must stay float64 (FLAT_EPS is 1e-9 m;
float32's steps near 3,300 ft are 0.0024 in, 60,000 times coarser).

Read times: the ZSTD grids read 2 to 3 times faster than deflate (in-memory test); an APFS-compressed GeoPackage read
as fast as the plain one (1.08 vs 1.00 s for three bbox reads of a 118 MB test file).

## What the Mac actually gets back

APFS clones share blocks. A converted or compressed file is new blocks; the old ones stay used while any clone holds
them: today `baselines/pub_ef9097a` (data/raw and data/derived as of 2026-12-10), `baselines/.promote_undo`, and 39
scratch roots under /private/tmp/claude-501 that cloned data/raw. Until those clones go or are re-pointed, a stage
**uses** space instead of freeing it (stage 2 alone would take about 18 GB more). So on the Mac:

1. Run each stage with `--repoint baselines/pub_ef9097a` (both tools): a baseline file that holds the bytes the
   project's file had becomes a clone of the converted file. APFS compression leaves the bytes as they were; a ZSTD
   grid changes its bytes, not its cells. Needs the overview's OK, since the go-live checks read the baselines.
2. Clear finished scratch roots first, or after; they hold the rest.
3. Measure with `df` before and after each stage, never `du`.

Order and space needed at once (the largest single file): stage 4 trim (1.6 GB) then stage 3/4 APFS (1.6 GB), stage 1
zips (none: they leave), stage 1 and 2 grids (about 0.5 GB). Each tool skips files already done, so a stopped run
starts again where it stopped. All refuse to run while a pipeline step runs (`--force` to override).

## Commands (from the project root, at a quiet moment)

    .venv/bin/python scripts/nhdtrim.py                       # dry run: what each HU4 file would lose
    .venv/bin/python scripts/nhdtrim.py --run
    .venv/bin/python tools/storage/move_nhd_zips.py --run
    .venv/bin/python tools/storage/convert_grids.py --run [--repoint baselines/pub_ef9097a]
    .venv/bin/python tools/storage/apfs_compress.py --run [--repoint baselines/pub_ef9097a]
    .venv/bin/python audit/scripts/nhd_layers_kept.py         # whenever code that reads NHD changes

Files a step later rewrites come back plain: run `apfs_compress.py --run` after each publish (it only touches files
unchanged for 2 days).

## Proof (Linux build machine)

Build A (the base commit, data as it is), then convert and build B (this branch), both offline, then
`tools/storage/proof_check.py <A root> <B root>`: every map's data/derived and output must hold the same bytes or the
same content (grid cells bit for bit, GeoPackage features, table rows), 0 mi of lines moved, 0 fish-score moves.
