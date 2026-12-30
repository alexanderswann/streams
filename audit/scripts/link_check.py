"""The web addresses printed on the maps' cards, asked once a month, politely: which are dead (2026-12-30). Not part of run_all.sh or the publish gate: a
site that is down for an hour must not stop a release, and nobody's server is asked for every build.

    .venv/bin/python audit/scripts/link_check.py [--list] [--most 250] [area ...]      (SITE_DIR, TABLES_DIR: common.py; --list asks nobody)

  what is asked   one address for each pattern: links that differ only by a number are one ("/lake/123", "?id=45"); at most PER_HOST a host and --most
                  in all, REQUESTS with redirects and second looks, those longest unasked first (audit/cache/link_check.json), then those on the most cards. HEAD; a GET of the first bytes where a
                  server doesn't know HEAD, or says by HEAD that the page is gone
  how             one request every 2 seconds a host, as "stream-map-research/0.1 (automated reader; academic)"; no cookies, no scripts
  never asked     the hosts that refuse us: REFUSE_US, inventory_merge.CLAUDE_BLOCKED and the hosts under them, a kept robots.txt that names us, and every host that once
                  answered 401, 403 or 429 (data/link_check_refused.csv: this script adds to it, a person takes a line out). A redirect to one isn't followed
  dead            404, 410, no such host; but where a script in the browser makes the page, its server may say 404 for a page that is there (the national
                  barrier inventory's reports): "look", open one in a browser. "No answer" (slow, a broken certificate, a server's own fault) is listed apart: ask again another day
  then            the dead ones are proposed as rows of data/links_dead.csv, which the maps' cards go by (scripts/deadlinks.py): links_dead_proposed.csv, for a
                  person to look at, find the address of today, and put in. This script takes no link off a card itself, and doesn't ask again for one that
                  is on that list; a card that still offers one is counted (a map built before the row)
Writes audit/tables/links/link_check.csv: what, address, code, cards, maps, note; and links_dead_proposed.csv."""
import collections, concurrent.futures as cf, csv, datetime as dt, json, os, re, socket, sys, time
from urllib.parse import urljoin, urlsplit

os.environ.setdefault("INVENTORY_ROBOTS", "0")                # (inventory_merge: only the robots.txt files that are kept, none asked for)
import requests
import inventory_merge as im
import sitefile
from common import BROOT, NAMES, ROOT, SCR
from drawnmap import FILES, Map
sys.path.insert(0, SCR)
import deadlinks
from deadlinks import pattern

UA = {"User-Agent": "stream-map-research/0.1 (automated reader; academic)", "Accept": "text/html,*/*;q=0.5"}
EVERY_S, PER_HOST, MOST, REQUESTS, TIMEOUT, HOPS = 2.0, 5, 250, 400, 25, 4
SCRIPT_MADE = re.compile(r'/_app/immutable/|id="?(?:root|app|___gatsby|__next)"?[ >]|<app-root')
REFUSE_US = re.compile(r"(?:^|\.)(?:fs\.usda\.gov|sciencebase\.gov|tn\.gov|dec\.vermont\.gov|trails\.lacounty\.gov|parks\.ca\.gov|google\.com|qpublic\.net|qpublic\.com)$|qpublic|sciencebase")
REFUSED, KEPT, OUT = f"{ROOT}/data/link_check_refused.csv", f"{ROOT}/audit/cache/link_check.json", f"{ROOT}/audit/tables/links"
URL = re.compile(r"https?://[^\s\"'<>\\|`{}]+")
im.ROBOTS_DIR = next((d for d in (f"{BROOT}/audit/cache/robots", im.ROBOTS_DIR) if os.path.isdir(d)), im.ROBOTS_DIR)


def addresses(text):
    """The addresses in a page's data, as a browser would open them."""
    for u in URL.findall(text.replace("\\/", "/").replace("\\u0026", "&")):
        u = re.sub(r"&(?:amp|#38|#x26);", "&", u)           # (not html.unescape: it reads "&center=" as a cent sign)
        u = re.split(r"&(?:quot|lt|gt|#\w+);", u)[0].rstrip(".,;:")
        while u.endswith(")") and u.count(")") > u.count("("):
            u = u[:-1]
        if "." in urlsplit(u).netloc and "$" not in u:
            yield u.split("#")[0] if not re.search(r"#[/!]", u) else u


