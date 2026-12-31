"""Rules at the waterfalls and swimming holes: private land, no swimming, closed. Read at the map step (06_map.py), so nothing earlier runs
again. A place with a rule says so first on its card, with whose word it is and the day it was read; it stays on the map as a waterfall, but
never with a swimming place's icon, line or list entry, and with no way in where entering is forbidden.

A rule is a row {t, s, u, d, k}: the sentence, whose word it is, its address, the day it was read, and its kind:
  in     nobody may go in: private and posted, or closed. No directions, no walking time
  ask    private or closed as far as the source knows ("probably private", "reported closed"): the way in stays, not a word of swimming
  swim   one may go there, not swim
  gone   the falls are under a reservoir's water, or no longer there (fallnotes.py gone, flat): no swimming word either
  care   a warning beside whatever else the card says (visitors drowned here; part of the land is private; closed at times)
  open   (the table only) looked at, and nothing forbids it: no line, whatever the note's words seem to say

Where they come from, for every map alike:
  the table     data/falls_rules*.csv: an agency's own page, and the fields of guides that have one for it (ncwaterfalls.com "no
                trespassing", New England Waterfalls "swimming" and "private property", Tennessee Landforms "access"), a row a place, by
                its point; `also` is a guide's field that is no rule (Portland State University's list: the swimming skill). A place closed for a time has `since` and `ask_days`: audit/scripts/falls_rules.py lists what is due to be
                asked again
  outlines      data/falls_rules_areas.geojson: a rule for all the water inside (a city that bans swimming in its creeks); and the closures
                the map draws anyway: LA County's fire closure areas (02d_trails.py), trail and area closures of a park or forest
                (07_road_closures.py's orders; its other orders are food storage, camping, winter ranges, and close no waterfall)
  saved copies  OpenStreetMap's access and swimming tags (osm_falls.json), Georgia's list of private waterfalls (ga_waterfalls_csv.json)
  the words     of the notes that come with a fall (from_note): "posted private", "no swimming", "closed to the public". Read a clause at a
                time, and only where the clause speaks of the place itself: not "private land around", "respectful visitors allowed", "closed
                in winter", "roadside view", a park called Private ...
Where two speak, the strictest is said (RANK); of two alike, the table before the notes: its words were read for this."""
import contextlib, csv, datetime, glob, json, os, pathlib, re, sqlite3
import geopandas as gpd, numpy as np, shapely
import closedwaters

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
RANK = ("in", "swim", "gone", "ask", "care")
NO_SWIM, NO_WAY = {"in", "swim", "gone", "ask"}, {"in"}
NEAR_M, NAMED_M, OSM_M = 45, 800, 30          # a row's place: the fall within 150 ft of its point, or of its name within half a mile
GA_PRIVATE = "f602c5"                          # (agencyfalls2.GA_PRIVATE: "Private Georgia Waterfalls")

# ---- the words of a note ----
_PRIV = r"\bprivate(?:ly[- ]owned)?\b(?: (?:property|land))?"
_ALLOWED = re.compile(r"\b(?:visitors?|public|people|hikers|guests|swimmers|swimming)\b[^.;]{0,30}\b(?:allowed|welcome|permitted|admitted)\b|\bopen to (?:the public|visitors|all)\b"
                      r"|\b(?:owners?|landowners?)\b[^.;]{0,25}\b(?:allows?|lets?|permits?|welcomes?)\b|\bwelcome to visit\b|\bpublic access\b(?! (?:is )?(?:closed|not))", re.I)
