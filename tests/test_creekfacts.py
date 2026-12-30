"""The card's one line "are trout proven here" (creekfacts.proof, map_shell.js proofWords): what each kind of trout record says, and that a
test that found none of a kind never reads as a listing of the creek. Run: python tests/test_creekfacts.py"""
import json, os, shutil, subprocess, sys
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, S)
os.environ.setdefault("AREA", "lexington_va")
import creekfacts as C

k = lambda *names: C._letters(", ".join(names))
BK, BN, RB = k("brook trout"), k("brown trout"), k("rainbow trout")
NOT = "DNA test for brook trout: not found, 2020"
DNA = "DNA test for brook trout: found, 2020 (USFS eDNAtlas; Virginia Department of Game and Inland Fisheries) (as of Dec 29)"
LIST = "Wild trout stream, class II (brook trout) (VA DWR)"
#        records                                                             the code                      the line
rows = [(None, None, "No survey here yet (many creeks have none)"),
        ("VA DWR fish record 2013: brook trout, brown trout (as of Dec 29)", f"f2013{k('brook trout', 'brown trout')}", "Trout proven here: brook and brown trout, 2013 survey"),
        # a DNA test that found none of its kind is no listing (95 stretches of the Lexington map with nothing else read "Listed as trout water")
        (NOT, f"t2020{BK}", "A 2020 DNA test found no brook trout"),
        (f"measured on this creek: a DNA test found no brook trout in 2020 · {NOT}", f"t2020{BK}", "A 2020 DNA test found no brook trout"),
        ("Survey for brook trout: not found, 1993", f"l1993{BK}", "A 1993 search found no brook trout"),
        ("Snorkel count for trout: not found, 2018", "l2018", "A 2018 search found no trout"),
        (f"{LIST} · {NOT}", f"w,t2020{BK}", "Listed as wild trout water; a 2020 DNA test found no brook trout"),
        (f"USGS fish sample 2016: brook trout · {NOT}", f"f2016{BK}", "Trout proven here: brook trout, 2016 survey"),
        # ... and one that found it is trout DNA in the water, no fish in hand
        (DNA, f"d2020{BK}", "Trout DNA in the water: brook trout, 2020"),
        (f"{LIST} · {DNA}", f"d2020{BK},w", "Trout DNA in the water: brook trout, 2020; listed as wild trout water"),
        (f"USGS fish sample 2021: brook trout · {DNA}", f"f2021{BK}", "Trout proven here: brook trout, 2021 survey"),
        # the surveyor's name with brackets in it
        ("Virginia DGIF (now DWR) boat electrofishing 2014: rainbow trout, brown trout; yearly since 2000", f"f2014{k('rainbow trout', 'brown trout')}", "Trout proven here: brown and rainbow trout, 2014 survey"),
        # hatchery fish in a sample are stocked, the wild ones beside them are not
        ("CT DEEP sample 2004: stocked brook trout (1), wild brook trout (13), stocked brown trout (5)", f"f2004{BK},k2004", "Trout proven here: brook trout, 2004 survey; also stocked"),
        ("CT DEEP sample 2014: stocked brown trout (4)", "k2014", "Stocked with trout (2014)"),
        ("pa class a pfbc reports fish sample 2010: brown trout, rainbow trout - hatchery", f"f2010{BN},k2010", "Trout proven here: brown trout, 2010 survey; also stocked"),
        ("stocked trout caught in 2019: brown trout (VA DWR sample)", "k2019", "Stocked with trout (2019)"),
        ("ODFW's 2026 schedule: 26,000 trout in 12 stockings, May 18 to Aug 10", "k2026", "Stocked with trout (2026)"),
        ("WDFW released 3,000 catchable trout here in 2026 (rainbow trout), in 1 plant, on May 18", "k2026", "Stocked with trout (2026)"),
        ("VA DWR stocked it 6x in 2026, last Oct 9, 2026 (Brook Trout, Brown Trout): Highland County (as of Dec 29)", "k2026", "Stocked with trout (2026)"),
        # a sighting is no survey
        ("VA DWR staff saw fish 2019: brown trout", "i2019", "Trout seen here in 2019; no survey yet"),
        ("iNaturalist: 2 trout sightings on this creek nearby, latest 2016", "i2016", "Trout seen here in 2016; no survey yet"),
        ("USGS NAWQA fish sample 2008: no trout (12 other species)", "x2008", "A 2008 survey found no trout here"),
        ("EDGE Engineering and Science for Appalachian Power boat electrofishing 2020: no trout found", "x2020", "A 2020 survey found no trout here"),
        # places and agencies whose names hold the words
        ("Trout water, designated use B2 (WVDEP): trout-entire (as of Dec 28): Fish Hatchery Run", "m", "Listed as trout water; no survey here yet"),
        ("Trout water (West Virginia Department of Natural Resources): Glade Run", "m", "Listed as trout water; no survey here yet"),
        (LIST, "w", "Listed as wild trout water; no survey here yet")]
got = [C.proof(t) for t, _, _ in rows]
assert got == [c for _, c, _ in rows], [(t, g, c) for (t, c, _), g in zip(rows, got) if g != c]
if shutil.which("osascript"):       # (a Mac's; the Linux builder has none)
    sh = open(f"{S}/map_shell.js", encoding="utf-8").read()
    names = {k(n): n for n in ("brook trout", "brown trout", "rainbow trout")}
    js = f"var window = globalThis; window.streamFilter = {{speciesName: c => ({json.dumps(names)})[c] || ''}}; const streamFilter = window.streamFilter;\n" + \
        sh[sh.index("  const yr = y =>"):sh.index("  // whose land: [the line's words")] + f"\nJSON.stringify({json.dumps(got)}.map(pf => proofWords({{pf}}).t))"
    said = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert said == [w for *_, w in rows], [(g, w) for g, (*_, w) in zip(said, rows) if g != w]
print("test_creekfacts: ok")
