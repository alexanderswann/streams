"""The score's table of the trout native to each state (troutspecies.NATIVE: a native trout found above a waterfall raises a creek,
scoring.BARRIER_NATIVE) against NatureServe Explorer's (data/natureserve_fish.csv.gz, tools/natureserve.py; inventory row US-9b23aecb).
Exit 1 where the score takes a trout for native that NatureServe calls exotic in all of a map's states. A state where the two differ is
printed (2026-12-29: 7 of 27, none that changes a map: Delaware's brook trout are exotic to NatureServe, and se_pa has Pennsylvania's;
Washington's Dolly Varden live in its coast streams, off or_cascades). python audit/scripts/native_trout.py [-v]
"""
import os, sys
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, f"{ROOT}/scripts")
import troutspecies

WORD = {"Salvelinus fontinalis": "brook", "Oncorhynchus mykiss": "rainbow", "Salvelinus confluentus": "bull", "Salvelinus malma": "dolly",
        "Salvelinus namaycush": "lake", "Salvelinus alpinus": "arcticchar", "Oncorhynchus aguabonita": "golden", "Salmo trutta": "brown"}
# (the cutthroat were one species until 2023: clarkii, henshawi, lewisi, virginalis)
CUTTHROAT = ("Oncorhynchus clarkii", "Oncorhynchus henshawi", "Oncorhynchus lewisi", "Oncorhynchus virginalis")
OF_LAKES = {"lake", "arcticchar"}           # a lake's fish: the table is of the streams, and Alaska's alone counts them


def words(species):
    s = species.split(" pop.")[0]
    return next((w for k, w in WORD.items() if s == k or s.startswith(k + " ")), "cutthroat" if s.startswith(CUTTHROAT) else None)


def native():
    """{state: the trout NatureServe calls native there}, of our words."""
    t = pd.read_csv(f"{ROOT}/data/natureserve_fish.csv.gz", keep_default_na=False)
    t["w"] = t.species.map(words)
    t = t[t.w.notna()]
    # (native, or a rank of its own there: a race of a native fish that lives there wild)
    n = t[t.native.isin(["native", "both"])]
    return {s: set(g.w) for s, g in n.groupby("state")}


def compare(ours, theirs):
    """[(state, only in our table, only in NatureServe's)], a fish of the lakes left out where our table has none."""
    out = []
    for s in sorted(ours):
        a = {"rainbow" if w == "rbd" else w for w in ours[s]}
        b = {w for w in theirs.get(s, set()) if w not in OF_LAKES or s == "AK"}
        out.append((s, a - b, b - a))
    return out


def maps():
    """{map: its states}, of the maps built on this machine."""
    import config
    at = {a: tuple(config.worked_out(a).get("states", ())) for a, v in config.AREAS.items() if not v.get("hidden")}
    return {a: st for a, st in at.items() if st}


def main():
    ours = troutspecies.NATIVE
    theirs = native()
    d = compare(ours, theirs)
    for s, a, b in d:
        if a or b or "-v" in sys.argv:
            print(f"  {s}: ours {', '.join(sorted(ours[s]))}" + (f"; only ours: {', '.join(sorted(a))}" if a else "") + (f"; NatureServe has too: {', '.join(sorted(b))}" if b else ""))
    # what the score reads is a map's states together
    of = maps()
    m = {k: compare({k: troutspecies.native(st)}, {k: set().union(*(theirs.get(x, set()) for x in st))})[0] for k, st in of.items()}
    bad = {k: v for k, v in m.items() if v[1]}            # (a trout raised as native that is none; one we leave out raises nothing)
    print(f"native trout: {sum(not (a or b) for _, a, b in d)} of {len(d)} states as NatureServe has them; {sum(not (v[1] or v[2]) for v in m.values())} of "
          f"{len(m)} maps, their states together" + "".join(f"; {k}: NatureServe has {', '.join(sorted(v[2]))} too, we don't count it" for k, v in m.items() if v[2]))
    for k, (_, a, _b) in bad.items():
        print(f"FAIL {k} ({', '.join(of[k])}): the score raises {', '.join(sorted(a))} as native, NatureServe calls it exotic there")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