def refused(path=None):
    p = path or REFUSED
    if not os.path.exists(p):
        return set()
    with open(p, encoding="utf-8") as f:
        return {r["host"] for r in csv.DictReader(f)}


def may_ask(u, no=frozenset()):
    host = urlsplit(u).netloc.lower().split(":")[0]
    return host not in no and not REFUSE_US.search(host) and not any(host.endswith("." + h) for h in im.CLAUDE_BLOCKED) and not im.claude_blocked(u)


def gather(areas, dead):
    """{pattern: [an address, cards, maps, all its addresses]} of the links not known to be dead, and how many cards still offer one that is"""
    out, still = {}, collections.Counter()
    for a in areas:
        m = Map(a)
        if not m.there:
            continue
        text = [m.text(f) for f in FILES]
        for f in ("land_data.js", "parcels_data.js", "coverage_data.js"):
            p = next((f"{d}/{f}" for d in (m.folder, m.where) if d and sitefile.exists(f"{d}/{f}")), None)
            if p:
                text.append(sitefile.read_text(p))
        for u in (u for t in text for u in addresses(t)):
            if deadlinks.today(u, dead) != u:
                still[u] += 1
                continue
            r = out.setdefault(pattern(u), [u, 0, set(), set()])
            r[1] += 1
            r[2].add(a)
            r[3].add(u)
    return out, still


def proposed(got, found, day):
    """The rows for data/links_dead.csv: what was asked and is dead. Only that address is known to be: the note says how many more like it there are."""
    return [dict(kind="host" if "no such host" in note else "address", link=found[k][0], saw=str(code or "no such host"), day=day, replacement="",
                 note=f"on {found[k][1]:,} cards of {' '.join(sorted(found[k][2]))}" + (f"; {len(found[k][3]) - 1:,} more addresses of its pattern, not asked" if len(found[k][3]) > 1 else ""))
            for k, what, code, note in got if what == "dead"]


def choose(found, last, most, no=frozenset()):
    """The addresses to ask: every host's first, then their second ...; of a host the longest unasked first, then the one on the most cards."""
    by = collections.defaultdict(list)
    for k, (u, n, *_) in found.items():
        if may_ask(u, no):
            by[urlsplit(u).netloc.lower()].append((last.get(k, ""), -n, k))
    turn = sorted((i, day, n, k) for v in by.values() for i, (day, n, k) in enumerate(sorted(v)[:PER_HOST]))
    return [k for *_, k in turn[:most]]


class Asker:
    """One request every EVERY_S a host, whoever asks."""
    def __init__(self, session=None, no=frozenset(), sleep=time.sleep):
        self.s, self.no, self.sleep, self.at, self.said_no, self.n = session or requests.Session(), set(no), sleep, {}, {}, 0

    def one(self, how, u):
        host = urlsplit(u).netloc.lower()
        wait = self.at.get(host, 0) + EVERY_S - time.time()
        if wait > 0:
            self.sleep(wait)
        self.n += 1
        body = ""
        try:
            with self.s.request(how, u, headers=UA, timeout=TIMEOUT, allow_redirects=False, stream=True) as r:
                if how == "GET":
                    body = next(r.iter_content(16384), b"").decode("utf-8", "replace")
                return r.status_code, r.headers.get("Location"), body
        finally:
            self.at[host] = time.time()

    def ask(self, u):
        """(what, code, note): ok, dead, look, refused, no answer; not asked, once REQUESTS are spent."""
        first, how = u, "HEAD"
        if self.n >= REQUESTS:
            return "not asked", "", "the requests of this run are spent"
        try:
            for _ in range(HOPS * 2):
                if not may_ask(u, self.no):
                    return ("ok", "", f"leads to {urlsplit(u).netloc}, which isn't asked") if u != first else ("refused", "", "not asked")
                code, to, body = self.one(how, u)
                if code in (401, 403, 429):
                    host = urlsplit(u).netloc.lower()
                    self.no.add(host)
                    self.said_no[host] = code
                    return "refused", code, "" if u == first else f"after a redirect to {host}"
                if 300 <= code < 400 and to:
                    u, how = urljoin(u, to), "HEAD"
                    continue
                if code >= 400 and how == "HEAD":
                    how = "GET"                       # some servers don't know HEAD, or answer it wrongly
                    continue
                if code in (404, 410) and SCRIPT_MADE.search(body):
                    return "look", code, "a script makes this page: open it in a browser"
                if code in (404, 410):
                    return "dead", code, "" if u == first else f"after a redirect to {u}"
                if code >= 400:
                    return "no answer", code, "the server's own fault"
                gone = urlsplit(first).path.strip("/") and not urlsplit(u).path.strip("/") and not urlsplit(u).query and u != first
                return "ok", code, f"now the front page of {urlsplit(u).netloc}" if gone else "" if u == first else f"moved to {u}"
            return "no answer", "", "one redirect after another"
        except requests.exceptions.SSLError:
            return "no answer", "", "its certificate isn't good"
        except requests.exceptions.ConnectionError as e:
            host = urlsplit(u).netloc.split(":")[0]
            try:
                socket.getaddrinfo(host, 443)
            except socket.gaierror:
                try:                                   # no such host, or no network here?
                    socket.getaddrinfo("www.usgs.gov", 443)
                    return "dead", "", f"no such host: {host}"
                except socket.gaierror:
                    return "no answer", "", "no network here"
            return "no answer", "", type(e).__name__
        except requests.exceptions.RequestException as e:
            return "no answer", "", type(e).__name__


