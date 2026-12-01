"""The active maps: config.py's AREAS, never ARCHIVED_AREAS (the Adirondacks since 2026-11-30) or NEW_AREAS not yet
built. Every map list of the overview's tools comes from here (2026-12-01: fish_moves.py crashed on a hand-typed list
that still named the Adirondack maps). Read from config.py's source text, as audit/scripts/sitefile.py does: importing
config.py creates folders.
    tools/overview/areas.py [root]          the areas, space-separated (root: a project or scratch root; default the
                                            project this file is in)
    tools/overview/areas.py --check root M ...   exit 1, naming them, when a map given is not one of root's AREAS
"""
import os, sys

T = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))      # the project this file is in
sys.path.insert(0, os.path.join(T, "audit", "scripts"))
import sitefile


def areas(root=T):
    root = os.path.abspath(root)
    return sitefile.areas(os.path.join(root, "output"), root)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--check"]:
        have = areas(a[1])
        bad = [m for m in a[2:] if m not in have]
        if bad:
            sys.exit(f"not active maps (config.py's AREAS: {' '.join(have)}): {' '.join(bad)}")
    else:
        print(" ".join(areas(a[0] if a else T)))
