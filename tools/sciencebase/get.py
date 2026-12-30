"""Download the files of USGS ScienceBase items with USGS's own Python client, sciencebasepy (the user, 2026-12-29).

THE USER STARTS THIS, never a Claude session: www.sciencebase.gov/robots.txt lets every program in but names Claude's agents
as not allowed. Claude writes the list (items.csv), and reads the files once they are here.

    get.py                 every item of items.csv, group 1 first; what is here already is not fetched again
    get.py --list          only say what there is and how large
    get.py --id <item id>  one item (or several, with spaces)
Files go to ~/fishing-inbox/user-fetched/sciencebase/<item id>/, with item.json (the item as ScienceBase describes it) and one
line a file in user-fetched/sciencebase/files.csv: saved, too large, not fetched and why. An item's own sub-items (one level) are
read too: many data releases keep their files there.
Limits: 200 MB a file (more where items.csv says so in max_mb), 6 GB a run, stop below 20 GB of free disk, a second between requests. Files that ScienceBase keeps
in its cloud store go only to a person on the item's page or to someone signed in: they are not asked for, but listed at the end
with their page ("by hand"). It stops at once when the site
says no (401, 403, 429) or shows a page for people in place of data. A download that breaks off is an error and is not kept.
A whole file that is not as ScienceBase's own list says is kept as "saved, not as listed": the site rewrites its metadata files."""
import argparse, csv, hashlib, json, os, re, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.expanduser("~/fishing-inbox/user-fetched/sciencebase")
AGENT = "stream-map-research/0.1 (automated reader; academic)"
FILE_MB, RUN_GB, FREE_GB, PAUSE, SUBITEMS = 200, 6, 20, 1.0, 30
COLS = ["item", "file", "bytes", "result", "sha256", "url", "when"]


class Refused(Exception):
    pass


def ask(sb, url, **k):
    """One request of the client's own session; three tries where the network fails; a no from the site ends the run."""
    for i in range(3):
        time.sleep(PAUSE if i == 0 else 15 * i)
        try:
            r = sb._session.get(url, timeout=(20, 120), **k)
        except Exception as e:
            why = f"{type(e).__name__}"
            continue
        if r.status_code in (401, 403, 429):
            raise Refused(f"{r.status_code} from {url[:90]}")
        if r.status_code < 500:
            return r
        why = str(r.status_code)
    raise OSError(why)


def item(sb, iid):
    r = ask(sb, f"{sb._base_item_url}{iid}", params={"format": "json"})
    if r.status_code != 200:
        raise OSError(str(r.status_code))
    if "json" not in r.headers.get("content-type", ""):
        raise Refused("a page in place of data")
    return r.json()


def files(d):
    """[{name, url, size, checksum}] of an item: its own files and those of its facets (shapefiles, rasters), each once."""
    out = {}
    for f in [*(d.get("files") or []), *(f for a in d.get("facets") or [] for f in a.get("files") or [])]:
        if f.get("url") and f.get("name"):
            out.setdefault(f["url"], f)
    return list(out.values())


def safe(name):
    return re.sub(r"[^\w.,()+ -]", "_", os.path.basename(name.replace("\\", "/"))).lstrip(".")[:150] or "file"


def save(sb, f, folder, most):
    """(result, bytes, sha256): the file is written beside, checked, then given its name."""
    p = os.path.join(folder, safe(f["name"])); t = p + ".part"; n = 0; md, sh = hashlib.md5(), hashlib.sha256(); page = None
    with ask(sb, f["url"], stream=True) as r, open(t, "wb") as o:
        if r.status_code != 200:
            os.remove(t); return f"not fetched: {r.status_code}", 0, ""
        for b in r.iter_content(1 << 20):
            page = bool(re.match(rb"\s*<(!doctype html|html)", b[:200], re.I)) if page is None else page
            n += len(b); md.update(b); sh.update(b); o.write(b)
            if n > most * 1.2e6:
                break
    c = f.get("checksum") or {}
    bad = "larger than said" if n > most * 1.2e6 else "a page in place of the file" if page and not re.search(r"\.html?$", p, re.I) else ""
    if bad:
        os.remove(t); return f"not fetched: {bad}", n, ""
    os.replace(t, p)
    other = "size" if f.get("size") and int(f["size"]) != n else \
            "checksum" if str(c.get("type", "")).upper() == "MD5" and c.get("value") and c["value"].lower() != md.hexdigest() else ""
    return f"saved, not as listed: {other}" if other else "saved", n, sh.hexdigest()