def main(args):
    most = int(args[args.index("--most") + 1]) if "--most" in args else MOST
    areas = [a for a in args if a in NAMES] or list(NAMES)
    no, today = refused(), dt.date.today().isoformat()
    last = json.load(open(KEPT)) if os.path.exists(KEPT) else {}
    found, still = gather(areas, deadlinks.table())
    if still:
        print(f"  {sum(still.values()):,} cards still offer a link that data/links_dead.csv has as dead ({len(still)} addresses): maps built before its rows")
    todo = choose(found, last, most, no)
    left = [k for k, (u, *_) in found.items() if not may_ask(u, no)]
    print(f"{sum(r[1] for r in found.values()):,} links, {len(found):,} patterns on {len({k.split('/')[0].split('?')[0] for k in found})} hosts; {len(left):,} on hosts that aren't asked; {len(todo)} to ask now")
    if "--list" in args:
        print("\n".join(found[k][0] for k in todo))
        return 0
    asker, got, hosts = Asker(no=no), [], collections.defaultdict(list)
    for k in todo:
        hosts[urlsplit(found[k][0]).netloc.lower()].append(k)
    with cf.ThreadPoolExecutor(6) as pool:            # (a host's addresses one after the other; six hosts at a time)
        for part in pool.map(lambda ks: [(k, *asker.ask(found[k][0])) for k in ks], hosts.values()):
            got += part
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(os.path.dirname(KEPT), exist_ok=True)
    last.update({k: today for k, what, *_ in got if what not in ("no answer", "not asked")})
    with open(KEPT, "w") as f:
        json.dump(last, f, indent=0, sort_keys=True)
    if asker.said_no:
        new = not os.path.exists(REFUSED)
        with open(REFUSED, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerows([["host", "code", "day"]] * new + [[h, c, today] for h, c in sorted(asker.said_no.items())])
    got.sort(key=lambda x: ("dead", "look", "no answer", "refused", "ok", "not asked").index(x[1]))
    with open(f"{OUT}/link_check.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["what", "address", "code", "cards", "maps", "note"])
        w.writerows([[what, found[k][0], code, found[k][1], " ".join(sorted(found[k][2])), note] for k, what, code, note in got])
    with open(f"{OUT}/links_dead_proposed.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, deadlinks.COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(proposed(got, found, today))
    for k, what, code, note in got:
        if what in ("dead", "look", "no answer") or "front page" in note:
            print(f"  {what.upper() if what == 'dead' else what} {code} {found[k][0]} ({found[k][1]:,} cards; {', '.join(sorted(found[k][2]))}){' ' + note if note else ''}")
    n = collections.Counter(what for _, what, *_ in got)
    print(f"link_check: {asker.n} requests; " + ", ".join(f"{v} {k}" for k, v in n.most_common()) + f" -> {OUT}/link_check.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
