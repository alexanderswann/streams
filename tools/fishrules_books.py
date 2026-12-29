"""The states' fishing rule books -> data/seed/rules/ (books.csv, vt.csv, ca_text.csv), a row for every listed water and stretch in the book's own words (2026-12-29).

  python -I tools/fishrules_books.py <folder of the books> [out folder]

The folder holds the files as the states publish them: or.pdf (Oregon Sport Fishing Regulations), id.txt (Idaho Fishing Seasons & Rules,
the PDF's text), ct.txt, va.txt, va_dh.txt, wv.txt (the pages' or the PDF's text, one line per paragraph), vt/<ID>.html (Vermont's page of
each mapped stretch) and ca_text.geojsonl.gz (the regulation table of CDFW's map service). fishrules.py reads the tables and places them; what a rule means (closed, from when to when) is worked out there from the words, not here. A new year's book: put it in the
folder, set its year in BOOKS, run this again and look at the difference in git."""
import collections, csv, glob, gzip, html, json, re, sys

BOOKS = dict(OR=("2027 Oregon Sport Fishing Regulations", 2027, "https://myodfw.com/fishing/regulations"),
             ID=("Idaho Fishing Seasons & Rules 2025-2027, 2nd edition", 2027, "https://idfg.idaho.gov/rules/fish"),
             CT=("Connecticut River and Stream Regulations", 2026, "https://portal.ct.gov/deep/fishing/freshwater-fishing-guide/river-and-stream-regulations"),
             VA=("Virginia DWR, Special Regulation Trout Waters", 2026, "https://dwr.virginia.gov/fishing/trout/special-regulation-trout-waters/"),
             VADH=("Virginia DWR, Delayed Harvest Waters", 2026, "https://dwr.virginia.gov/fishing/trout/delayed-harvest-waters/"),
             WV=("West Virginia Fishing Regulations Summary 2026", 2026, "https://wvdnr.gov/fishing-regulations/"))
COLS = ["state", "zone", "water", "county", "basin", "stretch", "rule", "year", "book", "link"]


def row(st, water, rule, stretch="", zone="", county="", basin=""):
    s = lambda v: re.sub(r"\bfi (?=[a-z])", "fi", re.sub(r"\s+", " ", re.sub("[\ufffd]", ".", re.sub("[\u200b\u200e\ufeff]", "", v or ""))).strip())
    return dict(state=st, zone=zone, water=s(water), county=s(county), basin=s(basin), stretch=s(stretch), rule=s(rule), year=BOOKS[st][1],
                book=BOOKS[st][0], link=BOOKS[st][2])


# ---- Oregon: the names are set in one bold type, their basin beside them in another, a stretch in the text's bold, the rules in bullets
def _whole(t):
    """The PDF splits a line's first letters off ("Cl osed", "2 t rout", "N o limit")."""
    t = re.sub(r"^\*?\s*", "", t.strip())
    t = re.sub(r"^(\d)\s+(\d)(?= )", r"\1\2", t)
    t = re.sub(r"^(\d+)\s+([a-z])\s+(?=[a-z])", r"\1 \2", t)
    t = re.sub(r"^([A-Z])\s+(?=[a-z])", r"\1", t)
    return re.sub(r"^(?!No |An |As |At |In |On |Of |Up |To |By |If |It |Or |Do )([A-Z][a-z])\s+(?=[a-z])", r"\1", t)