def main(a, sb):
    os.makedirs(OUT, exist_ok=True); led = os.path.join(OUT, "files.csv")
    done = {(r["item"], r["file"]) for r in csv.DictReader(open(led, encoding="utf-8"))
            if r["result"].startswith("saved") and os.path.exists(os.path.join(OUT, r["item"], r["file"]))} if os.path.exists(led) else set()
    rows = {r["item"]: r for r in csv.DictReader(open(a.items, encoding="utf-8"))} if os.path.exists(a.items) else {}
    todo = [(i, rows.get(i, {}).get("what", "")) for i in a.id or rows]
    wrong = [i for i, _ in todo if not re.fullmatch(r"[0-9a-f]{24}", i)]
    if wrong:
        print("Not an item id (24 letters and digits):", *wrong); return 2
    new = not os.path.exists(led); total = saved = 0; notes, hand = [], []; stop = ""
    with open(led, "a", newline="", encoding="utf-8") as g:
        w = csv.writer(g, lineterminator="\n")
        if new:
            w.writerow(COLS)
        for k, (top, what) in enumerate(todo, 1):
            print(f"[{k} of {len(todo)}] {what or top}", flush=True); most = int(rows.get(top, {}).get("max_mb") or FILE_MB)
            try:
                d = item(sb, top); parts = [d]
                if d.get("hasChildren"):
                    r = ask(sb, sb._base_items_url, params={"filter": "parentIdExcludingLinks=" + top, "max": SUBITEMS, "format": "json", "fields": "id"})
                    ids = [x["id"] for x in r.json().get("items", [])] if r.status_code == 200 else []
                    parts += [item(sb, i) for i in ids[:SUBITEMS]]
            except Refused as e:
                stop = f"ScienceBase said no: {e}"; break
            except Exception as e:
                print("   not read:", type(e).__name__, e); notes.append(f"{top} not read ({e})"); w.writerow([top, "", 0, f"not read: {e}", "", "", time.strftime("%F %T")]); continue
            for d in parts:
                iid = d["id"]; folder = os.path.join(OUT, iid); fs = files(d)
                if not a.list:
                    os.makedirs(folder, exist_ok=True); json.dump(d, open(os.path.join(folder, "item.json"), "w"), indent=1)
                for f in fs:
                    n = int(f.get("size") or 0); name = safe(f["name"])
                    if a.list:
                        print(f"   {n / 1e6:9.1f} MB  {name}"); total += n; continue
                    if (iid, name) in done:
                        continue
                    if f.get("pathOnDisk") == "__s3__" or "/manager/" in f["url"]:
                        if (iid, name, "by hand") not in done:
                            w.writerow([iid, name, n, "by hand", "", f"https://www.sciencebase.gov/catalog/item/{iid}", time.strftime("%F %T")]); done.add((iid, name, "by hand"))
                        hand.append(f"{n / 1e6:8.1f} MB  {name}   https://www.sciencebase.gov/catalog/item/{iid}"); continue
                    if n > most * 1e6:
                        w.writerow([iid, name, n, "too large", "", f["url"], time.strftime("%F %T")]); print(f"   left out, {n / 1e6:.0f} MB: {name}"); continue
                    if total + n > RUN_GB * 1e9:
                        stop = f"{RUN_GB} GB fetched: start it again for the rest"; break
                    if shutil.disk_usage(OUT).free < FREE_GB * 1e9 + n:
                        stop = f"less than {FREE_GB} GB free on this Mac"; break
                    try:
                        res, n, sh = save(sb, f, folder, most)
                    except Refused as e:
                        stop = f"ScienceBase said no: {e}"; break
                    except Exception as e:
                        res, n, sh = f"not fetched: {type(e).__name__} {e}", 0, ""
                    w.writerow([iid, name, n, res, sh, f["url"], time.strftime("%F %T")]); g.flush()
                    if res.startswith("saved"):
                        done.add((iid, name)); total += n; saved += 1; print(f"   {n / 1e6:9.1f} MB  {name}", flush=True)
                    else:
                        notes.append(f"{iid} {name}: {res}"); print(f"   {res}: {name}", flush=True)
                if stop:
                    break
            if stop:
                break
    print(f"\n{'There are' if a.list else 'Saved'} {'' if a.list else str(saved) + ' files, '}{total / 1e9:.2f} GB" + ("" if a.list else f" in {OUT}"))
    if hand:
        print("Only a person can get these, on the item's page:", *("  " + x for x in hand), sep="\n")
    for x in notes[:12]:
        print("  not here:", x)
    print("STOPPED EARLY: " + stop if stop else "DONE: tell Claude it is done.")
    return 1 if stop else 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--list", action="store_true"); p.add_argument("--id", nargs="*", default=[]); p.add_argument("--items", default=os.path.join(HERE, "items.csv"))
    from sciencebasepy import SbSession
    s = SbSession(); s._session.headers["User-Agent"] = AGENT
    sys.exit(main(p.parse_args(), s))