_NOT = re.compile(r"\bnot? (?:longer )?(?:allowed|welcome|permitted|open)\b|\bno (?:visitors|public)\b|\bnot open\b", re.I)
# private land beside the place, not under it
_BESIDE = re.compile(r"\b(?:private|posted)(?:ly[- ]owned)?(?: (?:property|land|homes?|houses?|lots?|parcels?))?,? (?:all )?(?:around|nearby|beyond|next door|adjoining|adjacent|upstream|downstream|above|below|past|"
                     r"across|on (?:the other|either|both|one) (?:sides?|banks?)|beside|behind|near)\b"
                     r"|\b(?:surrounded by|next to|borders?(?: on)?|bordering|beside|near|past|beyond|avoid(?:ing)?|adjoin(?:s|ing)|abut(?:s|ting)|stay off|keep off|respect|cross(?:es|ing)?|"
                     r"do not (?:enter|cross)|don't (?:enter|cross)) (?:the |any |all |some |a )?(?:adjoining |nearby |neighbou?ring |surrounding )?(?:private|posted)\b", re.I)
_PARTLY = re.compile(r"\b(?:at least )?(?:one|the other|the far|the (?:north|south|east|west|left|right)) (?:side|bank)\b|\b(?:some|most|many|several) (?:of the )?(?:banks?|parts?|land|lots|spots?|sections?|sites|pools?)\b|\b(?:partly|partially|parts?(?: of it)?|half of it)\b(?= (?:is |are |on )?(?:private|posted))"
                     r"|\b(?:lower|upper|middle|other|best) (?:canyon|gorge|falls?|part|half|section|pools?|ones?|trail)\b(?=[^,;]*\b(?:private|posted)\b)"
                     r"|\b(?:path|trail|road|driveway|parking|lot)\b(?=[^,;]* (?:is|are) (?:private|posted))", re.I)
_MAYBE = re.compile(r"\b(?:probably|likely|possibly|perhaps|maybe|may be|might be|presumably|presumed|apparently|almost certainly|said to be|reportedly|believed to be|thought to be)\b(?=[^,;]*\bprivate\b)", re.I)
_PRIVATE = re.compile(rf"(?:^|[,:;(-] ?|\b(?:is|are|on|now|all|and|but|be|heavily|posted|certainly|probably|likely|possibly|entirely|strictly|sides?|banks?) ){_PRIV}(?= ?(?:$|[,:;.)(&-]|\b(?:and|but|posted|so|with|since|no|not|now|today|again|ownership|property|land)\b))", re.I)
_POSTED = re.compile(r"\bno[- ]tres?spass(?:ing)?\b|\btrespassing (?:is )?(?:forbidden|prohibited|not allowed|illegal)\b|\b(?:heavily|well|now|all) posted\b|\bposted (?:as )?(?:private|against trespass(?:ing)?|no)\b|\bposted(?= ?(?:$|[,;.)])| (?:since |in )?(?:19|20)\d\d)", re.I)
_OFF = re.compile(r"\boff[- ]limits\b|\bno (?:public|legal) (?:access|entry|way in)\b|\b(?:not|never) open to the public\b|\bpublic (?:is )?not (?:allowed|admitted)\b|\b(?:access|entry|entering|visiting) (?:is )?(?:not (?:allowed|permitted)|forbidden|prohibited)\b"
                  r"|\b(?:only )?(?:with|by) (?:the )?(?:owner'?s'? )?permission(?: only)?\b|\bpermission (?:is )?(?:needed|required)\b", re.I)
# "no swimming pool" and "no swimming hole" are no rule; nor is "no swimming after dark"
_NOSWIM = re.compile(r"\bno (?:swimming|wading|bathing)\b(?! (?:pools?|holes?|spots?|areas?|beach|lessons?|fee))|\bnot? (?:to )?swim(?:ming)? (?:is )?(?:allowed|permitted)\b"
                     r"|\bswimming\b[^.,;]{0,25}\b(?:not (?:be )?(?:allowed|permitted)|prohibited|forbidden|banned|illegal|against the (?:law|rules)|off[- ]limits)\b"
                     r"|\b(?:prohibits?|forbids?|bans?|banned|illegal|unlawful|not (?:allowed|permitted)|forbidden|prohibited) (?:all |to )?swim(?:ming)?\b|\b(?:do not|don't|never|no one may|you (?:may|must|can) ?not) swim\b", re.I)
