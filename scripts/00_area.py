"""Step 0: what an area's settings are, worked out from its outline (derive.py), for config.py.

Writes data/derived/<area>/_shared/area.json: the UTM zone holding most of the outline, the boxes (for an area given
only an outline, one box around it), each box's NHD 4-digit units (WBD), the states it reaches into, the area-specific
sources whose coverage it meets (sources.py), the lake depth surveys and state lake lists that cover it. config.py
fills in from this file whatever the area's entry leaves out: the zone and boxes where the entry gives none, and always the boxes' HU4 units, the
states, counties, sources, lake lists and depth surveys (no entry lists those by hand since 2026-12-03). It prints
where the worked-out zone differs from one the entry gives.

    AREA=fryingpan python 00_area.py
It downloads (the WBD service, once per box extent; the state outlines once). If that fails for an area whose entry
gives every value by hand, it says so and the build goes on with the hand values; for any other area it stops.
"""
import json, os, sys
os.environ["AREA_SETUP"] = "1"          # config.py loads an area with no worked-out settings yet
import config
import derive, sources

AREA = config.AREA
entry = config.AREAS[AREA]
OUT = f"{config.SHARED_DERIVED}/area.json"
try:
    got = derive.settings(AREA, entry)
except (RuntimeError, OSError) as e:     # netfetch's FetchError / NetworkDown, a file that can't be read
    if os.path.exists(OUT):              # the last worked-out settings stand (the outline hasn't changed offline)
        print(f"NOTE {AREA}: settings not worked out again ({str(e)[:160]}); {OUT} as it is")
        sys.exit(0)
    raise SystemExit(f"{AREA}: settings not worked out ({str(e)[:200]}), and none from before")

# ---- what differs from the values given by hand (the zone; boxes laid by hand keep theirs) ----
diff = []
if "crs" in entry and entry["crs"] != got["crs_derived"]:
    diff.append(f"crs: EPSG {entry['crs']} by hand; {got['crs_derived']} holds most of the outline")
print(f"{AREA}: zone EPSG {got['crs_derived']}; states {', '.join(f'{s} ({km:,.1f} km2)' for s, km in got['states_km2'].items()) or ', '.join(got['states'])}")
for k, r in got["ranges"].items():
    print(f"  box {k}: {r['bbox']} hu4 {', '.join(r.get('hu4', ())) or '(not worked out)'}")
_mm = got["summer_precip_mm"]
print(f"  counties: {len(got['counties'])}; July-September precipitation: "
      + ("unknown (outside PRISM's grid)" if _mm is None else f"{_mm / 25.4:.1f} in"))
print(f"  sources: {', '.join(got['sources']) or 'national only'}; lake depth surveys: "
      f"{', '.join(got['bathymetry']) or 'none'}; state lake lists: {', '.join(got['lake_states']) or 'none'}")
for d in diff:
    print(f"  {d}")

# ---- written only when it changed (its time then says when the settings last moved) ----
out = OUT
text = json.dumps(got, indent=1, sort_keys=True, default=list) + "\n"
old = open(out).read() if os.path.exists(out) else None
if text != old:
    with open(out + ".tmp", "w") as f:
        f.write(text)
    os.replace(out + ".tmp", out)
    print(f"  {'written' if old is None else 'updated'}: {out}")
else:
    print(f"  unchanged: {out}")
