"""The day printed on a card is the data's own day, never the build's or the file's (2026-12-30). A card says either "as of <day>" (the record's own, also
where the day stands alone) or "read <day>" (when we read it); the first must be the source's.

  FAILS   a day of a record, or of a last stocking, survey or sighting, that is later than the build
          "as of" a day later than the source's own last edit, where the copy we keep holds that (netcache/parcels-day-*, parcels-meta-*), and
          the copy is as new as the claim
          "as of" the very day the map was made on MANY cards of one source where the kept copy shows another edit day; or, with nothing kept,
          on THREE sources of the map or more (some counties edit their parcels every night: one or two are listed, not failed)
          one day, the map's own, on nearly all cards of a source's text, for three waters or more
          a rule read by hand (data/access_rules.csv, falls_rules.csv, bike_rules.csv) printed with another day than its table's `read`
  listed  sources whose cards give no day of the record, by their number of cards; a source whose day can't be checked

    .venv/bin/python audit/scripts/printed_day.py [area ...]        (SITE_DIR, TABLES_DIR, AUDIT_BUILD_ROOT: common.py)
Writes printed_day.csv: map, kind, source, day, cards, what."""
import collections, csv, datetime as dt, glob, gzip, json, os, re, sys
import sitefile
from common import BROOT, NAMES, TABLES
from drawnmap import FILES, Map

MANY, MOST, THREE = 50, 0.8, 3   # so many cards of one source on one day, being this share of its dated cards, is no chance
MON = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
DAY = r"(20\d\d-\d\d-\d\d|(?:Jan|Feb|Mar|Apr|May|June?|July?|Aug|Sept?|Oct|Nov|Dec)[a-z]*\.? \d{1,2}, 20\d\d)"
PAST = re.compile(r"((?:last|last on|last the week of|as of|looked up by hand|iNaturalist|caught|seen|surveyed|measured|sampled|counted)[ :(]{1,3})" + DAY)
RULES = {"access_rules.csv": ("place_rules",), "falls_rules.csv": ("fall_rules",), "bike_rules.csv": ("bike_rules",)}


SAME = "as of the day the map was made, nothing kept to prove it"


def days(text):
    """The first day a text names: (date, whole day or only its month), or (None, False)."""
    t = str(text or "")
    m = re.search(r"(20\d\d)-(\d\d)(?:-(\d\d))?(?!\d)", t)
    if m:
        y, mo, d = int(m[1]), int(m[2]), m[3]
    else:
        m = re.search(r"\b([A-Z][a-z]{2})[a-z]*\.? (?:(\d{1,2}), )?(20\d\d)\b", t)
        if not m or m[1].lower() not in MON:
            return None, False
        y, mo, d = int(m[3]), MON[m[1].lower()], m[2]
    try:
        return dt.date(y, mo, int(d or 1)), bool(d)
    except ValueError:
        return None, False


def reading(text):
    """Whether a day is said to be the day we read it, not the record's."""
    return bool(re.match(r"\s*(?:read|copy)\b", str(text or ""), re.I))


def made(folder):
    """The days a map was made on (its build_stamp.json), as a set; the last one is its build's."""
    p = f"{folder}/build_stamp.json"
    runs = json.loads(sitefile.read_text(p))["runs"].values() if sitefile.exists(p) else ()
    return {dt.date.fromisoformat(str(r[k])[:10]) for r in runs for k in ("started_at", "ended_at") if re.match(r"20\d\d-\d\d-\d\d", str(r.get(k) or ""))}


def kept_edits(area):
    """{the source's name: (the day its data were last changed, the day we asked)}, from the build's kept copies."""
    out = {}
    for p in glob.glob(f"{BROOT}/data/raw/{area}/_shared/netcache/parcels-day-*") + glob.glob(f"{BROOT}/data/raw/{area}/_shared/netcache/parcels-meta-*"):
        try:
            with (gzip.open if p.endswith(".gz") else open)(p, "rb") as f:
                j = json.loads(f.read())
            t = (j["data"] or {}).get("t")
            if t:
                out[str(j["what"]).rsplit(":", 1)[0]] = dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).date(), dt.date.fromisoformat(j["fetched"][:10])
        except (OSError, ValueError, KeyError, AttributeError):
            continue
    return out


def claims(m):
    """[(kind, source, the day's words, cards)] of the tables whose cards print one."""
    out = []
    if m.parcels:
        n = collections.Counter(f[4] for f in m.parcels["f"])
        out += [("parcels", s[0], s[3], n[i]) for i, s in enumerate(m.parcels["src"])]
    if m.land:
        n = collections.Counter(p.get("s") for p in m.land["f"])
        out += [("land", s[0], s[1], n[i]) for i, s in enumerate(m.land.get("t") or [])]
        g = collections.Counter(i for p in m.land["f"] for i in p.get("g") or [])
        by = collections.Counter()
        for i, x in enumerate(m.land.get("g") or []):
            if x[2]:
                by[re.sub(r"[()]", "", str(x[2])).strip()] += g[i]
        out += [("land flags", "the flags of closed or restricted land", t, k) for t, k in by.items()]
    return out


