"""Does every NHD or WBD layer the code reads survive the HU4 trim? (smaller storage, 2026-12-16)

scripts/nhdtrim.py keeps KEEP's layers of NHD's HU4 GeoPackages and drops the rest. This check reads every .py and
.sh file under scripts/, audit/scripts/ and tools/ for a quoted name of a layer USGS ships in those files (nhdtrim.ALL,
any case) and fails when one is not in KEEP: a reader added later would otherwise find its layer gone (or, where the
code skips a missing layer, quietly read nothing).

    python audit/scripts/nhd_layers_kept.py      exit 0 when every named layer is kept, 1 otherwise
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import nhdtrim  # noqa: E402

names = {n.lower(): n for n in nhdtrim.ALL}
keep = {k.lower() for k in nhdtrim.KEEP}
pat = re.compile(r"""["']([A-Za-z0-9_]+)["']""")
found = {}
for top in ("scripts", "audit/scripts", "tools"):
    for d, ds, fs in os.walk(os.path.join(ROOT, top)):
        ds[:] = [x for x in ds if x not in ("__pycache__", ".git")]
        for f in fs:
            if not f.endswith((".py", ".sh")) or f in ("nhdtrim.py", "nhd_layers_kept.py"):
                continue
            p = os.path.join(d, f)
            with open(p, encoding="utf-8", errors="replace") as fh:
                for i, line in enumerate(fh, 1):
                    for m in pat.finditer(line):
                        n = m.group(1).lower()
                        if n in names:
                            found.setdefault(n, []).append(f"{os.path.relpath(p, ROOT)}:{i}")
bad = sorted(n for n in found if n not in keep)
for n in sorted(found):
    print(f"{'kept   ' if n in keep else 'DROPPED'} {names[n]:24s} {len(found[n]):3d} place(s), e.g. {found[n][0]}")
if bad:
    print(f"FAIL: {len(bad)} layer(s) the code names are dropped by the trim: {', '.join(names[n] for n in bad)}. "
          f"Add them to nhdtrim.KEEP and fetch the HU4 files again.")
    sys.exit(1)
print("OK: every NHD/WBD layer the code names is kept (this reads the code, not the files: nhdtrim.py without --run "
      "says what is left to trim)")
