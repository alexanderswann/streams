"""What a test deploy of one map rebuilds (the overview's rule, 2026-12-02: page-only where it can, else 06_map, and
12_profiles if touched; the test site shows UI experiments, not a full rebuild).
    python plan.py <root> <map> <old scripts dir> [<new scripts dir> [<main's scripts dir>]]
<old scripts dir> holds the code the root's map was built with (the baseline's scripts/, or the last deploy's);
<new scripts dir> (default <root>/scripts) the code now (main + the patches). The files that differ are matched with the files each step loaded in
its latest run on this map (output/<map>/build_stamp.json, "code"). Prints one line, "none" or "do" and the actions:
    run:06_map              a file 06_map reads changed, other than the page code (then run:06p_pages after it, where
                            the code has the pages step)
    pages:06p_pages         the page code alone changed (pages.PAGE_FILES, pages.py, 06p_pages.py): the two map pages
                            written again by 06p_pages.py from the map as built, in seconds, no build slot (the user's
                            split of the map step, 2026-12-02; the page-only fast path)
    page:map3d.html         (code from before the pages step: 06_map wrote the pages) scripts/map3d.html changed: its
                            diff goes into the built pages (pagepatch.py)
    inline:<file>           (the same) a file 06_map inlined into the pages as it is changed: the new text replaces the
                            old in the pages (inline.py)
                            pages:, page: and inline: come only when every file 06_map reads that changed is page code
                            (the page-only fast path, 2026-12-02: no build slot); anything else means run:06_map
    run:12_profiles         a file 12_profiles reads changed, other than the pages
    copy:profiles.html      12_profiles: only the pages changed: the page is copied in, as the step itself does
then "changed <file>" lines, and "note <step>: <files>" for steps before 06_map that read a changed file: the test map
keeps their old output (deploy.sh says so; FROM=<step> rebuilds from there). Plumbing that changes no map (drivers,
build_stamp.py, netfetch.py, buildslot) is left out."""
import filecmp, json, os, re, subprocess, sys

root, area, old = sys.argv[1], sys.argv[2], sys.argv[3]
scr = sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] else os.path.join(root, "scripts")   # the code now, if not the root's
mainscr = sys.argv[5] if len(sys.argv) > 5 else None     # main's own code (no patches): its drift is noted, not rebuilt
PLUMBING = {"build_stamp.py", "netfetch.py"}
steps = subprocess.run([sys.executable, "build_stamp.py", "steps"], cwd=scr,
                       capture_output=True, text=True, check=True).stdout.split()
runs = list(json.load(open(os.path.join(root, "output", area, "build_stamp.json")))["runs"].values())


def files(d):
    out = set()
    for dp, dn, fn in os.walk(d):
        dn[:] = [x for x in dn if x != "__pycache__"]
        out |= {os.path.relpath(os.path.join(dp, f), d) for f in fn if not f.endswith(".pyc") and f != ".DS_Store"}
    return out


a, b = files(old), files(scr)
changed = sorted(f for f in a | b if (f in a) != (f in b) or not filecmp.cmp(os.path.join(old, f), os.path.join(scr, f),
                                                                              shallow=False))
changed = [f for f in changed if f not in PLUMBING and not f.endswith(".sh")]
read = {}
for r in runs:
    s = r.get("step")
    if s in steps:
        read.setdefault(s, set()).update(k.removeprefix("scripts/") for k in (r.get("code") or {}))
hit = {s: sorted(set(changed) & read.get(s, set())) for s in steps}
# a step's own script, new to this map (no run yet) or not in its record, and the changed modules a changed step
# script imports (a new step and its new module, e.g. 05f_falls.py and bedprofile.py, 2026-12-02: listed before as
# nothing, so a deploy had to be given FROM= by hand); for a step before 06_map they come out as a note with its FROM=
_mods = {f[:-3] for f in changed if f.endswith(".py") and "/" not in f}
for s in steps:
    if f"{s}.py" in changed:
        hit[s] = sorted(set(hit[s]) | {f"{s}.py"})
        sp = os.path.join(scr, f"{s}.py")
        if os.path.exists(sp):
            txt = open(sp).read()
            hit[s] = sorted(set(hit[s]) | {f"{m}.py" for m in _mods if m != s and
                                          re.search(rf"^\s*(?:import|from)\b[^\n]*\b{re.escape(m)}\b", txt, re.M)})
