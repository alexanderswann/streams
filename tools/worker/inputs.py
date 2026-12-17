"""The build inputs no build step downloads (tools/worker/inputs.txt), on this machine: where they are, and their sha256
(2026-12-16). A map the laptop builds can stand in for the Mac's only when it read the same inputs; these are the ones
the laptop cannot get by itself (they come from the Mac: tools/worker/sync_inputs.sh).
Used by sync_inputs.sh (the laptop), build_map.sh and push_map.sh (the laptop) and receive_map.sh (the Mac).

  python inputs.py paths  <list> <area|-> [area ...]       one line per entry: key, path here, path on the Mac,
                                                           only= patterns, check|copy-only (tab-separated)
  python inputs.py hash   <list> <area|-> [area ...]       JSON {key/file: [size, sha256]} of every file the entries hold here
  python inputs.py compare <a.json> <b.json> [label-a label-b [list]]   exit 1, one line per file, when they differ
                                                           (with the list: its copy-only entries are left out)

<list> is inputs.txt's text (a file, or - for stdin: receive_map.sh reads the list of the commit that built the map).
An entry's key is its root and path as the list writes them ("project/data/raw/{area}/_shared/store/" with the area
filled in); a file's key is the entry's key plus its path inside a folder entry. "-" as the area: the entries without
{area} only. Files named .DS_Store, and *.part / *.tmp (a download or copy not finished), are left out on both sides.
Hashes are cached per machine (~/.cache/fishing/input_sha.json, by path, size, mtime and inode): a second run reads
only what changed.
"""
import fnmatch, hashlib, json, os, re, sys

HOME = os.path.expanduser("~")
MAC_ROOTS = {"project": os.environ.get("INPUTS_MAC_PROJECT", "/Users/mac/Fishing"),      # (the two env names: tests)
             "inbox": os.environ.get("INPUTS_MAC_INBOX", "/Users/mac/fishing-inbox")}
SKIP = re.compile(r"(^\.DS_Store$|\.part$|\.tmp$|^__pycache__$)")
CACHE = os.path.join(HOME, ".cache", "fishing", "input_sha.json")


def roots():
    """Where each root is on this machine. The Mac: MAC_ROOTS. A Linux build machine: FISHING_ROOT (~/Fishing) and
    ~/fishing-inbox (userfiles.ROOT there is ~/fishing-inbox/user-fetched)."""
    if os.environ.get("INPUTS_HERE_PROJECT"):          # tests: a stand-in for this machine
        return {"project": os.environ["INPUTS_HERE_PROJECT"], "inbox": os.environ["INPUTS_HERE_INBOX"]}
    if sys.platform == "darwin":
        r = dict(MAC_ROOTS)
        r["project"] = os.environ.get("FISHING_ROOT", r["project"])
        return r
    return {"project": os.environ.get("FISHING_ROOT", os.path.join(HOME, "Fishing")),
            "inbox": os.path.join(HOME, "fishing-inbox")}


