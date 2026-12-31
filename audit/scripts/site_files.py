"""Every file the site's pages and their code ask for is on the site (2026-12-25: the export read two data files that
were listed as files no page loads; taken off on that word, it would have stopped with "404 for map3d_data.js").
Reads a copy of the site as it is served (publish_site.sh, on docs/, before its commit; tests/test_site_files.py):
  - a link or a <script src> (a tag's href=, src=) must be there under its very name: the browser opens it, nothing unpacks it;
  - each quoted file name (.js, .json, .pmtiles, .html, .css, .png, .webmanifest) in the pages (<area>/*.html, the root's
    *.html) and in the shared code (offline.js, sw.js, lib/streams/*.js), credits.html's links included, must be there,
    as itself or as <name>.gz (weblib.pack): beside the page, at the root, or, for the shared code and the map of all
    areas, in every area's folder;
  - a name the code asks for only where others are missing (INSTEAD) may be off the site while those are on it;
  - the marks a page carries of its folder's data files (weblib.marks) are those of the files there: a page never runs a file
    with another mark, so with a wrong one it would load nothing at all;
  - the creek profiles a map's profiles_index.js names, and every file its offline.json lists, at the size listed.
Prints each file that is asked for and missing, and who asks; exit 1 then.
    python audit/scripts/site_files.py <site folder> [marks: these alone (the test site, whose credits.html links maps it hasn't)]"""
import gzip, json, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import weblib  # noqa: E402

NAME = re.compile(r"""(<\w+\b[^<>]*?\b(?:href|src)\s*=\s*)?["'`]((?:\.{0,2}/)*(?:[\w.-]+/)*[\w-][\w.-]*\.(?:js|json|pmtiles|html|css|png|webmanifest))(?:[?#][^"'`<>]*)?["'`]""")
# asked for only on a map without the others (a map from before the tiles, or a build opened from output/)
INSTEAD = {"land_data.js": ["land_core.js"], "parcels_data.js": ["land_core.js"], "routes_data.js": ["detail.pmtiles"],
           "map3d_data.js": ["export_data.json"], "map3d_layers.js": ["export_data.json"],
           "export_data.json": ["map3d_data.js", "map3d_layers.js"]}


def names(path):
    """[(name, whether it is a link)]"""
    with open(path, encoding="utf-8", errors="replace") as f:
        return sorted({(n, bool(link)) for link, n in NAME.findall(f.read())})


def text(path):
    p = path if os.path.exists(path) else path + ".gz"
    if not os.path.exists(p):
        return None
    with (gzip.open if p.endswith(".gz") else open)(p, "rb") as f:
        return f.read().decode("utf-8")


def problems(site, strict=False):
    """strict: a page without marks is one too (the live site keeps maps from before 2026-12-31 as they are)"""
    there = lambda p, link=False: os.path.exists(p) or not link and os.path.exists(p + ".gz")
    areas = sorted(k for k in os.listdir(site) if os.path.isfile(f"{site}/{k}/stream_map.html"))
    if not areas:
        return [f"no map in {site}"]
    out, made = [], {}

    def instead(name, d):
        return name in INSTEAD and all(there(f"{site}/{d}/{o}") for o in INSTEAD[name])

    def ask(who, name, folders, link=False):
        """name, asked for by who: in one of `folders`, else (shared code) in every area's folder."""
        rel = re.sub(r"^(\.{0,2}/)+", "", name)
        up = name.startswith("../")
        if any(there(f"{site}/{d}/{rel}", link) for d in ([""] if up else folders) if d is not None):
            return
        if up or None not in folders or "/" in rel:
            if link or not any(instead(os.path.basename(rel), d) for d in folders if d is not None):
                out.append(f"{who} asks for {name}: not on the site")
            return
        for a in areas:
            if not there(f"{site}/{a}/{rel}", link) and not instead(rel, a):
                out.append(f"{who} asks for {a}/{rel}: not on the site")

    for a in areas:
        for f in sorted(os.listdir(f"{site}/{a}")):
            if f.endswith(".html"):
                for n, link in names(f"{site}/{a}/{f}"):
                    ask(f"{a}/{f}", n, [a], link)
                page = text(f"{site}/{a}/{f}") or ""
                tag = weblib.MARKS.search(page)
                if not tag and strict and weblib.LOADER in page:
                    out.append(f"{a}/{f} says its files are any build's: it has no marks")
                named = json.loads(tag.group(0).split(">", 1)[1].rsplit("</script>", 1)[0]) if tag else {}
                for n in sorted(os.listdir(f"{site}/{a}")) if tag else []:
                    if n.endswith((".gz", ".pmtiles", "_core.js", "_data.js")) and n not in named:
                        out.append(f"{a}/{f} says its files are {len(named)}, and {n} isn't one of them")
                for n, m in named.items():
                    p = f"{site}/{a}/{n}"
                    if p not in made:
                        made[p] = weblib.mark(p) if os.path.isfile(p) else None
                    if made[p] != m:
                        out.append(f"{a}/{f} says its {n} is {m}: {'the file there is another one' if made[p] else 'not on the site'}")
        ix = text(f"{site}/{a}/profiles_index.js")
        for n in sorted(set(re.findall(r'"file":\s*"([^"]+)"', ix or ""))):
            ask(f"{a}/profiles_index.js", n, [a])
        ls = text(f"{site}/{a}/offline.json")
        for n, size, *_ in (json.loads(ls)["files"] if ls else []):
            p = f"{site}/{a}/{n}"
            if not os.path.exists(p) or os.path.getsize(p) != size:
                out.append(f"{a}/offline.json lists {n}, {size:,} bytes: {'another size' if os.path.exists(p) else 'not on the site'}")
    for f in sorted(os.listdir(site)):
        if f.endswith(".html"):
            for n, link in names(f"{site}/{f}"):
                ask(f, n, ["", None], link)
    code = [f for f in ("offline.js", "sw.js") if os.path.exists(f"{site}/{f}")]
    d = "lib/streams"
    code += [f"{d}/{f}" for f in sorted(os.listdir(f"{site}/{d}")) if f.endswith(".js")] if os.path.isdir(f"{site}/{d}") else []
    for f in code:
        for n, link in names(f"{site}/{f}"):
            ask(f, n, ["", os.path.dirname(f), None], link)
    return out


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["marks"]):
        raise SystemExit("usage: site_files.py <site folder> [marks]")
    if sys.argv[2:]:
        bad = [b for b in problems(sys.argv[1], strict=True) if " says its " in b]
        print("\n".join(f"WRONG: {b}" for b in bad) or "site_files: every page's marks are those of its files")
        sys.exit(1 if bad else 0)
    bad = problems(sys.argv[1])
    for b in bad:
        print(f"MISSING: {b}")
    print(f"site_files: {'every file the pages ask for is on the site' if not bad else f'{len(bad)} asked for and missing'}")
    sys.exit(1 if bad else 0)
