#!/usr/bin/env python3
"""Merge the owner sessions' status hand-backs into data/agency_inventory.csv (2026-12-10).

Every inventory row has an `id` and an owner session (the session of its kind, coverage_matrix.OWNER_OF). An owner hands
back its decisions as CSV files (any number, any name) with the header

    id,status,read_by_pipeline,kind,evidence,by

`id` is required; a blank field changes nothing. The playbook's allowed statuses ("No skips", 2026-12-10) are the only
ones merged; a record that breaks a rule is rejected whole, left out of the inventory, and written to the rejects file
with its reason (the row stays as it was):

  read         read_by_pipeline yes (installed) or in-progress (in a patch): the reader's name goes in `evidence`
  needs_user   `evidence` holds the exact URL, what to fill in or click, what to ask for (layer, years, area), the folder
               under /Users/mac/fishing-inbox/user-fetched/ where the file goes, and what it adds to the maps
  catalogued   only where NO map covers the row (a state or area no map has yet; read when one does), where the source has
               nothing on any map its state reaches (places.csv, or the counts on the row), or a GAP row: no source exists, and `evidence` starts "no published source found:" then the places checked, URLs and dates
  duplicate    `evidence` says what was compared, and the numbers (counts, areas, dates, miles)
  superseded   the same
  open         reopens the row (a blank status changes nothing)
Also taken as written: "catalogued, read when a map covers it" is catalogued; "in-patch" is read + in-progress. Anything
else (none published, blocked, terms forbid, user skipped, follow-up, not needed, ...) is rejected: "No map value" is never
a reason, a PDF-only source is read (its tables extracted), a source behind a CAPTCHA, form, request or key is needs_user.
`kind` moves a row to another kind (its owner follows). A later file wins over an earlier one.

    .venv/bin/python audit/scripts/inventory_merge.py [--inventory CSV] [--rejects CSV] [--dry] [--sweep] [--worklists DIR] FILE...

--sweep, after the files: every open row no map covers becomes catalogued, and every catalogued row a map covers (a map
was added, or an owner moved it) becomes open again. Run it whenever the maps change.

--worklists DIR writes one CSV per owner session of that owner's failing rows (from AUDIT_TABLES/coverage_rows.csv, which
coverage_matrix.py writes) and a README of this format.
"""
import urllib.parse, urllib.request
import argparse, collections, csv, datetime, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coverage_matrix as cm

ALIASES = {"catalogued, read when a map covers it": ("catalogued", None), "in-patch": ("read", "in-progress"),
           "in patch": ("read", "in-progress")}
# hosts whose robots.txt refuses Claude's agents by name (2026-12-15), and Overpass (off): a session may not record
# their rows as read; the source is needs_user. The API_TERMS hosts of netfetch.py are used within their own terms.
CLAUDE_BLOCKED = {"aas.gaepd.org", "archive.epa.gov", "coastalanglermag.com", "gardenandgun.com", "gomaspublic.gaepd.org",
                  "ipt.vtatlasoflife.org", "midcurrent.com", "wdfw.wa.gov", "www.dgs.udel.edu", "www.ncwater.org",
                  "www.sciencebase.gov", "www.troutnut.com", "www.waterfallsnorthwest.com", "www.worldwaterfalldatabase.com",
                  "overpass-api.de", "ncpaws.org", "www.ncpaws.org", "conservationexplorer.dcnr.pa.gov", "www.google.com",
                  # seen 2026-12-29
                  "agsci.oregonstate.edu", "bishopvisitor.com", "dec.vermont.gov", "efiles.portlandoregon.gov", "gon.com",
                  "seafwa.org", "vtfishandwildlife.com", "webarchive.library.unt.edu", "www.biodiversitylibrary.org",
                  "www.csuchico.edu", "www.garrettcountymd.gov", "www.gon.com", "www.highsierratopix.com",
                  "www.seafwa.org", "www.tu.org"}
CLAUDE_AGENTS = {"claude-user", "claudebot", "claude-web", "anthropic-ai"}
ROBOTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cache", "robots")


