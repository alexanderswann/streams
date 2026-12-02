"""Turn the edits made in the sandbox (github.com/alexanderswann/streams-sandbox) into candidate patches on our source.
    python port.py <sandbox repo clone> <ref> <out dir>
<ref> is the sandbox's state to port (origin/gh-pages); its SANDBOX_BASE.json names the base tag: the site as built,
before any edit. Every file under docs/ that differs from the base is traced back to the source file it came from:
- a map page (<map>/stream_map_3d.html, <map>/stream_map.html): 06_map wrote it from scripts/map3d.html, with page
  files put in as they are (map_shell.js, map_filter.js, the map CSS ...: any source file whose whole text is in the
  page). An edit inside one of those goes to that file at the same place; an edit in the rest goes to map3d.html where
  its lines are the same as the page's (lines 06_map changed on the way, such as the libraries' addresses, are not);
- a creek profiles page (<map>/profiles.html): scripts/profiles.html as it is;
- any other file that is a source file as it is (lib/streams/*.js: scripts/web/lib/...): the whole file.
The sandbox's own marks (the SANDBOX bar, its storage prefix: tools/test_site/inject.py) are taken out first. The
source as the base was built is the sandbox's .base-src/scripts/ (main + the patches named in SANDBOX_BASE.json).
The same edit in several pages (both maps, or the 2D and the 3D page) is one edit; two different edits of one place
are a conflict, listed, and neither is taken. Writes <out>/<file>.patch for each source file (paths scripts/..., on
the base's code) and <out>/SUMMARY.md: each change, where it came from, and what could not be traced (to do by hand).
Exit 0 when everything was traced, 3 when something is listed to do by hand."""
import difflib, html, importlib.util, json, os, re, subprocess, sys

repo, ref, out = sys.argv[1], sys.argv[2], sys.argv[3]
os.environ["INJECT_KIND"] = "sandbox"
spec = importlib.util.spec_from_file_location("inject", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                                     "..", "test_site", "inject.py"))
inject = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inject)


def git(*a, ok=False):
    r = subprocess.run(["git", "-C", repo, *a], capture_output=True)
    if r.returncode and not ok:
        raise SystemExit(f"git {' '.join(a)}: {r.stderr.decode()[:300]}")
    return r.stdout if r.returncode == 0 else None


def show(rev, path):
    b = git("show", f"{rev}:{path}", ok=True)
    return None if b is None else b.decode("utf-8", "surrogateescape")


state = json.loads(show(ref, "SANDBOX_BASE.json"))
base = state["base_tag"]
SRC = ".base-src/scripts/"
src_files = [p for p in git("ls-tree", "-r", "--name-only", base, "--", SRC).decode().split("\n") if p]
src_text = {}


def src(rel):
    if rel not in src_text:
        src_text[rel] = show(base, SRC + rel)
    return src_text[rel]


# the source files a page can hold as they are: page code (not data), long enough to be found only where it went
VERBATIM = [p[len(SRC):] for p in src_files if re.search(r"\.(js|css)$", p) and "/" not in p[len(SRC):]]
changed = [p for p in git("diff", "--name-only", base, ref, "--", "docs/").decode().split("\n") if p]

edits = {}          # source file -> [(start, end, new text, from)]
manual = []         # (page, line, why, before, after)
notes = []


def lines_at(t):
    out_, pos = [], 0
    for ln in t.splitlines(True):
        out_.append(pos)
        pos += len(ln)
    out_.append(pos)
    return out_


def short(s, n=220):
    s = s.strip("\n")
    return (s[:n] + " ...") if len(s) > n else s


def whole(T, s, e, n):
    """The whole lines a change is in: before, after."""
    ls, le = T.rfind("\n", 0, s) + 1, T.find("\n", e)
    le = len(T) if le < 0 else le
    return T[ls:le].strip(), (T[ls:s] + n + T[e:le]).strip()


def page_edits(B, E):
    """The changes from B to E as (start, end, new text) in B, each as small as it can be."""
    bl, el = B.splitlines(True), E.splitlines(True)
    bp, ep = lines_at(B), lines_at(E)
    res = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, bl, el, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        cs, ce, new = bp[i1], bp[i2], E[ep[j1]:ep[j2]]
        old = B[cs:ce]
        k = 0
        while k < min(len(old), len(new)) and old[k] == new[k]:
            k += 1
        cs, old, new = cs + k, old[k:], new[k:]
        k = 0
        while k < min(len(old), len(new)) and old[-1 - k] == new[-1 - k]:
            k += 1
        if k:
            ce, new = ce - k, new[:-k]
        else:
            ce = cs + len(old)
        res.append((cs, ce, new))
    return res


def template_map(Bt, T):
    """Line i of Bt -> line j of T where the two lines are the same and in a matched run."""
    m = {}
    for a, b, n in difflib.SequenceMatcher(None, Bt.splitlines(True), T.splitlines(True), autojunk=False).get_matching_blocks():
        for k in range(n):
            m[a + k] = b + k
    return m


