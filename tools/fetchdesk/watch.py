"""The fetch desk's watcher: a file the build already has a reader for (ready.csv) goes to that reader's folder (how "ready").
Other new files in ~/Downloads and the top of ~/fishing-inbox are matched to a needs_user row by
(1) the macOS download source (kMDItemWhereFroms), (2) the name a "Save this page" bookmark gives, (3) a row id in the file
name; a match is moved to <user-fetched>/<state>/<id>/ and logged in arrivals.csv. A decisions file
(fetchdesk-decisions-*.json) goes to ~/fishing-inbox/decisions/. Anything else is left alone. It never opens a browser,
never asks the network for anything.
Usage: python watch.py [--once]   (one pass; the LaunchAgent runs this on every change in the folders)"""
import os, re, sys, csv, json, time, shutil, hashlib, plistlib, subprocess, datetime as dt
import common as C

PARTIAL = (".crdownload", ".download", ".part", ".partial", ".tmp", ".opdownload")
SETTLE = float(os.environ.get("FD_SETTLE", "5"))       # seconds a file must have been still


def where_froms(path):
    """The addresses macOS recorded for a downloaded file (the file's, then the page it came from)."""
    try:
        h = subprocess.run(["xattr", "-px", "com.apple.metadata:kMDItemWhereFroms", path], capture_output=True, text=True)
        if h.returncode:
            return []
        return [x for x in plistlib.loads(bytes.fromhex("".join(h.stdout.split()))) if isinstance(x, str)]
    except Exception:
        return []


def candidates():
    out = []
    for d, top in ((C.DOWNLOADS, True), (C.INBOX, True)):
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            p = os.path.join(d, fn)
            if fn.startswith(".") or not os.path.isfile(p) or fn.lower().endswith(PARTIAL):
                continue
            if d == C.INBOX and fn in ("fetch-desk.html", "arrivals.csv", "needs-reader.csv"):
                continue
            if time.time() - os.path.getmtime(p) < SETTLE:
                continue
            out.append(p)
    return out


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def log(rows):
    new = not os.path.exists(C.ARRIVALS)
    os.makedirs(C.INBOX, exist_ok=True)
    with open(C.ARRIVALS, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        if new:
            w.writerow(C.ARRIVAL_COLS)
        w.writerows(rows)


def place(p, card, name):
    """Move to the first folder, copy to the others of the card; returns the destinations."""
    dests = []
    for k, rel in enumerate(card["folders"]):
        d = os.path.join(C.FETCHED, rel)
        os.makedirs(d, exist_ok=True)
        t = os.path.join(d, name)
        n = 1
        while os.path.exists(t):
            stem, ext = os.path.splitext(name); t = os.path.join(d, f"{stem}-{n}{ext}"); n += 1
        if k == 0:
            first = t
        dests.append(t)
    shutil.move(p, dests[0])
    for t in dests[1:]:
        shutil.copy2(dests[0], t)
    return dests


def run():
    cs = C.cards()
    idx = C.url_index(cs)
    byid = {i: c for c in cs for i in c["ids"]}
    ready = C.ready()
    rows, moved, left = [], 0, []
    for p in candidates():
        fn = os.path.basename(p)
        now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if re.match(r"fetchdesk-decisions.*\.json$", fn):
            try:
                json.load(open(p))["decisions"]
            except Exception:
                left.append(p); continue
            os.makedirs(C.DECISIONS_DIR, exist_ok=True)
            t = os.path.join(C.DECISIONS_DIR, fn)
            shutil.move(p, t)
            rows.append([now, fn, "decisions", "", t, os.path.getsize(t), sha(t), ""]); moved += 1
            continue
        card, how, name = None, "", fn
        froms = where_froms(p)
        r = C.match_ready(fn, froms, ready)
        if r:                                   # (to its reader's folder, under the name the reader knows)
            size, digest = os.path.getsize(p), sha(p)
            d = os.path.join(C.FETCHED, r["folder"])
            os.makedirs(d, exist_ok=True)
            t = os.path.join(d, re.sub(r" ?\(\d+\)(?=\.[A-Za-z0-9.]+$)", "", fn))
            if os.path.exists(t):
                if sha(t) == digest:            # (the same file again: the copy filed before is kept, this one left where it is)
                    left.append(p); continue
                os.rename(t, t + dt.datetime.now().strftime(".before-%Y%m%d%H%M%S"))
            shutil.move(p, t)
            rows.append([now, fn, "ready", r["ids"], t, size, digest, ""]); moved += 1
            continue
        for u in froms:
            card = C.match_url(u, idx)
            if card:
                how = "wherefroms"; break
        if not card:
            u = C.page_name_url(fn)
            card = C.match_url(u, idx) if u else None
            if card:
                how = "bookmarklet"; name = re.sub(r"[^A-Za-z0-9._-]+", "_", card["host"]) + "_page.html"
        if not card:
            m = re.search(r"\b([A-Z]{2}-[0-9a-f]{8})\b", fn)
            card = byid.get(m.group(1)) if m else None
            how = "filename" if card else ""
        if not card:
            left.append(p); continue
        size, digest = os.path.getsize(p), sha(p)
        dests = place(p, card, name)
        rows.append([now, fn, how, " ".join(card["ids"]), dests[0], size, digest, ""]); moved += 1
    if rows:
        log(rows)
    print(f"fetch desk watcher: {moved} filed, {len(left)} left alone")
    return moved, left


if __name__ == "__main__":
    run()
