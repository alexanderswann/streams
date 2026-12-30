"""All maps of one publish were made by one program (2026-12-30): each map's build_stamp.json holds, for every step and box, the content of the scripts
it ran with (scripts/build_stamp.py). Two maps whose step's own script differs say different things of the same water.

  FAILS     a step whose own script (scripts/<step>.py) has two contents among the maps judged, unless data/one_program_known.csv has a line for
            it: step, map, script (the first 7 or more characters of the content id the map ran with), why, date. The line holds for that content
            only, so the next difference is asked about again; a line without a reason or a day counts for nothing
  listed    steps with the same script but other helper modules, and the maps with no stamp of a step most of them have

The maps judged are those of this publish: AUDIT_AREAS, else every map in SITE_DIR.
    .venv/bin/python audit/scripts/one_program.py [area ...]
Writes one_program.csv: step, script, maps, commits, built."""
import collections, csv, json, os, re, sys
import sitefile
from common import NAMES, ROOT, SITE_DIR, TABLES

KNOWN = f"{ROOT}/data/one_program_known.csv"


def stamps(areas, folder=None):
    """{map: its runs}"""
    out = {}
    for a in areas:
        p = f"{folder or SITE_DIR}/{a}/build_stamp.json"
        if sitefile.exists(p):
            out[a] = json.loads(sitefile.read_text(p))["runs"]
    return out


def known(path=None):
    p = path or KNOWN
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    ok = [r for r in rows if len((r["why"] or "").split()) >= 4 and re.fullmatch(r"\d{4}-\d\d-\d\d", r["date"] or "") and len(r["script"] or "") >= 7]
    for r in rows:
        if r not in ok:
            print(f"  NOT COUNTED: the line for {r['step']} on {r['map']} has no reason, no day or no script")
    return ok


def sides(runs):
    """{step: {content of its own script: {map: [run, ...]}}}, and {step: {helper: {content: maps}}}"""
    own, helpers = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(list))), collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(set)))
    for a, rs in runs.items():
        for key, r in rs.items():
            step = r.get("step") or key.split("/")[0]
            for f, blob in (r.get("code") or {}).items():
                if os.path.basename(f) == f"{step}.py":
                    own[step][blob][a].append(r)
                else:
                    helpers[step][os.path.basename(f)][blob].add(a)
    return own, helpers


def judge(runs, rows):
    """[(step, ok, [(content, {map: runs}, why or None)])] of the steps with more than one content. The content most maps ran with is the
    publish's own; the others need a line."""
    out = []
    for step, by in sorted(sides(runs)[0].items()):
        if len(by) < 2:
            continue
        main = max(by, key=lambda b: (len(by[b]), max(r.get("ended", 0) for rs in by[b].values() for r in rs)))
        side = []
        for b, maps in sorted(by.items(), key=lambda x: -len(x[1])):
            left = [a for a in maps if not any(r["step"] == step and r["map"] == a and b.startswith(r["script"]) for r in rows)]
            side.append((b, maps, "most maps" if b == main else None if left else "explained"))
        out.append((step, all(w for _, _, w in side), side))
    return out


def main(areas):
    areas = areas or [a for a in NAMES if sitefile.exists(f"{SITE_DIR}/{a}/map3d_data.js")]
    runs, rows, table, bad = stamps(areas), known(), [], 0
    for a in areas:
        if a not in runs:
            bad += 1
            print(f"  BROKEN {a}: no build_stamp.json, nobody can say what it was made with")
    for step, ok, side in judge(runs, rows):
        bad += not ok
        print(f"  {'explained' if ok else 'BROKEN'} {step}: {len(side)} versions of its script")
        for b, maps, w in side:
            rs = [r for x in maps.values() for r in x]
            commits, last = sorted({str(r.get("commit"))[:8] for r in rs}), max(str(r.get("ended_at") or "") for r in rs)[:10]
            print(f"      {b[:8]} {len(maps)} maps ({', '.join(sorted(maps))}), commits {', '.join(commits[:4])}, last run {last}" + ("" if w == "most maps" else " (explained)" if w else "  <- needs a rebuild or a reason"))
            table.append([step, b[:12], " ".join(sorted(maps)), " ".join(commits), last])
    own, helpers = sides(runs)
    other = {s: sorted(f for f, by in fs.items() if len(by) > 1) for s, fs in helpers.items() if len(own[s]) == 1}
    n = collections.Counter(f for fs in other.values() for f in fs)
    if n:
        print(f"  listed: {sum(bool(v) for v in other.values())} steps with one script but other helpers: " + ", ".join(f"{f} ({k} steps)" for f, k in n.most_common(12)))
    if len(runs) > 2:
        for step in sorted({r.get("step") or k.split("/")[0] for rs in runs.values() for k, r in rs.items()}):
            has = [a for a, rs in runs.items() if any(k.split("/")[0] == step for k in rs)]
            if len(has) >= 0.7 * len(runs) and len(has) < len(runs):
                print(f"  listed: no run of {step} on record for {', '.join(sorted(set(runs) - set(has)))}")
    with open(f"{TABLES}/one_program.csv", "w", newline="") as f:
        csv.writer(f).writerows([["step", "script", "maps", "commits", "last run"], *table])
    print(f"one_program: {len(runs)} maps, " + (f"{bad} steps or maps not made by one program" if bad else "each step's script the same on all of them, or explained"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
