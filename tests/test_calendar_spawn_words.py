"""The calendar's spawning note says that a trout spawns here only where one is on record here (a capital in the reach's "sp"): one reported
nearby, or only designated or expected (a brook trout patch), is named as that (map_calendar.js spKnown, spawnGroups, spawnNow)."""
import os, subprocess, sys
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
S = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "map_calendar.js")).read()
def part(a, b):
    i = S.index(a)
    return S[i:S.index(b, i)]
if not os.path.exists(JSC):
    print("test_calendar_spawn_words: skipped (no JavaScriptCore here)")
    sys.exit()
js = "const tab = () => ({spawn: {spp: {B: 'brook', N: 'brown', R: 'rainbow'}}}), span = (a, b) => `${a}-${b}`;\n" + part("  const SPN = {", "  const spawnLine") + \
     part("  const spawnLine", "\n") + "\n" + part("  const spawnNow", "\n\n") + """
const run = p => [["brook", 18, 21, 5], ["brown", 18, 21, 5]].map(x => [...x, spKnown(p, x[0])]);
for (const p of [{sp: "BN"}, {sp: "bN"}, {sp: "N"}, {sp: "N", spn: "B:1.2:Mill Creek"}, {sp: ""}]) print([spawnLine(run(p)), spawnNow(run(p), 19).join(" | "), spawnNow(run(p), 2).join(" | ")].join("\\n"));
print(spawnNow([["brook", 18, 21, 5]], 19)[0]);"""
r = subprocess.run([JSC, "-e", js], capture_output=True, text=True)
assert r.returncode == 0, r.stdout + r.stderr
o = r.stdout.strip().split("\n")
assert o[0] == "brook and brown trout 18-21" and o[1].startswith("Brook and brown trout spawning: watch for redds") and o[2] == "Brook and brown trout eggs in the gravel: step around redds"
for i in (3, 6):        # only designated, or a patch with no fish on record
    assert o[i] == "brook trout (expected) 18-21 · brown trout 18-21", o[i]
    assert "Brook trout (expected): this is their spawning season" in o[i + 1] and "Brown trout spawning" in o[i + 1] and "Brook trout spawning" not in o[i + 1]
    assert "Brook trout (expected): any eggs are in the gravel now" in o[i + 2]
assert o[9].startswith("brook trout (reported nearby) 18-21") and o[12] == "brook and brown trout (expected) 18-21"
assert o[15].startswith("Brook trout spawning")      # (entries without the word: as troutcal.spawn() gives them)
# the insect samples' line: how many there are within the whole distance read, and how far the nearest is (never the one's
# number with the other's distance: "51 insect samples within 2 mi")
w = "const tab = () => ({fly: {smp: {km: 20}}});\n" + part("  const miles =", "  const flyLines") + "print(sampleWords({n: 51, km: 3.8})); print(sampleWords({n: 1, km: 0.2}));"
o = subprocess.run([JSC, "-e", w], capture_output=True, text=True).stdout.strip().split("\n")
assert o == ["✓ found in insect samples nearby (51 within 12 mi, the nearest 2 mi away)", "✓ found in insect samples nearby (one, 1 mi away)"], o
subprocess.run([JSC, "-e", "new Function(read(" + repr(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "map_calendar.js")) + "))"], check=True)
print("test_calendar_spawn_words: ok")