_WHEN = re.compile(r"\b(?:when|unless|except|without|after|before|if|during|alone|in winter|at night|from|until)\b", re.I)
_ELSEWHERE = re.compile(r"\bswim\b[^.;]{0,25}\b(?:pools? called|above|below|upstream|downstream|near the (?:top|dam|brink)|the pool)\b", re.I)
_CLOSED = re.compile(r"\b(?:is|are|now|been|remains?|stays?|was|permanently|indefinitely|temporarily|currently|still|officially|area|access|canyon|gorge|falls?|trail|park|site|reported(?:ly)?) (?:now |currently |still |permanently |indefinitely |temporarily |reported(?:ly)? )*closed\b|^closed\b|\bclosed (?:to (?:the public|visitors|everyone|entry|all)|since|indefinitely|permanently|until further notice)\b", re.I)
_NOT_CLOSED = re.compile(r"\bclosed (?:in|for|during|over|each|every|from|at|on|between|by|after|before)? ?(?:the )?(?:winters?|season|seasonally|night|nights|dusk|dark|sunset|snow|weather|mondays?|tuesdays?|wednesdays?|thursdays?|fridays?|saturdays?|sundays?|weekends?|weekdays?|holidays?|"
                         r"january|february|march|april|may|june|july|august|september|october|november|december|(?:jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\b)"
                         r"|\bclosed to (?:cars?|(?:motor |motorized )?(?:vehicles?|traffic)|bikes?|biking|bicycles?|dogs?|pets?|horses?|camping|fires?|campfires?|fishing|hunting|boats?|boating|climbing|parking|stock|through traffic|drones?)\b"
                         r"|\b(?:road|rd|street|st|gate|bridge|campground|restrooms?|toilets?|store|restaurant|mill|mine|parking lot|lot|office|visitor center|quarry)\b[^.,;()]{0,15}(?: is| are| was|\() ?(?:now |currently )?closed\b|\b(?:re-?opened|once closed|was closed|were closed|not closed|never closed|closed[- ](?:canopy|basin|loop))\b", re.I)
_AT_TIMES = re.compile(r"\bclosed (?:at times|sometimes|occasionally|now and then|from time to time|on (?:busy|red flag) days)\b|\b(?:sometimes|often|occasionally|at times) closed\b", re.I)
_ASOF = re.compile(r"\bas of ((?:Jan|Feb|Mar|Apr|May|June?|July?|Aug|Sept?|Oct|Nov|Dec)[a-z]*\.? (?:\d{1,2}, )?20\d\d)\b", re.I)
_DROWNED = re.compile(r"\b(?:people|persons?|swimmers?|visitors?|hikers?|divers?|kayakers?|men|teens?|teenagers?|several|many|some|two|three|four|five|six|\d+)(?: have| has| had)? drowned\b|\bdrownings?\b", re.I)
_ROADVIEW = re.compile(r"\b(?:road-?side view|(?:view|views|viewed|seen|visible|viewable|glimpsed)\b[^.;]{0,30}\bfrom (?:the |its )?(?:[A-Z]{2,3} \d+|road(?:side)?|highway|street|bridge|[A-Z][\w' ]+ (?:Road|Rd)))\b")
_BREAK = re.compile(r"(?<!\bSt)(?<!\bMt)(?<!\bRd)(?<!\bDr)(?<!\bNo)(?<!\bca)(?<!\bmi)(?<!\bft)[.;](?=\s|$)|\s\((?=[^)]*\b(?:survey|Inventory|listings?|ArcGIS|OpenStreetMap|Database|gawaterfalls|Landforms|geomorphic)\b)")


