"""How much of a map's creeks a lidar-reading step read on lidar, kept per map and held against the map's previous
build (2026-12-10).

Why: on 2026-12-03 05f_falls ran for W NC, the Southern Sierra, Shasta/Lassen, the Oregon Cascades and Feather & Yuba on
a machine whose lidar store held 7-15 % of their creeks (the machine that built them before held 89-93 %). The step
went quietly down to its 10 m path, and the site lost 47 listed falls and 10-23 % of the finds without a word
(falls-finder/scorecard-live-17ca8f1 in the overview's notes). The class: any step that reads the lidar store can run
on a machine whose store lacks the map's tiles, and nothing said so.

Every step that reads the lidar store (05e_trace_lines, 05f_falls; any later one: one call) calls
    lidarshare.check(step, lidar_m, total_m)
once it knows how many metres of the creeks it looked at had lidar under them, before it writes its outputs. The share
is held against the map's record, output/<area>/lidar_share.json ({step: {share, lidar_mi, total_mi, at, ...}}):
  - no record for the step (a map's first build with this check): the share is recorded;
  - the share fell by more than LIDAR_SHARE_DROP points (default 5) from the record: the step stops (SystemExit)
    with a STOP line naming the likely cause (the lidar store on this machine lacks the map's tiles), the attempt is
    kept beside the record as "stopped" and the record itself is left as it was, so running again on the same
    machine stops again. The drivers (run_mid.sh, run_late.sh) then stop the map's build
    (`python lidarshare.py stopped <area> <step> <start>`) instead of going on without the step, as they do for its other
    failures;
  - otherwise (the same, more, or a drop within the allowance) the record takes the new share.
LIDAR_SHARE_OK=1 accepts a drop that is meant (a map's boxes changed, a survey withdrawn): the share is recorded with
"accepted" and the date, and batch.sh's gate row shows it as JUDGE until the next publish.

    python lidarshare.py show <area>
    python lidarshare.py stopped <area> <step> <t>   exit 0 (and the STOP line) when the step stopped here at or after
                                                     epoch second <t> (the drivers: the run's start)
    python lidarshare.py compare <now output dir> <old output dir> <map> ...
        batch.sh's gate row: one line a map, then "ALL <FAIL|JUDGE|ok> <numbers>": FAIL for a step stopped on a drop,
        or a share more than LIDAR_SHARE_DROP points under the live map's; JUDGE for an accepted drop; ok otherwise
        (a map whose live build has no record yet is listed as such)
Nothing here reads or changes what a step makes.
"""
import datetime, json, os, sys, time

MI = 1609.344
DROP = float(os.environ.get("LIDAR_SHARE_DROP", "5"))     # percentage points


def _path(out_dir):
    return os.path.join(out_dir, "lidar_share.json")


