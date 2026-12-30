"""Write the inventory's numbers into docs/agency-data-inventory.md: the status totals, the coverage-matrix paragraph
and the per-owner table (copied from audit/tables/coverage_matrix.md).
Usage (from the repo root, after coverage_matrix.py): python audit/scripts/inventory_doc.py MATRIX_RUN_LOG
MATRIX_RUN_LOG is coverage_matrix.py's printed output (its '<n> cells on 14 map(s): ...' line)."""
import csv, collections, re, sys
log = open(sys.argv[1]).read()
S = list(csv.DictReader(open('data/agency_inventory.csv')))
c = collections.Counter(r['status'] for r in S)
rp = collections.Counter(r['read_by_pipeline'] for r in S if r['status'] == 'read')
f = lambda n: f"{n:,}"
md = open('docs/agency-data-inventory.md').read().split('\n')
m = re.search(r'(\d+) cells on \d+ map\(s\): (\d+) read, (\d+) partial, (\d+) missing; (\d+) failing; (\d+) failing rows', log)
cells, rd, pa, mi, fc, fr = map(int, m.groups())
mx = open('audit/tables/coverage_matrix.md').read().split('\n')
i = next(k for k, l in enumerate(mx) if l.startswith('| owner | rows a map'))
tbl = []
while mx[i].startswith('|'):
    tbl.append(mx[i]); i += 1
cov, rdd, kp, nu, rs, ip, op, na, ne, nr, fl = [x.strip() for x in [l for l in tbl if l.startswith('| **all**')][0].split('|')[2:-1]]
a = next(k for k, l in enumerate(md) if l.startswith('Totals: **'))
md[a:a + 3] = [
    f"Totals: **{f(sum(c.values()))} rows**. Status: open {f(c['open'])}, catalogued {f(c['catalogued'])}, duplicate {f(c['duplicate'])}, superseded {f(c['superseded'])},",
    f"read {f(c['read'])} (used by the pipeline {f(rp['yes'])}, only kept or in a patch {f(rp['in-progress'])}), needs_user {f(c['needs_user'])}, none found {f(c['none found'])}; old reason words still on rows:",
    f"blocked {c['blocked']}, terms forbid {c['terms forbid']}, user skipped {c['user skipped']}. Every row has an `id` and its kind's owner."]
b = next(k for k, l in enumerate(md) if l.startswith('## Coverage matrix on this inventory')) + 2
md[b:b + 4] = [
    f"{f(cells)} cells (14 maps x their states x 30 kinds, edge states for the water kinds only): {rd} read, {pa} partial,",
    f"{mi} missing; **{fc} fail**. Of {f(int(cov))} rows a map covers, **{f(int(fl))} fail** (not read and not settled by an allowed status): {f(int(op))} open,",
    f"{ne} duplicate or superseded with no numbers on the row, {f(int(ip))} in a patch not installed, {f(int(kp))} read and kept but used by no score, card or check (not failing, not done), {na} with an old reason word.",
    f"{nu} wait on the user (needs_user)."]
t = next(k for k, l in enumerate(md) if l.startswith('| owner | rows a map'))
e = t
while md[e].startswith('|'):
    e += 1
md[t:e] = tbl
open('docs/agency-data-inventory.md', 'w').write('\n'.join(md))
print(cells, fc, fl)
