"""Two pages of the Forest Service's site, which refuses automated readers (www.fs.usda.gov, HTTP 403 since December 2026): the project doesn't ask
them. What was read of them while they answered is kept in data/fs_pages.json with its day, and is said with that day on every card ("as of Dec 17").
A person can save a page from a browser (as a web page, .html) into ~/fishing-inbox/user-fetched/usfs/closure_pages/:
    .venv/bin/python scripts/fspages.py        reads the newest of each there into data/fs_pages.json (commit it: the build machine has no inbox)
    .venv/bin/python scripts/fspages.py <saved page>...        (which of the two a page is, is seen from its text; the day is the file's own)
The seasons of the same forests' roads also come fresh from the motor vehicle use map's open service (02e_access.py, apps.fs.usda.gov)."""
import datetime as dt, json, os, re, sys

KEPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "fs_pages.json")
URLS = {"cherokee": "https://www.fs.usda.gov/r08/cherokee/conditions/road-construction", "nc_seasonal": "https://www.fs.usda.gov/r08/northcarolina/about-area/faqs/seasonal-closures"}
_cell = lambda t: " ".join(re.sub(r"<[^>]+>", " ", t).replace("&nbsp;", " ").replace("&amp;", "&").split())


def cherokee(html):
    """The rows of the Cherokee National Forest's table of road construction, the head first; ValueError where the page has none."""
    trs = [[_cell(t) for t in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", tr)] for tr in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", html)]
    i = next((k for k, r in enumerate(trs) if any("Lat" in c for c in r)), None)
    out = [[c.replace("_", " ") for c in trs[i]]] + [r for r in trs[i + 1:] if len(r) >= len(trs[i])] if i is not None else []
    if len(out) < 2:
        raise ValueError("no table of road construction")
    return out


def nc_seasonal(html):
    """The seasonal road closures of the National Forests in North Carolina: [dict(name, id, extra, window, july)]."""
    import html as _h
    from closuretable import _MONTHS, _covers_july, _window
    i, j = html.find("Trail and Road Seasonal Closures"), html.find("Peregrine Falcon Rock Cliff")
    if i < 0 or j < i:
        raise ValueError("the road closures section not found")
    s = re.sub(r"(?is)<button.*?</button>", lambda m: "\n" + re.sub(r"<[^>]+>|\s+", " ", m.group(0)).strip() + "\n", html[i:j])
    lines = [re.sub(r"<[^>]+>", "", l).strip() for l in _h.unescape(re.sub(r"(?i)<(br|/p|/li|/h\d)[^>]*>", "\n", s)).split("\n")]
    out, win, wtext = [], None, None
    for l in (l for l in lines if l):
        w = _window(l) if re.search(r"(?i)\b(" + "|".join(_MONTHS) + r")\b", l) and "(" not in l else None
        if w:
            win, wtext = w, l
            continue
        m = re.match(r"^(.*?)\s*\((?:FS|FR)\s*([0-9]+[A-Z]?(?:[-. ][0-9A-Z]+)?)\b[^)]*\)\s*:?\s*(.*)$", l)
        if m and win:
            out.append(dict(name=m.group(1), id=re.sub(r"\s+", "", m.group(2)).upper(), extra=m.group(3), window=wtext, july=_covers_july(win)))
    if not out:
        raise ValueError("no roads read")
    return out


READERS = {"cherokee": cherokee, "nc_seasonal": nc_seasonal}


def kept(key):
    """(rows, " (as of Dec 17)") of a page as last read, or ([], "")."""
    try:
        with open(KEPT, encoding="utf-8") as f:
            p = json.load(f)[key]
    except (OSError, KeyError, ValueError):
        return [], ""
    d = dt.date.fromisoformat(p["read"])
    return p["rows"], f" (as of {d:%b} {d.day}, {d.year})"


def take(path, day=None):
    """A page a person saved, into data/fs_pages.json; its key. The day: the file's own, unless given (YYYY-MM-DD)."""
    with open(path, encoding="utf-8", errors="replace") as f:
        html = f.read()
    for key, read in READERS.items():
        try:
            rows = read(html)
        except ValueError:
            continue
        have = json.load(open(KEPT, encoding="utf-8")) if os.path.exists(KEPT) else {}
        on = day or f"{dt.date.fromtimestamp(os.path.getmtime(path))}"
        if on < have.get(key, {}).get("read", ""):
            print(f"{key}: {path} is of {on}, the one held of {have[key]['read']}: left as it is")
            return key
        have[key] = dict(url=URLS[key], read=on, rows=rows)
        with open(KEPT + ".tmp", "w", encoding="utf-8") as f:
            json.dump(have, f, indent=1, ensure_ascii=False)
        os.replace(KEPT + ".tmp", KEPT)
        print(f"{key}: {len(rows)} rows, of {have[key]['read']}, in {KEPT}")
        return key
    raise ValueError(f"{path}: neither of the two pages ({', '.join(URLS.values())})")


def saved():
    """The pages a person saved that are newer than what is held, the oldest first."""
    import userfiles
    d = os.path.join(userfiles.ROOT, "usfs", "closure_pages")
    fs = sorted((os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith((".html", ".htm"))), key=os.path.getmtime) if os.path.isdir(d) else []
    last = min((kept_day(k) for k in URLS), default="")
    return [f for f in fs if f"{dt.date.fromtimestamp(os.path.getmtime(f))}" > last]


def kept_day(key):
    """The day a held page was read ("2026-12-17"), or ""."""
    try:
        with open(KEPT, encoding="utf-8") as f:
            return json.load(f)[key]["read"]
    except (OSError, KeyError, ValueError):
        return ""


if __name__ == "__main__":
    for p_ in sys.argv[1:] or saved():
        take(p_)
    print("; ".join(f"{k}: as of {kept_day(k) or 'never'}" for k in URLS))