def judge(kind, source, text, cards, build, edits):
    """(what is wrong or None, what can't be told or None) of one source's day."""
    d, whole = days(text)
    last = max(build) if build else None
    if d is None:
        return None, "no day of the record" if not text else None
    if last and d > last:
        return f"later than the build ({last})", None
    if reading(text):
        return None, None
    edit, asked = edits.get(source, (None, None))
    if edit and asked >= d and whole and d > edit + dt.timedelta(days=1):
        return f"later than the source's last edit ({edit})", None
    if whole and d in build and cards >= MANY:
        if edit and asked >= d:
            return (None if abs((d - edit).days) <= 1 else f"the day the map was made; the source was last edited {edit}"), None
        return None, SAME
    return None, None if edit or not whole else "nothing kept to check it by"


def rules(m, folder=None):
    """[(table, source, printed, its own)] of the rules read by hand whose card has another day."""
    out = []
    for f, keys in RULES.items():
        p = f"{folder or f'{BROOT}/data'}/{f}"
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8") as h:
            own = collections.defaultdict(set)
            for r in csv.DictReader(x for x in h if not x.startswith("#")):
                own[r.get("url")].add(days(r.get("read"))[0])
        for r in (x for k in keys for x in m.lbl.get(k) or []):
            if r.get("u") in own and r.get("d") and days(r["d"])[0] not in own[r["u"]]:
                out.append((f, r.get("s") or r["u"], r["d"], ", ".join(sorted(str(x) for x in own[r["u"]] if x))))
    return out


def texts(m, build):
    """[(words before the day, day, cards, what)] of the days in the cards' own text: a past that lies after the build, one day on nearly all."""
    by, last, waters = collections.defaultdict(collections.Counter), max(build) if build else None, collections.defaultdict(set)
    for f in FILES:
        s = m.text(f)
        for x in PAST.finditer(s):
            who = re.sub(r"\d+", "#", re.split(r'[<>"·;|]', s[max(0, x.start() - 90):x.start()])[-1]).strip()
            water, _, who = who.rpartition(": ")              # ("South Saluda River: SCDNR stocked it 4x in 2026, last Dec 16, 2026")
            who = f"{who[-45:]} {x[1].strip()}"
            by[who][days(x[2])[0]] += 1
            waters[who].add(water)
    out = []
    for who, n in by.items():
        n.pop(None, None)
        late = {d: k for d, k in n.items() if last and d > last}
        out += [(who, d, k, f"later than the build ({last})") for d, k in late.items()]
        for d, k in n.items():
            if d in build and d not in late and k >= MANY and k >= MOST * sum(n.values()) and len(waters[who]) >= THREE and "looked up" not in who:
                out.append((who, d, k, "the day the map was made on nearly every card"))
    return out


def main(areas):
    rows, bad = [], 0
    for a in areas or NAMES:
        m = Map(a)
        if not m.there:
            continue
        build, edits, seen = made(m.folder), kept_edits(a), claims(m)
        wrong, open_, same = [], collections.Counter(), []
        for kind, s, t, n in seen:
            what, note = judge(kind, s, t, n, build, edits)
            if what:
                wrong.append((kind, s, t, n, what))
            if note:
                open_[note] += 1
                if note == SAME:
                    same.append((kind, s, t, n, "the day the map was made, as on others of its sources"))
                    print(f"    listed: {s[:70]}: {n:,} cards {SAME}")
                if n >= 1000 and note == "no day of the record":
                    print(f"    listed: {s[:70]}: {n:,} cards, no day of the record")
        wrong += same if len(same) >= THREE else []
        wrong += [("rule", f"{s} ({f})", d, 1, f"its table says read {own}") for f, s, d, own in rules(m)]
        wrong += [("text", who, str(d), k, what) for who, d, k, what in texts(m, build)]
        bad += len(wrong)
        print(f"  {a}: made {max(build) if build else 'on no day on record'}; {len(seen)} sources of land and parcels, {sum(1 for x in seen if days(x[2])[0])} with a day; {len(wrong)} wrong"
              + "".join(f"; {k}: {n}" for k, n in open_.items()))
        for kind, s, t, n, what in wrong:
            print(f"    BROKEN {kind} {s[:90]}: \"{t}\" on {n:,} cards, {what}")
        rows += [[a, *x] for x in wrong]
    with open(f"{TABLES}/printed_day.csv", "w", newline="") as f:
        csv.writer(f).writerows([["map", "kind", "source", "day", "cards", "what"], *rows])
    print(f"printed_day: {bad} days that aren't the data's own" if bad else "printed_day: every day that can be checked is the data's own")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
