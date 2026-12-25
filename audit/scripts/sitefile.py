"""A map file read from a folder of maps that may keep it gzip-compressed. Since 2026-11-25 the site keeps an area's
big files as <name>.gz (scripts/weblib.py pack, run by publish_site.sh): the very bytes of <name>, compressed. output/,
the baselines and the scratch builds keep them plain. Every read here gives the plain file's bytes and sha1() its hash,
whichever of the two is there, so a check reads the published site and a build the same way.
    exists(path)          path or path.gz is there
    read_bytes(path), read_text(path)
    sha1(path)            of the plain bytes (run_all.sh's status, which the publish gate matches with output/)
    plain(path, folder)   a plain file to hand to another program (jsc): path itself, or path.gz unpacked into folder
    areas(now, root)      the maps a comparison covers by default: config.py's AREAS (archived areas left out)
Since 2026-12-25 the site has no map3d_data.js and map3d_layers.js: a published map's are kept on this Mac, in
publish/site-data (weblib.slim), under the sha1 its <area>/export_data.json names them by (scripts/exportdata.py). where()
finds them there, so a check reads a published map's data at <site>/<area>/map3d_data.js as before, and never another
version's; on a machine that doesn't have them the file is missing, as for a map never published (published() tells the
two apart).
    python sitefile.py has <folder of a map>          exit 0 where its map3d_data.js can be read, 3 where the map is a
                                                      published one whose data files are not on this machine, else 1
"""
import gzip, hashlib, json, os, re, shutil, sys

DATA = ("map3d_data.js", "map3d_layers.js")           # exportdata.SOURCES
KEPT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "publish", "site-data")


def published(folder):
    """{name: sha1} of the whole data files a published map's folder was made from, from the first bytes of its
    export_data.json(.gz); {} where it has none."""
    for p, op in ((f"{folder}/export_data.json", open), (f"{folder}/export_data.json.gz", gzip.open)):
        if os.path.exists(p):
            with op(p, "rb") as f:
                m = re.match(rb'\{"v":\d+,"of":(\{[^}]*\})', f.read(400))
            return json.loads(m.group(1)) if m else {}
    return {}


def _kept(path):
    folder, name = os.path.split(path)
    sha = published(folder).get(name) if name in DATA else None
    # the folder beside the site's clone (<clone>/docs/<area>), the project's own; SITE_DATA names another
    for d in (os.environ.get("SITE_DATA"), os.path.join(folder, "..", "..", "..", "site-data"), KEPT) if sha else ():
        if d and os.path.exists(f"{d}/{sha}.{name}.gz"):
            return f"{d}/{sha}.{name}.gz"
    return None


def where(path):
    """path, or path + ".gz" where only that is there, or a published map's data file kept off the site; None where
    none is."""
    if os.path.exists(path):
        return path
    return path + ".gz" if os.path.exists(path + ".gz") else _kept(path)


def exists(path):
    return where(path) is not None


def _open(path):
    p = where(path)
    if p is None:
        raise FileNotFoundError(path)
    return gzip.open(p, "rb") if p.endswith(".gz") and not path.endswith(".gz") else open(p, "rb")


def read_bytes(path):
    with _open(path) as f:
        return f.read()


def read_text(path):
    return read_bytes(path).decode("utf-8")


def sha1(path):
    h = hashlib.sha1()
    with _open(path) as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def plain(path, folder):
    p = where(path)
    if p is None or p == path:
        return path
    out = os.path.join(folder, os.path.basename(path))
    with _open(path) as f, open(out, "wb") as g:
        shutil.copyfileobj(f, g)
    return out


def areas(now, root):
    """config.py's AREAS, the maps a comparison covers when none are named: from the build being compared (the scripts/
    beside the `now` maps folder) or else from the project `root`. Archived areas (config.py's ARCHIVED_AREAS, the
    Adirondacks since 2026-11-30) are not in it, so a baseline that still holds their maps never shows them as gone.
    Read from the source text: importing config.py creates folders."""
    import ast, json
    for scr in (os.path.join(os.path.dirname(os.path.abspath(now)), "scripts"), os.path.join(root, "scripts")):
        p = os.path.join(scr, "config.py")
        if not os.path.exists(p):
            continue
        for node in ast.parse(open(p).read()).body:
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "AREAS":
                keys = [k.value for k in node.value.keys]
                if os.environ.get("AREAS_FILE"):          # the new-area test's places, as config.py reads them
                    keys += [k for k in json.load(open(os.environ["AREAS_FILE"])) if k not in keys]
                return keys
    raise SystemExit(f"no config.py with AREAS beside {now} or in {root}/scripts")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "has":
        raise SystemExit("usage: sitefile.py has <folder of a map>")
    sys.exit(0 if exists(f"{sys.argv[2]}/{DATA[0]}") else 3 if published(sys.argv[2]) else 1)