def oregon(pdf):                    # (the pages on the Columbia itself are tables of its salmon, steelhead and sturgeon seasons: left out)
    import pypdf
    r, out, zone = pypdf.PdfReader(pdf), [], ""
    water = basin = stretch = ""; rules = []; seen_rule = True; bullet = False
    def close():
        if water and rules:
            out.append(row("OR", water, " · ".join(rules), stretch, zone, basin=basin))
    for n, p in enumerate(r.pages):
        sp = []
        def see(t, cm, tm, fd, fs):
            if t.strip() and fd:
                x, y = tm[4] * cm[0] + tm[5] * cm[2] + cm[4], tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
                sp.append((round(x, 1), round(y, 1), fd.get("/BaseFont", "").split("+")[-1], fs * abs(tm[0] or 1), t.replace("\n", "")))
        p.extract_text(visitor_text=see)
        head = [t for x, y, f, s, t in sp if s > 20 and "ZONE" in t.upper()]
        # a table of the listed waters has three or four columns, each with its names and bullets at its left edge; a water's text runs on
        # in the next column and on the next such page
        at = collections.Counter(int(x // 5) * 5 for x, y, f, s, t in sp if 8 < s < 9.6 and ("•" in t or f.startswith("FuturaPT-Bold")))
        left = []
        for x, k in sorted(at.items()):
            if k >= 3 and (not left or x - left[-1] > 60):
                left.append(x)
        table = bool(left) and any(f.startswith("FuturaPT-Bold") and 8.8 < s < 9.6 for x, y, f, s, t in sp)
        if not table:
            close(); water, rules = "", []
            if not head:
                continue
        if head:
            close(); rules = [] if water else rules
            zone = re.sub(r"\W+", " ", head[0]).strip().title().split(" Zone")[0] + " Zone"
        # lines of the text's own types, by column (a new column starts where the text jumps up) in the order they are set
        lines = []
        for x, y, f, s, t in sp:
            k = "name" if f.startswith("FuturaPT-Bold") and 8.8 < s < 9.6 and not re.fullmatch(r"\s*\d+\s*", t) else "basin" if f == "FuturaPT-Medium" and 8.8 < s < 9.6 else \
                "bold" if f == "MinionPro-Bold" else "text" if f.startswith("MinionPro") else None
            if k is None:
                continue
            if lines and abs(lines[-1][0] - y) < 2 and -30 < x - lines[-1][3] < 220:
                q = lines[-1]
                q[2].append((x, k, t)); q[3] = x
            else:
                lines.append([y, x, [(x, k, t)], x])
        if not table or not zone:                               # (the general rules in front of the first zone)
            continue
        for y, x0, q, _ in sorted(lines, key=lambda l: (sum(l[1] >= e - 4 for e in left), -l[0])):
            q = [z for z in q]
            kinds = {k for _, k, t in q if t.strip() not in ("•", ".", "")}
            t = "".join(t for _, k, t in q)
            if re.search(r"^\s*\d*\s*20\d\d\s+OREGON SPORT|OREGON SPORT FISHING REG", t):
                continue
            if "name" in kinds and "•" not in t:
                nm = "".join(t for _, k, t in q if k == "name").strip(); bs = "".join(t for _, k, t in q if k == "basin").strip()
                if seen_rule:
                    close(); water, basin, stretch, rules, seen_rule = nm, bs, "", [], False
                else:
                    water += " " + nm; basin += " " + bs
                continue
            if kinds == {"basin"} and not seen_rule:
                basin += " " + t; continue
            if not water:
                continue
            new = "•" in t
            t = t.replace("•", " ").strip()
            if new and not t:
                bullet = True; continue
            if kinds and kinds <= {"bold"} and not new and not bullet and x0 < 1e9 and not re.match(r"(?i)cl ?osed\.?$", t):
                if rules and seen_rule:          # a stretch under the same water
                    close(); rules, stretch = [], ""
                stretch += " " + _whole(t); seen_rule = False; continue
            if new or bullet or not rules:
                if not (new or bullet) and not rules:      # words of the stretch in the plain type
                    stretch += " " + t; continue
                rules.append(_whole(t)); seen_rule = True; bullet = False
            else:
                rules[-1] += ("" if len(rules[-1]) < 3 or rules[-1].endswith("-") else " ") + t
    close()
    return out


# ---- Idaho: a name, "Section:" lines, bullets; a region's special rule waters follow its "Special Rule Waters" heading
def idaho(txt):
    out, zone, on = [], "", False
    water = stretch = ""; rules = []
    def close():
        if water and rules:
            out.append(row("ID", water, " · ".join(rules), stretch, zone))
    for l in txt.split("\n"):
        l = re.sub(r"\bT (?=(?:rout|eton|homas|hurmon|imber)\b)", "T", l.strip())
        if m := re.match(r"Special Rule Waters for the (.+?) Region", l):
            close(); water, stretch, rules, zone, on = "", "", [], m[1] + " Region", True; continue
        if not l or not on or re.match(r"Idaho Fishing Seasons & Rules|For waters not listed|^\W*See Page|^[A-Z ]{12,}$", l):
            continue
        if re.fullmatch(r"(?:Upper Snake|Southeast|Southwest|Salmon|Panhandle|Clearwater|Magic Valley)", l):
            continue
        if re.match(r"►|https?:|white fin tip", l):
            close(); water, rules, on = "", [], False; continue
        if l.startswith("•"):
            rules.append(l[1:].strip())
        elif m := re.match(r"(?:Section: ?|All Sections:|Remainder of|All other sections)", l):
            if rules:
                close(); rules = []
            stretch = l[m.end():] if m[0].startswith("Section") else l
        elif rules and re.match(r"(?:Brook|Cutthroat|Rainbow|Brown|Bull)? ?Trout\b(?! Creek| Lake)", l):
            rules[-1] += " " + l
        elif rules and (l[0].islower() or l[0].isdigit() or l[0] in "(," or re.search(r"(?:[-–,;]|\b(?:and|or|the|of|to|no|for|through|except|from|with|may|Brook|Cutthroat|Memorial|be|Rainbow|Upper|is|–|barbless|hooks))$", rules[-1])):
            rules[-1] += ("" if rules[-1].endswith("-") else " ") + l
        elif rules:
            close(); water, stretch, rules = l, "", []
        elif stretch:
            stretch += " " + l
        else:
            water += " " + l
    close()
    return out


# ---- a booklet's other text is no water: species lists, licence notes, records and tips, set in the same type as the waters' names
_WATER = re.compile(r"(?i)\b(?:creeks?|cr|rivers?|lakes?|forks?|branch|run|brook|ponds?|reservoirs?|slough|canals?|streams?|bay|drain|falls|pool|kill|swamp|springs?|"
                    r"dams?|tributar\w+|laurel|ditch|draft|race|wilderness|wildlife (?:management )?area|state park|pits?|pothole|lagoon|harbor)\b")
_BOATS = re.compile(r"^(?:.{3,90}?\s-\s(?:Electric motors only|No motors)\s+)+(?=\S)")       # (Idaho's list of lakes with a motor rule, run into the next name)
_ASIDE = re.compile(r"\s*\(?\b[Ss]ee (?:map on )?[Pp]ages? \d[\d-]*\)?|^River is illegal\s+")
_TALK = re.compile(r"(?i)\b(?:pages? \d|photo|licen[sc]es?|qr code|\w+\.gov|please|thanks|tips|risks\?|nongame|other fish|stocked|for example|must be|may be taken|"
                   r"photographs?|nerka|recycling|(?:weekend|limits?)$)|^(?:fishing season|between hells|if this|however|oncorhynchus|grayling,|river drainage)")


def clean(r):
    """The row with its water's name alone, or None where the line names no water."""
    w = _ASIDE.sub("", _BOATS.sub("", r["water"])).strip()
    return dict(r, water=w) if len(w) <= 300 and len(r["stretch"]) <= 600 and _WATER.search(w) and not _TALK.search(w) else None


# ---- Connecticut: "FENTON RIVER , Mansfield-Willington (T); Intermittent sections ..." and the paragraphs under it
def connecticut(txt):
    out, cur = [], None
    for l in txt.split("\n"):
        l = re.sub("[\u200b\u200e\ufeff]", "", l).strip()
        if out and re.match(r"(?i)content last updated|phone:|e-mail:|(?:please )?contact .*questions|for (?:more|further) information", l):
            break                                              # the page's foot
        m = re.match(r"([A-Z][A-Z' .\-]{3,}(?:, ?(?:EAST|WEST|NORTH|SOUTH|MIDDLE) BRANCH)?(?: ?\([^)]*\) ?)?(?: ?AND TRIBUTARIES ?)?) ?, ?([A-Z][a-z][A-Za-z \-./]*?) ?"
                     r"(?:\(([A-Z ,]+)\)|;|$)[;. ]*(.*)$", l)
        m = m or re.match(r"((?=[A-Z' .]*\b(?:BROOK|RIVER|CREEK|POND|STREAM)\b)[A-Z][A-Z' .]{3,}(?:(?:and|&) [A-Z' .]+)*)[^,;]*, ?([A-Z][a-z][A-Za-z \-./]*)()()", l)
        if m:
            cur = dict(w=m[1].title().replace("'S", "'s"), t=m[2]); rest = m[4]
            out.append((cur, rest, [])); continue
        if cur and l and len(l) > 3 and not re.match(r"(?i)top of page|^[A-Z]$|back to|contact us|department of energy", l):
            out[-1][2].append(l)
    rows = []
    for c, rest, more in out:
        rules, stretch = [], ""
        head = re.compile(r"(?i)^(?:wild trout management area|trout management area|trout park|within|from|upstream|downstream|tidal|sea-run|entire|no fishing|trophy|atlantic salmon|thermal)")
        for l in more:
            if head.match(l) and re.search(r"(?i)\bfrom\b|\bto\b|upstream|downstream|within|entire|section", l):
                if rules:
                    rows.append(row("CT", c["w"], " · ".join(rules), stretch, county=c["t"])); rules = []
                stretch = l
                if re.match(r"(?i)no fishing|closed", l):
                    rules.append(l)
            else:
                rules.append(l)
        if rules:
            rows.append(row("CT", c["w"], " · ".join(rules), stretch, county=c["t"]))
    return rows


# ---- Virginia: "Little Stony Creek (Giles County):" and its paragraphs, under a heading that is the rule
VA_RULE = {"9-inch": "9-inch minimum size · Only single-point hook artificial lures may be used", "16-inch": "16-inch minimum size, 2 trout a day · Only single-point hook artificial lures may be used",
           "20-inch": "20-inch minimum size, 1 trout a day · Fly fishing only", "Catch and Release": "Catch and release only · Only single-point hook artificial lures may be used"}
VA_DH = "October 1 through May 31: catch and release only, single-point hook artificial lures · June 1 through September 30: rules of a stocked trout water"


def virginia(txt, dh=False):
    out, rule, cur = [], VA_DH if dh else "", None
    for l in txt.split("\n"):
        l = l.strip()
        if not dh and len(l) < 75 and (k := next((k for k in VA_RULE if l.startswith(k)), None)):
            rule, cur = VA_RULE[k], None
        elif not dh and re.match(r"Get Landowner Permits|Bait Allowed", l):       # (the page's own list of contents ends here)
            rule, cur = "", None
        elif m := re.match(r"\*?([A-Z][^:]{3,150}?) ?\(([^)]*Count(?:y|ies)[^)]*)\) ?:", l):
            cur = dict(w=m[1], c=re.sub(r"\s*Count(?:y|ies)", "", m[2])); own = l[m.end():].strip()
            out.append([cur, "" if rule else own, rule or ""])
            if own and not rule:
                out[-1][2], cur = own, None
        elif cur is not None and l and not out[-1][1] and len(l) > 30:
            out[-1][1] = l
        elif cur is not None and re.search(r"(?i)catch and release|must be released|only be |permit", l) and len(l) < 400:
            out[-1][2] += " · " + l
    r = []
    for c, stretch, rule in out:
        if rule:
            for w in re.split(r"/|,? and (?=[A-Z][a-z]+ (?:Creek|Branch|Run|River)\b)|, (?=[A-Z])", re.sub(r"(?i),? and their tributaries|big and little wilson creeks", lambda m: "Big Wilson Creek, Little Wilson Creek" if "wilson" in m[0].lower() else "", c["w"])):
                if w.strip():
                    r.append({**row("VA", w, rule, stretch.replace("*", ""), county=c["c"]), **(dict(book=BOOKS["VADH"][0], link=BOOKS["VADH"][2]) if dh else {})})
    return r


# ---- West Virginia: "Glade Creek of New River – Raleigh County" and its section, under the list's heading
WV_RULE = {"CATCH-AND-RELEASE": "Catch and release only · Only artificial flies and lures · Fishing in daylight hours only",
           "DELAYED HARVEST STREAMS": "November 1 – May 15: catch and release only, artificial flies and lures · May 16 – October 31: general regulations",
           "FLY FISHING ONLY": "Fly fishing only · Catch and release only · Fishing in daylight hours only", "Streams": "March through May: only children 14 or under and people with a Class Q permit may fish"}


def west_virginia(txt):
    t = txt[txt.index("For catch-and-release waters listed on page 4") - 40:]
    out, rule, cur, wrap = [], "", None, ""
    for l in t[:t.index("Mash Fork of Camp Creek")+400].split("\n"):
        l = l.replace("\t", " ").rstrip(); k = l.strip()
        if k in WV_RULE:
            rule, cur = WV_RULE[k], None; continue
        if re.match(r"REDUCED CREEL|Trout stocking|TROUT STOCKING|Lakes$|Regulations Public", k):
            rule, cur = "", None; continue
        m = re.match(r"([A-Z][A-Za-z' ]+?(?: and (?:all )?(?:its )?tributaries)?) ?[–-] ?(.*)$", wrap + k if wrap else k)
        if rule and m and (re.search(r"(?i)\bcount(?:y|ies)|/|^$", m[2]) and re.search(r"(?i)\b(river|creek|run|fork|branch|tributaries|cranberry)\b", m[1])) and not re.match(r"\d", k):
            cur = [m[1], m[2], rule, ""]; out.append(cur); continue
        if cur is not None:
            if not cur[1] and re.search(r"(?i)\bcount(?:y|ies)", k):
                cur[1] = k
            else:
                cur[3] += " " + k
    return [row("WV", w, r, s, county=re.sub(r"(?i)\s*\bcount(?:y|ies).*|\d.*", "", c)) for w, c, r, s in out]


# ---- Vermont: the page behind each stretch of the state's map of special regulations, vt/<ID>.html. "All Species" rows are closures
def vermont(folder):
    cl = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()
    out = []
    for f in sorted(glob.glob(f"{folder}/vt/*.html")):
        t = open(f, encoding="utf-8", errors="replace").read()
        rows = [[cl(c) for c in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", r)] for r in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", t)]
        rule = []
        for r in (r for r in rows if len(r) >= 5):
            if r[0] == "All Species" and "Closed" in r[3]:
                rule.append(r[4] if r[4].startswith("Closed") else f"{r[3]} {r[4]}")
            elif re.match(r"Brook Trout, Brown Trout, Rainbow Trout", r[0]):
                rule += ["Trout: " + "; ".join(x for x in (r[1] if r[1] != "NA" else "", r[2] if r[2] != "0" else "", r[3], r[4]) if x)]
        out.append([re.search(r"(\d+)\.html", f)[1], cl(re.search(r"General Regulations - ([^<]*)", t)[1]), " · ".join(rule)])
    return out


# ---- California: the rule's own words by its number (the regulation table of CDFW's map service), sections 7.40(b) and 7.50(b) only
def california(gz):
    out = {}
    for l in gzip.open(gz, "rt", encoding="utf-8"):
        a = (json.loads(l) if l.strip() else {}).get("attributes") or {}
        c, v = (a.get("code") or "").strip(), re.sub(r"\s+", " ", re.sub(r"\[/?[A-Za-z ]+\]", "", a.get("verbatim") or "")).strip()
        if re.match(r"7\.[45]0\(b\)", c) and v:
            out[c] = v
    return sorted(out.items())


if __name__ == "__main__":
    d, out = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "data/seed/rules"
    t = lambda f: open(f"{d}/{f}", encoding="utf-8", errors="replace").read()
    def write(name, cols, rows):
        with open(f"{out}/{name}", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(cols); w.writerows(rows)
        print(f"{out}/{name}", len(rows), "rows")
    rows = [r for r in oregon(f"{d}/or.pdf") if r["zone"] != "Marine Zone" and r["water"] != "Columbia River"] + idaho(t("id.txt")) + connecticut(t("ct.txt")) + virginia(t("va.txt")) + \
        virginia(t("va_dh.txt"), True) + west_virginia(t("wv.txt"))
    rows = [c for r in rows if (c := clean(r) if r["state"] in ("ID", "OR") else r)]
    write("books.csv", COLS, [[r[c] for c in COLS] for r in rows])
    write("vt.csv", ["id", "water", "rule"], vermont(d))
    write("ca_text.csv", ["code", "text"], california(f"{d}/ca_text.geojsonl.gz"))