def load(out_dir):
    try:
        with open(_path(out_dir)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(out_dir, rec):
    os.makedirs(out_dir, exist_ok=True)
    tmp = _path(out_dir) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(rec, f, indent=1, sort_keys=True)
    os.replace(tmp, _path(out_dir))


def _store():
    try:
        import lidarstore
        return lidarstore.STORE
    except Exception:          # (the module needs its packages; the message only names the store)
        return os.environ.get("LIDAR_STORE", "the lidar store")


def judge(step, lidar_m, total_m, rec, accept=False, drop=DROP, now=None, reach_m=None):
    """(new record, STOP message or None). Pure: the unit test calls it.
    reach_m (LIDAR_STORE_ONLY builds): metres of those creeks the store holds lidar for. The step is then held to what
    the store can reach: a drop from the record that the store explains is taken (and shown as JUDGE in the gate row);
    it still stops when the step read less than the store reaches, or the store reaches under half of the record (a
    store that is not this map's)."""
    rec = {k: dict(v) for k, v in rec.items()}
    if not total_m > 0:                 # nothing read (no creek to trace): nothing to hold against the record
        return rec, None
    share = float(lidar_m) / float(total_m) if total_m > 0 else 0.0
    now = now or datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    new = dict(share=round(share, 4), lidar_mi=round(lidar_m / MI, 1), total_mi=round(total_m / MI, 1), at=now)
    old = rec.get(step, {})
    prev = old.get("share")
    fell = prev is not None and (prev - share) * 100 > drop
    held = None
    if reach_m is not None and fell:
        held = float(reach_m) / float(total_m)
        if (min(prev, held) - share) * 100 <= drop and held >= 0.5 * prev:
            accept = True
    if fell and not accept:
        rec.setdefault(step, {})["stopped"] = dict(new, t=round(time.time()))
        msg = (f"lidar along {100 * share:.0f}% of the creeks {step} reads ({new['lidar_mi']:,.0f} of "
               f"{new['total_mi']:,.0f} mi); this map's previous build had {100 * prev:.0f}% ({old.get('at', '?')}): "
               f"down {100 * (prev - share):.0f} points, more than the {drop:g} allowed. Likely cause: the lidar store on "
               f"this machine ({_store()}) lacks the map's tiles (a map built before where its lidar is, or the drive "
               f"not plugged in). Build the map where its lidar is, or fill the store; a drop that is meant: "
               f"LIDAR_SHARE_OK=1")
        return rec, msg
    if fell:
        why = "LIDAR_SHARE_OK" if held is None else f"LIDAR_STORE_ONLY (the store reaches {100 * held:.0f}%)"
        new["accepted"] = f"{why} on {now}: down from {100 * prev:.0f}%"
    rec[step] = new
    return rec, None


def check(step, lidar_m, total_m, reach_m=None):
    """From a step, before it writes its outputs: record the share, or stop the step on a drop."""
    from config import AREA, MAP_OUT
    rec, msg = judge(step, lidar_m, total_m, load(MAP_OUT), accept=os.environ.get("LIDAR_SHARE_OK") == "1",
                     reach_m=reach_m)
    _save(MAP_OUT, rec)
    if msg:
        print(f"STOP {AREA} {step}: {msg}", flush=True)
        raise SystemExit(3)
    if step not in rec:
        print(f"lidar share {step}: no creek to read", flush=True)
        return
    r = rec[step]
    print(f"lidar share {step}: {100 * r['share']:.0f}% ({r['lidar_mi']:,.0f} of {r['total_mi']:,.0f} mi)"
          + (f"; {r['accepted']}" if "accepted" in r else ""), flush=True)


def stopped(rec, area, step, since=0):
    """The STOP line when the step stopped on a drop at or after `since` (epoch seconds: the run's start; the drivers
    stop the map's build then), else None: an older stop is not this run's."""
    s = rec.get(step, {}).get("stopped")
    if not s or s.get("t", 0) < since:
        return None
    return (f"STOP {area} {step}: lidar along {100 * s['share']:.0f}% of its creeks ({s['at']}), below this map's "
            f"record of {100 * rec[step].get('share', 0):.0f}%; the map's build stops here (lidarshare.py; "
            f"LIDAR_SHARE_OK=1 for a drop that is meant)")


def compare(now_dir, old_dir, maps, drop=DROP):
    """[(map, verdict, text)]: the gate row's lines."""
    rows = []
    for m in maps:
        now, old = load(os.path.join(now_dir, m)), load(os.path.join(old_dir, m))
        bits, verdict = [], "ok"
        for step in sorted(set(now) | set(old)):
            n, o = now.get(step, {}), old.get(step, {})
            if "stopped" in n:
                s = n["stopped"]
                bits.append(f"{step} STOPPED at {100 * s['share']:.0f}% (record {100 * n.get('share', 0):.0f}%)")
                verdict = "FAIL"
                continue
            if "share" not in n:
                bits.append(f"{step} no record in this build (live {100 * o['share']:.0f}%)")
                verdict = "FAIL" if verdict == "FAIL" else "JUDGE"
                continue
            t = f"{step} {100 * n['share']:.0f}%"
            if "share" in o:
                t += f" (live {100 * o['share']:.0f}%)"
                if (o["share"] - n["share"]) * 100 > drop:
                    if "accepted" in n:
                        verdict = "FAIL" if verdict == "FAIL" else "JUDGE"
                        t += f" accepted ({n['accepted'].split(' on ')[0]})"
                    else:
                        verdict = "FAIL"
                        t += f" DOWN {100 * (o['share'] - n['share']):.0f} points"
            else:
                t += " (live: no record yet)"
            bits.append(t)
        rows.append((m, verdict, "; ".join(bits) or "no lidar-reading step recorded"))
    return rows


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["show"] and len(a) == 2:
        os.environ["AREA"] = a[1]
        from config import MAP_OUT
        print(json.dumps(load(MAP_OUT), indent=1, sort_keys=True))
    elif a[:1] == ["stopped"] and len(a) == 4:
        os.environ["AREA"] = a[1]
        from config import MAP_OUT
        msg = stopped(load(MAP_OUT), a[1], a[2], float(a[3]))
        if not msg:
            sys.exit(1)
        print(msg)
    elif a[:1] == ["compare"] and len(a) >= 4:
        R = compare(a[1], a[2], a[3:])
        for m, v, t in R:
            print(f"{m:<16} {v:<5} {t}")
        V = [v for _, v, _ in R]
        tot = "FAIL" if "FAIL" in V else "JUDGE" if "JUDGE" in V else "ok"
        by = "".join(f"; {k}: {' '.join(m for m, v, _ in R if v == k)}" for k in ("FAIL", "JUDGE") if k in V)
        new = sum("no record yet" in t for _, _, t in R)
        print(f"ALL {tot} {len(R)} map(s){by}" + (f"; {new} with no live record yet" if new else ""))
    else:
        print("usage: lidarshare.py show <area> | stopped <area> <step> | compare <now output dir> <old output dir> <map> ...")
        sys.exit(2)
