"""The gauges kept closed for a test nobody has opened yet: one list (closed.csv, beside this file) for every trial fill, every
test and every other session. Nobody takes them out by memory (three of Jackson's stood in another test, and four in trial fills,
Dec 31, 2026).

    import closed
    closed.still("jackson")            the sites still closed (all maps: no argument), their whole rivers: hand-measured places too
    closed.out(sites)                  True where a site is still closed: rows to leave out
    closed.guard("what", sites)        stops the program if one of them is among these sites
    closed.table(folder, "jackson")    the same for a finished flow table: none may stand in it as a live gauge
    closed.creeks("jackson")           the names of those creeks: not to be shown in a table before the test

    python closed.py list [map] | hide <map> | check <map> <folder>
hide prints what train.py must be given for that map ("--hide closed", or nothing); check stops with an error.

The list holds every measuring place on a closed river, also those no test uses and the learning table doesn't have: the Gros
Ventre at Zenith was missing for an hour (it runs only April to September, so the learning table hasn't got it) while the same
river at Kelly was closed. steps/closed_list.py puts the list together from every list there is, each place with its reason (why).

When a test is opened: put the day into TEST in steps/closed_list.py and run it, in the same commit as its result. A list that can't be read stops everything:
no list doesn't mean no closed gauge. Only the standard library, so that any Python here can read it."""
import csv
import json
import os
import re
import sys

LIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "closed.csv")


def rows(area=None):
    with open(LIST, newline="") as f:
        r = list(csv.DictReader(f))
    if not r or not {"site", "map", "name", "opened_on"} <= set(r[0]):
        raise SystemExit(f"STOP: {LIST} holds no list of closed gauges")
    return [q for q in r if not q["opened_on"].strip() and area in (None, q["map"])]


def still(area=None):
    return {q["site"] for q in rows(area)}


def out(sites, area=None):
    c = still(area)
    return [str(s) in c for s in sites]


def creeks(area=None):
    return {re.split(r"(?i)\s+(?:(?:at|near|nr|above|abv?|below|bl)\b|@)", q["name"])[0].strip().lower() for q in rows(area)}


def guard(what, sites):
    c = sorted(still() & {str(s) for s in sites})
    if c:
        raise SystemExit(f"STOP: {what} holds {len(c)} gauges still closed for a test: {', '.join(c)} (closed.py)")


def table(folder, area):
    with open(os.path.join(folder, f"{area}_flow.json")) as f:
        guard(f"{area}'s flow table", json.load(f).get("gauges") or {})


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["list"]:
        print("\n".join(f"{q['site']}  {q['map']}  {q['name']}" for q in rows(*a[1:2])))
    elif a[:1] == ["hide"] and len(a) == 2:
        print("--hide closed" if still(a[1]) else "")
    elif a[:1] == ["check"] and len(a) == 3:
        table(a[2], a[1])
        print(f"{a[1]}: no closed gauge among the table's live gauges ({len(still(a[1]))} still closed there)")
    else:
        sys.exit(__doc__)
