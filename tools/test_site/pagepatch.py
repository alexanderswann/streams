"""Test only: apply map3d.html diffs to built pages (stream_map.html, stream_map_3d.html) as exact text swaps, hunk by
hunk (a hunk already in the page is skipped). Usage: pagepatch.py <diff> <page> ...   (the tiles session's, 2026-12-01;
in the repo for tools/test_site/deploy.sh, 2026-12-02: exit 1 when a hunk finds no single place in a page)"""
import re, sys
def hunks(d):
    out, cur = [], None
    for ln in open(d).read().split("\n"):
        if ln.startswith("@@"):
            cur = ([], []); out.append(cur); continue
        if cur is None or ln.startswith(("---", "+++", "diff ", "index ")):
            continue
        if ln.startswith("-"): cur[0].append(ln[1:])
        elif ln.startswith("+"): cur[1].append(ln[1:])
        elif ln.startswith(" ") or ln == "": cur[0].append(ln[1:]); cur[1].append(ln[1:])
    return [("\n".join(a).strip("\n"), "\n".join(b).strip("\n")) for a, b in out]
H = hunks(sys.argv[1])
bad = 0
for p in sys.argv[2:]:
    s = open(p).read(); res = []
    for a, b in H:
        if s.count(a) == 1: s = s.replace(a, b); res.append("ok")
        elif s.count(b) == 1: res.append("already")
        else: res.append(f"MISSING({s.count(a)})")
    if any(r.startswith("MISSING") for r in res):
        bad += 1                                   # the page is left as it was
    else:
        open(p, "w").write(s)
    print(p.split("/")[-2] + "/" + p.split("/")[-1], res)
sys.exit(1 if bad else 0)