def port_page(path, B, E, template):
    """B, E: the page at the base and now, marks taken out. template: the source file the page's frame came from."""
    T = src(template)
    if T is None:
        manual.append((path, 0, f"no {template} in the base's source", "", ""))
        return
    spans = []
    if template == "map3d.html":
        for rel in VERBATIM:
            t = src(rel)
            if not t or len(t) < 200:
                continue
            i = B.find(t)
            while i >= 0:
                spans.append((i, i + len(t), rel))
                i = B.find(t, i + len(t))
    spans.sort()
    # the frame with each span as a short token, so its lines can be matched with the template's
    Bt, shift, last = "", [], 0
    for s, e, rel in spans:
        Bt += B[last:s]
        tok = f"\x00{rel}\x00"
        shift.append((s, e, len(tok)))
        Bt += tok
        last = e
    Bt += B[last:]

    def to_bt(x):      # a place in B outside the spans -> the same place in Bt
        return x - sum((e - s) - n for s, e, n in shift if x >= e)
    tm = template_map(Bt, T)
    btp, tp = lines_at(Bt), lines_at(T)
    bl_page = lines_at(B)

    def line_of(pos, starts):
        lo, hi = 0, len(starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if starts[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo
    for cs, ce, new in page_edits(B, E):
        pline = line_of(cs, bl_page) + 1
        inside = [(s, e, rel) for s, e, rel in spans if s <= cs and ce <= e]
        touch = [(s, e, rel) for s, e, rel in spans if cs < e and ce > s]
        if inside:
            s, e, rel = inside[0]
            edits.setdefault(rel, []).append((cs - s, ce - s, new, path))
            continue
        if touch:
            manual.append((path, pline, f"crosses the edge of {touch[0][2]} in the page", *whole(B, cs, ce, new)))
            continue
        a, b = to_bt(cs), to_bt(ce)
        la, lb = line_of(a, btp), line_of(max(a, b - 1), btp)
        if all(x in tm for x in range(la, lb + 1)) and all(tm[x + 1] == tm[x] + 1 for x in range(la, lb)):
            ja = tm[la]
            ts, te = tp[ja] + (a - btp[la]), tp[ja] + (b - btp[la])
            if T[ts:te] == Bt[a:b]:
                edits.setdefault(template, []).append((ts, te, new, path))
                continue
        manual.append((path, pline, f"its lines are not as in scripts/{template} (06_map changed them)", *whole(B, cs, ce, new)))


for path in changed:
    rel = path[len("docs/"):]
    B, E = show(base, path), show(ref, path)
    name = os.path.basename(rel)
    if name in ("stream_map_3d.html", "stream_map.html", "profiles.html") and "/" in rel:
        if B is None or E is None:
            manual.append((path, 0, "added or deleted", "", ""))
            continue
        port_page(path, inject.strip(B), inject.strip(E), "map3d.html" if name.startswith("stream_map") else "profiles.html")
        continue
    if rel in ("index.html", "test-site.json", "sw.js"):
        notes.append(f"{path}: the sandbox's own file, not ported")
        continue
    hit = [p[len(SRC):] for p in src_files if B is not None and show(base, p) == B] if B is not None and len(B) < 3_000_000 else []
    if hit and E is not None:
        rel_src = sorted(hit, key=len)[0]
        for cs, ce, new in page_edits(B, E):
            edits.setdefault(rel_src, []).append((cs, ce, new, path))
    else:
        manual.append((path, 0, "not a source file as it is (data, a built file, or new): ask what it should change", "", ""))

os.makedirs(out, exist_ok=True)
summary = [f"# Sandbox changes, traced to our source\n",
           f"Sandbox at `{git('rev-parse', '--short', ref).decode().strip()}` ({ref}) against its base `{base}`: "
           f"main {state['main']}" + (" + " + ", ".join(p["name"] for p in state.get("patches", [])) if state.get("patches") else "")
           + f"; baseline {state.get('baseline', '?')}. The patches below are on that code (scripts/...).\n"]
conflicts = 0
for rel in sorted(edits):
    T = src(rel)
    es = sorted(set((s, e, n) for s, e, n, _ in edits[rel]))
    froms = {}
    for s, e, n, p in edits[rel]:
        froms.setdefault((s, e, n), []).append(p)
    keep, clash = [], []
    for x in es:
        if any(not (x[1] <= y[0] or y[1] <= x[0] or (x[0] == x[1] == y[0] == y[1] and x[2] == y[2])) or
               (x[0] == x[1] == y[0] == y[1] and x[2] != y[2]) for y in es if y != x):
            clash.append(x)
        else:
            keep.append(x)
    new = T
    for s, e, n in sorted(keep, reverse=True):
        new = new[:s] + n + new[e:]
    summary.append(f"\n## scripts/{rel}: {len(keep)} change(s)" + (f", {len(clash)} in conflict (not taken)" if clash else "") + "\n")
    tl = lines_at(T)
    for s, e, n in keep + clash:
        ln = next(i for i in range(len(tl) - 1) if tl[i + 1] > s) + 1 if s < len(T) else len(tl) - 1
        tag = "CONFLICT, not taken: " if (s, e, n) in clash else ""
        was, now = whole(T, s, e, n)
        summary.append(f"- {tag}line {ln}, from {', '.join(sorted(set(froms[(s, e, n)])))}\n"
                       f"  - was: `{short(was)}`\n  - now: `{short(now)}`\n")
    conflicts += len(clash)
    if keep:
        d = "".join(difflib.unified_diff(T.splitlines(True), new.splitlines(True), f"a/scripts/{rel}", f"b/scripts/{rel}"))
        if d and not d.endswith("\n"):
            d += "\n\\ No newline at end of file\n"
        open(os.path.join(out, rel.replace("/", "__") + ".patch"), "w").write(f"diff --git a/scripts/{rel} b/scripts/{rel}\n" + d)
if manual:
    summary.append(f"\n## To do by hand ({len(manual)})\n")
    for p, ln, why, b, n in manual:
        summary.append(f"- {p}" + (f" line {ln}" if ln else "") + f": {why}\n" +
                       (f"  - was: `{short(b)}`\n  - now: `{short(n)}`\n" if (b or n) else ""))
for x in notes:
    summary.append(f"\n- {x}")
if not edits and not manual:
    summary.append("\nNo changes since the base.\n")
open(os.path.join(out, "SUMMARY.md"), "w").write("".join(summary) + "\n")
print("".join(summary))
sys.exit(3 if manual or conflicts else 0)