do = []
# each page template is named in the other step's record (06_map's code list holds profiles.html, 12_profiles' holds
# map3d.html: they mention them) but read by one step only: 06_map draws map3d.html, 12_profiles copies profiles.html
h6 = set(hit.get("06_map", [])) - {"profiles.html"}
h12 = set(hit.get("12_profiles", [])) - {"map3d.html"}
# the page code, by the code being deployed: what pages.py makes the pages of (06p_pages.py, since 2026-12-02), or before
# it the files 06_map put into the pages as they are (06_map.py: _page_file("<name>")). A map built before the pages step
# has no 06p_pages run, and 06_map's record names these files (its comments name map3d.html; its dead folium map reads
# some of the scripts, which change none of its files)
STEP_P = os.path.exists(os.path.join(scr, "06p_pages.py"))
if STEP_P:
    sys.path.insert(0, scr)
    import pages
    INLINE = set(pages.PAGE_FILES) | {"pages.py", "06p_pages.py"}
else:
    INLINE = set(re.findall(r'_page_file\("([^"]+)"\)', open(os.path.join(scr, "06_map.py")).read()))
PAGES = {"map3d.html", "profiles.html"} | INLINE
# 12_profiles' record names the maps' page code too (modules it imports mention those files: units.py, weblib.py), but
# it only copies profiles.html: the maps' page code is not its input (the sandbox's first build ran 12_profiles for it)
h12 -= INLINE
h6 |= {f for f in set(changed) & INLINE if STEP_P} | set(hit.get("06p_pages", []))     # the pages step's own code
# main's drift (the overview, 2026-12-02): a file the patches leave as main has it, changed on main since the root was
# built, and not page code: the test map keeps that step's old output (noted, as for the steps before 06_map), so a UI
# patch deploy stays on the page-only fast path. Page code from main still goes in. (deploy.sh: REBUILD_MAIN=1 runs it.)
drift = set()
if mainscr:
    same = lambda f: os.path.isfile(os.path.join(mainscr, f)) and os.path.isfile(os.path.join(scr, f)) and \
        filecmp.cmp(os.path.join(mainscr, f), os.path.join(scr, f), shallow=False)
    drift = {f for f in (h6 | h12) - PAGES if same(f)}
    h6, h12 = h6 - drift, h12 - drift
if h6:
    if h6 <= {"map3d.html"} | INLINE:
        do += ["pages:06p_pages"] if STEP_P else \
            (["page:map3d.html"] if "map3d.html" in h6 else []) + [f"inline:{f}" for f in sorted(h6 & INLINE)]
    else:
        do += ["run:06_map"] + (["run:06p_pages"] if STEP_P else [])
if h12:          # 12_profiles copies scripts/profiles.html beside its data; map3d.html is the maps' page, not its
    do.append("copy:profiles.html" if h12 == {"profiles.html"} else "run:12_profiles")
print("do " + " ".join(do) if do else "none")
for f in changed:
    print(f"changed {f}")
i6 = steps.index("06_map")
for s in steps[:i6]:          # config.py is read by every step: named once, not per step
    h = [f for f in hit.get(s, []) if f != "config.py" and f not in PAGES]     # the page code: named in comments, not read
    if h:
        print(f"note {s}: {', '.join(h[:5])}" + (" ..." if len(h) > 5 else "") +
              (f" (its own script changed: FROM={s})" if f"{s}.py" in h else ""))
if "config.py" in changed:
    print("note every step: config.py")
for s, h in (("06_map", sorted(drift & set(hit.get("06_map", [])))), ("12_profiles", sorted(drift & set(hit.get("12_profiles", []))))):
    if h:
        print(f"note {s} (main's change, not rebuilt): {', '.join(h[:5])}" + (" ..." if len(h) > 5 else ""))