_NO_ROBOTS = set()      # hosts that didn't answer in this run: asked once, not once per row


def robots_text(host):
    """The host's robots.txt, fetched once (one plain request, no retry) and kept in audit/cache/robots/; None when it can't
    be read. INVENTORY_ROBOTS=0 uses only what is kept."""
    f = os.path.join(ROBOTS_DIR, re.sub(r"[^a-z0-9.-]", "_", host) + ".txt")
    if os.path.exists(f):
        return open(f, encoding="utf-8", errors="replace").read()
    if os.environ.get("INVENTORY_ROBOTS") == "0" or host in _NO_ROBOTS:
        return None
    import urllib.request
    os.makedirs(ROBOTS_DIR, exist_ok=True)
    try:
        t = urllib.request.urlopen(urllib.request.Request(f"https://{host}/robots.txt", headers={"User-Agent": "inventory-check"}), timeout=20).read().decode("utf-8", "replace")
    except Exception as e:
        t = getattr(e, "code", None) in (404, 410) and "" or None      # no robots.txt = no refusal; any other failure is not kept
    if t is not None:
        open(f, "w", encoding="utf-8").write(t)
    else:
        _NO_ROBOTS.add(host)
    return t


def robots_refuses_claude(host, path="/"):
    """True when a robots.txt group that names Claude-User, ClaudeBot, Claude-Web or anthropic-ai disallows `path` (longest
    matching rule wins, Allow on a tie); the `*` group is no reason (the user, 2026-12-15)."""
    t = robots_text(host)
    if not t:
        return False
    groups, cur, in_rules = [], None, False
    for ln in t.splitlines():
        ln = ln.split("#")[0].strip()
        if ":" not in ln:
            continue
        k, v = (x.strip() for x in ln.split(":", 1))
        k = k.lower()
        if k == "user-agent":
            if cur is None or in_rules:
                cur, in_rules = ([], []), False
                groups.append(cur)
            cur[0].append(v.lower())
        elif k in ("allow", "disallow") and cur is not None:
            in_rules = True
            cur[1].append((k, v))
    best = None                   # (length, allowed)
    for agents, rules in groups:
        if not CLAUDE_AGENTS & set(agents):
            continue
        for k, v in rules:
            if v and path.startswith(v.rstrip("$")) or (v == "" and k == "allow" and False):
                cand = (len(v), k == "allow")
                if best is None or cand[0] > best[0] or (cand[0] == best[0] and cand[1]):
                    best = cand
    return best is not None and not best[1]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def resolve_doi(url):
    """A doi.org address answers with a redirect to the real host: ask doi.org only (HEAD, the first Location, never the
    target host), kept in audit/cache/robots/doi.json, so the robots check below judges the host the address leads to."""
    import json, urllib.error
    f = os.path.join(ROBOTS_DIR, "doi.json")
    kept = json.load(open(f)) if os.path.exists(f) else {}
    if url in kept:
        return kept[url] or url
    if os.environ.get("INVENTORY_ROBOTS") == "0":
        return url
    os.makedirs(ROBOTS_DIR, exist_ok=True)
    cur = url
    for _ in range(3):
        if not re.match(r"^https?://(dx\.)?doi\.org/", cur.lower()):
            break
        try:
            urllib.request.build_opener(_NoRedirect).open(urllib.request.Request(cur, method="HEAD", headers={"User-Agent": "inventory-check"}), timeout=20)
            break
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location") if 300 <= e.code < 400 else None
            if not loc:
                break
            cur = urllib.parse.urljoin(cur, loc)
        except Exception:
            return url
    kept[url] = cur
    json.dump(kept, open(f, "w"))
    return cur


def claude_blocked(url):
    url = resolve_doi(url.strip()) if re.match(r"^https?://(dx\.)?doi\.org/", url.strip().lower()) else url
    m = re.match(r"^https?://([^/?#]+)([^?#]*)", url.strip().lower())
    if not m:
        return False
    return m.group(1) in CLAUDE_BLOCKED or robots_refuses_claude(m.group(1), m.group(2) or "/")