def entries(text, areas):
    """[(key, root, rel, only, copy_only)] of the list's lines for these areas ({area} lines once per area; '-' =
    none). only: the name patterns a folder entry is limited to (empty: all of it)."""
    out, areas = [], [a for a in areas if a != "-"]
    for n, line in enumerate(text.splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 2 or parts[0] not in MAC_ROOTS:
            sys.exit(f"inputs list line {n}: '<root> <path> [only=...] [copy-only]' with root one of "
                     f"{', '.join(MAC_ROOTS)}: {line}")
        root, rel, only, copy_only = parts[0], parts[1], (), False
        for x in parts[2:]:
            if x.startswith("only=") and rel.endswith("/"):
                only = tuple(q for q in x[5:].split(",") if q)
            elif x == "copy-only":
                copy_only = True
            else:
                sys.exit(f"inputs list line {n}: what is '{x}'? (only=<patterns> on a folder, copy-only)")
        if rel.startswith("/") or ".." in rel.split("/"):
            sys.exit(f"inputs list line {n}: a path inside its root, please: {rel}")
        for a in (areas if "{area}" in rel else [None]):
            r = rel.replace("{area}", a) if a else rel
            out.append((f"{root}/{r}", root, r, only, copy_only))
    return out


def walk(path, only=()):
    """Files under a folder entry (or the file itself), sorted; links are not followed (and none is expected). With
    `only`, the files whose names match one of its patterns."""
    if os.path.isfile(path):
        return [path]
    got = []
    for d, ds, fs in os.walk(path):
        ds[:] = sorted(x for x in ds if not SKIP.search(x))
        got += [os.path.join(d, f) for f in sorted(fs) if not SKIP.search(f)
                and (not only or any(fnmatch.fnmatchcase(f, q) for q in only))]
    return got


def sha256(p, cache):
    st = os.stat(p)
    k = f"{p}\t{st.st_size}\t{st.st_mtime_ns}\t{st.st_ino}"
    if k not in cache:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
        cache[k] = h.hexdigest()
    return st.st_size, cache[k]


def hashes(text, areas):
    try:
        cache = json.load(open(CACHE))
    except (OSError, ValueError):
        cache = {}
    old = len(cache)
    rt, out = roots(), {}
    for key, root, rel, only, _ in entries(text, areas):
        base = os.path.join(rt[root], rel)
        if not os.path.exists(base):
            out[key] = None                       # listed, not here: compared like a file
            continue
        for p in walk(base, only):
            sub = os.path.relpath(p, base) if os.path.isdir(base) else ""
            out[key + sub] = list(sha256(p, cache))
    if len(cache) != old:
        live = {k for k in cache if os.path.exists(k.split("\t", 1)[0])}
        cache = {k: v for k, v in cache.items() if k in live}
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE + ".tmp", "w") as f:
            json.dump(cache, f)
        os.replace(CACHE + ".tmp", CACHE)
    return dict(sorted(out.items()))


def copy_only(text, areas):
    """The keys of the copy-only entries (prefixes of their files' keys)."""
    return tuple(e[0] for e in entries(text, areas) if e[4])


def compare(a, b, la="laptop", lb="Mac", skip=()):
    """Lines saying how a and b differ (none when they are the same); files under the `skip` keys are left out."""
    rows = []
    for k in sorted(set(a) | set(b)):
        x, y = a.get(k, "absent"), b.get(k, "absent")
        if x == y or k.startswith(skip):
            continue
        def say(v):
            return "not there" if v in (None, "absent") else f"{v[0]:,} bytes, sha256 {v[1][:12]}"
        rows.append(f"{k}: {la} {say(x)}; {lb} {say(y)}")
    return rows


def main(argv):
    if len(argv) >= 3 and argv[0] in ("paths", "hash"):
        text = sys.stdin.read() if argv[1] == "-" else open(argv[1]).read()
        if argv[0] == "paths":
            rt = roots()
            for key, root, rel, only, co in entries(text, argv[2:]):
                print(f"{key}\t{os.path.join(rt[root], rel)}\t{os.path.join(MAC_ROOTS[root], rel)}\t{','.join(only) or '-'}"
                      f"\t{'copy-only' if co else 'check'}")
        else:
            json.dump(hashes(text, argv[2:]), sys.stdout, indent=0)
            print()
        return 0
    if len(argv) in (3, 5, 6) and argv[0] == "compare":
        areas = sorted({k.split("/")[3] for k in json.load(open(argv[1])) if k.startswith("project/data/raw/")})
        skip = copy_only(open(argv[5]).read(), ["-"] + areas) if len(argv) == 6 else ()
        rows = compare(json.load(open(argv[1])), json.load(open(argv[2])), *(argv[3:5] or ["laptop", "Mac"]), skip=skip)
        print("\n".join(rows) if rows else "same")
        return 1 if rows else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
