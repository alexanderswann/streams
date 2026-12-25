"""Rebuild needs_user.csv (what the user has to fetch or decide) from data/agency_inventory.csv.
Usage: python audit/scripts/inventory_needs_user.py NOTES_INVENTORY_DIR
Keeps the old row (with its adds_miles) for an id already in NOTES/needs_user.csv; a new id gets the inventory's
evidence as 'what to do' and a blank adds_miles."""
import csv, sys
N = sys.argv[1]
old = {r['id']: r for r in csv.DictReader(open(N + '/needs_user.csv'))}
H = list(next(csv.reader(open(N + '/needs_user.csv'))))
out = []
for r in csv.DictReader(open('data/agency_inventory.csv')):
    if r['status'] != 'needs_user':
        continue
    out.append(old.get(r['id']) or dict(zip(H, [r['id'], r['state'], r['kind'], r['product'], r['url'], r['maps'], '', r['evidence']])))
w = csv.DictWriter(open(N + '/needs_user.csv', 'w', newline=''), fieldnames=H)
w.writeheader(); w.writerows(out)
print(len(out), 'needs_user rows')