FIELDS = ("id", "status", "read_by_pipeline", "kind", "evidence", "by")


def read_status_files(files):
    recs = []
    for f in files:
        with open(f, newline="", encoding="utf-8-sig") as fh:
            rd = csv.DictReader(fh)
            if not rd.fieldnames or "id" not in rd.fieldnames:
                print(f"SKIP {f}: no `id` column")
                continue
            for i, r in enumerate(rd, start=2):
                r = {k: (v or "").strip() for k, v in r.items() if k}
                r["_file"], r["_line"] = os.path.basename(f), i
                recs.append(r)
    return recs


def coverage_index():
    cm.new_areas()
    _, cells = cm.cell_index(cm.NAMES)
    return cm.cover_index(cells)


def user_fetched(i):
    """Whether the user downloaded a file for this row themself: the fetch desk's log (arrivals.csv) names the row and the
    file is still where the log says. Such a row is read from the user's file, not from the host (2026-12-25)."""
    p = os.path.join(os.environ.get("FD_INBOX") or os.path.expanduser("~/fishing-inbox"), "arrivals.csv")
    if not os.path.exists(p):
        return False
    with open(p, newline="", encoding="utf-8") as fh:
        return any(i in r["ids"].split() and r["how"] != "decisions" and os.path.exists(r["dest"]) for r in csv.DictReader(fh))


def check(row, rec, new_status, new_read, new_kind, evidence, idx):
    """The reason a record is rejected, or "" when it merges."""
    if new_status and new_status not in cm.ALLOWED:
        return (f"status {new_status!r} is not allowed (read, needs_user, catalogued, duplicate, superseded; "
                f"'No map value' is never a reason; PDF-only is read; a CAPTCHA, form, request or key is needs_user)")
    if new_kind and new_kind not in cm.KINDS:
        return f"kind {new_kind!r} is not one of the inventory's kinds"
    if new_read and new_read not in cm.READ:
        return f"read_by_pipeline {new_read!r} is not one of {sorted(cm.READ)}"
    st = new_status or ""          # the row's own status is judged by the matrix, not by this record
    rd = new_read or row["read_by_pipeline"]
    ev = evidence or row.get("evidence", "")
    if (st == "read" or new_read in ("yes", "in-progress")) and claude_blocked(row.get("url", "")) and not user_fetched(row["id"]):
        return "the host refuses Claude's agents (or is Overpass): not read by a session; hand it back as needs_user"
    if st == "read" and rd not in ("yes", "in-progress"):
        return f"read needs read_by_pipeline yes (installed) or in-progress (in a patch), not {rd!r}"
    if st in ("duplicate", "superseded") and not re.search(r"\d", ev):
        return f"{st} needs evidence on the row: what was compared, and the numbers"
    if st == "needs_user":
        host = re.sub(r"^https?://([^/]+).*", r"\1", row.get("url", "").lower())
        if re.search(r"robots", ev, re.I) and not claude_blocked(row.get("url", "")) and not re.search(r"sciencebase", ev, re.I):
            return "robots.txt alone is no reason (the user, 2026-12-15) unless the host names Claude's agents: read the source"
        if re.search(r"sciencebase", ev, re.I) and re.search(r"doi\.org|catalog\.data\.gov", ev + row.get("url", "")):
            pass                       # a USGS release whose files sit on ScienceBase (blocks Claude's agents): its doi.org or data.gov address is the evidence
        elif cm.INBOX not in ev:
            return f"needs_user needs the inbox folder in evidence ({cm.INBOX}<state>/<source>/)"
        if "http" not in ev and not row.get("url", "").startswith("http"):
            return "needs_user needs the exact URL"
    if st == "catalogued" and ev.lower().startswith("no published"):
        return "" if cm.is_gap(ev) else "a gap row needs the places checked, each with its URL and date, after 'no published source found:'"
    if st == "catalogued":
        probe = dict(row, kind=new_kind or row["kind"])
        probe["_states"], probe["_maps"] = cm._covers(probe, set(cm.NAMES))
        maps = cm.covering_maps(probe, idx)
        if maps and not cm.nothing_there(dict(probe, evidence=ev), maps, cm.read_places(), list(cm.NAMES), cm.outlines(cm.NAMES)):
            return "catalogued is only for rows no map covers; covered by " + " ".join(sorted(maps))
    return ""