def _clauses(note):
    """A note in clauses that each say one thing. What a source calls the place ("Also called ...") and Google's reviewers are no rule."""
    note = re.sub(r"Also called .*?\.(?= [A-Z(]|$)", " ", note)
    note = re.sub(r"\breviews?: [^);]*", " ", note)
    note = re.sub(r"\bPrivate (?=[A-Z][a-z]+ (?:[A-Z]|Park|Falls))|\bPrivate(?= (?:Falls|Creek|Brook|Branch|Run|Lake|Pond|Road|Rd|Beach Park)\b)", "Pvt ", note)      # a name, not a word
    return [c.strip(" .;()") for c in _BREAK.split(note) if c.strip(" .;()")]


NOSWIM = "No swimming here."


def from_note(note):
    """(kind, sentence, the day the note names or None) that a note gives for its place, or None."""
    if not isinstance(note, str) or not note.strip():
        return None
    best = None

    def say(k, t, d=None):
        nonlocal best
        if best is None or RANK.index(k) < RANK.index(best[0]):
            best = (k, t, d)
    road = " It can be seen from the road." if _ROADVIEW.search(note) else ""
    for c in _clauses(note):
        beside = _BESIDE.sub(" ", c)              # what is said of the land beside the place, taken out
        let = _ALLOWED.search(c) and not _NOT.search(c)          # "private, respectful visitors allowed"
        for b in [] if let or re.search(r"\bwithout (?:trespass|enter)", c, re.I) else beside.split(", "):
            posted, maybe = _POSTED.search(b), _MAYBE.search(b)
            if not posted and not _PRIVATE.search(b):
                continue
            if _PARTLY.search(b):
                say("care", "Partly private land: check before you go.")
            elif maybe:
                say("ask", ("May be private land" if maybe[0].lower() in ("possibly", "perhaps", "maybe", "may be", "might be") else "Probably private land") + f": check before you go.{road}")
            elif posted:
                say("in", f"Private land, no trespassing.{road}")
            else:
                say("in", f"Private land: don't go in without the owner's permission.{road}")
        if _OFF.search(beside) and not let:
            say("in", f"Off limits: no public access.{road}")
        if _NOSWIM.search(c) and not _WHEN.search(c[_NOSWIM.search(c).end():]) and not _ELSEWHERE.search(c):
            say("swim", NOSWIM)
        if _AT_TIMES.search(c):
            say("care", "Closed at times: check before you go.")
        elif _CLOSED.search(c) and not _NOT_CLOSED.search(c):
            if re.search(r"\breported(?:ly)?\b|\bsaid to be\b", c, re.I):
                say("ask", "Reported closed: check before you go.")
            else:
                w = _ASOF.search(c)
                why = re.search(r"\bclosed for ([a-z][a-z -]{3,40}?)(?= as of|$|,)", c)
                say("in", (f"Closed as of {w[1]}" if w else "Closed to the public") + (f": {why[1].strip()}" if why else "") + ". Check before you go.", w and w[1])
        if _DROWNED.search(c):
            say("care", "People have drowned here: take care.")
    return best


# ---- the table, the outlines, the saved copies ----
def _day(path):
    return datetime.date.fromtimestamp(os.path.getmtime(path)).isoformat()


def when(day):
    """2026-12-29 as the cards write it: "Dec 29, 2026" (a day already in words, or a year, stays)."""
    try:
        d = datetime.date.fromisoformat(str(day))
    except ValueError:
        return str(day) if day else None
    return f"{d:%b} {d.day}, {d.year}"


def row(k, t, s, u=None, d=None):
    return dict(t=t, s=s if isinstance(s, str) and s else "this map's list of falls", u=u if isinstance(u, str) and u.startswith("http") else None, d=when(d), k=k)


def table(paths=None):
    """data/falls_rules*.csv: [{name, lat, lon, k, t, s, u, d, since, ask_days, ...}]."""
    out = []
    for p in sorted(glob.glob(f"{DATA}/falls_rules*.csv")) if paths is None else paths:
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                out.append({**r, "lat": float(r["lat"]), "lon": float(r["lon"]), "file": os.path.basename(p)})
    return out


