"""The published baselines (baselines/pub_*, scripts/baseline.sh), newest first: the one place that says which is newest.

By the time written in each BASELINE.txt when it was made ("baseline pub_3066beb made 2026-12-25 01:09 EST"), never by a
file's time or by name: on 2026-12-25 the baseline of Dec 10 had been slimmed after a fresh one was made, which gave its
BASELINE.txt the newer file time, and the test site took it for the newest; wave_output.sh went by name, where ef9097a
stands after 3066beb. A BASELINE.txt without that line goes by its file time.
    python3 baselines.py [<folder>]          the newest one's name (exit 1: none)
    python3 baselines.py [<folder>] all      every name, newest first"""
import datetime as dt, glob, os, re, sys

ZONES = {"UTC": 0, "GMT": 0, "EST": -5, "EDT": -4, "CST": -6, "CDT": -5, "MST": -7, "MDT": -6, "PST": -8, "PDT": -7}
FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "baselines")


def made(folder):
    """When the baseline in folder was made, in seconds."""
    p = os.path.join(folder, "BASELINE.txt")
    with open(p, encoding="utf-8", errors="replace") as f:
        m = re.search(r"\bmade (\d{4}-\d\d-\d\d \d\d:\d\d)(?: ([A-Z]{3,4})\b)?", f.readline())
    if not m:
        return os.path.getmtime(p)
    t = dt.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M")
    if m.group(2) in ZONES:
        t = t.replace(tzinfo=dt.timezone(dt.timedelta(hours=ZONES[m.group(2)])))
    return t.timestamp()                                  # no zone named: this machine's


def newest_first(root=None):
    """The folders of the published baselines in root, newest first."""
    return sorted((os.path.dirname(p) for p in glob.glob(os.path.join(root or FOLDER, "pub_*", "BASELINE.txt"))),
                  key=made, reverse=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    every = a[-1:] == ["all"]
    names = [os.path.basename(d) for d in newest_first((a[:-1] if every else a or [None])[0] if a[:1] != ["all"] else None)]
    print("\n".join(names if every else names[:1]))
    sys.exit(0 if names else 1)