def merge(inv_path, files, rejects_path, dry, sweep=False):
    with open(inv_path, newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        cols, rows = rd.fieldnames, list(rd)
    byid = {r["id"]: r for r in rows}
    recs = read_status_files(files)
    need_idx = sweep or any(r.get("status", "").lower().startswith("catalogued") for r in recs)
    idx = coverage_index() if need_idx else None
    today = datetime.date.today().isoformat()
    applied, rejected = collections.Counter(), []
    for rec in recs:
        row = byid.get(rec.get("id", ""))
        if row is None:
            rejected.append((rec, "unknown id"))
            continue
        st, rdp = rec.get("status", "").lower(), rec.get("read_by_pipeline", "").lower()
        if st in ALIASES:
            st, alias_read = ALIASES[st]
            rdp = rdp or alias_read or ""
        kind, ev = rec.get("kind", ""), rec.get("evidence", "")
        why = "" if st in ("", "open") and not (kind or rdp) else check(row, rec, st, rdp, kind, ev, idx)
        if why:
            rejected.append((rec, why))
            continue
        before = (row["status"], row["read_by_pipeline"], row["kind"], row["evidence"])
        if st:
            if st == "open" and row["status"] != "open":
                row["evidence"] = ""
            row["status"] = st
        if rdp:
            row["read_by_pipeline"] = rdp
        if kind:
            row["kind"] = kind
            row["group"] = str(cm.GROUP[kind])
            row["owner"] = cm.OWNER_OF[kind]
        if ev:
            row["evidence"] = ev
        after = (row["status"], row["read_by_pipeline"], row["kind"], row["evidence"])
        if after != before:
            by = rec.get("by") or rec["_file"]
            row["checked"] = (row["checked"] + " | " if row["checked"] else "") + f"{today} {by}: {row['status']}"
            applied[row["status"]] += 1
        else:
            applied["(no change)"] += 1
    swept = collections.Counter()
    if sweep:
        names = set(cm.NAMES)
        places, outl = cm.read_places(), cm.outlines(cm.NAMES)
        for row in rows:
            if row["status"] not in ("open", "catalogued") or cm.is_gap(row["evidence"]):
                continue
            probe = dict(row)
            probe["_states"], probe["_maps"] = cm._covers(probe, names)
            maps = cm.covering_maps(probe, idx)
            if not maps and row["status"] == "open":
                row["status"] = "catalogued"
                row["evidence"] = row["evidence"] or f"no map covers {row['state']} {row['kind']} yet; read when one does ({today})"
                swept["open -> catalogued"] += 1
            elif maps and row["status"] == "catalogued" and not cm.nothing_there(probe, maps, places, list(cm.NAMES), outl):
                row["status"] = "open"
                row["evidence"] = ""
                swept["catalogued -> open"] += 1
    if not dry:
        tmp = f"{inv_path}.{os.getpid()}.tmp"
        with open(tmp, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, cols, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        os.replace(tmp, inv_path)
    if rejects_path:
        with open(rejects_path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["file", "line", "id", "owner", "status", "read_by_pipeline", "kind", "reason"])
            for rec, why in rejected:
                owner = byid[rec["id"]]["owner"] if rec.get("id") in byid else ""
                w.writerow([rec["_file"], rec["_line"], rec.get("id", ""), owner, rec.get("status", ""),
                            rec.get("read_by_pipeline", ""), rec.get("kind", ""), why])
    print(f"{len(recs)} records from {len(files)} file(s): applied {sum(applied.values())} "
          f"({', '.join(f'{k} {v}' for k, v in sorted(applied.items())) or 'none'}); rejected {len(rejected)}"
          + (" (dry run: nothing written)" if dry else ""))
    if sweep:
        print("sweep: " + (", ".join(f"{k} {v}" for k, v in sorted(swept.items())) or "no change"))
    why_n = collections.Counter(re.sub(r"'[^']*'", "'..'", w)[:90] for _, w in rejected)
    for w, n in why_n.most_common(8):
        print(f"  rejected {n}: {w}")


README = """Status hand-backs for data/agency_inventory.csv (the overview's standing rule, 2026-12-10)

Your worklist is {owner}.csv beside this file: every failing row of your kinds that a map covers. Hand back decisions as
one CSV (any name) in {drop}/ with the header

    id,status,read_by_pipeline,kind,evidence,by

  id        the row's id (first column of the worklist); required
  status    read | needs_user | catalogued | duplicate | superseded | open (open reopens the row; blank: no change)
  read_by_pipeline   yes (installed on main) | in-progress (in a patch) | partial | no (blank: no change)
  kind      only to move a row to another kind (its owner follows)
  evidence  duplicate/superseded: what was compared, and the numbers (counts, areas, miles, dates), e.g.
            "NHD HR: 41,203 flowlines in the 3 boxes; this layer: 41,198 (99.99% on the same lines)".
            needs_user: the exact URL, what to fill in or click, what to ask for (layer, years, area), where the file goes
            ({inbox}<state>/<source>/) and what it adds to the maps.
            read: the reader (script, patch, commit)
  by        your session name (kept in the row's `checked`)

Allowed, and nothing else (playbook "No skips"): a source is read and stored; "no map value" is never a reason; a PDF-only
source is read (its tables extracted); a source behind a CAPTCHA, a sign-up, a request form, an emailed request, a key or a
paid order is needs_user (never solved or requested for the user); catalogued only where no map covers the row; duplicate
or superseded only with evidence on the row. none published / blocked / terms forbid / user skipped / follow-up / not
needed are rejected.

The overview runs  audit/scripts/inventory_merge.py {drop}/*.csv  and sends you the rejects; the matrix counts every
open row against its owner (audit/scripts/coverage_matrix.py -> coverage_rows.csv). Rerun any time: a later file wins.
"""


def worklists(outdir, drop):
    src = os.path.join(cm.TABLES, "coverage_rows.csv")
    os.makedirs(outdir, exist_ok=True)
    by = collections.defaultdict(list)
    with open(src, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["category"] != "needs_user":
                by[r["owner"]].append(r)
    for owner, rs in by.items():
        name = re.sub(r"[^a-z0-9_]+", "_", owner.lower()).strip("_")
        with open(os.path.join(outdir, f"{name}.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["id", "category", "state", "kind", "product", "url", "status", "read_by_pipeline", "maps"])
            for r in rs:
                w.writerow([r["id"], r["category"], r["state"], r["kind"], r["product"], r["url"], r["status"], r["read"], r["maps"]])
    with open(os.path.join(outdir, "README.md"), "w", encoding="utf-8") as fh:
        fh.write(README.format(owner="<your session>", drop=drop, inbox=cm.INBOX))
    print(f"worklists: {sum(len(v) for v in by.values())} failing rows for {len(by)} owners -> {outdir}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--inventory", default=cm.INVENTORY)
    ap.add_argument("--rejects", default="")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--sweep", action="store_true", help="open rows no map covers -> catalogued; catalogued rows a map covers -> open")
    ap.add_argument("--worklists", default="")
    ap.add_argument("--drop", default="inventory/status", help="where owners put their files (named in the README)")
    a = ap.parse_args()
    if a.files or a.sweep:
        merge(a.inventory, sorted(a.files), a.rejects, a.dry, a.sweep)
    if a.worklists:
        worklists(a.worklists, a.drop)


if __name__ == "__main__":
    main()