def outlines(crs, closure_areas=None, orders=None, orders_day=None, areas=None):
    """[(rule, outline in crs)]: the table's areas, the fire closure areas and the trail and area closures among the orders. closure_areas:
    02d's file; orders: 07's rows (a frame with source, name, kind, reason, start, end)."""
    out, p = [], f"{DATA}/falls_rules_areas.geojson" if areas is None else areas
    if p and os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            for q in json.load(f)["features"]:
                r = q["properties"]
                out.append((row(r["kind"], r["words"], r["source"], r["url"], r["read"]), shapely.make_valid(gpd.GeoSeries([shapely.geometry.shape(q["geometry"])], crs=4326).to_crs(crs).iloc[0])))
    if closure_areas and os.path.exists(closure_areas):
        g = gpd.read_file(closure_areas).to_crs(crs)
        with contextlib.closing(sqlite3.connect(pathlib.Path(closure_areas).resolve().as_uri() + "?mode=ro", uri=True)) as db:      # (the day 02d_trails.py wrote what it had read; a copied file's own date can be later)
            day = (db.execute("select max(last_change) from gpkg_contents").fetchone()[0] or "")[:10] or _day(closure_areas)
        for r in g.itertuples():
            who, on = str(getattr(r, "Agency", "") or "").strip(), str(getattr(r, "Closure_Date", "") or "").strip()
            out.append((row("in", f"Closed: inside the Eaton Fire closure area ({', '.join(x for x in (who, on) if x)}).", "LA County Parks' map of the closures",
                            "https://trails.lacounty.gov/", day), shapely.make_valid(r.geometry)))
    if orders is not None and len(orders):
        for r in orders.to_crs(crs).itertuples():
            v = lambda c: (lambda x: x.strip() if isinstance(x, str) else "")(getattr(r, c, ""))
            what, day = f"{v('name')} {v('reason')}", lambda x: datetime.date.fromisoformat(x[:10]) if re.match(r"\d{4}-\d\d-\d\d", x) else None
            closes = v("kind") == "Trail closure" or re.search(r"\b(?:fire|flood|storm|slide|area|canyon|gorge|falls|trail|emergency) (?:area )?closure\b", v("name"), re.I)
            if not closes or re.search(r"\b(?:seasonal|winter|roads?|food|storage|raptor|nesting|grazing|camping)\b", what, re.I):
                continue                      # (an order on food storage, camping, hay or bear traps closes no waterfall)
            start, end = day(v("start")), day(v("end"))
            if (end or datetime.date.max) < datetime.date.today() or (start or datetime.date.min) > datetime.date.today():
                continue
            out.append((row("in", "Closed" + (f" since {when(start)}" if start else "") + (" after a fire" if re.search(r"\bfire\b", what, re.I) else "") + (f" until {when(end)}" if end else "")
                            + f": {'inside a long-term trail closure' if v('kind') == 'Trail closure' else v('name')} ({v('source')}).",
                            v("source"), v("link"), orders_day), shapely.make_valid(r.geometry)))
    return out


OSM_ACCESS = {"private": ("in", "Private land: don't go in without the owner's permission."), "no": ("in", "Off limits: no public access."),
              "customers": ("ask", "For paying guests only, as far as we know: ask before you go."), "permit": ("ask", "Only with a permit: ask before you go.")}


