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
import csv, fnmatch, hashlib, io, json, os, re, subprocess, sys

HOME = os.path.expanduser("~")
MAC_ROOTS = {"project": os.environ.get("INPUTS_MAC_PROJECT", "/Users/mac/Fishing"),      # (INPUTS_MAC_*: tests)
             "inbox": os.environ.get("INPUTS_MAC_INBOX", "/Users/mac/fishing-inbox"),
             # stored.py's DRIVE_FILES: files too big for netfetch, saved once on the external drive
             "drive": os.environ.get("INPUTS_MAC_DRIVE", "/Volumes/Extreme/Claude/Fishing/downloads")}
STORED_FILES = "{stored-files}"     # the list's word for: every drive file data/stored_layers.csv names
SKIP = re.compile(r"(^\.DS_Store$|\.part$|\.tmp$|^__pycache__$)")
CACHE = os.path.join(HOME, ".cache", "fishing", "input_sha.json")


def roots():
    """Where each root is on this machine. The Mac: MAC_ROOTS. A Linux build machine: FISHING_ROOT (~/Fishing),
    ~/fishing-inbox (userfiles.ROOT there is ~/fishing-inbox/user-fetched) and STORED_FILES (~/fishing-stored-files,
    which build_map.sh exports for stored.py). STORED_FILES, where set, is the drive root on either machine."""
    if os.environ.get("INPUTS_HERE_PROJECT"):          # tests: a stand-in for this machine
        return {"project": os.environ["INPUTS_HERE_PROJECT"], "inbox": os.environ["INPUTS_HERE_INBOX"],
                "drive": os.environ["INPUTS_HERE_DRIVE"]}
    if sys.platform == "darwin":
        r = dict(MAC_ROOTS)
        r["project"] = os.environ.get("FISHING_ROOT", r["project"])
        r["drive"] = os.environ.get("STORED_FILES") or r["drive"]
        return r
    return {"project": os.environ.get("FISHING_ROOT", os.path.join(HOME, "Fishing")),
            "inbox": os.path.join(HOME, "fishing-inbox"),
            "drive": os.environ.get("STORED_FILES") or os.path.join(HOME, "fishing-stored-files")}


def area_states(area):
    """config.AREA_STATES of an area (11g_stored reads the rows of these states and the national ones); None where
    config cannot say, and then every row counts."""
    try:
        out = subprocess.run([sys.executable, "-c", "import config; print(';'.join(config.AREA_STATES))"],
                             cwd=os.path.join(roots()["project"], "scripts"), env=dict(os.environ, AREA=area),
                             capture_output=True, text=True, timeout=120)
        return set(out.stdout.split()[-1].split(";")) if out.returncode == 0 and out.stdout.strip() else None
    except (OSError, subprocess.SubprocessError, IndexError):
        return None


def stored_files(stored, areas):
    """[(area or None, path under the drive)] of the stored-layer rows that read a saved file (how = file, a path in
    `layer`: stored.py's _drive_file) and that these areas read (their states, or US). stored: the csv's text."""
    rows = [r for r in csv.DictReader(io.StringIO(stored))
            if (r.get("how") or "").strip() == "file" and (r.get("layer") or "").strip()]
    out = set()
    for a in areas:
        st = area_states(a)
        for r in rows:
            rs = set((r.get("states") or "").split(";"))
            if r["layer"].strip().startswith("@fetched/"):
                continue            # the user's own files: the inbox entry (user-fetched/) already syncs them
            if st is None or "US" in rs or rs & st:
                out.add(r["layer"].strip().partition("::")[0])        # "<path>::<layer>": a geodatabase layer
    return sorted(out)


def entries(text, areas, stored=None, expand=True):
    """[(key, root, rel, only, copy_only)] of the list's lines for these areas ({area} lines once per area; '-' =
    none). only: the name patterns a folder entry is limited to (empty: all of it). A {stored-files} line becomes one
    entry per drive file data/stored_layers.csv names for these areas: `stored` is that csv's text (None: this
    machine's project copy); expand=False leaves those lines out (they are never copy-only)."""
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
        if rel == STORED_FILES:
            if not expand:
                continue
            if stored is None:
                p = os.path.join(roots()["project"], "data", "stored_layers.csv")
                stored = open(p).read() if os.path.exists(p) else ""
            for f in stored_files(stored, areas):
                if f.startswith("/") or ".." in f.split("/"):
                    sys.exit(f"data/stored_layers.csv: a drive file's path inside the drive folder, please: {f}")
                out.append((f"{root}/{f}", root, f, (), copy_only))
            continue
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


def hashes(text, areas, stored=None):
    try:
        cache = json.load(open(CACHE))
    except (OSError, ValueError):
        cache = {}
    old = len(cache)
    rt, out = roots(), {}
    for key, root, rel, only, _ in entries(text, areas, stored):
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
    return tuple(e[0] for e in entries(text, areas, expand=False) if e[4])


def compare(a, b, la="laptop", lb="Mac", skip=()):
    """Lines saying how a and b differ (none when they are the same); files under the `skip` keys are left out."""
    rows = []
    for k in sorted(set(a) | set(b)):
        x, y = a.get(k), b.get(k)                # not listed and listed-but-not-there are both "not there"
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
