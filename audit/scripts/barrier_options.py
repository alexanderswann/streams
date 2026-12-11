"""Read-only: the three options for a barrier term in the fish score (part B of the data upgrade, 2026-12-10), measured
on every map from what 11g_barriers.py wrote (barriers_streams.csv) beside the reaches' fish scores
(stream_reaches_ranked.csv) and trout species (context_streams.csv). Nothing is changed: scoring.py has no barrier term.
  1  information only: the layer and the popup line; no score moves
  2  credit wild native trout water above a complete natural barrier (a fall or cascade keeps non-native trout out:
     the native fish above it are the ones a barrier protects): fish score x CREDIT where the reach's own records find
     a trout native to its state (NATIVE) and a complete natural barrier lies downstream
  3  mark down only the near-certain cases: fish score x MARKDOWN where the nearest complete barrier downstream has no
     trout record on any reach above it (no survey or record finding trout, no designated trout water, no stocking)
  2h, 3n, 3nh variants: 3n counts natural barriers only for 3 (a dam or culvert with no trout record upstream is not
     near-certain empty water); 2h and 3nh also count a fall no agency rated that is 10 ft or more (11g_barriers.py
     HIGH_FT: most eastern falls carry a height and no rating, so 2 and 3n see almost none of them)
Prints per map the miles that move 10 points or more and the miles touched at all, the reaches, and the totals.
    audit/scripts/barrier_options.py [root] [area ...] > options.csv
root: a project or scratch root (default the project this file is in); areas: tools/overview/areas.py's."""
import os, sys
import numpy as np, pandas as pd

T = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(T, "tools", "overview"))
import areas as _areas

CREDIT, MARKDOWN = 1.2, 0.5
MI = 1609.344
# trout native to each state's streams (the species words troutspecies.py writes in spp_found)
_EAST = ("brook",)
NATIVE = {**{s: _EAST for s in ("ME", "NH", "VT", "MA", "CT", "RI", "NY", "NJ", "PA", "DE", "MD", "VA", "WV", "NC", "SC",
                                "GA", "TN", "KY", "OH", "AL")},
          "CA": ("rainbow", "redband", "golden", "cutthroat", "bull"), "OR": ("rainbow", "redband", "cutthroat", "bull"),
          "WA": ("rainbow", "redband", "cutthroat", "bull"), "ID": ("cutthroat", "redband", "bull"),
          "WY": ("cutthroat",), "MT": ("cutthroat", "bull")}


def states_of(root, a):
    import json
    p = f"{root}/data/derived/{a}/_shared/area.json"
    st = set(json.load(open(p)).get("states", ())) if os.path.exists(p) else set()
    sys.path.insert(0, f"{root}/scripts")
    try:
        import sources
        st |= set(sources.HAND["gnis_states"].get(a, ()))
    except Exception:  # noqa: BLE001
        pass
    return st


# each option: (column of barriers_streams.csv, needs native trout found on the reach, factor)
OPTS = {"opt2": ("nat_c", True, CREDIT), "opt2h": ("nat_h", True, CREDIT),
        "opt3": ("c_norec", False, MARKDOWN), "opt3n": ("n_norec", False, MARKDOWN), "opt3nh": ("nh_norec", False, MARKDOWN)}


def main():
    args = sys.argv[1:]
    root = args.pop(0) if args and os.path.isdir(args[0]) else T
    maps = args or _areas.areas(root)
    head = ["map", "reaches", "miles", "miles_above_barrier", "opt1_moved_mi"]
    for o in OPTS:
        head += [f"{o}_moved10_mi", f"{o}_touched_mi", f"{o}_reaches"]
    print(",".join(head + ["note"]))
    tot = np.zeros(len(head) - 1)
    for a in maps:
        out = f"{root}/output/{a}"
        rk = f"{out}/stream_reaches_ranked.csv"
        bs = [f"{out}/{d}/barriers_streams.csv" for d in sorted(os.listdir(out)) if os.path.isdir(f"{out}/{d}")] if os.path.isdir(out) else []
        bs = [p for p in bs if os.path.exists(p)]
        if not os.path.exists(rk) or not bs:
            print(f"{a}," + "," * (len(head) - 2) + f"no {'barriers_streams.csv (11g_barriers.py not run)' if not bs else 'stream_reaches_ranked.csv'}")
            continue
        r = pd.read_csv(rk, usecols=["sid", "fish_score", "len_m"])
        b = pd.concat([pd.read_csv(p) for p in bs], ignore_index=True)
        cs = [f"{out}/{d}/context_streams.csv" for d in sorted(os.listdir(out))]
        cs = [p for p in cs if os.path.exists(p)]
        c = pd.concat([pd.read_csv(p, usecols=lambda k: k in ("sid", "spp_found", "brook_found"), dtype=str) for p in cs],
                      ignore_index=True) if cs else pd.DataFrame(columns=["sid", "spp_found", "brook_found"])
        r = r.merge(b, on="sid", how="left").merge(c, on="sid", how="left")
        native = set(w for s in states_of(root, a) for w in NATIVE.get(s, ()))
        found = r.spp_found.fillna("").str.lower()
        nat_found = found.apply(lambda t: any(w in t for w in native)) | \
            (r.brook_found.fillna("").str.strip().ne("") if "brook" in native else False)
        fs = r.fish_score.fillna(0).astype(float)
        mi = r.len_m.fillna(0) / MI
        row = [len(r), mi.sum(), mi[r.bd.notna()].sum(), 0.0]
        for col, need_native, f in OPTS.values():
            o = (r[col].fillna(0) == 1) if col in r else pd.Series(False, index=r.index)
            if need_native:
                o &= nat_found
            new = np.minimum(100, fs * f)
            row += [mi[o & ((new - fs).abs() >= 10)].sum(), mi[o & (new != fs)].sum(), int(o.sum())]
        tot += np.array(row, dtype=float)
        print(",".join([a] + [f"{v:.0f}" if isinstance(v, float) else str(v) for v in row]
                       + [f"native here: {'/'.join(sorted(native)) or 'none listed'}"]))
    print(",".join(["ALL"] + [f"{v:.0f}" for v in tot] + [f"credit x{CREDIT}; markdown x{MARKDOWN}"]))


if __name__ == "__main__":
    main()
