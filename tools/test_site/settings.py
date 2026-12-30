"""How the test site's pages must be made (page_settings.txt), for deploy.sh:
  settings.py get <map> <KEY>         the map's setting ("" where the file names none)
  settings.py pages_only              the maps whose 06_map isn't run here
  settings.py made <docs> <map> ...   {map: {"WATER_SUMMERS": ...}} as JSON, read from the built pages (test-site.json keeps it)
  settings.py check <docs> <what is online: test-site.json's text or nothing> <map> ...
                                      1, and why, where a page was made with another setting than the file says, or than
                                      the page online"""
import gzip, json, os, re, sys

FILE = os.path.join(os.path.dirname(os.path.realpath(__file__)), "page_settings.txt")


def read(path=FILE):
    out = {}
    for line in open(path):
        w = line.split("#")[0].split()
        if w:
            out[w[0]] = {k: v for k, _, v in (x.partition("=") for x in w[1:])}
    return out


def made(docs, m):
    """The settings a built page carries. The water's summers stand in the calendar's tables (map3d_core.js: troutcal.py's
    water_summers); a page without the word was made with it off, or before there was one. None: no page data there."""
    for f in (f"{docs}/{m}/map3d_core.js", f"{docs}/{m}/map3d_core.js.gz"):
        if os.path.exists(f):
            t = (gzip.open(f, "rt") if f.endswith(".gz") else open(f)).read()
            g = re.search(r'"water_summers":\s*"(\w+)"', t)
            return {"WATER_SUMMERS": g.group(1) if g else "off"}
    return None


def check(docs, online, maps, path=FILE):
    """The reasons not to push, a line each."""
    want, bad = read(path), []
    try:
        was = json.loads(online).get("settings") or {}
    except (ValueError, AttributeError):
        was = {}                                # (nothing online, or from before the settings were kept there)
    for m in maps:
        is_ = made(docs, m)
        if is_ is None:
            bad.append(f"{m}: no map3d_core.js in {docs}/{m}, its settings can't be read")
            continue
        for k, v in is_.items():
            w, o = want.get(m, {}).get(k) or "off", (was.get(m) or {}).get(k)
            if v != w:
                bad.append(f"{m}: this page was made with {k}={v}, page_settings.txt says {w}")
            if o and v != o:
                bad.append(f"{m}: this page was made with {k}={v}, the one online with {o}")
    return bad


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "get":
        print(read().get(a[1], {}).get(a[2], ""))
    elif a[0] == "pages_only":
        print(" ".join(m for m, s in read().items() if "PAGES_ONLY" in s))
    elif a[0] == "made":
        print(json.dumps({m: made(a[1], m) for m in a[2:]}))
    elif a[0] == "check":
        bad = check(a[1], a[2], a[3:])
        print("\n".join(bad) or "settings: as page_settings.txt says" + (", as online" if '"settings"' in a[2] else ""))
        sys.exit(bool(bad))