def saved_marks(shared):
    """[(lon, lat, name or None, rule, how near in m)] of the saved copies' own fields: OpenStreetMap's tags, Georgia's private list."""
    out, p = [], f"{shared}/osm_falls.json"
    if os.path.exists(p):
        with open(p) as f:
            d = json.load(f)
        for e in d["data"] if isinstance(d, dict) else d:
            t = e.get("tags") or {}
            b = e.get("bounds")
            if "lat" not in e and not b:
                continue
            lon, lat = (e["lon"], e["lat"]) if "lat" in e else ((b["minlon"] + b["maxlon"]) / 2, (b["minlat"] + b["maxlat"]) / 2)
            hit = OSM_ACCESS.get(t.get("access")) if t.get("foot") not in ("yes", "designated", "permissive", "public") else None
            if hit is None and t.get("swimming") in ("no", "private"):
                hit = ("swim", "No swimming here.")
            if hit:
                out.append((lon, lat, None, row(*hit, "OpenStreetMap", f"https://www.openstreetmap.org/{e['type']}/{e['id']}", _day(p)), OSM_M))
    p = f"{shared}/ga_waterfalls_csv.json"
    if os.path.exists(p):
        with open(p) as f:
            d = json.load(f)
        for r in d["data"] if isinstance(d, dict) else d:
            if r[7] == GA_PRIVATE:
                out.append((r[5], r[6], r[0], row("in", "Private land: don't go in without the owner's permission.", "gawaterfalls.com, its list of private waterfalls", r[4], _day(p)), NEAR_M))
    return out


# the day the curated lists' rows were read, where a row has no `read` of its own (the first two came in on Nov 19 and 20)
READ = {"known_falls_curated.csv": "Nov 2026", "known_falls_curated_gawaterfalls.csv": "2026-11-19", "known_falls_curated_swim.csv": "2026-11-30"}


def open_land(crs, folder, at_crs=None):
    """Public land open to all, as PAD-US's kept copy has it (owned, not an easement; Pub_Access OA): a note's "possibly private" (a survey
    of 2006 that didn't know the owner) is no rule there. The copy is in crs; the outlines come in at_crs."""
    feats = closedwaters.padus(folder) or []
    g = [shapely.make_valid(shapely.geometry.shape(f["geometry"])) for f in feats if f.get("geometry") and f["properties"].get("Pub_Access") == "OA"
         and f["properties"].get("FeatClass") != "Easement" and f["properties"].get("Own_Type") in ("FED", "STAT", "LOC", "DIST", "JNT")]
    return gpd.GeoSeries(g, crs=crs).to_crs(at_crs or crs).values


def curated():
    """The curated lists' rows whose note gives a rule: [(note, source, address, the day it was read)], for whose word a note's rule is."""
    out, later = [], {}
    for p in sorted(glob.glob(f"{DATA}/falls_rules*.csv")):        # a page read again for the rules' own table has that day
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(x for x in f if not x.startswith("#")):
                later[r["url"]] = max(r["read"] or "", later.get(r["url"], ""))
    for p in sorted(glob.glob(f"{DATA}/known_falls_curated*.csv")):
        with open(p, newline="", encoding="utf-8") as f:
            out += [(r["note"], r["source"], r["url"], r.get("read") or later.get(r["url"]) or READ.get(os.path.basename(p)))
                    for r in csv.DictReader(f) if from_note(r["note"])]
    return out


def _name(n):
    """A name to compare: "Glen Cannon Falls" and "Glencannon Falls", "Lana Falls" and "Falls of Lana" are one."""
    return "".join(w for w in re.sub(r"[^a-z0-9 ]", "", re.sub(r"[-/]", " ", n.lower())).split() if w not in ("the", "falls", "fall", "waterfall", "of", "on", "at", "a")) if isinstance(n, str) else ""


def _at(near, names, pts, tree, crs):
    """(the fall's number, what stands there) for each place (lon, lat, name or None, what, how near in m): the falls that near, and those of its name within NAMED_M."""
    if not len(pts) or not near:
        return
    g = gpd.GeoSeries(gpd.points_from_xy([x[0] for x in near], [x[1] for x in near]), crs=4326).to_crs(crs).values
    for (_, _, nm, r, m), p in zip(near, g):
        w = _name(nm)
        for i in tree.query(p, predicate="dwithin", distance=NAMED_M if w else m):
            if shapely.distance(pts[i], p) <= m or w and w == _name(names[i]):
                yield i, r


