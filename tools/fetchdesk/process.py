"""Turn arrivals into reads: for each arrival not processed yet (arrivals.csv), and each decisions file:
 - a zip (shapefile or geodatabase), shapefile, geodatabase, GeoPackage or GeoJSON file gets a generic stored_layers.csv row (how=file,
   layer "@fetched/<state>/<id>/<file>", read by stored.py from userfiles.ROOT) and its inventory row goes needs_user -> read
   (in a patch), with the file as proof;
 - a PDF, a saved web page, CSV, Excel, KML or any other file is listed in ~/fishing-inbox/needs-reader.csv (a session writes a reader) and its
   row goes needs_user -> open (the user's step is done, a session's is not);
 - a decisions file: Yes -> the row goes to open (terms accepted, ready to read); No -> it stays needs_user with the refusal on it.
Writes data/fetchdesk_status.csv (merged into data/agency_inventory.csv by audit/scripts/inventory_merge.py) and prints a report.
Usage: python process.py [--no-merge]"""
import os, sys, csv, json, glob, datetime as dt, subprocess
import common as C

MAPPED = (".zip", ".shp", ".gdb", ".gpkg", ".geojson")    # what stored.py _drive_file reads; csv, xlsx, kml go to the reader list
REGISTRY = os.path.join(C.REPO, "data", "stored_layers.csv")
STATUS = os.path.join(C.REPO, "data", "fetchdesk_status.csv")
READER = os.path.join(C.INBOX, "needs-reader.csv")


def inv():
    return {r["id"]: r for r in csv.DictReader(open(C.INVENTORY, encoding="utf-8"))}


def add_store_rows(todo):
    """todo: [(id, state, url, relpath)] -> rows appended to stored_layers.csv (skips a key already there)."""
    have = {r["key"] for r in csv.DictReader(open(REGISTRY, encoding="utf-8"))}
    head = next(csv.reader(open(REGISTRY, encoding="utf-8")))
    n = 0
    with open(REGISTRY, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        for i, state, url, rel in todo:
            key = ("fd_" + i + "_" + os.path.splitext(os.path.basename(rel))[0]).lower().replace("-", "_").replace(" ", "_")[:80]
            if key in have:
                continue
            row = {"id": i, "key": key, "states": state, "url": url, "layer": "@fetched/" + rel, "where": "", "fields": "",
                   "note": "fetched by hand through the fetch desk and read from the user-fetched folder", "how": "file"}
            w.writerow([row.get(h, "") for h in head]); n += 1
    return n


def main(merge=True):
    today = dt.date.today().isoformat()
    I = inv()
    arr = C.read_arrivals()
    status, store, reader, report = {}, [], [], []
    for a in arr:
        if a["processed"] or a["how"] == "decisions":
            continue
        ids = a["ids"].split()
        name = os.path.basename(a["dest"])
        if a["how"] == "ready":                 # a build step reads it: its row is read once all of its files are here
            report.append(f"ready  {os.path.relpath(a['dest'], C.FETCHED)}")
            for i in ids:
                need = [r for r in C.ready() if i in r["ids"].split()]
                if i in I and I[i]["status"] == "needs_user" and all(C.arrived(r) for r in need):
                    got = "; ".join(f"{os.path.relpath(x['dest'], C.FETCHED)} ({x['when'][:10]}, {x['bytes']} bytes, sha256 {x['sha256'][:16]})"
                                    for x in arr if x["how"] == "ready" and i in x["ids"].split())
                    status[i] = ("read", "in-progress", f"fetched by the user, read by the build at each map's next rebuild: {got}")
            continue
        ext = os.path.splitext(name)[1].lower()
        for i in ids:
            r = I.get(i)
            if not r:
                continue
            rel = f"{r['state'].lower()}/{i}/{name}"
            if os.path.exists(os.path.join(C.FETCHED, rel)) and ext in MAPPED:
                store.append((i, r["state"], r["url"].split()[0], rel))
                status[i] = ("read", "in-progress", f"file fetched by the user {a['when'][:10]} ({a['how']}), {name}, {a['bytes']} bytes, sha256 {a['sha256'][:16]}; kept in user-fetched/{r['state'].lower()}/{i}/ and read by stored.py (data/stored_layers.csv, how=file)")
                report.append(f"read  {i}  {name}")
            elif os.path.exists(os.path.join(C.FETCHED, rel)):
                status[i] = ("open", "", f"file fetched by the user {a['when'][:10]} ({a['how']}), {name}, {a['bytes']} bytes, sha256 {a['sha256'][:16]}, in user-fetched/{r['state'].lower()}/{i}/; no reader for this kind of file yet, a session has to write one")
                reader.append([today, i, rel, ext or "?", r["product"][:100]])
                report.append(f"needs reader  {i}  {name}")
    # decisions
    if os.path.isdir(C.DECISIONS_DIR):
        for f in sorted(glob.glob(os.path.join(C.DECISIONS_DIR, "fetchdesk-decisions*.json"))):
            if os.path.exists(f + ".applied"):
                continue
            for d in json.load(open(f)).get("decisions", []):
                r = I.get(d["id"])
                if not r or r["status"] != "needs_user":
                    continue
                if d["decision"] == "yes":
                    status[d["id"]] = ("open", "", f"the user accepted the terms on {today} (fetch desk decisions file); ready to be read")
                    report.append(f"terms yes  {d['id']}")
                else:
                    status[d["id"]] = ("needs_user", "", r["evidence"].split(" | the user")[0] + f" | the user declined the terms on {today} (fetch desk): not to be read unless that changes")
                    report.append(f"terms no  {d['id']}")
            open(f + ".applied", "w").write(today)
    n = add_store_rows(store) if store else 0
    if status:
        with open(STATUS, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n"); w.writerow(["id", "status", "read_by_pipeline", "kind", "evidence", "by"])
            for i, (s, rp, ev) in status.items():
                w.writerow([i, s, rp, "", ev, "fetch desk"])
        if merge:
            py = os.environ.get("FD_PYTHON") or sys.executable
            p = subprocess.run([py, os.path.join(C.REPO, "audit", "scripts", "inventory_merge.py"), STATUS], capture_output=True, text=True, cwd=C.REPO)
            if p.returncode:                    # the arrivals stay unprocessed, so the next run does them again
                sys.exit(f"fetch desk process: the inventory was not changed (inventory_merge.py failed): {p.stderr.strip()[-400:]}")
            report.append((p.stdout.strip().splitlines() or [p.stderr.strip()[-200:]])[-1])
    if reader:
        new = not os.path.exists(READER)
        with open(READER, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            if new:
                w.writerow(["listed", "id", "path_under_user_fetched", "type", "product"])
            w.writerows(reader)
    # mark processed
    if arr and any(not a["processed"] for a in arr):
        for a in arr:
            if not a["processed"] and a["how"] != "decisions":
                a["processed"] = today
        with open(C.ARRIVALS, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=C.ARRIVAL_COLS, lineterminator="\n"); w.writeheader(); w.writerows(arr)
    print(f"fetch desk process: {len(status)} rows changed, {n} stored-layer rows added, {len(reader)} files wait for a reader")
    for x in report:
        print("  " + x)


if __name__ == "__main__":
    main("--no-merge" not in sys.argv)