def also(names, pts, crs, rows):
    """What a guide's field adds to each fall's card beside any rule (the table's `also`: "Swimming skill needed: moderate."), or None."""
    pts = np.asarray(pts, dtype=object)
    out = [None] * len(pts)
    for i, t in _at([(r["lon"], r["lat"], r["name"], f"{r['also']} ({r['source']})", NEAR_M) for r in rows if r.get("also")], names, pts, shapely.STRtree(pts) if len(pts) else None, crs):
        out[i] = out[i] or t
    return out


def stricter(a, b):
    """The one of two rules that is said (either may be None); of two alike, the first."""
    return min((r for r in (a, b) if r), key=lambda r: RANK.index(r["k"]), default=None)


def for_falls(names, notes, srcs, urls, pts, crs, rows=(), marks=(), areas=(), lists=(), public=()):
    """The rule of each fall (a row, or None). pts: their points in crs, in metres; rows: table(); marks: saved_marks(); areas: outlines();
    lists: curated(); public: open_land()."""
    n = len(pts)
    pts = np.asarray(pts, dtype=object)
    found = [[] for _ in range(n)]
    tree = shapely.STRtree(pts) if n else None
    near = [(r["lon"], r["lat"], r["name"], row(r["kind"], r["words"], r["source"], r["url"], r["read"]), NEAR_M) for r in rows if r["kind"]] + list(marks)
    for i, r in _at(near, names, pts, tree, crs):
        found[i].append(r)
    for r, a in areas:
        if n:
            for i in tree.query(a, predicate="covers"):
                found[i].append(r)
    pub = shapely.STRtree(public) if len(public) else None
    for i in range(n):
        if any(r["k"] == "open" for r in found[i]):          # looked at, and nothing forbids it, whatever the note's words seem to say
            found[i] = []
            continue
        # a note's rule, and whose word it is: the curated row's whose note it carries, else the fall's own sources
        f_ = from_note(notes[i])
        if not f_ or f_[0] == "ask" and "rivate land" in f_[1] and pub is not None and len(pub.query(pts[i], predicate="within")):
            continue
        hit = next(((s, u, d) for t, s, u, d in lists if t[:60] in notes[i] and from_note(t)[:2] == f_[:2]), None)
        s, u, d = hit or (srcs[i], urls[i], None)
        y = None if hit else re.search(r"\(([^();,]*\bsurvey), ((?:19|20)\d\d)", notes[i])          # "(CDFW fish passage survey, 2006; ...)"
        s, d = (y[1], y[2]) if y else (s, d)
        found[i].append(row(f_[0], f"No swimming here: {s.split(' · ')[0]} says so." if f_[1] == NOSWIM else f_[1], s, u, f_[2] or d))
    return [min(f, key=lambda r: RANK.index(r["k"])) if f else None for f in found]


def html(r):
    """A rule as the plain popups (the 2D map, the one-file map) say it: the sentence, whose word it is and the day it was read."""
    e = lambda x: str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "&#39;")
    src = f"Source: {e(r['s'])}" + (f", read {e(r['d'])}" if r["d"] else "")
    return f"<b style='color:#a61e4d'>{e(r['t'])}</b><br>" + (f"<a href='{e(r['u'])}' target='_blank'>{src} ↗</a>" if r["u"] else f"<span style='color:#6b7280'>{src}</span>")


def unsaid(note):
    """A note without its words that call the place a swimming hole, where its rule says it is none."""
    return re.sub(r"[;,] (?:a|an? \w+) swimming (?:hole|spot)(?=[.;,]|$)", "", note) if isinstance(note, str) else note


def spoken(kind):
    """What a fall is called where nobody may swim: a "swimming hole" is a pool there."""
    return "pool" if kind == "swimming hole" else kind
